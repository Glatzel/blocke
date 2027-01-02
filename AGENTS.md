# AGENTS.md

Guidance for coding agents working in **blocke**.

## Repository Structure

This repository contains two independent Cargo workspaces:

- `driver/` — Host-testable `no_std` (+ `alloc` via `mischief-api`) peripheral drivers built on `embedded-hal` v1.0 and `embedded-hal-async` v1.0:
  - `driver/crates/driver-i2c-char-lcd` (`driver_i2c_char_lcd`) — I2C character LCD driver (`Pcf8574`, `Pcf8574Dual`, `Mcp23008`, `Aip31068`, `St7032i`).
  - `driver/crates/driver-max7219` (`driver_max7219`) — SPI MAX7219 LED matrix / 7-segment driver.
  - `driver/crates/driver-sht4x` (`driver_sht4x`) — I2C Sensirion SHT4x temperature/humidity sensor driver.
  - `driver/crates/driver-ssd1680` (`driver_ssd1680`) — SPI SSD1680 B&W e-ink display driver.
- `esp32-c3/` — RISC-V (`riscv32imc-unknown-none-elf`) firmware workspace pinned to Rust `1.101.0` via `esp32-c3/rust-toolchain.toml`:
  - `esp32-c3/crates/esp32-c3-zero-example` — Standalone hardware example binaries (`src/bin/*.rs`).
  - `esp32-c3/crates/hygrothermograph` — SHT40 + 16x2 I2C LCD hygrothermograph with light sleep.
  - `esp32-c3/crates/hygrothermograph-calendar` — E-ink calendar/hygrothermograph production firmware (Wi-Fi portal, offline CN regions, SSD1680).
  - `esp32-c3/crates/pain` — Panic handler crate (`esp-backtrace` in debug, `panic-halt` in release).
- `docs/` — Repo-wide documentation (`architecture/`, `roadmaps/`, `plans/`, `reference/`, `archive/`, `CONVENTIONS.md`, `agent-workflow.md`); start at [docs/README.md](docs/README.md).
- `hygrothermograph-calendar/` — Active e-ink hygrothermograph & calendar project (UI SVGs, KiCad 10 PCB v8.1, 4 mm acrylic SolidCraft enclosure, `scripts/`, and `ui-test/` bring-up crate).
- `bike-speedometer/` — **(Paused)** GPS + barometer bicycle speedometer hardware/enclosure snapshot (archived plan in [docs/archive/plans/feat-bike-speedometer.md](docs/archive/plans/feat-bike-speedometer.md)).
- `eda-lib/` — Shared KiCad 10 reusable schematic blocks (`sheets/*.kicad_sch`), symbol/footprint libraries (`symbols/blocke.kicad_sym`, `footprints/blocke.pretty/`), Python builder package (`python/blocke_eda/`), and generator/ERC verifier (`scripts/build_lib.py`).
- `model/` — Shared SolidCraft 3D component reference models.
- `parts/` — Shared DIY reusable parts library (`lcsc-bom.csv` and `non-lcsc-bom.csv`); use the `diy-parts-library` project skill (`.agents/skills/diy-parts-library/SKILL.md`) before designing new hardware or BOMs.
- `scripts/` — Repository maintenance scripts; `update_solidcraft.py` validates and updates SolidCraft design JSON files using the installed `solidcraft` CLI.

## Driver Conventions

- Every driver crate is `#![no_std]` (using `mischief-api` for `#[derive(IDiagnosis)]` structured diagnostics).
- Async support is gated behind `#[cfg(feature = "async")]` (mutually exclusive with sync `#[cfg(not(feature = "async"))]`).
- `defmt` support is gated behind `#[cfg(feature = "defmt")]`. Because `embedded-hal` does not enable `defmt-03` in `driver/Cargo.toml`, error enums wrapping `embedded_hal::*::ErrorKind` must implement `defmt::Format` manually using `defmt::Debug2Format(kind)`.
- Follow `driver/rustfmt.toml` (`fn_single_line = true`, `group_imports = "StdExternalCrate"`, `imports_granularity = "Module"`).
- Prefer `where` clauses over inline trait bounds (`-D clippy::inline_trait_bounds` is enforced in CI), and include `reason = "..."` on any `#[allow(...)]`.

## Common Commands

Run driver checks from `driver/`:

```bash
cargo +nightly fmt --check
cargo +stable clippy --workspace --no-deps -- -D warnings
cargo +stable clippy --workspace --features async --no-deps -- -D warnings
cargo +stable clippy --workspace --all-targets --features defmt -- -D warnings
cargo nextest run --workspace
cargo nextest run --workspace --features async
```

Run firmware checks from `esp32-c3/`:

```bash
cargo clippy --workspace -- -D warnings
cargo build --workspace
cargo build --workspace --release
```

## CAD / PCB Verification Policy

- **No visual checks unless explicitly requested or permitted by the user:** Do NOT run `solidcraft snapshot`, render/open PCB or CAD PNG screenshots, or perform image-based inspections, to avoid wasting tokens.
- Use deterministic programmatic verification instead (`solidcraft eval`, `inspect.interference`, `kicad-cli sch erc`, `kicad-cli pcb drc`, netlist equivalence, footprint/pinout/polarity scripts).
- **Reference-first EDA design (copy official/verified designs directly):** For any MCU, IC, sensor, or connector, **copy verified reference schematics and footprints verbatim** from official manufacturer datasheets/devkits (e.g. Espressif, Sensirion), Waveshare open schematics, KiCad 10 official standard libraries, LCSC product pages, or OSHWHub (立创开源平台) instead of designing from memory or guessing footprint dimensions.
- **Standard ESP32 MCU policy:** Use **Waveshare `ESP32-C3-Zero`** for bench experiments/prototyping, and self-soldered official **`ESP32-C3-WROOM-02U-N4` (`C2926676`, 18-pin 1.27 mm castellated + IPEX/U.FL external antenna)** + native USB-C (`TYPE-C-31-M-12`, `C165948`) for production Wi-Fi/BLE PCBs (keep `ESP32-C3 SuperMini` only in historical `hygrothermograph-calendar` revisions; migrate on next PCB spin).

## Work

- Start from current `main`, one request per branch: `feat/<slug>`, `fix/<slug>`, `chore/<slug>`, or `docs/<slug>`.
- Read [docs/agent-workflow.md](docs/agent-workflow.md) before branching, writing a plan, or changing validation. Nontrivial work needs a `docs/plans/` note; follow [docs/CONVENTIONS.md](docs/CONVENTIONS.md) for documentation placement.
- Put importable Python modules under `python/` (NumPy docstrings) and standalone CLI scripts under `scripts/` (skipped by `numpydoc`).
- Do not add `CLAUDE.md` or other tool-specific root instruction files; keep agent guidance in `AGENTS.md` and `docs/`.

## Repo & PR Hygiene

- **PR titles:** Must follow Conventional Commits (`.github/semantic.yml`), e.g. `feat: ...`, `fix: ...`, `chore: ...`.
- **Formatting & lints:** Respect `.markdownlint.json`, `tombi.toml` (keep `Cargo.toml` dependencies sorted alphabetically), and `typos.toml`.
- **Worktrees:** Create temporary git worktrees inside `.worktree/` (gitignored).

For documentation navigation, read [docs/README.md](docs/README.md); for subsystem boundaries, read [docs/architecture/overview.md](docs/architecture/overview.md); for hardware/EDA/CAD policy, read [docs/reference/hardware-design.md](docs/reference/hardware-design.md).
