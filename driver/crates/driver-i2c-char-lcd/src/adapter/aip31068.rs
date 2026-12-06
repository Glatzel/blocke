#[cfg(not(feature = "async"))]
use embedded_hal::{
    delay::DelayNs,
    i2c::{Error, I2c},
};
#[cfg(feature = "async")]
use embedded_hal_async::{
    delay::DelayNs,
    i2c::{Error, I2c},
};

use crate::error::DisplayError;
use crate::primitives::{ControllerTarget, cmd};
use crate::transport::Transport;

const CTRL_CMD: u8 = 0x00;
const CTRL_DATA: u8 = 0x40;

/// Native-I2C AiP31068 character LCD controller adapter.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Eq, PartialEq)]
pub struct Aip31068<I> {
    i2c: I,
    address: u8,
}

impl<I> Aip31068<I> {
    /// Default 7-bit I2C address for AiP31068 displays.
    pub const DEFAULT_ADDRESS: u8 = 0x3E;

    /// Creates a new AiP31068 adapter at [`Self::DEFAULT_ADDRESS`] (`0x3E`).
    pub const fn new(i2c: I) -> Self { Self::new_with_address(i2c, Self::DEFAULT_ADDRESS) }

    /// Creates a new AiP31068 adapter with a custom 7-bit I2C address.
    pub const fn new_with_address(i2c: I, address: u8) -> Self { Self { i2c, address } }

    /// Destroys the adapter and returns the underlying I2C bus.
    pub fn destroy(self) -> I { self.i2c }
}

#[cfg(not(feature = "async"))]
impl<I, D> Transport<D> for Aip31068<I>
where
    I: I2c,
    D: DelayNs,
{
    fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        delay.delay_ms(50);
        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.write_command(
            ControllerTarget::Primary,
            cmd::FUNCTION_SET | cmd::DATA_8BIT | lines,
            delay,
        )
    }

    fn write_command(
        &mut self,
        _target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[CTRL_CMD, cmd_byte])
            .map_err(|e| DisplayError::I2cWrite(e.kind()))?;
        delay.delay_us(cmd::command_delay_us(cmd_byte));
        Ok(())
    }

    fn write_data(
        &mut self,
        _target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[CTRL_DATA, data])
            .map_err(|e| DisplayError::I2cWrite(e.kind()))?;
        delay.delay_us(50);
        Ok(())
    }
}

#[cfg(feature = "async")]
impl<I, D> Transport<D> for Aip31068<I>
where
    I: I2c,
    D: DelayNs,
{
    async fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        delay.delay_ms(50).await;
        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.write_command(
            ControllerTarget::Primary,
            cmd::FUNCTION_SET | cmd::DATA_8BIT | lines,
            delay,
        )
        .await
    }

    async fn write_command(
        &mut self,
        _target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[CTRL_CMD, cmd_byte])
            .await
            .map_err(|e| DisplayError::I2cWrite(e.kind()))?;
        delay.delay_us(cmd::command_delay_us(cmd_byte)).await;
        Ok(())
    }

    async fn write_data(
        &mut self,
        _target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[CTRL_DATA, data])
            .await
            .map_err(|e| DisplayError::I2cWrite(e.kind()))?;
        delay.delay_us(50).await;
        Ok(())
    }
}
