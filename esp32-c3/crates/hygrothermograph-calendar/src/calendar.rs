//! Real Gregorian <-> Beijing Time (`UTC+8`), Chinese Lunar calendar, and
//! 24 Solar Terms lookup tables for 2024–2035.

pub const BEIJING_OFFSET_SECS: i64 = 8 * 3600;

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct DateTime {
    pub year: u16,
    pub month: u8,
    pub day: u8,
    pub hour: u8,
    pub minute: u8,
    pub second: u8,
    /// `0` = Monday .. `6` = Sunday.
    pub weekday: u8,
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct LunarDate {
    pub year: u16,
    pub month: u8,
    pub day: u8,
    pub is_leap: bool,
}

#[derive(Clone, Copy)]
struct LunarYearEntry {
    /// Lunar New Year in Gregorian calendar (month, day).
    ny_month: u8,
    ny_day: u8,
    /// Leap month number (`0` = none, `1..=12`).
    leap_month: u8,
    /// Bit `i` (from LSB `i = 0`) is 1 if lunar month index `i` has 30 days,
    /// else 29.
    days_mask: u16,
}

const LUNAR_BASE_YEAR: u16 = 2024;
/// Standard Hong Kong Observatory / China Calendar lunar data for 2024–2035.
const LUNAR_YEARS: [LunarYearEntry; 12] = [
    // 2024: 甲辰龙年 (CNY 2024-02-10, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 10,
        leap_month: 0,
        days_mask: 0x0554,
    },
    // 2025: 乙巳蛇年 (CNY 2025-01-29, leap 6)
    LunarYearEntry {
        ny_month: 1,
        ny_day: 29,
        leap_month: 6,
        days_mask: 0x09AB,
    },
    // 2026: 丙午马年 (CNY 2026-02-17, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 17,
        leap_month: 0,
        days_mask: 0x095A,
    },
    // 2027: 丁未羊年 (CNY 2027-02-06, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 6,
        leap_month: 0,
        days_mask: 0x04D5,
    },
    // 2028: 戊申猴年 (CNY 2028-01-26, leap 5)
    LunarYearEntry {
        ny_month: 1,
        ny_day: 26,
        leap_month: 5,
        days_mask: 0x0A9B,
    },
    // 2029: 己酉鸡年 (CNY 2029-02-13, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 13,
        leap_month: 0,
        days_mask: 0x04B5,
    },
    // 2030: 庚戌狗年 (CNY 2030-02-03, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 3,
        leap_month: 0,
        days_mask: 0x0AD5,
    },
    // 2031: 辛亥猪年 (CNY 2031-01-23, leap 3)
    LunarYearEntry {
        ny_month: 1,
        ny_day: 23,
        leap_month: 3,
        days_mask: 0x0D6A,
    },
    // 2032: 壬子鼠年 (CNY 2032-02-11, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 11,
        leap_month: 0,
        days_mask: 0x05A5,
    },
    // 2033: 癸丑牛年 (CNY 2033-01-31, leap 11)
    LunarYearEntry {
        ny_month: 1,
        ny_day: 31,
        leap_month: 11,
        days_mask: 0x15D2,
    },
    // 2034: 甲寅虎年 (CNY 2034-02-19, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 19,
        leap_month: 0,
        days_mask: 0x0B54,
    },
    // 2035: 乙卯兔年 (CNY 2035-02-08, no leap)
    LunarYearEntry {
        ny_month: 2,
        ny_day: 8,
        leap_month: 0,
        days_mask: 0x0D6A,
    },
];

pub const SOLAR_TERM_NAMES: [&str; 24] = [
    "小寒", "大寒", "立春", "雨水", "惊蛰", "春分", "清明", "谷雨", "立夏", "小满", "芒种", "夏至",
    "小暑", "大暑", "立秋", "处暑", "白露", "秋分", "寒露", "霜降", "立冬", "小雪", "大雪", "冬至",
];

/// Approximate Beijing-time Gregorian day-of-month for each of the 24 solar
/// terms (Jan..Dec, 2 terms/month) for 2024–2035.
const SOLAR_TERM_DAYS: [[u8; 24]; 12] = [
    // 2024
    [
        6, 20, 4, 19, 5, 20, 4, 19, 5, 20, 5, 21, 6, 22, 7, 22, 7, 22, 8, 23, 7, 22, 6, 21,
    ],
    // 2025
    [
        5, 20, 3, 18, 5, 20, 4, 20, 5, 21, 5, 21, 7, 22, 7, 23, 7, 23, 8, 23, 7, 22, 7, 21,
    ],
    // 2026
    [
        5, 20, 4, 18, 5, 20, 5, 20, 5, 21, 5, 21, 7, 23, 7, 23, 7, 23, 8, 23, 7, 22, 7, 22,
    ],
    // 2027
    [
        5, 20, 4, 19, 6, 21, 5, 20, 6, 21, 6, 21, 7, 23, 8, 23, 8, 23, 8, 23, 7, 22, 7, 22,
    ],
    // 2028
    [
        6, 20, 4, 19, 5, 20, 4, 19, 5, 20, 5, 21, 6, 22, 7, 22, 7, 22, 8, 23, 7, 22, 6, 21,
    ],
    // 2029
    [
        5, 20, 3, 18, 5, 20, 4, 20, 5, 21, 5, 21, 7, 22, 7, 23, 7, 23, 8, 23, 7, 22, 7, 21,
    ],
    // 2030
    [
        5, 20, 4, 18, 5, 20, 5, 20, 5, 21, 5, 21, 7, 23, 7, 23, 7, 23, 8, 23, 7, 22, 7, 22,
    ],
    // 2031
    [
        5, 20, 4, 19, 6, 21, 5, 20, 6, 21, 6, 21, 7, 23, 8, 23, 8, 23, 8, 23, 7, 22, 7, 22,
    ],
    // 2032
    [
        6, 20, 4, 19, 5, 20, 4, 19, 5, 20, 5, 21, 6, 22, 7, 22, 7, 22, 8, 23, 7, 22, 6, 21,
    ],
    // 2033
    [
        5, 20, 3, 18, 5, 20, 4, 20, 5, 21, 5, 21, 7, 22, 7, 23, 7, 23, 8, 23, 7, 22, 7, 21,
    ],
    // 2034
    [
        5, 20, 4, 18, 5, 20, 5, 20, 5, 21, 5, 21, 7, 23, 7, 23, 7, 23, 8, 23, 7, 22, 7, 22,
    ],
    // 2035
    [
        5, 20, 4, 19, 6, 21, 5, 20, 6, 21, 6, 21, 7, 23, 8, 23, 8, 23, 8, 23, 7, 22, 7, 22,
    ],
];

const STEMS: [&str; 10] = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"];
const BRANCHES: [&str; 12] = [
    "子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥",
];
const ZODIAC: [&str; 12] = [
    "鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪",
];
const LUNAR_MONTHS: [&str; 12] = [
    "正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "腊月",
];
const WEEKDAY_NAMES: [&str; 7] = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];

pub const fn is_leap_year(y: u16) -> bool {
    (y.is_multiple_of(4) && !y.is_multiple_of(100)) || y.is_multiple_of(400)
}

pub const fn days_in_month(y: u16, m: u8) -> u8 {
    match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 => {
            if is_leap_year(y) {
                29
            } else {
                28
            }
        }
        _ => 30,
    }
}

/// Howard Hinnant's civil-from-days algorithm (exact integer math).
pub fn from_unix_beijing(unix_secs: i64) -> DateTime {
    let local = unix_secs + BEIJING_OFFSET_SECS;
    let days = local.div_euclid(86_400);
    let secs_of_day = local.rem_euclid(86_400);

    let hour = (secs_of_day / 3_600) as u8;
    let minute = ((secs_of_day % 3_600) / 60) as u8;
    let second = (secs_of_day % 60) as u8;
    // 1970-01-01 was Thursday (3 with Monday = 0).
    let weekday = (days + 3).rem_euclid(7) as u8;

    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let mut y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    if m <= 2 {
        y += 1;
    }

    DateTime {
        year: y as u16,
        month: m as u8,
        day: d as u8,
        hour,
        minute,
        second,
        weekday,
    }
}

/// Days since 1970-01-01 (Howard Hinnant's days-from-civil).
pub const fn days_from_ymd(y: u16, m: u8, d: u8) -> i32 {
    let y = y as i32 - if m <= 2 { 1 } else { 0 };
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let mp = m as i32 + if m > 2 { -3 } else { 9 };
    let doy = (153 * mp + 2) / 5 + d as i32 - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146_097 + doe - 719_468
}

pub const fn weekday_of(y: u16, m: u8, d: u8) -> u8 {
    (days_from_ymd(y, m, d) + 3).rem_euclid(7) as u8
}

pub const fn weekday_name(weekday: u8) -> &'static str { WEEKDAY_NAMES[(weekday as usize) % 7] }

pub const fn stem_branch_year(lunar_year: u16) -> (&'static str, &'static str, &'static str) {
    let idx = (lunar_year as isize - 4).rem_euclid(60) as usize;
    (STEMS[idx % 10], BRANCHES[idx % 12], ZODIAC[idx % 12])
}

pub fn lunar_month_name(month: u8, is_leap: bool) -> (&'static str, &'static str) {
    let prefix = if is_leap { "闰" } else { "" };
    let m = LUNAR_MONTHS[((month.clamp(1, 12)) - 1) as usize];
    (prefix, m)
}

pub fn lunar_day_name(day: u8) -> (&'static str, &'static str) {
    const ONES: [&str; 11] = [
        "", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十",
    ];
    match day {
        1..=10 => ("初", ONES[day as usize]),
        11..=19 => ("十", ONES[(day - 10) as usize]),
        20 => ("二", "十"),
        21..=29 => ("廿", ONES[(day - 20) as usize]),
        30 => ("三", "十"),
        _ => ("", ""),
    }
}

/// Converts a Gregorian date (within 2024–2035) to its Chinese Lunar date.
pub fn to_lunar(y: u16, m: u8, d: u8) -> Option<LunarDate> {
    let target = days_from_ymd(y, m, d);
    let mut ly = y;
    let entry = loop {
        if !(LUNAR_BASE_YEAR..=LUNAR_BASE_YEAR + 11).contains(&ly) {
            return None;
        }
        let e = LUNAR_YEARS[(ly - LUNAR_BASE_YEAR) as usize];
        let ny = days_from_ymd(ly, e.ny_month, e.ny_day);
        if target >= ny {
            break (e, target - ny);
        }
        ly -= 1;
    };

    let (e, mut offset) = entry;
    let month_count: u8 = if e.leap_month != 0 { 13 } else { 12 };
    let mut cur_month = 1u8;
    for i in 0..month_count {
        let is_leap = e.leap_month != 0 && i == e.leap_month;
        let days = if (e.days_mask >> i) & 1 != 0 { 30 } else { 29 };
        if offset < days {
            return Some(LunarDate {
                year: ly,
                month: if is_leap { e.leap_month } else { cur_month },
                day: (offset + 1) as u8,
                is_leap,
            });
        }
        offset -= days;
        if !is_leap {
            cur_month += 1;
        }
    }
    None
}

/// Returns the solar term name if `(y, m, d)` is one of the 24 Solar Terms.
pub fn solar_term_on(y: u16, m: u8, d: u8) -> Option<&'static str> {
    if !(LUNAR_BASE_YEAR..=LUNAR_BASE_YEAR + 11).contains(&y) || !(1..=12).contains(&m) {
        return None;
    }
    let row = &SOLAR_TERM_DAYS[(y - LUNAR_BASE_YEAR) as usize];
    let i1 = ((m - 1) * 2) as usize;
    let i2 = i1 + 1;
    if d == row[i1] {
        Some(SOLAR_TERM_NAMES[i1])
    } else if d == row[i2] {
        Some(SOLAR_TERM_NAMES[i2])
    } else {
        None
    }
}

/// Returns the next solar term on or after `(y, m, d)` as `(day_of_month,
/// name)`.
pub fn next_solar_term(y: u16, m: u8, d: u8) -> Option<(u8, &'static str)> {
    if !(LUNAR_BASE_YEAR..=LUNAR_BASE_YEAR + 11).contains(&y) || !(1..=12).contains(&m) {
        return None;
    }
    let row = &SOLAR_TERM_DAYS[(y - LUNAR_BASE_YEAR) as usize];
    let i1 = ((m - 1) * 2) as usize;
    let i2 = i1 + 1;
    if row[i1] >= d {
        return Some((row[i1], SOLAR_TERM_NAMES[i1]));
    }
    if row[i2] >= d {
        return Some((row[i2], SOLAR_TERM_NAMES[i2]));
    }
    let (ny, nm) = if m == 12 { (y + 1, 1) } else { (y, m + 1) };
    if (LUNAR_BASE_YEAR..=LUNAR_BASE_YEAR + 11).contains(&ny) {
        let nrow = &SOLAR_TERM_DAYS[(ny - LUNAR_BASE_YEAR) as usize];
        let ni = ((nm - 1) * 2) as usize;
        return Some((nrow[ni], SOLAR_TERM_NAMES[ni]));
    }
    None
}
