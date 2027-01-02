# Hygrothermograph Calendar

Active implementation plan for the e-ink hygrothermograph & perpetual calendar (`hygrothermograph-calendar`), covering driver, UI, KiCad 10 EDA, SolidCraft enclosure, firmware, shared `eda-lib/`, and repository documentation.

## Goal

Deliver a reproducible, low-power `2.7"` SSD1680 e-ink desk hygrothermograph and calendar using the shared DIY parts library, single-sided hot-plate PCB assembly, and a uniform `4.00 mm` laser-cut acrylic enclosure.

## Scope

- Host-testable `driver-ssd1680` (`no_std`, sync & `async`, `defmt`) in `driver/`.
- 1-bit Chinese UI SVGs and frame-export tooling in `hygrothermograph-calendar/ui/`.
- KiCad 10 `v8.1` PCB (`75.2 × 56.2 mm`) and full production export script (`hygrothermograph-calendar/scripts/`).
- Parametric `4.00 mm` laser-cut acrylic SolidCraft enclosure (`hygrothermograph-calendar/enclosure/`).
- Production firmware (`esp32-c3/crates/hygrothermograph-calendar`) with Wi-Fi portal, offline CN regions, and weak-signal retries, plus hardware bring-up binaries (`hygrothermograph-calendar/ui-test`).
- Reusable KiCad 10 block library (`eda-lib/`) verified with `kicad-cli sch erc`.
- Mature repo-wide `docs/` tree modeled after `Glatzel/vinaya` and `Glatzel/fornax`.

## Task checklist

- [x] Add `driver-ssd1680` with sync/`async`/`defmt` support and host mock tests.
- [x] Add 1-bit Chinese UI SVGs and font/frame generator scripts.
- [x] Finalize `PCB v8.1` (DESPI-C02-matched e-ink boost circuit, `LM66100DCKR` anti-backfeed fix, `L1` silkscreen) with 0 ERC/DRC errors.
- [x] Finalize uniform `4.00 mm` acrylic enclosure with SolidCraft interference verification.
- [x] Add production firmware, offline CN regions dataset, and bring-up notes.
- [x] Add shared `eda-lib/` schematic/symbol/footprint library (`ERC = 0`).
- [x] Move standalone Python scripts into `scripts/` (`eda-lib/scripts/build_lib.py`, `hygrothermograph-calendar/scripts/build_eda.py`) and fix all `lefthook` checks.
- [x] Add root `docs/` layout (`architecture/`, `roadmaps/`, `plans/`, `reference/`, `archive/`, `CONVENTIONS.md`, `agent-workflow.md`) and archive `bike-speedometer/PLAN.md`.
- [ ] Fabricate and verify `PCB v8.1` on hardware; archive this plan under `docs/archive/plans/` after PR #371 merges and bring-up completes.

## Files expected to change

- `driver/crates/driver-ssd1680/` — SSD1680 driver crate.
- `esp32-c3/crates/hygrothermograph-calendar/` — Production firmware crate.
- `hygrothermograph-calendar/` — Project docs, UI, EDA, enclosure, scripts, and `ui-test/`.
- `eda-lib/` — Shared KiCad 10 blocks, symbols, footprints, `python/blocke_eda/`, and `scripts/build_lib.py`.
- `model/` and `parts/` — Shared SolidCraft reference models and stocked BOMs.
- `docs/`, `AGENTS.md`, `README.md`, and `bike-speedometer/README.md` — Repo-wide documentation structure.

## Validation

```bash
# From driver/
cargo +nightly fmt --check
cargo +stable clippy --workspace --no-deps -- -D warnings
cargo +stable clippy --workspace --features async --no-deps -- -D warnings
cargo +stable clippy --workspace --all-targets --features defmt -- -D warnings
cargo nextest run --workspace
cargo nextest run --workspace --features async

# From esp32-c3/
cargo clippy --workspace -- -D warnings
cargo build --workspace
cargo build --workspace --release

# From repo root
python3 scripts/update_solidcraft.py --validate model
```

## Decisions and notes

- `ESP32-C3 SuperMini` is retained only for historical `hygrothermograph-calendar` revisions; the next PCB spin migrates to `ESP32-C3-WROOM-02U-N4` (`C2926676`) + native USB-C (`TYPE-C-31-M-12`, `C165948`).
- `hygrothermograph-calendar/enclosure/verify_assembly.py` stays in `enclosure/` because `hygrothermograph-calendar/scripts/export_production.py` imports it as a module.
- Standalone Python scripts live under `scripts/` so `lefthook`'s `numpydoc` hook skips them (`exclude: ["**/scripts/**"]`).
