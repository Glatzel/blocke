#![no_std]
#![no_main]

extern crate alloc;

mod calendar;
mod config;
mod net;
mod qr;
mod storage;
mod ui;

use alloc::boxed::Box;
use alloc::string::String;
use alloc::vec::Vec;

use driver_sht4x::{Precision, Sht4x};
use driver_ssd1680::{
    GDEY027T91_BUFFER_LEN, PanelSpec, Rotation, Ssd1680, pack_landscape_frame_into,
};
use embassy_executor::Spawner;
use embassy_net::{Ipv4Address, Ipv4Cidr, Runner, StackResources, StaticConfigV4};
use embassy_time::{Duration, Instant, Timer, with_timeout};
use embedded_hal_bus::spi::ExclusiveDevice;
use esp_alloc as _;
use esp_hal::analog::adc::{Adc, AdcCalCurve, AdcConfig, Attenuation};
use esp_hal::delay::Delay;
use esp_hal::gpio::{Input, InputConfig, Level, Output, OutputConfig, Pull};
use esp_hal::i2c::master::{Config as I2cConfig, I2c};
use esp_hal::peripherals::ADC1;
use esp_hal::spi::Mode;
use esp_hal::spi::master::{Config as SpiConfig, Spi};
use esp_hal::time::Rate;
use esp_hal::timer::timg::TimerGroup;
use esp_println::println;
use esp_radio::wifi::{Interface, WifiController};
use pain as _;
use static_cell::StaticCell;

use crate::calendar::{DateTime, from_unix_beijing};
use crate::config::{
    ADC_SAMPLES, BOOT_DELAY_MS, BUTTON_DEBOUNCE_MS, BUTTON_LONG_PRESS_MS, BUTTON_POLL_INTERVAL_MS,
    FULL_REFRESH_EVERY_N, NET_FAIL_TO_WIFI_COUNT, RH_REFRESH_THRESHOLD_PCT,
    SENSOR_SAMPLE_INTERVAL_SECS, SUB_SCREEN_AUTO_HOME_SECS, TEMP_REFRESH_THRESHOLD_TENTHS,
    WIFI_TX_POWER_QUARTER_DBM, net_sync_interval_secs,
};
use crate::net::{
    build_ap_config, dhcp_server_task, dns_server_task, http_portal_worker, scan_nearby_ssids,
    sync_network_once, take_portal_submission, update_portal_state,
};
use crate::storage::{ConfigStore, DeviceConfig};
use crate::ui::{
    FIRMWARE_BUILD_ID, RenderContext, Screen, SensorReading, WeatherData, WifiStatus,
    render_screen,
};

esp_bootloader_esp_idf::esp_app_desc!();

/// Confirmed hardware orientation: front face toward viewer, FPC ribbon on the right.
const ROTATION: Rotation = Rotation::LandscapeFpcRight;

const fn ms_to_ticks(ms: u64) -> u32 {
    let ticks = ms / BUTTON_POLL_INTERVAL_MS;
    if ticks == 0 { 1 } else { ticks as u32 }
}

const DEBOUNCE_TICKS: u32 = ms_to_ticks(BUTTON_DEBOUNCE_MS);
const LONG_PRESS_TICKS: u32 = ms_to_ticks(BUTTON_LONG_PRESS_MS);

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
enum ButtonEvent {
    None,
    ShortPress,
    LongPress,
}

struct ButtonState {
    stable_pressed: bool,
    candidate_pressed: bool,
    candidate_ticks: u32,
    hold_ticks: u32,
    long_fired: bool,
}

impl ButtonState {
    const fn new(initial_pressed: bool) -> Self {
        Self {
            stable_pressed: initial_pressed,
            candidate_pressed: initial_pressed,
            candidate_ticks: 0,
            hold_ticks: 0,
            long_fired: false,
        }
    }

    fn poll(&mut self, raw_pressed: bool) -> ButtonEvent {
        if raw_pressed != self.candidate_pressed {
            self.candidate_pressed = raw_pressed;
            self.candidate_ticks = 0;
        } else {
            self.candidate_ticks = self.candidate_ticks.saturating_add(1);
        }

        if self.candidate_ticks >= DEBOUNCE_TICKS && self.candidate_pressed != self.stable_pressed {
            self.stable_pressed = self.candidate_pressed;
            if self.stable_pressed {
                self.hold_ticks = 0;
                self.long_fired = false;
            } else {
                let was_long = self.long_fired;
                self.hold_ticks = 0;
                self.long_fired = false;
                if !was_long {
                    return ButtonEvent::ShortPress;
                }
            }
        }

        if self.stable_pressed {
            self.hold_ticks = self.hold_ticks.saturating_add(1);
            if !self.long_fired && self.hold_ticks >= LONG_PRESS_TICKS {
                self.long_fired = true;
                return ButtonEvent::LongPress;
            }
        }

        ButtonEvent::None
    }
}

#[embassy_executor::task]
async fn sta_net_task(mut runner: Runner<'static, Interface>) { runner.run().await }

#[embassy_executor::task]
async fn ap_net_task(mut runner: Runner<'static, Interface>) { runner.run().await }

#[embassy_executor::task]
async fn ap_dhcp_task(stack: embassy_net::Stack<'static>) { dhcp_server_task(stack).await }

#[embassy_executor::task]
async fn ap_dns_task(stack: embassy_net::Stack<'static>) { dns_server_task(stack).await }

#[embassy_executor::task(pool_size = 2)]
async fn ap_http_task(stack: embassy_net::Stack<'static>) { http_portal_worker(stack).await }

fn read_adc_mv<'d, P>(
    adc: &mut Adc<'d, ADC1<'d>, esp_hal::Blocking>,
    pin: &mut esp_hal::analog::adc::AdcPin<P, ADC1<'d>, AdcCalCurve<ADC1<'d>>>,
    delay: &Delay,
) -> u32
where
    P: esp_hal::analog::adc::AdcChannel + esp_hal::gpio::AnalogPin,
{
    let mut sum: u32 = 0;
    for _ in 0..ADC_SAMPLES {
        let mv = loop {
            if let Ok(v) = adc.read_oneshot(pin) {
                break u32::from(v);
            }
        };
        sum = sum.saturating_add(mv);
        delay.delay_millis(2);
    }
    sum / ADC_SAMPLES
}

fn battery_level_from_mv(vbat_mv: u32) -> u8 {
    // < 2500 mV means USB only (no battery attached) -> show full 3 bars.
    if !(2_500..3_950).contains(&vbat_mv) {
        3
    } else if vbat_mv >= 3_700 {
        2
    } else if vbat_mv >= 3_450 {
        1
    } else {
        0
    }
}

type BoardEpd<'d> = Ssd1680<
    ExclusiveDevice<Spi<'d, esp_hal::Blocking>, Output<'d>, Delay>,
    Output<'d>,
    Output<'d>,
    Input<'d>,
    Delay,
>;

/// On-demand `I2C0` + `SHT40` sampler that parks `GPIO21` (`I2C_SCL`) push-pull
/// HIGH whenever idle. On this board, leaving `GPIO21` open-drain/LOW causes
/// `SSD1680` refreshes to stall in `BusyTimeout`; parking it HIGH isolates the
/// display reliably and disables `I2C0` clocks between 60 s samples.
struct Sht40Sampler<'d> {
    i2c0: esp_hal::peripherals::I2C0<'d>,
    sda: esp_hal::peripherals::GPIO20<'d>,
    scl: esp_hal::peripherals::GPIO21<'d>,
}

impl<'d> Sht40Sampler<'d> {
    fn new(
        i2c0: esp_hal::peripherals::I2C0<'d>,
        sda: esp_hal::peripherals::GPIO20<'d>,
        scl: esp_hal::peripherals::GPIO21<'d>,
    ) -> Self {
        let mut s = Self { i2c0, sda, scl };
        s.park_scl_high();
        s
    }

    fn park_scl_high(&mut self) {
        let _ = Output::new(self.scl.reborrow(), Level::High, OutputConfig::default());
    }

    fn measure_temp_rh(&mut self, delay: &mut Delay) -> (Option<i16>, Option<u8>) {
        let i2c = I2c::new(self.i2c0.reborrow(), I2cConfig::default())
            .expect("init I2C0")
            .with_sda(self.sda.reborrow())
            .with_scl(self.scl.reborrow());
        let mut dev = Sht4x::new(i2c);
        let res = match dev.measure(Precision::High, delay) {
            Ok(m) => {
                let temp_c: f32 = m.temperature_celsius().to_num();
                let rh: f32 = m.humidity_percent().to_num();
                let t10 = (temp_c * 10.0) + if temp_c >= 0.0 { 0.5 } else { -0.5 };
                let r = (rh + 0.5).clamp(0.0, 100.0);
                (Some(t10.clamp(-999.0, 999.0) as i16), Some(r as u8))
            }
            Err(e) => {
                println!("SHT40 read error: {e}");
                (None, None)
            }
        };
        drop(dev);
        self.park_scl_high();
        res
    }
}

fn sample_sensors<'d, P>(
    sht40: &mut Sht40Sampler<'d>,
    adc: &mut Adc<'d, ADC1<'d>, esp_hal::Blocking>,
    vbat_pin: &mut esp_hal::analog::adc::AdcPin<P, ADC1<'d>, AdcCalCurve<ADC1<'d>>>,
    delay: &mut Delay,
) -> (SensorReading, u32)
where
    P: esp_hal::analog::adc::AdcChannel + esp_hal::gpio::AnalogPin,
{
    let (temp_tenths, rh_pct) = sht40.measure_temp_rh(delay);

    let adc_mv = read_adc_mv(adc, vbat_pin, delay);
    let vbat_mv = adc_mv.saturating_mul(2);
    let reading = SensorReading {
        temp_tenths,
        rh_pct,
        battery_level: battery_level_from_mv(vbat_mv),
    };
    (reading, vbat_mv)
}

fn reading_changed(prev: SensorReading, next: SensorReading) -> bool {
    if prev.battery_level != next.battery_level {
        return true;
    }
    let temp_diff = match (prev.temp_tenths, next.temp_tenths) {
        (Some(a), Some(b)) => a.abs_diff(b) >= TEMP_REFRESH_THRESHOLD_TENTHS,
        (None, None) => false,
        _ => true,
    };
    let rh_diff = match (prev.rh_pct, next.rh_pct) {
        (Some(a), Some(b)) => a.abs_diff(b) >= RH_REFRESH_THRESHOLD_PCT,
        (None, None) => false,
        _ => true,
    };
    temp_diff || rh_diff
}

struct DisplayState {
    landscape: Box<[u8; GDEY027T91_BUFFER_LEN]>,
    prev_native: Box<[u8; GDEY027T91_BUFFER_LEN]>,
    curr_native: Box<[u8; GDEY027T91_BUFFER_LEN]>,
    has_base: bool,
    partial_count: u8,
}

impl DisplayState {
    fn new() -> Self {
        Self {
            landscape: Box::new([0xFFu8; GDEY027T91_BUFFER_LEN]),
            prev_native: Box::new([0xFFu8; GDEY027T91_BUFFER_LEN]),
            curr_native: Box::new([0xFFu8; GDEY027T91_BUFFER_LEN]),
            has_base: false,
            partial_count: 0,
        }
    }

    fn refresh<'d>(
        &mut self,
        epd: &mut BoardEpd<'d>,
        screen: Screen,
        ctx: &RenderContext<'_>,
        vbat_mv: u32,
        force_full: bool,
    ) -> Instant {
        let t0 = Instant::now();
        render_screen(screen, ctx, &mut self.landscape);
        pack_landscape_frame_into(
            &*self.landscape,
            PanelSpec::GDEY027T91,
            ROTATION,
            &mut *self.curr_native,
        );

        let use_partial =
            self.has_base && !force_full && self.partial_count < FULL_REFRESH_EVERY_N;

        let res = (|| -> Result<(), driver_ssd1680::Ssd1680Error> {
            epd.init()?;
            if use_partial {
                epd.display_frame_partial(&*self.prev_native, &*self.curr_native)?;
            } else {
                epd.display_frame(&*self.curr_native)?;
            }
            epd.sleep()
        })();

        if let Err(e) = res {
            println!("[UI] EPD error: {e}");
        } else {
            self.prev_native.copy_from_slice(&*self.curr_native);
            self.has_base = true;
            if use_partial {
                self.partial_count = self.partial_count.saturating_add(1);
            } else {
                self.partial_count = 0;
            }
        }

        let elapsed = t0.elapsed().as_millis();
        let mode = if use_partial { "PART" } else { "FULL" };
        println!(
            "[UI] {} {mode} ({elapsed} ms, p={}/{}) | VBAT={vbat_mv} mV",
            screen.name(),
            self.partial_count,
            FULL_REFRESH_EVERY_N
        );
        // Timestamp strictly AFTER screen finishes appearing!
        Instant::now()
    }
}

fn current_datetime(clock_anchor: Option<(i64, Instant)>) -> Option<DateTime> {
    clock_anchor.map(|(base_unix, at)| {
        let secs = base_unix + at.elapsed().as_secs() as i64;
        from_unix_beijing(secs)
    })
}

async fn start_softap(wifi: &mut WifiController<'_>) -> Vec<(String, i8)> {
    let scanned = scan_nearby_ssids(wifi).await;
    if let Err(e) = wifi.set_config(&build_ap_config()) {
        println!("[AP] set_config error: {e:?}");
        return scanned;
    }
    match wifi.set_max_tx_power(WIFI_TX_POWER_QUARTER_DBM) {
        Ok(()) => println!("[AP] TX power set to {WIFI_TX_POWER_QUARTER_DBM} (x0.25 dBm)"),
        Err(e) => println!("[AP] set_max_tx_power error: {e:?}"),
    }
    println!(
        "[AP] Started SoftAP '{}' on http://192.168.4.1",
        config::SOFTAP_SSID
    );
    scanned
}

async fn run_net_sync(
    wifi: &mut WifiController<'_>,
    stack: embassy_net::Stack<'_>,
    cfg: &mut DeviceConfig,
    vbat_mv: u32,
) -> Result<crate::net::SyncResult, &'static str> {
    let on_battery = vbat_mv >= 2_500;
    match with_timeout(
        Duration::from_secs(75),
        sync_network_once(wifi, stack, cfg, on_battery),
    )
    .await
    {
        Ok(res) => res,
        Err(_) => {
            println!("[NET] Outer 75s sync timeout");
            Err("timeout")
        }
    }
}

#[esp_rtos::main]
async fn main(spawner: Spawner) {
    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 64 * 1024);
    esp_alloc::heap_allocator!(size: 96 * 1024);

    let peripherals = esp_hal::init(esp_hal::Config::default());
    let timg0 = TimerGroup::new(peripherals.TIMG0);
    esp_rtos::start(timg0.timer0, peripherals.FROM_CPU_INTR0);

    // SuperMini onboard Blue LED (GPIO8, active-LOW): 2 quick blinks prove CPU entered main().
    let mut led = Output::new(peripherals.GPIO8, Level::High, OutputConfig::default());
    for _ in 0..2 {
        led.set_low();
        Timer::after_millis(80).await;
        led.set_high();
        Timer::after_millis(80).await;
    }

    let mut delay = Delay::new();
    Timer::after_millis(BOOT_DELAY_MS).await;
    println!("=== hygrothermograph-calendar (PCB v8.0/v8.1, LIVE) ===");

    let mut store = ConfigStore::new(peripherals.FLASH);
    let mut cfg: DeviceConfig = store.load(FIRMWARE_BUILD_ID);
    println!(
        "[CFG] configured={}, ssid='{}', city='{}'",
        cfg.is_configured(),
        cfg.ssid_str(),
        cfg.city_str()
    );

    // On-demand SHT40 sampler on I2C0 (SDA=GPIO20, SCL=GPIO21 parked HIGH when idle).
    let mut sht40 = Sht40Sampler::new(peripherals.I2C0, peripherals.GPIO20, peripherals.GPIO21);

    // Buttons (external 100k pull-up + 100nF debounce).
    let btn_cal = Input::new(
        peripherals.GPIO0,
        InputConfig::default().with_pull(Pull::None),
    );
    let btn_fcst = Input::new(
        peripherals.GPIO1,
        InputConfig::default().with_pull(Pull::None),
    );
    let mut cal_state = ButtonState::new(btn_cal.is_low());
    let mut fcst_state = ButtonState::new(btn_fcst.is_low());

    // VBAT_ADC on GPIO3 (1:1 divider).
    let mut adc_cfg = AdcConfig::new();
    let mut vbat_pin = adc_cfg
        .enable_pin_with_cal::<_, AdcCalCurve<ADC1<'_>>>(peripherals.GPIO3, Attenuation::_11dB);
    let mut adc1 = Adc::new(peripherals.ADC1, adc_cfg);

    // GDEY027T91 on SPI2.
    let spi_bus = Spi::new(
        peripherals.SPI2,
        SpiConfig::default()
            .with_frequency(Rate::from_mhz(2))
            .with_mode(Mode::_0),
    )
    .expect("init SPI2")
    .with_sck(peripherals.GPIO4)
    .with_mosi(peripherals.GPIO5);
    let cs = Output::new(peripherals.GPIO2, Level::High, OutputConfig::default());
    let dc = Output::new(peripherals.GPIO6, Level::Low, OutputConfig::default());
    let rst = Output::new(peripherals.GPIO7, Level::High, OutputConfig::default());
    let busy = Input::new(
        peripherals.GPIO10,
        InputConfig::default().with_pull(Pull::None),
    );
    let spi_dev = ExclusiveDevice::new(spi_bus, cs, delay).expect("init ExclusiveDevice");
    let mut epd = Ssd1680::new_gdey027t91(spi_dev, dc, rst, busy, delay);

    let mut display = DisplayState::new();
    let (mut reading, mut vbat_mv) = sample_sensors(&mut sht40, &mut adc1, &mut vbat_pin, &mut delay);
    let mut clock_anchor: Option<(i64, Instant)> = None;
    let mut weather: Option<WeatherData> = None;
    let mut wifi_status = WifiStatus::Waiting;
    let mut last_net_err: &'static str = "";
    let mut ap_active = false;
    let mut net_fail_count: u8 = 0;
    let mut scanned_ssids: Vec<(String, i8)> = Vec::new();

    // Render initial screen immediately BEFORE Wi-Fi PHY init so both battery boot
    // and SoftAP boot always refresh the e-ink display cleanly with zero RF load/IRQs.
    let boot_screen = if cfg.is_configured() {
        Screen::Home
    } else {
        Screen::Wifi
    };
    let pre_refreshed_screen = Some(boot_screen);
    {
        let boot_ctx = RenderContext {
            reading,
            now: None,
            weather: None,
            city: if cfg.has_city() { cfg.city_str() } else { "" },
            wifi_status,
            vbat_mv,
            last_net_err,
        };
        let _ = display.refresh(&mut epd, boot_screen, &boot_ctx, vbat_mv, true);
    }

    // Blue LED ON during Wi-Fi init and initial sync/SoftAP startup.
    led.set_low();
    // Wi-Fi controller + STA/AP embassy-net stacks.
    let mut wifi = WifiController::new(peripherals.WIFI, Default::default())
        .expect("init WifiController");
    let sta_iface = Interface::station();
    let ap_iface = Interface::access_point();

    static STA_RES: StaticCell<StackResources<4>> = StaticCell::new();
    let (sta_stack, sta_runner) = embassy_net::new(
        sta_iface,
        embassy_net::Config::dhcpv4(Default::default()),
        STA_RES.init(StackResources::new()),
        0x4E4A_0001,
    );
    static AP_RES: StaticCell<StackResources<8>> = StaticCell::new();
    let ap_net_cfg = embassy_net::Config::ipv4_static(StaticConfigV4 {
        address: Ipv4Cidr::new(Ipv4Address::new(192, 168, 4, 1), 24),
        gateway: Some(Ipv4Address::new(192, 168, 4, 1)),
        dns_servers: Default::default(),
    });
    let (ap_stack, ap_runner) = embassy_net::new(
        ap_iface,
        ap_net_cfg,
        AP_RES.init(StackResources::new()),
        0x4E4A_0002,
    );

    spawner.spawn(sta_net_task(sta_runner).expect("spawn sta"));
    spawner.spawn(ap_net_task(ap_runner).expect("spawn ap"));
    spawner.spawn(ap_dhcp_task(ap_stack).expect("spawn dhcp"));
    spawner.spawn(ap_dns_task(ap_stack).expect("spawn dns"));
    spawner.spawn(ap_http_task(ap_stack).expect("spawn http 1"));
    spawner.spawn(ap_http_task(ap_stack).expect("spawn http 2"));

    let mut screen = if cfg.is_configured() {
        match run_net_sync(&mut wifi, sta_stack, &mut cfg, vbat_mv).await {
            Ok(res) => {
                if res.config_updated {
                    store.save(&mut cfg, FIRMWARE_BUILD_ID);
                }
                if let Some(ts) = res.unix_secs {
                    clock_anchor = Some((ts, Instant::now()));
                }
                if res.weather.is_some() {
                    weather = res.weather;
                }
                wifi_status = WifiStatus::Connected;
                Screen::Home
            }
            Err(e) => {
                println!("[BOOT] Initial sync failed ({e}) -> auto-entering Wifi provisioning");
                wifi_status = WifiStatus::ConnectFailed;
                last_net_err = e;
                scanned_ssids = start_softap(&mut wifi).await;
                update_portal_state(
                    reading,
                    &scanned_ssids,
                    cfg.ssid_str(),
                    !cfg.pass_str().is_empty(),
                    cfg.city_str(),
                    cfg.lat_e4,
                    cfg.lon_e4,
                    vbat_mv,
                    last_net_err,
                );
                ap_active = true;
                Screen::Wifi
            }
        }
    } else {
        println!("[BOOT] No saved Wi-Fi config -> auto-entering Wifi provisioning");
        scanned_ssids = start_softap(&mut wifi).await;
        update_portal_state(
            reading,
            &scanned_ssids,
            cfg.ssid_str(),
            !cfg.pass_str().is_empty(),
            cfg.city_str(),
            cfg.lat_e4,
            cfg.lon_e4,
            vbat_mv,
            last_net_err,
        );
        ap_active = true;
        Screen::Wifi
    };
    led.set_high();

    let ctx = RenderContext {
        reading,
        now: current_datetime(clock_anchor),
        weather: weather.as_ref(),
        city: if cfg.has_city() { cfg.city_str() } else { "" },
        wifi_status,
        vbat_mv,
        last_net_err,
    };
    let force_initial_full = pre_refreshed_screen != Some(screen);
    let mut screen_shown_at = if pre_refreshed_screen == Some(screen) && screen == Screen::Wifi {
        Instant::now()
    } else {
        display.refresh(&mut epd, screen, &ctx, vbat_mv, force_initial_full)
    };
    let mut last_sensor_at = Instant::now();
    let mut last_net_at = Instant::now();
    let mut portal_poll_ticks: u32 = 0;

    loop {
        let cal_ev = cal_state.poll(btn_cal.is_low());
        let fcst_ev = fcst_state.poll(btn_fcst.is_low());

        let mut next_screen = screen;
        let mut force_full = false;
        let mut do_net_sync = false;

        match cal_ev {
            ButtonEvent::ShortPress => {
                next_screen = if screen == Screen::Calendar {
                    Screen::Home
                } else {
                    Screen::Calendar
                };
                println!("[BTN] BTN_CAL short -> {}", next_screen.name());
            }
            ButtonEvent::LongPress => {
                next_screen = if screen == Screen::Wifi {
                    Screen::Home
                } else {
                    Screen::Wifi
                };
                println!("[BTN] BTN_CAL long -> {}", next_screen.name());
            }
            ButtonEvent::None => {}
        }

        match fcst_ev {
            ButtonEvent::ShortPress => {
                next_screen = if screen == Screen::Forecast {
                    Screen::Home
                } else {
                    Screen::Forecast
                };
                println!("[BTN] BTN_FCST short -> {}", next_screen.name());
            }
            ButtonEvent::LongPress => {
                force_full = true;
                do_net_sync = cfg.is_configured();
                println!("[BTN] BTN_FCST long -> force refresh + sync={do_net_sync}");
            }
            ButtonEvent::None => {}
        }

        // Toggle SoftAP when entering/leaving Wifi screen.
        if next_screen == Screen::Wifi && !ap_active {
            wifi_status = WifiStatus::Waiting;
            scanned_ssids = start_softap(&mut wifi).await;
            update_portal_state(
                reading,
                &scanned_ssids,
                cfg.ssid_str(),
                !cfg.pass_str().is_empty(),
                cfg.city_str(),
                cfg.lat_e4,
                cfg.lon_e4,
                vbat_mv,
                last_net_err,
            );
            ap_active = true;
        } else if next_screen != Screen::Wifi && ap_active && cfg.is_configured() {
            ap_active = false;
        }

        if next_screen != screen || force_full {
            screen = next_screen;
            let (nr, nv) = sample_sensors(&mut sht40, &mut adc1, &mut vbat_pin, &mut delay);
            reading = nr;
            vbat_mv = nv;
            last_sensor_at = Instant::now();

            if do_net_sync {
                ap_active = false;
                led.set_low();
                let sync_res = run_net_sync(&mut wifi, sta_stack, &mut cfg, vbat_mv).await;
                led.set_high();
                match sync_res {
                    Ok(res) => {
                        net_fail_count = 0;
                        last_net_err = "";
                        if res.config_updated {
                            store.save(&mut cfg, FIRMWARE_BUILD_ID);
                        }
                        if let Some(ts) = res.unix_secs {
                            clock_anchor = Some((ts, Instant::now()));
                        }
                        if res.weather.is_some() {
                            weather = res.weather;
                        }
                    }
                    Err(e) => {
                        last_net_err = e;
                    }
                }
                last_net_at = Instant::now();
            }

            let ctx = RenderContext {
                reading,
                now: current_datetime(clock_anchor),
                weather: weather.as_ref(),
                city: if cfg.has_city() { cfg.city_str() } else { "" },
                wifi_status,
                vbat_mv,
                last_net_err,
            };
            screen_shown_at = display.refresh(&mut epd, screen, &ctx, vbat_mv, force_full);
        }

        // Auto-return from Calendar/Forecast strictly after page finishes appearing!
        if matches!(screen, Screen::Calendar | Screen::Forecast)
            && screen_shown_at.elapsed().as_secs() >= SUB_SCREEN_AUTO_HOME_SECS
        {
            println!("[UI] Auto-return to Home after {SUB_SCREEN_AUTO_HOME_SECS}s on screen");
            screen = Screen::Home;
            let ctx = RenderContext {
                reading,
                now: current_datetime(clock_anchor),
                weather: weather.as_ref(),
                city: if cfg.has_city() { cfg.city_str() } else { "" },
                wifi_status,
                vbat_mv,
                last_net_err,
            };
            screen_shown_at = display.refresh(&mut epd, screen, &ctx, vbat_mv, false);
        }

        // 1-minute SHT40 + VBAT poll (fast partial refresh only on visible delta).
        if last_sensor_at.elapsed().as_secs() >= SENSOR_SAMPLE_INTERVAL_SECS {
            last_sensor_at = Instant::now();
            let (nr, nv) = sample_sensors(&mut sht40, &mut adc1, &mut vbat_pin, &mut delay);
            if reading_changed(reading, nr) && matches!(screen, Screen::Home | Screen::Wifi) {
                reading = nr;
                vbat_mv = nv;
                if ap_active {
                    update_portal_state(
                        reading,
                        &scanned_ssids,
                        cfg.ssid_str(),
                        !cfg.pass_str().is_empty(),
                        cfg.city_str(),
                        cfg.lat_e4,
                        cfg.lon_e4,
                        vbat_mv,
                        last_net_err,
                    );
                }
                let ctx = RenderContext {
                    reading,
                    now: current_datetime(clock_anchor),
                    weather: weather.as_ref(),
                    city: if cfg.has_city() { cfg.city_str() } else { "" },
                    wifi_status,
                    vbat_mv,
                    last_net_err,
                };
                screen_shown_at = display.refresh(&mut epd, screen, &ctx, vbat_mv, false);
            } else {
                reading = nr;
                vbat_mv = nv;
            }
        }

        // Day (15 min) / Night 00:00–05:00 (30 min) network sync.
        if cfg.is_configured() && !ap_active {
            let hour = current_datetime(clock_anchor).map(|d| d.hour).unwrap_or(12);
            let interval = net_sync_interval_secs(hour);
            if last_net_at.elapsed().as_secs() >= interval {
                last_net_at = Instant::now();
                led.set_low();
                let sync_res = run_net_sync(&mut wifi, sta_stack, &mut cfg, vbat_mv).await;
                led.set_high();
                match sync_res {
                    Ok(res) => {
                        net_fail_count = 0;
                        last_net_err = "";
                        if res.config_updated {
                            store.save(&mut cfg, FIRMWARE_BUILD_ID);
                        }
                        if let Some(ts) = res.unix_secs {
                            clock_anchor = Some((ts, Instant::now()));
                        }
                        if res.weather.is_some() {
                            weather = res.weather;
                        }
                        wifi_status = WifiStatus::Connected;
                        if screen == Screen::Home {
                            let ctx = RenderContext {
                                reading,
                                now: current_datetime(clock_anchor),
                                weather: weather.as_ref(),
                                city: if cfg.has_city() { cfg.city_str() } else { "" },
                                wifi_status,
                                vbat_mv,
                                last_net_err,
                            };
                            screen_shown_at = display.refresh(&mut epd, screen, &ctx, vbat_mv, false);
                        }
                    }
                    Err(e) => {
                        net_fail_count = net_fail_count.saturating_add(1);
                        last_net_err = e;
                        println!(
                            "[NET] Sync failed ({e}) [{net_fail_count}/{NET_FAIL_TO_WIFI_COUNT}]"
                        );
                        if net_fail_count >= NET_FAIL_TO_WIFI_COUNT {
                            wifi_status = WifiStatus::ConnectFailed;
                            scanned_ssids = start_softap(&mut wifi).await;
                            update_portal_state(
                                reading,
                                &scanned_ssids,
                                cfg.ssid_str(),
                                !cfg.pass_str().is_empty(),
                                cfg.city_str(),
                                cfg.lat_e4,
                                cfg.lon_e4,
                                vbat_mv,
                                last_net_err,
                            );
                            ap_active = true;
                            screen = Screen::Wifi;
                            let ctx = RenderContext {
                                reading,
                                now: current_datetime(clock_anchor),
                                weather: weather.as_ref(),
                                city: if cfg.has_city() { cfg.city_str() } else { "" },
                                wifi_status,
                                vbat_mv,
                                last_net_err,
                            };
                            screen_shown_at = display.refresh(&mut epd, screen, &ctx, vbat_mv, true);
                        }
                    }
                }
            }
        }

        // Cooperative SoftAP HTTP config portal check (every ~100 ms).
        if ap_active {
            portal_poll_ticks = portal_poll_ticks.saturating_add(1);
            if portal_poll_ticks >= 5 {
                portal_poll_ticks = 0;
                if let Some(sub) = take_portal_submission() {
                    println!(
                        "[AP] Received config: ssid='{}', city='{}', lat={}, lon={}, pw_empty={}, clear_pass={}",
                        sub.ssid, sub.city, sub.lat_e4, sub.lon_e4, sub.password.is_empty(), sub.clear_pass
                    );
                    let same_ssid = sub.ssid == cfg.ssid_str();
                    cfg.set_ssid(&sub.ssid);
                    if sub.clear_pass {
                        cfg.set_pass("");
                    } else if !sub.password.is_empty() || !same_ssid {
                        cfg.set_pass(&sub.password);
                    }
                    if sub.city.is_empty() {
                        cfg.clear_city();
                    } else {
                        cfg.set_city(&sub.city);
                        cfg.lat_e4 = sub.lat_e4;
                        cfg.lon_e4 = sub.lon_e4;
                    }
                    wifi_status = WifiStatus::Connecting;
                    let ctx = RenderContext {
                        reading,
                        now: current_datetime(clock_anchor),
                        weather: weather.as_ref(),
                        city: if cfg.has_city() { cfg.city_str() } else { "" },
                        wifi_status,
                        vbat_mv,
                        last_net_err,
                    };
                    let _ = display.refresh(&mut epd, Screen::Wifi, &ctx, vbat_mv, false);

                    ap_active = false;
                    led.set_low();
                    let sync_res = run_net_sync(&mut wifi, sta_stack, &mut cfg, vbat_mv).await;
                    led.set_high();
                    match sync_res {
                        Ok(res) => {
                            store.save(&mut cfg, FIRMWARE_BUILD_ID);
                            net_fail_count = 0;
                            last_net_err = "";
                            if let Some(ts) = res.unix_secs {
                                clock_anchor = Some((ts, Instant::now()));
                            }
                            if res.weather.is_some() {
                                weather = res.weather;
                            }
                            wifi_status = WifiStatus::Connected;
                            screen = Screen::Home;
                            last_net_at = Instant::now();
                            let ctx = RenderContext {
                                reading,
                                now: current_datetime(clock_anchor),
                                weather: weather.as_ref(),
                                city: if cfg.has_city() { cfg.city_str() } else { "" },
                                wifi_status,
                                vbat_mv,
                                last_net_err,
                            };
                            screen_shown_at =
                                display.refresh(&mut epd, Screen::Home, &ctx, vbat_mv, true);
                        }
                        Err(e) => {
                            println!("[AP] STA connect failed after portal save: {e}");
                            wifi_status = WifiStatus::ConnectFailed;
                            last_net_err = e;
                            scanned_ssids = start_softap(&mut wifi).await;
                            update_portal_state(
                                reading,
                                &scanned_ssids,
                                cfg.ssid_str(),
                                !cfg.pass_str().is_empty(),
                                cfg.city_str(),
                                cfg.lat_e4,
                                cfg.lon_e4,
                                vbat_mv,
                                last_net_err,
                            );
                            ap_active = true;
                            screen = Screen::Wifi;
                            let ctx = RenderContext {
                                reading,
                                now: current_datetime(clock_anchor),
                                weather: weather.as_ref(),
                                city: if cfg.has_city() { cfg.city_str() } else { "" },
                                wifi_status,
                                vbat_mv,
                                last_net_err,
                            };
                            screen_shown_at =
                                display.refresh(&mut epd, Screen::Wifi, &ctx, vbat_mv, false);
                        }
                    }
                }
            }
        }

        Timer::after_millis(BUTTON_POLL_INTERVAL_MS).await;
    }
}
