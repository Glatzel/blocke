# Implementation Plan

Five-phase plan for the waterproof portrait stem-mounted GPS + barometer e-ink bicycle speedometer.

## Phase 1: Worktree, Design Docs & KiCad Agent Setup (Complete)

- Create `.worktree/bike-speedometer` on branch `feat/bike-speedometer`.
- Configure repo-local KiCad 10 agent plugin (`.agents/plugins/kicad/` with `kicad-mcp-kipy` MCP + skill) and install JLCPCB KiCad plugins (`Fabrication Toolkit` + `KiCAD JLCPCB tools`).
- Create standalone `bike-speedometer/` folder with [README.md](README.md), [docs/bom.md](docs/bom.md), [docs/hardware.md](docs/hardware.md), and [docs/enclosure.md](docs/enclosure.md).

## Phase 2: PCB Design in KiCad 10 & Enclosure Draft (Complete)

Design and order the PCB first so JLCPCB fabrication/SMT assembly runs in parallel with firmware development, and freeze the final routed GPIO pinout before coding:

- **Phase 2A (Complete):** Captured 50-component soldering-iron-friendly hierarchical schematic (`power.kicad_sch`, `mcu_sensors.kicad_sch`, `epd_boost.kicad_sch`) with `Waveshare ESP32-C3-Zero` 2×9P, 0805 passives, 6P USB-C, `TP4056`, dual-Schottky `VSYS` OR-ing, `1×4P` barometer header, `ATGM336H-5N31` + `AO3401A` switch, and `FPC-05F-24PH20` + `SSD1680` boost; passed `kicad-cli sch erc` (`0` errors) and verified 100% netlist parity.
- **Phase 2B (Complete):** Laid out all 50 footprints (49 on `F.Cu`, `SW1` centered on `B.Cu` chin), 4× M2.0 NPTH mounting holes (`MH1`–`MH4`), `U5` EPAD thermal via (`47/71 mil`), and `ESP32-C3-Zero` antenna `rule_area` (`copperpour not_allowed`) keepouts on the `34 × 66 mm` 2-layer PCB; routed all nets (`0` unconnected items), filled `F.Cu`/`B.Cu` `GND` zones, passed `kicad-cli pcb drc` (`0` errors), and froze mechanical coordinates in [docs/hardware.md](docs/hardware.md).
- **Phase 2C (Complete):** Generated parametric `BottomTub`, `TopBezel`, `ButtonCap`, and `assembly` CAD models from [enclosure/scripts/](enclosure/scripts/) in **SolidCraft**, verified clearances via multi-view & cross-section snapshots, and updated [docs/enclosure.md](docs/enclosure.md) (generated `.sc`, `.step`, and `.stl` binaries are gitignored).

## Phase 3: Reusable Drivers (`driver/crates/`)

Create host-testable `no_std` (+ `alloc` via `mischief-api`) `embedded-hal` v1.0 drivers in the root `driver/` workspace, supporting `async` and `defmt` feature flags:

1. **`driver/crates/driver-dps310`**:
   - I2C driver supporting both Goertek `SPL06-001` and Infineon `DPS310` (register-compatible).
   - Reads calibration coefficients (`0x10..=0x21`), configures `PRS_CFG`, `TMP_CFG`, and `MEAS_CFG`.
   - Computes compensated pressure (Pa) and temperature (°C) using datasheet scaling factors.
   - Host unit tests with mock I2C transactions.

2. **`driver/crates/driver-ssd1680`**:
   - SPI driver for 2.13" 122×250 portrait B&W e-ink panels (`SSD1680` controller, e.g. GDEY0213B74) using SPI + `DC`, `RST`, and `BUSY` pins.
   - Supports full refresh, fast partial refresh (~0.3 s), and deep sleep (`0x10`).
   - Host unit tests with mock SPI/GPIO.

Verification commands (from `driver/`):

```bash
cargo +nightly fmt --check
cargo +stable clippy --workspace --no-deps -- -D warnings
cargo +stable clippy --workspace --features async --no-deps -- -D warnings
cargo +stable clippy --workspace --all-targets --features defmt -- -D warnings
cargo nextest run --workspace
cargo nextest run --workspace --features async
```

## Phase 4: Standalone Core Logic & UI (`bike-speedometer/crates/core`)

Create a `no_std`, host-testable crate inside `bike-speedometer/`:

- **NMEA parsing:** `rax-nmea` (`Glatzel/toolbox`) parsing `RMC`, `GGA`, and `VTG` sentences.
- **Speed:** Doppler speed over ground from `RMC`/`VTG` converted to `km/h`, with stationary jitter clamping (`< 1.5 km/h` -> `0.0 km/h`).
- **Distance:** Equirectangular/Haversine accumulation between consecutive fixes, gated by valid fix status, `HDOP <= 2.5`, minimum moving speed, and outlier jump rejection.
- **Cumulative elevation gain (`+m`):**
  - Convert `SPL06-001` pressure to relative altitude change via barometric formula.
  - Apply moving-average / IIR smoothing and a hysteresis deadband (~1.0–1.5 m) to reject wind gusts and sensor noise before accumulating positive climb.
  - Anchor/sanity-check baseline against GGA altitude when GPS fix quality is good.
- **Button FSM (`ButtonController`):** Debounced state machine detecting `PowerToggle` (hold 2 s), `ClearTrip` (double-press within ~400 ms), and `FullRefresh` (single short press).
- **Display renderer (`DisplayView`):** `embedded-graphics` `DrawTarget<Color = BinaryColor>` for `122×250` portrait rendering, verified with host unit tests.

Verification commands (from `bike-speedometer/`):

```bash
cargo nextest run -p bike-speedometer-core
```

## Phase 5: ESP32-C3 Firmware (`bike-speedometer/crates/firmware`)

Create a standalone ESP32-C3 binary crate inside `bike-speedometer/` targeting the frozen Phase 2 PCB pinout and matching the repo's `riscv32imc-unknown-none-elf` toolchain (Rust `1.100.1`, `esp-hal` 1.2.3, `esp-alloc`, `mischief`, `clerk`, `pain`):

- Initialize `UART1` (`GPIO20`/`GPIO21`) for `ATGM336H-5N31` NMEA stream.
- Initialize `I2C0` (`GPIO8`/`GPIO9`) for `SPL06-001` barometer breakout.
- Initialize `SPI2` (`GPIO4`/`GPIO5` + `GPIO2`/`GPIO6`/`GPIO7`/`GPIO1`) for `SSD1680` e-ink (`GPIO1` = `EPD_BUSY`, leaving `GPIO10` free for the Zero's WS2812 LED).
- Control `AO3401A` GNSS load switch via `GPIO0` (pull UART pins low/input before cutting power to prevent back-powering).
- Poll `GPIO3` button and configure RTC deep-sleep wakeup on `GPIO3` low level when powered off.
- Run 1 Hz partial e-ink updates with periodic full refresh every ~60 updates and on trip clear.

Verification commands (from `bike-speedometer/`):

```bash
cargo clippy -- -D warnings
cargo build --release
```
