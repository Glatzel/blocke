# Hardware Pinout & KiCad 10 Design Notes

> **Status:** **Compact Layout + IMU Revision complete** — schematic and **`44.0 × 86.0 mm`** L-shaped 2-layer carrier PCB captured in `eda/` (`0` ERC errors, `0` DRC errors, `0` unconnected items, `0°/45°` octilinear routing) with verified JLCPCB & KiCad 3D STEP exports.

## Waveshare ESP32-C3-Zero Pin Assignment (Phase A Locked)

The Waveshare `ESP32-C3-Zero` (`23.5 × 18.0 mm`, `2×9P` `2.54 mm` pitch, `15.24 mm` row spacing) is soldered **directly via its SMD castellated edges（邮票孔）** (no `H1`/`H2` pin headers) and provides the `ESP32-C3FH4`, ceramic antenna, onboard `ME6217C33M5G` 3.3 V LDO, USB-C port (for flashing), `BOOT`/`RESET` buttons, and an onboard WS2812 RGB LED on `GPIO10`.

### Left Edge (`H1`, Top-to-Bottom)

| Pin | Zero Label | Signal | Direction | Pull / Conditioning | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `1` | `5V` | `VSYS` | Power In | `10 µF` bulk cap (`C3`) | Fed via `D4` (`MBR0530` from `VBUS`) + `LM66100DCKR` (`VBAT`) OR-ing（双电源合路切换） |
| `2` | `GND` | `GND` | Ground | — | System ground |
| `3` | `3V3` | `3V3` | Power Out | — | Regulated 3.3 V output from Zero's onboard `ME6217C33M5G` LDO |
| `4` | `GPIO0` | `GNSS_PWR_EN` | Output | `100 kΩ` pull-up (`R11`) on `Q1` gate | Drives `AO3401A` P-MOSFET gate (`LOW` = ON, `HIGH`/float = OFF) |
| `5` | `GPIO1` | `VBAT_ADC` | Analog In | `470 kΩ / 470 kΩ` divider + `100 nF` | `ADC1_CH1` battery voltage monitor (`~4.5 µA` draw) for UI gauge & `3.35 V` cutoff |
| `6` | `GPIO2` | `EPD_CS` | Output | `10 kΩ` pull-up (`R8`) to `3V3` | Strapping pin（启动配置引脚） — pull-up ensures `HIGH` at boot |
| `7` | `GPIO3` | `BTN_PWR` | Input | `100 kΩ` pull-up (`R6`) + `100 nF` (`C6`) + optional `R21 = 1 kΩ` to `IMU_INT1` | **Must be `GPIO0..=GPIO5`** for ESP32-C3 deep-sleep wakeup |
| `8` | `GPIO4` | `EPD_SCK` | Output | — | `SPI2` clock |
| `9` | `GPIO5` | `EPD_MOSI` | Output | — | `SPI2` data |

### Right Edge (`H2`, Top-to-Bottom)

| Pin | Zero Label | Signal | Direction | Pull / Conditioning | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `9` | `GPIO21` | `MCU_UART_TX` | Output | `1 kΩ` series (`R14`) to GNSS `RXD` | Drive `LOW`/input before cutting GNSS power |
| `8` | `GPIO20` | `MCU_UART_RX` | Input | `1 kΩ` series (`R13`) from GNSS `TXD` | Prevents back-powering（倒灌供电） when GNSS rail is OFF |
| `7` | `GPIO19` | `NC` | — | — | Used by Zero's onboard USB-C (`USB_D+`) |
| `6` | `GPIO18` | `NC` | — | — | Used by Zero's onboard USB-C (`USB_D-`) |
| `5` | `GPIO10` | `EPD_BUSY` | Input | — | Moved here to free `GPIO1` (`ADC1`). 1 Hz `BUSY` edge does not trigger WS2812 `DIN`; optionally desolder Zero's WS2812 to drop sleep draw from `~0.6–1.0 mA` to `~60 µA` |
| `4` | `GPIO9` | `I2C_SCL` | Output | `4.7 kΩ` pull-up (`R10`) to `3V3` | `I2C0` SCL (`DPS310XTSA1` `0x76` + `LSM6DS3TR-C` `0x6A`) |
| `3` | `GPIO8` | `I2C_SDA` | Bidir | `4.7 kΩ` pull-up (`R9`) to `3V3` | `I2C0` SDA (`DPS310XTSA1` `0x76` + `LSM6DS3TR-C` `0x6A`); strapping pin kept `HIGH` |
| `2` | `GPIO7` | `EPD_RST` | Output | — | E-ink Reset (active-LOW) |
| `1` | `GPIO6` | `EPD_DC` | Output | — | E-ink Data/Command |

## Critical KiCad 10 Schematic & Layout Rules (Phase B)

### 1. Deep-Sleep Wakeup Constraint

On ESP32-C3, **only `GPIO0`–`GPIO5` (RTC GPIOs) can wake the chip from deep sleep**. `BTN_PWR` is locked to `GPIO3`.

### 2. Ideal-Diode（理想二极管） `VSYS` Power Path, `500 mA` Charging & NTC Thermal Cutoff

- **`D4` (`MBR0530`) + `LM66100DCKR` (`SC-70-6`):** `D4` connects `VBUS -> VSYS` and `LM66100DCKR` connects `VBAT -> VSYS`. Because `ESP32-C3-Zero`'s onboard USB-C `VBUS` feeds `5V` (`VSYS`) directly with no blocking diode, `LM66100DCKR` is required to block reverse current into the `604060` LiPo when flashing via Zero's USB-C while recovering ~15% usable battery capacity (`< 40 mV` drop vs `~0.32 V` for Schottky).
- **`TP4056` Thermal Safety:** Set `R3 = 2.4 kΩ` (`~500 mA`) to minimize heat inside the sealed enclosure. Wire `TP4056` Pin 1 (`TEMP`) to a `10 kΩ B3950 NTC` (`0805`) + `5.1 kΩ` (`R17`, to `VBUS`) + `51 kΩ` (`R18`, parallel with `RT1` to `GND`) for automatic **`-0.5°C` to `+44.0°C` hardware charging cutoff** in summer heat.
- **Reverse-Polarity Warning:** `TP4056` has no reverse-battery protection. Add bold `+` / `-` silkscreen labels next to `J3` (`S2B-PH-SM4-TB`) and verify JST-PH wire polarity before plugging in the `604060` cell.
- Add a `1.2 mm` drill / `2.0 mm` pad plated thermal via directly under `U5` (`TP4056`) `EPAD`（底部散热焊盘） (fits cleanly inside the `2.4 × 3.3 mm` EPAD for hot-plate reflow and rework).

### 3. GNSS High-Side Load Switch, Active Antenna Bias-Tee（偏置馈电电路） & Back-Powering Prevention

```text
3V3 ──┬── Source [AO3401A] Drain ──┬── 3V3_GNSS (ATGM336H VCC & VBAT)
      │            │               │
    100k          Gate            10µF + 100nF
      │            │
      └────────────┴── 100Ω ── GPIO0 (GNSS_PWR_EN)
```

- **Active Antenna Bias-Tee:** Connect `ATGM336H-5N31` Pin 14 (`VCC_RF`) → `10 Ω` (`0805`) → `100 nF` (`0805` to `GND`) → **`47 nH` (`0603`, `SRF（自谐振频率） > 2.5 GHz`)** → `GNSS_RF` (`J4` U.FL) to power the `18×18×4 mm` active 3.3 V ceramic patch antenna. Because `VCC_RF` is powered internally from `3V3_GNSS`, `Q1` cuts active antenna draw to `0 µA` when GNSS is OFF.
- **UART Isolation:** When powering OFF, firmware must de-initialize `UART1` and set `GPIO20`/`GPIO21` as floating inputs or driven `LOW` **before** setting `GPIO0` `HIGH`. `R13`/`R14` (`1 kΩ`) protect ESD clamp diodes.

### 4. Bare `DPS310XTSA1` (`VLGA-8`), `LSM6DS3TR-C` (`LGA-14`) & No-Stencil（无钢网） `10×10 cm` Hot-Plate Reflow

- Replace the legacy `J5` header with a bare **`DPS310XTSA1`** (`2.5 × 2.0 × 1.0 mm`, `CSB = 3V3`, `SDO = GND` → I2C address `0x76`) placed away from `TP4056` heat and aligned near the enclosure's ePTFE breather pinhole.
- **6-Axis IMU (`U4` `LSM6DS3TR-C`, `LGA-14` `3.0 × 2.5 mm`, `0.5 mm` pitch):** Wired in Mode 1 (`I2C` address `0x6A`: pins 1, 2, 3, 6, 7 = `GND`; pins 5, 8, 12 = `3V3` with `100 nF` `C24`; pin 13 = `I2C_SCL`; pin 14 = `I2C_SDA`; pins 9, 10, 11 NC; pin 4 `IMU_INT1` connected to `BTN_PWR`/`GPIO3` via optional `R21 = 1 kΩ` series resistor for Wake-on-Motion, safe against POR push-pull contention and pullable to `0.033 V` in open-drain active-LOW sleep — leave `R21` DNP if Wake-on-Motion is not used).
- **No-Stencil Reflow Tip (`DPS310`, `LSM6DS3TR-C` & `LM66100`):** Pre-tin the `VLGA-8`, `0.5 mm`-pitch `LGA-14`, and `SC-70-6` pads thinly with a soldering iron and level them flat with solder wick（吸锡带） + a light coat of tacky no-clean flux（免洗助焊膏） (or apply minimal 25G-needle solder paste dots) before placing on the `10×10 cm` constant-temperature hot plate. **Keep solder paste, flux, and conformal coating strictly out of the top pressure-sensing port** on `DPS310`, and do not ultrasonic-clean the board.

### 5. `GDEY027T91` 24-Pin FPC Boost Circuit & Top-Contact `J2`

- **`J2` Connector Change:** `GDEY027T91` has `CONTACT SIDE` on the **front (`+Z`)** face, `STIFFENER`（排线补强片） on the **back (`-Z`)** face, Pin 1 on the left (viewing front), and an FPC tail offset **`+9.11 mm` to the right**. Folding the `-Y` FPC 180° behind the PCB onto `F.Cu` places the gold fingers facing **up (`-Z` away from `F.Cu`)**, requiring a **top-contact** 24-pin `0.5 mm` ZIF（零插拔力排线座） (`AFC07-S24ECC-00`, `C11092`) with Pin 1 polarity verified against the connector datasheet.
- **Boost Circuit:** `Q2` (`SI2302`), `R15 = 2.2 Ω` (`RESE`, `0805`), `L1 = 47 µH`, `D1`–`D3` (`MBR0530`), `C13`–`C21` (`1 µF 50 V X7R 0805` — retained over `0603` for lower DC-bias capacitance loss), and `BS1` (Pin 8) tied to `GND` for 4-wire SPI.

### 6. Compact L-Shaped `2.7"` Carrier PCB Layout (`44.0 × 86.0 mm`)

- L-shaped PCB (`44.0 × 86.0 mm` bounding envelope, `R 1.5 mm` exterior corners): upper body `x_pcb ∈ [0.0, 44.0], y_pcb ∈ [17.4, 86.0]`; open-left FPC slot (`y_pcb ∈ [14.0, 17.4]`, right semicircle `R = 1.7 mm` at `(7.2, 15.7)`) for a stress-free `R = 2.40 mm` 180° U-bend; bottom-right chin peninsula (`x_pcb ∈ [0.0, 16.0], y_pcb ∈ [0.0, 14.0]`) carrying `SW1` on `B.Cu`, leaving **zero FR4 or copper** over the bottom-left GNSS patch bay (`≥ 4.1 mm` Y clearance, `≥ 6.5 mm` X clearance).
- `J1` USB-C rotated `90°` on the left (`-X_enc`) edge (`x_pcb = 40.20, y_pcb = 28.00`); `J3` (`S2B-PH-SM4-TB`) rotated `90°` so its battery-plug mouth opens inward (`+X_enc`) with `> 11 mm` of clear plug and 26AWG wire-bend space.
- `J4` (`U.FL`) + bias-tee (`L2`/`C22`/`R16`) swapped south of `U2`, and `Q1` load switch swapped north of `U2` alongside `U3` (`DPS310`) and `U4` (`LSM6DS3TR-C`).
- Removed `MH1`–`MH4` PCB mounting holes (enclosure uses screwless perimeter/rib clamping + `Sw1SupportPost`).
- Kept the `ESP32-C3-Zero` ceramic antenna (`rule_area` copper-pour keepout `x_pcb 28.0..35.0 × y_pcb 52.5..57.0`) and `+Y` USB-C flashing lane (`x_pcb 25.0..38.0`) unobstructed.

---

## Frozen Compact PCB Mechanical Coordinates (`44.0 × 86.0 mm` L-Shaped)

PCB origin `(0, 0)` is the bottom-right reference corner of the `44.0 × 86.0 mm` bounding box (`aux_axis_origin = (100.0, 136.0)` mm in [bike-speedometer.kicad_pcb](../eda/bike-speedometer.kicad_pcb); `x_kicad = 100.0 + x_pcb`, `y_kicad = 136.0 - y_pcb`).

Enclosure mapping (`F.Cu` faces `-Z` down toward battery/stem; `B.Cu` faces `+Z` up toward e-ink glass):

- `X_enc = 22.0 - x_pcb` (`X_enc ∈ [-22.0, +22.0] mm`)
- `Y_enc = y_pcb - 53.0` (`Y_enc ∈ [-53.0, +33.0] mm`)

| Feature / Part | Layer | PCB `(x, y)` mm | Enclosure `(X, Y)` mm | Notes |
| :--- | :--- | :--- | :--- | :--- |
| Board Outline | `Edge.Cuts` | L-shaped `0..44.0 × 0..86.0` (`R 1.5`) | `-22.0..+22.0 × -53.0..+33.0` | Bottom-right chin `x_pcb ∈ [0, 16], y_pcb ∈ [0, 14]`; zero copper over GNSS bay |
| Open-Left FPC Slot | `Edge.Cuts` | `x_pcb ≥ 5.5 × y_pcb 14.0..17.4` (`R 1.7`) | `X_enc ≤ +16.5, Y_enc ∈ [-39.0, -35.6]` | Semicircle right end at `(7.2, 15.7)` (`X_enc = +14.8, Y_enc = -37.3`) |
| `SW1` (Tactile Switch) | `B.Cu` | `(6.00, 6.50)` | `(+16.0, -46.5)` | Bottom-right chin front user button (backed by `Sw1SupportPost`) |
| `J1` (6P USB-C) | `F.Cu` (`90°`) | `(40.20, 28.00)` | `(-18.2, -25.0)` | Left `-X_enc` wall charging port (mouth to `X_enc = -22.85`, `4×` TH shield tabs) |
| `J2` (`AFC07-S24ECC-00`) | `F.Cu` (`0°`) | `(12.89, 32.50)` | `(+9.11, -20.5)` | Top-contact 24P `0.5 mm` ZIF, mouth `-Y`, Pin 1=`VCOM`..Pin 24=`NC` |
| `U5` (`TP4056`) | `F.Cu` | `(29.00, 26.00)` | `(-7.0, -27.0)` | `500 mA` (`R3 = 2.4 kΩ`), `1.2/2.0 mm` thermal via; `RT1` NTC at `(24.50, 28.00)` |
| `U6` (`LM66100DCKR`) | `F.Cu` | `(37.50, 38.50)` | `(-15.5, -14.5)` | `VBAT -> VSYS` ideal diode |
| `J3` (`S2B-PH-SM4-TB`) | `F.Cu` (`90°`) | `(38.50, 45.50)` | `(-16.5, -7.5)` | JST-PH battery header, mouth inward `+X_enc`, bold `+`/`-` silkscreen |
| `U1` (`ESP32-C3-Zero`) | `F.Cu` | `(31.50, 66.00)` | `(-9.5, +13.0)` | Castellated SMD; antenna keepout `x_pcb 28.0..35.0 × y_pcb 52.5..57.0` |
| `U2` (`ATGM336H-5N31`) | `F.Cu` | `(10.00, 71.50)` | `(+12.0, +18.5)` | GNSS receiver (`Q1` load switch relocated north of `U2` at `(8.00, 82.00)`) |
| `J4` (`U.FL` Coax) | `F.Cu` (`270°`) | `(6.50, 61.50)` | `(+15.5, +8.5)` | South of `U2`; feeds bottom-left GNSS patch via `VCC_RF` bias-tee (`L2`/`C22`/`R16`) |
| `U4` (`LSM6DS3TR-C`) | `F.Cu` | `(18.10, 76.00)` | `(+3.9, +23.0)` | 6-axis IMU (`0x6A`), `C24` `(18.10, 72.50)`, `R21` `(18.10, 63.50)` |
| `U3` (`DPS310XTSA1`) | `F.Cu` | `(20.50, 80.50)` | `(+1.5, +27.5)` | Bare `VLGA-8` barometer (`55.1 mm` from `U5`, `≥ 19.0 mm` clear of Garmin adapter at `(0.0, -9.5)`) |
