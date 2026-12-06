# I2C Character LCD driver

`no_std` driver for HD44780-compatible and native-I2C character LCD displays.

## Supported Controllers & Adapters

- `Pcf8574`: PCF8574 / PCF8574T / PCF8574A 4-bit I2C backpack for single-controller HD44780 displays.
- `Pcf8574Dual`: PCF8574 dual-enable (`E1`/`E2`) I2C backpack for 40x4 dual-controller HD44780 displays.
- `Mcp23008`: Adafruit I2C/SPI LCD backpack (MCP23008 4-bit mode).
- `Aip31068`: Native-I2C AiP31068 character LCD controller.
- `St7032i`: Native-I2C ST7032i character LCD controller with software contrast and booster/follower configuration.

## Feature Flags

- `async`: Enables async `embedded-hal-async` transport and display methods.
- `defmt`: Enables `defmt::Format` implementations on public types and errors.

## References

- Hitachi HD44780U Datasheet
- NXP PCF8574 / PCF8574A Datasheet
- Microchip MCP23008 Datasheet
- AiP31068 Datasheet
- Sitronix ST7032i Datasheet
