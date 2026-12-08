# bike-speedometer

Waterproof, portrait stem-mounted GPS + barometer e-ink bicycle speedometer built on a Waveshare `ESP32-C3-Zero` carrier PCB (KiCad 10 / JLCPCB, `10×10 cm` hot-plate reflow friendly without a stencil).

## Design Goals

- **Strictly minimal metrics:** Speed (`km/h`), Trip Distance (`km`), Cumulative Elevation Gain (`+m`), and a compact battery indicator (`[||||]` / `%`).
- **Portrait stem-mounted E-Ink (`176×264`):** 2.7" B&W `GDEY027T91` (`SSD1680`) in vertical orientation with ~0.3 s fast partial refresh and 0 µA image retention when powered off.
- **High-sensitivity active GNSS:** `ATGM336H-5N31` paired with an `18×18×4 mm` active 3.3 V GPS+BDS ceramic patch antenna in a dedicated top forehead bay for strong tree-canopy reception.
- **Long-life battery & summer thermal safety:** `604060` (`~1500–2200 mAh`) 1S LiPo (~30–40 h runtime), `500 mA` `TP4056` charging with `0–45°C` NTC thermal cutoff, `LM66100DCKR` ideal-diode（理想二极管） power path, and a **white/light-grey heat-resistant shell** (`SLA 9000R` / `ASA` / `PETG`) to limit summer solar heating.
- **Single-button control:** One tactile button on the bottom-front chin handles Power ON/OFF, Full Refresh, and Trip Clear.
- **DIY hot-plate friendly:** Uses a castellated（邮票孔） SMD Waveshare `ESP32-C3-Zero`, `0805` main passives (`0603` only for the `47 nH` GNSS RF choke（射频扼流电感）), bare `DPS310XTSA1` (`VLGA-8`) barometer, and a `10×10 cm` constant-temperature hot plate (no stencil required).
- **Simple budget waterproofing:** Light-colored flat-bottom 3D-printed shell (`22.8 mm` thick) for an off-the-shelf 3M VHB Garmin quarter-turn quick-release mount（佳明快拆底座）, off-the-shelf `45.0 × 66.0 × 0.33 mm` 3.0" camera tempered glass lens bonded directly to the panel and sealed with 3M VHB 4905 / B-7000 (and 704 paste RTV silicone for the silicone button membrane), conformal-coated（涂三防漆） PCB, ePTFE（膨体聚四氟乙烯） barometer vent, stock `M2.0 × 16 mm` closure screws, and USB-C silicone plug.

## Display Layout

`176×264` portrait view:

```text
┌──────────────────┐
│ GPS...    [||||] │
│       28.4       │
│       km/h       │
├──────────────────┤
│     12.4 km      │
├──────────────────┤
│     +142 m       │
└──────────────────┘
```

- Top section: Minimal `GPS...` fix status + battery level icon, and large bold speed in `km/h` (1 Hz partial refresh).
- Middle section: Trip distance (`km`).
- Bottom section: Cumulative elevation gain (`+... m`).
- Powered-off state: Retains the final summary or a clean `OFF` / `LOW BAT` screen at 0 µA.

## Single-Button UX

| Current State | Gesture | Action |
| :--- | :--- | :--- |
| **OFF** (deep sleep) | Hold **2 s** | Power ON (enable GNSS, barometer, e-ink) |
| **ON** | Hold **2 s** | Power OFF (draw OFF screen, cut GNSS rail, enter deep sleep) |
| **ON** | **Double-press** | Clear trip (`distance = 0.0 km`, `climb = +0 m`, full e-ink refresh) |
| **ON** | **Single short press** | Force full e-ink refresh (clears partial-refresh ghosting) |

## Repository Layout

- `bike-speedometer/` — Standalone speedometer docs, version-controlled KiCad 10 project (`eda/`), SolidCraft native plain-text 3D enclosure designs (`enclosure/*.json`), and future standalone workspace (`crates/core`, `crates/firmware`).
- `../model/` — Shared SolidCraft native plain-text (`.json`) 3D reference models for off-board components (`gdey027t91`, `lipo_604060`, `esp32_c3_zero`, `gnss_active_18x18`, `tempered_glass_45x66`).
- `../driver/crates/` — Reusable `no_std` `embedded-hal` v1.0 drivers (`driver-dps310`, `driver-ssd1680`) shared at the repo root.

## Documentation

- [Implementation Plan](PLAN.md)
- [Bill of Materials & Power Budget](docs/bom.md)
- [Hardware Pinout & KiCad 10 Notes](docs/hardware.md)
- [Waterproofing & Enclosure Guide](docs/enclosure.md)
- [Assembly Guide (English)](docs/assembly.md)
- [装配指南 (中文)](docs/assembly.zh-CN.md)

## KiCad 10 & JLCPCB Workflow

The repo-local plugins in `../.agents/plugins/kicad/` and `../.agents/plugins/solidcraft/` configure the `kicad` (`kicad-mcp-kipy`) and `solidcraft` (`solidcraft-cli`) MCP servers and agent skills. Only plain-text KiCad sources and SolidCraft native `*.json` designs are tracked in Git; all generated outputs and binary files are gitignored.

- **JLCPCB KiCad 10 Plugins:** Installed **Fabrication Toolkit** (`5.3.1`) and **KiCAD JLCPCB tools** (`2026.04.03`) in KiCad 10 PCM (`%USERPROFILE%\Documents\KiCad\10.0\3rdparty\`). Both read the `LCSC` property populated on all schematic symbols and PCB footprints.
- **Headless ERC / DRC & Manufacturing Exports:**

```bash
kicad-cli sch erc --severity-error --exit-code-violations --format json -o eda/output/erc.json eda/bike-speedometer.kicad_sch
kicad-cli pcb drc --severity-error --exit-code-violations --format json -o eda/output/drc.json eda/bike-speedometer.kicad_pcb
kicad-cli pcb export gerbers -o eda/output/gerbers --use-drill-file-origin --no-x2 --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts eda/bike-speedometer.kicad_pcb
kicad-cli pcb export drill -o eda/output/gerbers --format excellon --excellon-units mm --drill-origin plot eda/bike-speedometer.kicad_pcb
kicad-cli pcb export pos -o eda/output/pos.csv --format csv --units mm --side both --use-drill-file-origin eda/bike-speedometer.kicad_pcb
kicad-cli sch export bom -o eda/output/bom.csv --fields "Reference,Value,Footprint,LCSC,\${QUANTITY}" --labels "Reference,Value,Footprint,LCSC,Qty" --group-by "\${VALUE},\${FOOTPRINT},LCSC" eda/bike-speedometer.kicad_sch
```
