# AGENTS.md

Guidance for coding agents working in **blocke**.

## Repository Structure

This repository contains two independent Cargo workspaces:

- `driver/` — Host-testable `no_std` (+ `alloc` via `mischief-api`) peripheral drivers built on `embedded-hal` v1.0 and `embedded-hal-async` v1.0:
  - `driver/crates/driver-i2c-char-lcd` (`driver_i2c_char_lcd`) — I2C character LCD driver (`Pcf8574`, `Pcf8574Dual`, `Mcp23008`, `Aip31068`, `St7032i`).
  - `driver/crates/driver-max7219` (`driver_max7219`) — SPI MAX7219 LED matrix / 7-segment driver.
  - `driver/crates/driver-sht4x` (`driver_sht4x`) — I2C Sensirion SHT4x temperature/humidity sensor driver.
- `esp32-c3/` — RISC-V (`riscv32imc-unknown-none-elf`) firmware workspace pinned to Rust `1.100.1` via `esp32-c3/rust-toolchain.toml`:
  - `esp32-c3/crates/esp32-c3-zero-example` — Standalone hardware example binaries (`src/bin/*.rs`).
  - `esp32-c3/crates/hygrothermograph` — SHT40 + 16x2 I2C LCD hygrothermograph with light sleep.
  - `esp32-c3/crates/pain` — Panic handler crate (`esp-backtrace` in debug, `panic-halt` in release).
- `bike-speedometer/` — **(Paused)** GPS + barometer bicycle speedometer hardware/enclosure design (paused because e-ink is not a suitable display choice; preserved for future revisit).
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

## Repo & PR Hygiene

- **PR titles:** Must follow Conventional Commits (`.github/semantic.yml`), e.g. `feat: ...`, `fix: ...`, `chore: ...`, `docs: ...`.
- **Formatting & lints:** Respect `.markdownlint.json`, `tombi.toml` (keep `Cargo.toml` dependencies sorted alphabetically), and `typos.toml`.
- **Worktrees:** Create temporary git worktrees inside `.worktree/` (gitignored).
