use embedded_hal_async::delay::DelayNs;

use crate::display::CharLcd;
use crate::error::DisplayError;
use crate::primitives::{ControllerTarget, Direction, cmd};
use crate::transport::{Backlight, Contrast, Transport};

impl<T, D> CharLcd<T, D>
where
    T: Transport<D>,
    D: DelayNs,
{
    /// Initializes the display controller(s) and clears the screen.
    pub async fn init(&mut self) -> Result<&mut Self, DisplayError> {
        if self.size.is_dual_controller() && !self.transport.supports_dual_controller() {
            return Err(DisplayError::UnsupportedGeometry {
                cols: self.size.cols(),
                rows: self.size.rows(),
            });
        }

        self.transport
            .init_bus(self.size.controller_rows(), &mut self.delay)
            .await?;

        self.transport
            .write_command(ControllerTarget::All, cmd::DISPLAY_CONTROL, &mut self.delay)
            .await?;
        self.transport
            .write_command(ControllerTarget::All, cmd::CLEAR_DISPLAY, &mut self.delay)
            .await?;
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::ENTRY_MODE_SET | self.entry_mode,
                &mut self.delay,
            )
            .await?;
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::DISPLAY_CONTROL | self.display_control,
                &mut self.delay,
            )
            .await?;
        self.active_controller = ControllerTarget::Primary;
        Ok(self)
    }

    /// Clears the display and resets the cursor to `(0, 0)`.
    pub async fn clear(&mut self) -> Result<&mut Self, DisplayError> {
        self.transport
            .write_command(ControllerTarget::All, cmd::CLEAR_DISPLAY, &mut self.delay)
            .await?;
        self.active_controller = ControllerTarget::Primary;
        Ok(self)
    }

    /// Returns the cursor to `(0, 0)` and resets any display shift.
    pub async fn home(&mut self) -> Result<&mut Self, DisplayError> {
        self.transport
            .write_command(ControllerTarget::All, cmd::RETURN_HOME, &mut self.delay)
            .await?;
        self.active_controller = ControllerTarget::Primary;
        Ok(self)
    }

    /// Moves the cursor to column `col` and row `row` (0-indexed).
    pub async fn set_cursor(&mut self, col: u8, row: u8) -> Result<&mut Self, DisplayError> {
        let (target, addr) = self.size.ddram_addr(col, row)?;
        self.active_controller = target;
        self.transport
            .write_command(target, cmd::SET_DDRAM_ADDR | addr, &mut self.delay)
            .await?;
        Ok(self)
    }

    /// Turns the display output on or off without clearing DDRAM.
    pub async fn set_display(&mut self, on: bool) -> Result<&mut Self, DisplayError> {
        if on {
            self.display_control |= cmd::DISPLAY_ON;
        } else {
            self.display_control &= !cmd::DISPLAY_ON;
        }
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::DISPLAY_CONTROL | self.display_control,
                &mut self.delay,
            )
            .await?;
        Ok(self)
    }

    /// Shows or hides the underline cursor.
    pub async fn set_cursor_visible(&mut self, visible: bool) -> Result<&mut Self, DisplayError> {
        if visible {
            self.display_control |= cmd::CURSOR_ON;
        } else {
            self.display_control &= !cmd::CURSOR_ON;
        }
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::DISPLAY_CONTROL | self.display_control,
                &mut self.delay,
            )
            .await?;
        Ok(self)
    }

    /// Enables or disables blinking at the cursor position.
    pub async fn set_cursor_blink(&mut self, blink: bool) -> Result<&mut Self, DisplayError> {
        if blink {
            self.display_control |= cmd::BLINK_ON;
        } else {
            self.display_control &= !cmd::BLINK_ON;
        }
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::DISPLAY_CONTROL | self.display_control,
                &mut self.delay,
            )
            .await?;
        Ok(self)
    }

    /// Configures cursor movement direction and automatic display shifting on
    /// write.
    pub async fn set_entry_mode(
        &mut self,
        dir: Direction,
        auto_shift: bool,
    ) -> Result<&mut Self, DisplayError> {
        self.entry_mode = match dir {
            Direction::Right => cmd::ENTRY_INCREMENT,
            Direction::Left => 0,
        };
        if auto_shift {
            self.entry_mode |= cmd::ENTRY_SHIFT;
        }
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::ENTRY_MODE_SET | self.entry_mode,
                &mut self.delay,
            )
            .await?;
        Ok(self)
    }

    /// Shifts the entire display content one column left or right.
    pub async fn shift_display(&mut self, dir: Direction) -> Result<&mut Self, DisplayError> {
        let dir_bit = match dir {
            Direction::Right => cmd::SHIFT_RIGHT,
            Direction::Left => 0,
        };
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::CURSOR_SHIFT | cmd::SHIFT_DISPLAY | dir_bit,
                &mut self.delay,
            )
            .await?;
        Ok(self)
    }

    /// Shifts the cursor one position left or right without changing DDRAM.
    pub async fn shift_cursor(&mut self, dir: Direction) -> Result<&mut Self, DisplayError> {
        let dir_bit = match dir {
            Direction::Right => cmd::SHIFT_RIGHT,
            Direction::Left => 0,
        };
        self.transport
            .write_command(
                self.active_controller,
                cmd::CURSOR_SHIFT | dir_bit,
                &mut self.delay,
            )
            .await?;
        Ok(self)
    }

    /// Programs a custom 5x8 glyph into CGRAM `slot` (`0..8`) and returns to
    /// DDRAM mode.
    pub async fn create_char(
        &mut self,
        slot: u8,
        bitmap: &[u8; 8],
    ) -> Result<&mut Self, DisplayError> {
        if slot >= 8 {
            return Err(DisplayError::InvalidCustomCharSlot { slot });
        }
        self.transport
            .write_command(
                ControllerTarget::All,
                cmd::SET_CGRAM_ADDR | (slot << 3),
                &mut self.delay,
            )
            .await?;
        for &row_bits in bitmap {
            self.transport
                .write_data(ControllerTarget::All, row_bits, &mut self.delay)
                .await?;
        }
        self.transport
            .write_command(ControllerTarget::All, cmd::SET_DDRAM_ADDR, &mut self.delay)
            .await?;
        self.active_controller = ControllerTarget::Primary;
        Ok(self)
    }

    /// Writes a single byte to the active controller's DDRAM.
    pub async fn write_byte(&mut self, byte: u8) -> Result<&mut Self, DisplayError> {
        self.transport
            .write_data(self.active_controller, byte, &mut self.delay)
            .await?;
        Ok(self)
    }

    /// Writes raw bytes to the active controller's DDRAM.
    pub async fn write_bytes(&mut self, bytes: &[u8]) -> Result<&mut Self, DisplayError> {
        for &byte in bytes {
            self.transport
                .write_data(self.active_controller, byte, &mut self.delay)
                .await?;
        }
        Ok(self)
    }

    /// Writes a string slice to the active controller's DDRAM.
    pub async fn write_str(&mut self, text: &str) -> Result<&mut Self, DisplayError> {
        self.write_bytes(text.as_bytes()).await
    }

    /// Sends a raw HD44780 command byte to all controllers.
    pub async fn send_command(&mut self, raw_cmd: u8) -> Result<&mut Self, DisplayError> {
        self.transport
            .write_command(ControllerTarget::All, raw_cmd, &mut self.delay)
            .await?;
        Ok(self)
    }
}

impl<T, D> CharLcd<T, D>
where
    T: Backlight,
{
    /// Turns the display backlight on or off.
    pub async fn set_backlight(&mut self, on: bool) -> Result<&mut Self, DisplayError> {
        self.transport.set_backlight(on).await?;
        Ok(self)
    }
}

impl<T, D> CharLcd<T, D>
where
    T: Contrast<D>,
    D: DelayNs,
{
    /// Sets the display contrast on controllers that support software contrast.
    pub async fn set_contrast(&mut self, contrast: u8) -> Result<&mut Self, DisplayError> {
        self.transport
            .set_contrast(contrast, &mut self.delay)
            .await?;
        Ok(self)
    }
}
