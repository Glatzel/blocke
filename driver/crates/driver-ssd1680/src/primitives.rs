/// Maximum supported native row stride in bytes (`512 px / 8`).
pub const MAX_BYTES_PER_ROW: usize = 64;
/// Maximum `BUSY` polling duration in milliseconds.
#[cfg(not(feature = "async"))]
pub const BUSY_TIMEOUT_MS: u32 = 10_000;

/// Convenience constants for the Dalian Good Display `GDEY027T91` panel.
pub const GDEY027T91_WIDTH: usize = 176;
pub const GDEY027T91_HEIGHT: usize = 264;
pub const GDEY027T91_BUFFER_LEN: usize = (GDEY027T91_WIDTH / 8) * GDEY027T91_HEIGHT;

/// `SSD1680` command opcodes.
#[repr(u8)]
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum Command {
    DriverOutputControl = 0x01,
    DeepSleepMode = 0x10,
    DataEntryMode = 0x11,
    SoftReset = 0x12,
    TemperatureSensorControl = 0x18,
    MasterActivation = 0x20,
    DisplayUpdateControl1 = 0x21,
    DisplayUpdateControl2 = 0x22,
    WriteRamBw = 0x24,
    WriteRamRed = 0x26,
    BorderWaveformControl = 0x3C,
    SetRamXRange = 0x44,
    SetRamYRange = 0x45,
    SetRamXCounter = 0x4E,
    SetRamYCounter = 0x4F,
}

/// 1-bit panel color (`SSD1680` RAM uses `1` = white, `0` = black).
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum Color {
    /// White background (`0xFF` fill byte).
    White = 0xFF,
    /// Black ink (`0x00` fill byte).
    Black = 0x00,
}

/// Panel orientation when converting a row-major landscape buffer into native
/// `SSD1680` portrait RAM layout.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Clone, Copy, Eq, PartialEq, Default)]
pub enum Rotation {
    /// Landscape with the 24-pin FPC tail on the right edge (90° CCW).
    #[default]
    LandscapeFpcRight,
    /// Landscape with the 24-pin FPC tail on the left edge (90° CW).
    LandscapeFpcLeft,
}

/// Panel geometry and register configuration for an `SSD1680`-driven display.
#[cfg_attr(feature = "defmt", derive(defmt::Format))]
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct PanelSpec {
    /// Native portrait width in pixels (rounded up to a multiple of 8 for RAM
    /// addressing).
    pub width: u16,
    /// Native portrait height in pixels.
    pub height: u16,
    /// Value written to `BorderWaveformControl` (`0x3C`).
    pub border_waveform: u8,
    /// Optional values written to `DisplayUpdateControl1` (`0x21`). Leave
    /// `None` on full-width `176 px` panels like `GDEY027T91` (setting `0x80`
    /// shifts source output to `S8..S167` for narrower panels).
    pub display_update_ctrl1: Option<[u8; 2]>,
    /// Value written to `DataEntryMode` (`0x11`).
    pub data_entry_mode: u8,
    /// Value written to `DisplayUpdateControl2` (`0x22`) for a full refresh.
    pub full_update_ctrl2: u8,
    /// Value written to `BorderWaveformControl` (`0x3C`) for a partial refresh.
    pub partial_border_waveform: u8,
    /// Value written to `DisplayUpdateControl2` (`0x22`) for a partial refresh.
    pub partial_update_ctrl2: u8,
}

impl PanelSpec {
    /// Dalian Good Display `GDEY027T91` (2.7" `176×264` B&W).
    pub const GDEY027T91: Self = Self {
        width: GDEY027T91_WIDTH as u16,
        height: GDEY027T91_HEIGHT as u16,
        border_waveform: 0x05,
        display_update_ctrl1: None,
        data_entry_mode: 0x03,
        full_update_ctrl2: 0xF7,
        partial_border_waveform: 0x80,
        partial_update_ctrl2: 0xFF,
    };

    /// Bytes per native portrait RAM row (`ceil(width / 8)`).
    pub const fn bytes_per_row(self) -> usize { (self.width as usize).div_ceil(8) }

    /// Total native 1-bit framebuffer size in bytes.
    pub const fn buffer_len(self) -> usize { self.bytes_per_row() * (self.height as usize) }

    /// Bytes per landscape RAM row (`ceil(height / 8)`).
    pub const fn landscape_bytes_per_row(self) -> usize { (self.height as usize).div_ceil(8) }

    /// Total landscape 1-bit framebuffer size in bytes.
    pub const fn landscape_buffer_len(self) -> usize {
        self.landscape_bytes_per_row() * (self.width as usize)
    }
}

/// Rotates a packed landscape framebuffer into a full native `SSD1680` portrait
/// buffer `dst` (single-CS bulk write friendly, zero heap allocation).
pub fn pack_landscape_frame_into(
    landscape: &[u8],
    panel: PanelSpec,
    rotation: Rotation,
    dst: &mut [u8],
) {
    let bpr = panel.bytes_per_row();
    let height = panel.height as usize;
    for ny in 0..height {
        let row_start = ny * bpr;
        pack_landscape_row(
            landscape,
            panel,
            ny,
            rotation,
            &mut dst[row_start..row_start + bpr],
        );
    }
}

/// Packs one native portrait row (`ny`) rotated from a packed landscape buffer
/// (MSB-first, `1` = white, `0` = black) into `dst[..panel.bytes_per_row()]`.
pub fn pack_landscape_row(
    landscape: &[u8],
    panel: PanelSpec,
    ny: usize,
    rotation: Rotation,
    dst: &mut [u8],
) {
    let w = panel.width as usize;
    let h = panel.height as usize;
    let bpr = panel.bytes_per_row();
    let src_bpr = panel.landscape_bytes_per_row();

    dst[..bpr].fill(0xFF);
    for nx in 0..w {
        let (lx, ly) = match rotation {
            Rotation::LandscapeFpcRight => (ny, w - 1 - nx),
            Rotation::LandscapeFpcLeft => (h - 1 - ny, nx),
        };
        let src_byte = landscape[ly * src_bpr + (lx / 8)];
        let is_white = (src_byte >> (7 - (lx % 8))) & 1 != 0;
        if !is_white {
            dst[nx / 8] &= !(1u8 << (7 - (nx % 8)));
        }
    }
}
