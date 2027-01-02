#![no_std]
#![no_main]

use driver_sht4x::{Address, Precision, Sht4x};
use esp_alloc as _;
use esp_alloc::heap_allocator;
use esp_hal::delay::Delay;
use esp_hal::i2c::master::{Config as I2cConfig, I2c};
use esp_hal::main;
use esp_println::println;
use pain as _;

esp_bootloader_esp_idf::esp_app_desc!();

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

    // Give espflash monitor on USB-Serial/JTAG time to attach after reset.
    delay.delay_millis(1_500);
    println!("=== PCB SHT40 Bring-up Test (SDA=GPIO20, SCL=GPIO21) ===");

    let mut i2c = I2c::new(peripherals.I2C0, I2cConfig::default())
        .map_err(|e| mischief::mischief!("{e}"))?
        .with_sda(peripherals.GPIO20)
        .with_scl(peripherals.GPIO21);

    println!("Scanning I2C bus (0x08..=0x77)...");
    let mut found_count: u8 = 0;
    let mut found_44 = false;
    let mut found_45 = false;
    let mut found_46 = false;

    for addr in 0x08u8..=0x77u8 {
        if i2c.write(addr, &[]).is_ok() {
            println!("  Found I2C device at 0x{addr:02X}");
            found_count = found_count.saturating_add(1);
            match addr {
                0x44 => found_44 = true,
                0x45 => found_45 = true,
                0x46 => found_46 = true,
                _ => {}
            }
        }
    }
    println!("I2C scan done: {found_count} device(s) found.");

    let address = if found_44 {
        Address::Address0x44
    } else if found_45 {
        Address::Address0x45
    } else if found_46 {
        Address::Address0x46
    } else {
        Address::Address0x44
    };
    let addr_hex = match address {
        Address::Address0x44 => 0x44u8,
        Address::Address0x45 => 0x45u8,
        Address::Address0x46 => 0x46u8,
    };
    println!("Using SHT4x address: 0x{addr_hex:02X}");

    let mut sht40 = Sht4x::new_with_address(i2c, address);

    match sht40.soft_reset(&mut delay) {
        Ok(()) => println!("SHT40 soft_reset: Ok"),
        Err(e) => println!("SHT40 soft_reset: Err({e:?})"),
    }

    match sht40.serial_number(&mut delay) {
        Ok(serial) => println!("SHT40 serial_number: 0x{serial:08X}"),
        Err(e) => println!("SHT40 serial_number: Err({e:?})"),
    }

    let mut n: u32 = 1;
    loop {
        match sht40.measure(Precision::High, &mut delay) {
            Ok(m) => {
                let temp: f32 = m.temperature_celsius().to_num();
                let hum: f32 = m.humidity_percent().to_num();
                println!("[#{n}] Temp: {temp:.2} C | Hum: {hum:.2} %");
            }
            Err(e) => {
                println!("[#{n}] SHT40 measure error: {e:?}");
            }
        }
        n = n.saturating_add(1);
        delay.delay_millis(1_000);
    }
}
