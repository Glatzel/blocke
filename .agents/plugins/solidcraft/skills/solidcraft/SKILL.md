---
name: solidcraft
description: Work with SolidCraft parametric 3D CAD models in this repository via the solidcraft MCP server or solidcraft-cli, using built-in official skills and Git-friendly native plain-text .json design files.
---

# SolidCraft Agent Workflow

## 1. Load Built-in Official Skills First

`solidcraft-cli` ships with six official agent guides. Always read the relevant skill before building, editing, or checking a design:

```bash
solidcraft-cli skill solidcraft-modeling
solidcraft-cli skill solidcraft-modeling reference.md
solidcraft-cli skill solidcraft-checking
solidcraft-cli skill solidcraft-editing
```

Additional guides: `solidcraft-mechanisms`, `solidcraft-sheetmetal`, `solidcraft-reporting`. In an MCP session, call `skill_reference` with the skill name.

## 2. Git-Friendly Native `.json` Design Files

Per `solidcraft-checking` (*Kept in a repo*):

- Store parametric parts and assemblies in Git as **SolidCraft native plain-text `.json` design files** (`--save <name>.json`). These open directly in the SolidCraft Desktop GUI while keeping `git diff` readable and the repository free of binary `.sc` files.
- Keep binary exports (`.step`, `.stl`, `.3mf`) in a gitignored `output/` directory.

## 3. Common CLI Workflows

- **Rebuild and export STEP/STL from a native `.json` design:**

  ```bash
  solidcraft-cli run --in bottom_tub.json --out output/bottom_tub.step --out output/bottom_tub.stl
  ```

- **Convert or update from a command script (`{"commands": [...]}`) into a native `.json` design:**

  ```bash
  solidcraft-cli run build_part.json --save part.json --out output/part.step
  ```

- **Render verification snapshots (ONLY when explicitly requested/permitted by the user — prohibited by default to save tokens):**

  ```bash
  solidcraft-cli snapshot part.json --out shot.png --view iso --width 960 --height 720
  ```

## 4. Plane Conventions & Verification Checklist

- **Sketch planes:** `XY` (`+Z` normal), `XZ` (sketch `y` = **`-Z`**, `+Y` normal), `YZ` (sketch `x` = `+Y`, sketch `y` = `+Z`, `+X` normal).
- Always verify every body reports `"closed": true`, `"open_bodies_skipped": 0`, `body.print_faces` has `all_set: true` for 3D-printed parts, and `solidcraft-cli run --in <part>.json --quiet` exits `0`.
