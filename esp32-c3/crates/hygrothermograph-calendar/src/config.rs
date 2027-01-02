// ============================================================================
// 用户可调时间、功耗与网络配置（修改后重新编译烧录即可生效）
// ============================================================================

/// 重新编译烧录新固件后是否自动清除 Flash 中旧的 Wi-Fi 配置（默认
/// false，保留已配网信息；长按左键可随时重配）。
pub const CLEAR_CONFIG_ON_REFLASH: bool = false;

/// 上电启动延时（毫秒），留给 USB 串口监视器连接时间。
pub const BOOT_DELAY_MS: u64 = 500;

/// 按键轮询间隔（毫秒）。
pub const BUTTON_POLL_INTERVAL_MS: u64 = 20;

/// 按键消抖时长（毫秒）。
pub const BUTTON_DEBOUNCE_MS: u64 = 40;

/// 长按判定时长（毫秒）：左键进/退配网屏，右键强制全刷+联网同步。
pub const BUTTON_LONG_PRESS_MS: u64 = 1_500;

/// 日历 / 预报副屏在**页面真正刷新完成后**，无操作自动返回主页时间（秒）。
pub const SUB_SCREEN_AUTO_HOME_SECS: u64 = 15;

/// 主页 / 配网屏读取 SHT40 和电池电压的采样间隔（秒）。
pub const SENSOR_SAMPLE_INTERVAL_SECS: u64 = 60;

/// 白天（05:00–24:00）网络校时与天气查询间隔（秒）—— 15 分钟。
pub const NET_SYNC_DAY_INTERVAL_SECS: u64 = 15 * 60;

/// 夜间（00:00–05:00）网络校时与天气查询间隔（秒）—— 30 分钟。
pub const NET_SYNC_NIGHT_INTERVAL_SECS: u64 = 30 * 60;

/// 夜间低频查询开始小时（含）。
pub const NIGHT_START_HOUR: u8 = 0;

/// 夜间低频查询结束小时（不含，05:00 起恢复 15 分钟一次）。
pub const NIGHT_END_HOUR: u8 = 5;

/// 连续局刷多少次后自动执行一次全刷清残影（减少全刷时间并保持清晰）。
pub const FULL_REFRESH_EVERY_N: u8 = 8;

/// 温度变化触发自动刷新的阈值（单位 0.1°C，例如 2 = 0.2°C）。
pub const TEMP_REFRESH_THRESHOLD_TENTHS: u16 = 2;

/// 湿度变化触发自动刷新的阈值（单位 %RH，例如 2 = 2%）。
pub const RH_REFRESH_THRESHOLD_PCT: u8 = 2;

/// 已配网设备同步失败后的快速静默重试间隔（秒）—— 2 分钟（最多连续快试 3
/// 次，之后恢复正常 15/30 分钟间隔，绝不踢回配网屏）。
pub const NET_RETRY_AFTER_FAIL_SECS: u64 = 2 * 60;

/// 快速静默重试最大连续次数（超过后退回正常白天/夜间同步间隔省电）。
pub const NET_FAST_RETRY_MAX: u8 = 3;

/// Wi-Fi STA 单次连接超时时间（秒）。
pub const WIFI_CONNECT_TIMEOUT_SECS: u64 = 15;

/// Wi-Fi STA 单次 DHCP 获取 IP 超时时间（秒，超时将升级下一档功率重试）。
pub const WIFI_DHCP_TIMEOUT_SECS: u64 = 12;

/// Wi-Fi SoftAP 最大发射功率（单位 0.25 dBm，48 = 12.0
/// dBm，兼顾手机可见性与较低峰值电流）。
pub const WIFI_TX_POWER_QUARTER_DBM: i8 = 48;

/// USB 供电时的 STA 发射功率阶梯（单位 0.25 dBm）：
/// 16.0 dBm -> 19.5 dBm (满功率) -> 13.0 dBm -> 8.5 dBm 兜底。
pub const STA_TX_POWER_USB: [i8; 4] = [64, 78, 52, 34];

/// 电池供电时的 STA 发射功率阶梯（单位 0.25 dBm）：
/// 13.0 dBm -> 16.0 dBm -> 19.5 dBm (弱信号穿墙兜底) -> 8.5 dBm
/// (低电低流兜底)。
pub const STA_TX_POWER_BAT: [i8; 4] = [52, 64, 78, 34];

/// 配网热点名称（建议使用短 ASCII 便于所有手机扫码直连）。
pub const SOFTAP_SSID: &str = "NuanJu";

/// 配网热点密码（WPA2 至少 8 位）。
pub const SOFTAP_PASSWORD: &str = "12345678";

/// NTP 校时服务器域名（国内推荐阿里云 NTP）。
pub const NTP_SERVER_HOST: &str = "ntp.aliyun.com";

/// NTP 备用 IP（DNS 失败时直连 ntp.aliyun.com）。
pub const NTP_FALLBACK_IP: [u8; 4] = [203, 107, 6, 88];

/// 默认城市（配网网页未改城市时使用）。
pub const DEFAULT_CITY: &str = "北京";

/// 电池 ADC 采样平均次数。
pub const ADC_SAMPLES: u32 = 8;

/// 判断网络查询间隔：00:00–05:00 使用夜间 30 分钟，其余时段 15 分钟。
#[allow(
    clippy::absurd_extreme_comparisons,
    reason = "NIGHT_START_HOUR is user-configurable and defaults to 0"
)]
pub const fn net_sync_interval_secs(hour: u8) -> u64 {
    if hour >= NIGHT_START_HOUR && hour < NIGHT_END_HOUR {
        NET_SYNC_NIGHT_INTERVAL_SECS
    } else {
        NET_SYNC_DAY_INTERVAL_SECS
    }
}
