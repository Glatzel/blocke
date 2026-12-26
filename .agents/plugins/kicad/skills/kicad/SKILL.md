---
name: kicad
description: Work with KiCad 10 projects in this repository via the kicad MCP server (live IPC API), headless kicad-cli (ERC, DRC, netlists, exports, jobsets), KiCad bundled Python (pcbnew), and JLCPCB PCBA workflows.
---

# KiCad 10 Agent Workflow

## 1. Live GUI Control via MCP (`kicad`)

The repo-local `kicad` MCP server (`kicad-mcp-kipy`) connects to a running KiCad 10 instance over the IPC API:

- Ensure **Preferences -> Scripting -> Enable IPC API** is enabled in KiCad 10 (`enable_server: true` in `%APPDATA%\kicad\10.0\kicad_common.json`).
- A schematic or PCB document must be open in KiCad 10 for the IPC API socket to be active.

## 2. Headless CLI Verification (`kicad-cli`)

Prefer `kicad-cli` for deterministic, non-interactive checks and exports:

- **Schematic ERC:**

  ```bash
  kicad-cli sch erc --severity-all --exit-code-violations --format json -o erc.json <file.kicad_sch>
  ```

- **PCB DRC:**

  ```bash
  kicad-cli pcb drc --severity-all --exit-code-violations --format json -o drc.json <file.kicad_pcb>
  ```

- **Netlist export:**

  ```bash
  kicad-cli sch export netlist --format kicadxml -o netlist.xml <file.kicad_sch>
  ```

- **JLCPCB manufacturing export via jobset:**

  ```bash
  kicad-cli jobset run -f jlcpcb.kicad_jobset <file.kicad_pro>
  ```

  Or run individual exporters (`kicad-cli pcb export gerbers`, `kicad-cli pcb export drill`, `kicad-cli pcb export pos`, `kicad-cli sch export bom`).

## 3. Python Scripting (`pcbnew`)

Never hardcode user-specific absolute `.pixi` paths in the repo. Instead, declare `kicad = "*"` from `https://prefix.dev/glatzel` in the project's `pixi.toml` (under `[target.win-64.dependencies]` because that package is currently `win-64` only) and invoke its bundled Python via `$CONDA_PREFIX`:

```toml
[workspace]
channels = ["conda-forge", "https://prefix.dev/glatzel"]

[target.win-64.dependencies]
kicad = "*"

[target.win-64.tasks]
build-eda = "$CONDA_PREFIX/kicad/bin/python.exe eda/build_eda.py"
```

## 4. JLCPCB PCBA Conventions

- Populate the `LCSC` property on every BOM symbol and footprint (recognized by both **Fabrication Toolkit** and **KiCAD JLCPCB tools** plugins as well as the headless `jlcpcb.kicad_jobset`).
- Keep `bike-speedometer/docs/bom.md` in sync with schematic/PCB `LCSC` fields.

## 5. PCB Routing Rules (45° Octilinear + Freerouting DSN→SES)

Inspired by `KiSkill` (`kicad-layout/SKILL.md`) and `IxTechCrypto/kicad-skills` (`pcb-routing-best-practices`):

- **Never use naive 90° Manhattan grid routers** (no right-angle staircases or fragmented `0.25 mm` segments).
- **Use Freerouting's Specctra DSN→SES pipeline** for automated 45° push-and-shove routing:
  1. Export Specctra DSN via `pcbnew.ExportSpecctraDSN(board, "output/board.dsn")` (configure netclasses for power vs signal first).
  2. Run `java -jar output/freerouting.jar -de output/board.dsn -do output/board.ses -mp 20` (headless, using project `pixi.toml` `openjdk`).
  3. Import routed tracks/vias via `pcbnew.ImportSpecctraSES(board, "output/board.ses")`.
  4. Refill copper zones (`pcbnew.ZONE_FILLER(board).Fill(board.Zones())`) and verify **0 errors, 0 unconnected items** with:
     `kicad-cli pcb drc --severity-all --refill-zones --format json -o output/drc_main.json <file.kicad_pcb>`

## 6. SolidCraft STEP Import Caveat (0.68 Shared-Instance Bug)

Never pass a non-identity `matrix` directly to SolidCraft `file.insert_step` — SolidCraft 0.68 applies the matrix incorrectly to shared-instance `body_offsets`, displacing repeated SMD components (`R_0805`, `C_0805`, `D_SOD-123`). Always:

1. Import the KiCad STEP at **identity** and save a wrapper `.json` (e.g. `enclosure/output/pcb_step.json`).
2. Place that wrapper `.json` into `assembly.json` via `component.insert_design(matrix=...)`.
3. Assert programmatically that every PCB sub-body bounding box stays strictly inside the transformed PCB envelope.

## 7. Git Hygiene (Zero Binaries)

Never commit generated outputs or binary artifacts:

- Ignored paths: `output/`, `production/`, `jlcpcb/`, `*-backups/`, `*.kicad_prl`, `*.zip`, `*.step`, `*.stl`, `*.pdf`, `*.png`, `*.gbr`, `*.drl`.
- Run all exports into gitignored `output/` directories.
