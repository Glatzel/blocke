"""Generate, overlap-check, and ERC-verify the shared `eda-lib/` KiCad 10 library."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
EDA_LIB_DIR = SCRIPTS_DIR.parent
PYTHON_DIR = EDA_LIB_DIR / "python"
REPO_ROOT = EDA_LIB_DIR.parent

if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from blocke_eda.blocks import ALL_BLOCKS
from blocke_eda.footprints import export_footprints
from blocke_eda.parts import LIB_NAME
from blocke_eda.schematic import SchematicBuilder, stable_uid
from blocke_eda.symbols import BOX_SPECS, build_symbol_library

PROJECT_NAME = "eda-lib"


def find_kicad_cli() -> str | None:
    if cli := shutil.which("kicad-cli"):
        return cli
    conda_prefix = os.environ.get("CONDA_PREFIX")
    candidates = []
    if conda_prefix:
        candidates.append(Path(conda_prefix) / "kicad" / "bin" / "kicad-cli.exe")
        candidates.append(Path(conda_prefix) / "bin" / "kicad-cli")
    candidates.append(
        REPO_ROOT
        / "hygrothermograph-calendar"
        / ".pixi"
        / "envs"
        / "default"
        / "kicad"
        / "bin"
        / "kicad-cli.exe"
    )
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return None


def write_lib_tables() -> None:
    sym_table = (
        "(sym_lib_table\n"
        "  (version 7)\n"
        f'  (lib (name "{LIB_NAME}")(type "KiCad")(uri "${{KIPRJMOD}}/symbols/{LIB_NAME}.kicad_sym")(options "")(descr "Shared blocke schematic symbols"))\n'
        ")\n"
    )
    fp_table = (
        "(fp_lib_table\n"
        "  (version 7)\n"
        f'  (lib (name "{LIB_NAME}")(type "KiCad")(uri "${{KIPRJMOD}}/footprints/{LIB_NAME}.pretty")(options "")(descr "Shared blocke footprints"))\n'
        ")\n"
    )
    (EDA_LIB_DIR / "sym-lib-table").write_text(sym_table, encoding="utf-8")
    (EDA_LIB_DIR / "fp-lib-table").write_text(fp_table, encoding="utf-8")


def write_kicad_project() -> None:
    pro = {
        "board": {"3dviewports": [], "design_settings": {}},
        "erc": {"erc_exclusions": [], "meta": {"version": 0}},
        "libraries": {
            "pinned_footprint_libs": [LIB_NAME],
            "pinned_symbol_libs": [LIB_NAME],
        },
        "meta": {"filename": f"{PROJECT_NAME}.kicad_pro", "version": 3},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [],
    }
    (EDA_LIB_DIR / f"{PROJECT_NAME}.kicad_pro").write_text(
        json.dumps(pro, indent=2) + "\n", encoding="utf-8"
    )


def verify_symbol_internal_spacing() -> None:
    """Checks that left and right pin names inside every box symbol never overlap."""
    issues: list[str] = []
    for name, _ref, _val, _fp, _desc, hw, _hh, pdefs, _lcsc in BOX_SPECS:
        by_y: dict[float, list[tuple[str, str]]] = {}
        for p in pdefs:
            by_y.setdefault(p.y, []).append((p.side, p.name))
        for y, items in by_y.items():
            lefts = [nm for side, nm in items if side == "L"]
            rights = [nm for side, nm in items if side == "R"]
            if lefts and rights:
                lw = max(len(s) for s in lefts) * 0.90 + 1.2
                rw = max(len(s) for s in rights) * 0.90 + 1.2
                if lw + rw > hw * 2.0 - 1.0:
                    issues.append(
                        f"Symbol {name} y={y}: left={lefts} ({lw:.1f}mm) + right={rights} ({rw:.1f}mm) > width {hw * 2:.1f}mm"
                    )
    if issues:
        for msg in issues:
            print(f"[SYM OVERLAP] {msg}")
        raise SystemExit(1)
    print(f"[SYM] Checked {len(BOX_SPECS)} box symbols -> 0 internal pin-name overlaps")


def build_sheets_and_verify_top() -> tuple[Path, list[SchematicBuilder]]:
    sheets_dir = EDA_LIB_DIR / "sheets"
    sheets_dir.mkdir(parents=True, exist_ok=True)
    for stale in sheets_dir.glob("*.kicad_sch"):
        stale.unlink()

    top = SchematicBuilder(
        project_name=PROJECT_NAME,
        sheet_id="verify_top",
        title="blocke eda-lib Master Verification Schematic (All 13 Reusable Sheets)",
        comment="Instantiates every reusable hierarchical sheet to verify zero KiCad 10 ERC violations",
        rev="v1.1",
        paper="A1",
        label_mode="local",
    )

    top.add_box(20, 20, 220, 62, "Master Verification Power Flags")
    for idx, rail in enumerate(
        ("GND", "VBUS_LIPO", "VBUS_18650", "VBUS_21700", "VBUS_USB16")
    ):
        top.add_sym(
            "PWR_FLAG",
            f"#FLG0{idx + 1}",
            "PWR_FLAG",
            "",
            42 + idx * 38,
            46,
            {"1": rail},
            in_bom=False,
        )

    verify_wiring: dict[str, dict[str, str]] = {
        "power_lipo_1s_tp4056": {
            "GND": "GND",
            "VBUS": "VBUS_LIPO",
            "VBAT": "NC",
            "VSYS": "VSYS_LIPO",
            "VBAT_ADC": "VBAT_ADC_LIPO",
        },
        "power_18650_1s": {
            "GND": "GND",
            "VBUS": "VBUS_18650",
            "VBAT": "NC",
            "VSYS": "VSYS_18650",
            "VBAT_ADC": "NC",
        },
        "power_21700_1s": {
            "GND": "GND",
            "VBUS": "VBUS_21700",
            "VBAT": "NC",
            "VSYS": "VSYS_21700",
            "VBAT_ADC": "NC",
        },
        "power_ldo_me6211_3v3": {
            "VIN": "VSYS_18650",
            "EN": "VSYS_18650",
            "GND": "GND",
            "VOUT_3V3": "WROOM_3V3",
        },
        "usb_c_16p_native": {
            "GND": "GND",
            "VBUS": "VBUS_USB16",
            "USB_DP": "USB_DP",
            "USB_DN": "USB_DN",
        },
        "mcu_esp32c3_wroom02u": {
            "3V3": "WROOM_3V3",
            "GND": "GND",
            "GPIO4": "EPD_SCK",
            "GPIO5": "EPD_MOSI",
            "GPIO6": "EPD_DC",
            "GPIO7": "EPD_RST",
            "GPIO8": "ENC_A",
            "GPIO9": "NC",
            "GPIO10": "EPD_BUSY",
            "GPIO0": "BZ_PWM",
            "GPIO1": "BTN_OUT",
            "GPIO2": "EPD_CS",
            "GPIO3": "VBAT_ADC_LIPO",
            "USB_DP": "USB_DP",
            "USB_DN": "USB_DN",
            "GPIO20_RX": "I2C_SDA",
            "GPIO21_TX": "I2C_SCL",
        },
        "mcu_esp32c3_zero": {
            "VSYS": "VSYS_LIPO",
            "GND": "GND",
            "3V3": "ZERO_3V3",
            "GPIO0": "NC",
            "GPIO1": "NC",
            "GPIO2": "NC",
            "GPIO3": "NC",
            "GPIO4": "NC",
            "GPIO5": "NC",
            "GPIO6": "NC",
            "GPIO7": "NC",
            "GPIO8": "ENC_B",
            "GPIO9": "NC",
            "GPIO10": "NC",
            "GPIO18": "NC",
            "GPIO19": "NC",
            "GPIO20": "I2C_SDA",
            "GPIO21": "I2C_SCL",
        },
        "eink_24p_ssd1680": {
            "3V3": "WROOM_3V3",
            "GND": "GND",
            "EPD_MOSI": "EPD_MOSI",
            "EPD_SCK": "EPD_SCK",
            "EPD_CS": "EPD_CS",
            "EPD_DC": "EPD_DC",
            "EPD_RST": "EPD_RST",
            "EPD_BUSY": "EPD_BUSY",
        },
        "sensor_gy_sht40": {
            "3V3": "ZERO_3V3",
            "GND": "GND",
            "I2C_SDA": "I2C_SDA",
            "I2C_SCL": "I2C_SCL",
        },
        "sensor_sht40_ic": {
            "3V3": "WROOM_3V3",
            "GND": "GND",
            "I2C_SDA": "I2C_SDA",
            "I2C_SCL": "I2C_SCL",
        },
        "ui_button_rc": {
            "3V3": "WROOM_3V3",
            "GND": "GND",
            "BTN_OUT": "BTN_OUT",
        },
        "ui_ec11_encoder": {
            "3V3": "WROOM_3V3",
            "GND": "GND",
            "ENC_A": "ENC_A",
            "ENC_B": "ENC_B",
            "ENC_SW": "NC",
        },
        "audio_buzzer_passive": {
            "VSYS": "VSYS_21700",
            "GND": "GND",
            "BZ_PWM": "BZ_PWM",
        },
    }

    built: list[SchematicBuilder] = [top]
    # 4 spacious columns x 4 rows on A1 (841 x 594 mm) with generous 190mm X / 105mm Y pitch
    for idx, meta in enumerate(ALL_BLOCKS):
        sheet_uuid = stable_uid(f"sheet_inst_{meta.name}")
        sub_path = f"/{top.root_uuid}/{sheet_uuid}"
        sub = SchematicBuilder(
            project_name=PROJECT_NAME,
            sheet_id=meta.name,
            title=f"{meta.title} [{meta.status}]",
            comment=meta.summary,
            rev="v1.1",
            paper=meta.paper,
            label_mode="local",
            instance_path=sub_path,
        )
        meta.builder(sub, origin=(50.0, 20.0), ref_base=meta.ref_base, emit_ports=True)
        sheet_file = f"sheets/{meta.name}.kicad_sch"
        (EDA_LIB_DIR / sheet_file).write_text(sub.render(), encoding="utf-8")
        built.append(sub)

        col, row = idx % 4, idx // 4
        sx = 50.0 + col * 195.0
        sy = 85.0 + row * 105.0
        top.add_sheet(
            sheet_name=meta.name,
            sheet_file=sheet_file,
            sheet_uuid=sheet_uuid,
            x=sx,
            y=sy,
            w=91.44,
            ports=list(meta.ports),
            port_nets=verify_wiring[meta.name],
            page_num=str(idx + 2),
        )

    verify_path = EDA_LIB_DIR / f"{PROJECT_NAME}.kicad_sch"
    verify_path.write_text(top.render(), encoding="utf-8")
    return verify_path, built


def verify_all_overlaps(builders: list[SchematicBuilder]) -> None:
    total_issues = 0
    for sch in builders:
        issues = sch.find_overlaps()
        if issues:
            print(f"[OVERLAP] {sch.sheet_id}: {len(issues)} issue(s)")
            for msg in issues[:15]:
                print(f"  - {msg}")
            total_issues += len(issues)
    if total_issues > 0:
        raise SystemExit(1)
    print(f"[LAYOUT] Checked {len(builders)} schematics -> 0 text/body overlaps!")


def run_kicad_verification(verify_path: Path) -> None:
    cli = find_kicad_cli()
    if not cli:
        print("[WARN] kicad-cli not found; skipping ERC/netlist verification.")
        return

    out_dir = EDA_LIB_DIR / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    erc_json = out_dir / "erc.json"
    netlist_xml = out_dir / "netlist.xml"

    print(f"[ERC] Running kicad-cli sch erc on {verify_path.name}...")
    res = subprocess.run(
        [
            cli,
            "sch",
            "erc",
            "--severity-all",
            "--format",
            "json",
            "-o",
            str(erc_json),
            str(verify_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads(erc_json.read_text(encoding="utf-8"))
    violations = [
        (sh.get("path", "/"), v)
        for sh in data.get("sheets", [])
        for v in sh.get("violations", [])
    ]
    print(f"[ERC] Total violations: {len(violations)} (exit={res.returncode})")
    for path, v in violations:
        print(
            f"  - [{v.get('severity')}] {path}: {v.get('type')} — {v.get('description')}"
        )
    if violations:
        raise SystemExit(1)

    print("[NETLIST] Exporting kicadxml netlist...")
    subprocess.run(
        [
            cli,
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "-o",
            str(netlist_xml),
            str(verify_path),
        ],
        check=True,
    )

    svg_dir = out_dir / "svg"
    svg_dir.mkdir(parents=True, exist_ok=True)
    for stale in svg_dir.glob("*.svg"):
        stale.unlink()
    subprocess.run(
        [cli, "sch", "export", "svg", "-o", str(svg_dir), str(verify_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    coord_re = re.compile(r"[ML]\s*([0-9]+(?:\.[0-9]+)?)\s+([0-9]+(?:\.[0-9]+)?)")
    svg_overlaps = 0
    total_texts = 0
    for svg in sorted(svg_dir.glob("*.svg")):
        root = ET.parse(svg).getroot()
        vb = [float(v) for v in root.attrib["viewBox"].split()]
        pw, ph = vb[2], vb[3]
        tboxes: list[tuple[str, float, float, float, float]] = []
        for g in root.iter():
            if g.tag.endswith("g") and "stroked-text" in g.attrib.get("class", ""):
                desc = ""
                xs: list[float] = []
                ys: list[float] = []
                for ch in g.iter():
                    if ch.tag.endswith("desc") and ch.text:
                        desc = ch.text.strip()
                    elif ch.tag.endswith("path") and "d" in ch.attrib:
                        for m in coord_re.finditer(ch.attrib["d"]):
                            xs.append(float(m.group(1)))
                            ys.append(float(m.group(2)))
                if not xs:
                    continue
                x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
                if x0 < 12.2 or y0 < 12.2 or x1 > pw - 12.2 or y1 > ph - 12.2:
                    continue
                if x0 >= pw - 122 and y0 >= ph - 46:
                    continue
                tboxes.append((desc, x0, y0, x1, y1))
        total_texts += len(tboxes)
        for i in range(len(tboxes)):
            d1, x0, y0, x1, y1 = tboxes[i]
            for j in range(i + 1, len(tboxes)):
                d2, a0, b0, a1, b1 = tboxes[j]
                if x0 < a1 and x1 > a0 and y0 < b1 and y1 > b0:
                    overlap_x = min(x1, a1) - max(x0, a0)
                    overlap_y = min(y1, b1) - max(y0, b0)
                    if overlap_x > 0.05 and overlap_y > 0.05:
                        print(
                            f"  [SVG OVERLAP] {svg.name}: {d1!r} <-> {d2!r} ({overlap_x:.2f}x{overlap_y:.2f}mm)"
                        )
                        svg_overlaps += 1
    if svg_overlaps:
        raise SystemExit(1)
    print(
        f"[OK] Netlist exported ({netlist_xml.stat().st_size} bytes), ERC = 0 violations, "
        f"SVG text audit = 0 overlaps across {total_texts} rendered labels!"
    )


def main() -> None:
    verify_symbol_internal_spacing()

    sym_dir = EDA_LIB_DIR / "symbols"
    sym_dir.mkdir(parents=True, exist_ok=True)
    (sym_dir / f"{LIB_NAME}.kicad_sym").write_text(
        build_symbol_library(), encoding="utf-8"
    )

    fps = export_footprints(
        REPO_ROOT, EDA_LIB_DIR / "footprints" / f"{LIB_NAME}.pretty"
    )
    print(f"[FP] Exported {len(fps)} footprints into footprints/{LIB_NAME}.pretty")

    write_lib_tables()
    write_kicad_project()
    verify_path, builders = build_sheets_and_verify_top()
    print(f"[SCH] Generated {len(ALL_BLOCKS)} reusable sheets + {verify_path.name}")

    verify_all_overlaps(builders)
    run_kicad_verification(verify_path)


if __name__ == "__main__":
    main()
