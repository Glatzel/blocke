use embedded_hal::spi::ErrorKind;
use mischief_api::IDiagnosis;

/// Error conditions from encoding or transmitting WS2812/SK6812 frames over
/// SPI.
#[derive(Debug, Clone, Copy, Eq, PartialEq, IDiagnosis)]
#[diagnosis(display, error)]
pub enum Ws2812Error {
    /// Underlying SPI write or flush failed.
    #[diagnosis(description = "Failed SPI write: {0:?}")]
    SpiWrite(ErrorKind),
    /// Frame buffer is too small for the requested preamble, LEDs, and reset.
    #[diagnosis(
        description = "Buffer too small: required {required} bytes, capacity is {capacity} bytes"
    )]
    BufferTooSmall { required: usize, capacity: usize },
}

#[cfg(feature = "defmt")]
impl defmt::Format for Ws2812Error {
    fn format(&self, f: defmt::Formatter) {
        match self {
            Self::SpiWrite(kind) => {
                defmt::write!(f, "SpiWrite({:?})", defmt::Debug2Format(kind));
            }
            Self::BufferTooSmall { required, capacity } => {
                defmt::write!(
                    f,
                    "BufferTooSmall {{ required: {}, capacity: {} }}",
                    required,
                    capacity
                );
            }
        }
    }
}
