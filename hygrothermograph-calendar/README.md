# 温湿度计带日历（`hygrothermograph-calendar`）

面向老人使用的桌面 / 床头黑白墨水屏温湿度计带日历，当前阶段已完成**硬件可行性评估与全中文 SVG 界面初稿**。

## 硬件选型（已对齐仓库库存）

| 模块 | 选型 | 说明 |
| :--- | :--- | :--- |
| **屏幕** | 大连佳显 `GDEY027T91`（2.7" `264×176` 黑白裸屏，`SSD1680`） | 已有 2 块；横屏使用，有效显示区 `57.29 × 38.19 mm`（外形 `70.42 × 45.80 × 1.00 mm`），参考 [../model/gdey027t91.json](../model/gdey027t91.json) |
| **主控** | 正式 PCB：**`ESP32-C3 SuperMini`**（`22.52×18.0 mm`, `2×8P`）；当前固件测试：Waveshare `ESP32-C3-Zero` | 正式板用 `GPIO20/21` 接 `GY-SHT40`、`GPIO0/1` 接双唤醒按键；原型测试板见 [../model/esp32_c3_zero.json](../model/esp32_c3_zero.json) |
| **传感器** | **`GY-SHT40`** 模块（`13.0 × 12.0 mm`，左侧 4 针：`VIN / GND / SCL / SDA`） | 直接复用仓库内 [../driver/crates/driver-sht4x](../driver/crates/driver-sht4x) |

## `GDEY027T91` 适老性评估（诚实结论）

### 物理参数换算

- 分辨率：`264 × 176`（3:2 横屏，纯 1-bit 黑白，**无原生灰阶**）
- 有效面积：`57.29 × 38.19 mm`（比名片 `90 × 54 mm` 小约一圈）
- 像素间距：`0.217 mm/px`（**117.05 PPI**）

| 字号 | 物理字高 | 老人舒适阅读距离 | 本设计用途 |
| :--- | :--- | :--- | :--- |
| `68 px`（实心连贯方体） | `14.76 mm` | `1.5 ~ 2.1 m` | 主屏室内温度 |
| `48 px`（实心连贯方体） | `10.42 mm` | `1.1 ~ 1.5 m` | 主屏室内湿度 |
| `16 px`（Unifont 点阵） | `3.47 mm` | `0.38 ~ 0.50 m` | 日期、农历、天气结论、月历表头/日期/底栏、4 天预报标签与温标 |
| `12 px`（缝合像素点阵） | `2.60 mm` | `0.28 ~ 0.38 m` | 星期胶囊、短时降水提醒、图例与**面向晚辈的配网步骤** |

### 结论

- **不适合**挂墙远距离观看（2 ~ 3 m 看日期和日历会明显偏小）。
- **完全适合**放在**床头柜、书桌、茶几、厨房台面**（近看 `30 ~ 60 cm`，远瞥温度 `1.3 ~ 1.7 m`）。而且墨水屏无频闪、无蓝光、强光不反光、视角宽、对比度极高，比同尺寸 LCD 更容易看清，**完全没必要因为“只有 2.7 寸”放弃手里已有的 2 块屏**。

### 字体策略（已落地纯 1-bit 点阵）

- **大数字（`≥ 42 px`）：实心连贯直立圆角方体数码数字（零断口）**
  - 已去掉旧版段码缺口，改为整数像素实心连续笔画（温度 `56×30 px`、笔宽 `8 px`；湿度 `42×26 px`、笔宽 `7 px`，并配套手绘粗体 `℃` 与 `%`）。
  - 既保留电子时钟方形数字的熟悉感，又彻底避免断口造成的可读性下降。
- **中文与中小字号：真实点阵字体直接输出为 1-bit SVG 像素路径（`shape-rendering="crispEdges"`）**
  - `12 px`：`fusion-pixel-12px-proportional-zh_hans.bdf`（38,214 字形，简体中文笔划极清晰，零黏连）。
  - `16 px`：`unifont-16.bdf`（57,086 字形，全覆盖中文标题、日期、天气与日历数字；对低笔画标题如 `12月20日`、`2026年12月`、`小雨`、`多云` 做 `1 px` 横向加粗以提升对比度）。
  - 下载的字体二进制目录 `ui/fonts/` 与生成 PNG 已加入根 [.gitignore](../.gitignore)。

### 一键复现生成与实屏 UI 测试

在 `hygrothermograph-calendar/` 目录执行（使用 Python + [pixi.toml](pixi.toml)，自动下载并校验固定版本与 SHA-256；生成的 `.png`、`.bin`、CAD 导出与 `ui/fonts/` 均已在 `.gitignore` 中忽略）：

```bash
cd hygrothermograph-calendar
pixi run fetch-fonts
pixi run export-frames
pixi run build-enclosure
```

烧录项目专用 5 屏 UI 测试（**实机确认方向：`Rotation::LandscapeFpcRight`，正面看排线在右侧；循环 3 轮后自动休眠停止刷新**）：

```bash
cd esp32-c3
cargo run -p hygrothermograph-calendar-ui-test
```

另提供不依赖 `.bin` 的轻量硬件示例（白 → 黑 → 几何测试图，3 轮后休眠）：

```bash
cd esp32-c3
cargo run --bin ssd1680
```

## 外壳、PCB 与文档清单（v2.0 平直扁盒 + 单块 PCB）

- **物料清单（分立创 / 额外购买 / 库存复用）：** [docs/bom.md](docs/bom.md)
- **手工装配指南：** [docs/assembly.zh-CN.md](docs/assembly.zh-CN.md)
- **UI 流程与状态图：** [docs/ui-flows.md](docs/ui-flows.md)
- **KiCad 10 原理图与单块双层 PCB（`eda/`）：**
  - [hygrothermograph-calendar.kicad_sch](eda/hygrothermograph-calendar.kicad_sch) / [hygrothermograph-calendar.kicad_pcb](eda/hygrothermograph-calendar.kicad_pcb)（`86.0 × 56.0 mm`，**仅 1 块板、零飞线**）
  - 集成 `ESP32-C3 SuperMini` + `GY-SHT40`（`13×12 mm` 左 4 针 `VIN/GND/SCL/SDA`）+ 2 颗 `TC-1102N` 90° 机械开关 + **`DW01A`+`FS8205A` 裸电芯保护** + **`AO3401A` 防反接** + `TP4056` (`500 mA`+NTC) + `LM66100` + `J2` 上接式 24P ZIF
- **电源：** 底部横放 **常规无焊 `18650` 弹簧电池盒（`76.0 × 20.8 × 19.0 mm`）** + 标准 **`65.0 mm` 平头裸电芯**（保护与防反接已集成于主 PCB）。
- **屏幕 4 层保护结构（由外到内）：** 相机钢化膜（`66.0×45.0×0.33 mm`，`3M VHB 4905` 固定，已移除 `B-7000`）→ `GDEY027T91` 裸屏（`70.42×45.80×1.00 mm`，视窗居中）→ `1.0 mm` 黑色 EVA 缓冲泡棉 → `1.8 mm` 3D 打印 `ScreenBackplate`。
- **官方 FPC 弯折合规（参照大连佳显 [news/69.html](https://www.good-display.cn/news/69.html)）：** 玻璃边缘留 **`1.50 mm` 平直安全段** + **`R = 4.25 mm` 平滑 180° 半圆 U 弯**（`>30×` 排线厚度），总长 `23.4 mm ≤ 24.0 mm`。
- **全 `M2` 紧固与零凸出平背：** `4× M2×16` 深沉头合壳（背面 100% 平整，可自加桌面支架/磁铁）+ `4× M2×6` 主板 + `4× M2×6` 屏幕背板 + `12× M2×4×3.2` 铜热熔螺母（无需 `M3`）。
- **SolidCraft 1:1 装配与零干涉校验（`enclosure/`）：**
  - [enclosure/bottom_tub.json](enclosure/bottom_tub.json) — 后壳体（`98.0 × 66.0 × 27.2 mm`，`R5` 圆角 + `1.0 mm` 底倒角 + 子母口 + 左侧 5 条 `GY-SHT40` 透气格栅 + 底边 USB-C）
  - [enclosure/top_bezel.json](enclosure/top_bezel.json) — 前壳面板（`R1.8` 圆润前倒角 + `0.8 mm` 视窗倒角 + 子母口裙边）
  - [enclosure/screen_backplate.json](enclosure/screen_backplate.json) — 3D 打印屏幕保护背板（右侧圆弧 FPC 出线缺口）
  - [enclosure/button_caps.json](enclosure/button_caps.json) — 2 枚独立防脱落顶置大键帽（直压 `TC-1102N`）
  - [enclosure/assembly.json](enclosure/assembly.json) — 完整 1:1 总装（含真实 KiCad PCB STEP 与 24P FPC U 弯）
  - 构建校验脚本：[enclosure/verify_assembly.py](enclosure/verify_assembly.py)（`pixi run build-enclosure`）

### UI 设计（已固定方案 B，取消全部四点页码）

1. **已固定方案 B**：顶部横向显示天气预报与电量，左下超大室内温湿度（温度 `70 px` / 湿度 `50 px`），右下台历式显示日期（`42 px`）/ 星期 / 农历 / **当日节气高亮徽章（若有）**。
2. **取消全部四点页码指示**：把宝贵的像素空间彻底让给字号与留白。
3. **纯 1-bit 黑白高对比 & 全屏最大化字号**：充分利用 `264 × 176` 每一个像素，中文优先 `Unifont 16` 加粗显示。
4. **横屏 3:2 布局**：中文日期、星期、农历、温湿度和月历 7 列在横屏下最舒展。
5. **降水提醒合并进顶部天气栏**：紧凑黑底反白胶囊（`1时后小雨`）或白底黑框胶囊（`近期无降水`）。
6. **配网屏面向晚辈**：保留实时温湿度条、真实二维码与 `1-2-3` 步骤（含 `192.168.4.1`）。

## 界面设计清单（`ui/`）与流程图表（`docs/`）

- 英文 Mermaid 状态图、时序图与渲染流程图见：[docs/ui-flows.md](docs/ui-flows.md)

所有单屏 SVG 均为原生 `264 × 176`（纯 `#000000` / `#FFFFFF`），除符号与数字外全部使用中文：

| 文件 | 页面 | 内容说明 |
| :--- | :--- | :--- |
| [ui/01-home-rain.svg](ui/01-home-rain.svg) | 主页（有降水） | 室内温湿度（`62 px` 温度 + `42 px` 湿度，实心连贯方体字，无`室内温度`字样）、日期、星期、农历、电量图标、今日天气与温差；右侧天气栏底部合并黑底反白 **「1时后小雨」** 胶囊（无无线图标、无风力、无舒适度） |
| [ui/02-home-clear.svg](ui/02-home-clear.svg) | 主页（无降水） | 与雨天版结构完全一致，天气栏底部改为清爽白底黑框 **「近期无降水」** |
| [ui/03-calendar.svg](ui/03-calendar.svg) | 副一屏：日历 | 以 `2026年12月`（丙午马年）为例，`5 行 × 7 列`，`20` 号实心黑框高亮，`22` 号底线标记节气；底栏显示**今日农历与近期节气（冬至）**。注：遇 6 行月份（如 `2027年1月`）行高自动由 `21 px` 调整为 `17.5 px`，字号仍可保持 `14 px` 加粗 |
| [ui/04-forecast.svg](ui/04-forecast.svg) | 副二屏：预报与曲线 | **选定 `n = 4` 天**（每列宽 `63 px / 13.7 mm`）：含今日+未来3天天气图标、短中文天气、以及**高/低温双曲线**（实心实线=高温，空心虚线=低温）。若改 `n = 5`（`50.4 px`）会略挤，改 `n = 7`（`36 px`）对老人过小 |
| [ui/05-wifi.svg](ui/05-wifi.svg) | 副三屏：无线网络配网 | 面向晚辈操作精简排布：左侧为真实 ISO/IEC 18004 二维码（版本 3-M，`29 × 29` 模块，整像素 `3 px/模块`，含 4 模块静区，总宽 `111 px / 24.1 mm`）；右侧为紧凑实时温湿度条、状态胶囊与 `1-2-3` 配网步骤（含 `192.168.4.1`） |
| [ui/preview-all.svg](ui/preview-all.svg) | 总览画板 | 5 张界面全内联自包含，按 2 倍放大并排展示，便于整体对比检查 |

> **二维码说明**：示例载荷为 `WIFI:T:WPA;S:暖居;P:12345678;;`（32 UTF-8 字节）。实际固件中建议根据设备真实配网热点与随机密码动态生成；若需兼容极老旧手机扫码，热点名可保留纯数字/短 ASCII，并在屏幕右侧标注。

## 后续硬件 BOM 拆分（遵循 `diy-parts-library`）

### 已有库存可复用（来自 [../parts/](../parts/)）

- 主控：`ESP32-C3 SuperMini`（[../parts/non-lcsc-bom.csv](../parts/non-lcsc-bom.csv)）
- 无源与阻容：`0805` 1% 电阻本、`100 nF`（`C49678`）、`1 µF`（`C28323`，SSD1680 升压/电荷泵）、`10 µF`（`C15850`）
- 开关与二极管：`AO3400A`（`C20917`）、`B5819W`（`C8598`）
- 电源与接口：`TYPE-C-31-M-17`（`C283540`）、`TP4056`（`C382139`）+ `NTC`（`C2892549`）、`LM66100DCKR`（`C2869734`）、`S2B-PH-SM4-TB`（`C295747`）、`TS-1187A`（`C318884`）或 `EC11` 旋钮
- 紧固件与耗材：`M2`/`M3` 螺丝与热熔螺母、`1.0/1.5 mm` EVA 缓冲棉、`B-7000` 胶水

### 本项目专属 / 需核对购买

- 屏幕：大连佳显 `GDEY027T91`（**已购 2 块**）
- 传感器：`SHT40` 裸片或小板（建议避开 `ESP32` / `TP4056` 发热区开透气槽安装）
- 屏接口与升压：`AFC07-S24ECC-00` 24P 0.5 mm 上接 ZIF 座（`C11092`，可参考 [../bike-speedometer/docs/bom.md](../bike-speedometer/docs/bom.md)）、`47 µH` 屏蔽电感、`2.2 Ω` `RESE` 电阻
- 电池（如做无线桌面款）：1S LiPo（例如 `104060` `3000 mAh`，参考 [../model/lipo_104060.json](../model/lipo_104060.json)）
- 面板保护：可选 `45.0 × 66.0 × 0.33 mm` 钢化玻璃膜（参考 [../model/tempered_glass_45x66.json](../model/tempered_glass_45x66.json)）

## 下一步建议

1. 评审 `ui/preview-all.svg` 及各单屏字号与布局是否满意（如有增删需求，如加入闹钟/空气质量/电池百分比/大字极简模式，可继续迭代 SVG）。
2. 确认实际使用的 `esp32-mini` 型号与供电方式（纯 USB-C 插电 vs 锂电池续航）。
3. 确定按键方案（如 1 颗翻页键 + 1 颗长按配网键，或 `EC11` 旋钮）。
4. 进入 KiCad 原理图/PCB 与 SolidCraft 桌面斜立外壳设计。
