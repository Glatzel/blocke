#![no_std]
mod error;
mod max7219;
mod primitives;
pub mod segment;
pub use error::Max7219Error;
pub use max7219::*;
pub use primitives::{Command, DecodeMode, Intensity, ScanLimit};
pub use segment::*;
