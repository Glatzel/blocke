# 暖居温湿度计（hygrothermograph-calendar）调试记录

记录日期：2026-12-30（分支：`feat/hygrothermograph-calendar`）

## 已完成并验证通过

### 1. 硬件与 KiCad v8.1

- 零 BOM 变更（`Q1 = AO3400A C20917`，`R15 = 3R C17660`，`R17 = 3R C17660`；48 SMD / 24 SKU）。
- 升级至 **`PCB v8.1`**：
  - `U3`（`LM66100DCKR`）Pin 3 (`CE`) 从 `VBUS` 改为 `VSYS`，修复旧 `v8.0` 在电池与调试 USB 同时插入时的 5 V 反灌问题。
  - `L1`（`IND-SMD_L4.9-W4.9_CDRH4D28C`）增加左右电极方向丝印条，防止 90° 旋转焊反短路。
- `kicad-cli sch erc` 0 违规；`kicad-cli pcb drc` 0 违规、0 未连接。

### 2. 驱动与正式固件

- `driver-ssd1680` 新增差分局部刷新 `display_frame_partial`（sync + async），实测约 `622 ms`（对比全刷约 `1.5–2.8 s`）。
- 新增正式固件 `esp32-c3/crates/hygrothermograph-calendar/`（`939,344 / 4,128,768` bytes，占 Flash `22.75%`）：
  - **离线全国区县三级联动**：基于 `zhChuXiao/ChinaGeoJson`（MIT）生成的 `data/cn_regions.txt`（`66.6 KB`，34 省 / 370 市 / 2,880 区县，WGS-84 坐标）与全区县汉字字库，`192.168.4.1` 支持快捷搜索 + 省/市/区县下拉选择，彻底绕开在线地理编码重名/后缀问题。
  - **NVS 断电保存与重烧自动清除**：配置存在 NVS 分区最后 4 KB 扇区（`VERSION = 3`，CRC32 + `build_id`）。同一固件断电重启完整保留 Wi-Fi / 密码 / 地区；新编译烧录自动清空旧配置（`CLEAR_CONFIG_ON_REFLASH = true`，定版可改 `false`）。
  - **无 USB 电池启动死锁修复**：`esp32-c3/Cargo.toml` 中 `esp-println` 改为 `default-features = false` 并仅启用 `jtag-serial`，剔除 `auto` / `uart`（避免无 USB 时回退 ROM `tx_flush` 死锁并干扰 `GPIO20/21`）。
  - **网络与供电优化**：
    - `POST /save` 接收缓冲扩至 `2560 B`，发送完 HTTP 200 响应后再关闭 SoftAP。
    - `safe_disconnect` 带 2 s 超时，外层 `run_net_sync` 75 s 超时，`http_get` 12 s 超时，DHCP 20 s 超时。
    - SNTP 轮询阿里云域名 / `203.107.6.88` / `119.28.183.184`；Open-Meteo 超时放宽至 10 s 并重试 2 次；Wi-Fi + DHCP 成功即保存 Flash。
    - 电池模式发射功率阶梯：`STA_TX_POWER_BAT = [34, 28, 20, 44]`（`8.5 / 7.0 / 5.0 / 11.0 dBm`），SoftAP `12.0 dBm (48)`。
    - 配网屏右上角显示 `BAT X.XXV` / `USB`，右下角显示细分错误码（`no_ap`、`4way_to`、`auth_fail`、`mic_err`、`sec_err`、`assoc`、`wifi_to`、`conn_to`、`dhcp` 等）。
    - SuperMini 板载蓝灯（`GPIO8`，低电平亮）：启动快闪 2 下，Wi-Fi 联网期间常亮，平时熄灭省电。
  - **按需 `I2C0` 采样器（`Sht40Sampler`）**：每 60 s 读取 `SHT40` 时临时初始化 `I2C0`（约 10 ms），读完立即关闭 `I2C0` 并将 `GPIO21` 推挽拉高。

## 当前待排查问题

### 现象 1：墨水屏肉眼完全无刷新动作

最终版固件烧录 `COM6` 后，串口已正常输出：

```text
[UI] Wifi FULL (1550 ms, p=0/8) | VBAT=870 mV
[BOOT] No saved Wi-Fi config -> auto-entering Wifi provisioning
[AP] TX power set to 48 (x0.25 dBm)
[AP] Started SoftAP 'NuanJu' on http://192.168.4.1
```

但肉眼观察墨水屏玻璃没有任何黑白切换/刷新动作（USB 和电池测试均无反应）。

### 现象 2：`GPIO21 (I2C_SCL)` 与墨水屏存在耦合

`X1–X4` 二分实验结果如下（同一块板、未移动排线）：

| 测试条件 | SHT40 读取 | `epd.clear(White)` |
| :--- | :---: | :---: |
| `GPIO21` 强制拉低 (`LOW`) | — | `BusyTimeout (10080 ms)` |
| `GPIO21` 推挽拉高 (`HIGH`) | — | `Ok (1518 ms)` |
| 读完 `SHT40` 后立刻把 `GPIO21` 推挽拉高 | `Ok (20.86°C, 59.4%)` | `Ok (1519 ms)` |
| `I2C0` 常驻挂载（`GPIO21` 开漏，无上拉/有上拉） | — | `BusyTimeout (10080 ms)` |

推测当前物理样机上 `GPIO21`（`I2C_SCL`）与墨水屏相关线路或电源存在微短路/漏电耦合（或助焊剂残留）。软件已通过 `Sht40Sampler` 临时规避。

### 现象 3：当前 `v8.0` 样机物理状态记录

- `R15`（`3 Ω`）原焊盘此前剥落，当前为临时焊上的 `3 Ω` 电阻。
- 充电口 `J1`（USB-C）未焊牢已脱落（不影响电池放电路径，仅无法通过板上口充电）。
- 旧 `PCB v8.0` 严禁同时插电池和 SuperMini 调试 USB。
- 此前电池模式下出现过一次 `ERR:auth_pw`（已下调至 `8.5 dBm` 低流阶梯，待墨水屏恢复后验证）。

## 明天优先排查清单

1. **断电测电阻**：
   - 测 **`Q1` 的 S 脚 → `GND`** 是否仍为 **`3 Ω`**（排除 `R15` 临时焊点脱焊导致升压不工作）。
   - 测 **`GPIO21` 与 `GPIO10/7/6/5/4/2`、`3V3`、`GND`** 之间是否存在异常低阻/助焊剂微短路。
   - 若条件允许，用洗板水/无水酒精清洁 `U1` 与 `J2` 附近焊盘。
2. **刷屏瞬间测升压电压**：
   - 烧录 `pcb_eink`（或长按右键触发全刷），测 **`D1` 阴极（`PREVGH`，正常 `+15 V`）** 与 **`D3` 阳极（`PREVGL`，正常 `-15 V`）**。
   - 若串口显示 `1550 ms Ok` 但画面完全不动，重点检查升压电路是否起振及 `J2` 高压脚接触情况。
3. **恢复显示后验证电池联网**：
   - USB 下配网进主页 → 拔 USB 只插电池，确认右上角 **`BAT X.XXV`** 与右下角 **`ERR:...`**（验证 `8.5 dBm` 阶梯是否消除 `auth_pw`）。
   - 若旧 `v8.0` 样机受损过多，直接打新 **`PCB v8.1`** 板重新贴片验证。

## 换板 / 加热台重做建议

当前旧 `v8.0` 样机已有多处返修暗伤（`R15` 焊盘脱落、`J1` 脱落、`GPIO21` 耦合、`VBAT → VSYS` 空载压降偏大），建议按以下策略决定是否重做：

1. **先花 2 分钟快速测旧板（不拆件）**：
   - 测 `Q1.S → GND` 是否为 `3 Ω`、刷屏瞬间 `D1` 阴极有无 `+15 V`。若只是 `R15` 临时焊点脱开，补焊一下即可先验证完整软件/电池续航。
2. **用全新空白 `v8.0` 板搬料重做**：
   - 可上加热台拆焊芯片与阻容感搬到新板上；
   - **`J2`（24pin FPC 排线座）和 `J3`（PH2.0 电池座）塑料件怕高温，不要热拆旧的，直接使用新料**；
   - 重点做好：`J1` 充电口固定脚焊满、`L1` 电极方向对准、`U3` 少锡对齐。
3. **一步到位（推荐）**：
   - 直接打已经通过 ERC/DRC 0 报错的 **`PCB v8.1`**（[hygrothermograph-calendar.kicad_pcb](file:///D:/project/blocke/.worktree/hygrothermograph-calendar/hygrothermograph-calendar/eda/hygrothermograph-calendar.kicad_pcb)）——**零 BOM 变更**，已修复电池/调试 USB 反灌问题并增加 `L1` 方向丝印。

