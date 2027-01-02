#![no_std]

mod error;
mod primitives;
mod ssd1680;

pub use error::Ssd1680Error;
pub use primitives::{
    Color, GDEY027T91_BUFFER_LEN, GDEY027T91_HEIGHT, GDEY027T91_WIDTH, PanelSpec, Rotation,
    pack_landscape_frame_into, pack_landscape_row,
};
pub use ssd1680::Ssd1680;
