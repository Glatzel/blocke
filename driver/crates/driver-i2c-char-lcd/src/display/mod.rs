#[cfg(feature = "async")]
mod impl_async;
#[cfg(not(feature = "async"))]
mod impl_sync;

use crate::adapter::{Aip31068, Mcp23008, Pcf8574, Pcf8574Dual, St7032i, St7032iConfig};
use crate::primitives::{ControllerTarget, DisplaySize, cmd};

/// Character LCD using a PCF8574 / PCF8574T / PCF8574A I2C backpack.
pub type Pcf8574Lcd<I, D> = CharLcd<Pcf8574<I>, D>;
/// Dual-controller character LCD (such as 40x4) using a PCF8574 dual-enable I2C
/// backpack.
pub type Pcf8574DualLcd<I, D> = CharLcd<Pcf8574Dual<I>, D>;
/// Character LCD using an Adafruit MCP23008 I2C backpack.
pub type Mcp23008Lcd<I, D> = CharLcd<Mcp23008<I>, D>;
/// Character LCD using a native-I2C AiP31068 controller.
pub type Aip31068Lcd<I, D> = CharLcd<Aip31068<I>, D>;
/// Character LCD using a native-I2C ST7032i controller.
pub type St7032iLcd<I, D> = CharLcd<St7032i<I>, D>;

/// High-level character LCD driver parameterized over a
/// [`Transport`](crate::Transport) and delay.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Eq, PartialEq)]
pub struct CharLcd<T, D> {
    transport: T,
    size: DisplaySize,
    delay: D,
    active_controller: ControllerTarget,
    display_control: u8,
    entry_mode: u8,
}

impl<T, D> CharLcd<T, D> {
    /// Creates a new character LCD driver from a custom transport, display
    /// size, and delay.
    pub const fn new(transport: T, size: DisplaySize, delay: D) -> Self {
        Self {
            transport,
            size,
            delay,
            active_controller: ControllerTarget::Primary,
            display_control: cmd::DISPLAY_ON,
            entry_mode: cmd::ENTRY_INCREMENT,
        }
    }

    /// Returns the configured display dimensions.
    pub const fn size(&self) -> DisplaySize { self.size }

    /// Returns a shared reference to the underlying transport.
    pub const fn transport(&self) -> &T { &self.transport }

    /// Returns a mutable reference to the underlying transport.
    pub const fn transport_mut(&mut self) -> &mut T { &mut self.transport }

    /// Consumes the driver and returns the underlying transport and delay.
    pub fn destroy(self) -> (T, D) { (self.transport, self.delay) }
}

impl<I, D> Pcf8574Lcd<I, D> {
    /// Creates a PCF8574-backed LCD driver at the default address (`0x27`).
    pub fn new_pcf8574(i2c: I, size: DisplaySize, delay: D) -> Self {
        Self::new(Pcf8574::new(i2c), size, delay)
    }

    /// Creates a PCF8574-backed LCD driver at a custom 7-bit I2C address.
    pub fn new_pcf8574_with_address(i2c: I, address: u8, size: DisplaySize, delay: D) -> Self {
        Self::new(Pcf8574::new_with_address(i2c, address), size, delay)
    }
}

impl<I, D> Pcf8574DualLcd<I, D> {
    /// Creates a dual-controller PCF8574-backed LCD driver at the default
    /// address (`0x27`).
    pub const fn new_pcf8574_dual(i2c: I, size: DisplaySize, delay: D) -> Self {
        Self::new(Pcf8574Dual::new(i2c), size, delay)
    }

    /// Creates a dual-controller PCF8574-backed LCD driver at a custom 7-bit
    /// I2C address.
    pub const fn new_pcf8574_dual_with_address(
        i2c: I,
        address: u8,
        size: DisplaySize,
        delay: D,
    ) -> Self {
        Self::new(Pcf8574Dual::new_with_address(i2c, address), size, delay)
    }
}

impl<I, D> Mcp23008Lcd<I, D> {
    /// Creates an Adafruit MCP23008-backed LCD driver at the default address
    /// (`0x20`).
    pub const fn new_mcp23008(i2c: I, size: DisplaySize, delay: D) -> Self {
        Self::new(Mcp23008::new(i2c), size, delay)
    }

    /// Creates an Adafruit MCP23008-backed LCD driver at a custom 7-bit I2C
    /// address.
    pub const fn new_mcp23008_with_address(
        i2c: I,
        address: u8,
        size: DisplaySize,
        delay: D,
    ) -> Self {
        Self::new(Mcp23008::new_with_address(i2c, address), size, delay)
    }
}

impl<I, D> Aip31068Lcd<I, D> {
    /// Creates a native-I2C AiP31068 LCD driver at the default address
    /// (`0x3E`).
    pub const fn new_aip31068(i2c: I, size: DisplaySize, delay: D) -> Self {
        Self::new(Aip31068::new(i2c), size, delay)
    }

    /// Creates a native-I2C AiP31068 LCD driver at a custom 7-bit I2C address.
    pub const fn new_aip31068_with_address(
        i2c: I,
        address: u8,
        size: DisplaySize,
        delay: D,
    ) -> Self {
        Self::new(Aip31068::new_with_address(i2c, address), size, delay)
    }
}

impl<I, D> St7032iLcd<I, D> {
    /// Creates a native-I2C ST7032i LCD driver at the default address (`0x3E`)
    /// and configuration.
    pub fn new_st7032i(i2c: I, size: DisplaySize, delay: D) -> Self {
        Self::new(St7032i::new(i2c), size, delay)
    }

    /// Creates a native-I2C ST7032i LCD driver with a custom address and
    /// configuration.
    pub const fn new_st7032i_with_config(
        i2c: I,
        address: u8,
        config: St7032iConfig,
        size: DisplaySize,
        delay: D,
    ) -> Self {
        Self::new(St7032i::new_with_config(i2c, address, config), size, delay)
    }
}
