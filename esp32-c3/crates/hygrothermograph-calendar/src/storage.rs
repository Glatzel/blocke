//! Persistent Wi-Fi & city configuration stored in the last 4 KB sector of the
//! ESP-IDF `nvs` partition (CRC32-protected, zero external dependencies).

use esp_bootloader_esp_idf::partitions::{
    DataPartitionSubType, PARTITION_TABLE_MAX_LEN, PartitionType, read_partition_table,
};
use esp_hal::peripherals::FLASH;
use esp_println::println;
use esp_storage::FlashStorage;

use crate::config::{CLEAR_CONFIG_ON_REFLASH, DEFAULT_CITY};

const MAGIC: u32 = 0x4E4A_4331; // "NJC1"
const VERSION: u32 = 3;
const SECTOR_SIZE: u32 = 4096;
const MAX_SSID_LEN: usize = 32;
const MAX_PASS_LEN: usize = 64;
const MAX_CITY_LEN: usize = 48;

/// Serialized size: 4+4 + 1+32 + 1+64 + 1+48 + 4+4 + 4 + 4(crc) = 171 bytes (<
/// 176).
const RECORD_LEN: usize = 176;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DeviceConfig {
    pub ssid_len: u8,
    pub ssid: [u8; MAX_SSID_LEN],
    pub pass_len: u8,
    pub pass: [u8; MAX_PASS_LEN],
    pub city_len: u8,
    pub city: [u8; MAX_CITY_LEN],
    pub lat_e4: i32,
    pub lon_e4: i32,
    pub build_id: u32,
}

impl DeviceConfig {
    pub fn empty() -> Self {
        Self {
            ssid_len: 0,
            ssid: [0u8; MAX_SSID_LEN],
            pass_len: 0,
            pass: [0u8; MAX_PASS_LEN],
            city_len: 0,
            city: [0u8; MAX_CITY_LEN],
            lat_e4: 0,
            lon_e4: 0,
            build_id: 0,
        }
    }

    pub fn is_configured(&self) -> bool { self.ssid_len > 0 }

    pub fn has_city(&self) -> bool { self.city_len > 0 }

    pub fn clear_city(&mut self) {
        self.city_len = 0;
        self.city.fill(0);
        self.lat_e4 = 0;
        self.lon_e4 = 0;
    }

    pub fn ssid_str(&self) -> &str {
        core::str::from_utf8(&self.ssid[..usize::from(self.ssid_len)]).unwrap_or("")
    }

    pub fn pass_str(&self) -> &str {
        core::str::from_utf8(&self.pass[..usize::from(self.pass_len)]).unwrap_or("")
    }

    pub fn city_str(&self) -> &str {
        core::str::from_utf8(&self.city[..usize::from(self.city_len)]).unwrap_or(DEFAULT_CITY)
    }

    pub fn set_ssid(&mut self, s: &str) {
        let bytes = s.as_bytes();
        let n = bytes.len().min(MAX_SSID_LEN);
        self.ssid.fill(0);
        self.ssid[..n].copy_from_slice(&bytes[..n]);
        self.ssid_len = n as u8;
    }

    pub fn set_pass(&mut self, s: &str) {
        let bytes = s.as_bytes();
        let n = bytes.len().min(MAX_PASS_LEN);
        self.pass.fill(0);
        self.pass[..n].copy_from_slice(&bytes[..n]);
        self.pass_len = n as u8;
    }

    pub fn set_city(&mut self, s: &str) {
        let trimmed = s.trim();
        let src = if trimmed.is_empty() {
            DEFAULT_CITY
        } else {
            trimmed
        };
        let bytes = src.as_bytes();
        let mut n = bytes.len().min(MAX_CITY_LEN);
        while n > 0 && core::str::from_utf8(&bytes[..n]).is_err() {
            n -= 1;
        }
        self.city.fill(0);
        self.city[..n].copy_from_slice(&bytes[..n]);
        self.city_len = n as u8;
    }

    fn encode(&self) -> [u8; RECORD_LEN] {
        let mut buf = [0u8; RECORD_LEN];
        buf[0..4].copy_from_slice(&MAGIC.to_le_bytes());
        buf[4..8].copy_from_slice(&VERSION.to_le_bytes());
        buf[8] = self.ssid_len;
        buf[9..41].copy_from_slice(&self.ssid);
        buf[41] = self.pass_len;
        buf[42..106].copy_from_slice(&self.pass);
        buf[106] = self.city_len;
        buf[107..155].copy_from_slice(&self.city);
        buf[155..159].copy_from_slice(&self.lat_e4.to_le_bytes());
        buf[159..163].copy_from_slice(&self.lon_e4.to_le_bytes());
        buf[163..167].copy_from_slice(&self.build_id.to_le_bytes());
        let crc = crc32(&buf[..167]);
        buf[167..171].copy_from_slice(&crc.to_le_bytes());
        buf
    }

    fn decode(buf: &[u8; RECORD_LEN]) -> Option<Self> {
        let magic = u32::from_le_bytes([buf[0], buf[1], buf[2], buf[3]]);
        let ver = u32::from_le_bytes([buf[4], buf[5], buf[6], buf[7]]);
        if magic != MAGIC || ver != VERSION {
            return None;
        }
        let stored_crc = u32::from_le_bytes([buf[167], buf[168], buf[169], buf[170]]);
        if crc32(&buf[..167]) != stored_crc {
            return None;
        }
        let ssid_len = buf[8];
        let pass_len = buf[41];
        let city_len = buf[106];
        if usize::from(ssid_len) > MAX_SSID_LEN
            || usize::from(pass_len) > MAX_PASS_LEN
            || usize::from(city_len) > MAX_CITY_LEN
        {
            return None;
        }
        let mut ssid = [0u8; MAX_SSID_LEN];
        let mut pass = [0u8; MAX_PASS_LEN];
        let mut city = [0u8; MAX_CITY_LEN];
        ssid.copy_from_slice(&buf[9..41]);
        pass.copy_from_slice(&buf[42..106]);
        city.copy_from_slice(&buf[107..155]);
        let lat_e4 = i32::from_le_bytes([buf[155], buf[156], buf[157], buf[158]]);
        let lon_e4 = i32::from_le_bytes([buf[159], buf[160], buf[161], buf[162]]);
        let build_id = u32::from_le_bytes([buf[163], buf[164], buf[165], buf[166]]);
        Some(Self {
            ssid_len,
            ssid,
            pass_len,
            pass,
            city_len,
            city,
            lat_e4,
            lon_e4,
            build_id,
        })
    }
}

fn crc32(data: &[u8]) -> u32 {
    let mut crc: u32 = 0xFFFF_FFFF;
    for &b in data {
        crc ^= u32::from(b);
        for _ in 0..8 {
            if crc & 1 != 0 {
                crc = (crc >> 1) ^ 0xEDB8_8320;
            } else {
                crc >>= 1;
            }
        }
    }
    !crc
}

pub struct ConfigStore<'d> {
    flash: FlashStorage<'d>,
    offset: Option<u32>,
}

impl<'d> ConfigStore<'d> {
    pub fn new(flash_periph: FLASH<'d>) -> Self {
        let mut flash = FlashStorage::new(flash_periph);
        let mut pt_buf = [0u8; PARTITION_TABLE_MAX_LEN];
        let offset = match read_partition_table(&mut flash, &mut pt_buf) {
            Ok(pt) => pt
                .find_partition(PartitionType::Data(DataPartitionSubType::Nvs))
                .ok()
                .flatten()
                .and_then(|p| {
                    if p.len() >= SECTOR_SIZE {
                        Some(p.offset() + p.len() - SECTOR_SIZE)
                    } else {
                        None
                    }
                }),
            Err(_) => None,
        };
        println!("[CFG] NVS config sector offset: {offset:#x?}");
        Self { flash, offset }
    }

    pub fn load(&mut self, current_build_id: u32) -> DeviceConfig {
        let Some(off) = self.offset else {
            return DeviceConfig::empty();
        };
        let mut buf = [0u8; RECORD_LEN];
        if self.flash.read(off, &mut buf).is_err() {
            return DeviceConfig::empty();
        }
        let Some(cfg) = DeviceConfig::decode(&buf) else {
            return DeviceConfig::empty();
        };
        if CLEAR_CONFIG_ON_REFLASH && cfg.build_id != current_build_id {
            println!("[CFG] New firmware build detected -> clearing saved Wi-Fi config");
            let mut empty = DeviceConfig::empty();
            self.save(&mut empty, current_build_id);
            return empty;
        }
        cfg
    }

    pub fn save(&mut self, cfg: &mut DeviceConfig, current_build_id: u32) -> bool {
        let Some(off) = self.offset else {
            println!("[CFG] Flash save failed: no NVS sector offset");
            return false;
        };
        cfg.build_id = current_build_id;
        let buf = cfg.encode();
        let ok = self.flash.write(off, &buf).is_ok();
        println!(
            "[CFG] Flash save ok={ok} (build_id={current_build_id}, ssid='{}', city='{}', lat={}, lon={})",
            cfg.ssid_str(),
            cfg.city_str(),
            cfg.lat_e4,
            cfg.lon_e4
        );
        ok
    }
}
