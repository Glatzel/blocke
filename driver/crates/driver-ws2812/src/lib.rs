#![no_std]
mod color;
mod encoding;
mod error;
mod ws2812;

pub use color::{Color, ColorOrder, color_order};
pub use encoding::{
    BitEncoding, DEFAULT_PREAMBLE_BYTES, DEFAULT_RESET_BYTES, RECOMMENDED_SPI_HZ,
    SPI_BYTES_PER_CHANNEL, buffer_size, buffer_size_with_reset,
};
pub use error::Ws2812Error;
#[cfg(not(feature = "async"))]
pub use smart_leds_trait::SmartLedsWrite;
#[cfg(feature = "async")]
pub use smart_leds_trait::SmartLedsWriteAsync;
pub use smart_leds_trait::{RGB8, RGBW, White};
pub use ws2812::Ws2812;
