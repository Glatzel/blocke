# I2C Character LCD driver

`no_std` (+ `alloc` via `mischief-api`) driver for HD44780-compatible and native-I2C character LCD displays built on `embedded-hal` v1.0.

## Controller & Adapter Architecture

Character LCD modules over I2C fall into two categories:

1. **I2C GPIO expanders driving a parallel HD44780 controller** in 4-bit mode (`Pcf8574`, `Pcf8574Dual`, `Mcp23008`).
2. **Native-I2C LCD controllers** that implement the HD44780 instruction set directly over I2C (`Aip31068`, `St7032i`).

`CharLcd<T, D>` shares all cursor, DDRAM, CGRAM, and `core::fmt::Write` logic across a unified `Transport` trait.

## Supported Adapters

| Adapter | Default Address | Features | Notes |
| :--- | :--- | :--- | :--- |
| `Pcf8574` | `0x27` (`0x3F` for PCF8574A) | `Backlight`, custom `Pcf8574Pinout` | Standard single-controller 4-bit I2C backpack |
| `Pcf8574Dual` | `0x27` | `Backlight`, dual controller (`E1`/`E2`) | Supports `DisplaySize::Lcd40x4` |
| `Mcp23008` | `0x20` | `Backlight` | Adafruit I2C/SPI LCD backpack |
| `Aip31068` | `0x3E` | Native I2C | 8-bit command framing (`0x00`/`0x40`) |
| `St7032i` | `0x3E` | `Contrast`, `St7032iConfig` | Native I2C with internal 3.3V booster & contrast |

## Usage

```rust,ignore
use core::fmt::Write;
use driver_i2c_char_lcd::{CharLcd, DisplaySize};

let mut lcd = CharLcd::new_pcf8574(i2c, DisplaySize::Lcd16x2, delay);
lcd.init()?.set_backlight(true)?;
write!(lcd, "Hello World!")?;
```

## Feature Flags

- `async`: Enables async `embedded-hal-async` transport and `CharLcd` methods.
- `defmt`: Enables `defmt::Format` implementations on public types and `DisplayError`.

## References

- Hitachi HD44780U Datasheet
- NXP PCF8574 / PCF8574A Datasheet
- Microchip MCP23008 Datasheet
- AiP31068 Datasheet
- Sitronix ST7032i Datasheet
