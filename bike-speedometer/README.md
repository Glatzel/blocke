# bike-speedometer

Waterproof, portrait stem-mounted GPS + barometer e-ink bicycle speedometer built on a Waveshare `ESP32-C3-Zero` carrier PCB (KiCad 10 / JLCPCB, soldering-iron friendly).

## Design Goals

- **Strictly minimal metrics:** Speed (`km/h`), Trip Distance (`km`), and Cumulative Elevation Gain (`+m`).
- **Portrait stem-mounted E-Ink (`122×250`):** 2.13" B&W (`SSD1680`) in vertical orientation with ~0.3 s fast partial refresh and 0 µA image retention when powered off.
- **Single-button control:** One tactile button on the bottom-front chin handles Power ON/OFF and Trip Clear.
- **Soldering-iron friendly:** Uses a Waveshare `ESP32-C3-Zero` (2×9P 2.54 mm castellated/header pins), 0805 passives, 6-pin USB-C, and a 1×4P 2.54 mm header for the barometer breakout.
- **Simple budget waterproofing:** 3D-printed PETG/ASA stem shell, TPU/RTV perimeter seal, conformal-coated PCB, ePTFE barometer vent, and USB-C silicone plug.

## Display Layout

122×250 portrait view:

```text
┌──────────────┐
│     28.4     │
│     km/h     │
├──────────────┤
│   12.4 km    │
├──────────────┤
│   +142 m     │
└──────────────┘
```

- Top section: Large bold speed in `km/h` (1 Hz partial refresh). Shows a minimal `GPS...` indicator when waiting for a satellite fix.
- Middle section: Trip distance (`km`).
- Bottom section: Cumulative elevation gain (`+... m`).
- Powered-off state: Retains the final summary or a clean `OFF` screen at 0 µA.

## Single-Button UX

| Current State | Gesture | Action |
| :--- | :--- | :--- |
| **OFF** (deep sleep) | Hold **2 s** | Power ON (enable GNSS, barometer, e-ink) |
| **ON** | Hold **2 s** | Power OFF (draw OFF screen, cut GNSS rail, enter deep sleep) |
| **ON** | **Double-press** | Clear trip (`distance = 0.0 km`, `climb = +0 m`, full e-ink refresh) |
| **ON** | **Single short press** | Force full e-ink refresh (clears partial-refresh ghosting) |

## Repository Layout

- `bike-speedometer/` — Standalone speedometer docs, version-controlled KiCad 10 project (`eda/bike-speedometer/`), parametric SolidCraft 3D shell scripts (`enclosure/scripts/*.json`), and future standalone workspace (`crates/core`, `crates/firmware`).
- `../driver/crates/` — Reusable `no_std` `embedded-hal` v1.0 drivers (`driver-dps310`, `driver-ssd1680`) shared at the repo root.

## Documentation

- [Implementation Plan](PLAN.md)
- [Bill of Materials & Power Budget](docs/bom.md)
- [Hardware Pinout & KiCad 10 Notes](docs/hardware.md)
- [Waterproofing & Enclosure Guide](docs/enclosure.md)

## KiCad 10 & JLCPCB Workflow

The repo-local KiCad plugin in `../.agents/plugins/kicad/` configures the `kicad` MCP server (`kicad-mcp-kipy` over KiCad 10's IPC API) and agent skill for headless `kicad-cli` checks and JLCPCB exports. Only plain-text KiCad sources and `enclosure/scripts/*.json` are tracked in Git; all generated outputs and binary files are gitignored.

- **JLCPCB KiCad 10 Plugins:** Installed **Fabrication Toolkit** (`5.3.1`) and **KiCAD JLCPCB tools** (`2026.04.03`) in KiCad 10 PCM (`%USERPROFILE%\Documents\KiCad\10.0\3rdparty\`). Both read the `LCSC` property populated on all schematic symbols and PCB footprints.
- **Headless ERC / DRC & Manufacturing Exports:**

```bash
kicad-cli sch erc --severity-error --exit-code-violations --format json -o eda/output/erc.json eda/bike-speedometer/bike-speedometer.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations --format json -o eda/output/drc.json eda/bike-speedometer/bike-speedometer.kicad_pcb
kicad-cli pcb export gerbers -o eda/output/gerbers --use-drill-file-origin --no-x2 --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts eda/bike-speedometer/bike-speedometer.kicad_pcb
kicad-cli pcb export drill -o eda/output/gerbers --format excellon --excellon-units mm --drill-origin plot eda/bike-speedometer/bike-speedometer.kicad_pcb
kicad-cli pcb export pos -o eda/output/pos.csv --format csv --units mm --side both --use-drill-file-origin eda/bike-speedometer/bike-speedometer.kicad_pcb
kicad-cli sch export bom -o eda/output/bom.csv --fields "Reference,Value,Footprint,LCSC,\${QUANTITY}" --labels "Reference,Value,Footprint,LCSC,Qty" --group-by "\${VALUE},\${FOOTPRINT},LCSC" eda/bike-speedometer/bike-speedometer.kicad_sch
```
