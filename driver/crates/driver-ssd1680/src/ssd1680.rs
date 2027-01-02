use embedded_hal::digital::OutputPin;
#[cfg(not(feature = "async"))]
use embedded_hal::{
    delay::DelayNs,
    digital::{Error as DigitalError, InputPin},
    spi::{Error as SpiError, SpiDevice},
};
#[cfg(feature = "async")]
use embedded_hal::{digital::Error as DigitalError, spi::Error as SpiError};
#[cfg(feature = "async")]
use embedded_hal_async::{delay::DelayNs, digital::Wait, spi::SpiDevice};

use crate::error::Ssd1680Error;
#[cfg(not(feature = "async"))]
use crate::primitives::BUSY_TIMEOUT_MS;
use crate::primitives::{
    Color, Command, MAX_BYTES_PER_ROW, PanelSpec, Rotation, pack_landscape_row,
};

const CHUNK_LEN: usize = 256;

/// Generic `SSD1680` monochrome e-ink controller driver with panel presets.
#[derive(Debug)]
pub struct Ssd1680<SPI, DC, RST, BUSY, DLY> {
    spi: SPI,
    dc: DC,
    rst: RST,
    busy: BUSY,
    delay: DLY,
    panel: PanelSpec,
}

impl<SPI, DC, RST, BUSY, DLY> Ssd1680<SPI, DC, RST, BUSY, DLY> {
    /// Creates a new `SSD1680` driver for `panel`.
    pub const fn new(spi: SPI, dc: DC, rst: RST, busy: BUSY, delay: DLY, panel: PanelSpec) -> Self {
        Self {
            spi,
            dc,
            rst,
            busy,
            delay,
            panel,
        }
    }

    /// Creates a new `SSD1680` driver preconfigured for Dalian Good Display
    /// `GDEY027T91` (2.7" `176×264`).
    pub const fn new_gdey027t91(spi: SPI, dc: DC, rst: RST, busy: BUSY, delay: DLY) -> Self {
        Self::new(spi, dc, rst, busy, delay, PanelSpec::GDEY027T91)
    }

    /// Returns the active [`PanelSpec`].
    pub const fn panel(&self) -> PanelSpec { self.panel }

    /// Destroys the driver and returns the owned peripheral handles.
    pub fn destroy(self) -> (SPI, DC, RST, BUSY, DLY) {
        (self.spi, self.dc, self.rst, self.busy, self.delay)
    }

    const fn validate_panel(&self) -> Result<(), Ssd1680Error> {
        if self.panel.bytes_per_row() > MAX_BYTES_PER_ROW {
            return Err(Ssd1680Error::UnsupportedPanelWidth {
                width: self.panel.width,
                max_width: (MAX_BYTES_PER_ROW * 8) as u16,
            });
        }
        Ok(())
    }

    const fn validate_len(&self, actual: usize, expected: usize) -> Result<(), Ssd1680Error> {
        if actual != expected {
            return Err(Ssd1680Error::InvalidBufferLength { actual, expected });
        }
        Ok(())
    }
}

#[cfg(not(feature = "async"))]
impl<SPI, DC, RST, BUSY, DLY> Ssd1680<SPI, DC, RST, BUSY, DLY>
where
    SPI: SpiDevice,
    DC: OutputPin,
    RST: OutputPin,
    BUSY: InputPin,
    DLY: DelayNs,
{
    fn set_dc(&mut self, high: bool) -> Result<(), Ssd1680Error> {
        let res = if high {
            self.dc.set_high()
        } else {
            self.dc.set_low()
        };
        res.map_err(|e| Ssd1680Error::GpioError(e.kind()))
    }

    fn set_rst(&mut self, high: bool) -> Result<(), Ssd1680Error> {
        let res = if high {
            self.rst.set_high()
        } else {
            self.rst.set_low()
        };
        res.map_err(|e| Ssd1680Error::GpioError(e.kind()))
    }

    fn write_cmd(&mut self, cmd: Command) -> Result<(), Ssd1680Error> {
        self.set_dc(false)?;
        self.spi
            .write(&[cmd as u8])
            .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))
    }

    fn write_data(&mut self, data: &[u8]) -> Result<(), Ssd1680Error> {
        self.set_dc(true)?;
        self.spi
            .write(data)
            .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))
    }

    fn write_cmd_data(&mut self, cmd: Command, data: &[u8]) -> Result<(), Ssd1680Error> {
        self.write_cmd(cmd)?;
        self.write_data(data)
    }

    fn wait_busy(&mut self) -> Result<(), Ssd1680Error> {
        let mut elapsed = 0u32;
        while self
            .busy
            .is_high()
            .map_err(|e| Ssd1680Error::GpioError(e.kind()))?
        {
            if elapsed >= BUSY_TIMEOUT_MS {
                return Err(Ssd1680Error::BusyTimeout);
            }
            self.delay.delay_ms(10);
            elapsed += 10;
        }
        Ok(())
    }

    fn reset_window(&mut self) -> Result<(), Ssd1680Error> {
        let x_end = (self.panel.bytes_per_row() - 1) as u8;
        let y_end = (self.panel.height - 1).to_le_bytes();
        self.write_cmd_data(Command::SetRamXRange, &[0x00, x_end])?;
        self.write_cmd_data(Command::SetRamYRange, &[0x00, 0x00, y_end[0], y_end[1]])?;
        self.write_cmd_data(Command::SetRamXCounter, &[0x00])?;
        self.write_cmd_data(Command::SetRamYCounter, &[0x00, 0x00])
    }

    fn trigger_full_refresh(&mut self) -> Result<(), Ssd1680Error> {
        self.write_cmd_data(
            Command::DisplayUpdateControl2,
            &[self.panel.full_update_ctrl2],
        )?;
        self.write_cmd(Command::MasterActivation)?;
        self.wait_busy()
    }

    /// Performs hardware reset and configures the `SSD1680` controller.
    pub fn init(&mut self) -> Result<(), Ssd1680Error> {
        self.validate_panel()?;
        self.set_rst(false)?;
        self.delay.delay_ms(10);
        self.set_rst(true)?;
        self.delay.delay_ms(10);
        self.wait_busy()?;

        self.write_cmd(Command::SoftReset)?;
        self.wait_busy()?;

        let y_end = (self.panel.height - 1).to_le_bytes();
        let ctrl1 = self.panel.display_update_ctrl1;
        self.write_cmd_data(Command::DriverOutputControl, &[y_end[0], y_end[1], 0x00])?;
        self.write_cmd_data(Command::DataEntryMode, &[self.panel.data_entry_mode])?;
        self.reset_window()?;
        self.write_cmd_data(
            Command::BorderWaveformControl,
            &[self.panel.border_waveform],
        )?;
        if let Some(bytes) = ctrl1 {
            self.write_cmd_data(Command::DisplayUpdateControl1, &bytes)?;
        }
        self.write_cmd_data(Command::TemperatureSensorControl, &[0x80])?;
        self.wait_busy()
    }

    /// Writes a native portrait framebuffer to RAM and performs a full refresh.
    pub fn display_frame(&mut self, buffer: &[u8]) -> Result<(), Ssd1680Error> {
        self.validate_len(buffer.len(), self.panel.buffer_len())?;
        self.reset_window()?;
        self.write_cmd_data(Command::WriteRamRed, buffer)?;
        self.reset_window()?;
        self.write_cmd_data(Command::WriteRamBw, buffer)?;
        self.trigger_full_refresh()
    }

    /// Performs a fast differential partial refresh (`~0.3-0.5 s`) from `prev`
    /// to `next`.
    pub fn display_frame_partial(&mut self, prev: &[u8], next: &[u8]) -> Result<(), Ssd1680Error> {
        self.validate_len(prev.len(), self.panel.buffer_len())?;
        self.validate_len(next.len(), self.panel.buffer_len())?;
        self.write_cmd_data(
            Command::BorderWaveformControl,
            &[self.panel.partial_border_waveform],
        )?;
        self.reset_window()?;
        self.write_cmd_data(Command::WriteRamRed, prev)?;
        self.reset_window()?;
        self.write_cmd_data(Command::WriteRamBw, next)?;
        self.write_cmd_data(
            Command::DisplayUpdateControl2,
            &[self.panel.partial_update_ctrl2],
        )?;
        self.write_cmd(Command::MasterActivation)?;
        self.wait_busy()
    }

    /// Streams a packed landscape framebuffer row-by-row (zero heap allocation)
    /// into native portrait RAM and performs a full refresh.
    pub fn display_landscape_frame(
        &mut self,
        landscape: &[u8],
        rotation: Rotation,
    ) -> Result<(), Ssd1680Error> {
        self.validate_panel()?;
        self.validate_len(landscape.len(), self.panel.landscape_buffer_len())?;

        let bpr = self.panel.bytes_per_row();
        let height = self.panel.height as usize;
        let mut row = [0xFFu8; MAX_BYTES_PER_ROW];

        for ram_cmd in [Command::WriteRamBw, Command::WriteRamRed] {
            self.reset_window()?;
            self.write_cmd(ram_cmd)?;
            self.set_dc(true)?;
            for ny in 0..height {
                pack_landscape_row(landscape, self.panel, ny, rotation, &mut row);
                self.spi
                    .write(&row[..bpr])
                    .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))?;
            }
        }
        self.trigger_full_refresh()
    }

    /// Fills the entire panel with `color` via a full refresh.
    pub fn clear(&mut self, color: Color) -> Result<(), Ssd1680Error> {
        let total = self.panel.buffer_len();
        let fill = [color as u8; CHUNK_LEN];
        for ram_cmd in [Command::WriteRamBw, Command::WriteRamRed] {
            self.reset_window()?;
            self.write_cmd(ram_cmd)?;
            self.set_dc(true)?;
            let mut remaining = total;
            while remaining > 0 {
                let n = remaining.min(CHUNK_LEN);
                self.spi
                    .write(&fill[..n])
                    .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))?;
                remaining -= n;
            }
        }
        self.trigger_full_refresh()
    }

    /// Puts the `SSD1680` controller into deep sleep (retains displayed image).
    pub fn sleep(&mut self) -> Result<(), Ssd1680Error> {
        self.write_cmd_data(Command::DeepSleepMode, &[0x01])
    }
}

#[cfg(feature = "async")]
impl<SPI, DC, RST, BUSY, DLY> Ssd1680<SPI, DC, RST, BUSY, DLY>
where
    SPI: SpiDevice,
    DC: OutputPin,
    RST: OutputPin,
    BUSY: Wait,
    DLY: DelayNs,
{
    fn set_dc(&mut self, high: bool) -> Result<(), Ssd1680Error> {
        let res = if high {
            self.dc.set_high()
        } else {
            self.dc.set_low()
        };
        res.map_err(|e| Ssd1680Error::GpioError(e.kind()))
    }

    fn set_rst(&mut self, high: bool) -> Result<(), Ssd1680Error> {
        let res = if high {
            self.rst.set_high()
        } else {
            self.rst.set_low()
        };
        res.map_err(|e| Ssd1680Error::GpioError(e.kind()))
    }

    async fn write_cmd(&mut self, cmd: Command) -> Result<(), Ssd1680Error> {
        self.set_dc(false)?;
        self.spi
            .write(&[cmd as u8])
            .await
            .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))
    }

    async fn write_data(&mut self, data: &[u8]) -> Result<(), Ssd1680Error> {
        self.set_dc(true)?;
        self.spi
            .write(data)
            .await
            .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))
    }

    async fn write_cmd_data(&mut self, cmd: Command, data: &[u8]) -> Result<(), Ssd1680Error> {
        self.write_cmd(cmd).await?;
        self.write_data(data).await
    }

    async fn wait_busy(&mut self) -> Result<(), Ssd1680Error> {
        self.busy
            .wait_for_low()
            .await
            .map_err(|e| Ssd1680Error::GpioError(e.kind()))
    }

    async fn reset_window(&mut self) -> Result<(), Ssd1680Error> {
        let x_end = (self.panel.bytes_per_row() - 1) as u8;
        let y_end = (self.panel.height - 1).to_le_bytes();
        self.write_cmd_data(Command::SetRamXRange, &[0x00, x_end])
            .await?;
        self.write_cmd_data(Command::SetRamYRange, &[0x00, 0x00, y_end[0], y_end[1]])
            .await?;
        self.write_cmd_data(Command::SetRamXCounter, &[0x00])
            .await?;
        self.write_cmd_data(Command::SetRamYCounter, &[0x00, 0x00])
            .await
    }

    async fn trigger_full_refresh(&mut self) -> Result<(), Ssd1680Error> {
        self.write_cmd_data(
            Command::DisplayUpdateControl2,
            &[self.panel.full_update_ctrl2],
        )
        .await?;
        self.write_cmd(Command::MasterActivation).await?;
        self.wait_busy().await
    }

    /// Performs hardware reset and configures the `SSD1680` controller.
    pub async fn init(&mut self) -> Result<(), Ssd1680Error> {
        self.validate_panel()?;
        self.set_rst(false)?;
        self.delay.delay_ms(10).await;
        self.set_rst(true)?;
        self.delay.delay_ms(10).await;
        self.wait_busy().await?;

        self.write_cmd(Command::SoftReset).await?;
        self.wait_busy().await?;

        let y_end = (self.panel.height - 1).to_le_bytes();
        let ctrl1 = self.panel.display_update_ctrl1;
        self.write_cmd_data(Command::DriverOutputControl, &[y_end[0], y_end[1], 0x00])
            .await?;
        self.write_cmd_data(Command::DataEntryMode, &[self.panel.data_entry_mode])
            .await?;
        self.reset_window().await?;
        self.write_cmd_data(
            Command::BorderWaveformControl,
            &[self.panel.border_waveform],
        )
        .await?;
        if let Some(bytes) = ctrl1 {
            self.write_cmd_data(Command::DisplayUpdateControl1, &bytes)
                .await?;
        }
        self.write_cmd_data(Command::TemperatureSensorControl, &[0x80])
            .await?;
        self.wait_busy().await
    }

    /// Writes a native portrait framebuffer to RAM and performs a full refresh.
    pub async fn display_frame(&mut self, buffer: &[u8]) -> Result<(), Ssd1680Error> {
        self.validate_len(buffer.len(), self.panel.buffer_len())?;
        self.reset_window().await?;
        self.write_cmd_data(Command::WriteRamRed, buffer).await?;
        self.reset_window().await?;
        self.write_cmd_data(Command::WriteRamBw, buffer).await?;
        self.trigger_full_refresh().await
    }

    /// Performs a fast differential partial refresh (`~0.3-0.5 s`) from `prev`
    /// to `next`.
    pub async fn display_frame_partial(
        &mut self,
        prev: &[u8],
        next: &[u8],
    ) -> Result<(), Ssd1680Error> {
        self.validate_len(prev.len(), self.panel.buffer_len())?;
        self.validate_len(next.len(), self.panel.buffer_len())?;
        self.write_cmd_data(
            Command::BorderWaveformControl,
            &[self.panel.partial_border_waveform],
        )
        .await?;
        self.reset_window().await?;
        self.write_cmd_data(Command::WriteRamRed, prev).await?;
        self.reset_window().await?;
        self.write_cmd_data(Command::WriteRamBw, next).await?;
        self.write_cmd_data(
            Command::DisplayUpdateControl2,
            &[self.panel.partial_update_ctrl2],
        )
        .await?;
        self.write_cmd(Command::MasterActivation).await?;
        self.wait_busy().await
    }

    /// Streams a packed landscape framebuffer row-by-row (zero heap allocation)
    /// into native portrait RAM and performs a full refresh.
    pub async fn display_landscape_frame(
        &mut self,
        landscape: &[u8],
        rotation: Rotation,
    ) -> Result<(), Ssd1680Error> {
        self.validate_panel()?;
        self.validate_len(landscape.len(), self.panel.landscape_buffer_len())?;

        let bpr = self.panel.bytes_per_row();
        let height = self.panel.height as usize;
        let mut row = [0xFFu8; MAX_BYTES_PER_ROW];

        for ram_cmd in [Command::WriteRamBw, Command::WriteRamRed] {
            self.reset_window().await?;
            self.write_cmd(ram_cmd).await?;
            self.set_dc(true)?;
            for ny in 0..height {
                pack_landscape_row(landscape, self.panel, ny, rotation, &mut row);
                self.spi
                    .write(&row[..bpr])
                    .await
                    .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))?;
            }
        }
        self.trigger_full_refresh().await
    }

    /// Fills the entire panel with `color` via a full refresh.
    pub async fn clear(&mut self, color: Color) -> Result<(), Ssd1680Error> {
        let total = self.panel.buffer_len();
        let fill = [color as u8; CHUNK_LEN];
        for ram_cmd in [Command::WriteRamBw, Command::WriteRamRed] {
            self.reset_window().await?;
            self.write_cmd(ram_cmd).await?;
            self.set_dc(true)?;
            let mut remaining = total;
            while remaining > 0 {
                let n = remaining.min(CHUNK_LEN);
                self.spi
                    .write(&fill[..n])
                    .await
                    .map_err(|e| Ssd1680Error::SpiWriteError(e.kind()))?;
                remaining -= n;
            }
        }
        self.trigger_full_refresh().await
    }

    /// Puts the `SSD1680` controller into deep sleep (retains displayed image).
    pub async fn sleep(&mut self) -> Result<(), Ssd1680Error> {
        self.write_cmd_data(Command::DeepSleepMode, &[0x01]).await
    }
}

#[cfg(test)]
mod tests {
    extern crate std;

    use std::cell::RefCell;
    use std::rc::Rc;
    use std::vec::Vec;

    use embedded_hal::digital::{
        Error as DigitalError, ErrorKind as DigitalErrorKind, ErrorType as DigitalErrorType,
        OutputPin,
    };
    use embedded_hal::spi::{
        Error as SpiError, ErrorKind as SpiErrorKind, ErrorType as SpiErrorType, Operation,
    };

    use super::*;
    use crate::primitives::GDEY027T91_BUFFER_LEN;

    #[derive(Debug, Clone, Copy, Eq, PartialEq)]
    struct MockSpiErr(SpiErrorKind);
    impl SpiError for MockSpiErr {
        fn kind(&self) -> SpiErrorKind { self.0 }
    }

    #[derive(Debug, Clone, Copy, Eq, PartialEq)]
    struct MockPinErr(DigitalErrorKind);
    impl DigitalError for MockPinErr {
        fn kind(&self) -> DigitalErrorKind { self.0 }
    }

    #[derive(Default)]
    struct SharedLog {
        dc_high: bool,
        cmds: Vec<u8>,
        data_bytes: usize,
        rst_transitions: Vec<bool>,
    }

    #[derive(Clone)]
    struct MockSpi(Rc<RefCell<SharedLog>>);
    impl SpiErrorType for MockSpi {
        type Error = MockSpiErr;
    }

    #[cfg(not(feature = "async"))]
    impl embedded_hal::spi::SpiDevice for MockSpi {
        fn transaction(&mut self, ops: &mut [Operation<'_, u8>]) -> Result<(), Self::Error> {
            let mut log = self.0.borrow_mut();
            for op in ops {
                if let Operation::Write(bytes) = op {
                    if log.dc_high {
                        log.data_bytes += bytes.len();
                    } else {
                        log.cmds.extend_from_slice(bytes);
                    }
                }
            }
            Ok(())
        }
    }

    #[cfg(feature = "async")]
    impl embedded_hal_async::spi::SpiDevice for MockSpi {
        async fn transaction(&mut self, ops: &mut [Operation<'_, u8>]) -> Result<(), Self::Error> {
            let mut log = self.0.borrow_mut();
            for op in ops {
                if let Operation::Write(bytes) = op {
                    if log.dc_high {
                        log.data_bytes += bytes.len();
                    } else {
                        log.cmds.extend_from_slice(bytes);
                    }
                }
            }
            Ok(())
        }
    }

    struct MockDc(Rc<RefCell<SharedLog>>);
    impl DigitalErrorType for MockDc {
        type Error = MockPinErr;
    }
    impl OutputPin for MockDc {
        fn set_low(&mut self) -> Result<(), Self::Error> {
            self.0.borrow_mut().dc_high = false;
            Ok(())
        }
        fn set_high(&mut self) -> Result<(), Self::Error> {
            self.0.borrow_mut().dc_high = true;
            Ok(())
        }
    }

    struct MockRst(Rc<RefCell<SharedLog>>);
    impl DigitalErrorType for MockRst {
        type Error = MockPinErr;
    }
    impl OutputPin for MockRst {
        fn set_low(&mut self) -> Result<(), Self::Error> {
            self.0.borrow_mut().rst_transitions.push(false);
            Ok(())
        }
        fn set_high(&mut self) -> Result<(), Self::Error> {
            self.0.borrow_mut().rst_transitions.push(true);
            Ok(())
        }
    }

    struct MockBusy(bool);
    impl DigitalErrorType for MockBusy {
        type Error = MockPinErr;
    }
    #[cfg(not(feature = "async"))]
    impl embedded_hal::digital::InputPin for MockBusy {
        fn is_high(&mut self) -> Result<bool, Self::Error> { Ok(self.0) }
        fn is_low(&mut self) -> Result<bool, Self::Error> { Ok(!self.0) }
    }
    #[cfg(feature = "async")]
    impl embedded_hal_async::digital::Wait for MockBusy {
        async fn wait_for_high(&mut self) -> Result<(), Self::Error> { Ok(()) }
        async fn wait_for_low(&mut self) -> Result<(), Self::Error> { Ok(()) }
        async fn wait_for_rising_edge(&mut self) -> Result<(), Self::Error> { Ok(()) }
        async fn wait_for_falling_edge(&mut self) -> Result<(), Self::Error> { Ok(()) }
        async fn wait_for_any_edge(&mut self) -> Result<(), Self::Error> { Ok(()) }
    }

    struct MockDelay;
    #[cfg(not(feature = "async"))]
    impl embedded_hal::delay::DelayNs for MockDelay {
        fn delay_ns(&mut self, _ns: u32) {}
    }
    #[cfg(feature = "async")]
    impl embedded_hal_async::delay::DelayNs for MockDelay {
        async fn delay_ns(&mut self, _ns: u32) {}
    }

    #[test]
    fn pack_landscape_row_rotates_top_left_pixel_correctly() {
        let panel = PanelSpec::GDEY027T91;
        let mut landscape = [0xFFu8; GDEY027T91_BUFFER_LEN];
        landscape[0] = 0x7F; // (lx=0, ly=0) black
        let mut row = [0xFFu8; MAX_BYTES_PER_ROW];

        // FPC right: (lx=0, ly=0) -> (nx=175, ny=0) => byte 21 bit 0.
        pack_landscape_row(&landscape, panel, 0, Rotation::LandscapeFpcRight, &mut row);
        assert_eq!(row[panel.bytes_per_row() - 1], 0xFE);

        // FPC left: (lx=0, ly=0) -> (nx=0, ny=263) => byte 0 bit 7.
        pack_landscape_row(
            &landscape,
            panel,
            panel.height as usize - 1,
            Rotation::LandscapeFpcLeft,
            &mut row,
        );
        assert_eq!(row[0], 0x7F);
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn sync_init_display_landscape_and_sleep() {
        let log = Rc::new(RefCell::new(SharedLog::default()));
        let mut epd = Ssd1680::new_gdey027t91(
            MockSpi(log.clone()),
            MockDc(log.clone()),
            MockRst(log.clone()),
            MockBusy(false),
            MockDelay,
        );

        assert_eq!(epd.panel(), PanelSpec::GDEY027T91);
        epd.init().unwrap();
        assert_eq!(
            epd.display_frame(&[0xFF; 10]),
            Err(Ssd1680Error::InvalidBufferLength {
                actual: 10,
                expected: GDEY027T91_BUFFER_LEN,
            })
        );
        epd.display_landscape_frame(&[0xFF; GDEY027T91_BUFFER_LEN], Rotation::LandscapeFpcRight)
            .unwrap();
        epd.clear(Color::White).unwrap();
        epd.sleep().unwrap();

        let state = log.borrow();
        assert_eq!(state.rst_transitions, std::vec![false, true]);
        assert!(state.cmds.contains(&(Command::SoftReset as u8)));
        assert!(state.cmds.contains(&(Command::WriteRamBw as u8)));
        assert!(state.cmds.contains(&(Command::MasterActivation as u8)));
        assert!(state.cmds.contains(&(Command::DeepSleepMode as u8)));
        assert!(state.data_bytes >= GDEY027T91_BUFFER_LEN * 4);
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn sync_partial_refresh_sequence() {
        let log = Rc::new(RefCell::new(SharedLog::default()));
        let mut epd = Ssd1680::new_gdey027t91(
            MockSpi(log.clone()),
            MockDc(log.clone()),
            MockRst(log.clone()),
            MockBusy(false),
            MockDelay,
        );

        let prev = [0xFFu8; GDEY027T91_BUFFER_LEN];
        let next = [0x00u8; GDEY027T91_BUFFER_LEN];
        epd.display_frame_partial(&prev, &next).unwrap();

        let state = log.borrow();
        assert!(state.cmds.contains(&(Command::BorderWaveformControl as u8)));
        assert!(state.cmds.contains(&(Command::WriteRamRed as u8)));
        assert!(state.cmds.contains(&(Command::WriteRamBw as u8)));
        assert!(state.cmds.contains(&(Command::DisplayUpdateControl2 as u8)));
        assert!(state.cmds.contains(&(Command::MasterActivation as u8)));
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn sync_busy_timeout_returns_error() {
        let log = Rc::new(RefCell::new(SharedLog::default()));
        let mut epd = Ssd1680::new_gdey027t91(
            MockSpi(log.clone()),
            MockDc(log.clone()),
            MockRst(log.clone()),
            MockBusy(true),
            MockDelay,
        );
        assert_eq!(epd.init(), Err(Ssd1680Error::BusyTimeout));
    }

    #[cfg(feature = "async")]
    #[test]
    fn async_init_and_clear_sequence() {
        use core::pin::pin;
        use core::task::{Context, Poll, RawWaker, RawWakerVTable, Waker};

        const VTABLE: RawWakerVTable = RawWakerVTable::new(
            |_| RawWaker::new(core::ptr::null(), &VTABLE),
            |_| {},
            |_| {},
            |_| {},
        );
        let waker = unsafe { Waker::from_raw(RawWaker::new(core::ptr::null(), &VTABLE)) };
        let mut cx = Context::from_waker(&waker);
        let log = Rc::new(RefCell::new(SharedLog::default()));
        let mut epd = Ssd1680::new_gdey027t91(
            MockSpi(log.clone()),
            MockDc(log.clone()),
            MockRst(log.clone()),
            MockBusy(false),
            MockDelay,
        );

        let fut = async {
            epd.init().await.unwrap();
            epd.clear(Color::Black).await.unwrap();
            epd.sleep().await.unwrap();
        };
        let mut fut = pin!(fut);
        assert!(matches!(fut.as_mut().poll(&mut cx), Poll::Ready(())));
        assert!(
            log.borrow()
                .cmds
                .contains(&(Command::MasterActivation as u8))
        );
    }
}
