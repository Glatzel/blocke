---
name: diy-parts-library
description: >-
  Use when designing any new hardware project, selecting electronic or mechanical
  components, creating KiCad schematics or PCBs, designing 3D enclosures, or
  generating procurement BOMs in this repository. Enforces reusing the stocked
  DIY parts library in parts/ and hot-plate DIY assembly constraints.
---

# DIY Parts Library Reuse Workflow

Before selecting parts or drawing schematics, PCBs, or enclosures for any hardware project in `blocke`, consult the shared DIY parts inventory at the repository root.

## Inventory Files

- [parts/lcsc-bom.csv](../../../parts/lcsc-bom.csv) — Standardized LCSC SMD passives, MOSFETs, diodes, power/charging ICs, connectors, switches, and LEDs.
- [parts/non-lcsc-bom.csv](../../../parts/non-lcsc-bom.csv) — Off-LCSC reusable stock (0805 resistor sample book, MCU modules, EC11 encoders, buzzers, M2 fasteners, magnets, and hot-plate soldering consumables).

## Design Rules

1. **Read inventory first:** Load both CSV files before proposing a hardware architecture or BOM.
2. **Reuse before adding new SKUs:** Default to stocked parts whenever electrically and mechanically suitable:
   - Resistors: verified UNI-ROYAL `0805` 1% `C#` codes in `parts/lcsc-bom.csv` (preferred whitelist) or the `0805` 1% sample book.
   - Capacitors: `0805` `100 nF`, `1 uF`, `4.7 uF` (`C1779`), `10 uF`, `22 uF` from `parts/lcsc-bom.csv`.
   - Switching & protection: `AO3401A` (`C15127`), `AO3400A` (`C20917`), `B5819W` (`C8598`).
   - Power & battery ecosystem: `TYPE-C-31-M-17` (`C283540`), `TP4056` (`C382139`) + `10 kOhm B3950` `0805` NTC (`C2892549`), `LM66100DCKR` (`C2869734`), `S2B-PH-SM4-TB` (`C295747`), `ME6211C33M5G-N` (`C82942`).
   - UI & mechanical: `TS-1187A` (`C318884`), `0805` red/green LEDs (`C84256`/`C2297`), vertical THT `EC11` (`15 mm` knurled shaft, 20 detents, positive pulse, 5-pin with switch).
   - Standardized fasteners (DIN912 304 stainless socket cap screws + dual-diagonal heat-set inserts + DIN934 hex nuts + PA66 nylon flat washers):
     - `M2` (compact enclosures): `M2x6`, `M2x8`, `M2x12`, `M2x16` + `M2x4x3.2` dual-diagonal inserts (`dia 2.85 mm` laser-cut pilot holes in `4.0 mm` acrylic) + `M2` hex nuts + `M2x5x1` PA66 nylon flat washers.
     - `M3` (desktop/structural builds): `M3x8`, `M3x12`, `M3x16`, `M3x20` + `M3x5x5.0` dual-diagonal inserts (`dia 4.5 mm` laser-cut pilot holes in `5.0 mm` acrylic) + `M3` hex nuts + `M3x7x1` PA66 nylon flat washers.
   - MCU: Prefer `ESP32-C3 SuperMini` (lower-cost default for new DIY projects) or `Waveshare ESP32-C3-Zero` (3D envelope in `model/esp32_c3_zero.json`) when their GPIO/memory/radio specs fit the project.
3. **Single-board & JLCPCB cost constraints:**
   - Default to a **single 2-layer PCB `≤ 100 × 100 mm`** (standard `1.6 mm` FR4, green soldermask, HASL) to fit JLCPCB's free coupon tier and avoid doubling PCB fabrication/shipping cost.
   - Avoid secondary button/sensor sub-boards and inter-board jumper wires; place front-facing SMD switches or right-angle switches directly on the main PCB.
   - Do not duplicate passives already populated on breakout modules (e.g. `GY-SHT40` already includes I2C pull-ups and decoupling capacitors).
   - Reuse stocked fastener sizes (e.g. keep all screws `M2` when only `M2` is stocked) before introducing new sizes.
4. **Acrylic enclosure default (lowest-cost DIY):** Default all future enclosures to **uniform-thickness laser-cut PMMA (acrylic) mortise-and-tenon assembly** (avoid costly 3D printing for non-mass-production DIY). Bond only the 4-sidewall mid-frame with `Low-Viscosity Acrylic UV Adhesive` (`365 nm` UV cure, eco-friendly / solvent-free) while keeping front/rear plates screw-removable via DIN912 screws, dual-diagonal brass heat-set inserts, and PA66 nylon flat washers; press displays directly against clear front acrylic without separate tempered glass; keep adhesives minimal (`Low-Viscosity Acrylic UV Adhesive` + `3M VHB 4905` only).
5. **Hot-plate DIY soldering constraints:** Target a `10x10 cm` hot plate with no stencil. Keep main passives `0805`, favor single-sided `F.Cu` SMD hot-plate reflow, avoid `0402` or fine-pitch BGAs unless electrically mandatory. When a PCB doubles as a flat screen backplate and a few parts must sit on `B.Cu` (e.g. a ZIF connector and front SMD buttons), keep `B.Cu` strictly hand-soldered with **`≥ 2.5–3.0 mm` iron drag-solder clearance**, and use castellated/SMD pads for modules (`ESP32-C3 SuperMini`, `GY-SHT40`) so no THT pins protrude beneath the display glass.
6. **Export FULL zero-reuse BOMs by default:** Project production exports should output a **FULL zero-reuse LCSC upload BOM** (every SMD part populated with its verified preferred `C#` from `parts/lcsc-bom.csv`) so new builds can order cleanly without assuming pre-stocked drawers. In documentation, keep clearly separating LCSC SMD parts from external Taobao/PDD modules and mechanical hardware.
7. **Keep `parts/` curated:** Only add a newly chosen component to `parts/` if it is expected to be reused across multiple future projects, and always verify its live LCSC `C#` code before adding it to `parts/lcsc-bom.csv`.
