# Hardware Projects Roadmap

This living roadmap tracks hardware, enclosure, and shared-library milestones across **blocke** projects.

## Project status

| Project | Status | Summary |
| --- | --- | --- |
| `esp32-c3/crates/hygrothermograph` | Complete | Baseline SHT40 + 16x2 I2C LCD hygrothermograph with light sleep. |
| `hygrothermograph-calendar/` | Active | E-ink calendar/hygrothermograph with SSD1680 driver, UI SVGs, v8.1 KiCad 10 PCB, 4 mm laser-cut acrylic enclosure, and production firmware. See [../plans/feat-hygrothermograph-calendar.md](../plans/feat-hygrothermograph-calendar.md). |
| `eda-lib/` | Active | 13 reusable KiCad 10 hierarchical schematic blocks (`ERC = 0`). 5 verified, 8 draft. |
| `bike-speedometer/` | Paused | Preserved Phase A–C e-ink speedometer snapshot. See [../archive/plans/feat-bike-speedometer.md](../archive/plans/feat-bike-speedometer.md). |

## Near-term milestones

### `hygrothermograph-calendar`

- Fabricate and bring up `PCB v8.1` (fixes `LM66100DCKR` anti-backfeed when battery and debug USB are attached simultaneously, adds `L1` polarity silkscreen).
- Validate runtime battery life and weak-signal Wi-Fi recovery on real hardware.
- On the next PCB spin, migrate MCU from `ESP32-C3 SuperMini` to official **`ESP32-C3-WROOM-02U-N4` (`C2926676`)** with native USB-C (`TYPE-C-31-M-12`, `C165948`) per [../reference/hardware-design.md](../reference/hardware-design.md).

### `eda-lib`

- Promote draft schematic blocks to **Verified** after fabrication and bench bring-up:
  - `mcu_esp32c3_wroom02u`, `usb_c_16p_native`, `power_ldo_me6211_3v3`, `sensor_sht40_ic`.
  - `power_18650_1s`, `power_21700_1s`, `ui_ec11_encoder`, `audio_buzzer_passive`.
- Replace placeholder footprints (`BatteryHolder_21700_SMD_BH-21700-B1BJ001`, `Buzzer_SMD_8.5x8.5mm`) with exact ordered-SKU LCSC/EasyEDA footprints before fabrication.

### `bike-speedometer` (Paused)

- Revisit only after selecting a non-e-ink outdoor-readable display technology.
- Reuse `eda-lib/`, `model/`, and existing KiCad/SolidCraft workflows when resumed.
