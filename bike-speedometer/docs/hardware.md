# Hardware Pinout & KiCad 10 Design Notes

## Waveshare ESP32-C3-Zero Pin Assignment

The Waveshare `ESP32-C3-Zero` (`23.5 × 18.0 mm`, `2×9P` `2.54 mm` pitch, `15.24 mm` row spacing) provides the `ESP32-C3FH4`, ceramic antenna, onboard `ME6217C33M5G` 3.3 V LDO, USB-C port (for flashing), `BOOT`/`RESET` buttons, and an onboard WS2812 RGB LED on `GPIO10`.

### Left Header (`H1`, Top-to-Bottom)

| Pin | Zero Label | Signal | Direction | Pull / Conditioning | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `H1.1` | `5V` | `VSYS` | Power In | `10 µF` bulk cap (`C3`) | Fed via dual Schottky OR-ing (`D4` from `VBUS`, `D5` from `VBAT`) |
| `H1.2` | `GND` | `GND` | Ground | — | System ground |
| `H1.3` | `3V3` | `3V3` | Power Out | — | Regulated 3.3 V output from Zero's onboard `ME6217C33M5G` LDO |
| `H1.4` | `GPIO0` | `GNSS_PWR_EN` | Output | `100 kΩ` pull-up (`R11`) on `Q1` gate | Drives `AO3401A` P-MOSFET gate (`LOW` = ON, `HIGH`/float = OFF) |
| `H1.5` | `GPIO1` | `EPD_BUSY` | Input | — | E-ink Busy status (moved from `GPIO10` to keep Zero's WS2812 LED free) |
| `H1.6` | `GPIO2` | `EPD_CS` | Output | `10 kΩ` pull-up (`R8`) to `3V3` | Strapping pin — pull-up ensures `HIGH` at boot |
| `H1.7` | `GPIO3` | `BTN_PWR` | Input | `100 kΩ` pull-up (`R6`) + `100 nF` (`C6`) | **Must be `GPIO0..=GPIO5`** for ESP32-C3 deep-sleep wakeup |
| `H1.8` | `GPIO4` | `EPD_SCK` | Output | — | `SPI2` clock |
| `H1.9` | `GPIO5` | `EPD_MOSI` | Output | — | `SPI2` data |

### Right Header (`H2`, Top-to-Bottom)

| Pin | Zero Label | Signal | Direction | Pull / Conditioning | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `H2.9` | `GPIO21` | `MCU_UART_TX` | Output | `1 kΩ` series (`R14`) to GNSS `RXD` | Drive `LOW`/input before cutting GNSS power |
| `H2.8` | `GPIO20` | `MCU_UART_RX` | Input | `1 kΩ` series (`R13`) from GNSS `TXD` | Prevents back-powering when GNSS rail is OFF |
| `H2.7` | `GPIO19` | `NC` | — | — | Used by Zero's onboard USB-C (`USB_D+`) |
| `H2.6` | `GPIO18` | `NC` | — | — | Used by Zero's onboard USB-C (`USB_D-`) |
| `H2.5` | `GPIO10` | `NC` | — | — | Connected to Zero's onboard WS2812 RGB LED |
| `H2.4` | `GPIO9` | `I2C_SCL` | Output | `4.7 kΩ` pull-up (`R10`) to `3V3` | `I2C0` SCL (`J5` barometer breakout) |
| `H2.3` | `GPIO8` | `I2C_SDA` | Bidir | `4.7 kΩ` pull-up (`R9`) to `3V3` | `I2C0` SDA (`J5` barometer breakout); strapping pin kept `HIGH` |
| `H2.2` | `GPIO7` | `EPD_RST` | Output | — | E-ink Reset (active-LOW) |
| `H2.1` | `GPIO6` | `EPD_DC` | Output | — | E-ink Data/Command |

## Critical KiCad 10 Schematic & Layout Rules

### 1. Deep-Sleep Wakeup Constraint

On ESP32-C3, **only `GPIO0`–`GPIO5` (RTC GPIOs) can wake the chip from deep sleep**. `BTN_PWR` is locked to `GPIO3`.

### 2. Dual-Schottky `VSYS` Power Path & Charging

- `D4` (`MBR0530`) connects `VBUS -> VSYS` and `D5` (`MBR0530`) connects `VBAT -> VSYS`.
- This prevents the LiPo battery from back-feeding `VBUS` and ensures `TP4056` terminates cleanly while riding or charging.
- Add a `2.5 mm` plated thermal via hole directly under `TP4056`'s `EPAD` so it can be soldered cleanly from the back side with a regular soldering iron.

### 3. GNSS High-Side Load Switch & Back-Powering Prevention

```text
3V3 ──┬── Source [AO3401A] Drain ──┬── 3V3_GNSS (ATGM336H VCC & VBAT)
      │            │               │
    100k          Gate            10µF + 100nF
      │            │
      └────────────┴── 100Ω ── GPIO0 (GNSS_PWR_EN)
```

- When powering OFF, firmware must de-initialize `UART1` and set `GPIO20`/`GPIO21` as floating inputs or driven `LOW` **before** setting `GPIO0` `HIGH`.
- The `1 kΩ` series resistors (`R13`/`R14`) protect ESD clamp diodes against residual current.

### 4. Barometer Header (`J5`, `SPL06-001` / `DPS310`)

- `J5` (`1×4P` `2.54 mm`): `Pin 1 = 3V3`, `Pin 2 = GND`, `Pin 3 = I2C_SCL`, `Pin 4 = I2C_SDA`.
- Avoids hand-soldering the tiny `LGA-8` `SPL06-001` package directly; standard 4-pin breakout boards configure `CSB=3V3` (I2C mode) and `SDO=GND` (`0x76`) or `SDO=3V3` (`0x77`).
- Mount `J5` away from `TP4056` heat and aligned near the enclosure's sheltered ePTFE breather pinhole.

### 5. SSD1680 24-Pin FPC Boost Circuit (`2.2 Ω` `RESE`)

- `Q2` (`SI2302`) N-MOSFET (`GDR` gate drive, `RESE` **`2.2 Ω`** `R15` current-sense to `GND` — SSD1680 panels like `GDEY0213B74` require `2.0–3.0 Ω`, not `0.47 Ω`).
- `L1` (`47 µH` shielded inductor) + `D1`–`D3` (`MBR0530` Schottky diodes) generating `PREVGH`/`PREVGL`.
- `C13`–`C21` use **50 V rated** `1 µF` X7R `0805` MLCCs on all high-voltage boost rails (`VGH`/`PREVGH`, `VGL`/`PREVGL`, `VSH1`, `VSH2`, `VSL`, `VCOM`) to avoid DC-bias capacitance collapse.
- Pull `BS1` (FPC Pin 8) to `GND` for 4-wire SPI mode.

### 6. Portrait `34 × 66 mm` PCB & RF Placement

- PCB outline is **34 mm × 66 mm** (`1339 × 2598 mil`) in portrait orientation to fit cleanly inside the `42 × 76 × 18 mm` stem-mounted shell.
- Keep the `ESP32-C3-Zero` ceramic antenna and the `ATGM336H-5N31` + `J4` (`U.FL`) GNSS patch antenna clear of the e-ink panel's metal backing and battery cell.

## Phase 2B Frozen PCB Mechanical Coordinates

Origin `(0, 0)` is the bottom-left corner of the `34.0 × 66.0 mm` (`1339 × 2598 mil`) board (Y-up; `1 mm ≈ 39.37 mil`), mapped via `aux_axis_origin` / `grid_origin` at `(100.0, 116.0)` mm in `bike-speedometer.kicad_pcb`.

| Feature / Part | Layer | Center `(mil)` | Center `(mm)` | Notes |
| :--- | :--- | :--- | :--- | :--- |
| Board Outline | `Edge.Cuts` | `0..1339 × 0..2598` | `0..34.0 × 0..66.0` | 2-layer `1.6 mm` FR-4, `F.Cu`/`B.Cu` `GND` zone pour |
| `MH1`–`MH4` (`4× M2.0` NPTH) | `*.Cu` (`87 mil` drill) | `(110, 2480)`, `(1229, 2480)`, `(110, 380)`, `(1229, 380)` | `(2.79, 62.99)`, `(31.22, 62.99)`, `(2.79, 9.65)`, `(31.22, 9.65)` | `2.2 mm` unplated mounting holes |
| `J2` (`FPC-05F-24PH20`) | `F.Cu` (`rot=180`) | `(670, 2410)` | `(17.02, 61.21)` | FPC slot faces `+Y` top edge (panel rotated 180°) |
| `H1` / `H2` (`ESP32-C3-Zero`) | `F.Cu` (`rot=270` / `90`) | `(180, 1340)` / `(780, 1340)` | `(4.57, 34.04)` / `(19.81, 34.04)` | Exact `600 mil` (`15.24 mm`) row pitch; `H1.1` at `(180, 1740)` |
| Antenna Keepout (`rule_area`) | `F.Cu` + `B.Cu` | `380..580 × 860..1020` | `9.65..14.73 × 21.84..25.91` | `copperpour not_allowed` zone under Zero ceramic antenna |
| `U2` (`ATGM336H`) / `J4` (`U.FL`) | `F.Cu` (`rot=0` / `270`) | `(1095, 1615)` / `(965, 1275)` | `(27.81, 41.02)` / `(24.51, 32.39)` | Short direct `20 mil` `GNSS_RF` trace |
| `J5` (`1×4P` Barometer) | `F.Cu` (`rot=0`) | `(1065, 645)` | `(27.05, 16.38)` | Positioned away from `U5` (`TP4056`) heat |
| `U5` (`TP4056`) Thermal Via | `F.Cu`–`B.Cu` (`47/71 mil`) | `(380, 650)` | `(9.65, 16.51)` | Centered in `U5` EPAD for rear soldering-iron tack |
| `J1` (6P USB-C) | `F.Cu` (`rot=0`) | `(270, 130)` | `(6.86, 3.30)` | Mating opening faces `-Y` bottom edge |
| `SW1` (Single Tactile Button) | `B.Cu` (`rot=0`) | `(670, 180)` | `(17.02, 4.57)` | Only component on Bottom layer; centered on front chin |
| `J3` (JST-PH 2P LiPo) | `F.Cu` (`rot=180`) | `(1045, 220)` | `(26.54, 5.59)` | Cable entry faces `+Y` inward; `pad 4` mechanical tab trimmed to clear `MH4` |
