# SHT4x Driver

`no_std` (+ `alloc` via `mischief-api`) I2C driver for Sensirion SHT40 / SHT41 / SHT45 temperature and relative humidity sensors built on `embedded-hal` v1.0 and `sensirion-i2c`.

## Features

- Supports standard I2C addresses `0x44` (default), `0x45`, and `0x46` via `Address`.
- Configurable measurement repeatability (`Precision::Low`, `Medium`, `High`).
- Internal heater support (`HeatingPower`, `HeatingDuration`) via `heat_and_measure`.
- CRC-8 verification and fixed-point SI conversion (`I16F16`).
- Optional `async` (`embedded-hal-async`) and `defmt` feature flags.

## Usage

```rust,ignore
use driver_sht4x::{Precision, Sht4x};

let mut sht40 = Sht4x::new(i2c);
let measurement = sht40.measure(Precision::Low, &mut delay)?;
let temp_c: f32 = measurement.temperature_celsius().to_num();
let humidity_pct: f32 = measurement.humidity_percent().to_num();
```

## References

- <https://sensirion.com/resource/datasheet/sht4x>
