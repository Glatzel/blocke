use embedded_hal::i2c::{Error, ErrorKind};
use sensirion_i2c::i2c;
use thiserror::Error;

/// Error conditions from accessing SHT4x sensors.
#[derive(Debug, Clone, Copy, Eq, PartialEq, Error)]
pub enum Sht4xError {
    #[error("Failed I2C read: {0:?}")]
    I2cRead(ErrorKind),
    #[error("Failed I2C write: {0:?}")]
    I2cWrite(ErrorKind),
    #[error("Failed CRC verification of sensor data.")]
    Crc,
}

impl<E> From<i2c::Error<E>> for Sht4xError
where
    E: embedded_hal::i2c::ErrorType,
{
    fn from(err: i2c::Error<E>) -> Self {
        match err {
            i2c::Error::Crc => Self::Crc,
            i2c::Error::I2cRead(e) => Self::I2cRead(e.kind()),
            i2c::Error::I2cWrite(e) => Self::I2cWrite(e.kind()),
        }
    }
}

#[cfg(feature = "defmt")]
impl defmt::Format for Sht4xError {
    fn format(&self, f: defmt::Formatter) {
        match self {
            Self::I2cRead(kind) => {
                defmt::write!(f, "I2cRead({:?})", defmt::Debug2Format(kind));
            }
            Self::I2cWrite(kind) => {
                defmt::write!(f, "I2cWrite({:?})", defmt::Debug2Format(kind));
            }
            Self::Crc => {
                defmt::write!(f, "Crc");
            }
        }
    }
}
