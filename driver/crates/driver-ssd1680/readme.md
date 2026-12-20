# driver-ssd1680

`no_std` (+ `alloc` via `mischief-api`) SPI driver for `SSD1680`-based monochrome B&W e-ink displays (including Dalian Good Display `GDEY027T91` 2.7" `176×264`), built on `embedded-hal` v1.0 and `embedded-hal-async` v1.0.

## Features

- `async`: Enables `embedded-hal-async` SPI, `Wait` (`BUSY`), and `DelayNs` APIs (mutually exclusive with sync).
- `defmt`: Implements `defmt::Format` for [`Ssd1680Error`], [`PanelSpec`], [`Color`], and [`Rotation`].

## Example (Sync)

```rust,no_run
use driver_ssd1680::{Color, Rotation, Ssd1680};

let mut epd = Ssd1680::new_gdey027t91(spi_dev, dc, rst, busy, delay);
epd.init()?;
epd.clear(Color::White)?;
epd.display_landscape_frame(&frame_264x176, Rotation::LandscapeFpcRight)?;
epd.sleep()?;
```
