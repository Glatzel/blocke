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
use crate::transport::{Backlight, Transport};

const REG_IODIR: u8 = 0x00;
const REG_GPIO: u8 = 0x09;

// Adafruit I2C/SPI LCD Backpack pin mapping on MCP23008:
// GP1 = RS, GP2 = EN, GP3..GP6 = D4..D7, GP7 = Backlight.
const RS: u8 = 0x02;
const EN: u8 = 0x04;
const BACKLIGHT: u8 = 0x80;

/// Adafruit MCP23008 4-bit I2C backpack adapter for HD44780 displays.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Eq, PartialEq)]
pub struct Mcp23008<I> {
    i2c: I,
    address: u8,
    backlight: bool,
}

impl<I> Mcp23008<I> {
    /// Default 7-bit I2C address for the Adafruit MCP23008 backpack.
    pub const DEFAULT_ADDRESS: u8 = 0x20;

    /// Creates a new MCP23008 adapter at [`Self::DEFAULT_ADDRESS`] (`0x20`).
    pub const fn new(i2c: I) -> Self { Self::new_with_address(i2c, Self::DEFAULT_ADDRESS) }

    /// Creates a new MCP23008 adapter with a custom 7-bit I2C address.
    pub const fn new_with_address(i2c: I, address: u8) -> Self {
        Self {
            i2c,
            address,
            backlight: true,
        }
    }

    /// Destroys the adapter and returns the underlying I2C bus.
    pub fn destroy(self) -> I { self.i2c }

    const fn backlight_bit(&self) -> u8 { if self.backlight { BACKLIGHT } else { 0 } }

    const fn encode_nibble(&self, nibble: u8, rs: bool) -> u8 {
        let mut out = self.backlight_bit() | ((nibble & 0x0F) << 3);
        if rs {
            out |= RS;
        }
        out
    }
}

#[cfg(not(feature = "async"))]
impl<I> Mcp23008<I>
where
    I: I2c,
{
    fn write_reg(&mut self, reg: u8, value: u8) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[reg, value])
            .map_err(|e| DisplayError::I2cWrite(e.kind()))
    }

    fn pulse_nibble<D>(&mut self, nibble: u8, rs: bool, delay: &mut D) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        let base = self.encode_nibble(nibble, rs);
        self.write_reg(REG_GPIO, base | EN)?;
        delay.delay_us(1);
        self.write_reg(REG_GPIO, base)?;
        delay.delay_us(1);
        Ok(())
    }

    fn write_byte_4bit<D>(
        &mut self,
        byte: u8,
        rs: bool,
        delay: &mut D,
        post_delay_us: u32,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.pulse_nibble((byte >> 4) & 0x0F, rs, delay)?;
        self.pulse_nibble(byte & 0x0F, rs, delay)?;
        delay.delay_us(post_delay_us);
        Ok(())
    }
}

#[cfg(not(feature = "async"))]
impl<I, D> Transport<D> for Mcp23008<I>
where
    I: I2c,
    D: DelayNs,
{
    fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        self.write_reg(REG_IODIR, 0x00)?;
        self.write_reg(REG_GPIO, self.backlight_bit())?;
        delay.delay_ms(50);

        self.pulse_nibble(0x03, false, delay)?;
        delay.delay_ms(5);
        self.pulse_nibble(0x03, false, delay)?;
        delay.delay_us(150);
        self.pulse_nibble(0x03, false, delay)?;
        delay.delay_us(150);
        self.pulse_nibble(0x02, false, delay)?;
        delay.delay_us(150);

        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.write_command(ControllerTarget::Primary, cmd::FUNCTION_SET | lines, delay)
    }

    fn write_command(
        &mut self,
        _target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(cmd_byte, false, delay, cmd::command_delay_us(cmd_byte))
    }

    fn write_data(
        &mut self,
        _target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(data, true, delay, 50)
    }
}

#[cfg(not(feature = "async"))]
impl<I> Backlight for Mcp23008<I>
where
    I: I2c,
{
    fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError> {
        self.backlight = on;
        self.write_reg(REG_GPIO, self.backlight_bit())
    }
}

#[cfg(feature = "async")]
impl<I> Mcp23008<I>
where
    I: I2c,
{
    async fn write_reg(&mut self, reg: u8, value: u8) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[reg, value])
            .await
            .map_err(|e| DisplayError::I2cWrite(e.kind()))
    }

    async fn pulse_nibble<D>(
        &mut self,
        nibble: u8,
        rs: bool,
        delay: &mut D,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        let base = self.encode_nibble(nibble, rs);
        self.write_reg(REG_GPIO, base | EN).await?;
        delay.delay_us(1).await;
        self.write_reg(REG_GPIO, base).await?;
        delay.delay_us(1).await;
        Ok(())
    }

    async fn write_byte_4bit<D>(
        &mut self,
        byte: u8,
        rs: bool,
        delay: &mut D,
        post_delay_us: u32,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.pulse_nibble((byte >> 4) & 0x0F, rs, delay).await?;
        self.pulse_nibble(byte & 0x0F, rs, delay).await?;
        delay.delay_us(post_delay_us).await;
        Ok(())
    }
}

#[cfg(feature = "async")]
impl<I, D> Transport<D> for Mcp23008<I>
where
    I: I2c,
    D: DelayNs,
{
    async fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        self.write_reg(REG_IODIR, 0x00).await?;
        self.write_reg(REG_GPIO, self.backlight_bit()).await?;
        delay.delay_ms(50).await;

        self.pulse_nibble(0x03, false, delay).await?;
        delay.delay_ms(5).await;
        self.pulse_nibble(0x03, false, delay).await?;
        delay.delay_us(150).await;
        self.pulse_nibble(0x03, false, delay).await?;
        delay.delay_us(150).await;
        self.pulse_nibble(0x02, false, delay).await?;
        delay.delay_us(150).await;

        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.write_command(ControllerTarget::Primary, cmd::FUNCTION_SET | lines, delay)
            .await
    }

    async fn write_command(
        &mut self,
        _target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(cmd_byte, false, delay, cmd::command_delay_us(cmd_byte))
            .await
    }

    async fn write_data(
        &mut self,
        _target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(data, true, delay, 50).await
    }
}

#[cfg(feature = "async")]
impl<I> Backlight for Mcp23008<I>
where
    I: I2c,
{
    async fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError> {
        self.backlight = on;
        self.write_reg(REG_GPIO, self.backlight_bit()).await
    }
}
