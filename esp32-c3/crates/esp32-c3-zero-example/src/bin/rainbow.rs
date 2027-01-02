#![no_std]
#![no_main]
use driver_ws2812::{RECOMMENDED_SPI_HZ, Ws2812, buffer_size, color_order};
use esp_alloc::heap_allocator;
use esp_hal::delay::Delay;
use esp_hal::main;
use esp_hal::spi::master::{Config as SpiConfig, Spi};
use esp_hal::time::Rate;
use esp_println::println;
use mischief::WrapErr;
use pain as _;
use smart_leds::hsv::{Hsv, hsv2rgb};
use smart_leds::{RGB8, SmartLedsWrite, brightness};
esp_bootloader_esp_idf::esp_app_desc!();
#[main]
fn main() -> ! {
    heap_allocator!(size:64 * 1024);
    app().unwrap();
    loop {
        riscv::asm::wfi();
    }
}
fn app() -> mischief::Result<()> {
    let peripherals = esp_hal::init(esp_hal::Config::default());
    let delay = Delay::new();

    let mut led: Ws2812<_, { buffer_size::<RGB8>(1) }, RGB8, color_order::Rgb> = {
        let spi = Spi::new(
            peripherals.SPI2,
            SpiConfig::default().with_frequency(Rate::from_hz(RECOMMENDED_SPI_HZ)),
        )
        .map_err(|e| mischief::mischief!("{e:?}"))
        .wrap_err("Failed to initialize SPI2")?
        .with_mosi(peripherals.GPIO10);
        Ws2812::new(spi)
    };
    let level = 255;
    let mut hue: u8 = 0;
    loop {
        let color = hsv2rgb(Hsv {
            hue,
            sat: 255,
            val: 255,
        });

        led.write(brightness([color].into_iter(), level))?;
        delay.delay_millis(10);

        hue = hue.wrapping_add(1);
        if hue == 0 {
            println!("one rainbow cycle finished");
        }
    }
}
