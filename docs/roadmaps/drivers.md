# Driver Roadmap

This living roadmap tracks shipped, planned, and paused `no_std` peripheral drivers in `driver/crates/`.

## Shipped drivers

| Crate | Bus | Device(s) | Status | Notes |
| --- | --- | --- | --- | --- |
| `driver-i2c-char-lcd` | I2C | `Pcf8574`, `Pcf8574Dual`, `Mcp23008`, `Aip31068`, `St7032i` | Active | Sync & `async`, `defmt`, host mock tests. |
| `driver-max7219` | SPI | `MAX7219` / `MAX7221` | Active | 7-segment & 8x8 matrix, sync & `async`, `defmt`, host mock tests. |
| `driver-sht4x` | I2C | `SHT40` / `SHT41` / `SHT45` | Active | Uses `sensirion-i2c` & `fixed`, sync & `async`, `defmt`, host mock tests. |
| `driver-ssd1680` | SPI | `SSD1680` (e.g. `GDEY027T91` 176×264) | Active | Full/partial refresh, landscape rotation, deep sleep, sync & `async`, `defmt`. |

## Planned and paused candidates

| Crate | Bus | Device(s) | Status | Notes |
| --- | --- | --- | --- | --- |
| `driver-dps310` | I2C | Infineon `DPS310` / `SPL06-001` | Paused | Originally scoped for [bike-speedometer](../archive/plans/feat-bike-speedometer.md). |
| `driver-lsm6ds3` | I2C | ST `LSM6DS3TR-C` | Paused | Originally scoped for [bike-speedometer](../archive/plans/feat-bike-speedometer.md). |

## Cross-cutting follow-ups

- **Raise `driver-ssd1680` test coverage:** Cover remaining error/boundary branches reported by Codecov in `ssd1680.rs` and `primitives.rs`, and clean up unused test warning (`MockBusy` field).
- **Clean up `driver-sht4x` async test warning:** Gate unused imports in `crates/driver-sht4x/src/sht4x.rs` tests behind `#[cfg(not(feature = "async"))]`.
- **`mischief-api` upgrade (`v2026.12.1+`):** Blocked until upstream `Glatzel/toolbox`'s `gloss` crate avoids unconditional `alloc::sync::Arc` on targets without `target_has_atomic = "ptr"` (such as `riscv32imc-unknown-none-elf`). Both `driver/` and `esp32-c3/` remain pinned to `v2026.12.0`.
