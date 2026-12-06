use embedded_hal::spi::ErrorKind;
use mischief_api::IDiagnosis;

/// Error conditions from accessing MAX7219 devices.
#[derive(Debug, Clone, Copy, Eq, PartialEq, IDiagnosis)]
#[diagnosis(display, error)]
pub enum Max7219Error {
    /// Underlying SPI write failed.
    #[diagnosis(description = "Failed SPI write: {0:?}")]
    SpiWriteError(ErrorKind),
    /// Character cannot be represented on a 7-segment display.
    #[diagnosis(description = "Invalid segment char: {0}")]
    InvalidSegmentChar(char),
    /// Device or digit index is out of bounds.
    #[diagnosis(description = "IndexOutOfBounds: {index} / {bound}")]
    IndexOutOfBounds { index: usize, bound: usize },
}

#[cfg(feature = "defmt")]
impl defmt::Format for Max7219Error {
    fn format(&self, f: defmt::Formatter) {
        match self {
            Self::SpiWriteError(kind) => {
                defmt::write!(f, "SpiWriteError({:?})", defmt::Debug2Format(kind));
            }
            Self::InvalidSegmentChar(ch) => {
                defmt::write!(f, "InvalidSegmentChar({})", ch);
            }
            Self::IndexOutOfBounds { index, bound } => {
                defmt::write!(
                    f,
                    "IndexOutOfBounds {{ index: {}, bound: {} }}",
                    index,
                    bound
                );
            }
        }
    }
}
