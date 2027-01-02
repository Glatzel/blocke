pub use color_order::ColorOrder;
use smart_leds_trait::{RGB8, RGBW};

/// Metadata for an 8-bit-per-channel pixel color type.
pub trait Color {
    /// Number of color channels transmitted per pixel.
    const CHANNELS: usize;
}

impl Color for RGB8 {
    const CHANNELS: usize = 3;
}

impl Color for RGBW<u8> {
    const CHANNELS: usize = 4;
}

/// Wire channel orderings for RGB and RGBW smart LEDs.
pub mod color_order {
    use smart_leds_trait::{RGB8, RGBW};

    use crate::Color;

    /// Maps a pixel color value to its byte sequence in wire transmission
    /// order.
    pub trait ColorOrder<C>
    where
        C: Color,
    {
        /// Fixed-size array of channel bytes in wire order.
        type Channels: AsRef<[u8]>;

        /// Extracts the channels of `color` in wire transmission order.
        fn to_channels(color: C) -> Self::Channels;
    }

    macro_rules! color_order_rgb {
        ($name:ident => $first:ident, $second:ident, $third:ident) => {
            #[doc = concat!("[`ColorOrder`] `", stringify!($name), "`.")]
            #[derive(Debug, Clone, Copy, Eq, PartialEq, Hash)]
            pub enum $name {}

            impl ColorOrder<RGB8> for $name {
                type Channels = [u8; 3];

                fn to_channels(color: RGB8) -> Self::Channels {
                    [color.$first, color.$second, color.$third]
                }
            }
        };
    }

    color_order_rgb!(Grb => g, r, b);
    color_order_rgb!(Rgb => r, g, b);
    color_order_rgb!(Rbg => r, b, g);
    color_order_rgb!(Gbr => g, b, r);
    color_order_rgb!(Brg => b, r, g);
    color_order_rgb!(Bgr => b, g, r);

    /// [`ColorOrder`] `Grbw`.
    #[derive(Debug, Clone, Copy, Eq, PartialEq, Hash)]
    pub enum Grbw {}

    impl ColorOrder<RGBW<u8>> for Grbw {
        type Channels = [u8; 4];

        fn to_channels(color: RGBW<u8>) -> Self::Channels { [color.g, color.r, color.b, color.a.0] }
    }

    /// [`ColorOrder`] `Rgbw`.
    #[derive(Debug, Clone, Copy, Eq, PartialEq, Hash)]
    pub enum Rgbw {}

    impl ColorOrder<RGBW<u8>> for Rgbw {
        type Channels = [u8; 4];

        fn to_channels(color: RGBW<u8>) -> Self::Channels { [color.r, color.g, color.b, color.a.0] }
    }
}
