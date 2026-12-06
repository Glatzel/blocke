# esp32-c3

RISC-V (`riscv32imc-unknown-none-elf`) firmware workspace for ESP32-C3, pinned to Rust `1.100.1` in [rust-toolchain.toml](rust-toolchain.toml).

## Crates

| Crate | Kind | Description | Docs |
| :--- | :--- | :--- | :--- |
| `esp32-c3-zero-example` | Binaries | Standalone hardware demos for ESP32-C3-Zero | [readme.md](crates/esp32-c3-zero-example/readme.md) |
| `hygrothermograph` | Binary | SHT40 + 16x2 I2C LCD hygrothermograph with light sleep | [readme.md](crates/hygrothermograph/readme.md) |
| `pain` | Library | Debug (`esp-backtrace`) / release (`panic-halt`) panic handler | [readme.md](crates/pain/readme.md) |

## Build & Flash

Flashing uses `espflash` (configured in [pixi.toml](pixi.toml) and `.cargo/config.toml`):

```bash
cargo clippy --workspace -- -D warnings
cargo build --workspace
cargo build --workspace --release
cargo run --bin lcd1602
```
