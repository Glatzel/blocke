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

const RS: u8 = 0x01;
const E2: u8 = 0x02;
const E1: u8 = 0x04;
const BACKLIGHT: u8 = 0x08;

/// PCF8574 dual-enable (`E1`/`E2`) 4-bit I2C backpack adapter for
/// dual-controller displays (such as 40x4).
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Eq, PartialEq)]
pub struct Pcf8574Dual<I> {
    i2c: I,
    address: u8,
    backlight: bool,
}

impl<I> Pcf8574Dual<I> {
    /// Default 7-bit I2C address for PCF8574 dual-controller backpacks.
    pub const DEFAULT_ADDRESS: u8 = 0x27;

    /// Creates a new dual-controller PCF8574 adapter at
    /// [`Self::DEFAULT_ADDRESS`] (`0x27`).
    pub const fn new(i2c: I) -> Self { Self::new_with_address(i2c, Self::DEFAULT_ADDRESS) }

    /// Creates a new dual-controller PCF8574 adapter with a custom 7-bit I2C
    /// address.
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
        let mut out = self.backlight_bit() | ((nibble & 0x0F) << 4);
        if rs {
            out |= RS;
        }
        out
    }
}

#[cfg(not(feature = "async"))]
impl<I> Pcf8574Dual<I>
where
    I: I2c,
{
    fn write_raw(&mut self, value: u8) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[value])
            .map_err(|e| DisplayError::I2cWrite(e.kind()))
    }

    fn pulse_nibble_en<D>(
        &mut self,
        base: u8,
        en_pin: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.write_raw(base | en_pin)?;
        delay.delay_us(1);
        self.write_raw(base)?;
        delay.delay_us(1);
        Ok(())
    }

    fn pulse_nibble<D>(
        &mut self,
        target: ControllerTarget,
        nibble: u8,
        rs: bool,
        delay: &mut D,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        let base = self.encode_nibble(nibble, rs);
        match target {
            ControllerTarget::Primary => self.pulse_nibble_en(base, E1, delay),
            ControllerTarget::Secondary => self.pulse_nibble_en(base, E2, delay),
            ControllerTarget::All => {
                self.pulse_nibble_en(base, E1, delay)?;
                self.pulse_nibble_en(base, E2, delay)
            }
        }
    }

    fn write_byte_4bit<D>(
        &mut self,
        target: ControllerTarget,
        byte: u8,
        rs: bool,
        delay: &mut D,
        post_delay_us: u32,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.pulse_nibble(target, (byte >> 4) & 0x0F, rs, delay)?;
        self.pulse_nibble(target, byte & 0x0F, rs, delay)?;
        delay.delay_us(post_delay_us);
        Ok(())
    }
}

#[cfg(not(feature = "async"))]
impl<I, D> Transport<D> for Pcf8574Dual<I>
where
    I: I2c,
    D: DelayNs,
{
    fn supports_dual_controller(&self) -> bool { true }

    fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        delay.delay_ms(50);
        self.write_raw(self.backlight_bit())?;

        self.pulse_nibble(ControllerTarget::All, 0x03, false, delay)?;
        delay.delay_ms(5);
        self.pulse_nibble(ControllerTarget::All, 0x03, false, delay)?;
        delay.delay_us(150);
        self.pulse_nibble(ControllerTarget::All, 0x03, false, delay)?;
        delay.delay_us(150);
        self.pulse_nibble(ControllerTarget::All, 0x02, false, delay)?;
        delay.delay_us(150);

        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.write_command(ControllerTarget::All, cmd::FUNCTION_SET | lines, delay)
    }

    fn write_command(
        &mut self,
        target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(
            target,
            cmd_byte,
            false,
            delay,
            cmd::command_delay_us(cmd_byte),
        )
    }

    fn write_data(
        &mut self,
        target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(target, data, true, delay, 50)
    }
}

#[cfg(not(feature = "async"))]
impl<I> Backlight for Pcf8574Dual<I>
where
    I: I2c,
{
    fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError> {
        self.backlight = on;
        self.write_raw(self.backlight_bit())
    }
}

#[cfg(feature = "async")]
impl<I> Pcf8574Dual<I>
where
    I: I2c,
{
    async fn write_raw(&mut self, value: u8) -> Result<(), DisplayError> {
        self.i2c
            .write(self.address, &[value])
            .await
            .map_err(|e| DisplayError::I2cWrite(e.kind()))
    }

    async fn pulse_nibble_en<D>(
        &mut self,
        base: u8,
        en_pin: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.write_raw(base | en_pin).await?;
        delay.delay_us(1).await;
        self.write_raw(base).await?;
        delay.delay_us(1).await;
        Ok(())
    }

    async fn pulse_nibble<D>(
        &mut self,
        target: ControllerTarget,
        nibble: u8,
        rs: bool,
        delay: &mut D,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        let base = self.encode_nibble(nibble, rs);
        match target {
            ControllerTarget::Primary => self.pulse_nibble_en(base, E1, delay).await,
            ControllerTarget::Secondary => self.pulse_nibble_en(base, E2, delay).await,
            ControllerTarget::All => {
                self.pulse_nibble_en(base, E1, delay).await?;
                self.pulse_nibble_en(base, E2, delay).await
            }
        }
    }

    async fn write_byte_4bit<D>(
        &mut self,
        target: ControllerTarget,
        byte: u8,
        rs: bool,
        delay: &mut D,
        post_delay_us: u32,
    ) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.pulse_nibble(target, (byte >> 4) & 0x0F, rs, delay)
            .await?;
        self.pulse_nibble(target, byte & 0x0F, rs, delay).await?;
        delay.delay_us(post_delay_us).await;
        Ok(())
    }
}

#[cfg(feature = "async")]
impl<I, D> Transport<D> for Pcf8574Dual<I>
where
    I: I2c,
    D: DelayNs,
{
    fn supports_dual_controller(&self) -> bool { true }

    async fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        delay.delay_ms(50).await;
        self.write_raw(self.backlight_bit()).await?;

        self.pulse_nibble(ControllerTarget::All, 0x03, false, delay)
            .await?;
        delay.delay_ms(5).await;
        self.pulse_nibble(ControllerTarget::All, 0x03, false, delay)
            .await?;
        delay.delay_us(150).await;
        self.pulse_nibble(ControllerTarget::All, 0x03, false, delay)
            .await?;
        delay.delay_us(150).await;
        self.pulse_nibble(ControllerTarget::All, 0x02, false, delay)
            .await?;
        delay.delay_us(150).await;

        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.write_command(ControllerTarget::All, cmd::FUNCTION_SET | lines, delay)
            .await
    }

    async fn write_command(
        &mut self,
        target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(
            target,
            cmd_byte,
            false,
            delay,
            cmd::command_delay_us(cmd_byte),
        )
        .await
    }

    async fn write_data(
        &mut self,
        target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.write_byte_4bit(target, data, true, delay, 50).await
    }
}

#[cfg(feature = "async")]
impl<I> Backlight for Pcf8574Dual<I>
where
    I: I2c,
{
    async fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError> {
        self.backlight = on;
        self.write_raw(self.backlight_bit()).await
    }
}
