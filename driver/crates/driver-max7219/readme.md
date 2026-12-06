# MAX7219 Driver

`no_std` (+ `alloc` via `mischief-api`) SPI driver for daisy-chained MAX7219 / MAX7221 8-digit 7-segment and 8x8 LED matrix controllers.

## Features

- Fixed-size stack buffer for `N` daisy-chained devices (`max7219_new!(spi, count)`).
- Buffered writes with auto-flush (`*_checked` methods) and explicit `write()`.
- Built-in 7-segment BCD/segment character mapping via `SegmentChar`.
- Optional `async` (`embedded-hal-async`) and `defmt` feature flags.

## Usage

```rust,ignore
use driver_max7219::{Intensity, SegmentChar, max7219_new};

let mut display = max7219_new!(spi_device, 1);
display
    .set_power_checked(0, true)?
    .set_intensity_checked(0, Intensity::L8)?
    .set_segment_char_checked(0, 0, SegmentChar::Seven, false)?
    .write()?;
```

## References

- <https://www.analog.com/media/en/technical-documentation/data-sheets/max7219-max7221.pdf>
- <https://wiki.lckfb.com/zh-hans/dwx-cw32f030c8t6/module/screen/max7219-matrix-display.html>
- <https://wiki.lckfb.com/zh-hans/dwx-cw32f030c8t6/module/screen/8-bit-led-tube.html>
