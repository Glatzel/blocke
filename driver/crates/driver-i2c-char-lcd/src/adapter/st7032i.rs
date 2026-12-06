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
use crate::transport::{Contrast, Transport};

const CTRL_CMD: u8 = 0x00;
const CTRL_DATA: u8 = 0x40;
const EXTENDED_IS: u8 = 0x01;

/// Power, contrast, and oscillator configuration for [`St7032i`].
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct St7032iConfig {
    /// 6-bit contrast value (`0..=63`).
    pub contrast: u8,
    /// Enable internal charge-pump booster (needed for 3.3V operation).
    pub booster: bool,
    /// Follower amplification ratio (`0..=7`).
    pub follower_ratio: u8,
    /// Use 1/4 bias instead of 1/5 bias.
    pub bias_1_4: bool,
    /// Internal oscillator frequency index (`0..=7`).
    pub osc_freq: u8,
    /// Enable ICON display.
    pub icon: bool,
}

impl Default for St7032iConfig {
    fn default() -> Self {
        Self {
            contrast: 32,
            booster: true,
            follower_ratio: 4,
            bias_1_4: false,
            osc_freq: 4,
            icon: false,
        }
    }
}

/// Native-I2C ST7032i character LCD controller adapter.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Eq, PartialEq)]
pub struct St7032i<I> {
    i2c: I,
    address: u8,
    config: St7032iConfig,
    func_normal: u8,
}

impl<I> St7032i<I> {
    /// Default 7-bit I2C address for ST7032i displays.
    pub const DEFAULT_ADDRESS: u8 = 0x3E;

    /// Creates a new ST7032i adapter at [`Self::DEFAULT_ADDRESS`] (`0x3E`) with
    /// [`St7032iConfig::default`].
    pub fn new(i2c: I) -> Self {
        Self::new_with_config(i2c, Self::DEFAULT_ADDRESS, St7032iConfig::default())
    }

    /// Creates a new ST7032i adapter with a custom 7-bit I2C address and
    /// configuration.
    pub const fn new_with_config(i2c: I, address: u8, config: St7032iConfig) -> Self {
        Self {
            i2c,
            address,
            config,
            func_normal: cmd::FUNCTION_SET | cmd::DATA_8BIT | cmd::TWO_LINE,
        }
    }

    /// Destroys the adapter and returns the underlying I2C bus.
    pub fn destroy(self) -> I { self.i2c }

    const fn osc_byte(&self) -> u8 {
        0x10 | (if self.config.bias_1_4 { 0x08 } else { 0 }) | (self.config.osc_freq & 0x07)
    }

    const fn contrast_low_byte(&self) -> u8 { 0x70 | (self.config.contrast & 0x0F) }

    const fn power_contrast_high_byte(&self) -> u8 {
        0x50 | (if self.config.icon { 0x08 } else { 0 })
            | (if self.config.booster { 0x04 } else { 0 })
            | ((self.config.contrast >> 4) & 0x03)
    }

    const fn follower_byte(&self) -> u8 { 0x68 | (self.config.follower_ratio & 0x07) }
}

#[cfg(not(feature = "async"))]
impl<I> St7032i<I>
where
    I: I2c,
{
    fn send_cmd<D>(&mut self, cmd_byte: u8, delay: &mut D) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.i2c
            .write(self.address, &[CTRL_CMD, cmd_byte])
            .map_err(|e| DisplayError::I2cWrite(e.kind()))?;
        delay.delay_us(cmd::command_delay_us(cmd_byte));
        Ok(())
    }
}

#[cfg(not(feature = "async"))]
impl<I, D> Transport<D> for St7032i<I>
where
    I: I2c,
    D: DelayNs,
{
    fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        if self.config.contrast > 63 {
            return Err(DisplayError::InvalidContrast {
                value: self.config.contrast,
            });
        }

        delay.delay_ms(50);
        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.func_normal = cmd::FUNCTION_SET | cmd::DATA_8BIT | lines;

        self.send_cmd(self.func_normal, delay)?;
        self.send_cmd(self.func_normal | EXTENDED_IS, delay)?;
        self.send_cmd(self.osc_byte(), delay)?;
        self.send_cmd(self.contrast_low_byte(), delay)?;
        self.send_cmd(self.power_contrast_high_byte(), delay)?;
        self.send_cmd(self.follower_byte(), delay)?;
        delay.delay_ms(200);
        self.send_cmd(self.func_normal, delay)?;
        Ok(())
    }

    fn write_command(
        &mut self,
        _target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.send_cmd(cmd_byte, delay)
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

#[cfg(not(feature = "async"))]
impl<I, D> Contrast<D> for St7032i<I>
where
    I: I2c,
    D: DelayNs,
{
    fn set_contrast(&mut self, contrast: u8, delay: &mut D) -> Result<(), DisplayError> {
        if contrast > 63 {
            return Err(DisplayError::InvalidContrast { value: contrast });
        }
        self.config.contrast = contrast;
        self.send_cmd(self.func_normal | EXTENDED_IS, delay)?;
        self.send_cmd(self.contrast_low_byte(), delay)?;
        self.send_cmd(self.power_contrast_high_byte(), delay)?;
        self.send_cmd(self.func_normal, delay)
    }
}

#[cfg(feature = "async")]
impl<I> St7032i<I>
where
    I: I2c,
{
    async fn send_cmd<D>(&mut self, cmd_byte: u8, delay: &mut D) -> Result<(), DisplayError>
    where
        D: DelayNs,
    {
        self.i2c
            .write(self.address, &[CTRL_CMD, cmd_byte])
            .await
            .map_err(|e| DisplayError::I2cWrite(e.kind()))?;
        delay.delay_us(cmd::command_delay_us(cmd_byte)).await;
        Ok(())
    }
}

#[cfg(feature = "async")]
impl<I, D> Transport<D> for St7032i<I>
where
    I: I2c,
    D: DelayNs,
{
    async fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError> {
        if self.config.contrast > 63 {
            return Err(DisplayError::InvalidContrast {
                value: self.config.contrast,
            });
        }

        delay.delay_ms(50).await;
        let lines = if rows > 1 { cmd::TWO_LINE } else { 0 };
        self.func_normal = cmd::FUNCTION_SET | cmd::DATA_8BIT | lines;

        self.send_cmd(self.func_normal, delay).await?;
        self.send_cmd(self.func_normal | EXTENDED_IS, delay).await?;
        self.send_cmd(self.osc_byte(), delay).await?;
        self.send_cmd(self.contrast_low_byte(), delay).await?;
        self.send_cmd(self.power_contrast_high_byte(), delay)
            .await?;
        self.send_cmd(self.follower_byte(), delay).await?;
        delay.delay_ms(200).await;
        self.send_cmd(self.func_normal, delay).await?;
        Ok(())
    }

    async fn write_command(
        &mut self,
        _target: ControllerTarget,
        cmd_byte: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError> {
        self.send_cmd(cmd_byte, delay).await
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

#[cfg(feature = "async")]
impl<I, D> Contrast<D> for St7032i<I>
where
    I: I2c,
    D: DelayNs,
{
    async fn set_contrast(&mut self, contrast: u8, delay: &mut D) -> Result<(), DisplayError> {
        if contrast > 63 {
            return Err(DisplayError::InvalidContrast { value: contrast });
        }
        self.config.contrast = contrast;
        self.send_cmd(self.func_normal | EXTENDED_IS, delay).await?;
        self.send_cmd(self.contrast_low_byte(), delay).await?;
        self.send_cmd(self.power_contrast_high_byte(), delay)
            .await?;
        self.send_cmd(self.func_normal, delay).await
    }
}
