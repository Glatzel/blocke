# Shared KiCad 10 Schematic & Footprint Library (`eda-lib`)

Reusable KiCad 10 schematic blocks, shared symbol/footprint libraries, and Python EDA builder modules shared across hardware projects in **blocke**.

All blocks follow the **Reference-First Rule**: schematics and footprints are copied directly from official manufacturer references (Espressif, Sensirion, Waveshare), KiCad 10 official standard libraries, LCSC, and hardware-verified designs in this repository.

## Directory Layout

- [symbols/blocke.kicad_sym](symbols/blocke.kicad_sym) — Shared KiCad 10 symbol library with verified `LCSC` `C#` properties (26 symbols).
- [footprints/blocke.pretty/](footprints/blocke.pretty/) — Shared KiCad 10 footprint library (27 footprints: 18 hardware-verified project footprints + 7 official KiCad 10 standard footprints + 2 draft placeholders).
- [sheets/](sheets/) — 13 native KiCad 10 reusable hierarchical sheets (`.kicad_sch`).
- [eda-lib.kicad_pro](eda-lib.kicad_pro) & [eda-lib.kicad_sch](eda-lib.kicad_sch) — Master integration testbench instantiating all 13 sheets (`kicad-cli sch erc --severity-all` = **0 errors, 0 warnings**).
- [python/blocke_eda/](python/blocke_eda/) — Python library (`parts`, `symbols`, `footprints`, `schematic`, `blocks`) for programmatic project `build_eda.py` scripts.
- [scripts/build_lib.py](scripts/build_lib.py) — Deterministic generator + `kicad-cli` ERC and XML netlist verifier.

## MCU Standard

- **Bench experiments / prototyping:** [sheets/mcu_esp32c3_zero.kicad_sch](sheets/mcu_esp32c3_zero.kicad_sch) (**Waveshare `ESP32-C3-Zero`**).
- **Production Wi-Fi / BLE PCBs:** [sheets/mcu_esp32c3_wroom02u.kicad_sch](sheets/mcu_esp32c3_wroom02u.kicad_sch) (official Espressif **`ESP32-C3-WROOM-02U-N4`**, `C2926676` — 18-pin `1.27 mm` castellated pads for easy hot-plate/iron soldering + built-in IPEX/U.FL external antenna connector + native USB-C flashing via [sheets/usb_c_16p_native.kicad_sch](sheets/usb_c_16p_native.kicad_sch)).
- Ceramic-antenna `ESP32-C3 SuperMini` is retired from `eda-lib/` and `parts/` to reduce SKUs (`hygrothermograph-calendar` keeps it only as a historical revision; future PCB spins should migrate to `ESP32-C3-WROOM-02U-N4`).

## Reusable Circuit Blocks

| Sheet | Status | Ref Base | Exposed Ports | Highlights |
| :--- | :---: | :---: | :--- | :--- |
| [sheets/eink_24p_ssd1680.kicad_sch](sheets/eink_24p_ssd1680.kicad_sch) | **Verified** | `400` | `3V3`, `GND`, `EPD_MOSI`, `EPD_SCK`, `EPD_CS`, `EPD_DC`, `EPD_RST`, `EPD_BUSY` | Exact `DESPI-C02 V1.0` 24P 0.5 mm FPC (`AFC07-S24ECC-00` `C11092`), `10 uH` `L1` (`C350665`), `AO3400A` (`C20917`), `B5819W` ×3, `3R` `RESE`/`BS`, `10k` `CS` pull-up, full charge-pump caps |
| [sheets/power_lipo_1s_tp4056.kicad_sch](sheets/power_lipo_1s_tp4056.kicad_sch) | **Verified** | `100` | `GND`, `VBUS`, `VBAT`, `VSYS`, `VBAT_ADC` | Protected 1S pouch LiPo: USB-C 6P (`C283540`) + `TP4056` (`C382139`, `500 mA` `2.4k`, NTC 0–45°C, dual LEDs) + `JST-PH` (`C295747`) + `AO3401A` (`C15127`) + `LM66100DCKR` (`C2869734`, `CE=VSYS` v8.1 anti-backfeed) + `B5819W` OR-ing + `470k/470k` ADC divider |
| [sheets/power_18650_1s.kicad_sch](sheets/power_18650_1s.kicad_sch) | Draft | `200` | `GND`, `VBUS`, `VBAT`, `VSYS`, `VBAT_ADC` | 1S `18650` holder (official KiCad `Keystone_1042` footprint; `C2988620`) + onboard **`DW01A` (`C351410`) + `FS8205A` (`C16052`)** protection + `TP4056` **`1 A` (`1.2k` `C17379`)** + NTC + `AO3401A` + `LM66100` v8.1 + ADC |
| [sheets/power_21700_1s.kicad_sch](sheets/power_21700_1s.kicad_sch) | Draft | `300` | `GND`, `VBUS`, `VBAT`, `VSYS`, `VBAT_ADC` | 1S `21700` holder (`BH-21700-B1BJ001` `C20606791`) + onboard **`DW01A` + `FS8205A`** protection + `TP4056` `1 A` + NTC + `AO3401A` + `LM66100` v8.1 + ADC |
| [sheets/power_ldo_me6211_3v3.kicad_sch](sheets/power_ldo_me6211_3v3.kicad_sch) | Draft | `700` | `VIN`, `EN`, `GND`, `VOUT_3V3` | `ME6211C33M5G-N` (`C82942`, official KiCad `SOT-23-5`) 3.3 V 500 mA LDO + `1 uF` in + `10 uF` out |
| [sheets/usb_c_16p_native.kicad_sch](sheets/usb_c_16p_native.kicad_sch) | Draft | `750` | `GND`, `VBUS`, `USB_DP`, `USB_DN` | HRO `TYPE-C-31-M-12` (`C165948`, official KiCad footprint) + `2× 5.1 kΩ` CC1/CC2 + `D+/D-` for direct ESP32-C3 USB-JTAG flashing |
| [sheets/mcu_esp32c3_wroom02u.kicad_sch](sheets/mcu_esp32c3_wroom02u.kicad_sch) | Draft | `500` | `3V3`, `GND`, `GPIO0..10`, `USB_DP`, `USB_DN`, `GPIO20_RX`, `GPIO21_TX` | **Espressif official reference**: `ESP32-C3-WROOM-02U-N4` (`C2926676`, official KiCad footprint, 18P `1.27 mm` castellated + IPEX), `10 uF + 100 nF` decoupling, `10 kΩ + 1 uF` EN RC + `RST` switch, `10 kΩ` strapping pull-ups (`GPIO2/8/9`) + `BOOT` switch |
| [sheets/mcu_esp32c3_zero.kicad_sch](sheets/mcu_esp32c3_zero.kicad_sch) | **Verified** | `550` | `VSYS`, `GND`, `3V3`, `GPIO0..10`, `GPIO18..21` | Waveshare `ESP32-C3-Zero` module for bench prototyping and experiments |
| [sheets/sensor_gy_sht40.kicad_sch](sheets/sensor_gy_sht40.kicad_sch) | **Verified** | `600` | `3V3`, `GND`, `I2C_SDA`, `I2C_SCL` | `GY-SHT40` 1×4P 2.54 mm bent header (`SDA/SCL/GND/VIN`); reuses onboard pull-ups and decoupling |
| [sheets/sensor_sht40_ic.kicad_sch](sheets/sensor_sht40_ic.kicad_sch) | Draft | `650` | `3V3`, `GND`, `I2C_SDA`, `I2C_SCL` | **Sensirion official reference**: `SHT40-AD1B-R2` (`C2909890`, official KiCad `Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad`) + **3 passives**: `100 nF` VDD cap + `2× 10 kΩ` I2C pull-ups |
| [sheets/ui_button_rc.kicad_sch](sheets/ui_button_rc.kicad_sch) | **Verified** | `800` | `3V3`, `GND`, `BTN_OUT` | Active-low `TS-1187A` (`C318884`) + `100 kΩ` (`C149504`) + `100 nF` (`C49678`) RC hardware debounce |
| [sheets/ui_ec11_encoder.kicad_sch](sheets/ui_ec11_encoder.kicad_sch) | Draft | `850` | `3V3`, `GND`, `ENC_A`, `ENC_B`, `ENC_SW` | Vertical THT `EC11` (official KiCad `RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm`) + `3× 10 kΩ` pull-ups + `3× 100 nF` RC filters |
| [sheets/audio_buzzer_passive.kicad_sch](sheets/audio_buzzer_passive.kicad_sch) | Draft | `900` | `VSYS`, `GND`, `BZ_PWM` | `8.5×8.5 mm` SMD passive buzzer driven by low-side `AO3400A` + `10 kΩ` gate pull-down + `B5819W` flyback diode |

> [!WARNING]
> **Pre-fabrication checks for Draft blocks:**
>
> - `BatteryHolder_21700_SMD_BH-21700-B1BJ001` (`C20606791`) and `Buzzer_SMD_8.5x8.5mm` are placeholder envelopes; replace with exact LCSC/EasyEDA footprints for the ordered SKU before PCB fabrication. (Also cross-check `Keystone_1042` against the ordered 18650 holder SKU.)
> - For `1 A` charging on `power_18650_1s` / `power_21700_1s`, place stitched GND thermal vias under the `TP4056` exposed pad (`Pin 9`).
> - Pair `mcu_esp32c3_wroom02u` with an external `2.4 GHz` IPEX/U.FL FPC adhesive antenna routed away from battery foil and copper pours.

## Usage

### 1. In KiCad 10 GUI (Hierarchical Sheets)

1. In your project's `sym-lib-table` and `fp-lib-table`, register `blocke` pointing to `../../eda-lib/symbols/blocke.kicad_sym` and `../../eda-lib/footprints/blocke.pretty`.
2. Use **Place → Add Hierarchical Sheet** and select any file under `eda-lib/sheets/`.
3. Run **Import Sheet Pins** to pull in all exposed ports and wire them to your top-level rails and MCU GPIOs.

### 2. In Python (`build_eda.py`)

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "eda-lib" / "python"))

from blocke_eda import blocks
from blocke_eda.schematic import SchematicBuilder

sch = SchematicBuilder(
    "my-project", "main", "My Board", "Built from eda-lib", label_mode="global"
)
blocks.add_power_18650_1s(sch, origin=(20, 20), ref_base=200, emit_ports=False)
blocks.add_power_ldo_me6211_3v3(sch, origin=(20, 310), ref_base=700, emit_ports=False)
blocks.add_usb_c_16p_native(sch, origin=(175, 310), ref_base=750, emit_ports=False)
blocks.add_mcu_esp32c3_wroom02u(sch, origin=(240, 20), ref_base=500, emit_ports=False)
blocks.add_eink_24p_ssd1680(sch, origin=(460, 20), ref_base=400, emit_ports=False)
blocks.add_sensor_sht40_ic(sch, origin=(460, 270), ref_base=650, emit_ports=False)
```

### 3. Regenerate & Verify ERC

```bash
pixi run --manifest-path hygrothermograph-calendar/pixi.toml python eda-lib/scripts/build_lib.py
```

This regenerates all symbols, footprints (copying official KiCad 10 standard footprints verbatim), sheets, and the master testbench, then runs `kicad-cli sch erc --severity-all` and exports an XML netlist into gitignored `eda-lib/output/`.
