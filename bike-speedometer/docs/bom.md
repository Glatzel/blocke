# Bill of Materials & Power Budget

Target budget: **~$10–$14 USD per unit** (DIY, soldering-iron friendly using `0805` passives, `2.54 mm` headers, and a Waveshare `ESP32-C3-Zero` module).

> **Note:** All LCSC part numbers below are populated in the `LCSC` field of every KiCad 10 symbol and footprint (recognized by **Fabrication Toolkit**, **KiCAD JLCPCB tools**, and `kicad-cli sch export bom`). If ordering JLCPCB SMT assembly for any SMD parts, verify live stock and Basic/Extended status in the JLCPCB SMT library.

## Carrier PCB BOM (KiCad 10 / LCSC)

| Ref | Component | Value / Spec | Package | LCSC Part # | Qty | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| H1, H2 | **ESP32-C3-Zero Headers** | `B-2100S09P-A110` 1×9P 2.54 mm | HDR-TH 9P | `C49423285` | 2 | Mates with Waveshare `ESP32-C3-Zero` (15.24 mm row pitch; solder Zero castellated or via pin headers) |
| J5 | **Barometer Header** | `B-2100S04P-A110` 1×4P 2.54 mm | HDR-TH 4P | `C124378` | 1 | Mates with 4-pin `SPL06-001` / `DPS310` I2C breakout module |
| U2 | **ATGM336H-5N31** | GPS + BDS GNSS module | SMD 10.1×9.7 mm | `C90770` | 1 | Castellated pads (1.1 mm pitch), 3.3 V UART 9600 baud NMEA-0183 |
| U5 | **TP4056** | 1S Li-Ion charger | ESOP-8 | `C382139` | 1 | Add 2.5 mm thermal via under EPAD for iron soldering; `R3 = 2 kΩ` (~580 mA) |
| Q1 | **AO3401A** | P-MOSFET 30 V 4 A | SOT-23 | `C5122001` | 1 | High-side GNSS power switch (0 µA off-state) |
| Q2 | **SI2302** | N-MOSFET 20 V 3 A | SOT-23 | `C181087` | 1 | SSD1680 e-ink boost switcher |
| D1–D5 | **MBR0530** | Schottky 30 V 0.5 A | SOD-123 | `C475718` | 5 | D1–D3: SSD1680 boost; D4–D5: `VBUS`/`VBAT` OR-ing to `VSYS` |
| J1 | **TYPE-C-31-M-17** | USB-C 6-pin power-only | SMD 6P | `C283540` | 1 | Wide power-only pads, easy iron drag-soldering |
| J2 | **FPC-05F-24PH20** | 24-pin 0.5 mm bottom-contact ZIF | SMD 24P | `C2856805` | 1 | For 2.13" SSD1680 e-ink bare panel |
| J3 | **S2B-PH-SM4-TB** | JST-PH 2-pin battery header | SMD 2P | `C295747` | 1 | 1S LiPo connector |
| J4 | **U.FL-R-SMT-1(10)** | IPEX / U.FL RF receptacle | SMD | `C88373` | 1 | Connects external 1575.42 MHz GNSS patch antenna |
| L1 | **CDRH4D18CNP-470PC** | 47 µH shielded inductor | SMD 4.9×4.9 mm | `C17627941` | 1 | SSD1680 boost inductor |
| SW1 | **TS-1187A-B-A-B** | Tactile switch 6×6 mm | SMD 4P | `C318884` | 1 | Single user button (`GPIO3`) |
| LED1 | **KT-0805R** | Red 0805 LED | 0805 | `C84256` | 1 | `TP4056` charging indicator |
| LED2 | **19-217/GHC** (0805) | Green 0805 LED | 0805 | `C2297` | 1 | `TP4056` charge-complete indicator |
| R12 | **100 Ω** | 0805 1% | 0805 | `C17408` | 1 | `Q1` gate series resistor |
| R4, R5, R13, R14 | **1 kΩ** | 0805 1% | 0805 | `C17513` | 4 | LED limiters + UART back-power protection |
| R3 | **2 kΩ** | 0805 1% | 0805 | `C17604` | 1 | `TP4056` `PROG` charge-current resistor |
| R9, R10 | **4.7 kΩ** | 0805 1% | 0805 | `C17673` | 2 | I2C pull-ups (`SDA`/`SCL`) |
| R1, R2 | **5.1 kΩ** | 0805 1% | 0805 | `C27834` | 2 | USB-C `CC1`/`CC2` pull-downs |
| R8 | **10 kΩ** | 0805 1% | 0805 | `C17414` | 1 | `EPD_CS` (`GPIO2`) strapping pull-up |
| R6, R11 | **100 kΩ** | 0805 1% | 0805 | `C17407` | 2 | `BTN_PWR` pull-up + `Q1` gate pull-up |
| R15 | **2.2 Ω** | 0805 1% | 0805 | `C17521` | 1 | `SSD1680` `RESE` current-sense resistor |
| C6, C11, C12 | **100 nF 50 V** | X7R 0805 | 0805 | `C49678` | 3 | Button debounce + GNSS/baro decoupling |
| C13–C21 | **1 µF 50 V** | X7R 0805 | 0805 | `C28323` | 9 | `SSD1680` boost & charge-pump caps |
| C1–C3, C10 | **10 µF 25 V** | X5R 0805 | 0805 | `C15850` | 4 | `VBUS`, `VBAT`, `VSYS`, and `3V3_GNSS` bulk caps |

## Off-Board Modules & Mechanical Items

| Item | Spec | Approx. Cost | Notes |
| :--- | :--- | :--- | :--- |
| **MCU Board** | Waveshare `ESP32-C3-Zero` (4 MB Flash, onboard `ME6217C33M5G` LDO, USB-C, WS2812) | ~$3.00 | User-supplied; solder directly via castellated edges or `H1`/`H2` headers |
| **Barometer Module** | 4-pin `SPL06-001` or `DPS310` I2C breakout (`VCC`, `GND`, `SCL`, `SDA`) | ~$0.80 | Plugs into `J5`; verify pin order matches `J5` |
| **E-Ink Panel** | 2.13" 122×250 B&W bare panel (`SSD1680`, e.g. `GDEY0213B74`, `29.2 × 59.2 mm`) | ~$4.50 | Supports ~0.3 s fast partial refresh |
| **GNSS Antenna** | 1575.42 MHz 50 Ω passive ceramic patch with U.FL/IPEX pigtail (`15×15` or `18×18 mm`) | ~$0.80 | Plugs into `J4`; mounted above PCB top edge clear of e-ink backing |
| **Battery** | 1S 3.7 V LiPo 600–800 mAh (`≤ 6 × 25 × 40 mm`) with built-in PCM & JST-PH 2.0 2P plug | ~$2.00 | Must include PCM; verify polarity against `J3` (`Pin 1 = VBAT+`, `Pin 2 = GND-`) before plugging in |
| **Fasteners** | 4× `M2.0 × 14 mm` stainless screws (`head Ø ≤ 4.0 mm`) + 4× `M2.0 × 4–5 mm` stainless screws | ~$0.50 | Closure screws (`M2.0 × 14`) + PCB-to-standoff screws (`M2.0 × 4–5`, `ID 1.8 mm`) |
| **Stem Mounting** | Elastic Velcro strap (`width ≤ 25 mm`, `thickness ≤ 2.5 mm`) + 2 mm adhesive EPDM anti-slip pad | ~$0.80 | Passes through `28.0 × 3.2 mm` bottom tunnel; EPDM pad lines `R 19 mm` stem arch |
| **Window & Waterproofing** | `30.0 × 60.0 × 1.5 mm` clear acrylic/PC lens (`R 1.5 mm` corners), `0.3 mm` soft silicone sheet (Shore 30A–50A, cut to `Ø 10.5 mm` button seal disc), neutral-cure RTV silicone (704/705), `Ø 5–8 mm` ePTFE vent sticker, USB-C silicone plug, optional conformal coating | ~$1.50 | See [enclosure.md](enclosure.md) |

## Power Budget & Runtime Estimate

| Mode | Subsystem Draw | Total Draw | Notes |
| :--- | :--- | :--- | :--- |
| **Active Riding** | ESP32-C3 (no Wi-Fi/BLE, light sleep between 1 Hz ticks) ~10–15 mA + ATGM336H ~22–25 mA + SPL06 ~0.02 mA + SSD1680 avg ~1–2 mA | **~35–42 mA** | **~14–22 hours** on a 600–800 mAh LiPo |
| **Powered OFF (Deep Sleep)** | ESP32-C3 deep sleep ~5 µA + onboard `ME6217` Iq + `AO3401A` GNSS cut (0 µA) + SSD1680 sleep (~1 µA) | **< 80 µA** | Months of standby |
