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

Use KiCad's bundled Python 3.11 interpreter rather than system `python`:

```text
C:\Users\Glatzel\.pixi\envs\base\kicad\bin\python.exe
```

## 4. JLCPCB PCBA Conventions

- Populate the `LCSC` property on every BOM symbol and footprint (recognized by both **Fabrication Toolkit** and **KiCAD JLCPCB tools** plugins as well as the headless `jlcpcb.kicad_jobset`).
- Keep `bike-speedometer/docs/bom.md` in sync with schematic/PCB `LCSC` fields.

## 5. Git Hygiene (Zero Binaries)

Never commit generated outputs or binary artifacts:

- Ignored paths: `output/`, `production/`, `jlcpcb/`, `*-backups/`, `*.kicad_prl`, `*.zip`, `*.step`, `*.stl`, `*.pdf`, `*.png`, `*.gbr`, `*.drl`.
- Run all exports into gitignored `output/` directories.
