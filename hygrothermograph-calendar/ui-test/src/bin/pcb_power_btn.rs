#![no_std]
#![no_main]

use esp_alloc as _;
use esp_alloc::heap_allocator;
use esp_hal::analog::adc::{Adc, AdcCalCurve, AdcConfig, Attenuation};
use esp_hal::delay::Delay;
use esp_hal::gpio::{Input, InputConfig, Pull};
use esp_hal::main;
use esp_hal::peripherals::ADC1;
use esp_println::println;
use pain as _;

esp_bootloader_esp_idf::esp_app_desc!();

const POLL_MS: u32 = 20;
const REPORT_TICKS: u32 = 50; // 50 * 20 ms = 1000 ms
const ADC_SAMPLES: u32 = 8;

#[main]
fn main() -> ! {
    heap_allocator!(size: 64 * 1024);
    app();
}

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

fn level_str(is_high: bool) -> &'static str {
    if is_high { "HIGH" } else { "LOW" }
}

fn app() -> ! {
    let peripherals = esp_hal::init(esp_hal::Config::default());
    let delay = Delay::new();

    // Give espflash monitor on USB-Serial/JTAG time to attach after reset.
    delay.delay_millis(1_500);
    println!("=== PCB Button & VBAT_ADC Bring-up Test ===");

    // Buttons have external 100 kOhm pull-ups (R6/R7) and 100 nF debounce caps (C4/C5).
    // Use Pull::None so the external pull-up resistors are genuinely verified.
    let btn_cal = Input::new(
        peripherals.GPIO0,
        InputConfig::default().with_pull(Pull::None),
    );
    let btn_fcst = Input::new(
        peripherals.GPIO1,
        InputConfig::default().with_pull(Pull::None),
    );

    // VBAT_ADC on GPIO3 via R13/R14 = 470k/470k (1:1 divider, VBAT = 2 * V_ADC).
    let mut adc_cfg = AdcConfig::new();
    let mut vbat_pin = adc_cfg
        .enable_pin_with_cal::<_, AdcCalCurve<ADC1<'_>>>(peripherals.GPIO3, Attenuation::_11dB);
    let mut adc1 = Adc::new(peripherals.ADC1, adc_cfg);

    let mut prev_cal = btn_cal.is_high();
    let mut prev_fcst = btn_fcst.is_high();
    let init_adc_mv = read_adc_mv(&mut adc1, &mut vbat_pin, &delay);
    let init_vbat_mv = init_adc_mv.saturating_mul(2);
    println!(
        "Initial | BTN_CAL (GPIO0): {} | BTN_FCST (GPIO1): {} | ADC: {init_adc_mv} mV | VBAT: {init_vbat_mv} mV",
        level_str(prev_cal),
        level_str(prev_fcst)
    );

    let mut tick: u32 = 0;
    let mut report_n: u32 = 1;
    loop {
        let cal = btn_cal.is_high();
        if cal != prev_cal {
            let state = if cal { "RELEASED" } else { "PRESSED" };
            println!("[EVENT] BTN_CAL (GPIO0) {state}");
            prev_cal = cal;
        }

        let fcst = btn_fcst.is_high();
        if fcst != prev_fcst {
            let state = if fcst { "RELEASED" } else { "PRESSED" };
            println!("[EVENT] BTN_FCST (GPIO1) {state}");
            prev_fcst = fcst;
        }

        tick = tick.saturating_add(1);
        if tick >= REPORT_TICKS {
            tick = 0;
            let adc_mv = read_adc_mv(&mut adc1, &mut vbat_pin, &delay);
            let vbat_mv = adc_mv.saturating_mul(2);
            let vbat_v = vbat_mv as f32 / 1000.0;
            println!(
                "[#{report_n}] CAL={} FCST={} | ADC={adc_mv} mV | VBAT={vbat_mv} mV ({vbat_v:.3} V)",
                level_str(cal),
                level_str(fcst)
            );
            report_n = report_n.saturating_add(1);
        }

        delay.delay_millis(POLL_MS);
    }
}
