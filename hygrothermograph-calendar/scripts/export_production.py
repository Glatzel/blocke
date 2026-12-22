"""Export unified, cleanly separated production & procurement package for hygrothermograph-calendar.

Generates ``hygrothermograph-calendar/production/`` (gitignored) with two strictly separated areas:
  - ``jlcpcb/``           : Bare PCB Gerbers/Drill zip and LCSC BOMs (no SMT/PCBA, no 3D printing)
  - ``self_procurement/`` : Laser-cut 4.00 mm acrylic STEP files & cut list, external buys, stock reuse checklist, and shopping guide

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
SELF_DIR = PROD_DIR / "self_procurement"
ACRYLIC_DIR = SELF_DIR / "acrylic_laser_cut"

PROJECT_NAME = "hygrothermograph-calendar"
GERBER_LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
GERBER_ZIP = PCB_OUT_DIR / f"{PROJECT_NAME}_gerber_jlcpcb.zip"

# Items bought new from LCSC (matching docs/bom.md Section 1)
LCSC_NEW_BUY_REFS = {"J2", "L1"}
# Uniform 4.00 mm laser-cut PMMA acrylic enclosure parts (name, qty, color, notes)
ACRYLIC_PARTS: tuple[tuple[str, int, str, str], ...] = (
    ("front_plate", 1, "高透透明", "实心前板，四角 Ø2.85 mm 热熔螺母通孔，墨水屏直压内侧"),
    ("rear_plate", 1, "磨砂/透明", "平板后盖，上下 12 条对流散热槽 + 四角 Ø2.30 mm 过孔"),
    ("bottom_wall", 1, "磨砂/透明", "底侧壁，前后榫头 + 垫块/锁块榫槽"),
    ("top_wall", 1, "磨砂/透明", "顶侧壁，双 Ø12.00 mm PBS-33B 按钮孔"),
    ("left_wall", 1, "磨砂/透明", "左侧壁，USB-C 切口 + 4 条 SHT40 进气槽"),
    ("right_wall", 1, "磨砂/透明", "右侧壁"),
    ("pcb_spacer", 4, "磨砂/透明", "PCB 四角 H1-H4 榫接垫块（4.00 mm 厚）"),
    ("rear_lock_block", 4, "磨砂/透明", "后盖四角 Ø2.85 mm 热熔螺母锁块（4.00 mm 厚）"),
)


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

    # 1. Only the 2 items to buy new from LCSC (aligned with docs/bom.md Section 1)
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
            note = "上接式" if ref == "J2" else "SSD1680升压电感"
        elif ref == "U1":
            status = "仓库已有库存 (parts/non-lcsc-bom.csv)"
            note = "ESP32-C3 SuperMini 邮票孔/排针模块，手焊"
        elif ref == "U4":
            status = "需自行采购 (非立创)"
            note = "GY-SHT40 模块 + 2.54mm 1x4P 90° 裸弯排针，手焊"
        elif ref == "J4":
            status = "需自行采购 (非立创)"
            note = "2x PBS-33B 面板安装按钮飞线焊盘"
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


def export_acrylic_files() -> None:
    """Copy the 8 uniform 4.00 mm laser-cut PMMA acrylic STEP files and write acrylic_cut_list.csv."""
    ACRYLIC_DIR.mkdir(parents=True, exist_ok=True)
    cut_rows: list[dict[str, str]] = []
    total_qty = 0
    for idx, (name, qty, color, note) in enumerate(ACRYLIC_PARTS, 1):
        src = ENC_OUT / f"{name}.step"
        if not src.exists():
            raise FileNotFoundError(
                f"Missing acrylic STEP file: {src} (run enclosure/verify_assembly.py first)"
            )
        dst = ACRYLIC_DIR / f"{name}.step"
        shutil.copy2(src, dst)
        total_qty += qty
        cut_rows.append({
            "序号": str(idx),
            "零件文件": f"{name}.step",
            "材料与板厚": "4.00 mm PMMA 亚克力",
            "推荐颜色": color,
            "数量": str(qty),
            "说明": note,
        })

    cut_list_path = ACRYLIC_DIR / "acrylic_cut_list.csv"
    with cut_list_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cut_rows[0].keys()))
        w.writeheader()
        w.writerows(cut_rows)
    print(f"Exported {len(ACRYLIC_PARTS)} acrylic STEP files ({total_qty} pcs total) to {ACRYLIC_DIR.name}/.")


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
            "备注": "建议整排购买（1x40P 掰 4P 使用）",
        },
        {
            "序号": "3",
            "名称": "PBS-33B 面板安装自复位按钮",
            "规格 / 参数": "M12x0.75 无锁自复位圆形按钮（Ø17.5 面圈，Ø12.00 mm 安装孔）",
            "单台用量": "2",
            "状态": "需购买",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "装入 TopWall 双 Ø12.00 mm 顶孔，飞线焊至主板 J4",
        },
        {
            "序号": "4",
            "名称": "124065 (4000 mAh) 带保护板 3.7V 软包锂电",
            "规格 / 参数": "65 x 40 x 12 mm，自带 5 重保护板 + PHR-2 (JST-PH 2.0 2P) 插头",
            "单台用量": "1",
            "状态": "需购买",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "插 J3 前务必核对红黑线极性与 PCB 丝印 +/- 一致！双条 3M 4905 直粘后板中部，避开上下散热孔",
        },
        {
            "序号": "5",
            "名称": "4.00 mm 激光切割 PMMA 亚克力外壳全套",
            "规格 / 参数": "共 8 种图纸 / 14 片（详见 acrylic_laser_cut/acrylic_cut_list.csv）",
            "单台用量": "1 套",
            "状态": "需切割",
            "推荐渠道": "淘宝激光切割",
            "备注": "front_plate 选高透透明，其余可选磨砂/透明；方案 B 四侧壁 UV 胶粘接，前后板螺丝可拆",
        },
        {
            "序号": "6",
            "名称": "大连佳显 GDEY027T91 2.7\" 黑白墨水屏裸屏",
            "规格 / 参数": "264x176，SSD1680，70.42 x 45.80 x 1.04 mm",
            "单台用量": "1",
            "状态": "已购 2 块（无需重复购买）",
            "推荐渠道": "大连佳显",
            "备注": "横屏 LandscapeFpcRight（正面看排线在右侧）；直压透明前板内侧（免钢化玻璃）",
        },
        {
            "序号": "7",
            "名称": "桌面折叠支架 / 钕铁硼磁铁",
            "规格 / 参数": "外置折叠手机支架，或 10x2 / 12x3 mm N52 磁铁",
            "单台用量": "1",
            "状态": "选配",
            "推荐渠道": "淘宝 / 拼多多",
            "备注": "后板四角带 4 颗 M2x8 螺丝头 + 尼龙垫片（可选配硅胶脚垫）",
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
            "位号 / 编号": "后板 x4 + H1-H4",
            "物料 / 规格": "M2x8 DIN912 304不锈钢杯头内六角螺丝",
            "单台用量": "8",
            "用途 / 备注": "仅四角固定：PCB 四角 H1-H4 x4（H5/H6 空置）+ 后板四角 x4",
        },
        {
            "类别": "紧固件",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "热熔螺母 x8",
            "物料 / 规格": "M2x4x3.2 双斜滚花黄铜热熔螺母",
            "单台用量": "8",
            "用途 / 备注": "FrontPlate 四角 x4 + RearLockBlock 四角 x4（Ø2.85 mm 激光导孔，与 4.00 mm 亚克力齐平）",
        },
        {
            "类别": "紧固件",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "尼龙垫片 x8",
            "物料 / 规格": "M2x5x1 mm PA66 尼龙平垫片（ID=2.2, OD=5.0, T=1.0 mm）",
            "单台用量": "8",
            "用途 / 备注": "垫在全部 8 颗 M2x8 螺丝头下，保护亚克力表面并绝缘 PCB 孔周",
        },
        {
            "类别": "缓冲材料",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "屏幕背垫",
            "物料 / 规格": "1.5 mm 单面背胶黑色 EVA 泡棉片 (64.0 x 36.0 mm)",
            "单台用量": "2",
            "用途 / 备注": "双层叠厚 ~2.94 mm，顶托裸屏直压透明前板",
        },
        {
            "类别": "胶水 / 胶带",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "四侧壁中框粘接",
            "物料 / 规格": "低粘度无影 UV 胶 + 365 nm 紫光手电",
            "单台用量": "少量",
            "用途 / 备注": "方案 B：环保无溶剂，仅粘接四块侧壁四角榫卯中框；前后板严禁粘胶",
        },
        {
            "类别": "胶水 / 胶带",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "电池固定",
            "物料 / 规格": "3M VHB 4905 透明丙烯酸泡棉胶 (10 x 38 x 0.5 mm)",
            "单台用量": "2 条",
            "用途 / 备注": "将 124065 电池居中 (Z∈[11.5,51.5]) 直粘 RearPlate 内壁，避开上下 12 条散热槽",
        },
        {
            "类别": "胶带耗材",
            "来源文件": "parts/non-lcsc-bom.csv",
            "位号 / 编号": "遮蔽/绝缘/定位",
            "物料 / 规格": "Kapton 高温胶带 + 低粘美纹纸胶带",
            "单台用量": "少量",
            "用途 / 备注": "UV 固化时捆紧校方中框、压螺母防划伤及电气绝缘",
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

本目录与 `../jlcpcb/` 严格分开，仅包含 **激光切割亚克力图纸、淘宝/拼多多/大连佳显外购清单** 及 **仓库现有库存领料清单**。

## 1. 需要外部新购（详见 `buy_list_non_jlcpcb.csv`）

| 物料 | 数量 | 渠道 | 必看提醒 |
| :--- | :---: | :--- | :--- |
| `4.00 mm` PMMA 亚克力激光切割（`acrylic_laser_cut/`） | 1 套（14 片） | 淘宝激光切割 | `front_plate` 选高透透明，其余磨砂/透明均可 |
| `PBS-33B` 面板安装无锁自复位按钮（`M12×0.75`） | 2 | 淘宝 / PDD | 匹配 `TopWall` 双 `Ø12.00 mm` 顶孔，飞线焊至 `J4` |
| `GY-SHT40` 温湿度模块（`13×12 mm`） | 1 | 淘宝 / PDD | 核对左侧 4 针顺序：下到上 `VIN / GND / SCL / SDA` |
| `2.54 mm` 1×4P 90° **裸弯排针** | 1（可整排买） | 淘宝 / PDD | **无胶壳单排弯针**，不是带壳插座 |
| `124065`（`4000 mAh`）带 5 重保护板软包锂电 | 1 | 淘宝 / PDD | **插 `J3` 前务必核对红/黑线极性与 PCB 丝印 `+ / -` 一致！** |
| 大连佳显 `GDEY027T91` 裸屏 | 1 | 大连佳显 | **已购 2 块，无需重复下单**（直压透明前板，免钢化玻璃） |
| 折叠桌面支架 / `10×2` 或 `12×3 mm` 磁铁 | 1 | 淘宝 / PDD | 选配 |

## 2. 立创商城别忘买（已放在 `../jlcpcb/lcsc/lcsc_bom_to_buy.csv`）

- `J2`：`AFC07-S24ECC-00` 24P 0.5 mm **上接式** ZIF 座（`C11092`）×1
- `L1`：`47 µH` 屏蔽电感 `CDRH4D18C / CDRH4D28C`（`C17627941`）×1

## 3. 从仓库抽屉领料（详见 `stock_reuse_list.csv`）

- `ESP32-C3 SuperMini` ×1
- `0805 1%` 电阻（从电阻本取用）
- 通用 SMD：`U2(TP4056), U3(LM66100), Q1(AO3400A), Q2(AO3401A), D1–D4(B5819W), J1(TYPE-C 6P), J3(S2B-PH), RT1(NTC), LED1–2, C1–C6, C8–C16`
- 全 **`M2` 四角热熔紧固**：**`M2×8` DIN912 ×8 + `M2×4×3.2` 双斜滚花热熔螺母 ×8 + `M2×5×1` PA66 尼龙平垫片 ×8**（仅 PCB `H1–H4` + 后板四角；`H5/H6` 空置）
- 耗材：`1.5 mm` 黑色 EVA ×2（`64×36 mm`）、**低粘度无影 UV 胶 + 365 nm 紫光手电**（仅粘四侧壁中框）、**`3M VHB 4905`** 双条（`10×38×0.5 mm`）、`Kapton` / 美纹纸、`Sn42Bi58` 锡膏
"""
    (SELF_DIR / "shopping_guide.md").write_text(guide_md, encoding="utf-8")
    print(f"Exported self-procurement files: buy_list={len(buy_rows)} rows, stock_reuse={len(stock_rows)} rows, shopping_guide.md.")


def write_readme() -> None:
    readme = """hygrothermograph-calendar v8.0 生产与采购导出包（已加入 .gitignore，不提交 Git）
================================================================================

目录结构（嘉立创 PCB 打样/买料 与 自行激光切割/采购 严格分离，不含 SMT 与 3D 打印）：

production/
├── README.txt                                  # 本说明文件
├── jlcpcb/                                     # 【嘉立创 / 立创商城（仅裸板打样 + 买料）】
│   ├── pcb/
│   │   ├── hygrothermograph-calendar_gerber_jlcpcb.zip   # 直接上传嘉立创 PCB 裸板下单
│   │   └── gerbers/                                      # 解压后的原始 Gerber + PTH/NPTH 钻孔
│   └── lcsc/
│       ├── lcsc_bom_to_buy.csv                 # 立创商城本次需新购（J2, L1 共 2 项）
│       └── lcsc_bom_full_pcb.csv               # 整板完整 BOM（标注新购 / 库存复用 / 电阻本）
└── self_procurement/                           # 【自行采购、亚克力切割与仓库备料（非嘉立创）】
    ├── acrylic_laser_cut/                      # 等厚 4.00 mm PMMA 亚克力 8 种 STEP 文件 + 切割清单（共 14 片）
    │   └── acrylic_cut_list.csv
    ├── buy_list_non_jlcpcb.csv                 # 淘宝 / 拼多多 / 大连佳显外购清单
    ├── stock_reuse_list.csv                    # 仓库现有库存领料单
    └── shopping_guide.md                       # 采购说明与关键避坑指南

嘉立创 PCB 裸板下单参数：
- 尺寸：75.2 × 56.2 mm，2 层板，板厚 1.6 mm，FR-4
- 最小线宽/线距：0.15 mm / 0.15 mm，最小过孔：0.60 / 0.30 mm
- 焊接方式：不使用嘉立创 SMT/贴片服务；全部 SMD 用 Sn42Bi58（138°C）锡膏在加热台单面 F.Cu 回流，U1/U4/J4 手焊。

关键注意事项：
1. 外壳全部采用统一 4.00 mm 激光切割 PMMA 亚克力，取消 3D 打印与钢化玻璃，墨水屏直压透明前板。
2. 方案 B：仅四块侧壁之间的四角榫卯用低粘度无影 UV 胶（365 nm 固化，环保无溶剂）粘成一体中框；前后板严禁沾胶，保持螺丝可拆。
3. 全机共 8 颗 M2×8 DIN912 螺丝 + 8 颗 M2×4×3.2 热熔螺母 + 8 片 M2×5×1 PA66 尼龙平垫片（仅 PCB 四角 H1–H4 与后板四角）。
4. 124065 电池居中贴于后板内壁（Z∈[11.5, 51.5]），避免遮挡上下 12 条对流散热槽；插接 J3 前务必核对红黑线极性。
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
    export_acrylic_files()
    export_self_procurement(comps, stocked_lcsc)
    write_readme()
    print(f"\nDone! Unified production package exported to:\n  {PROD_DIR}")


if __name__ == "__main__":
    main()
