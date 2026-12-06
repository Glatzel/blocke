use embedded_hal::i2c::ErrorKind;
use thiserror::Error;

/// Error conditions from accessing character LCD displays.
#[derive(Debug, Clone, Copy, Eq, PartialEq, Error)]
pub enum DisplayError {
    /// Underlying I2C write failed.
    #[error("I2C write failed: {0:?}")]
    I2cWrite(ErrorKind),
    /// Cursor position is outside the configured display dimensions.
    #[error("cursor position ({col}, {row}) out of bounds for {cols}x{rows} display")]
    OutOfBounds {
        col: u8,
        row: u8,
        cols: u8,
        rows: u8,
    },
    /// Custom character CGRAM slot is out of range (must be `0..8`).
    #[error("custom character slot {slot} out of bounds (must be 0..8)")]
    InvalidCustomCharSlot { slot: u8 },
    /// Display geometry is not supported by the selected transport.
    #[error("display geometry {cols}x{rows} is not supported by this transport")]
    UnsupportedGeometry { cols: u8, rows: u8 },
    /// Contrast value is out of range for the controller.
    #[error("invalid contrast value {value}")]
    InvalidContrast { value: u8 },
}

#[cfg(feature = "defmt")]
impl defmt::Format for DisplayError {
    fn format(&self, f: defmt::Formatter) {
        match self {
            Self::I2cWrite(kind) => {
                defmt::write!(f, "I2cWrite({:?})", defmt::Debug2Format(kind));
            }
            Self::OutOfBounds {
                col,
                row,
                cols,
                rows,
            } => {
                defmt::write!(
                    f,
                    "OutOfBounds {{ col: {}, row: {}, cols: {}, rows: {} }}",
                    col,
                    row,
                    cols,
                    rows
                );
            }
            Self::InvalidCustomCharSlot { slot } => {
                defmt::write!(f, "InvalidCustomCharSlot {{ slot: {} }}", slot);
            }
            Self::UnsupportedGeometry { cols, rows } => {
                defmt::write!(
                    f,
                    "UnsupportedGeometry {{ cols: {}, rows: {} }}",
                    cols,
                    rows
                );
            }
            Self::InvalidContrast { value } => {
                defmt::write!(f, "InvalidContrast {{ value: {} }}", value);
            }
        }
    }
}
