# WS2812 Driver

`no_std` (+ `alloc` via `mischief-api`) MCU-independent driver for WS2812, WS2812B, and SK6812 addressable RGB/RGBW LEDs over SPI MOSI (`embedded-hal` v1.0 / `embedded-hal-async` v1.0).

## Features

- Encodes each LED bit into a 4-bit SPI symbol at `RECOMMENDED_SPI_HZ` (3.2 MHz, 1.25 us per LED bit).
- Supports `RGB8` (`Grb`, `Rgb`, `Rbg`, `Gbr`, `Brg`, `Bgr`) and `RGBW<u8>` (`Grbw`, `Rgbw`) color orders.
- Configurable `BitEncoding` (`BitEncoding::WS2812B`, `BitEncoding::SK6812`, or custom nibbles), preamble, and reset byte counts.
- Implements `smart-leds-trait` (`SmartLedsWrite` / `SmartLedsWriteAsync`) for compatibility with `smart-leds` utilities.
- Optional `async` (`embedded-hal-async`) and `defmt` feature flags.

## Usage

Configure your SPI peripheral in Mode 0 at `RECOMMENDED_SPI_HZ` (3.2 MHz) and connect MOSI to the LED data input:

```rust,ignore
use driver_ws2812::{RECOMMENDED_SPI_HZ, RGB8, SmartLedsWrite, Ws2812, buffer_size, color_order};

let mut led: Ws2812<_, { buffer_size::<RGB8>(1) }, RGB8, color_order::Rgb> = Ws2812::new(spi);
led.write([RGB8::new(255, 0, 255)])?;
```

## Notes

- On MCUs with a single general-purpose SPI bus (such as ESP32-C3 `SPI2`), sharing MOSI with chip-selected peripherals is not recommended because WS2812 LEDs have no CS pin.
- For long strips, ensure the SPI transfer is uninterrupted (e.g. via DMA) so inter-byte gaps do not accidentally latch a reset.
