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
use esp_hal::time::{Instant, Rate};
use esp_println::println;
use pain as _;

esp_bootloader_esp_idf::esp_app_desc!();

const STEP_DELAY_MS: u32 = 1_500;
/// Confirmed hardware orientation: front face toward viewer, FPC ribbon on the right.
const ROTATION: Rotation = Rotation::LandscapeFpcRight;

#[main]
fn main() -> ! {
    heap_allocator!(size: 64 * 1024);
    if let Err(e) = app() {
        println!("ERROR: {e}");
    }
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

    // Give espflash monitor on USB-Serial/JTAG time to attach after reset.
    delay.delay_millis(1_500);
    println!("=== PCB E-Ink Bring-up Test (GDEY027T91 / SSD1680) ===");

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
    let mut rst = Output::new(peripherals.GPIO7, Level::High, OutputConfig::default());
    let mut busy = Input::new(
        peripherals.GPIO10,
        InputConfig::default().with_pull(Pull::None),
    );

    // 3-state probe on BUSY (GPIO10) to detect floating/open vs actively driven.
    let busy_none = busy.is_high();
    busy.apply_config(&InputConfig::default().with_pull(Pull::Up));
    delay.delay_millis(2);
    let busy_up = busy.is_high();
    busy.apply_config(&InputConfig::default().with_pull(Pull::Down));
    delay.delay_millis(2);
    let busy_down = busy.is_high();
    busy.apply_config(&InputConfig::default().with_pull(Pull::None));
    delay.delay_millis(2);
    println!("BUSY probe: none={busy_none}, pull_up={busy_up}, pull_down={busy_down}");

    // Manual RST pulse check to see if SSD1680 asserts BUSY after reset.
    rst.set_low();
    delay.delay_millis(10);
    let busy_during_rst = busy.is_high();
    rst.set_high();
    let mut high_samples: u32 = 0;
    let mut first_high_idx: Option<u32> = None;
    let mut last_high_idx: Option<u32> = None;
    for i in 0u32..500 {
        if busy.is_high() {
            high_samples = high_samples.saturating_add(1);
            if first_high_idx.is_none() {
                first_high_idx = Some(i);
            }
            last_high_idx = Some(i);
        }
        delay.delay_micros(200);
    }
    println!(
        "RST pulse check: busy_during_rst={busy_during_rst}, high_samples={high_samples}/500, first={first_high_idx:?}, last={last_high_idx:?}, final_high={}",
        busy.is_high()
    );

    let spi_dev =
        ExclusiveDevice::new(spi_bus, cs, delay).map_err(|e| mischief::mischief!("{e}"))?;
    let mut epd = Ssd1680::new_gdey027t91(spi_dev, dc, rst, busy, delay);

    let mut landscape = [0xFFu8; GDEY027T91_BUFFER_LEN];
    let mut native = [0xFFu8; GDEY027T91_BUFFER_LEN];
    build_test_pattern(&mut landscape);
    pack_landscape_frame_into(&landscape, PanelSpec::GDEY027T91, ROTATION, &mut native);

    println!("Step 1/4: epd.init()...");
    let t = Instant::now();
    epd.init().map_err(|e| mischief::mischief!("{e}"))?;
    println!("  init Ok ({} ms)", t.elapsed().as_millis());

    let mut cycle: u32 = 1;
    loop {
        println!("[cycle {cycle}] clear White...");
        let t = Instant::now();
        epd.clear(Color::White)
            .map_err(|e| mischief::mischief!("{e}"))?;
        println!("[cycle {cycle}] white Ok ({} ms)", t.elapsed().as_millis());
        delay.delay_millis(STEP_DELAY_MS);

        println!("[cycle {cycle}] clear Black...");
        let t = Instant::now();
        epd.clear(Color::Black)
            .map_err(|e| mischief::mischief!("{e}"))?;
        println!("[cycle {cycle}] black Ok ({} ms)", t.elapsed().as_millis());
        delay.delay_millis(STEP_DELAY_MS);

        println!("[cycle {cycle}] display test pattern...");
        let t = Instant::now();
        epd.display_frame(&native)
            .map_err(|e| mischief::mischief!("{e}"))?;
        println!(
            "[cycle {cycle}] pattern Ok ({} ms)",
            t.elapsed().as_millis()
        );
        delay.delay_millis(STEP_DELAY_MS);

        cycle = cycle.saturating_add(1);
    }
}
