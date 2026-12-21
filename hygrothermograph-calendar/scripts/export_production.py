"""Export unified, cleanly separated production & procurement package for hygrothermograph-calendar.

Generates ``hygrothermograph-calendar/production/`` (gitignored) with two strictly separated areas:
  - ``jlcpcb/``           : Bare PCB Gerbers/Drill zip, LCSC BOMs, and 3D-print STEP/STL files (no SMT/PCBA)
  - ``self_procurement/`` : Non-JLCPCB external purchases, repo stock reuse checklist, and shopping guide

Run via KiCad bundled Python (for ``pcbnew``):
    C:\\Users\\Glatzel\\.pixi\\envs\\base\\kicad\\bin\\python.exe scripts/export_production.py
Or via Pixi:
    pixi run export-production
"""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

PROJ_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJ_DIR.parent
EDA_DIR = PROJ_DIR / "eda"
PCB_FILE = EDA_DIR / "hygrothermograph-calendar.kicad_pcb"
ENC_DIR = PROJ_DIR / "enclosure"
ENC_OUT = ENC_DIR / "output"
PARTS_DIR = REPO_ROOT / "parts"

PROD_DIR = PROJ_DIR / "production"
JLCPCB_DIR = PROD_DIR / "jlcpcb"
PCB_OUT_DIR = JLCPCB_DIR / "pcb"
GERBERS_DIR = PCB_OUT_DIR / "gerbers"
LCSC_DIR = JLCPCB_DIR / "lcsc"
PRINT_DIR = JLCPCB_DIR / "3d_print"
SELF_DIR = PROD_DIR / "self_procurement"

PROJECT_NAME = "hygrothermograph-calendar"
GERBER_LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
GERBER_ZIP = PCB_OUT_DIR / f"{PROJECT_NAME}_gerber_jlcpcb.zip"

# Items bought new from LCSC (matching docs/bom.md Section 1)
LCSC_NEW_BUY_REFS = {"J2", "L1", "SW1", "SW2"}
# 3D-printed enclosure parts
PRINT_PARTS = ("front_shell", "rear_cover", "button_caps")


def natural_ref_key(ref: str) -> tuple[str, int, str]:
    m = re.match(r"^([A-Za-z_#]+)(\d+)(.*)$", ref)
    if m:
        return (m.group(1), int(m.group(2)), m.group(3))
    return (ref, 0, "")


def is_mounting_hole(ref: str) -> bool:
    return bool(re.match(r"^H\d+$", ref))


def run_cmd(args: list[str], desc: str) -> None:
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(
            f"{desc} failed (rc={r.returncode}):\nCMD: {' '.join(args)}\n"
            f"STDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"
        )


def load_stocked_lcsc() -> dict[str, dict[str, str]]:
    """Read stocked LCSC parts from repo ``parts/lcsc-bom.csv``."""
    stock_path = PARTS_DIR / "lcsc-bom.csv"
    stocked: dict[str, dict[str, str]] = {}
    with stock_path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            part_no = (row.get("LCSC Part #") or "").strip()
            if part_no:
                stocked[part_no] = row
    return stocked


def load_pcb_components() -> list[dict[str, str]]:
    """Extract live component metadata from the KiCad PCB via ``pcbnew``."""
    import pcbnew

    if not PCB_FILE.exists():
        raise FileNotFoundError(f"PCB file not found: {PCB_FILE}")
    board = pcbnew.LoadBoard(str(PCB_FILE))
    comps: list[dict[str, str]] = []
    for fp in board.GetFootprints():
        ref = str(fp.GetReference()).strip()
        if not ref or is_mounting_hole(ref):
            continue
        val = str(fp.GetValue()).strip()
        fp_name = str(fp.GetFPID().GetLibItemName()).strip()
        lcsc = str(fp.GetFieldText("LCSC")).strip() if fp.HasField("LCSC") else ""
        layer = str(fp.GetLayerName()).strip()
        comps.append({
            "ref": ref,
            "value": val,
            "footprint": fp_name,
            "lcsc": lcsc,
            "layer": layer,
        })
    comps.sort(key=lambda c: natural_ref_key(c["ref"]))
    return comps


def export_gerbers_and_drill() -> None:
    GERBERS_DIR.mkdir(parents=True, exist_ok=True)
    run_cmd([
        "kicad-cli", "pcb", "export", "gerbers",
        "--layers", GERBER_LAYERS,
        "--subtract-soldermask",
        "--use-drill-file-origin",
        "--no-x2",
        "--check-zones",
        "-o", str(GERBERS_DIR),
        str(PCB_FILE),
    ], "Export Gerbers")

    run_cmd([
        "kicad-cli", "pcb", "export", "drill",
        "--format", "excellon",
        "--drill-origin", "plot",
        "--excellon-units", "mm",
        "--excellon-separate-th",
        "--generate-map",
        "--map-format", "gerberx2",
        "-o", str(GERBERS_DIR),
        str(PCB_FILE),
    ], "Export Drill files")

    files = sorted(p for p in GERBERS_DIR.iterdir() if p.is_file())
    if not files:
        raise RuntimeError("No Gerber/Drill files were exported!")

    with zipfile.ZipFile(GERBER_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            if p.stat().st_size == 0:
                raise RuntimeError(f"Empty Gerber/Drill file: {p.name}")
            zf.write(p, arcname=p.name)

    with zipfile.ZipFile(GERBER_ZIP, "r") as zf:
        names = zf.namelist()
    lower_names = [n.lower() for n in names]
    required_checks = {
        "F.Cu": any(n.endswith(".gtl") or "f_cu" in n for n in lower_names),
        "B.Cu": any(n.endswith(".gbl") or "b_cu" in n for n in lower_names),
        "F.Paste": any(n.endswith(".gtp") or "f_paste" in n for n in lower_names),
        "B.Paste": any(n.endswith(".gbp") or "b_paste" in n for n in lower_names),
        "F.Silkscreen": any(n.endswith(".gto") or "f_silks" in n for n in lower_names),
        "B.Silkscreen": any(n.endswith(".gbo") or "b_silks" in n for n in lower_names),
        "F.Mask": any(n.endswith(".gts") or "f_mask" in n for n in lower_names),
        "B.Mask": any(n.endswith(".gbs") or "b_mask" in n for n in lower_names),
        "Edge.Cuts": any(n.endswith(".gm1") or "edge_cuts" in n for n in lower_names),
        "PTH drill": any(n.endswith("-pth.drl") for n in lower_names),
        "NPTH drill": any(n.endswith("-npth.drl") for n in lower_names),
    }
    missing = [k for k, ok in required_checks.items() if not ok]
    if missing:
        raise RuntimeError(f"Gerber zip missing required layer(s): {missing} (got {names})")
    print(f"Exported {GERBER_ZIP.name}: {len(names)} files verified.")


def export_lcsc_boms(comps: list[dict[str, str]], stocked_lcsc: dict[str, dict[str, str]]) -> None:
    LCSC_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Only the 3 items to buy new from LCSC (aligned with docs/bom.md Section 1)
    to_buy_path = LCSC_DIR / "lcsc_bom_to_buy.csv"
    to_buy_rows = [
        {
            "序号": "1",
            "位号": "J2",
            "器件名称 / 规格": "AFC07-S24ECC-00 24P 0.5mm 上接式 ZIF 排线座",
            "封装": "SMD-24P",
            "立创编号 (LCSC)": "C11092",
            "单台用量": "1",
            "备注": "匹配 GDEY027T91（触点朝外上接）",
        },
        {
            "序号": "2",
            "位号": "L1",
            "器件名称 / 规格": "47uH 屏蔽贴片功率电感 (CDRH4D18C / CDRH4D28C 4.9x4.9mm)",
            "封装": "SMD-4.9x4.9",
            "立创编号 (LCSC)": "C17627941",
            "单台用量": "1",
            "备注": "SSD1680 升压电感",
        },
        {
            "序号": "3",
            "位号": "SW1,SW2",
            "器件名称 / 规格": "TC-1102N-C-A1-B / TS-1102-4316 6x6x4.3mm 短柄 90° 侧按直插轻触开关",
            "封装": "THT-RA 6x6x4.3mm H=3.15mm",
            "立创编号 (LCSC)": "",
            "单台用量": "2",
            "备注": "按型号搜 6x6x4.3mm 短柄 H=3.15mm；勿买 8.5mm 加长柄 C406159（会顶死键帽并撞 J2）",
        },
    ]
    with to_buy_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(to_buy_rows[0].keys()))
        w.writeheader()
        w.writerows(to_buy_rows)

    # 2. Full PCB BOM with procurement status
    grouped: dict[tuple[str, str, str, str, str], list[str]] = defaultdict(list)
    for c in comps:
        ref = c["ref"]
        lcsc = c["lcsc"]
        if ref in LCSC_NEW_BUY_REFS:
            status = "需立创新购"
            note = "勿买8.5mm加长柄C406159" if ref in ("SW1", "SW2") else ("上接式" if ref == "J2" else "SSD1680升压电感")
        elif ref == "U1":
            status = "仓库已有库存 (parts/non-lcsc-bom.csv)"
            note = "ESP32-C3 SuperMini 邮票孔/排针模块，手焊"
        elif ref == "U4":
            status = "需自行采购 (非立创)"
            note = "GY-SHT40 模块 + 2.54mm 1x4P 90° 裸弯排针，手焊"
        elif lcsc and lcsc in stocked_lcsc:
            status = "仓库已有库存 (parts/lcsc-bom.csv)"
            note = stocked_lcsc[lcsc].get("Description", "")
        elif ref.startswith("R") and not lcsc:
            status = "0805电阻本库存 (parts/non-lcsc-bom.csv)"
            note = "从 0805 1% 电阻本取用"
        else:
            status = "需核对"
            note = ""
        grouped[(c["value"], c["footprint"], lcsc, status, note)].append(ref)

    full_rows: list[dict[str, str]] = []
    for (val, fp_name, lcsc, status, note), refs in sorted(
        grouped.items(),
        key=lambda item: (
            {"需立创新购": 0, "需自行采购 (非立创)": 1, "仓库已有库存 (parts/lcsc-bom.csv)": 2,
             "仓库已有库存 (parts/non-lcsc-bom.csv)": 3, "0805电阻本库存 (parts/non-lcsc-bom.csv)": 4}.get(item[0][3], 9),
            natural_ref_key(sorted(item[1], key=natural_ref_key)[0]),
        ),
    ):
        refs_sorted = sorted(refs, key=natural_ref_key)
        full_rows.append({
            "位号": ",".join(refs_sorted),
            "器件值": val,
            "封装": fp_name,
            "立创编号 (LCSC)": lcsc,
            "单台用量": str(len(refs_sorted)),
            "采购状态": status,
            "说明 / 备注": note,
        })

    full_path = LCSC_DIR / "lcsc_bom_full_pcb.csv"
    with full_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(full_rows[0].keys()))
        w.writeheader()
        w.writerows(full_rows)

    print(f"Exported LCSC BOMs: to_buy={len(to_buy_rows)} rows, full_pcb={len(full_rows)} groups.")


def export_3d_print_files() -> None:
    PRINT_DIR.mkdir(parents=True, exist_ok=True)
    for part in PRINT_PARTS:
        design_json = ENC_DIR / f"{part}.json"
        if not design_json.exists():
            raise FileNotFoundError(f"Missing enclosure design: {design_json}")
        for ext in ("step", "stl"):
            src = ENC_OUT / f"{part}.{ext}"
            dst = PRINT_DIR / f"{part}.{ext}"
            if not src.exists() or src.stat().st_size == 0:
                run_cmd(
                    ["solidcraft", "run", "--in", str(design_json), "--out", str(src)],
                    f"Export {src.name}",
                )
            shutil.copy2(src, dst)
            if not dst.exists() or dst.stat().st_size == 0:
                raise RuntimeError(f"Failed copying non-empty 3D print file: {dst}")
    print(f"Exported {len(PRINT_PARTS) * 2} 3D-print files (STEP + STL) to {PRINT_DIR.name}/.")


def export_self_procurement(comps: list[dict[str, str]], stocked_lcsc: dict[str, dict[str, str]]) -> None:
    SELF_DIR.mkdir(parents=True, exist_ok=True)

    # 1. External non-JLCPCB buy list (aligned with docs/bom.md Section 2)
    buy_rows = [
        {
            "序号": "1",
            "名称": "GY-SHT40 温湿度传感器模块",
            "规格 / 参数": "13.0 x 12.0 mm，左侧 4 针：VIN / GND / SCL / SDA",
            "单台用量": "1",
            "状态": "需购买",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "配无胶壳 2.54mm 1x4P 90° 弯针竖焊，传感器 IC 朝左侧 (-X) 透气格栅",
        },
        {
            "序号": "2",
            "名称": "2.54 mm 1x4P 90° 裸弯排针",
            "规格 / 参数": "单排无胶壳 90° 弯针（非带壳牛角座）",
            "单台用量": "1",
            "状态": "需购买 / 常用耗材",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "建议整排购买（1x40P 掰 4P 使用）；隔热腔宽 9.0 mm，容忍手焊 ±5°",
        },
        {
            "序号": "3",
            "名称": "124065 (4000 mAh) 带保护板 3.7V 软包锂电",
            "规格 / 参数": "65 x 40 x 12 mm，自带 5 重保护板 + PHR-2 (JST-PH 2.0 2P) 插头",
            "单台用量": "1",
            "状态": "需购买",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "插 J3 前务必核对红黑线极性与 PCB 丝印 +/- 一致！双条 3M 4905 直粘后盖",
        },
        {
            "序号": "4",
            "名称": "3.0\" 3:2 全透明相机钢化玻璃膜",
            "规格 / 参数": "67.0 x 45.0 x 0.33 mm，R 1.5 mm 圆角",
            "单台用量": "1",
            "状态": "需购买",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "第 1 级限位槽 67.8 x 45.8 mm（每边 +0.40 mm 余量），T-9000 透明电子胶粘接",
        },
        {
            "序号": "5",
            "名称": "大连佳显 GDEY027T91 2.7\" 黑白墨水屏裸屏",
            "规格 / 参数": "264x176，SSD1680，70.42 x 45.80 x 1.04 mm",
            "单台用量": "1",
            "状态": "已购 2 块（无需重复购买）",
            "推荐渠道": "大连佳显",
            "备注": "横屏 LandscapeFpcRight（正面看排线在右侧）",
        },
        {
            "序号": "6",
            "名称": "桌面折叠支架 / 钕铁硼磁铁",
            "规格 / 参数": "外置折叠手机支架，或 10x2 / 12x3 mm N52 磁铁",
            "单台用量": "1",
            "状态": "选配",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "后盖完全齐平（DIN912 柱沉孔内缩 0.20 mm）",
        },
    ]
    buy_path = SELF_DIR / "buy_list_non_jlcpcb.csv"
    with buy_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(buy_rows[0].keys()))
        w.writeheader()
        w.writerows(buy_rows)

    # 2. Stock reuse checklist (dynamically computed from live PCB + repo parts/)
    stock_rows: list[dict[str, str]] = [
        {
            "类别": "主控模块",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "U1",
            "物料 / 规格": "ESP32-C3 SuperMini (22.52x18.0 mm, 2x8P)",
            "单台用量": "1",
            "用途 / 备注": "正式 PCB 主控（手焊邮票孔）",
        },
    ]

    # Exact 0805 1% resistors from PCB
    res_by_val: dict[str, list[str]] = defaultdict(list)
    for c in comps:
        if c["ref"].startswith("R") and not c["lcsc"]:
            res_by_val[c["value"]].append(c["ref"])
    res_counts = Counter({val: len(refs) for val, refs in res_by_val.items()})
    total_res = sum(res_counts.values())
    for val, refs in sorted(res_by_val.items(), key=lambda kv: natural_ref_key(kv[1][0])):
        refs_sorted = sorted(refs, key=natural_ref_key)
        stock_rows.append({
            "类别": "0805 电阻 (1%)",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": ",".join(refs_sorted),
            "物料 / 规格": f"0805 1% 贴片电阻 {val}",
            "单台用量": str(len(refs_sorted)),
            "用途 / 备注": f"从 0805 电阻本取用（整板共 {total_res} 颗）",
        })

    # Stocked LCSC SMDs present on PCB
    lcsc_grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for c in comps:
        if c["ref"] not in LCSC_NEW_BUY_REFS and c["lcsc"] in stocked_lcsc:
            lcsc_grouped[c["lcsc"]].append(c)
    for lcsc, items in sorted(
        lcsc_grouped.items(),
        key=lambda kv: natural_ref_key(sorted(kv[1], key=lambda x: natural_ref_key(x["ref"]))[0]["ref"]),
    ):
        refs_sorted = sorted((it["ref"] for it in items), key=natural_ref_key)
        row = stocked_lcsc[lcsc]
        stock_rows.append({
            "类别": f"立创库存 SMD ({row.get('Category', '')})",
            "来源文件": "parts/lcsc-bom.csv",
            "位号 / 编号": f"{','.join(refs_sorted)} ({lcsc})",
            "物料 / 规格": f"{row.get('Manufacturer Part', '')} [{row.get('Package', '')}]",
            "单台用量": str(len(refs_sorted)),
            "用途 / 备注": row.get("Description", ""),
        })

    # Mechanical, fasteners, adhesives, and soldering consumables
    stock_rows.extend([
        {
            "类别": "紧固件",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "后盖 x4",
            "物料 / 规格": "M2x8 DIN912 304不锈钢杯头（圆柱头）内六角螺丝",
            "单台用量": "4",
            "用途 / 备注": "锁 RearCover（柱沉孔埋平内缩 0.20 mm）",
        },
        {
            "类别": "紧固件",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "H1-H6",
            "物料 / 规格": "M2x6 DIN912 304不锈钢杯头（圆柱头）内六角螺丝",
            "单台用量": "6",
            "用途 / 备注": "锁主板（对称 3 上 3 下共 6 颗）",
        },
        {
            "类别": "紧固件",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "热熔螺母 x10",
            "物料 / 规格": "M2x4x3.2 双斜滚花黄铜热熔螺母",
            "单台用量": "10",
            "用途 / 备注": "前壳四角 x4 + 主板支撑柱 x6（底孔 Ø2.85x4.8 mm）",
        },
        {
            "类别": "缓冲材料",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "屏幕背垫",
            "物料 / 规格": "1.5 mm 单面背胶黑色 EVA 泡棉片 (64.0 x 36.0 mm)",
            "单台用量": "2",
            "用途 / 备注": "双层叠厚 ~2.89 mm，避开顶部 TC-1102N 引脚",
        },
        {
            "类别": "胶水 / 胶带",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "钢化膜固定",
            "物料 / 规格": "T-9000 透明弹性电子胶",
            "单台用量": "少量",
            "用途 / 备注": "沿视窗外侧 0.30 mm 深引导槽点涂固定 67x45 钢化膜",
        },
        {
            "类别": "胶水 / 胶带",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "电池固定",
            "物料 / 规格": "3M VHB 4905 透明丙烯酸泡棉胶 (10 x 38 x 0.5 mm)",
            "单台用量": "2 条",
            "用途 / 备注": "将 124065 电池偏下 (Z∈[8,48]) 直粘 RearCover 内壁，避开上部散热槽",
        },
        {
            "类别": "胶带耗材",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "遮蔽/绝缘",
            "物料 / 规格": "Kapton 高温胶带 + 低粘美纹纸胶带",
            "单台用量": "少量",
            "用途 / 备注": "屏幕/电池绝缘与涂胶遮蔽",
        },
        {
            "类别": "焊接耗材",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "回流/手焊",
            "物料 / 规格": "Sn42Bi58 (138°C) 针筒锡膏、免洗助焊膏、吸锡带、ESD-15/12 镊子",
            "单台用量": "按需",
            "用途 / 备注": "单面 F.Cu 10x10 cm 加热台无钢网回流",
        },
    ])

    stock_path = SELF_DIR / "stock_reuse_list.csv"
    with stock_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stock_rows[0].keys()))
        w.writeheader()
        w.writerows(stock_rows)

    # 3. Concise Chinese shopping & pitfall guide
    guide_md = """# 自行采购与库存备料指南（非嘉立创）

本目录与 `../jlcpcb/` 严格分开，仅包含 **需要你自行在淘宝 / 拼多多 / 大连佳显购买的物料** 及 **仓库现有库存领料清单**。

## 1. 需要外部新购（详见 `buy_list_non_jlcpcb.csv`）

| 物料 | 数量 | 渠道 | 必看提醒 |
| :--- | :---: | :--- | :--- |
| `GY-SHT40` 温湿度模块（`13×12 mm`） | 1 | 淘宝 / PDD | 核对左侧 4 针顺序：`1:VIN / 2:GND / 3:SCL / 4:SDA` |
| `2.54 mm` 1×4P 90° **裸弯排针** | 1（可整排买） | 淘宝 / PDD | **无胶壳单排弯针**，不是带壳插座；隔热腔宽 `9.0 mm` |
| `124065`（`4000 mAh`）带 5 重保护板软包锂电 | 1 | 淘宝 / PDD | **插 `J3` 前务必核对红/黑线极性与 PCB 丝印 `+ / -` 一致！** |
| 3.0" 3:2 相机钢化玻璃膜（**`67.0 × 45.0 × 0.33 mm`**） | 1 | 淘宝 / PDD | `R 1.5 mm` 圆角；装入第 1 级限位槽（`67.8×45.8 mm`）配 `T-9000` |
| 大连佳显 `GDEY027T91` 裸屏 | 1 | 大连佳显 | **已购 2 块，无需重复下单** |
| 折叠桌面支架 / `10×2` 或 `12×3 mm` 磁铁 | 1 | 淘宝 / PDD | 选配（后盖全平，螺丝柱沉孔内缩 `0.20 mm`） |

## 2. 立创商城别忘买（已放在 `../jlcpcb/lcsc/lcsc_bom_to_buy.csv`）

- `J2`：`AFC07-S24ECC-00` 24P 0.5 mm **上接式** ZIF 座（`C11092`）×1
- `L1`：`47 µH` 屏蔽电感 `CDRH4D18C / CDRH4D28C`（`C17627941`）×1
- `SW1, SW2`：**`6×6×4.3 mm`（`H = 3.15 mm` 短柄）90° 侧按直插轻触开关**（`TC-1102N-C-A1-B` / `TS-1102-4316`）×2
  - **避坑：千万不要买 `8.5 mm` 加长柄 `C406159`，会顶死键帽并撞到 `J2`！**

## 3. 从仓库抽屉领料（详见 `stock_reuse_list.csv`）

- `ESP32-C3 SuperMini` ×1
- `0805 1%` 电阻共 `13` 颗（`2.2Ω×1, 1k×2, 2.4k×1, 5.1k×3, 10k×1, 51k×1, 100k×2, 470k×2`）
- 通用 SMD：`U2(TP4056), U3(LM66100), Q1(AO3400A), Q2(AO3401A), D1–D4(B5819W), J1(TYPE-C 6P), J3(S2B-PH), RT1(NTC), LED1–2, C1–C6, C8–C16`
- 全 **`M2` DIN912 杯头（圆柱头）内六角螺丝**：`M2×8` ×4（后盖）+ `M2×6` ×6（主板）+ **`M2×4×3.2` 双斜滚花铜热熔螺母 ×10**
- 耗材：`1.5 mm` 黑色 EVA ×2（`64×36 mm`）、**`T-9000`** 透明电子胶、**`3M VHB 4905`** 双条（`10×38×0.5 mm`）、`Kapton` / 美纹纸、`Sn42Bi58` 锡膏
"""
    (SELF_DIR / "shopping_guide.md").write_text(guide_md, encoding="utf-8")
    print(f"Exported self-procurement files: buy_list={len(buy_rows)} rows, stock_reuse={len(stock_rows)} rows, shopping_guide.md.")


def write_readme() -> None:
    readme = """hygrothermograph-calendar v7.3 生产与采购导出包（已加入 .gitignore，不提交 Git）
================================================================================

目录结构（嘉立创打样与自行采购严格分离，不含 SMT/贴片服务文件）：

production/
├── README.txt                                  # 本说明文件
├── jlcpcb/                                     # 【全部交给嘉立创 / 立创商城（仅裸板打样 + 买料 + 3D 打印）】
│   ├── pcb/
│   │   ├── hygrothermograph-calendar_gerber_jlcpcb.zip   # 直接上传嘉立创 PCB 裸板下单
│   │   └── gerbers/                                      # 解压后的原始 Gerber + PTH/NPTH 钻孔
│   ├── lcsc/
│   │   ├── lcsc_bom_to_buy.csv                 # 立创商城本次需新购（J2, L1, SW1/SW2 共 3 项）
│   │   └── lcsc_bom_full_pcb.csv               # 整板完整 BOM（标注新购 / 库存复用 / 电阻本）
│   └── 3d_print/
│       ├── front_shell.step / .stl             # 一体前壳（建议正面朝下打印，零悬垂免支撑）
│       ├── rear_cover.step / .stl              # 3.20 mm 齐平后盖（外背面朝下打印）
│       └── button_caps.step / .stl             # 2 枚顶置深导向键帽
└── self_procurement/                           # 【自行采购与仓库备料（非嘉立创）】
    ├── buy_list_non_jlcpcb.csv                 # 淘宝 / 拼多多 / 大连佳显外购清单
    ├── stock_reuse_list.csv                    # 仓库现有库存领料单（含 13 颗 0805 电阻明细）
    └── shopping_guide.md                       # 采购说明与关键避坑指南

嘉立创 PCB 裸板下单参数：
- 尺寸：73.6 × 56.2 mm，2 层板，板厚 1.6 mm，FR-4
- 最小线宽/线距：0.15 mm / 0.15 mm，最小过孔：0.60 / 0.30 mm
- 焊接方式：不使用嘉立创 SMT/贴片服务；全部 SMD 由本人用 Sn42Bi58（138°C）锡膏在加热台单面 F.Cu 回流，直插/模块（U1/U4/SW1/SW2）手焊。

关键注意事项：
1. TC-1102N 开关必须买 6×6×4.3 mm (H=3.15 mm 短柄)，切勿买 8.5 mm 长柄 C406159！
2. 3D 打印推荐浅色 PETG / PLA+ 或嘉立创 9000R 光敏树脂；front_shell 正面朝下放置可实现 0° 悬垂免支撑。
3. 124065 电池插接 J3 前务必核对红黑线极性与 PCB 丝印 + / - 一致。
"""
    (PROD_DIR / "README.txt").write_text(readme, encoding="utf-8")


def main() -> None:
    if PROD_DIR.exists():
        shutil.rmtree(PROD_DIR)
    PROD_DIR.mkdir(parents=True, exist_ok=True)

    stocked_lcsc = load_stocked_lcsc()
    comps = load_pcb_components()
    print(f"Loaded {len(comps)} PCB components (excluding mounting holes) from {PCB_FILE.name}.")

    export_gerbers_and_drill()
    export_lcsc_boms(comps, stocked_lcsc)
    export_3d_print_files()
    export_self_procurement(comps, stocked_lcsc)
    write_readme()
    print(f"\nDone! Unified production package exported to:\n  {PROD_DIR}")


if __name__ == "__main__":
    main()
