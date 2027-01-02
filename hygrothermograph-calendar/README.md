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

## 外壳、PCB 与文档清单（外壳 v8.0 / PCB v8.1）

- **物料清单（分立创 / 额外购买 / 库存复用）：** [docs/bom.md](docs/bom.md)
- **手工装配指南：** [docs/assembly.zh-CN.md](docs/assembly.zh-CN.md)
- **UI 流程与状态图：** [docs/ui-flows.md](docs/ui-flows.md)
- **KiCad 10 原理图与单面 `F.Cu` 纯矩形双层 PCB（`eda/`，v8.1，BOM 较 v8.0 零改动）：**
  - [hygrothermograph-calendar.kicad_sch](eda/hygrothermograph-calendar.kicad_sch) / [hygrothermograph-calendar.kicad_pcb](eda/hygrothermograph-calendar.kicad_pcb)（纯矩形 **`75.2 × 56.2 mm`**，无异形缺口/开槽，仅 **`H1–H4` 四角安装孔**，墨水屏驱动电路 100% 对齐 `DESPI-C02_SCH V1.0.pdf`）
  - **`v8.1` 改进：** `U3`（`LM66100DCKR`）Pin 3（`CE`）改接 **`VSYS`** 防反灌；`L1` 左右外侧新增电极方向竖杠丝印，防正方形电感旋转 90° 短接。
  - **已通过全面校验：** `ERC = 0`（0 错误 0 警告）、`DRC = 0` 错误 / `0` 未连接、原理图-PCB 网表 `51/51` 器件 `0` 引脚差异、`LED1` 极性已修正、`other = 0` 纯 45° 布线

> [!WARNING]
>
> **旧版 `PCB v8.0` 切勿同时连接电池（`J3`）与 `ESP32-C3 SuperMini` 调试 USB！**
> `v8.0` 烧录调试前务必先拔掉电池（平时插主板左侧 `J1` 充电口可正常充电）；**`PCB v8.1` 已修复此防反灌问题**。

- **电源与散热：** **`124065`（`4000 mAh`）带 5 重保护板软包锂电**，双条 **`3M VHB 4905`** 直粘后板中部（`Z ∈ [11.5, 51.5 mm]`）；后板上下共开 **12 条**对流散热槽（`Z = 7.80 / 55.50 / 59.50 mm`），完全避开电池与榫槽。
- **显示与结构最简化：** 全套 **8 种图纸 / 14 片统一 `4.00 mm` 全透明激光切割亚克力（PMMA）单板榫卯拼装**（同料同色降本），**无内部支撑、无隔热 L 挡墙、取消钢化玻璃与胶环**，墨水屏直接压在实心透明前板内侧。
- **方案 B 防脱工艺：** 仅四块侧壁四角榫卯采用环保无溶剂 **低粘度无影 UV 胶（`365 nm` 紫光固化）** 粘成一体中框，**前后板保留螺丝可随时拆装**。
- **按键与接口：** 顶板开 2 个 **`Ø12.00 mm`** 精确通孔安装 **`PBS-33B`** 无锁自复位按钮（焊至 `J4`）；左侧壁开 USB-C 插头护套孔与 4 条 `GY-SHT40` 进气槽。
- **全 `M2` 四角热熔紧固：** 仅使用 PCB 四角孔 **`H1–H4`** + 后板四角，共 **`8× M2×8` DIN912 杯头内六角螺丝 + `8× M2×4×3.2` 双斜滚花热熔螺母 + `8× M2×5×1` PA66 尼龙平垫片**。
- **SolidCraft 1:1 真实 KiCad STEP 总装校验（`enclosure/`，纯数值校验 `143` 对检查：`Unchecked = 0`，仅 `10` 处 `Fpc*` 插入 `J2` ZIF 锁扣的预期重叠，零真实干涉）：**
  - [enclosure/front_plate.json](enclosure/front_plate.json) — 实心透明前板（`94.0 × 68.0 × 4.0 mm`，四角 `Ø2.85` 热熔孔）
  - [enclosure/rear_plate.json](enclosure/rear_plate.json) — 平板全透明后盖（上下 12 条对流散热槽）
  - [enclosure/bottom_wall.json](enclosure/bottom_wall.json) / [enclosure/top_wall.json](enclosure/top_wall.json)（双 `Ø12.00 mm` 顶孔）
  - [enclosure/left_wall.json](enclosure/left_wall.json)（USB-C + 4 条 SHT40 进气槽） / [enclosure/right_wall.json](enclosure/right_wall.json)
  - [enclosure/pcb_spacer.json](enclosure/pcb_spacer.json)（×4，PCB 四角榫接垫块） / [enclosure/rear_lock_block.json](enclosure/rear_lock_block.json)（×4，后盖四角热熔锁块）
  - [enclosure/assembly.json](enclosure/assembly.json) — 完整 1:1 总装（含真实 KiCad PCB STEP、DXF 精确 `GDEY027T91`、`PBS-33B`、`GY-SHT40`）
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
- 开关与二极管：`AO3400A`（`C20917`）、`AO3401A`（`C15127`）、`B5819W`（`C8598`）
- 电源与接口：`TYPE-C-31-M-17`（`C283540`）、`TP4056`（`C382139`）+ `NTC`（`C2892549`）、`LM66100DCKR`（`C2869734`）、`S2B-PH-SM4-TB`（`C295747`）
- 紧固件与耗材：`M2×8` DIN912 螺丝、`M2×4×3.2` 双斜滚花热熔螺母、`M2×5×1` PA66 尼龙平垫片、`1.5 mm` 黑色 EVA 缓冲棉、**低粘度无影 UV 胶 + 365 nm 紫光手电**、`3M VHB 4905`、低粘美纹纸胶带、`Kapton` 高温胶带

### 本项目专属 / 需核对购买

- 屏幕：大连佳显 `GDEY027T91`（**已购 2 块**，直压透明亚克力前板，免钢化玻璃）
- 传感器：`GY-SHT40` 模块 + `2.54 mm` 1×4P 90° 裸弯排针
- 按键：2× **`PBS-33B`** `M12×0.75` 面板安装无锁自复位按钮
- 屏接口与升压（`DESPI-C02 V1.0`）：`AFC07-S24ECC-00` 24P 0.5 mm 上接 ZIF 座（`C11092`）、`10 µH 1 A` 屏蔽电感（`C350665`）、`4.7 µF 25 V` `0805`（`C1779` ×8）、`3 Ω` `RESE`/`BS` 电阻（×2）
- 电池：`124065`（`4000 mAh`）带 5 重保护板 3.7 V 软包锂电
- 外壳：**等厚 `4.00 mm` 激光切割 PMMA 亚克力全套**（8 种图纸 / 14 片）

## 下一步建议

1. 导出 8 个亚克力零件的 2D 激光切割 DXF 图纸并下单切割，同步下单嘉立创 `75.2 × 56.2 mm` 裸板打样。
2. 焊接调试主 PCB 与 `PBS-33B` 按键，完成方案 B（低粘度无影 UV 胶）四侧壁中框粘接与整机试装。
3. 推进正式固件联调（温湿度采集、天气/日历/预报/配网四屏刷新与低功耗休眠）。
