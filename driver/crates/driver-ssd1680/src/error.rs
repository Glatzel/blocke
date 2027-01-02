use embedded_hal::digital::ErrorKind as DigitalErrorKind;
use embedded_hal::spi::ErrorKind as SpiErrorKind;
use mischief_api::IDiagnosis;

/// Error conditions from accessing `SSD1680`-based e-ink displays.
#[derive(Debug, Clone, Copy, Eq, PartialEq, IDiagnosis)]
#[diagnosis(display, error)]
pub enum Ssd1680Error {
    /// Underlying SPI write failed.
    #[diagnosis(description = "Failed SPI write: {0:?}")]
    SpiWriteError(SpiErrorKind),
    /// Control GPIO operation (`DC`, `RST`, or `BUSY`) failed.
    #[diagnosis(description = "Failed GPIO operation: {0:?}")]
    GpioError(DigitalErrorKind),
    /// Provided framebuffer slice did not match `panel.buffer_len()`.
    #[diagnosis(description = "Invalid framebuffer length: {actual} (expected {expected})")]
    InvalidBufferLength { actual: usize, expected: usize },
    /// Configured panel width exceeds the static row scratch buffer.
    #[diagnosis(description = "Unsupported panel width: {width} (max {max_width})")]
    UnsupportedPanelWidth { width: u16, max_width: u16 },
    /// Timed out waiting for the panel `BUSY` pin to de-assert.
    #[diagnosis(description = "Timed out waiting for BUSY pin to go low.")]
    BusyTimeout,
}

#[cfg(feature = "defmt")]
impl defmt::Format for Ssd1680Error {
    fn format(&self, f: defmt::Formatter) {
        match self {
            Self::SpiWriteError(kind) => {
                defmt::write!(f, "SpiWriteError({:?})", defmt::Debug2Format(kind));
            }
            Self::GpioError(kind) => {
                defmt::write!(f, "GpioError({:?})", defmt::Debug2Format(kind));
            }
            Self::InvalidBufferLength { actual, expected } => {
                defmt::write!(
                    f,
                    "InvalidBufferLength {{ actual: {}, expected: {} }}",
                    actual,
                    expected
                );
            }
            Self::UnsupportedPanelWidth { width, max_width } => {
                defmt::write!(
                    f,
                    "UnsupportedPanelWidth {{ width: {}, max_width: {} }}",
                    width,
                    max_width
                );
            }
            Self::BusyTimeout => {
                defmt::write!(f, "BusyTimeout");
            }
        }
    }
}
