#![no_std]
#![no_main]

use driver_sht4x::{Precision, Sht4x};
use driver_ssd1680::{
    GDEY027T91_BUFFER_LEN, PanelSpec, Rotation, Ssd1680, pack_landscape_frame_into,
};
use embedded_hal_bus::spi::ExclusiveDevice;
use esp_alloc as _;
use esp_alloc::heap_allocator;
use esp_hal::delay::Delay;
use esp_hal::gpio::{Input, InputConfig, Level, Output, OutputConfig, Pull};
use esp_hal::i2c::master::{Config as I2cConfig, I2c};
use esp_hal::main;
use esp_hal::spi::Mode;
use esp_hal::spi::master::{Config as SpiConfig, Spi};
use esp_hal::time::Rate;
use esp_println::println;
use pain as _;

esp_bootloader_esp_idf::esp_app_desc!();

const MAX_CYCLES: u32 = 3;
const SCREEN_INTERVAL_MS: u32 = 3_000;
/// Confirmed hardware orientation: front face toward viewer, FPC ribbon on the right.
const ROTATION: Rotation = Rotation::LandscapeFpcRight;

// Generated locally (gitignored) via:
//   pixi run --manifest-path hygrothermograph-calendar/pixi.toml export-frames
// When absent (e.g. clean CI checkouts), build.rs writes blank white placeholders.
const SCREENS: [(&str, &[u8; GDEY027T91_BUFFER_LEN]); 5] = [
    (
        "01-home-rain",
        include_bytes!(concat!(env!("OUT_DIR"), "/01_home_rain.bin")),
    ),
    (
        "02-home-clear",
        include_bytes!(concat!(env!("OUT_DIR"), "/02_home_clear.bin")),
    ),
    (
        "03-calendar",
        include_bytes!(concat!(env!("OUT_DIR"), "/03_calendar.bin")),
    ),
    (
        "04-forecast",
        include_bytes!(concat!(env!("OUT_DIR"), "/04_forecast.bin")),
    ),
    (
        "05-wifi",
        include_bytes!(concat!(env!("OUT_DIR"), "/05_wifi.bin")),
    ),
];

#[main]
fn main() -> ! {
    heap_allocator!(size: 64 * 1024);
    app().unwrap();
    loop {
        riscv::asm::wfi();
    }
}

fn app() -> mischief::Result<()> {
    let peripherals = esp_hal::init(esp_hal::Config::default());
    let mut delay = Delay::new();

    // SHT40 on I2C0: SDA = GPIO20, SCL = GPIO21.
    let i2c = I2c::new(peripherals.I2C0, I2cConfig::default())
        .map_err(|e| mischief::mischief!("{e}"))?
        .with_sda(peripherals.GPIO20)
        .with_scl(peripherals.GPIO21);
    let mut sht40 = Sht4x::new(i2c);

    // GDEY027T91 on SPI2: SCK = GPIO4, MOSI = GPIO5, CS = GPIO2, DC = GPIO6, RST = GPIO7, BUSY = GPIO10.
    let spi_bus = Spi::new(
        peripherals.SPI2,
        SpiConfig::default()
            .with_frequency(Rate::from_mhz(2))
            .with_mode(Mode::_0),
    )
    .map_err(|e| mischief::mischief!("{e}"))?
    .with_sck(peripherals.GPIO4)
    .with_mosi(peripherals.GPIO5);

    let cs = Output::new(peripherals.GPIO2, Level::High, OutputConfig::default());
    let dc = Output::new(peripherals.GPIO6, Level::Low, OutputConfig::default());
    let rst = Output::new(peripherals.GPIO7, Level::High, OutputConfig::default());
    let busy = Input::new(
        peripherals.GPIO10,
        InputConfig::default().with_pull(Pull::None),
    );

    let spi_dev =
        ExclusiveDevice::new(spi_bus, cs, delay).map_err(|e| mischief::mischief!("{e}"))?;
    let mut epd = Ssd1680::new_gdey027t91(spi_dev, dc, rst, busy, delay);
    let mut native_buf = [0xFFu8; GDEY027T91_BUFFER_LEN];

    println!("Initializing GDEY027T91 (SSD1680) for UI test...");
    epd.init().map_err(|e| mischief::mischief!("{e}"))?;

    for cycle in 1..=MAX_CYCLES {
        for (idx, (name, frame)) in SCREENS.iter().enumerate() {
            if let Ok(m) = sht40.measure(Precision::Low, &mut delay) {
                let temp: f32 = m.temperature_celsius().to_num();
                let hum: f32 = m.humidity_percent().to_num();
                println!(
                    "[cycle {cycle}/{MAX_CYCLES} | {}/5] {name} | SHT40: {temp:.2}°C, {hum:.2}%",
                    idx + 1
                );
            } else {
                println!("[cycle {cycle}/{MAX_CYCLES} | {}/5] {name}", idx + 1);
            }

            pack_landscape_frame_into(*frame, PanelSpec::GDEY027T91, ROTATION, &mut native_buf);
            epd.display_frame(&native_buf)
                .map_err(|e| mischief::mischief!("{e}"))?;
            delay.delay_millis(SCREEN_INTERVAL_MS);
        }
    }

    epd.sleep().map_err(|e| mischief::mischief!("{e}"))?;
    println!("UI test finished ({MAX_CYCLES} cycles). Display asleep.");
    Ok(())
}
