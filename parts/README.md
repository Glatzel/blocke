# Shared DIY Parts Library

Personal standardized component inventory reused across all hardware projects in **blocke**. It is tailored for stencil-free `10x10 cm` hot-plate reflow, `0805` main passives, `3.3 V` / 1S LiPo / USB-C power architectures, and standardized `M2` / `M3` laser-cut acrylic enclosure fasteners.

## Inventory Files

| File | Scope | Notes |
| :--- | :--- | :--- |
| [lcsc-bom.csv](lcsc-bom.csv) | LCSC SMD parts | Capacitors, MOSFETs, Schottky diodes, USB-C, `TP4056`, NTC, `LM66100`, JST-PH, LDO, tactile switch, LEDs |
| [non-lcsc-bom.csv](non-lcsc-bom.csv) | Off-LCSC stock | `0805` resistor sample book, `ESP32-C3 SuperMini` / `ESP32-C3-Zero`, `EC11` encoders, buzzers, standardized `M2`/`M3` hardware, magnets, foam, adhesives/tapes, hot-plate consumables |

## Ordering on LCSC

1. Open the LCSC BOM upload tool (`szlcsc.com`).
2. Upload [lcsc-bom.csv](lcsc-bom.csv).
3. Map `LCSC Part #` to **Part Number** (`商品编号`) and `Quantity` to **Quantity** (`数量 / 单套用量`), with set count = `1`.

## Maintenance Guidelines

- Promote a component here only if it is genuinely reusable across multiple projects.
- Keep project-specific sensors, displays, batteries, RF chokes, and special fastener lengths in each project's own BOM documentation.
- Always verify the live LCSC `C#` part number and package before adding a new entry to [lcsc-bom.csv](lcsc-bom.csv).
