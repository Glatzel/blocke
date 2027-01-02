# Hardware Design Reference

This document consolidates the repo-wide EDA, PCB, CAD, component-selection, and verification policies for **blocke** hardware projects.

## Reference-first EDA design

For any MCU, IC, sensor, or connector, **copy verified reference schematics and footprints verbatim** from official manufacturer datasheets/devkits (e.g., Espressif, Sensirion), Waveshare open schematics, KiCad 10 official standard libraries, LCSC product pages, or OSHWHub instead of designing from memory or guessing footprint dimensions.

## Standard ESP32 MCU policy

| Role | Part | Notes |
| --- | --- | --- |
| Bench experiments / prototyping | Waveshare `ESP32-C3-Zero` | Reuse [eda-lib/sheets/mcu_esp32c3_zero.kicad_sch](../../eda-lib/sheets/mcu_esp32c3_zero.kicad_sch). |
| Production Wi-Fi / BLE PCBs | `ESP32-C3-WROOM-02U-N4` (`C2926676`) + native USB-C `TYPE-C-31-M-12` (`C165948`) | 18-pin 1.27 mm castellated module with IPEX/U.FL external antenna. Reuse [eda-lib/sheets/mcu_esp32c3_wroom02u.kicad_sch](../../eda-lib/sheets/mcu_esp32c3_wroom02u.kicad_sch) and [eda-lib/sheets/usb_c_16p_native.kicad_sch](../../eda-lib/sheets/usb_c_16p_native.kicad_sch). |

Keep `ESP32-C3 SuperMini` only in historical `hygrothermograph-calendar` revisions; migrate on the next PCB spin.

## Stocked DIY parts library

- Reuse parts tracked in [parts/lcsc-bom.csv](../../parts/lcsc-bom.csv) and [parts/non-lcsc-bom.csv](../../parts/non-lcsc-bom.csv) before adding new SKUs.
- Follow [.agents/skills/diy-parts-library/SKILL.md](../../.agents/skills/diy-parts-library/SKILL.md) for hot-plate DIY assembly constraints (single-sided SMD, `0805` main passives, avoiding fine-pitch BGAs when simpler parts exist).

## Deterministic CAD and PCB verification

- **No visual checks unless explicitly requested or permitted by the user:** Do not run `solidcraft snapshot`, render/open PCB or CAD PNG screenshots, or perform image-based inspections.
- Prefer programmatic verification:
  - SolidCraft: `solidcraft eval`, `inspect.interference`, bounding-box and volume checks.
  - KiCad 10: `kicad-cli sch erc --severity-all`, `kicad-cli pcb drc`, netlist equivalence, footprint/pinout/polarity scripts.
- Keep only plain-text KiCad sources and SolidCraft native `.json` files in Git; keep generated outputs, STEP/STL/3MF exports, Gerbers, zips, and PNG previews gitignored.

## Python layout for EDA and CAD tooling

- Put importable helper packages under `python/` (e.g., `eda-lib/python/blocke_eda/`) and write NumPy-style docstrings verified by `numpydoc`.
- Put standalone CLI scripts under `scripts/` (e.g., `eda-lib/scripts/build_lib.py`, `hygrothermograph-calendar/scripts/build_eda.py`) so `lefthook`'s `numpydoc` check skips them (`exclude: ["**/scripts/**"]`).
