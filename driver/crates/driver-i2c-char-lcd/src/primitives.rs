use crate::error::DisplayError;

/// Character LCD dimensions and DDRAM row address layout.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DisplaySize {
    /// 8 columns by 2 rows.
    Lcd8x2,
    /// 16 columns by 1 row.
    Lcd16x1,
    /// 16 columns by 2 rows.
    Lcd16x2,
    /// 16 columns by 4 rows.
    Lcd16x4,
    /// 20 columns by 2 rows.
    Lcd20x2,
    /// 20 columns by 4 rows.
    Lcd20x4,
    /// 40 columns by 2 rows.
    Lcd40x2,
    /// 40 columns by 4 rows (dual HD44780 controllers).
    Lcd40x4,
    /// Custom display dimensions and row offsets.
    Custom {
        cols: u8,
        rows: u8,
        row_offsets: [u8; 4],
        dual_controller: bool,
    },
}

impl DisplaySize {
    /// Returns the number of columns.
    pub const fn cols(&self) -> u8 {
        match *self {
            Self::Lcd8x2 => 8,
            Self::Lcd16x1 | Self::Lcd16x2 | Self::Lcd16x4 => 16,
            Self::Lcd20x2 | Self::Lcd20x4 => 20,
            Self::Lcd40x2 | Self::Lcd40x4 => 40,
            Self::Custom { cols, .. } => cols,
        }
    }

    /// Returns the number of rows.
    pub const fn rows(&self) -> u8 {
        match *self {
            Self::Lcd16x1 => 1,
            Self::Lcd8x2 | Self::Lcd16x2 | Self::Lcd20x2 | Self::Lcd40x2 => 2,
            Self::Lcd16x4 | Self::Lcd20x4 | Self::Lcd40x4 => 4,
            Self::Custom { rows, .. } => rows,
        }
    }

    /// Returns `true` if this display uses two HD44780 controllers.
    pub const fn is_dual_controller(&self) -> bool {
        match *self {
            Self::Lcd40x4 => true,
            Self::Custom {
                dual_controller, ..
            } => dual_controller,
            _ => false,
        }
    }

    /// Returns the number of rows managed by each controller.
    pub const fn controller_rows(&self) -> u8 {
        if self.is_dual_controller() {
            2
        } else {
            self.rows()
        }
    }

    /// Computes the target controller and DDRAM address for `(col, row)`.
    pub const fn ddram_addr(
        &self,
        col: u8,
        row: u8,
    ) -> Result<(ControllerTarget, u8), DisplayError> {
        let cols = self.cols();
        let rows = self.rows();
        if col >= cols || row >= rows || row >= 4 {
            return Err(DisplayError::OutOfBounds {
                col,
                row,
                cols,
                rows,
            });
        }

        let offsets = match *self {
            Self::Lcd8x2 | Self::Lcd16x2 | Self::Lcd20x2 | Self::Lcd40x2 => {
                [0x00, 0x40, 0x00, 0x00]
            }
            Self::Lcd16x1 => [0x00, 0x00, 0x00, 0x00],
            Self::Lcd16x4 => [0x00, 0x40, 0x10, 0x50],
            Self::Lcd20x4 => [0x00, 0x40, 0x14, 0x54],
            Self::Lcd40x4 => [0x00, 0x40, 0x00, 0x40],
            Self::Custom { row_offsets, .. } => row_offsets,
        };

        let target = if self.is_dual_controller() && row >= 2 {
            ControllerTarget::Secondary
        } else {
            ControllerTarget::Primary
        };

        Ok((target, offsets[row as usize] + col))
    }
}

/// Shift or cursor movement direction.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Direction {
    Left,
    Right,
}

/// Target HD44780 controller for single- or dual-controller displays.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControllerTarget {
    /// Primary (or sole) controller.
    Primary,
    /// Secondary controller (rows 2..3 on 40x4 displays).
    Secondary,
    /// Both controllers on dual-controller displays (same as `Primary` on
    /// single-controller displays).
    All,
}

/// HD44780 instruction set constants and timing helpers.
pub(crate) mod cmd {
    pub const CLEAR_DISPLAY: u8 = 0x01;
    pub const RETURN_HOME: u8 = 0x02;
    pub const ENTRY_MODE_SET: u8 = 0x04;
    pub const ENTRY_INCREMENT: u8 = 0x02;
    pub const ENTRY_SHIFT: u8 = 0x01;
    pub const DISPLAY_CONTROL: u8 = 0x08;
    pub const DISPLAY_ON: u8 = 0x04;
    pub const CURSOR_ON: u8 = 0x02;
    pub const BLINK_ON: u8 = 0x01;
    pub const CURSOR_SHIFT: u8 = 0x10;
    pub const SHIFT_DISPLAY: u8 = 0x08;
    pub const SHIFT_RIGHT: u8 = 0x04;
    pub const FUNCTION_SET: u8 = 0x20;
    pub const DATA_8BIT: u8 = 0x10;
    pub const TWO_LINE: u8 = 0x08;
    #[allow(dead_code)]
    pub const FONT_5X10: u8 = 0x04;
    pub const SET_CGRAM_ADDR: u8 = 0x40;
    pub const SET_DDRAM_ADDR: u8 = 0x80;

    /// Execution delay in microseconds required after sending `cmd`.
    pub const fn command_delay_us(cmd: u8) -> u32 {
        if cmd == CLEAR_DISPLAY || (cmd & 0xFE) == RETURN_HOME {
            2_000
        } else {
            50
        }
    }
}
