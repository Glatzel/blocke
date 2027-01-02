use crate::Color;

/// Recommended SPI clock frequency in Hz for 4-bit-per-LED-bit encoding.
///
/// At 3.2 MHz, each SPI bit lasts 312.5 ns, so each 4-bit symbol lasts 1.25 us
/// (800 kHz).
pub const RECOMMENDED_SPI_HZ: u32 = 3_200_000;

/// Number of SPI bytes required to encode one 8-bit color channel.
pub const SPI_BYTES_PER_CHANNEL: usize = 4;

/// Default leading low bytes transmitted before pixel data (10 us at 3.2 MHz).
pub const DEFAULT_PREAMBLE_BYTES: usize = 4;

/// Default trailing low bytes transmitted after pixel data (300 us at 3.2 MHz).
pub const DEFAULT_RESET_BYTES: usize = 120;

/// 4-bit SPI symbol encoding for a single LED data bit.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Clone, Copy, Eq, PartialEq, Hash)]
pub struct BitEncoding {
    zero_nibble: u8,
    one_nibble: u8,
}

impl BitEncoding {
    /// Timing pattern for WS2812 / WS2812B LEDs at [`RECOMMENDED_SPI_HZ`].
    ///
    /// - `0`: `0b1000` (312.5 ns high, 937.5 ns low)
    /// - `1`: `0b1110` (937.5 ns high, 312.5 ns low)
    pub const WS2812B: Self = Self {
        zero_nibble: 0b1000,
        one_nibble: 0b1110,
    };

    /// Timing pattern for SK6812 LEDs at [`RECOMMENDED_SPI_HZ`].
    ///
    /// - `0`: `0b1000` (312.5 ns high, 937.5 ns low)
    /// - `1`: `0b1100` (625.0 ns high, 625.0 ns low)
    pub const SK6812: Self = Self {
        zero_nibble: 0b1000,
        one_nibble: 0b1100,
    };

    /// Creates a custom 4-bit symbol encoding (upper bits are masked off).
    pub const fn new(zero_nibble: u8, one_nibble: u8) -> Self {
        Self {
            zero_nibble: zero_nibble & 0x0F,
            one_nibble: one_nibble & 0x0F,
        }
    }

    /// Returns the 4-bit SPI pattern emitted for a logical `0` bit.
    pub const fn zero_nibble(self) -> u8 { self.zero_nibble }

    /// Returns the 4-bit SPI pattern emitted for a logical `1` bit.
    pub const fn one_nibble(self) -> u8 { self.one_nibble }

    /// Encodes one 8-bit color channel (MSB first) into 4 SPI bytes.
    pub const fn encode_byte(self, byte: u8) -> [u8; SPI_BYTES_PER_CHANNEL] {
        [
            (self.nibble_for_bit((byte >> 7) & 1) << 4) | self.nibble_for_bit((byte >> 6) & 1),
            (self.nibble_for_bit((byte >> 5) & 1) << 4) | self.nibble_for_bit((byte >> 4) & 1),
            (self.nibble_for_bit((byte >> 3) & 1) << 4) | self.nibble_for_bit((byte >> 2) & 1),
            (self.nibble_for_bit((byte >> 1) & 1) << 4) | self.nibble_for_bit(byte & 1),
        ]
    }

    const fn nibble_for_bit(self, bit: u8) -> u8 {
        if bit == 0 {
            self.zero_nibble
        } else {
            self.one_nibble
        }
    }
}

impl Default for BitEncoding {
    fn default() -> Self { Self::WS2812B }
}

/// Computes the required SPI buffer length for `led_count` LEDs using default
/// preamble and reset lengths.
pub const fn buffer_size<C>(led_count: usize) -> usize
where
    C: Color,
{
    buffer_size_with_reset::<C>(led_count, DEFAULT_PREAMBLE_BYTES, DEFAULT_RESET_BYTES)
}

/// Computes the required SPI buffer length for `led_count` LEDs with explicit
/// preamble and reset byte counts.
pub const fn buffer_size_with_reset<C>(
    led_count: usize,
    preamble_bytes: usize,
    reset_bytes: usize,
) -> usize
where
    C: Color,
{
    preamble_bytes + led_count * C::CHANNELS * SPI_BYTES_PER_CHANNEL + reset_bytes
}
