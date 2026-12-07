# Implementation Plan

Five-phase plan for the waterproof portrait stem-mounted GPS + barometer e-ink bicycle speedometer.

## Phase 1: Worktree, Design Docs & KiCad Agent Setup (Complete)

- Create `.worktree/bike-speedometer` on branch `feat/bike-speedometer`.
- Configure repo-local KiCad 10 agent plugin (`.agents/plugins/kicad/` with `kicad-mcp-kipy` MCP + skill) and install JLCPCB KiCad plugins (`Fabrication Toolkit` + `KiCAD JLCPCB tools`).
- Create standalone `bike-speedometer/` folder with [README.md](README.md), [docs/bom.md](docs/bom.md), [docs/hardware.md](docs/hardware.md), and [docs/enclosure.md](docs/enclosure.md).

## Phase 2: PCB Design in KiCad 10 & Enclosure Draft (Pending Pre-Fab Fixes)

Design and order the PCB first so JLCPCB fabrication/SMT assembly runs in parallel with firmware development, and freeze the final routed GPIO pinout before coding:

- **Phase 2A (Complete):** Captured 50-component soldering-iron-friendly single-sheet schematic (`eda/bike-speedometer.kicad_sch`) with `Waveshare ESP32-C3-Zero` 2×9P, 0805 passives, 6P USB-C, `TP4056`, dual-Schottky `VSYS` OR-ing, `1×4P` barometer header, `ATGM336H-5N31` + `AO3401A` switch, and `FPC-05F-24PH20` + `SSD1680` boost; passed `kicad-cli sch erc` (`0` errors) and verified 100% netlist parity.
- **Phase 2B (Complete):** Laid out all 50 footprints (49 on `F.Cu`, `SW1` centered on `B.Cu` chin), 4× M2.0 NPTH mounting holes (`MH1`–`MH4`), `U5` EPAD thermal via (`47/71 mil`), and `ESP32-C3-Zero` antenna `rule_area` (`copperpour not_allowed`) keepouts on the `34 × 66 mm` 2-layer PCB; routed all nets (`0` unconnected items), filled `F.Cu`/`B.Cu` `GND` zones, passed `kicad-cli pcb drc` (`0` errors), and froze mechanical coordinates in [docs/hardware.md](docs/hardware.md).
- **Phase 2C (Complete):** Generated parametric `BottomTub`, `TopBezel`, `ButtonCap`, and `assembly` CAD models from [enclosure/](enclosure/) (`*.json`) in **SolidCraft**, verified clearances via multi-view & cross-section snapshots, and updated [docs/enclosure.md](docs/enclosure.md) (generated `.sc`, `.step`, and `.stl` binaries are gitignored).

### Open Issues Before PCB / Enclosure Fabrication (Pending)

**Critical (Must fix before ordering PCB / 3D print):**

- [ ] **PCB mounting screw heads (`MH1`–`MH4`) collide with e-ink glass & `TopBezel`:** `M2.0` pan heads (`Ø 3.8–4.0 mm`, `H 1.3–1.6 mm`, `Z = 15.1..16.7 mm`) at `(±14.21, +25.99)` / `(±14.21, -27.35)` overlap all 4 corners of `GDEY0213B74` (`X ∈ [-14.6, +14.6]`, `Y ∈ [-27.5, +31.7]`, `Z = 15.1..16.1 mm`) by `2.39 mm` in X (`4.0 mm` / `2.15 mm` in Y) and extend outside `TopBezel`'s `EinkClearanceCut` (`[-15.8..+15.8, -27.8..+35.5]`), hitting solid plastic at `Z = 15.5 mm`. Fix by switching to screwless clamping, countersunk/low-profile fasteners outside the glass footprint, or relocated mounting ears.
- [ ] **`J3` (`S2B-PH-SM4-TB`) & `R1` interfere with `BottomTub` standoffs (`MH4` / `MH3`) and `J5`:** `J3` (`X ∈ [-13.64, -5.44]`, `Y ∈ [-36.24, -26.79]`) overlaps the `OD 4.8 mm` `MH4` standoff (`-14.21, -27.35`) by `-1.83 mm`; `R1` encroaches on the `MH3` standoff by `-0.25 mm`; and `J3`'s `+Y` cable entry leaves only `6.17 mm` to `J5` (`Y = -20.62`), insufficient for a mated JST-PH plug and wire bend (`~9–11 mm`). Reposition `J3`, `R1`, and `J5`.
- [ ] **Through-hole pins (`H1`, `H2`, `J5`, `J1` shield tabs) protrude onto `B.Cu` (`Z > 15.1 mm`):** 22 PTH leads of `H1`/`H2`/`J5` (`X ∈ [-13.86, +12.43]`, `Y ∈ [-20.62, +7.20]`) sit directly underneath the bare `GDEY0213B74` glass backing (risking cracking, shorting, and Z-stackup overrun above `Z = 16.5 mm`), while `J1`'s 4 PTH shield tabs (`X ∈ [5.82, 14.46]`, `Y ∈ [-35.75, -31.95]`) sit under solid `TopBezel` plastic (`Z = 15.5 mm`, only `0.4 mm` clearance). Convert `H1`/`H2` to SMD castellated pads or add a `1.0–1.2 mm` insulated clearance layer / `TopBezel` relief pocket for `J1` shield legs.
- [ ] **Dalian Good Display (`GDEY0213B74`) FPC Pin 1 polarity, contact side, FPC length, and window offset:** Obtain the official Good Display `GDEY0213B74` mechanical drawing PDF before fabrication and verify: (a) **Pin 1 left/right polarity** — on current PCB `J2` (`FPC-05F-24PH20`, bottom-contact), viewing from display front (`+Z`), Pin 1 is on the left (`X = -5.77 mm`) and Pin 24 on the right (`X = +5.73 mm`), whereas rotating a bare `GDEY0213B74` `180°` (FPC exiting `+Y`) and folding `180°` behind the PCB likely puts Pin 1 on the right (`+X`), risking `1 <-> 24` reversal; (b) **gold finger side** (bottom-contact vs top-contact after 180° wrap); (c) **FPC tail length & bend radius** (`Y = +31.7` wrapping back to `J2` slot at `Y = +28.78`, `~15 mm` min); (d) **`ViewWinCut` Y-alignment** against the asymmetric active area (`23.70 × 48.55 mm`, current `4.0 / 6.2 mm` margins likely shifted `1.5–2.0 mm` vs actual `~2.5–3.0 / ~7.6–8.2 mm` borders); (e) **SKU check** — order bare B&W `GDEY0213B74` (`1.0 mm` thick, single 24-pin FPC), not `-FL`/`-FT` (`1.6–2.15 mm`) or adapter-board modules.

**Major (Assembly & packaging clearances):**

- [ ] **Battery bay (`11.0 mm` clear Z) stackup, Zero USB-C access, GNSS antenna pocket, and `J5` barometer clearance:** `ESP32-C3-Zero` must be soldered directly via castellated pads (`~3.8–4.0 mm` height, not pin headers), leaving `~7.0 mm` (recommend `≤ 5.0 mm` LiPo such as `502540`); `D1`/`C14`–`C21` (`4.0 mm` ahead of Zero's `+Y` USB-C port) block USB-C plug boots when flashing on the carrier board; there is currently no unobstructed sky-facing cavity for the `15×15×4 mm` / `18×18×4 mm` ceramic GNSS patch antenna (`PCB` top `+29.0` to inner wall `+38.2` is only `9.2 mm` and covered by e-ink/FPC); and a `~13×10 mm` `J5` barometer module overlaps `C12`/`R9`/`R10`/`C2`/`C3`/`R14`.
- [ ] **USB-C port (`J1`) recessed `2.52 mm` from outer wall & intrudes `-0.28 mm` into inner wall:** `J1` front face (`Y = -38.48 mm`) passes `-0.28 mm` past `BottomTub`'s inner wall (`Y = -38.20 mm`, requiring tilted PCB insertion) and sits `2.52 mm` behind the outer face (`Y = -41.0 mm`), while `UsbcCut` (`10.6 × 5.2 mm`) blocks standard USB-C plug overmolds (`~11.5–12.5 × 6.5 mm`), leaving only `~4.0 mm` plug engagement. Add an outer stepped plug-boot recess or reduce local wall thickness.
- [ ] **Tight `0.10 mm` PCB-to-corner-boss clearance:** Lower enclosure screw bosses at `(±19.8, -36.5)` (`R = 2.7 mm`, inner edge `X = ±17.10 mm`) leave only `0.10 mm` per side to the `34.0 mm` PCB (`X = ±17.00 mm`), below combined PCB + 3D-print tolerances. Increase clearance to `≥ 0.6 mm`.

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
