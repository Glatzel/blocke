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

/// Bit masks mapping PCF8574 expander pins (`P0..P7`) to HD44780 signals.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Pcf8574Pinout {
    pub rs: u8,
    pub rw: u8,
    pub en: u8,
    pub backlight: u8,
    pub d4: u8,
    pub d5: u8,
    pub d6: u8,
    pub d7: u8,
}

impl Default for Pcf8574Pinout {
    fn default() -> Self {
        Self {
            rs: 0x01,
            rw: 0x02,
            en: 0x04,
            backlight: 0x08,
            d4: 0x10,
            d5: 0x20,
            d6: 0x40,
            d7: 0x80,
        }
    }
}

/// PCF8574 / PCF8574T / PCF8574A 4-bit I2C backpack adapter for a single
/// HD44780 controller.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Eq, PartialEq)]
pub struct Pcf8574<I> {
    i2c: I,
    address: u8,
    pinout: Pcf8574Pinout,
    backlight: bool,
}

impl<I> Pcf8574<I> {
    /// Default 7-bit I2C address for PCF8574 / PCF8574T backpacks.
    pub const DEFAULT_ADDRESS: u8 = 0x27;
    /// Default 7-bit I2C address for PCF8574A backpacks.
    pub const DEFAULT_ADDRESS_A: u8 = 0x3F;

    /// Creates a new PCF8574 adapter at [`Self::DEFAULT_ADDRESS`] (`0x27`).
    pub fn new(i2c: I) -> Self { Self::new_with_address(i2c, Self::DEFAULT_ADDRESS) }

    /// Creates a new PCF8574 adapter with a custom 7-bit I2C address.
    pub fn new_with_address(i2c: I, address: u8) -> Self {
        Self::new_with_pinout(i2c, address, Pcf8574Pinout::default())
    }

    /// Creates a new PCF8574 adapter with a custom I2C address and pin mapping.
    pub const fn new_with_pinout(i2c: I, address: u8, pinout: Pcf8574Pinout) -> Self {
        Self {
            i2c,
            address,
            pinout,
            backlight: true,
        }
    }

    /// Destroys the adapter and returns the underlying I2C bus.
    pub fn destroy(self) -> I { self.i2c }

    const fn backlight_bit(&self) -> u8 {
        if self.backlight {
            self.pinout.backlight
        } else {
            0
        }
    }

    const fn encode_nibble(&self, nibble: u8, rs: bool) -> u8 {
        let mut out = self.backlight_bit();
        if rs {
            out |= self.pinout.rs;
        }
        if (nibble & 0x01) != 0 {
            out |= self.pinout.d4;
        }
        if (nibble & 0x02) != 0 {
            out |= self.pinout.d5;
        }
        if (nibble & 0x04) != 0 {
            out |= self.pinout.d6;
        }
        if (nibble & 0x08) != 0 {
            out |= self.pinout.d7;
        }
        out
    }
}

#[cfg(not(feature = "async"))]
impl<I> Pcf8574<I>
where
    I: I2c,
{
    fn write_raw(&mut self, value: u8) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[value])
            .map_err(|e| DisplayError::I2cWrite(e.kind()))
    }

    fn pulse_nibble<D>(&mut self, nibble: u8, rs: bool, delay: &mut D) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        let base = self.encode_nibble(nibble, rs);
        self.write_raw(base | self.pinout.en)?;
        delay.delay_us(1);
        self.write_raw(base)?;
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
impl<I, D> Transport<D> for Pcf8574<I>
where
    I: I2c,
    D: DelayNs,
{
    fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        delay.delay_ms(50);
        self.write_raw(self.backlight_bit())?;

        // HD44780 4-bit initialization sequence.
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
impl<I> Backlight for Pcf8574<I>
where
    I: I2c,
{
    fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError> {
        self.backlight = on;
        self.write_raw(self.backlight_bit())
    }
}

#[cfg(feature = "async")]
impl<I> Pcf8574<I>
where
    I: I2c,
{
    async fn write_raw(&mut self, value: u8) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[value])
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
        self.write_raw(base | self.pinout.en).await?;
        delay.delay_us(1).await;
        self.write_raw(base).await?;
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
impl<I, D> Transport<D> for Pcf8574<I>
where
    I: I2c,
    D: DelayNs,
{
    async fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        delay.delay_ms(50).await;
        self.write_raw(self.backlight_bit()).await?;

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
impl<I> Backlight for Pcf8574<I>
where
    I: I2c,
{
    async fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError> {
        self.backlight = on;
        self.write_raw(self.backlight_bit()).await
    }
}
