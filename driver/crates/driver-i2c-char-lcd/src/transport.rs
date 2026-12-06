#[cfg(feature = "async")]
use core::future::Future;

#[cfg(not(feature = "async"))]
use embedded_hal::delay::DelayNs;
#[cfg(feature = "async")]
use embedded_hal_async::delay::DelayNs;

use crate::error::DisplayError;
use crate::primitives::ControllerTarget;

/// Low-level transport for sending HD44780 commands and data to a display
/// controller.
#[cfg(not(feature = "async"))]
pub trait Transport<D>
where
    D: DelayNs,
{
    /// Returns `true` if this transport supports dual-controller displays (such
    /// as 40x4).
    fn supports_dual_controller(&self) -> bool { false }

    /// Initializes the underlying bus and places the controller in the expected
    /// interface mode.
    fn init_bus(&mut self, rows: u8, delay: &mut D) -> Result<(), DisplayError>;

    /// Writes a command byte to `target`.
    fn write_command(
        &mut self,
        target: ControllerTarget,
        cmd: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError>;

    /// Writes a data byte (DDRAM or CGRAM) to `target`.
    fn write_data(
        &mut self,
        target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> Result<(), DisplayError>;
}

/// Low-level transport for sending HD44780 commands and data to a display
/// controller.
#[cfg(feature = "async")]
pub trait Transport<D>
where
    D: DelayNs,
{
    /// Returns `true` if this transport supports dual-controller displays (such
    /// as 40x4).
    fn supports_dual_controller(&self) -> bool { false }

    /// Initializes the underlying bus and places the controller in the expected
    /// interface mode.
    fn init_bus(
        &mut self,
        rows: u8,
        delay: &mut D,
    ) -> impl Future<Output = Result<(), DisplayError>>;

    /// Writes a command byte to `target`.
    fn write_command(
        &mut self,
        target: ControllerTarget,
        cmd: u8,
        delay: &mut D,
    ) -> impl Future<Output = Result<(), DisplayError>>;

    /// Writes a data byte (DDRAM or CGRAM) to `target`.
    fn write_data(
        &mut self,
        target: ControllerTarget,
        data: u8,
        delay: &mut D,
    ) -> impl Future<Output = Result<(), DisplayError>>;
}

/// Optional backlight control supported by I2C expander adapters.
#[cfg(not(feature = "async"))]
pub trait Backlight {
    /// Turns the display backlight on or off.
    fn set_backlight(&mut self, on: bool) -> Result<(), DisplayError>;
}

/// Optional backlight control supported by I2C expander adapters.
#[cfg(feature = "async")]
pub trait Backlight {
    /// Turns the display backlight on or off.
    fn set_backlight(&mut self, on: bool) -> impl Future<Output = Result<(), DisplayError>>;
}

/// Optional software contrast control supported by controllers such as ST7032i.
#[cfg(not(feature = "async"))]
pub trait Contrast<D>
where
    D: DelayNs,
{
    /// Sets the display contrast level.
    fn set_contrast(&mut self, contrast: u8, delay: &mut D) -> Result<(), DisplayError>;
}

/// Optional software contrast control supported by controllers such as ST7032i.
#[cfg(feature = "async")]
pub trait Contrast<D>
where
    D: DelayNs,
{
    /// Sets the display contrast level.
    fn set_contrast(
        &mut self,
        contrast: u8,
        delay: &mut D,
    ) -> impl Future<Output = Result<(), DisplayError>>;
}
