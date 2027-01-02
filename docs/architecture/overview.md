# Architecture Overview

This document summarizes the repository layout, workspace boundaries, shared hardware assets, and CI flow for **blocke**.

## Workspaces

**blocke** contains two independent Cargo workspaces:

| Workspace | Target | Purpose |
| --- | --- | --- |
| `driver/` | Host / `no_std` | Reusable `embedded-hal` v1.0 & `embedded-hal-async` v1.0 peripheral drivers with host unit tests. |
| `esp32-c3/` | `riscv32imc-unknown-none-elf` | ESP32-C3 firmware apps, bring-up binaries, and panic handler pinned to Rust `1.101.0` via `esp32-c3/rust-toolchain.toml` (`build-std = ["core", "alloc"]`). |

### Driver crates (`driver/crates/`)

- `driver-i2c-char-lcd` — I2C character LCD driver (`Pcf8574`, `Pcf8574Dual`, `Mcp23008`, `Aip31068`, `St7032i`).
- `driver-max7219` — SPI MAX7219 / MAX7221 LED matrix and 7-segment driver.
- `driver-sht4x` — I2C Sensirion SHT40 / SHT41 / SHT45 temperature and humidity sensor driver.
- `driver-ssd1680` — SPI SSD1680 B&W e-ink display driver (partial refresh, landscape rotation, deep sleep).

Key contracts:

- Every driver crate is `#![no_std]` and uses `mischief-api` (`#[derive(IDiagnosis)]`) for structured diagnostics.
- Sync (`#[cfg(not(feature = "async"))]`) and async (`#[cfg(feature = "async")]`) APIs are mutually exclusive.
- `defmt` support is gated behind `#[cfg(feature = "defmt")]`. Error enums wrapping `embedded_hal::*::ErrorKind` implement `defmt::Format` manually with `defmt::Debug2Format(kind)`.
- Inline trait bounds are forbidden (`-D clippy::inline_trait_bounds`); prefer `where` clauses.

### ESP32-C3 crates (`esp32-c3/crates/` and linked members)

- `esp32-c3-zero-example` — Standalone hardware example binaries (`src/bin/*.rs`).
- `hygrothermograph` — SHT40 + 16x2 I2C LCD hygrothermograph with light sleep.
- `hygrothermograph-calendar` — E-ink calendar/hygrothermograph production firmware (Wi-Fi config portal, offline CN regions, SNTP/weather, SSD1680).
- `pain` — Panic handler crate (`esp-backtrace` in debug, `panic-halt` in release).
- `../hygrothermograph-calendar/ui-test` — Hardware bring-up and UI test binaries included as a workspace member.

## Shared hardware libraries

- `eda-lib/` — Reusable KiCad 10 hierarchical schematic blocks (`sheets/*.kicad_sch`), symbol library (`symbols/blocke.kicad_sym`), footprint library (`footprints/blocke.pretty/`), Python builder package (`python/blocke_eda/`), and generator/ERC verifier (`scripts/build_lib.py`).
- `model/` — Shared SolidCraft native plain-text `.json` 3D component reference models.
- `parts/` — Shared stocked DIY parts library (`lcsc-bom.csv` and `non-lcsc-bom.csv`).

## Project directories

- `hygrothermograph-calendar/` — Active project: docs, 1-bit Chinese UI SVGs, KiCad 10 EDA sources, 4 mm laser-cut acrylic SolidCraft enclosure, production export scripts, and `ui-test/` bring-up crate.
- `bike-speedometer/` — Paused project: GPS + barometer bicycle speedometer EDA/enclosure snapshot (see [../archive/plans/feat-bike-speedometer.md](../archive/plans/feat-bike-speedometer.md)).

## Continuous integration

Workflow definitions live under `.github/workflows/`:

- `ci.yml` runs path-filtered jobs for `driver/` (`clippy` + `nextest` sync & `async` + `codecov`), `esp32-c3/` (`clippy`, `build`, `build --release`), and `model/` (`scripts/update_solidcraft.py --validate model`).
- `ci-lefthook.yml` runs repo-wide checks (`end-of-file-fixer`, `trailing-whitespace-fixer`, `typos`, `markdownlint-cli2`, `tombi`, `ruff check`, `ruff format`, `numpydoc` excluding `**/scripts/**`, `cargo-shear`, and `cargo +nightly fmt`).
