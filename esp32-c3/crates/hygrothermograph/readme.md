# hygrothermograph

Low-power ESP32-C3 hygrothermograph displaying SHT40 temperature and relative humidity on a 16x2 PCF8574 I2C character LCD, entering light sleep between readings.

## Hardware

- **MCU:** ESP32-C3
- **I2C Bus (`I2C0`):** `GPIO0` (SDA), `GPIO1` (SCL), shared via `embedded-hal-bus` (`RefCellDevice`)
- **Level Shifter:** TXS0108 OE enabled on `GPIO2`
- **Wakeup Pin:** `GPIO9` (active-low with internal pull-up)
- **Sensor:** SHT40 (`driver-sht4x`)
- **Display:** 16x2 HD44780 LCD with PCF8574T I2C backpack (`driver-i2c-char-lcd`)

Schematic: [schema/hygrothermograph.svg](schema/hygrothermograph.svg)

## Build & Run

```bash
cargo run --bin hygrothermograph --release
```
