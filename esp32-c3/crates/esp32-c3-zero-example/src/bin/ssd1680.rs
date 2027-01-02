#![no_std]
#![no_main]

use driver_ssd1680::{
    Color, GDEY027T91_BUFFER_LEN, PanelSpec, Rotation, Ssd1680, pack_landscape_frame_into,
};
use embedded_hal_bus::spi::ExclusiveDevice;
use esp_alloc as _;
use esp_alloc::heap_allocator;
use esp_hal::delay::Delay;
use esp_hal::gpio::{Input, InputConfig, Level, Output, OutputConfig, Pull};
use esp_hal::main;
use esp_hal::spi::Mode;
use esp_hal::spi::master::{Config as SpiConfig, Spi};
use esp_hal::time::Rate;
use esp_println::println;
use pain as _;

esp_bootloader_esp_idf::esp_app_desc!();

const MAX_CYCLES: u32 = 3;
const STEP_DELAY_MS: u32 = 2_000;
/// Confirmed hardware orientation: front face toward viewer, FPC ribbon on the
/// right.
const ROTATION: Rotation = Rotation::LandscapeFpcRight;

#[main]
fn main() -> ! {
    heap_allocator!(size: 64 * 1024);
    app().unwrap();
    loop {
        riscv::asm::wfi();
    }
}

/// Builds a lightweight procedural 264x176 test frame (border, crosshair, and
/// corner blocks) to verify orientation and alignment without bundling `.bin`
/// assets.
fn build_test_pattern(out: &mut [u8; GDEY027T91_BUFFER_LEN]) {
    const W: usize = 264;
    const H: usize = 176;
    const BPR: usize = W / 8;

    out.fill(0xFF);
    let mut set_black = |x: usize, y: usize| {
        out[y * BPR + (x / 8)] &= !(1u8 << (7 - (x % 8)));
    };

    // Outer 2 px border.
    for x in 0..W {
        set_black(x, 0);
        set_black(x, 1);
        set_black(x, H - 2);
        set_black(x, H - 1);
    }
    for y in 0..H {
        set_black(0, y);
        set_black(1, y);
        set_black(W - 2, y);
        set_black(W - 1, y);
    }

    // Center crosshair.
    for x in 0..W {
        set_black(x, H / 2);
    }
    for y in 0..H {
        set_black(W / 2, y);
    }

    // Solid top-left marker (identifies upright orientation).
    for y in 8..28 {
        for x in 8..48 {
            set_black(x, y);
        }
    }

    // Bottom-right checkerboard strip.
    for y in (H - 36)..(H - 8) {
        for x in (W - 64)..(W - 8) {
            if ((x / 8) + (y / 8)) % 2 == 0 {
                set_black(x, y);
            }
        }
    }
}

fn app() -> mischief::Result<()> {
    let peripherals = esp_hal::init(esp_hal::Config::default());
    let delay = Delay::new();

    // GDEY027T91 on SPI2: SCK = GPIO4, MOSI = GPIO5, CS = GPIO2, DC = GPIO6,
    // RST = GPIO7, BUSY = GPIO10.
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

    let mut landscape = [0xFFu8; GDEY027T91_BUFFER_LEN];
    let mut native = [0xFFu8; GDEY027T91_BUFFER_LEN];
    build_test_pattern(&mut landscape);
    pack_landscape_frame_into(&landscape, PanelSpec::GDEY027T91, ROTATION, &mut native);

    println!("Initializing SSD1680 (GDEY027T91)...");
    epd.init().map_err(|e| mischief::mischief!("{e}"))?;

    for cycle in 1..=MAX_CYCLES {
        println!("Cycle {cycle}/{MAX_CYCLES}: white");
        epd.clear(Color::White)
            .map_err(|e| mischief::mischief!("{e}"))?;
        delay.delay_millis(STEP_DELAY_MS);

        println!("Cycle {cycle}/{MAX_CYCLES}: black");
        epd.clear(Color::Black)
            .map_err(|e| mischief::mischief!("{e}"))?;
        delay.delay_millis(STEP_DELAY_MS);

        println!("Cycle {cycle}/{MAX_CYCLES}: test pattern");
        epd.display_frame(&native)
            .map_err(|e| mischief::mischief!("{e}"))?;
        delay.delay_millis(STEP_DELAY_MS);
    }

    epd.sleep().map_err(|e| mischief::mischief!("{e}"))?;
    println!("Done: {MAX_CYCLES} cycles complete. Display asleep.");
    Ok(())
}
