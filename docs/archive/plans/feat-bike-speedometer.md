# Implementation Plan

> **Status: Paused** — Project paused because e-ink is not a proper display choice for a bicycle speedometer. Hardware and enclosure designs from Phases A–C and the compact IMU revision are preserved as a snapshot until we revisit with a different display technology.

Plan for the waterproof portrait stem-mounted GPS + barometer e-ink bicycle speedometer.

## Phase 1: Worktree, Design Docs & Agent Setup (Complete)

- Create `.worktree/bike-speedometer` on branch `feat/bike-speedometer`.
- Configure repo-local KiCad 10 (`kicad-mcp-kipy`) and SolidCraft (`solidcraft-cli`) plugins in `.agents/plugins/`.
- Create standalone `bike-speedometer/` docs ([README.md](../../../bike-speedometer/README.md), [docs/bom.md](../../../bike-speedometer/docs/bom.md), [docs/hardware.md](../../../bike-speedometer/docs/hardware.md), [docs/enclosure.md](../../../bike-speedometer/docs/enclosure.md)).

## Phase 2 Draft (2.13" `GDEY0213B74` Prototype — Superseded)

- Captured an initial 50-component 2.13" carrier PCB (`34 × 66 mm`) in [eda/](../../../bike-speedometer/eda/) and a parametric enclosure (`47 × 82 × 29 mm`) in [enclosure/](../../../bike-speedometer/enclosure/).
- A pre-fabrication mechanical audit uncovered critical collisions (`MH1`–`MH4` screw heads hitting the glass, `J3`/`R1`/`J5` crowding, `B.Cu` PTH pins under the panel, recessed `J1` USB-C, and missing GNSS antenna cavity), and the purchased display was finalized as the **2.7" `GDEY027T91`**. Both `eda/` and `enclosure/` are frozen as the legacy baseline until Phases B and C rebuild them for the locked Phase A spec.

## Phase A: Hardware Spec Freeze & Component Reference Models (Complete)

Locked all electrical, thermal, and mechanical specifications and built SolidCraft reference models in [../model/](../../../model/README.md):

- **Display:** Purchased **Dalian Good Display `GDEY027T91`** (`2.7"`, `176×264` portrait, `SSD1680`, `45.80 × 70.42 × 1.00 mm`, active area `38.19 × 57.29 mm`, `CONTACT SIDE = +Z` front face, FPC offset `+9.11 mm` right) — [../model/gdey027t91.json](../../../model/gdey027t91.json).
- **Battery & Thermal Charging:** **`604060` (`~1500–2200 mAh`)** 1S LiPo (`6 × 40 × 60 mm`) with built-in PCM（电池保护板） (`~30–40 h` runtime) — [../model/lipo_604060.json](../../../model/lipo_604060.json); `TP4056` set to **`500 mA` (`R3 = 2.4 kΩ`)** + **`10 kΩ B3950 NTC` (`5.1 kΩ` `R17` to `VBUS`, `51 kΩ` `R18` parallel to `GND`)** hardware `0–45°C` charging cutoff for summer safety.
- **Power Path & Battery Sense:** **`LM66100DCKR`** (`SC-70-6`) ideal diode replacing `D5` (prevents `ESP32-C3-Zero` USB-C back-feeding and recovers ~15% usable capacity); **`GPIO10` = `EPD_BUSY`** freeing **`GPIO1` (`ADC1_CH1`)** for `470 kΩ / 470 kΩ` + `100 nF` `VBAT_ADC` monitoring and `3.35 V` low-battery shutdown.
- **GNSS & Active Antenna:** `ATGM336H-5N31` + **`18×18×4 mm` active 3.3 V GPS+BDS ceramic patch** (`3–5 cm` U.FL pigtail) in a dedicated **top forehead bay** — [../model/gnss_active_18x18.json](../../../model/gnss_active_18x18.json); add `VCC_RF` (Pin 14) bias-tee（偏置馈电电路） (`10 Ω` `0805` + `47 nH` **`0603`** RF choke（射频扼流电感） + `100 nF`).
- **Barometer:** Bare **`DPS310XTSA1` (`VLGA-8`)** soldered directly on carrier PCB (eliminates `J5` header and off-board breakout), aligned near the ePTFE vent and away from `TP4056` heat.
- **MCU & Assembly:** Owned Waveshare **`ESP32-C3-Zero`** soldered **SMD castellated（邮票孔）** (eliminating `H1`/`H2` PTH pins) — [../model/esp32_c3_zero.json](../../../model/esp32_c3_zero.json); `0805` main passives, **`10×10 cm` hot-plate reflow without a stencil**.
- **Orientation, Optics & Shell:** Panel mounted **upright** (FPC exiting `-Y`, folded 180° behind PCB into **top-contact** 24-pin `0.5 mm` ZIF `J2`), **screwless PCB clamping** + `1.0–1.5 mm` single-sided adhesive EVA foam backing, **`45.0 × 66.0 × 0.33 mm`** full-transparent 3.0" camera tempered glass — [../model/tempered_glass_45x66.json](../../../model/tempered_glass_45x66.json), **flat-bottom 3M VHB Garmin quarter-turn quick-release mount** (`佳明快拆底座`), stock **`M2.0 × 16 mm`** closure screws, and **white/light-grey heat-resistant shell** (`SLA 9000R` / `ASA` / `PETG`).

## Phase B: Carrier PCB Redesign in KiCad 10 (Complete)

Rebuilt [eda/bike-speedometer.kicad_sch](../../../bike-speedometer/eda/bike-speedometer.kicad_sch) and [eda/bike-speedometer.kicad_pcb](../../../bike-speedometer/eda/bike-speedometer.kicad_pcb) for the 2.7" envelope (`44.0 × 78.0 mm`, `R 1.5 mm` corners, internal `23.5 × 2.2 mm` FPC pass-through slot, single-sided SMD on `F.Cu` + `SW1` on `B.Cu`; 58 components, 64 nets, `0` ERC errors, `0` DRC errors, `0` unconnected items, verified JLCPCB Gerber/Drill/POS exports):

- [x] Replace `H1`/`H2` PTH headers with SMD castellated pads for `ESP32-C3-Zero` (keep antenna keepout clear and allow `J1`/Zero USB-C access).
- [x] Replace `J2` with a **top-contact** 24-pin `0.5 mm` ZIF (`AFC07-S24ECC-00`, `C11092`), verify Pin 1 polarity after 180° `-Y` wrap, and align to the `+9.11 mm` FPC offset.
- [x] Replace `D5` with `LM66100DCKR` (`C2869734`); update `R3` to `2.4 kΩ`; add `10 kΩ B3950 NTC` (`5.1 kΩ` `R17` / `51 kΩ` `R18`) on `TP4056` `TEMP`; add bold `+`/`-` silkscreen at `J3`.
- [x] Reassign `GPIO10` = `EPD_BUSY` and add `VBAT_ADC` (`470 kΩ / 470 kΩ` + `100 nF`) on `GPIO1`.
- [x] Add `ATGM336H` `VCC_RF` bias-tee (`10 Ω` + `0603 47 nH` + `100 nF`) feeding `J4` (`U.FL`).
- [x] Replace `J5` header with bare `DPS310XTSA1` (`VLGA-8`, `C130156`), away from `TP4056` heat (`56.0 mm` separation).
- [x] Remove `MH1`–`MH4` PCB screw holes (for screwless clamping), reposition `J3`/`J1`/`SW1` with generous clearances, pass `kicad-cli sch erc` and `kicad-cli pcb drc` with `0` errors / `0` unconnected items, and freeze new mechanical coordinates in [docs/hardware.md](../../../bike-speedometer/docs/hardware.md).

## Phase C: White/Light-Colored Enclosure Redesign in SolidCraft (Complete)

Rebuilt [enclosure/](../../../bike-speedometer/enclosure/) (`bottom_tub.json`, `top_bezel.json`, `button_cap.json`, `assembly.json`) around the Phase B `44.0 × 78.0 mm` PCB and [../model/](../../../model/README.md) reference parts (`56.0 × 111.0 × 22.8 mm` flat-bottom housing for `604060` LiPo; `"closed": true`, `open_bodies_skipped: 0`, `print_faces` `all_set: true`, verified with STEP/STL exports and multi-view + cross-section renders):

- [x] Expand outer shell to `56.0 × 111.0 × 22.8 mm` flat-bottom housing (compatible with off-the-shelf 3M VHB Garmin quarter-turn quick-release adapter + deepened `Z = +5.60 mm` corner counterbores for stock `M2.0 × 16 mm` screws) with **white/light-grey** SolidCraft appearance colors (`#e5e7eb` / `#f4f5f7` / `#d1d5db`) and document heat-resistant print materials (`SLA 9000R white` / `ASA` / `PETG`).
- [x] Add a dedicated **top forehead bay** (`19.0 × 19.0 mm` cradle at `(0.0, +45.7)` under a `1.60 mm` thin white radome（天线罩）) for the `18×18×6.3 mm` active GPS+BDS patch antenna with unobstructed sky view above the e-ink glass.
- [x] Size the lower battery bay to **`7.5 × 41.8 × 64.5 mm`** for the `604060` (`6 × 40 × 60 mm`) LiPo cell + EVA foam / shaded silicone thermal pad buffer.
- [x] Update `TopBezel` viewing window (`40.4 × 59.6 mm`) and `45.8 × 66.8 mm` pocket (`0.50 mm` RTV perimeter clearance) for the `45.0 × 66.0 × 0.33 mm` tempered glass direct-bonded onto `GDEY027T91`.
- [x] Implement **screwless PCB clamping ribs** + `1.5 mm` EVA foam backing, stepped outer USB-C plug-boot recess (`13.0 × 7.0 mm`) for `J1`, `Ø 1.2 mm` barometer vent at `(+1.5, +28.0)`, and flat `Z = 0.00` bottom for a 3M VHB Garmin quarter-turn quick-release adapter.
- [x] Verify clearances with multi-view + cross-section snapshots and `"closed": true` / `open_bodies_skipped: 0`.

## Planned Compact Layout Revision & 6-Axis IMU (Complete)

Completed compact layout optimization eliminating the `22.4 mm` top forehead (top bezel shrunk to `7.80 mm` matching the left/right bezels, overall housing shrunk from `111.0 mm` to **`101.35 mm`**) and adding a 6-axis IMU (`U4` `LSM6DS3TR-C`, LCSC `C967633`) on `I2C0` (`0x6A`):

- [x] **Relocate `J1` USB-C to the left (`-X`) side wall:** Moved `J1` out of the bottom chin onto the `-X` side wall (`Y_enc = -25.0 mm` next to `TP4056`), freeing the bottom chin width for the GNSS antenna + button.
- [x] **Move active GNSS patch antenna into the bottom-left chin (`Y_enc = -48.7 mm`):** Relocated the `18×18×6.3 mm` active GPS+BDS ceramic patch south of the e-ink FPC U-bend (`180°` Z-rotated so coax exits `+Y`), shrinking the top bezel forehead to **`7.80 mm`** (equal to the left/right bezels, `Y_max = +40.35 mm`) and overall housing to **`56.0 × 101.35 × 22.8 mm`**.
- [x] **Relocate `SW1` + `ButtonCap` to the bottom-right chin (`X_enc = +16.0 mm, Y_enc = -46.5 mm`).**
- [x] **Add `LSM6DS3TR-C` 6-axis IMU (`U4`, `C967633`):** Wired on shared `I2C0` (`0x6A`, `SDO/SA0 = GND`) with `100 nF` decoupling (`C24`) and an optional `1 kΩ` Wake-on-Motion series resistor (`R21`, `IMU_INT1 -> BTN_PWR` / `GPIO3`).
- [x] **Update KiCad PCB + SolidCraft enclosure:** Cut an L-shaped **`44.0 × 86.0 mm`** outline (`aux_axis_origin = (100.0, 136.0)`) with open-left FPC slot and zero copper/FR4 over the bottom-left GNSS bay; swapped `J4`/bias-tee south of `U2` and `Q1` load switch north of `U2`; routed with `0°/45°` octilinear A* (`0` ERC errors, `0` DRC errors, `0` unconnected items, `0` missing 3D models); re-verified **120-body** SolidCraft collision checks (`0` interferences, `0` unchecked, `print_faces all_set: true`).

## Phase 3: Reusable Drivers (`driver/crates/`) (Paused)

Create host-testable `no_std` (+ `alloc` via `mischief-api`) `embedded-hal` v1.0 drivers in the root `driver/` workspace, supporting `async` and `defmt` feature flags:

1. **`driver/crates/driver-dps310`**:
   - I2C driver supporting Infineon `DPS310` (and register-compatible `SPL06-001`).
   - Reads calibration coefficients (`0x10..=0x21`), configures `PRS_CFG`, `TMP_CFG`, and `MEAS_CFG`.
   - Computes compensated pressure (Pa) and temperature (°C) using datasheet scaling factors.
   - Host unit tests with mock I2C transactions.

2. **`driver/crates/driver-ssd1680`**:
   - SPI driver for `SSD1680` B&W e-ink panels (supporting `GDEY027T91` `176×264` portrait) using SPI + `DC`, `RST`, and `BUSY` pins.
   - Supports full refresh, fast partial refresh (~0.3 s), and deep sleep (`0x10`).
   - Host unit tests with mock SPI/GPIO.

3. **`driver/crates/driver-lsm6ds3`**:
   - I2C driver for ST `LSM6DS3TR-C` (`0x6A` / `0x6B`) 6-axis IMU (low-power accel/gyro + Wake-on-Motion `INT1` configuration).
   - Host unit tests with mock I2C transactions.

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
- **Distance:** Equirectangular/Haversine accumulation between consecutive fixes, gated by valid fix status, `HDOP（水平精度因子） <= 2.5`, minimum moving speed, and outlier jump rejection; optional IMU (`LSM6DS3TR-C`) stationary/auto-pause detection for instant stop response.
- **Cumulative elevation gain (`+m`):**
  - Convert `DPS310` pressure to relative altitude change via barometric formula.
  - Apply moving-average / IIR smoothing and a hysteresis deadband（迟滞死区） (~1.0–1.5 m) to reject wind gusts and sensor noise before accumulating positive climb.
  - Anchor/sanity-check baseline against GGA altitude when GPS fix quality is good.
- **Battery fuel estimation:** Convert `VBAT_ADC` (`GPIO1`) readings using a LiPo discharge LUT for minimal UI battery bars and automatic `LOW BAT` deep-sleep cutoff at `3.35 V`.
- **Button FSM (`ButtonController`):** Debounced state machine detecting `PowerToggle` (hold 2 s), `ClearTrip` (double-press within ~400 ms), and `FullRefresh` (single short press).
- **Display renderer (`DisplayView`):** `embedded-graphics` `DrawTarget<Color = BinaryColor>` for `176×264` portrait rendering, verified with host unit tests.

Verification commands (from `bike-speedometer/`):

```bash
cargo nextest run -p bike-speedometer-core
```

## Phase 5: ESP32-C3 Firmware (`bike-speedometer/crates/firmware`)

Create a standalone ESP32-C3 binary crate inside `bike-speedometer/` targeting the frozen Phase B PCB pinout and matching the repo's `riscv32imc-unknown-none-elf` toolchain (Rust `1.100.1`, `esp-hal` 1.2.3, `esp-alloc`, `mischief`, `clerk`, `pain`):

- Initialize `UART1` (`GPIO20`/`GPIO21`) for `ATGM336H-5N31` NMEA stream.
- Initialize `I2C0` (`GPIO8`/`GPIO9`) for `DPS310` barometer (`0x76`) and `LSM6DS3TR-C` 6-axis IMU (`0x6A`).
- Initialize `SPI2` (`GPIO4`/`GPIO5` + `GPIO2`/`GPIO6`/`GPIO7`/`GPIO10`) for `SSD1680` `GDEY027T91` (`GPIO10` = `EPD_BUSY`).
- Sample `VBAT_ADC` on `GPIO1` (`ADC1_CH1`) using `esp-hal` eFuse calibration.
- Control `AO3401A` GNSS load switch via `GPIO0` (pull UART pins low/input before cutting power to prevent back-powering).
- Poll `GPIO3` button and configure RTC deep-sleep wakeup on `GPIO3` low level when powered off (supporting optional `LSM6DS3TR-C` `INT1` Wake-on-Motion via `R21` `1 kΩ`).
- Run 1 Hz partial e-ink updates with light sleep between ticks, periodic full refresh every ~60 updates and on trip clear, and automatic `LOW BAT` shutdown below `3.35 V`.

Verification commands (from `bike-speedometer/`):

```bash
cargo clippy -- -D warnings
cargo build --release
```
