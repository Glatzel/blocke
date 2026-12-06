#![no_std]
#![no_main]

use core::cell::RefCell;
use core::fmt::Write;

use driver_i2c_char_lcd::{CharLcd, DisplaySize};
use driver_sht4x::{Precision, Sht4x};
use embedded_hal_bus::i2c as i2c_bus;
use esp_alloc as _;
use esp_alloc::heap_allocator;
use esp_hal::delay::Delay;
use esp_hal::gpio::{Event, Input, InputConfig, Level, Output, OutputConfig, Pull};
use esp_hal::i2c::master::{Config, I2c};
use esp_hal::rtc_cntl::sleep::RtcSleepConfig;
use esp_hal::{main, rtc_cntl};
use mischief::{IntoMischief, WrapErr};
use pain as _;
esp_bootloader_esp_idf::esp_app_desc!();
use esp_println as _;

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
    let mut delay = Delay::new();

    // enable TXS0108
    let _oe = Output::new(peripherals.GPIO2, Level::High, OutputConfig::default());

    //init i2c
    let i2c0 = I2c::new(peripherals.I2C0, Config::default())
        .map_err(|e| mischief::mischief!("{e}"))?
        .with_sda(peripherals.GPIO0)
        .with_scl(peripherals.GPIO1);
    let i2c_ref_cell = RefCell::new(i2c0);

    // config wakeup pin
    let config = InputConfig::default().with_pull(Pull::Up);
    let mut wakeup_pin = Input::new(peripherals.GPIO9, config);
    wakeup_pin.listen(Event::LowLevel);

    //init rtc
    let mut rtc = rtc_cntl::sleep::LowPower::new(peripherals.LPWR);
    let sleep_config = RtcSleepConfig::default();

    // init lcd1602
    let mut lcd = CharLcd::new_pcf8574(
        i2c_bus::RefCellDevice::new(&i2c_ref_cell),
        DisplaySize::Lcd16x2,
        delay,
    );
    lcd.init()
        .into_mischief()
        .wrap_err("Failed to initialize LCD")?;

    //init SHT40
    let mut sht40 = Sht4x::new(i2c_bus::RefCellDevice::new(&i2c_ref_cell));
    let _serial = sht40.serial_number(&mut delay);

    lcd.write_str("Hello !")
        .into_mischief()
        .wrap_err("Failed to print initial message")?;
    delay.delay_millis(2000);
    lcd.clear()
        .into_mischief()
        .wrap_err("Failed to clear screen")?
        .home()
        .into_mischief()
        .wrap_err("Failed to set the cursor to the home position")?;

    loop {
        delay.delay_millis(500);
        lcd.set_backlight(true)
            .into_mischief()
            .wrap_err("Failed to enable backlight")?;

        if let Ok(measurement) = sht40.measure(Precision::Low, &mut delay) {
            let temperature: f32 = measurement.temperature_celsius().to_num();
            let humidity: f32 = measurement.humidity_percent().to_num();

            lcd.set_cursor(0, 0)
                .into_mischief()
                .wrap_err("Failed to set cursor to line 1")?;
            write!(lcd, "Temp: {temperature:.2}C   ")
                .map_err(|e| mischief::mischief!("{e}"))?;
            lcd.set_cursor(0, 1)
                .into_mischief()
                .wrap_err("Failed to set cursor to line 2")?;
            write!(lcd, "Hum:  {humidity:.2}%   ")
                .map_err(|e| mischief::mischief!("{e}"))?;
        }

        // wait 5s and sleep
        delay.delay_millis(5000);
        lcd.clear()
            .into_mischief()
            .wrap_err("Failed to clear screen")?
            .home()
            .into_mischief()
            .wrap_err("Failed to set the cursor to the home position")?
            .write_str("Fall Sleep......")
            .into_mischief()
            .wrap_err("Failed to show text")?;
        delay.delay_millis(500);
        lcd.set_backlight(false)
            .into_mischief()
            .wrap_err("Failed to disable backlight")?
            .clear()
            .into_mischief()
            .wrap_err("Failed to clear screen")?
            .home()
            .into_mischief()
            .wrap_err("Failed to set the cursor to the home position")?;
        rtc.sleep_light(sleep_config);
    }
}
