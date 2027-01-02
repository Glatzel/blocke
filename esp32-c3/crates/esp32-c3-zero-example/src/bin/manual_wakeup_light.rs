#![no_std]
#![no_main]

use driver_ws2812::{RECOMMENDED_SPI_HZ, Ws2812, buffer_size, color_order};
use esp_alloc as _;
use esp_alloc::heap_allocator;
use esp_hal::delay::Delay;
use esp_hal::gpio::{Event, Input, InputConfig, Pull};
use esp_hal::rtc_cntl::sleep::RtcSleepConfig;
use esp_hal::spi::master::{Config as SpiConfig, Spi};
use esp_hal::time::Rate;
use esp_hal::{main, rtc_cntl};
use esp_println as _;
use mischief::WrapErr;
use pain as _;
use smart_leds::{RGB8, SmartLedsWrite, colors};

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

    //init led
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

    // config wakeup pin
    let mut wakeup_pin = Input::new(
        peripherals.GPIO9,
        InputConfig::default().with_pull(Pull::Up),
    );
    wakeup_pin.listen(Event::LowLevel);

    //init rtc
    let mut rtc = rtc_cntl::sleep::LowPower::new(peripherals.LPWR);
    let sleep_config = RtcSleepConfig::default();

    loop {
        clerk::info!("Wakeup.");
        delay.delay_micros(80); //for led reset
        led.write([colors::GREEN])?;
        delay.delay_millis(5000);
        led.write([colors::RED])?;
        clerk::info!("Sleep.");
        rtc.sleep_light(sleep_config);
        while wakeup_pin.is_low() {
            core::hint::spin_loop();
        }
    }
}
