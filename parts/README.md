# Shared DIY Parts Library

Personal standardized component inventory & **preferred verified LCSC part-number whitelist** reused across all hardware projects in **blocke**. It is tailored for stencil-free `10x10 cm` hot-plate reflow, `0805` main passives, `3.3 V` / 1S LiPo / USB-C power architectures, and standardized `M2` / `M3` laser-cut acrylic enclosure fasteners.

> **No pre-stocking required:** `lcsc-bom.csv` serves as a verified `C#` / footprint whitelist rather than a mandatory upfront purchase list. Individual projects default to exporting a **FULL zero-reuse LCSC upload BOM** using these same preferred `C#` codes so leftover MOQ reels carry over cleanly to later builds.

## Inventory Files

| File | Scope | Notes |
| :--- | :--- | :--- |
| [lcsc-bom.csv](lcsc-bom.csv) | Preferred LCSC SMD whitelist | Verified `C#` codes: `0805` 1% resistors, capacitors (`100 nF`, `1 uF`, `4.7 uF`, `10 uF`, `22 uF`), MOSFETs, Schottky diodes, USB-C, `TP4056`, NTC, `LM66100`, JST-PH, LDO, tactile switch, LEDs |
| [non-lcsc-bom.csv](non-lcsc-bom.csv) | Off-LCSC stock | `0805` resistor sample book, `ESP32-C3 SuperMini` / `ESP32-C3-Zero`, `EC11` encoders, buzzers, standardized `M2`/`M3` hardware, magnets, foam, adhesives/tapes, hot-plate consumables |

## Ordering on LCSC

1. Open the LCSC BOM upload tool (`szlcsc.com`).
2. Upload [lcsc-bom.csv](lcsc-bom.csv).
3. Map `LCSC Part #` to **Part Number** (`商品编号`) and `Quantity` to **Quantity** (`数量 / 单套用量`), with set count = `1`.

## Maintenance Guidelines

- Promote a component here only if it is genuinely reusable across multiple projects.
- Keep project-specific sensors, displays, batteries, RF chokes, and special fastener lengths in each project's own BOM documentation.
- Always verify the live LCSC `C#` part number and package before adding a new entry to [lcsc-bom.csv](lcsc-bom.csv).
