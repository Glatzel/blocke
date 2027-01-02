# driver

Host-testable `no_std` (+ `alloc` via `mischief-api`) peripheral drivers built on `embedded-hal` v1.0 and `embedded-hal-async` v1.0.

## Crates

| Crate | Bus | Device / Family | Docs |
| :--- | :--- | :--- | :--- |
| `driver-i2c-char-lcd` | I2C | HD44780 (PCF8574, PCF8574Dual, MCP23008), AiP31068, ST7032i | [readme.md](crates/driver-i2c-char-lcd/readme.md) |
| `driver-max7219` | SPI | MAX7219 / MAX7221 7-segment & LED matrix | [readme.md](crates/driver-max7219/readme.md) |
| `driver-sht4x` | I2C | Sensirion SHT40 / SHT41 / SHT45 | [readme.md](crates/driver-sht4x/readme.md) |
| `driver-ws2812` | SPI | WS2812 / WS2812B / SK6812 addressable RGB/RGBW LEDs | [readme.md](crates/driver-ws2812/readme.md) |

## Features

- `async`: Switches driver APIs from `embedded-hal` to `embedded-hal-async`.
- `defmt`: Implements `defmt::Format` for driver types and errors.

## Development

```bash
cargo +nightly fmt --check
cargo nextest run --workspace
cargo nextest run --workspace --features async
```
