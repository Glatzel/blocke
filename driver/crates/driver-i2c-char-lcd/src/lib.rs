#![no_std]

pub mod adapter;
mod display;
mod error;
mod primitives;
mod transport;

#[cfg(test)]
mod tests;

pub use adapter::{
    Aip31068, Mcp23008, Pcf8574, Pcf8574Dual, Pcf8574Pinout, St7032i, St7032iConfig,
};
pub use display::{Aip31068Lcd, CharLcd, Mcp23008Lcd, Pcf8574DualLcd, Pcf8574Lcd, St7032iLcd};
pub use error::DisplayError;
pub use primitives::{ControllerTarget, Direction, DisplaySize};
pub use transport::{Backlight, Contrast, Transport};
