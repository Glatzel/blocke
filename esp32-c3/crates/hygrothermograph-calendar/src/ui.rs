//! Dynamic 1-bit `264×176` UI renderer for all 4 screens (`Home`, `Calendar`,
//! `Forecast`, `Wifi`) using compiled BDF bitmap fonts and dynamic QR codes.

use core::fmt::Write as _;

use driver_ssd1680::GDEY027T91_BUFFER_LEN;

use crate::calendar::{
    DateTime, days_in_month, lunar_day_name, lunar_month_name, next_solar_term, solar_term_on,
    stem_branch_year, to_lunar, weekday_name, weekday_of,
};
use crate::config::{SOFTAP_PASSWORD, SOFTAP_SSID};
use crate::qr::{QR_SIZE, encode_v3_m};

include!(concat!(env!("OUT_DIR"), "/fonts_gen.rs"));

pub const FIRMWARE_BUILD_ID: u32 = BUILD_ID;

const WIDTH: i32 = 264;
const HEIGHT: i32 = 176;
const BPR: usize = (WIDTH / 8) as usize;

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum Screen {
    Home,
    Calendar,
    Forecast,
    Wifi,
}

impl Screen {
    pub const fn name(self) -> &'static str {
        match self {
            Self::Home => "Home",
            Self::Calendar => "Calendar",
            Self::Forecast => "Forecast",
            Self::Wifi => "Wifi",
        }
    }
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum WeatherKind {
    Sun,
    Cloudy,
    Overcast,
    Rain,
    Snow,
    Fog,
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct DayForecast {
    pub wmo_code: u8,
    pub high_c: i8,
    pub low_c: i8,
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct PrecipAlert {
    /// Hours from now until precipitation starts (`0` = currently
    /// raining/snowing).
    pub hours_ahead: u8,
    pub wmo_code: u8,
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct WeatherData {
    pub current_wmo: u8,
    pub precip_alert: Option<PrecipAlert>,
    pub days: [DayForecast; 4],
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum WifiStatus {
    Waiting,
    Connecting,
    Connected,
    ConnectFailed,
}

impl WifiStatus {
    pub const fn label(self) -> &'static str {
        match self {
            Self::Waiting => "等待手机配网",
            Self::Connecting => "正在连接热点",
            Self::Connected => "连接成功",
            Self::ConnectFailed => "失败请重试",
        }
    }
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct SensorReading {
    /// Temperature in 0.1 °C units (e.g. `215` = `21.5 °C`).
    pub temp_tenths: Option<i16>,
    /// Relative humidity in whole percent (`0..=100`).
    pub rh_pct: Option<u8>,
    /// Battery bar count (`0..=3`).
    pub battery_level: u8,
}

pub struct RenderContext<'a> {
    pub reading: SensorReading,
    pub now: Option<DateTime>,
    pub weather: Option<&'a WeatherData>,
    pub city: &'a str,
    pub wifi_status: WifiStatus,
    pub vbat_mv: u32,
    pub last_net_err: &'a str,
}

struct Font {
    glyphs: &'static [GlyphEntry],
    bitmap: &'static [u8],
}

const FONT_12: Font = Font {
    glyphs: FONT12_GLYPHS,
    bitmap: FONT12_BITMAP,
};
const FONT_16: Font = Font {
    glyphs: FONT16_GLYPHS,
    bitmap: FONT16_BITMAP,
};

impl Font {
    fn get(&self, ch: char) -> Option<GlyphEntry> {
        let code = ch as u32;
        self.glyphs
            .binary_search_by_key(&code, |g| g.code)
            .ok()
            .map(|idx| self.glyphs[idx])
    }
}

pub fn wmo_kind(code: u8) -> WeatherKind {
    match code {
        0 => WeatherKind::Sun,
        1 | 2 => WeatherKind::Cloudy,
        3 => WeatherKind::Overcast,
        45 | 48 => WeatherKind::Fog,
        51..=67 | 80..=82 | 95..=99 => WeatherKind::Rain,
        71..=77 | 85 | 86 => WeatherKind::Snow,
        _ => WeatherKind::Cloudy,
    }
}

pub fn wmo_short_label(code: u8) -> &'static str {
    match code {
        0 => "晴",
        1 => "少云",
        2 => "多云",
        3 => "阴",
        45 => "雾",
        48 => "冻雾",
        51..=55 => "毛毛雨",
        56 | 57 | 66 | 67 => "冻雨",
        61 => "小雨",
        63 => "中雨",
        65 => "大雨",
        71 => "小雪",
        73 => "中雪",
        75 | 77 => "大雪",
        80..=82 => "阵雨",
        85 | 86 => "阵雪",
        95..=99 => "雷阵雨",
        _ => "多云",
    }
}

struct StackStr<const N: usize> {
    buf: [u8; N],
    len: usize,
}

impl<const N: usize> StackStr<N> {
    const fn new() -> Self {
        Self {
            buf: [0u8; N],
            len: 0,
        }
    }

    fn as_str(&self) -> &str { core::str::from_utf8(&self.buf[..self.len]).unwrap_or("") }
}

impl<const N: usize> core::fmt::Write for StackStr<N> {
    fn write_str(&mut self, s: &str) -> core::fmt::Result {
        let bytes = s.as_bytes();
        let avail = N.saturating_sub(self.len);
        let mut n = bytes.len().min(avail);
        while n > 0 && core::str::from_utf8(&bytes[..n]).is_err() {
            n -= 1;
        }
        self.buf[self.len..self.len + n].copy_from_slice(&bytes[..n]);
        self.len += n;
        Ok(())
    }
}

const DROPLET_LARGE: [&str; 18] = [
    "       ##       ",
    "      ####      ",
    "     ##..##     ",
    "     #....#     ",
    "    ##....##    ",
    "   ##......##   ",
    "   #........#   ",
    "  ##........##  ",
    "  #..........#  ",
    " ##..........## ",
    " #...#........# ",
    " #..##........# ",
    " #..##........# ",
    " ##..##......## ",
    " ##...###....## ",
    "  ##........##  ",
    "   ###....###   ",
    "     ######     ",
];

const DROPLET_SMALL: [&str; 11] = [
    "    #    ",
    "   ###   ",
    "  ##.##  ",
    " ##...## ",
    " #.....# ",
    "##.....##",
    "#..#....#",
    "#..#....#",
    "##.#...##",
    " ###.### ",
    "   ###   ",
];

const THERMO_SMALL: [&str; 14] = [
    "  ###  ", " #...# ", " #...# ", " #.#.# ", " #.#.# ", " #.#.# ", " #.#.# ", "##.#.##",
    "#..#..#", "#.###.#", "#.###.#", "#..#..#", " ## ## ", "  ###  ",
];

const UMBRELLA_SMALL: [&str; 10] = [
    "     #     ",
    "   #####   ",
    " ######### ",
    "###########",
    "###########",
    "     #     ",
    "     #     ",
    "     #     ",
    "   # #     ",
    "    #      ",
];

const CLOUD_MED: [&str; 12] = [
    "          ######            ",
    "        ##......##          ",
    "       #..........#         ",
    "      #............#        ",
    "   ####............###      ",
    "  #...................##    ",
    " #......................#   ",
    " #......................#   ",
    "#........................#  ",
    "#........................#  ",
    " #......................#   ",
    "  ######################    ",
];

struct Canvas<'a>(&'a mut [u8; GDEY027T91_BUFFER_LEN]);

impl Canvas<'_> {
    fn clear_white(&mut self) { self.0.fill(0xFF); }

    fn set(&mut self, x: i32, y: i32, black: bool) {
        if !(0..WIDTH).contains(&x) || !(0..HEIGHT).contains(&y) {
            return;
        }
        let idx = (y as usize) * BPR + ((x as usize) >> 3);
        let mask = 1u8 << (7 - (x & 7));
        if black {
            self.0[idx] &= !mask;
        } else {
            self.0[idx] |= mask;
        }
    }

    fn rect(&mut self, x: i32, y: i32, w: i32, h: i32, black: bool) {
        for dy in 0..h {
            for dx in 0..w {
                self.set(x + dx, y + dy, black);
            }
        }
    }

    fn round_rect(&mut self, x: i32, y: i32, w: i32, h: i32, r: i32, black: bool) {
        for dy in 0..h {
            for dx in 0..w {
                let mut inside = true;
                if r == 1 {
                    if (dx == 0 || dx == w - 1) && (dy == 0 || dy == h - 1) {
                        inside = false;
                    }
                } else if r == 2 {
                    let cx = if dx < 2 {
                        1 - dx
                    } else if dx >= w - 2 {
                        dx - (w - 2)
                    } else {
                        -1
                    };
                    let cy = if dy < 2 {
                        1 - dy
                    } else if dy >= h - 2 {
                        dy - (h - 2)
                    } else {
                        -1
                    };
                    if cx >= 0 && cy >= 0 && cx + cy >= 2 {
                        inside = false;
                    }
                } else if r >= 3 {
                    let cx2 = if dx < r {
                        2 * r - 1 - 2 * dx
                    } else if dx >= w - r {
                        2 * dx - 2 * (w - r) + 1
                    } else {
                        0
                    };
                    let cy2 = if dy < r {
                        2 * r - 1 - 2 * dy
                    } else if dy >= h - r {
                        2 * dy - 2 * (h - r) + 1
                    } else {
                        0
                    };
                    if cx2 * cx2 + cy2 * cy2 > 4 * r * r {
                        inside = false;
                    }
                }
                if inside {
                    self.set(x + dx, y + dy, black);
                }
            }
        }
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Direct port of generate_ui.py helper signature"
    )]
    fn round_rect_stroke(&mut self, x: i32, y: i32, w: i32, h: i32, r: i32, t: i32, black: bool) {
        self.round_rect(x, y, w, h, r, black);
        self.round_rect(x + t, y + t, w - 2 * t, h - 2 * t, (r - t).max(0), !black);
    }

    fn circle_fill_scaled(&mut self, cx: i32, cy: i32, r_tenths: i32, black: bool) {
        let r2 = r_tenths * r_tenths + 20;
        let lim = (r_tenths + 9) / 10;
        for dy in -lim..=lim {
            for dx in -lim..=lim {
                if (dx * 10) * (dx * 10) + (dy * 10) * (dy * 10) <= r2 {
                    self.set(cx + dx, cy + dy, black);
                }
            }
        }
    }

    fn circle_stroke_scaled(
        &mut self,
        cx: i32,
        cy: i32,
        r_tenths: i32,
        t_tenths: i32,
        black: bool,
    ) {
        let r_out = r_tenths + 2;
        let r_in = (r_tenths - t_tenths).max(0);
        let r_out2 = r_out * r_out;
        let r_in2 = r_in * r_in;
        let lim = (r_tenths + 19) / 10;
        for dy in -lim..=lim {
            for dx in -lim..=lim {
                let d2 = (dx * 10) * (dx * 10) + (dy * 10) * (dy * 10);
                if d2 > r_in2 && d2 <= r_out2 {
                    self.set(cx + dx, cy + dy, black);
                }
            }
        }
    }

    fn line(&mut self, x0: i32, y0: i32, x1: i32, y1: i32, black: bool, thick: i32) {
        let mut px0 = x0;
        let mut py0 = y0;
        let dx = (x1 - x0).abs();
        let sx = if x0 < x1 { 1 } else { -1 };
        let dy = -(y1 - y0).abs();
        let sy = if y0 < y1 { 1 } else { -1 };
        let mut err = dx + dy;
        let off = thick / 2;
        loop {
            if thick <= 1 {
                self.set(px0, py0, black);
            } else {
                self.rect(px0 - off, py0 - off, thick, thick, black);
            }
            if px0 == x1 && py0 == y1 {
                break;
            }
            let e2 = 2 * err;
            if e2 >= dy {
                err += dy;
                px0 += sx;
            }
            if e2 <= dx {
                err += dx;
                py0 += sy;
            }
        }
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Direct port of generate_ui.py helper signature"
    )]
    fn dashed_h_line(&mut self, x0: i32, x1: i32, y: i32, on_len: i32, off_len: i32, t: i32) {
        let period = on_len + off_len;
        for x in x0..=x1 {
            if (x - x0) % period < on_len {
                self.rect(x, y, 1, t, true);
            }
        }
    }

    fn dashed_v_line(&mut self, x: i32, y0: i32, y1: i32, on_len: i32, off_len: i32, t: i32) {
        let period = on_len + off_len;
        for y in y0..=y1 {
            if (y - y0) % period < on_len {
                self.rect(x, y, t, 1, true);
            }
        }
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Direct port of generate_ui.py helper signature"
    )]
    fn dashed_line(
        &mut self,
        x0: i32,
        y0: i32,
        x1: i32,
        y1: i32,
        on_len: i32,
        off_len: i32,
        thick: i32,
    ) {
        let dx = x1 - x0;
        let dy = y1 - y0;
        let steps = dx.abs().max(dy.abs()).max(1);
        let period = on_len + off_len;
        let off = thick / 2;
        for i in 0..=steps {
            if i % period < on_len {
                let px = x0 + (dx * i) / steps;
                let py = y0 + (dy * i) / steps;
                self.rect(px - off, py - off, thick, thick, true);
            }
        }
    }

    fn sprite(&mut self, x: i32, y: i32, rows: &[&str], fg_black: bool) {
        for (r, row) in rows.iter().enumerate() {
            for (c, ch) in row.bytes().enumerate() {
                match ch {
                    b'#' => self.set(x + c as i32, y + r as i32, fg_black),
                    b'.' => self.set(x + c as i32, y + r as i32, !fg_black),
                    _ => {}
                }
            }
        }
    }

    fn measure(&self, font: &Font, s: &str, bold: bool) -> i32 {
        let mut w = 0i32;
        for ch in s.chars() {
            if let Some(g) = font.get(ch) {
                w += i32::from(g.dwx);
            } else {
                w += 8;
            }
        }
        if bold { w + 1 } else { w }
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Direct port of generate_ui.py text helper signature"
    )]
    fn text(
        &mut self,
        font: &Font,
        s: &str,
        x: i32,
        baseline_y: i32,
        black: bool,
        align: u8, // 0=left, 1=center, 2=right
        bold: bool,
    ) {
        let total_w = self.measure(font, s, bold);
        let mut cx = match align {
            1 => x - total_w / 2,
            2 => x - total_w,
            _ => x,
        };
        for ch in s.chars() {
            let Some(g) = font.get(ch) else {
                cx += 8;
                continue;
            };
            let row_bytes = (g.bbw as usize).div_ceil(8);
            let base = g.bitmap_off as usize;
            for r in 0..(g.bbh as usize) {
                let py = baseline_y - (i32::from(g.bby) + i32::from(g.bbh) - 1 - r as i32);
                for c in 0..(g.bbw as usize) {
                    let b = font.bitmap[base + r * row_bytes + (c >> 3)];
                    if (b >> (7 - (c & 7))) & 1 != 0 {
                        let px = cx + i32::from(g.bbx) + c as i32;
                        self.set(px, py, black);
                        if bold {
                            self.set(px + 1, py, black);
                        }
                    }
                }
            }
            cx += i32::from(g.dwx);
        }
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Direct port of generate_ui.py helper signature"
    )]
    fn solid_digit(
        &mut self,
        ch: u8,
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        t: i32,
        chamfer: i32,
        black: bool,
    ) {
        let mid_y = (h - t + 1) / 2;
        let bar = |cv: &mut Self, bx: i32, by: i32, bw: i32, bh: i32| {
            cv.rect(x + bx, y + by, bw, bh, black);
        };
        match ch {
            b'0' => {
                bar(self, 0, 0, w, t);
                bar(self, 0, h - t, w, t);
                bar(self, 0, 0, t, h);
                bar(self, w - t, 0, t, h);
            }
            b'1' => bar(self, w - t, 0, t, h),
            b'2' => {
                bar(self, 0, 0, w, t);
                bar(self, w - t, 0, t, mid_y + t);
                bar(self, 0, mid_y, w, t);
                bar(self, 0, mid_y, t, h - mid_y);
                bar(self, 0, h - t, w, t);
            }
            b'3' => {
                let ind = (t * 4 + 5) / 10;
                bar(self, 0, 0, w, t);
                bar(self, w - t, 0, t, h);
                bar(self, ind, mid_y, w - ind, t);
                bar(self, 0, h - t, w, t);
            }
            b'4' => {
                bar(self, 0, 0, t, mid_y + t);
                bar(self, 0, mid_y, w, t);
                bar(self, w - t, 0, t, h);
            }
            b'5' => {
                bar(self, 0, 0, w, t);
                bar(self, 0, 0, t, mid_y + t);
                bar(self, 0, mid_y, w, t);
                bar(self, w - t, mid_y, t, h - mid_y);
                bar(self, 0, h - t, w, t);
            }
            b'6' => {
                bar(self, 0, 0, w, t);
                bar(self, 0, 0, t, h);
                bar(self, 0, mid_y, w, t);
                bar(self, w - t, mid_y, t, h - mid_y);
                bar(self, 0, h - t, w, t);
            }
            b'7' => {
                bar(self, 0, 0, w, t);
                bar(self, w - t, 0, t, h);
            }
            b'8' => {
                bar(self, 0, 0, w, t);
                bar(self, 0, mid_y, w, t);
                bar(self, 0, h - t, w, t);
                bar(self, 0, 0, t, h);
                bar(self, w - t, 0, t, h);
            }
            b'9' => {
                bar(self, 0, 0, w, t);
                bar(self, 0, 0, t, mid_y + t);
                bar(self, 0, mid_y, w, t);
                bar(self, w - t, 0, t, h);
                bar(self, 0, h - t, w, t);
            }
            b'-' => bar(self, 0, mid_y, w, t),
            _ => return,
        }
        let bg = !black;
        if chamfer >= 1 {
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'8' | b'9') {
                self.set(x, y, bg);
            }
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'7' | b'8' | b'9') {
                self.set(x + w - 1, y, bg);
            }
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'8' | b'9') {
                self.set(x, y + h - 1, bg);
            }
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'8' | b'9') {
                self.set(x + w - 1, y + h - 1, bg);
            }
        }
        if chamfer >= 2 {
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'8' | b'9') {
                self.set(x + 1, y, bg);
                self.set(x, y + 1, bg);
            }
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'7' | b'8' | b'9') {
                self.set(x + w - 2, y, bg);
                self.set(x + w - 1, y + 1, bg);
            }
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'8' | b'9') {
                self.set(x + 1, y + h - 1, bg);
                self.set(x, y + h - 2, bg);
            }
            if matches!(ch, b'0' | b'2' | b'3' | b'5' | b'6' | b'8' | b'9') {
                self.set(x + w - 2, y + h - 1, bg);
                self.set(x + w - 1, y + h - 2, bg);
            }
        }
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Direct port of generate_ui.py solid_number signature"
    )]
    fn solid_number(
        &mut self,
        s: &[u8],
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        t: i32,
        gap: i32,
        dot_size: i32,
        chamfer: i32,
        black: bool,
    ) -> i32 {
        let mut cx = x;
        for &ch in s {
            if ch == b'.' {
                self.round_rect(cx, y + h - dot_size, dot_size, dot_size, 1, black);
                cx += dot_size + gap;
            } else {
                self.solid_digit(ch, cx, y, w, h, t, chamfer, black);
                cx += w + gap;
            }
        }
        cx - gap
    }

    fn draw_battery(&mut self, x: i32, y: i32, level: u8) {
        self.round_rect_stroke(x, y, 22, 12, 1, 1, true);
        self.rect(x + 22, y + 3, 2, 6, true);
        for i in 0..(level.min(3) as i32) {
            self.rect(x + 3 + i * 5, y + 3, 4, 6, true);
        }
    }

    fn draw_big_celsius(&mut self, x: i32, y: i32) {
        self.circle_stroke_scaled(x + 3, y + 3, 32, 20, true);
        let (cx, cy, w, h, t) = (x + 9, y + 2, 14, 21, 4);
        self.rect(cx, cy, w, t, true);
        self.rect(cx, cy, t, h, true);
        self.rect(cx, cy + h - t, w, t, true);
        self.set(cx, cy, false);
        self.set(cx + w - 1, cy, false);
        self.set(cx, cy + h - 1, false);
        self.set(cx + w - 1, cy + h - 1, false);
    }

    fn draw_big_percent(&mut self, x: i32, y: i32) {
        self.circle_stroke_scaled(x + 4, y + 4, 36, 20, true);
        self.circle_stroke_scaled(x + 15, y + 17, 36, 20, true);
        self.line(x + 16, y + 2, x + 3, y + 19, true, 3);
    }

    fn draw_cloud_med(&mut self, ox: i32, oy: i32) {
        for (r, row) in CLOUD_MED.iter().enumerate() {
            for (c, ch) in row.bytes().enumerate() {
                if ch == b'#' {
                    self.rect(ox + c as i32, oy + r as i32, 1, 2, true);
                } else if ch == b'.' {
                    self.set(ox + c as i32, oy + r as i32, false);
                }
            }
        }
    }

    fn draw_weather_med(&mut self, ox: i32, oy: i32, kind: WeatherKind) {
        match kind {
            WeatherKind::Sun => {
                let (cx, cy) = (ox + 14, oy + 11);
                self.circle_stroke_scaled(cx, cy, 55, 20, true);
                for (x0, y0, x1, y1) in [
                    (0, -10, 0, -8),
                    (0, 8, 0, 10),
                    (-10, 0, -8, 0),
                    (8, 0, 10, 0),
                    (-7, -7, -5, -5),
                    (5, 5, 7, 7),
                    (7, -7, 5, -5),
                    (-7, 7, -5, 5),
                ] {
                    self.line(cx + x0, cy + y0, cx + x1, cy + y1, true, 2);
                }
            }
            WeatherKind::Cloudy => {
                self.circle_stroke_scaled(ox + 20, oy + 6, 45, 15, true);
                self.line(ox + 20, oy - 1, ox + 20, oy, true, 1);
                self.line(ox + 27, oy + 6, ox + 28, oy + 6, true, 1);
                self.line(ox + 25, oy + 1, ox + 26, oy, true, 1);
                self.draw_cloud_med(ox, oy + 5);
            }
            WeatherKind::Overcast => {
                self.draw_cloud_med(ox + 3, oy + 1);
                self.draw_cloud_med(ox - 1, oy + 6);
            }
            WeatherKind::Rain => {
                self.draw_cloud_med(ox, oy);
                self.line(ox + 8, oy + 16, ox + 6, oy + 20, true, 2);
                self.line(ox + 14, oy + 16, ox + 12, oy + 20, true, 2);
                self.line(ox + 20, oy + 16, ox + 18, oy + 20, true, 2);
            }
            WeatherKind::Snow => {
                self.draw_cloud_med(ox, oy);
                for sx in [8, 14, 20] {
                    self.rect(ox + sx - 1, oy + 17, 3, 1, true);
                    self.rect(ox + sx, oy + 16, 1, 3, true);
                }
            }
            WeatherKind::Fog => {
                for ry in [5, 10, 15] {
                    self.rect(ox + 3, oy + ry, 22, 2, true);
                }
            }
        }
    }

    fn draw_wifi_icon(&mut self, cx: i32, cy: i32) {
        self.circle_fill_scaled(cx, cy + 5, 14, true);
        self.line(cx - 5, cy + 1, cx - 2, cy - 1, true, 2);
        self.line(cx - 2, cy - 1, cx + 2, cy - 1, true, 2);
        self.line(cx + 2, cy - 1, cx + 5, cy + 1, true, 2);
        self.line(cx - 8, cy - 2, cx - 3, cy - 5, true, 2);
        self.line(cx - 3, cy - 5, cx + 3, cy - 5, true, 2);
        self.line(cx + 3, cy - 5, cx + 8, cy - 2, true, 2);
    }

    fn draw_qr(&mut self, ox: i32, oy: i32, payload: &[u8]) {
        let m = encode_v3_m(payload);
        let scale = 3i32;
        let quiet = 4i32;
        let box_sz = (QR_SIZE as i32 + quiet * 2) * scale;
        self.rect(ox, oy, box_sz, box_sz, false);
        self.round_rect_stroke(ox, oy, box_sz, box_sz, 0, 1, true);
        for r in 0..QR_SIZE {
            for c in 0..QR_SIZE {
                if m.get(r, c) {
                    self.rect(
                        ox + (c as i32 + quiet) * scale,
                        oy + (r as i32 + quiet) * scale,
                        scale,
                        scale,
                        true,
                    );
                }
            }
        }
    }
}

fn format_abs_tenths(tenths: i16, out: &mut [u8; 8]) -> &[u8] {
    let abs = tenths.unsigned_abs();
    let whole = abs / 10;
    let frac = (abs % 10) as u8;
    let mut len = 0usize;
    if whole >= 100 {
        out[len] = b'0' + (whole / 100) as u8;
        len += 1;
    }
    if whole >= 10 {
        out[len] = b'0' + ((whole / 10) % 10) as u8;
        len += 1;
    }
    out[len] = b'0' + (whole % 10) as u8;
    len += 1;
    out[len] = b'.';
    len += 1;
    out[len] = b'0' + frac;
    len += 1;
    &out[..len]
}

fn format_rh(rh: u8, out: &mut [u8; 4]) -> &[u8] {
    let val = rh.min(100);
    let mut len = 0usize;
    if val >= 100 {
        out[len] = b'1';
        len += 1;
    }
    if val >= 10 {
        out[len] = b'0' + (val / 10) % 10;
        len += 1;
    }
    out[len] = b'0' + (val % 10);
    len += 1;
    &out[..len]
}

fn render_home(cv: &mut Canvas<'_>, ctx: &RenderContext<'_>) {
    // Top bar: weather icon + label + range + precip pill + battery.
    if let Some(w) = ctx.weather {
        let today = w.days[0];
        cv.draw_weather_med(3, 6, wmo_kind(w.current_wmo));
        cv.text(
            &FONT_16,
            wmo_short_label(w.current_wmo),
            35,
            25,
            true,
            0,
            true,
        );
        let mut rng = StackStr::<16>::new();
        let _ = write!(rng, "{}~{}℃", today.low_c, today.high_c);
        cv.text(&FONT_16, rng.as_str(), 71, 25, true, 0, true);

        if let Some(alert) = w.precip_alert {
            cv.round_rect(133, 6, 98, 24, 3, true);
            cv.sprite(139, 13, &UMBRELLA_SMALL, false);
            let mut msg = StackStr::<24>::new();
            if alert.hours_ahead == 0 {
                let _ = write!(msg, "正在{}", wmo_short_label(alert.wmo_code));
            } else {
                let _ = write!(
                    msg,
                    "{}时后{}",
                    alert.hours_ahead,
                    wmo_short_label(alert.wmo_code)
                );
            }
            cv.text(&FONT_12, msg.as_str(), 190, 22, false, 1, false);
        } else {
            cv.round_rect_stroke(133, 6, 98, 24, 3, 1, true);
            cv.text(&FONT_12, "近期无降水", 182, 22, true, 1, false);
        }
    } else {
        cv.draw_weather_med(3, 6, WeatherKind::Cloudy);
        cv.text(&FONT_16, "暂无天气", 35, 25, true, 0, true);
        cv.round_rect_stroke(133, 6, 98, 24, 3, 1, true);
        cv.text(&FONT_12, "等待同步", 182, 22, true, 1, false);
    }
    cv.draw_battery(236, 12, ctx.reading.battery_level);
    cv.rect(0, 35, WIDTH, 2, true);

    // Bottom-left: oversized real SHT40 temperature & humidity.
    let mut buf = [0u8; 8];
    match ctx.reading.temp_tenths {
        None => {
            let end_t = cv.solid_number(b"--.-", 4, 42, 34, 70, 9, 4, 8, 2, true);
            cv.draw_big_celsius(end_t + 4, 43);
        }
        Some(t) if (100..=999).contains(&t) => {
            let s = format_abs_tenths(t, &mut buf);
            let end_t = cv.solid_number(s, 4, 42, 34, 70, 9, 4, 8, 2, true);
            cv.draw_big_celsius(end_t + 4, 43);
        }
        Some(t) if (0..=99).contains(&t) => {
            let s = format_abs_tenths(t, &mut buf);
            let end_t = cv.solid_number(s, 22, 42, 34, 70, 9, 4, 8, 2, true);
            cv.draw_big_celsius(end_t + 4, 43);
        }
        Some(t) if (-99..=-1).contains(&t) => {
            let s = format_abs_tenths(t, &mut buf);
            cv.rect(4, 73, 16, 8, true);
            let end_t = cv.solid_number(s, 24, 42, 32, 70, 8, 4, 8, 2, true);
            cv.draw_big_celsius(end_t + 4, 43);
        }
        Some(t) => {
            let s = format_abs_tenths(t, &mut buf);
            cv.rect(2, 71, 12, 7, true);
            let end_t = cv.solid_number(s, 17, 45, 25, 64, 7, 3, 6, 2, true);
            cv.draw_big_celsius(end_t + 3, 46);
        }
    }

    cv.dashed_h_line(4, 156, 118, 3, 3, 1);
    cv.sprite(9, 140, &DROPLET_LARGE, true);
    let mut rh_buf = [0u8; 4];
    match ctx.reading.rh_pct {
        None => {
            let end_h = cv.solid_number(b"--", 35, 123, 36, 50, 9, 8, 8, 2, true);
            cv.draw_big_percent(end_h + 7, 149);
        }
        Some(rh) if rh >= 100 => {
            let s = format_rh(rh, &mut rh_buf);
            let end_h = cv.solid_number(s, 32, 123, 28, 50, 7, 4, 8, 2, true);
            cv.draw_big_percent(end_h + 6, 149);
        }
        Some(rh) if rh >= 10 => {
            let s = format_rh(rh, &mut rh_buf);
            let end_h = cv.solid_number(s, 35, 123, 36, 50, 9, 8, 8, 2, true);
            cv.draw_big_percent(end_h + 7, 149);
        }
        Some(rh) => {
            let s = format_rh(rh, &mut rh_buf);
            let end_h = cv.solid_number(s, 55, 123, 36, 50, 9, 8, 8, 2, true);
            cv.draw_big_percent(end_h + 7, 149);
        }
    }

    cv.rect(162, 39, 2, 135, true);

    // Bottom-right: real Beijing date / weekday / lunar / solar term.
    let cx = 214;
    if let Some(dt) = ctx.now {
        let mut mon = StackStr::<12>::new();
        let _ = write!(mon, "{}月", dt.month);
        cv.text(&FONT_16, mon.as_str(), cx, 55, true, 1, true);

        let mut day_b = [0u8; 2];
        day_b[0] = b'0' + (dt.day / 10);
        day_b[1] = b'0' + (dt.day % 10);
        cv.solid_number(&day_b, cx - 32, 60, 28, 42, 8, 8, 6, 2, true);

        let term = solar_term_on(dt.year, dt.month, dt.day);
        if let Some(tname) = term {
            cv.round_rect(cx - 46, 108, 44, 22, 3, true);
            cv.text(
                &FONT_16,
                weekday_name(dt.weekday),
                cx - 24,
                125,
                false,
                1,
                false,
            );
            cv.round_rect_stroke(cx + 2, 108, 44, 22, 3, 2, true);
            cv.text(&FONT_16, tname, cx + 24, 125, true, 1, true);
        } else {
            cv.round_rect(cx - 28, 109, 56, 23, 3, true);
            cv.text(&FONT_16, weekday_name(dt.weekday), cx, 126, false, 1, false);
        }

        if let Some(ld) = to_lunar(dt.year, dt.month, dt.day) {
            let (lp, lm) = lunar_month_name(ld.month, ld.is_leap);
            let (d1, d2) = lunar_day_name(ld.day);
            let mut lstr = StackStr::<24>::new();
            let _ = write!(lstr, "{lp}{lm}{d1}{d2}");
            cv.text(&FONT_16, lstr.as_str(), cx, 155, true, 1, true);

            let (stem, branch, _) = stem_branch_year(ld.year);
            let mut ystr = StackStr::<24>::new();
            let _ = write!(ystr, "{stem}{branch}年 {}", dt.year);
            cv.text(&FONT_12, ystr.as_str(), cx, 171, true, 1, false);
        }
    } else {
        cv.text(&FONT_16, "未校时", cx, 86, true, 1, true);
        cv.text(&FONT_12, "等待网络同步", cx, 114, true, 1, false);
    }
}

fn render_calendar(cv: &mut Canvas<'_>, ctx: &RenderContext<'_>) {
    let Some(dt) = ctx.now else {
        cv.text(&FONT_16, "日历 · 未校时", 132, 84, true, 1, true);
        cv.text(
            &FONT_12,
            "长按左键进入配网同步时间",
            132,
            112,
            true,
            1,
            false,
        );
        return;
    };

    let mut title = StackStr::<24>::new();
    let _ = write!(title, "{}年{}月", dt.year, dt.month);
    cv.text(&FONT_16, title.as_str(), 4, 18, true, 0, true);

    if let Some(ld) = to_lunar(dt.year, dt.month, dt.day) {
        let (stem, branch, zodiac) = stem_branch_year(ld.year);
        let mut gz = StackStr::<24>::new();
        let _ = write!(gz, "{stem}{branch}{zodiac}年");
        cv.text(&FONT_16, gz.as_str(), 260, 18, true, 2, true);
    }

    cv.round_rect(2, 22, 260, 21, 2, true);
    const COLS: [i32; 7] = [20, 57, 94, 132, 170, 207, 244];
    for (i, d) in ["一", "二", "三", "四", "五", "六", "日"]
        .iter()
        .enumerate()
    {
        cv.text(&FONT_16, d, COLS[i], 39, false, 1, true);
    }

    let first_wd = weekday_of(dt.year, dt.month, 1) as usize;
    let total_days = days_in_month(dt.year, dt.month) as usize;
    let rows = (first_wd + total_days).div_ceil(7);
    let row_h = if rows >= 6 { 17 } else { 21 };

    for r in 1..rows {
        let y = 43 + (r as i32) * row_h;
        cv.dashed_h_line(4, 260, y, 2, 3, 1);
    }

    for day in 1..=total_days {
        let cell = first_wd + day - 1;
        let r = cell / 7;
        let c = cell % 7;
        let base_y = if rows >= 6 {
            58 + (r as i32) * row_h
        } else {
            59 + (r as i32) * row_h
        };
        let mut ds = StackStr::<4>::new();
        let _ = write!(ds, "{day}");
        if day as u8 == dt.day {
            cv.round_rect(COLS[c] - 15, base_y - 15, 30, 18, 3, true);
            cv.text(&FONT_16, ds.as_str(), COLS[c], base_y, false, 1, true);
        } else {
            cv.text(&FONT_16, ds.as_str(), COLS[c], base_y, true, 1, true);
            if solar_term_on(dt.year, dt.month, day as u8).is_some() {
                cv.rect(COLS[c] - 11, base_y + 2, 22, 2, true);
            }
        }
    }

    cv.rect(0, 149, WIDTH, 2, true);
    if let Some(ld) = to_lunar(dt.year, dt.month, dt.day) {
        let (lp, lm) = lunar_month_name(ld.month, ld.is_leap);
        let (d1, d2) = lunar_day_name(ld.day);
        let mut lstr = StackStr::<32>::new();
        let _ = write!(lstr, "农历{lp}{lm}{d1}{d2}");
        cv.text(&FONT_16, lstr.as_str(), 4, 170, true, 0, true);
    }
    if let Some((tday, tname)) = next_solar_term(dt.year, dt.month, dt.day) {
        let mut tstr = StackStr::<24>::new();
        let _ = write!(tstr, "{tday}日 {tname}");
        cv.round_rect_stroke(148, 153, 112, 21, 2, 2, true);
        cv.text(&FONT_16, tstr.as_str(), 204, 170, true, 1, true);
    }
}

fn render_forecast(cv: &mut Canvas<'_>, ctx: &RenderContext<'_>) {
    cv.text(&FONT_16, "未来4天预报", 4, 19, true, 0, true);
    if !ctx.city.is_empty() {
        if ctx.city.chars().count() <= 4 {
            cv.text(&FONT_16, ctx.city, 135, 19, true, 1, true);
        } else {
            let mut short = StackStr::<24>::new();
            for ch in ctx.city.chars().take(6) {
                let _ = write!(short, "{ch}");
            }
            cv.text(&FONT_12, short.as_str(), 135, 18, true, 1, false);
        }
    }
    cv.rect(178, 12, 16, 2, true);
    cv.circle_fill_scaled(186, 13, 30, true);
    cv.text(&FONT_16, "高", 197, 19, true, 0, true);
    cv.rect(219, 12, 5, 2, true);
    cv.rect(232, 12, 5, 2, true);
    cv.circle_stroke_scaled(228, 13, 30, 10, true);
    cv.text(&FONT_16, "低", 240, 19, true, 0, true);
    cv.rect(0, 24, WIDTH, 2, true);

    let Some(w) = ctx.weather else {
        cv.text(&FONT_16, "暂无天气数据", 132, 92, true, 1, true);
        cv.text(
            &FONT_12,
            "请等待网络同步或长按右键刷新",
            132,
            118,
            true,
            1,
            false,
        );
        return;
    };

    const COLS: [i32; 4] = [33, 99, 165, 231];
    for x in [66, 132, 198] {
        cv.dashed_v_line(x, 28, 95, 2, 3, 1);
    }

    let base_wd = ctx.now.map(|d| d.weekday).unwrap_or(0);
    cv.round_rect(6, 28, 54, 20, 2, true);
    cv.text(&FONT_16, "今天", COLS[0], 44, false, 1, true);
    for (i, &col_x) in COLS.iter().enumerate().skip(1) {
        let wd = ((base_wd as usize) + i) % 7;
        cv.text(&FONT_16, weekday_name(wd as u8), col_x, 44, true, 1, true);
    }

    for (i, d) in w.days.iter().enumerate() {
        cv.draw_weather_med(COLS[i] - 14, 52, wmo_kind(d.wmo_code));
        cv.text(
            &FONT_16,
            wmo_short_label(d.wmo_code),
            COLS[i],
            93,
            true,
            1,
            true,
        );
    }

    let mut t_min = i32::from(w.days[0].low_c);
    let mut t_max = i32::from(w.days[0].high_c);
    for d in &w.days {
        t_min = t_min.min(i32::from(d.low_c));
        t_max = t_max.max(i32::from(d.high_c));
    }
    let span = (t_max - t_min).max(1);
    let y_of = |t: i8| -> i32 { 154 - ((i32::from(t) - t_min) * 34) / span };

    for i in 0..3usize {
        cv.line(
            COLS[i],
            y_of(w.days[i].high_c),
            COLS[i + 1],
            y_of(w.days[i + 1].high_c),
            true,
            2,
        );
        cv.dashed_line(
            COLS[i],
            y_of(w.days[i].low_c),
            COLS[i + 1],
            y_of(w.days[i + 1].low_c),
            4,
            3,
            2,
        );
    }

    for (i, d) in w.days.iter().enumerate() {
        let yh = y_of(d.high_c);
        cv.circle_fill_scaled(COLS[i], yh, 35, true);
        let mut hs = StackStr::<8>::new();
        let _ = write!(hs, "{}°", d.high_c);
        cv.text(&FONT_16, hs.as_str(), COLS[i] + 3, yh - 6, true, 1, true);

        let yl = y_of(d.low_c);
        cv.circle_fill_scaled(COLS[i], yl, 35, false);
        cv.circle_stroke_scaled(COLS[i], yl, 35, 15, true);
        let mut ls = StackStr::<8>::new();
        let _ = write!(ls, "{}°", d.low_c);
        cv.text(&FONT_16, ls.as_str(), COLS[i] + 3, yl + 19, true, 1, true);
    }
}

fn render_wifi(cv: &mut Canvas<'_>, ctx: &RenderContext<'_>) {
    cv.draw_wifi_icon(15, 14);
    cv.text(&FONT_16, "无线网络配网", 29, 20, true, 0, true);
    let mut pwr = StackStr::<16>::new();
    if ctx.vbat_mv >= 2_500 {
        let _ = write!(
            pwr,
            "BAT {}.{:02}V",
            ctx.vbat_mv / 1_000,
            (ctx.vbat_mv % 1_000) / 10
        );
    } else {
        let _ = write!(pwr, "USB");
    }
    cv.text(&FONT_12, pwr.as_str(), 260, 18, true, 2, false);
    cv.rect(0, 25, WIDTH, 2, true);

    let mut payload = StackStr::<64>::new();
    let _ = write!(payload, "WIFI:T:WPA;S:{SOFTAP_SSID};P:{SOFTAP_PASSWORD};;");
    cv.draw_qr(6, 33, payload.as_str().as_bytes());
    cv.text(&FONT_16, "扫码连接热点", 61, 166, true, 1, true);

    cv.round_rect_stroke(125, 33, 134, 30, 3, 1, true);
    cv.sprite(133, 41, &THERMO_SMALL, true);
    let mut tstr = StackStr::<16>::new();
    match ctx.reading.temp_tenths {
        Some(t10) => {
            let sign = if t10 < 0 { "-" } else { "" };
            let abs = t10.unsigned_abs();
            let _ = write!(tstr, "{sign}{}.{}℃", abs / 10, abs % 10);
        }
        None => {
            let _ = write!(tstr, "--.-℃");
        }
    }
    cv.text(&FONT_16, tstr.as_str(), 144, 54, true, 0, true);

    cv.dashed_v_line(203, 39, 57, 2, 2, 1);
    cv.sprite(208, 43, &DROPLET_SMALL, true);
    let mut hstr = StackStr::<8>::new();
    match ctx.reading.rh_pct {
        Some(rh) => {
            let _ = write!(hstr, "{rh}%");
        }
        None => {
            let _ = write!(hstr, "--%");
        }
    }
    cv.text(&FONT_16, hstr.as_str(), 220, 54, true, 0, true);

    cv.round_rect(125, 69, 134, 23, 3, true);
    cv.circle_fill_scaled(140, 80, 25, false);
    cv.text(&FONT_16, ctx.wifi_status.label(), 148, 86, false, 0, false);

    let mut s1 = StackStr::<32>::new();
    let _ = write!(s1, "1.热点:{SOFTAP_SSID}");
    let mut s2 = StackStr::<32>::new();
    let _ = write!(s2, "2.密码:{SOFTAP_PASSWORD}");
    cv.text(&FONT_12, s1.as_str(), 126, 111, true, 0, false);
    cv.text(&FONT_12, s2.as_str(), 126, 129, true, 0, false);
    cv.text(&FONT_12, "3.打开:192.168.4.1", 126, 147, true, 0, false);
    if !ctx.last_net_err.is_empty() {
        let mut err_s = StackStr::<24>::new();
        let _ = write!(err_s, "ERR:{}", ctx.last_net_err);
        cv.text(&FONT_12, err_s.as_str(), 126, 166, true, 0, false);
    } else {
        cv.text(&FONT_12, "配网后自动校时返回主页", 126, 166, true, 0, false);
    }
}

pub fn render_screen(
    screen: Screen,
    ctx: &RenderContext<'_>,
    landscape: &mut [u8; GDEY027T91_BUFFER_LEN],
) {
    let mut cv = Canvas(landscape);
    cv.clear_white();
    match screen {
        Screen::Home => render_home(&mut cv, ctx),
        Screen::Calendar => render_calendar(&mut cv, ctx),
        Screen::Forecast => render_forecast(&mut cv, ctx),
        Screen::Wifi => render_wifi(&mut cv, ctx),
    }
}
