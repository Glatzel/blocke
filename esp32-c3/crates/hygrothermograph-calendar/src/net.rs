//! Real Wi-Fi networking for `hygrothermograph-calendar`:
//! - Station mode: SNTP (`ntp.aliyun.com` / fallback IP) + Open-Meteo geocoding
//!   & forecast over plain HTTP port 80.
//! - Access Point mode (`NuanJu` / `12345678`): DHCPv4 server (`:67`) + Captive
//!   Portal DNS responder (`:53`) + UTF-8 Chinese HTTP config portal (`:80`).

use alloc::format;
use alloc::string::String;
use alloc::vec::Vec;
use core::cell::RefCell;
use core::fmt::Write as _;

use critical_section::Mutex;
use embassy_net::tcp::TcpSocket;
use embassy_net::udp::{PacketMetadata, UdpSocket};
use embassy_net::{IpAddress, IpEndpoint, Ipv4Address, Stack};
use embassy_time::{Duration, Timer, with_timeout};
use esp_println::println;
use esp_radio::wifi::ap::AccessPointConfig;
use esp_radio::wifi::scan::{ScanConfig, ScanTypeConfig};
use esp_radio::wifi::sta::{ScanMethod, StationConfig};
use esp_radio::wifi::{
    AuthenticationMethodConfig, Config as WifiConfig, ConnectionError, DisconnectReason,
    WifiController,
};

use crate::calendar::days_from_ymd;
use crate::config::{
    NTP_FALLBACK_IP, NTP_SERVER_HOST, SOFTAP_PASSWORD, SOFTAP_SSID, STA_TX_POWER_BAT,
    STA_TX_POWER_USB, WIFI_CONNECT_TIMEOUT_SECS, WIFI_DHCP_TIMEOUT_SECS,
};
use crate::storage::DeviceConfig;
use crate::ui::{DayForecast, PrecipAlert, SensorReading, WeatherData, wmo_kind};

include!(concat!(env!("OUT_DIR"), "/regions_gen.rs"));

const AP_IP: [u8; 4] = [192, 168, 4, 1];
const SUBNET_MASK: [u8; 4] = [255, 255, 255, 0];
const NTP_EPOCH_DELTA: i64 = 2_208_988_800; // 1900 -> 1970

pub struct SyncResult {
    pub unix_secs: Option<i64>,
    pub weather: Option<WeatherData>,
    pub config_updated: bool,
}

pub struct PortalSubmission {
    pub ssid: String,
    pub password: String,
    pub clear_pass: bool,
    pub city: String,
    pub lat_e4: i32,
    pub lon_e4: i32,
}

struct PortalShared {
    reading: SensorReading,
    scanned: Vec<(String, i8)>,
    saved_ssid: String,
    has_saved_pass: bool,
    saved_city: String,
    saved_lat_e4: i32,
    saved_lon_e4: i32,
    vbat_mv: u32,
    last_net_err: String,
    pending_sub: Option<PortalSubmission>,
}

static PORTAL_STATE: Mutex<RefCell<Option<PortalShared>>> = Mutex::new(RefCell::new(None));

/// Updates the snapshot rendered by concurrent HTTP portal workers.
#[allow(
    clippy::too_many_arguments,
    reason = "flat snapshot of portal UI state"
)]
pub fn update_portal_state(
    reading: SensorReading,
    scanned: &[(String, i8)],
    saved_ssid: &str,
    has_saved_pass: bool,
    saved_city: &str,
    saved_lat_e4: i32,
    saved_lon_e4: i32,
    vbat_mv: u32,
    last_net_err: &str,
) {
    critical_section::with(|cs| {
        let mut guard = PORTAL_STATE.borrow_ref_mut(cs);
        let pending_sub = guard.as_mut().and_then(|s| s.pending_sub.take());
        *guard = Some(PortalShared {
            reading,
            scanned: scanned.to_vec(),
            saved_ssid: String::from(saved_ssid),
            has_saved_pass,
            saved_city: String::from(saved_city),
            saved_lat_e4,
            saved_lon_e4,
            vbat_mv,
            last_net_err: String::from(last_net_err),
            pending_sub,
        });
    });
}

/// Takes a pending `POST /save` submission produced by any HTTP portal worker.
pub fn take_portal_submission() -> Option<PortalSubmission> {
    critical_section::with(|cs| {
        PORTAL_STATE
            .borrow_ref_mut(cs)
            .as_mut()
            .and_then(|s| s.pending_sub.take())
    })
}

pub fn build_sta_config(ssid: &str, pass: &str) -> Result<WifiConfig, ()> {
    let ssid_val = ssid.try_into().map_err(|_| ())?;
    let auth = if pass.is_empty() {
        AuthenticationMethodConfig::Open
    } else {
        AuthenticationMethodConfig::WpaWpa2Personal(pass.try_into().map_err(|_| ())?)
    };
    Ok(WifiConfig::Station(
        StationConfig::default()
            .with_ssid(ssid_val)
            .with_scan_method(ScanMethod::AllChannels)
            .with_failure_retry_cnt(5)
            .with_authentication(auth),
    ))
}

pub fn build_ap_config() -> WifiConfig {
    let ssid_val = SOFTAP_SSID.try_into().expect("SOFTAP_SSID valid");
    let pass_val = SOFTAP_PASSWORD.try_into().expect("SOFTAP_PASSWORD valid");
    WifiConfig::AccessPoint(
        AccessPointConfig::default()
            .with_ssid(ssid_val)
            .with_channel(6)
            .with_authentication(AuthenticationMethodConfig::Wpa2Personal(pass_val)),
    )
}

/// Scans nearby `2.4 GHz` Wi-Fi networks before starting SoftAP so users can
/// tap their SSID instead of typing it manually.
pub async fn scan_nearby_ssids(wifi: &mut WifiController<'_>) -> Vec<(String, i8)> {
    let sta_cfg = WifiConfig::Station(StationConfig::default());
    if wifi.set_config(&sta_cfg).is_err() {
        println!("[AP] scan set_config failed");
        return Vec::new();
    }
    let _ = wifi.set_max_tx_power(STA_TX_POWER_BAT[0]);

    let scan_cfg = ScanConfig::default()
        .with_max(15)
        .with_scan_type(ScanTypeConfig::Active {
            min: esp_hal::time::Duration::from_millis(80),
            max: esp_hal::time::Duration::from_millis(150),
        });
    let Ok(Ok(aps)) = with_timeout(Duration::from_secs(8), wifi.scan_async(&scan_cfg)).await else {
        println!("[AP] Wi-Fi scan timed out or failed");
        return Vec::new();
    };

    let mut out: Vec<(String, i8)> = Vec::new();
    for ap in aps {
        let name = ap.ssid.as_str().trim();
        if name.is_empty() {
            continue;
        }
        println!(
            "[AP]   AP '{}' rssi={} ch={} auth={:?}",
            name, ap.signal_strength, ap.channel, ap.auth_method
        );
        if let Some(existing) = out.iter_mut().find(|(s, _)| s == name) {
            if ap.signal_strength > existing.1 {
                existing.1 = ap.signal_strength;
            }
        } else {
            out.push((String::from(name), ap.signal_strength));
        }
    }
    out.sort_by_key(|a| core::cmp::Reverse(a.1));
    out.truncate(8);
    println!("[AP] Scanned {} nearby 2.4G Wi-Fi APs", out.len());
    out
}

async fn safe_disconnect(wifi: &mut WifiController<'_>) {
    let _ = with_timeout(Duration::from_secs(2), wifi.disconnect_async()).await;
}

/// Starts Wi-Fi STA, connects, syncs SNTP + Open-Meteo, and cleanly stops
/// Wi-Fi.
pub async fn sync_network_once(
    wifi: &mut WifiController<'_>,
    stack: Stack<'_>,
    cfg: &mut DeviceConfig,
    on_battery: bool,
) -> Result<SyncResult, &'static str> {
    println!(
        "[NET] free_heap={} B, on_battery={on_battery}",
        esp_alloc::HEAP.free()
    );
    let sta_cfg = build_sta_config(cfg.ssid_str(), cfg.pass_str()).map_err(|_| "wifi_cfg")?;
    wifi.set_config(&sta_cfg).map_err(|e| {
        println!("[NET] sta set_config failed: {e:?}");
        "wifi_cfg"
    })?;
    let steps: &[i8] = if on_battery {
        &STA_TX_POWER_BAT
    } else {
        &STA_TX_POWER_USB
    };
    let _ = wifi.set_max_tx_power(steps[0]);
    // Allow VSYS / 3V3 rail to settle after PHY init before TX bursts (battery
    // mode).
    Timer::after_millis(200).await;
    println!(
        "[NET] Connecting STA to '{}' (pw_len={})...",
        cfg.ssid_str(),
        cfg.pass_str().len()
    );

    let mut connected = false;
    let mut last_err: &'static str = "wifi_conn";
    for (idx, &tx_pwr) in steps.iter().enumerate() {
        let attempt = idx + 1;
        if let Err(e) = wifi.set_max_tx_power(tx_pwr) {
            println!("[NET] set_max_tx_power({tx_pwr}) err: {e:?}");
        }
        println!(
            "[NET] STA attempt {attempt}/{} (tx_pwr={tx_pwr})",
            steps.len()
        );
        let connect_res = with_timeout(
            Duration::from_secs(WIFI_CONNECT_TIMEOUT_SECS),
            wifi.connect_async(),
        )
        .await;
        match connect_res {
            Ok(Ok(info)) => {
                println!(
                    "[NET] STA connected (attempt {attempt}, tx_pwr={tx_pwr}, ch={}, auth={:?})",
                    info.channel, info.authmode
                );
                let link_ok = with_timeout(Duration::from_secs(5), stack.wait_link_up())
                    .await
                    .is_ok();
                let ip_ok = with_timeout(
                    Duration::from_secs(WIFI_DHCP_TIMEOUT_SECS),
                    stack.wait_config_up(),
                )
                .await
                .is_ok();
                if ip_ok {
                    connected = true;
                    break;
                }
                println!(
                    "[NET] DHCP timeout (attempt {attempt}, tx_pwr={tx_pwr}, link_before={link_ok}, link_after={})",
                    stack.is_link_up()
                );
                last_err = "dhcp";
                safe_disconnect(wifi).await;
                Timer::after_millis(300).await;
            }
            Ok(Err(e)) => {
                println!("[NET] STA connect error (attempt {attempt}, tx_pwr={tx_pwr}): {e:?}");
                last_err = match e {
                    ConnectionError::Failed(info) => match info.reason {
                        DisconnectReason::NoAccessPointFound => "no_ap",
                        DisconnectReason::FourWayHandshakeTimeout
                        | DisconnectReason::HandshakeTimeout => "4way_to",
                        DisconnectReason::AuthenticationFailed
                        | DisconnectReason::AuthenticationExpired => "auth_fail",
                        DisconnectReason::MicFailure => "mic_err",
                        DisconnectReason::NoAccessPointFoundWithCompatibleSecurity
                        | DisconnectReason::NoAccessPointFoundInAuthmodeThreshold => "sec_err",
                        DisconnectReason::AssociationFailed
                        | DisconnectReason::AssociationNotAuthenticated => "assoc",
                        DisconnectReason::BeaconTimeout | DisconnectReason::Timeout => "wifi_to",
                        _ => "wifi_conn",
                    },
                    _ => "wifi_err",
                };
                Timer::after_millis(300).await;
            }
            Err(_) => {
                println!("[NET] STA connect timeout (attempt {attempt}, tx_pwr={tx_pwr})");
                last_err = "conn_to";
                safe_disconnect(wifi).await;
                Timer::after_millis(300).await;
            }
        }
    }
    if !connected {
        safe_disconnect(wifi).await;
        return Err(last_err);
    }

    if let Some(v4) = stack.config_v4() {
        println!("[NET] IP: {} | DNS: {:?}", v4.address, v4.dns_servers);
    }

    // 1. SNTP time sync.
    let mut unix_secs = sync_sntp(stack).await;
    if let Some(ts) = unix_secs {
        println!("[NET] SNTP synced: unix={ts}");
    } else {
        println!("[NET] SNTP failed, will fall back to API time");
    }

    // 2. Geocode manual city / "市 区" / "lat,lon" input if coordinates unset.
    let mut config_updated = false;
    if cfg.lat_e4 == 0 && cfg.lon_e4 == 0 {
        if let Some((lat, lon)) = fetch_geocode(stack, cfg.city_str()).await {
            println!(
                "[NET] Geocoded '{}' -> lat={lat}, lon={lon}",
                cfg.city_str()
            );
            cfg.lat_e4 = lat;
            cfg.lon_e4 = lon;
            config_updated = true;
        } else {
            println!("[NET] Geocode failed for '{}'", cfg.city_str());
            safe_disconnect(wifi).await;
            return Err("geocode");
        }
    }

    // 3. Open-Meteo forecast.
    let weather = if cfg.lat_e4 != 0 || cfg.lon_e4 != 0 {
        let (w, api_ts) = fetch_weather(stack, cfg.lat_e4, cfg.lon_e4).await;
        if unix_secs.is_none() {
            unix_secs = api_ts;
        }
        w
    } else {
        None
    };

    safe_disconnect(wifi).await;
    println!("[NET] STA disconnected (radio idle)");

    if unix_secs.is_none() && weather.is_none() {
        println!("[NET] Wi-Fi+DHCP OK, but SNTP & weather transiently unavailable");
    }

    Ok(SyncResult {
        unix_secs,
        weather,
        config_updated,
    })
}

async fn resolve_ipv4(stack: Stack<'_>, host: &str) -> Option<Ipv4Address> {
    if let Ok(res) = with_timeout(
        Duration::from_secs(5),
        stack.dns_query(host, embassy_net::dns::DnsQueryType::A),
    )
    .await
        && let Ok(addrs) = res
        && let Some(IpAddress::Ipv4(ip)) = addrs.first()
    {
        return Some(*ip);
    }
    None
}

async fn sync_sntp(stack: Stack<'_>) -> Option<i64> {
    let primary = resolve_ipv4(stack, NTP_SERVER_HOST)
        .await
        .unwrap_or(Ipv4Address::from_octets(NTP_FALLBACK_IP));
    let aliyun = Ipv4Address::from_octets(NTP_FALLBACK_IP);
    let tencent = Ipv4Address::new(119, 28, 183, 184);

    let mut servers = [primary, aliyun, tencent];
    let mut rx_meta = [PacketMetadata::EMPTY; 2];
    let mut tx_meta = [PacketMetadata::EMPTY; 2];
    let mut rx_buf = [0u8; 64];
    let mut tx_buf = [0u8; 64];
    let mut sock = UdpSocket::new(stack, &mut rx_meta, &mut rx_buf, &mut tx_meta, &mut tx_buf);
    sock.bind(0).ok()?;

    let mut pkt = [0u8; 48];
    pkt[0] = 0x1B; // LI=0, VN=3, Mode=3 (client)

    // Deduplicate consecutive identical IP if DNS resolved to the same fallback
    // IP.
    if servers[1] == servers[0] {
        servers[1] = tencent;
    }

    for (idx, ip) in servers.iter().enumerate() {
        if idx == 2 && servers[2] == servers[1] {
            break;
        }
        let ep = IpEndpoint::new(IpAddress::Ipv4(*ip), 123);
        if sock.send_to(&pkt, ep).await.is_err() {
            println!("[NET] SNTP send failed: {ip}");
            continue;
        }
        let mut resp = [0u8; 48];
        match with_timeout(Duration::from_secs(3), sock.recv_from(&mut resp)).await {
            Ok(Ok((n, _))) if n >= 48 => {
                let secs_1900 = u32::from_be_bytes([resp[40], resp[41], resp[42], resp[43]]) as i64;
                let unix = secs_1900 - NTP_EPOCH_DELTA;
                if unix > 1_700_000_000 {
                    println!("[NET] SNTP OK from {ip}");
                    return Some(unix);
                }
            }
            _ => println!("[NET] SNTP timeout from {ip}"),
        }
    }
    None
}

async fn write_all(sock: &mut TcpSocket<'_>, mut data: &[u8]) -> Result<(), ()> {
    while !data.is_empty() {
        let n = sock.write(data).await.map_err(|_| ())?;
        if n == 0 {
            return Err(());
        }
        data = &data[n..];
    }
    Ok(())
}

async fn http_get(stack: Stack<'_>, host: &str, path: &str) -> Option<String> {
    let Some(ip) = resolve_ipv4(stack, host).await else {
        println!("[NET] DNS failed for {host}");
        return None;
    };
    println!("[NET] HTTP GET http://{host} ({ip})");
    let mut rx_buf = alloc::vec![0u8; 2048];
    let mut tx_buf = alloc::vec![0u8; 512];
    let mut sock = TcpSocket::new(stack, &mut rx_buf, &mut tx_buf);
    sock.set_timeout(Some(Duration::from_secs(8)));

    let ep = IpEndpoint::new(IpAddress::Ipv4(ip), 80);
    match with_timeout(Duration::from_secs(10), sock.connect(ep)).await {
        Ok(Ok(())) => {}
        Ok(Err(e)) => {
            println!("[NET] TCP connect failed: {host}:80 ({e:?})");
            return None;
        }
        Err(_) => {
            println!("[NET] TCP connect timeout: {host}:80");
            return None;
        }
    }

    let req = format!(
        "GET {path} HTTP/1.0\r\nHost: {host}\r\nUser-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n"
    );
    let mut raw = Vec::<u8>::with_capacity(2560);
    let io_res = with_timeout(Duration::from_secs(12), async {
        write_all(&mut sock, req.as_bytes()).await.ok()?;
        sock.flush().await.ok()?;

        let mut chunk = [0u8; 512];
        let mut header_end: Option<usize> = None;
        let mut content_len: Option<usize> = None;
        loop {
            match sock.read(&mut chunk).await {
                Ok(0) => break,
                Ok(n) => {
                    if raw.len() + n > 6144 {
                        break;
                    }
                    raw.extend_from_slice(&chunk[..n]);
                    if header_end.is_none()
                        && let Ok(s) = core::str::from_utf8(&raw)
                        && let Some(pos) = s.find("\r\n\r\n")
                    {
                        header_end = Some(pos + 4);
                        let cl = parse_content_length(&s[..pos]);
                        if cl > 0 {
                            content_len = Some(cl);
                        }
                    }
                    if let (Some(hend), Some(cl)) = (header_end, content_len)
                        && raw.len() >= hend + cl
                    {
                        break;
                    }
                }
                Err(_) => break,
            }
        }
        Some(())
    })
    .await;
    sock.close();
    if io_res.is_err() || !matches!(io_res, Ok(Some(()))) {
        println!("[NET] HTTP timeout/error from {host}");
        return None;
    }
    println!("[NET] HTTP recv {} bytes from {host}", raw.len());

    let s = String::from_utf8(raw).ok()?;
    let status_line = s.lines().next().unwrap_or("");
    if !status_line.contains(" 200 ") {
        println!("[NET] HTTP non-200 from {host}: {status_line}");
        return None;
    }
    if let Some(pos) = s.find("\r\n\r\n") {
        Some(String::from(&s[pos + 4..]))
    } else {
        Some(s)
    }
}

fn url_encode_into(s: &str, out: &mut String) {
    const HEX: &[u8; 16] = b"0123456789ABCDEF";
    for &b in s.as_bytes() {
        if b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.' | b'~') {
            out.push(b as char);
        } else {
            out.push('%');
            out.push(HEX[(b >> 4) as usize] as char);
            out.push(HEX[(b & 0x0F) as usize] as char);
        }
    }
}

fn parse_coord_e4(s: &str) -> Option<i32> {
    let s = s.trim();
    let (neg, rest) = if let Some(r) = s.strip_prefix('-') {
        (true, r)
    } else {
        (false, s)
    };
    let mut it = rest.split('.');
    let whole: i32 = it.next()?.parse().ok()?;
    let mut frac = 0i32;
    if let Some(f) = it.next() {
        let mut mul = 1000i32;
        for b in f.bytes().take(4) {
            if !b.is_ascii_digit() {
                break;
            }
            frac += i32::from(b - b'0') * mul;
            mul /= 10;
        }
    }
    let v = whole * 10_000 + frac;
    Some(if neg { -v } else { v })
}

fn find_json_string<'a>(json: &'a str, key: &str) -> Option<&'a str> {
    let pat = format!("\"{key}\":\"");
    let start = json.find(&pat)? + pat.len();
    let rest = &json[start..];
    let end = rest.find('"')?;
    Some(&rest[..end])
}

fn find_json_number_str<'a>(json: &'a str, key: &str) -> Option<&'a str> {
    let pat = format!("\"{key}\":");
    let start = json.find(&pat)? + pat.len();
    let rest = json[start..].trim_start();
    let end = rest
        .find(|c: char| !(c.is_ascii_digit() || c == '-' || c == '.'))
        .unwrap_or(rest.len());
    if end == 0 { None } else { Some(&rest[..end]) }
}

fn find_json_array_slice<'a>(json: &'a str, key: &str) -> Option<&'a str> {
    let pat = format!("\"{key}\":[");
    let start = json.find(&pat)? + pat.len();
    let rest = &json[start..];
    let end = rest.find(']')?;
    Some(&rest[..end])
}

fn parse_f32_round_i8(s: &str) -> i8 {
    let s = s.trim();
    let (neg, rest) = if let Some(r) = s.strip_prefix('-') {
        (true, r)
    } else {
        (false, s)
    };
    let mut it = rest.split('.');
    let whole: i32 = it.next().and_then(|x| x.parse().ok()).unwrap_or(0);
    let tenth: i32 = it
        .next()
        .and_then(|f| f.bytes().next())
        .filter(|b| b.is_ascii_digit())
        .map(|b| i32::from(b - b'0'))
        .unwrap_or(0);
    let rounded = whole + if tenth >= 5 { 1 } else { 0 };
    let val = if neg { -rounded } else { rounded };
    val.clamp(-50, 60) as i8
}

fn parse_iso_beijing_to_unix(s: &str) -> Option<i64> {
    // Format: "2026-12-29T19:30"
    if s.len() < 16 {
        return None;
    }
    let y: u16 = s[0..4].parse().ok()?;
    let m: u8 = s[5..7].parse().ok()?;
    let d: u8 = s[8..10].parse().ok()?;
    let hh: i64 = s[11..13].parse().ok()?;
    let mm: i64 = s[14..16].parse().ok()?;
    let days = i64::from(days_from_ymd(y, m, d));
    Some(days * 86_400 + hh * 3_600 + mm * 60 - 8 * 3_600)
}

fn strip_admin_suffix(s: &str) -> &str { s.trim_end_matches(['省', '市', '区', '县', '镇']) }

fn parse_direct_lat_lon(input: &str) -> Option<(i32, i32)> {
    let (a, b) = input.split_once(',').or_else(|| input.split_once('，'))?;
    let lat = parse_coord_e4(a)?;
    let lon = parse_coord_e4(b)?;
    if (-900_000..=900_000).contains(&lat) && (-1_800_000..=1_800_000).contains(&lon) {
        Some((lat, lon))
    } else {
        None
    }
}

fn pick_geocode_match(body: &str, filter_hint: Option<&str>) -> Option<(i32, i32)> {
    let arr = find_json_array_slice(body, "results")?;
    let hint = filter_hint
        .map(strip_admin_suffix)
        .filter(|s| !s.is_empty());

    let mut first: Option<(i32, i32)> = None;
    for obj in arr.split("},{") {
        let Some(lat) = find_json_number_str(obj, "latitude").and_then(parse_coord_e4) else {
            continue;
        };
        let Some(lon) = find_json_number_str(obj, "longitude").and_then(parse_coord_e4) else {
            continue;
        };
        if first.is_none() {
            first = Some((lat, lon));
        }
        if let Some(h) = hint {
            let a1 = find_json_string(obj, "admin1").unwrap_or("");
            let a2 = find_json_string(obj, "admin2").unwrap_or("");
            if a1.contains(h) || a2.contains(h) {
                return Some((lat, lon));
            }
        }
    }
    first
}

/// Resolves manual location input supporting 3 formats:
/// 1. Direct coordinates: `30.2741,120.1551` (or fullwidth comma `，`)
/// 2. Two-part `省/市 区/县`: e.g. `北京 海淀区` or `上海 浦东新区`
/// 3. Single city/district name: e.g. `北京市`, `济南`, `深圳`
async fn fetch_geocode(stack: Stack<'_>, raw_input: &str) -> Option<(i32, i32)> {
    let input = raw_input.trim();
    if input.is_empty() {
        return None;
    }
    if let Some(coords) = parse_direct_lat_lon(input) {
        return Some(coords);
    }

    let mut parts = input.split_whitespace();
    let p1 = parts.next()?;
    let p2 = parts.next();
    let (query, hint) = match p2 {
        Some(district) => (district, Some(p1)),
        None => (p1, None),
    };

    let stripped = strip_admin_suffix(query);
    let candidates = if !stripped.is_empty() && stripped != query {
        [query, stripped]
    } else {
        [query, ""]
    };

    for q in candidates {
        if q.is_empty() {
            continue;
        }
        let mut enc = String::new();
        url_encode_into(q, &mut enc);
        let path = format!("/v1/search?name={enc}&count=10&language=zh&countryCode=CN");
        if let Some(body) = http_get(stack, "geocoding-api.open-meteo.com", &path).await
            && let Some(coords) = pick_geocode_match(&body, hint)
        {
            return Some(coords);
        }
    }
    None
}

fn format_coord_e4(v: i32, out: &mut String) {
    let sign = if v < 0 { "-" } else { "" };
    let abs = v.unsigned_abs();
    let _ = write!(out, "{sign}{}.{:04}", abs / 10_000, abs % 10_000);
}

async fn fetch_weather(
    stack: Stack<'_>,
    lat_e4: i32,
    lon_e4: i32,
) -> (Option<WeatherData>, Option<i64>) {
    let mut lat_s = String::new();
    let mut lon_s = String::new();
    format_coord_e4(lat_e4, &mut lat_s);
    format_coord_e4(lon_e4, &mut lon_s);

    let path = format!(
        "/v1/forecast?latitude={lat_s}&longitude={lon_s}&current=weather_code&hourly=precipitation,weather_code&daily=weather_code,temperature_2m_max,temperature_2m_min&forecast_days=4&forecast_hours=8&timezone=Asia%2FShanghai"
    );
    let mut body_opt = None;
    for attempt in 1u8..=2u8 {
        if let Some(b) = http_get(stack, "api.open-meteo.com", &path).await {
            body_opt = Some(b);
            break;
        }
        println!("[NET] Open-Meteo attempt {attempt}/2 failed");
        if attempt < 2 {
            Timer::after_millis(500).await;
        }
    }
    let Some(body) = body_opt else {
        println!("[NET] Open-Meteo HTTP GET failed");
        return (None, None);
    };

    // Backup clock from "current":{"time":"YYYY-MM-DDTHH:MM"
    let api_ts = body.find("\"current\":").and_then(|i| {
        let sub = &body[i..];
        let tk = sub.find("\"time\":\"")? + 8;
        parse_iso_beijing_to_unix(&sub[tk..])
    });

    let current_wmo = body
        .find("\"current\":")
        .and_then(|i| find_json_number_str(&body[i..], "weather_code"))
        .and_then(|s| s.parse::<u8>().ok())
        .unwrap_or(2);

    // Hourly precipitation alert (next 6 hours).
    let mut precip_alert = None;
    if let Some(hourly_pos) = body.find("\"hourly\":") {
        let hsub = &body[hourly_pos..];
        let p_arr = find_json_array_slice(hsub, "precipitation");
        let w_arr = find_json_array_slice(hsub, "weather_code");
        if let (Some(pa), Some(wa)) = (p_arr, w_arr) {
            let mut p_it = pa.split(',');
            let mut w_it = wa.split(',');
            for hr in 0u8..=6u8 {
                let ps = p_it.next().unwrap_or("0").trim();
                let ws = w_it.next().unwrap_or("0").trim();
                let has_precip = !matches!(ps, "0" | "0.0" | "0.00" | "null" | "");
                let code = ws.parse::<u8>().unwrap_or(0);
                let is_wet = matches!(
                    wmo_kind(code),
                    crate::ui::WeatherKind::Rain | crate::ui::WeatherKind::Snow
                );
                if has_precip || is_wet {
                    precip_alert = Some(PrecipAlert {
                        hours_ahead: hr,
                        wmo_code: if is_wet { code } else { 61 },
                    });
                    break;
                }
            }
        }
    }

    // 4-day daily forecast.
    let mut days = [DayForecast {
        wmo_code: current_wmo,
        high_c: 0,
        low_c: 0,
    }; 4];
    if let Some(daily_pos) = body.find("\"daily\":") {
        let dsub = &body[daily_pos..];
        if let (Some(w_arr), Some(hi_arr), Some(lo_arr)) = (
            find_json_array_slice(dsub, "weather_code"),
            find_json_array_slice(dsub, "temperature_2m_max"),
            find_json_array_slice(dsub, "temperature_2m_min"),
        ) {
            let mut wi = w_arr.split(',');
            let mut hi = hi_arr.split(',');
            let mut li = lo_arr.split(',');
            for slot in &mut days {
                let wc = wi
                    .next()
                    .and_then(|s| s.trim().parse::<u8>().ok())
                    .unwrap_or(2);
                let h = hi.next().map(parse_f32_round_i8).unwrap_or(0);
                let l = li.next().map(parse_f32_round_i8).unwrap_or(0);
                *slot = DayForecast {
                    wmo_code: wc,
                    high_c: h,
                    low_c: l,
                };
            }
        }
    }

    println!(
        "[NET] Weather OK: wmo={current_wmo}, d0={}..{}C, alert={:?}",
        days[0].low_c, days[0].high_c, precip_alert
    );
    (
        Some(WeatherData {
            current_wmo,
            precip_alert,
            days,
        }),
        api_ts,
    )
}

// ============================================================================
// SoftAP Captive Portal: DHCPv4 (:67) + DNS (:53) + HTTP (:80)
// ============================================================================

/// Minimal RFC 2131 DHCPv4 server handing out `192.168.4.10..30`.
pub async fn dhcp_server_task(stack: Stack<'_>) -> ! {
    let mut rx_meta = [PacketMetadata::EMPTY; 4];
    let mut tx_meta = [PacketMetadata::EMPTY; 4];
    let mut rx_buf = [0u8; 576];
    let mut tx_buf = [0u8; 576];
    let mut sock = UdpSocket::new(stack, &mut rx_meta, &mut rx_buf, &mut tx_meta, &mut tx_buf);
    let _ = sock.bind(67);
    let mut next_host: u8 = 10;

    loop {
        let mut pkt = [0u8; 576];
        let Ok((n, _src)) = sock.recv_from(&mut pkt).await else {
            Timer::after_millis(50).await;
            continue;
        };
        if n < 240 || pkt[0] != 1 || &pkt[236..240] != b"\x63\x82\x53\x63" {
            continue;
        }
        // Parse option 53 (DHCP message type) and option 50 (Requested IP).
        let mut msg_type = 0u8;
        let mut req_ip: Option<[u8; 4]> = None;
        let mut i = 240usize;
        while i < n {
            let opt = pkt[i];
            if opt == 255 {
                break;
            }
            if opt == 0 {
                i += 1;
                continue;
            }
            if i + 1 >= n {
                break;
            }
            let len = pkt[i + 1] as usize;
            if opt == 53 && len == 1 && i + 2 < n {
                msg_type = pkt[i + 2];
            } else if opt == 50 && len == 4 && i + 5 < n {
                req_ip = Some([pkt[i + 2], pkt[i + 3], pkt[i + 4], pkt[i + 5]]);
            }
            i += 2 + len;
        }
        let reply_type = match msg_type {
            1 => 2u8, // DISCOVER -> OFFER
            3 => 5u8, // REQUEST  -> ACK
            _ => continue,
        };

        let offered = match req_ip {
            Some(ip)
                if ip[0] == 192 && ip[1] == 168 && ip[2] == 4 && (2..=250).contains(&ip[3]) =>
            {
                ip
            }
            _ => {
                let ip = [192, 168, 4, next_host];
                if msg_type == 3 {
                    next_host = if next_host >= 30 { 10 } else { next_host + 1 };
                }
                ip
            }
        };
        let label = if reply_type == 2 { "OFFER" } else { "ACK" };
        println!(
            "[AP] DHCP {label} -> {}.{}.{}.{}",
            offered[0], offered[1], offered[2], offered[3]
        );

        let mut resp = [0u8; 300];
        resp[0] = 2; // BOOTREPLY
        resp[1] = 1; // Ethernet
        resp[2] = 6; // MAC len
        resp[4..8].copy_from_slice(&pkt[4..8]); // XID
        resp[10..12].copy_from_slice(&[0x80, 0x00]); // Broadcast flag
        resp[16..20].copy_from_slice(&offered); // yiaddr
        resp[20..24].copy_from_slice(&AP_IP); // siaddr
        resp[28..44].copy_from_slice(&pkt[28..44]); // chaddr
        resp[236..240].copy_from_slice(b"\x63\x82\x53\x63");

        let mut p = 240usize;
        // Opt 53: msg type
        resp[p..p + 3].copy_from_slice(&[53, 1, reply_type]);
        p += 3;
        // Opt 54: server ID
        resp[p..p + 2].copy_from_slice(&[54, 4]);
        resp[p + 2..p + 6].copy_from_slice(&AP_IP);
        p += 6;
        // Opt 51: lease time (1 hour)
        resp[p..p + 6].copy_from_slice(&[51, 4, 0, 0, 0x0E, 0x10]);
        p += 6;
        // Opt 1: subnet mask
        resp[p..p + 2].copy_from_slice(&[1, 4]);
        resp[p + 2..p + 6].copy_from_slice(&SUBNET_MASK);
        p += 6;
        // Opt 3: router
        resp[p..p + 2].copy_from_slice(&[3, 4]);
        resp[p + 2..p + 6].copy_from_slice(&AP_IP);
        p += 6;
        // Opt 6: DNS server
        resp[p..p + 2].copy_from_slice(&[6, 4]);
        resp[p + 2..p + 6].copy_from_slice(&AP_IP);
        p += 6;
        resp[p] = 255;
        p += 1;

        let bcast = IpEndpoint::new(IpAddress::Ipv4(Ipv4Address::BROADCAST), 68);
        let _ = sock.send_to(&resp[..p], bcast).await;
    }
}

/// Captive Portal DNS responder: answers every A query with `192.168.4.1`.
pub async fn dns_server_task(stack: Stack<'_>) -> ! {
    let mut rx_meta = [PacketMetadata::EMPTY; 4];
    let mut tx_meta = [PacketMetadata::EMPTY; 4];
    let mut rx_buf = [0u8; 512];
    let mut tx_buf = [0u8; 512];
    let mut sock = UdpSocket::new(stack, &mut rx_meta, &mut rx_buf, &mut tx_meta, &mut tx_buf);
    let _ = sock.bind(53);

    loop {
        let mut pkt = [0u8; 512];
        let Ok((n, src)) = sock.recv_from(&mut pkt).await else {
            Timer::after_millis(50).await;
            continue;
        };
        if n < 12 {
            continue;
        }
        // Skip question name.
        let mut qend = 12usize;
        while qend < n && pkt[qend] != 0 {
            qend += 1 + usize::from(pkt[qend]);
        }
        qend += 5; // null byte + QTYPE(2) + QCLASS(2)
        if qend > n || qend + 16 > pkt.len() {
            continue;
        }
        let mut resp = [0u8; 512];
        resp[..qend].copy_from_slice(&pkt[..qend]);
        resp[2] = 0x81; // QR=1, RD=1
        resp[3] = 0x80; // RA=1
        resp[4..6].copy_from_slice(&[0, 1]); // QDCOUNT=1
        resp[6..8].copy_from_slice(&[0, 1]); // ANCOUNT=1
        resp[8..12].copy_from_slice(&[0, 0, 0, 0]);
        // Answer pointing to name at offset 12.
        resp[qend..qend + 12].copy_from_slice(&[
            0xC0, 0x0C, // name pointer
            0x00, 0x01, // TYPE A
            0x00, 0x01, // CLASS IN
            0x00, 0x00, 0x00, 0x3C, // TTL 60s
            0x00, 0x04, // RDLENGTH 4
        ]);
        resp[qend + 12..qend + 16].copy_from_slice(&AP_IP);
        let _ = sock.send_to(&resp[..qend + 16], src).await;
    }
}

fn url_decode(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out = Vec::<u8>::with_capacity(bytes.len());
    let mut i = 0usize;
    while i < bytes.len() {
        match bytes[i] {
            b'+' => {
                out.push(b' ');
                i += 1;
            }
            b'%' if i + 2 < bytes.len() => {
                let hi = char::from(bytes[i + 1]).to_digit(16);
                let lo = char::from(bytes[i + 2]).to_digit(16);
                if let (Some(h), Some(l)) = (hi, lo) {
                    out.push(((h << 4) | l) as u8);
                    i += 3;
                } else {
                    out.push(bytes[i]);
                    i += 1;
                }
            }
            b => {
                out.push(b);
                i += 1;
            }
        }
    }
    String::from_utf8(out).unwrap_or_default()
}

fn parse_form_submission(body: &str) -> Option<PortalSubmission> {
    let mut ssid = String::new();
    let mut password = String::new();
    let mut clear_pass = false;
    let mut city = String::new();
    let mut lat_e4: i32 = 0;
    let mut lon_e4: i32 = 0;
    for pair in body.split('&') {
        if let Some((k, v)) = pair.split_once('=') {
            let decoded = url_decode(v);
            match k {
                "ssid" => ssid = decoded,
                "password" => password = decoded,
                "clear_pass" => clear_pass = decoded == "1",
                "city" => city = decoded,
                "lat" => lat_e4 = parse_coord_e4(&decoded).unwrap_or(0),
                "lon" => lon_e4 = parse_coord_e4(&decoded).unwrap_or(0),
                _ => {}
            }
        }
    }
    if ssid.trim().is_empty() {
        None
    } else {
        Some(PortalSubmission {
            ssid: String::from(ssid.trim()),
            password,
            clear_pass,
            city: String::from(city.trim()),
            lat_e4,
            lon_e4,
        })
    }
}

fn escape_html(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&#39;"),
            _ => out.push(ch),
        }
    }
    out
}

#[allow(
    clippy::too_many_arguments,
    reason = "flat snapshot of portal UI state"
)]
fn portal_html(
    reading: SensorReading,
    scanned: &[(String, i8)],
    saved_ssid: &str,
    has_saved_pass: bool,
    saved_city: &str,
    saved_lat_e4: i32,
    saved_lon_e4: i32,
    vbat_mv: u32,
    last_net_err: &str,
) -> String {
    let temp = match reading.temp_tenths {
        Some(t10) => {
            let sign = if t10 < 0 { "-" } else { "" };
            let abs = t10.unsigned_abs();
            format!("{sign}{}.{}°C", abs / 10, abs % 10)
        }
        None => String::from("--.-°C"),
    };
    let rh = match reading.rh_pct {
        Some(r) => format!("{r}%"),
        None => String::from("--%"),
    };
    let pwr_str = if vbat_mv >= 2_500 {
        format!("电池 {}.{:02}V", vbat_mv / 1_000, (vbat_mv % 1_000) / 10)
    } else {
        String::from("USB供电")
    };
    let mut chips = String::new();
    if !scanned.is_empty() {
        chips.push_str("<div class='chips'>");
        for (name, rssi) in scanned {
            let esc = escape_html(name);
            let _ = write!(
                chips,
                "<button type='button' class='chip' onclick=\"document.getElementById('ssid').value=this.dataset.s\" data-s='{esc}'>{esc} <span>{rssi}dBm</span></button>"
            );
        }
        chips.push_str("</div>");
    }
    let prefill = escape_html(saved_ssid);
    let city_prefill = escape_html(saved_city);
    let err_esc = escape_html(last_net_err);
    let saved_info = if !saved_ssid.is_empty() {
        let pw_state = if has_saved_pass {
            "已存密码"
        } else {
            "无密码"
        };
        let err_part = if !last_net_err.is_empty() {
            format!(" · 上次失败：{err_esc}")
        } else {
            String::new()
        };
        format!(
            "<div class='meta'>已保存：{prefill}（{pw_state}） · {city_prefill}{err_part}</div>"
        )
    } else {
        String::new()
    };
    let pw_block = if has_saved_pass {
        "<input name='password' type='password' maxlength='64' placeholder='已保存密码（不修改请留空）'>\
         <label style='font-weight:400;font-size:13px;margin:4px 0 8px'>\
         <input type='checkbox' name='clear_pass' value='1' style='width:auto;margin:0 6px 0 0'>无密码网络（清除已存密码）</label>"
    } else {
        "<input name='password' type='password' maxlength='64' placeholder='无密码可留空'>"
    };
    let saved_lat_e2 = (saved_lat_e4 + if saved_lat_e4 >= 0 { 50 } else { -50 }) / 100;
    let saved_lon_e2 = (saved_lon_e4 + if saved_lon_e4 >= 0 { 50 } else { -50 }) / 100;
    format!(
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>\
         <meta name='viewport' content='width=device-width,initial-scale=1'>\
         <title>暖居配网</title><style>\
         body{{font-family:sans-serif;max-width:420px;margin:20px auto;padding:0 14px;background:#f7f7f5;color:#111}}\
         .card{{background:#fff;border:1px solid #ddd;border-radius:10px;padding:16px}}\
         h1{{font-size:19px;margin:0 0 6px}}label{{display:block;margin:12px 0 4px;font-weight:600;font-size:14px}}\
         input,select{{width:100%;box-sizing:border-box;padding:10px;font-size:16px;border:1px solid #bbb;border-radius:6px;background:#fff;margin-bottom:6px}}\
         .chips{{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 8px}}\
         .chip{{background:#f0f0ec;color:#111;border:1px solid #ccc;border-radius:16px;padding:6px 10px;font-size:13px;cursor:pointer}}\
         .chip span{{color:#666;font-size:11px}}\
         .submit{{margin-top:16px;width:100%;padding:12px;font-size:16px;background:#111;color:#fff;border:none;border-radius:6px}}\
         .meta{{font-size:13px;color:#555;margin-bottom:8px}}.hint{{font-size:12px;color:#666;margin-top:2px}}</style></head><body>\
         <div class='card'><h1>暖居温湿度计 · Wi-Fi 配网</h1>\
         <div class='meta'>当前室内：{temp} / {rh} · {pwr_str}</div>{saved_info}\
         <form method='POST' action='/save'>\
         <label>点击选择附近的 2.4GHz Wi-Fi</label>{chips}\
         <input id='ssid' name='ssid' value='{prefill}' placeholder='或手动输入隐藏网络名称' required maxlength='32'>\
         <label>Wi-Fi 密码</label>{pw_block}\
         <label>所在地区（省 / 市 / 区县）</label>\
         <input id='q' type='search' placeholder='快捷搜索区县，如：余杭 / 海淀 / 昆山'>\
         <div id='hits' class='chips'></div>\
         <select id='prov'></select><select id='city'></select><select id='dist'></select>\
         <div id='loc_info' class='hint'>正在加载全国区县数据...</div>\
         <input type='hidden' id='f_city' name='city' value='{city_prefill}'>\
         <input type='hidden' id='f_lat' name='lat' value='0'>\
         <input type='hidden' id='f_lon' name='lon' value='0'>\
         <button class='submit' type='submit'>保存并连接</button></form></div>\
         <script src='/regions.js'></script>\
         <script>(function(){{\
         var raw=window.CN_RAW||'';\
         if(!raw){{document.getElementById('loc_info').textContent='地区数据加载失败，请刷新页面';return;}}\
         var data=[],curP=null,curC=null,lines=raw.split('\\n');\
         for(var i=0;i<lines.length;i++){{\
         var ln=lines[i];if(!ln)continue;\
         if(ln.charAt(0)==='>'){{curP=[ln.slice(1),[]];data.push(curP);curC=null;}}\
         else if(ln.charAt(0)===':'){{curC=[ln.slice(1),[]];if(curP)curP[1].push(curC);}}\
         else{{var p=ln.split(',');if(curC&&p.length===3)curC[1].push([p[0],parseInt(p[1],10),parseInt(p[2],10)]);}}\
         }}\
         var sP=document.getElementById('prov'),sC=document.getElementById('city'),sD=document.getElementById('dist');\
         var fC=document.getElementById('f_city'),fA=document.getElementById('f_lat'),fO=document.getElementById('f_lon');\
         var info=document.getElementById('loc_info'),qEl=document.getElementById('q'),hits=document.getElementById('hits');\
         function fill(sel,arr){{sel.innerHTML='';for(var i=0;i<arr.length;i++){{var o=document.createElement('option');o.value=i;o.textContent=arr[i][0];sel.appendChild(o);}}}}\
         function syncOut(){{\
         var p=data[sP.value||0];if(!p)return;\
         var c=p[1][sC.value||0];if(!c)return;\
         var d=c[1][sD.value||0];if(!d)return;\
         var la=(d[1]/100).toFixed(2),lo=(d[2]/100).toFixed(2);\
         fC.value=d[0];fA.value=la;fO.value=lo;\
         info.textContent='已选：'+p[0]+' · '+c[0]+' · '+d[0]+' ('+la+'°N, '+lo+'°E)';\
         }}\
         function onP(){{var p=data[sP.value||0];if(!p)return;fill(sC,p[1]);onC();}}\
         function onC(){{var p=data[sP.value||0];var c=p&&p[1][sC.value||0];if(!c)return;fill(sD,c[1]);syncOut();}}\
         sP.onchange=onP;sC.onchange=onC;sD.onchange=syncOut;\
         fill(sP,data);\
         var sc='{city_prefill}',sla={saved_lat_e2},slo={saved_lon_e2},pi=0,ci=0,di=0,ok=false;\
         for(var a=0;a<data.length&&!ok;a++){{for(var b=0;b<data[a][1].length&&!ok;b++){{for(var e=0;e<data[a][1][b][1].length;e++){{\
         var dd=data[a][1][b][1][e];\
         if((sc&&dd[0]===sc&&(!sla||Math.abs(dd[1]-sla)<=2&&Math.abs(dd[2]-slo)<=2))){{pi=a;ci=b;di=e;ok=true;break;}}\
         }}}}}}\
         sP.value=pi;fill(sC,data[pi][1]);sC.value=ci;fill(sD,data[pi][1][ci][1]);sD.value=di;syncOut();\
         qEl.oninput=function(){{\
         var q=qEl.value.replace(/\\s+/g,'');hits.innerHTML='';if(!q)return;\
         var n=0;\
         for(var a=0;a<data.length&&n<6;a++){{var pv=data[a][0];\
         for(var b=0;b<data[a][1].length&&n<6;b++){{var cn=data[a][1][b][0];\
         for(var e=0;e<data[a][1][b][1].length&&n<6;e++){{var dn=data[a][1][b][1][e][0];\
         if((pv+cn+dn).indexOf(q)>=0){{\
         (function(ia,ib,ie,lbl){{\
         var btn=document.createElement('button');btn.type='button';btn.className='chip';btn.textContent=lbl;\
         btn.onclick=function(){{sP.value=ia;fill(sC,data[ia][1]);sC.value=ib;fill(sD,data[ia][1][ib][1]);sD.value=ie;syncOut();hits.innerHTML='';qEl.value='';}};\
         hits.appendChild(btn);\
         }})(a,b,e,cn===dn?pv+'·'+dn:cn+'·'+dn);n++;\
         }}}}}}}}\
         }};\
         }})();</script></body></html>"
    )
}

fn parse_content_length(headers: &str) -> usize {
    for line in headers.lines() {
        if let Some((k, v)) = line.split_once(':')
            && k.trim().eq_ignore_ascii_case("content-length")
            && let Ok(n) = v.trim().parse::<usize>()
        {
            return n;
        }
    }
    0
}

/// Persistent HTTP captive portal worker serving `/`, `/regions.js`,
/// `/favicon.ico`, and `POST /save`. Spawn multiple instances (`pool_size = 2`)
/// so phones can fetch `/` and `/regions.js` concurrently.
pub async fn http_portal_worker(stack: Stack<'_>) -> ! {
    let mut rx_buf = alloc::vec![0u8; 1024];
    let mut tx_buf = alloc::vec![0u8; 2048];
    let mut req = alloc::vec![0u8; 2560];

    loop {
        let mut sock = TcpSocket::new(stack, &mut rx_buf, &mut tx_buf);
        sock.set_timeout(Some(Duration::from_secs(10)));

        if sock.accept(80).await.is_err() {
            Timer::after_millis(50).await;
            continue;
        }

        // Read full HTTP headers + optional Content-Length body across multiple
        // TCP packets.
        let mut total = 0usize;
        let mut header_end: Option<usize> = None;
        let mut content_len = 0usize;

        let _ = with_timeout(Duration::from_secs(2), async {
            while total < req.len() {
                match sock.read(&mut req[total..]).await {
                    Ok(0) => break,
                    Ok(n) => {
                        total += n;
                        if header_end.is_none()
                            && let Ok(s) = core::str::from_utf8(&req[..total])
                            && let Some(pos) = s.find("\r\n\r\n")
                        {
                            header_end = Some(pos + 4);
                            content_len = parse_content_length(&s[..pos]);
                        }
                        if let Some(hend) = header_end
                            && total >= hend + content_len
                        {
                            break;
                        }
                    }
                    Err(_) => break,
                }
            }
        })
        .await;

        if total == 0 {
            sock.close();
            continue;
        }
        let text = core::str::from_utf8(&req[..total]).unwrap_or("");
        let first_line = text.lines().next().unwrap_or("");
        println!("[AP] HTTP: {first_line} (bytes={total}, cl={content_len})");

        if first_line.starts_with("GET /regions.js") {
            let hdr = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/javascript; charset=utf-8\r\nCache-Control: public, max-age=86400\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                REGIONS_JS.len()
            );
            let _ = write_all(&mut sock, hdr.as_bytes()).await;
            let _ = write_all(&mut sock, REGIONS_JS).await;
            let _ = sock.flush().await;
            Timer::after_millis(100).await;
            sock.close();
            continue;
        }

        if first_line.starts_with("GET /favicon.ico") {
            let _ = write_all(
                &mut sock,
                b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n",
            )
            .await;
            let _ = sock.flush().await;
            sock.close();
            continue;
        }

        if first_line.starts_with("POST /save") {
            let need = header_end.map(|hend| hend + content_len).unwrap_or(0);
            if header_end.is_none() || total < need {
                println!("[AP] POST /save truncated: total={total}, need={need}");
            }
            let body = header_end
                .and_then(|hend| core::str::from_utf8(&req[hend..total]).ok())
                .unwrap_or("");
            if let Some(sub) = parse_form_submission(body) {
                println!(
                    "[AP] Form parsed: ssid='{}', city='{}', lat={}, lon={}, pw_len={}",
                    sub.ssid,
                    sub.city,
                    sub.lat_e4,
                    sub.lon_e4,
                    sub.password.len()
                );
                let ok_html = "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>\
                               <meta name='viewport' content='width=device-width,initial-scale=1'></head>\
                               <body style='font-family:sans-serif;padding:32px;text-align:center'>\
                               <h2>已保存！正在连接 Wi-Fi...</h2>\
                               <p>连接成功后屏幕会自动同步时间与天气并返回主页。</p></body></html>";
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{ok_html}",
                    ok_html.len()
                );
                let _ = write_all(&mut sock, resp.as_bytes()).await;
                let _ = sock.flush().await;
                Timer::after_millis(250).await;
                sock.close();
                // Publish submission only AFTER closing the HTTP response
                // socket so main does not tear down SoftAP mid-flush.
                critical_section::with(|cs| {
                    if let Some(st) = PORTAL_STATE.borrow_ref_mut(cs).as_mut() {
                        st.pending_sub = Some(sub);
                    }
                });
                continue;
            }
            println!("[AP] POST /save parse failed (body_len={})", body.len());
        }

        let html = critical_section::with(|cs| {
            let guard = PORTAL_STATE.borrow_ref(cs);
            if let Some(st) = guard.as_ref() {
                portal_html(
                    st.reading,
                    &st.scanned,
                    &st.saved_ssid,
                    st.has_saved_pass,
                    &st.saved_city,
                    st.saved_lat_e4,
                    st.saved_lon_e4,
                    st.vbat_mv,
                    &st.last_net_err,
                )
            } else {
                portal_html(
                    SensorReading {
                        temp_tenths: None,
                        rh_pct: None,
                        battery_level: 0,
                    },
                    &[],
                    "",
                    false,
                    "",
                    0,
                    0,
                    0,
                    "",
                )
            }
        });
        let resp = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{html}",
            html.len()
        );
        let _ = write_all(&mut sock, resp.as_bytes()).await;
        let _ = sock.flush().await;
        Timer::after_millis(100).await;
        sock.close();
    }
}
