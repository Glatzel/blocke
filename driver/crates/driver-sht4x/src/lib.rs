#![no_std]
mod error;
mod primitives;

pub use error::Sht4xError;
pub use primitives::*;
mod sht4x;
pub use sht4x::*;
