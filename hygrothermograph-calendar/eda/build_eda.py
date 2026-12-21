"""Generate KiCad 10 schematic, symbol library, footprints, and Freerouting 45-deg routed
2-layer PCB for hygrothermograph-calendar v3.0 (SINGLE PCB = screen backplate!).

Board: 99.8 x 54.0 x 1.6 mm (aux_axis_origin at center 100.0, 100.0; JLCPCB <=100x100 free tier)
  - B.Cu faces FRONT (+Z_local toward viewer):
      * Mirror-flat left/center (dx in [-49.61, +20.81], dy in [-22.90, +22.90]) supports
        1.0 mm EVA foam + GDEY027T91 bare glass (ZERO through-hole pins protruding!).
      * ONLY 3 hand-soldered parts on right edge of B.Cu (with >= 3 mm drag-solder clearance):
          - J2 (AFC07-S24ECC-00 top-contact ZIF, mouth opens LEFT to unbent 0-deg dog-leg FPC!)
          - SW1 (TS-1187A C318884, CAL) & SW2 (TS-1187A C318884, FCST) front buttons (12 mm pitch)
  - F.Cu faces BACK (-Z_local toward battery):
      * Single-pass 10x10 cm hot-plate SMD assembly (Sn42Bi58, no stencil).
      * Castellated SMD ESP32-C3 SuperMini (U1) & GY-SHT40 (U4 — no duplicate R9/R10/C7!).
      * Left-edge USB-C J1 + TP4056 charger + NTC (upper-left, above horizontal thermal slot).
      * Lower-left GY-SHT40 (below horizontal thermal slot, next to cool intake vents).
      * Bare 18650 protection (DW01A + FS8205A + AO3401A) + LM66100 + VBAT ADC divider.
      * SSD1680 boost/charge-pump (L1, Q1, R15, D1-D3, C8-C16).
  - Routing: Specctra DSN -> Freerouting 2.6.0 (45-deg push-and-shove) -> SES -> GND zone refill.

PCB-to-enclosure mapping (180 deg rotation around X-axis, matrix [1,0,0,0, 0,-1,0,0, 0,0,-1,Z_bcu, 0,0,0,1]):
    X_local = +dx_pcb
    Y_local = +dy_pcb  (positive dy_pcb = TOP in enclosure!)
    Z_local = Z_bcu - Z_step  (B.Cu at Z_step=0.0 -> Z_local=Z_bcu facing +Z FRONT; F.Cu at 1.51 -> -Z BACK)

Usage (via local pixi.toml openjdk):
    C:\\Users\\Glatzel\\.pixi\\envs\\base\\kicad\\bin\\python.exe eda/build_eda.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request
import uuid

EDA_DIR = Path(__file__).resolve().parent
PROJ_DIR = EDA_DIR.parent
REPO_ROOT = PROJ_DIR.parent
OUT_DIR = EDA_DIR / "output"
REF_EDA = REPO_ROOT / "bike-speedometer" / "eda"
REF_PRETTY = REF_EDA / "bike-speedometer.pretty"
LOCAL_PRETTY = EDA_DIR / "hygrothermograph-calendar.pretty"
KICAD_FP_ROOT = Path(r"C:\Users\Glatzel\.pixi\envs\base\kicad\share\kicad\footprints")

LIB_NAME = "hygrothermograph-calendar"
PROJECT_NAME = "hygrothermograph-calendar"
NS = uuid.UUID("c7f2a801-4d19-4b88-9e32-55a10f8c3001")

# Shared mechanical coordinates (exact from 3814156599GDEY027T91--CAD.pdf)
BOARD_W = 99.8
BOARD_H = 54.0
BOARD_R = 2.5
PANEL_CX_PCB = -14.40  # Glass X in [-49.61, +20.81], Y in [-22.90, +22.90]
FPC_TIP_X = PANEL_CX_PCB + 59.21  # +44.81 mm
FPC_CY = 9.11
MOUNT_HOLES = [(-46.5, -24.5), (46.5, -24.5), (-46.5, 24.5), (46.5, 24.5)]


def uid(tag: str) -> str:
    return str(uuid.uuid5(NS, tag))


# ---------------------------------------------------------------------------
# 1. Footprints & Project Files
# ---------------------------------------------------------------------------
REF_FPS = [
    "C0805.kicad_mod",
    "R0805.kicad_mod",
    "LED0805-RD.kicad_mod",
    "LED0805-R-RD.kicad_mod",
    "SOD-123_L2.7-W1.6-LS3.7-RD-1.kicad_mod",
    "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR.kicad_mod",
    "SOT-363_SC-70-6.kicad_mod",
    "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP.kicad_mod",
    "USB-C-SMD_10P-P1.00-L6.8-W8.9.kicad_mod",
    "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN.kicad_mod",
    "FPC-SMD_24P-P0.50_AFC07-S24ECC-00.kicad_mod",
    "IND-SMD_L4.9-W4.9_CDRH4D28C.kicad_mod",
    "MountingHole_2.2mm_M2_NPTH.kicad_mod",
    "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5.kicad_mod",
]

KICAD_SYS_FPS = [
    KICAD_FP_ROOT / "Package_TO_SOT_SMD.pretty" / "SOT-23-6.kicad_mod",
]


def create_custom_footprints_with_pcbnew() -> None:
    import pcbnew

    def mm(v: float) -> int:
        return pcbnew.FromMM(v)

    def v2(x: float, y: float) -> pcbnew.VECTOR2I:
        return pcbnew.VECTOR2I(mm(x), mm(y))

    def add_rect(fp: pcbnew.FOOTPRINT, x0: float, y0: float, x1: float, y1: float, layer, width: float = 0.12) -> None:
        r = pcbnew.PCB_SHAPE(fp)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(v2(x0, y0))
        r.SetEnd(v2(x1, y1))
        r.SetLayer(layer)
        r.SetWidth(mm(width))
        r.SetFilled(False)
        fp.Add(r)

    def add_smd_pad(fp: pcbnew.FOOTPRINT, num: str, x: float, y: float, w: float = 2.2, h: float = 1.6) -> None:
        pad = pcbnew.PAD(fp)
        pad.SetNumber(num)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT)
        pad.SetPosition(v2(x, y))
        pad.SetSize(v2(w, h))
        pad.SetLayerSet(pad.SMDMask())
        fp.Add(pad)

    def save_fp(fp: pcbnew.FOOTPRINT, name: str) -> None:
        fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, name))
        one = pcbnew.BOARD()
        one.Add(fp)
        tmp_pcb = EDA_DIR / f"_tmp_{name}.kicad_pcb"
        pcbnew.SaveBoard(str(tmp_pcb), one)
        txt = tmp_pcb.read_text(encoding="utf-8")
        tmp_pcb.unlink()
        start = txt.index(f'(footprint "{LIB_NAME}:{name}"')
        depth = 0
        end = start
        for i in range(start, len(txt)):
            if txt[i] == "(":
                depth += 1
            elif txt[i] == ")":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        fp_txt = txt[start:end].replace(f'(footprint "{LIB_NAME}:{name}"', f'(footprint "{name}"', 1)
        out = LOCAL_PRETTY / f"{name}.kicad_mod"
        out.write_text(fp_txt + "\n", encoding="utf-8")
        assert pcbnew.FootprintLoad(str(LOCAL_PRETTY), name) is not None, f"Failed to reload {out}"

    tmp_b = pcbnew.BOARD()

    # 1. ESP32-C3 SuperMini (castellated F.Cu SMD -> ZERO pins protruding under display glass!)
    sm = pcbnew.FOOTPRINT(tmp_b)
    sm.SetReference("REF**")
    sm.SetValue("ESP32-C3_SuperMini_SMD")
    sm.Reference().SetPosition(v2(0, -12.8))
    sm.Value().SetPosition(v2(0, 12.8))
    sm.Reference().SetTextSize(v2(0.85, 0.85))
    sm.Reference().SetTextThickness(mm(0.13))
    sm.Value().SetVisible(False)
    sm.SetAttributes(pcbnew.FP_SMD)
    add_rect(sm, -9.0, -11.26, 9.0, 11.26, pcbnew.F_SilkS, 0.12)
    add_rect(sm, -9.0, -11.26, 9.0, 11.26, pcbnew.F_Fab, 0.10)
    add_rect(sm, -4.5, -12.3, 4.5, -7.5, pcbnew.F_Fab, 0.10)
    add_rect(sm, -3.5, 6.8, 3.5, 11.0, pcbnew.F_Fab, 0.10)
    add_rect(sm, -9.5, -12.5, 9.5, 11.6, pcbnew.F_CrtYd, 0.05)
    c1 = pcbnew.PCB_SHAPE(sm)
    c1.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c1.SetCenter(v2(-9.8, -8.89))
    c1.SetEnd(v2(-9.55, -8.89))
    c1.SetLayer(pcbnew.F_SilkS)
    c1.SetWidth(mm(0.25))
    c1.SetFilled(True)
    sm.Add(c1)
    for label, yy in (("USB-C", -9.4), ("ANT", 9.1)):
        t = pcbnew.PCB_TEXT(sm)
        t.SetText(label)
        t.SetPosition(v2(0, yy))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(v2(0.8, 0.8))
        t.SetTextThickness(mm(0.13))
        sm.Add(t)
    for i in range(8):
        add_smd_pad(sm, str(i + 1), -7.62, -8.89 + i * 2.54, 2.2, 1.55)
    for i in range(8):
        add_smd_pad(sm, str(9 + i), 7.62, 8.89 - i * 2.54, 2.2, 1.55)
    save_fp(sm, "ESP32-C3-SuperMini_2x8P_SMD")

    # 2. GY-SHT40 breakout module (F.Cu SMD pads -> ZERO pins protruding under display glass!)
    sht = pcbnew.FOOTPRINT(tmp_b)
    sht.SetReference("REF**")
    sht.SetValue("GY-SHT40_SMD")
    sht.Reference().SetPosition(v2(0, -7.2))
    sht.Value().SetPosition(v2(0, 7.2))
    sht.Reference().SetTextSize(v2(0.85, 0.85))
    sht.Reference().SetTextThickness(mm(0.13))
    sht.Value().SetVisible(False)
    sht.SetAttributes(pcbnew.FP_SMD)
    add_rect(sht, -6.5, -6.0, 6.5, 6.0, pcbnew.F_SilkS, 0.12)
    add_rect(sht, -6.5, -6.0, 6.5, 6.0, pcbnew.F_Fab, 0.10)
    add_rect(sht, -6.8, -6.3, 6.8, 6.3, pcbnew.F_CrtYd, 0.05)
    for i, lbl in enumerate(("VIN", "GND", "SCL", "SDA")):
        py = -3.81 + i * 2.54
        add_smd_pad(sht, str(i + 1), -5.2, py, 2.2, 1.55)
        tl = pcbnew.PCB_TEXT(sht)
        tl.SetText(lbl)
        tl.SetPosition(v2(-2.2, py))
        tl.SetLayer(pcbnew.F_SilkS)
        tl.SetTextSize(v2(0.8, 0.8))
        tl.SetTextThickness(mm(0.12))
        sht.Add(tl)
    tmod = pcbnew.PCB_TEXT(sht)
    tmod.SetText("GY-SHT40")
    tmod.SetPosition(v2(2.6, 0.0))
    tmod.SetLayer(pcbnew.F_SilkS)
    tmod.SetTextSize(v2(0.8, 0.8))
    tmod.SetTextThickness(mm(0.12))
    sht.Add(tmod)
    save_fp(sht, "GY-SHT40_13x12_Left4P_SMD")


def setup_project_files() -> None:
    if LOCAL_PRETTY.exists():
        # Clean obsolete footprints from v2.0
        for old in ("SW_Tactile_SKHH_Angled.kicad_mod", "ESP32-C3-SuperMini_2x8P.kicad_mod", "GY-SHT40_13x12_Left4P.kicad_mod"):
            p = LOCAL_PRETTY / old
            if p.exists():
                p.unlink()
    LOCAL_PRETTY.mkdir(parents=True, exist_ok=True)
    for fn in REF_FPS:
        src = REF_PRETTY / fn
        if src.exists():
            txt = src.read_text(encoding="utf-8")
            txt = re.sub(r'\t\(model "\$\{KIPRJMOD\}/[^"]+".*?\n\t\)\n?', "", txt, flags=re.S)
            (LOCAL_PRETTY / fn).write_text(txt, encoding="utf-8")
    for src in KICAD_SYS_FPS:
        shutil.copy2(src, LOCAL_PRETTY / src.name)
    create_custom_footprints_with_pcbnew()

    (EDA_DIR / "fp-lib-table").write_text(
        f'(fp_lib_table\n  (version 7)\n  (lib (name "{LIB_NAME}")(type "KiCad")'
        f'(uri "${{KIPRJMOD}}/{LIB_NAME}.pretty")(options "")(descr "Project footprints"))\n)\n',
        encoding="utf-8",
    )
    (EDA_DIR / "sym-lib-table").write_text(
        f'(sym_lib_table\n  (version 7)\n  (lib (name "{LIB_NAME}")(type "KiCad")'
        f'(uri "${{KIPRJMOD}}/{LIB_NAME}.kicad_sym")(options "")(descr "Project symbols"))\n)\n',
        encoding="utf-8",
    )
    pro_src = (REF_EDA / "bike-speedometer.kicad_pro").read_text(encoding="utf-8")
    (EDA_DIR / f"{PROJECT_NAME}.kicad_pro").write_text(
        pro_src.replace("bike-speedometer", PROJECT_NAME), encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# 2. Symbol Library
# ---------------------------------------------------------------------------
def build_sym_text(prefix: str = "") -> str:
    ref_sym = (REF_EDA / "bike-speedometer.kicad_sym").read_text(encoding="utf-8")
    ref_sym = ref_sym.replace("bike-speedometer:", f"{LIB_NAME}:")

    extra = f"""
	(symbol "{prefix}ESP32-C3-SuperMini"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "U" (at -11.43 13.97 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "ESP32-C3 SuperMini" (at -11.43 -13.97 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:ESP32-C3-SuperMini_2x8P_SMD" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "ESP32-C3 SuperMini castellated SMD 2x8P 22.52x18.0mm" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "ESP32-C3-SuperMini_0_1"
			(rectangle (start -11.43 11.43) (end 11.43 -11.43) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "ESP32-C3-SuperMini_1_1"
			(pin bidirectional line (at -13.97 8.89 0) (length 2.54) (name "GPIO5" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 6.35 0) (length 2.54) (name "GPIO6" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 3.81 0) (length 2.54) (name "GPIO7" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 1.27 0) (length 2.54) (name "GPIO8_LED" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 -1.27 0) (length 2.54) (name "GPIO9_BOOT" (effects (font (size 1.016 1.016)))) (number "5" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 -3.81 0) (length 2.54) (name "GPIO10" (effects (font (size 1.016 1.016)))) (number "6" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 -6.35 0) (length 2.54) (name "GPIO20_RX" (effects (font (size 1.016 1.016)))) (number "7" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -13.97 -8.89 0) (length 2.54) (name "GPIO21_TX" (effects (font (size 1.016 1.016)))) (number "8" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at 13.97 8.89 180) (length 2.54) (name "5V_VSYS" (effects (font (size 1.016 1.016)))) (number "16" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at 13.97 6.35 180) (length 2.54) (name "GND" (effects (font (size 1.016 1.016)))) (number "15" (effects (font (size 1.016 1.016)))))
			(pin power_out line (at 13.97 3.81 180) (length 2.54) (name "3V3" (effects (font (size 1.016 1.016)))) (number "14" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at 13.97 1.27 180) (length 2.54) (name "GPIO4" (effects (font (size 1.016 1.016)))) (number "13" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at 13.97 -1.27 180) (length 2.54) (name "GPIO3" (effects (font (size 1.016 1.016)))) (number "12" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at 13.97 -3.81 180) (length 2.54) (name "GPIO2" (effects (font (size 1.016 1.016)))) (number "11" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at 13.97 -6.35 180) (length 2.54) (name "GPIO1" (effects (font (size 1.016 1.016)))) (number "10" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at 13.97 -8.89 180) (length 2.54) (name "GPIO0" (effects (font (size 1.016 1.016)))) (number "9" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
	(symbol "{prefix}GY-SHT40"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "U" (at -7.62 6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "GY-SHT40" (at -7.62 -6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:GY-SHT40_13x12_Left4P_SMD" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "GY-SHT40 breakout module (built-in I2C pull-ups & 100nF cap), 13x12mm left 4P SMD" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "GY-SHT40_0_1"
			(rectangle (start -7.62 5.08) (end 7.62 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "GY-SHT40_1_1"
			(pin power_in line (at -10.16 3.81 0) (length 2.54) (name "VIN" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at -10.16 1.27 0) (length 2.54) (name "GND" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin input line (at -10.16 -1.27 0) (length 2.54) (name "SCL" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin bidirectional line (at -10.16 -3.81 0) (length 2.54) (name "SDA" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
	(symbol "{prefix}DW01A"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "U" (at -7.62 6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "DW01A" (at -7.62 -6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:SOT-23-6" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "1S Li-Ion battery protection IC (SOT-23-6, C351410)" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "DW01A_0_1"
			(rectangle (start -7.62 5.08) (end 7.62 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "DW01A_1_1"
			(pin output line (at -10.16 2.54 0) (length 2.54) (name "OD" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin input line (at -10.16 0.0 0) (length 2.54) (name "CS" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin output line (at -10.16 -2.54 0) (length 2.54) (name "OC" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin no_connect line (at 10.16 -2.54 180) (length 2.54) (name "TD" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at 10.16 2.54 180) (length 2.54) (name "VCC" (effects (font (size 1.016 1.016)))) (number "5" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at 10.16 0.0 180) (length 2.54) (name "GND" (effects (font (size 1.016 1.016)))) (number "6" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
	(symbol "{prefix}FS8205A"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "U" (at -7.62 6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "FS8205A" (at -7.62 -6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:SOT-23-6" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "Dual N-ch 20V 6A MOSFET (SOT-23-6, C2830320)" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "FS8205A_0_1"
			(rectangle (start -7.62 5.08) (end 7.62 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "FS8205A_1_1"
			(pin passive line (at -10.16 2.54 0) (length 2.54) (name "S1" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin passive line (at -10.16 0.0 0) (length 2.54) (name "D1" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin passive line (at -10.16 -2.54 0) (length 2.54) (name "S2" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin input line (at 10.16 -2.54 180) (length 2.54) (name "G1" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
			(pin input line (at 10.16 0.0 180) (length 2.54) (name "G2" (effects (font (size 1.016 1.016)))) (number "5" (effects (font (size 1.016 1.016)))))
			(pin passive line (at 10.16 2.54 180) (length 2.54) (name "D2" (effects (font (size 1.016 1.016)))) (number "6" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
	(symbol "{prefix}TS-1187A"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "SW" (at -5.08 5.08 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "TS-1187A" (at -5.08 -5.08 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "Stocked 5.1x5.1mm SMD tactile switch (TS-1187A, C318884)" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "TS-1187A_0_1"
			(rectangle (start -5.08 3.81) (end 5.08 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "TS-1187A_1_1"
			(pin passive line (at -7.62 1.27 0) (length 2.54) (name "1" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin passive line (at 7.62 1.27 180) (length 2.54) (name "2" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin passive line (at -7.62 -1.27 0) (length 2.54) (name "3" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin passive line (at 7.62 -1.27 180) (length 2.54) (name "4" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
	(symbol "{prefix}PWR_FLAG"
		(power) (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))
		(exclude_from_sim no) (in_bom no) (on_board no) (in_pos_files no) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "#FLG" (at 0 1.905 0) (hide yes) (effects (font (size 1.27 1.27))))
		(property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))
		(property "Description" "Power flag" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))
		(symbol "PWR_FLAG_0_1"
			(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none)))
		)
		(symbol "PWR_FLAG_1_1"
			(pin power_out line (at 0 0 90) (length 0) (name "pwr" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
"""
    idx = ref_sym.rfind(")")
    body = ref_sym[:idx] + extra + ")\n"
    if prefix:
        body = re.sub(r'\n\t\(symbol "([^"]+)"', rf'\n\t(symbol "{prefix}\1"', body)
        body = body.replace(f'"{prefix}{prefix}', f'"{prefix}')
        first = body.find('\t(symbol "')
        last = body.rfind(")")
        return body[first:last]
    return body


# ---------------------------------------------------------------------------
# 3. Schematic Builder (R9/R10/C7 removed — GY-SHT40 already populates them!)
# ---------------------------------------------------------------------------
def sch_pin(dx_sym: float, dy_sym: float, sx: float, sy: float) -> tuple[float, float]:
    return (round(sx + dx_sym, 2), round(sy - dy_sym, 2))


SYM_PINS: dict[str, dict[str, tuple[float, float, str]]] = {
    "R_0805": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "C_0805": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "NTC_0805": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "L_47uH": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "D_MBR0530": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "LED_CHRG": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "LED_STDBY": {"2": (-5.08, 0, "L"), "1": (5.08, 0, "R")},
    "USB_C_6P": {
        "2": (-10.16, 3.81, "L"), "5": (-10.16, 1.27, "L"), "3": (-10.16, -1.27, "L"), "4": (-10.16, -3.81, "L"),
        "1": (10.16, 3.81, "R"), "6": (10.16, 1.27, "R"), "0": (10.16, -1.27, "R"),
    },
    "TP4056": {
        "4": (-11.43, 6.35, "L"), "8": (-11.43, 3.81, "L"), "1": (-11.43, 1.27, "L"),
        "2": (-11.43, -1.27, "L"), "3": (-11.43, -3.81, "L"), "9": (-11.43, -6.35, "L"),
        "5": (11.43, 6.35, "R"), "7": (11.43, 3.81, "R"), "6": (11.43, 1.27, "R"),
    },
    "JST_PH_2P": {"1": (-10.16, 1.27, "L"), "2": (-10.16, -1.27, "L"), "3": (10.16, 1.27, "R"), "4": (10.16, -1.27, "R")},
    "LM66100DCK": {
        "1": (-10.16, 2.54, "L"), "3": (-10.16, 0.0, "L"), "2": (-10.16, -2.54, "L"),
        "6": (10.16, 2.54, "R"), "5": (10.16, 0.0, "R"), "4": (10.16, -2.54, "R"),
    },
    "DW01A": {
        "1": (-10.16, 2.54, "L"), "2": (-10.16, 0.0, "L"), "3": (-10.16, -2.54, "L"),
        "4": (10.16, -2.54, "R"), "5": (10.16, 2.54, "R"), "6": (10.16, 0.0, "R"),
    },
    "FS8205A": {
        "1": (-10.16, 2.54, "L"), "2": (-10.16, 0.0, "L"), "3": (-10.16, -2.54, "L"),
        "4": (10.16, -2.54, "R"), "5": (10.16, 0.0, "R"), "6": (10.16, 2.54, "R"),
    },
    "ESP32-C3-SuperMini": {
        "1": (-13.97, 8.89, "L"), "2": (-13.97, 6.35, "L"), "3": (-13.97, 3.81, "L"), "4": (-13.97, 1.27, "L"),
        "5": (-13.97, -1.27, "L"), "6": (-13.97, -3.81, "L"), "7": (-13.97, -6.35, "L"), "8": (-13.97, -8.89, "L"),
        "16": (13.97, 8.89, "R"), "15": (13.97, 6.35, "R"), "14": (13.97, 3.81, "R"), "13": (13.97, 1.27, "R"),
        "12": (13.97, -1.27, "R"), "11": (13.97, -3.81, "R"), "10": (13.97, -6.35, "R"), "9": (13.97, -8.89, "R"),
    },
    "GY-SHT40": {"1": (-10.16, 3.81, "L"), "2": (-10.16, 1.27, "L"), "3": (-10.16, -1.27, "L"), "4": (-10.16, -3.81, "L")},
    "AFC07-S24ECC-00": {
        **{str(i): (-15.24, 15.24 - (i - 1) * 2.54, "L") for i in range(1, 14)},
        **{str(i): (15.24, 15.24 - (i - 14) * 2.54, "R") for i in range(14, 27)},
    },
    "Q_NMOS_SI2302": {"1": (-7.62, 1.27, "L"), "3": (7.62, 1.27, "R"), "2": (7.62, -1.27, "R")},
    "Q_PMOS_AO3401A": {"1": (-7.62, 1.27, "L"), "2": (7.62, 1.27, "R"), "3": (7.62, -1.27, "R")},
    "TS-1187A": {"1": (-7.62, 1.27, "L"), "2": (7.62, 1.27, "R"), "3": (-7.62, -1.27, "L"), "4": (7.62, -1.27, "R")},
    "PWR_FLAG": {"1": (0, 0, "D")},
}


class SchematicBuilder:
    def __init__(self, project_name: str, title: str, comment: str) -> None:
        self.project_name = project_name
        self.root_uuid = uid(f"sch_root_{project_name}")
        self.title = title
        self.comment = comment
        self.items: list[str] = []
        self.seq = 0

    def _u(self, tag: str) -> str:
        self.seq += 1
        return uid(f"{self.project_name}_{tag}_{self.seq}")

    def add_box(self, x0: float, y0: float, x1: float, y1: float, title: str) -> None:
        self.items.append(
            f'\t(rectangle (start {x0} {y0}) (end {x1} {y1}) (stroke (width 0.25) (type dash)) (fill (type none)) (uuid "{self._u("rect")}"))'
        )
        self.items.append(
            f'\t(text "{title}" (exclude_from_sim no) (at {x0 + 2.54} {y0 + 3.81} 0) '
            f'(effects (font (size 2.0 2.0) (bold yes)) (justify left)) (uuid "{self._u("txt")}"))'
        )

    def add_sym(
        self, sym: str, ref: str, val: str, fp: str, x: float, y: float,
        nets: dict[str, str], lcsc: str = "", dnp: bool = False, in_bom: bool = True,
    ) -> None:
        x = round(round(x / 2.54) * 2.54, 2)
        y = round(round(y / 2.54) * 2.54, 2)
        su = self._u(f"sym_{ref}")
        pins_xml = "\n".join(f'\t\t(pin "{p}" (uuid "{self._u(f"p_{ref}_{p}")}"))' for p in SYM_PINS[sym])
        dnp_str = "yes" if dnp else "no"
        bom_str = "yes" if in_bom else "no"
        lcsc_prop = (
            f'\n\t\t(property "LCSC" "{lcsc}" (at {x} {y} 0) (hide yes) (effects (font (size 1.0 1.0))))'
            if lcsc else ""
        )
        self.items.append(
            f'\t(symbol (lib_id "{LIB_NAME}:{sym}") (at {x} {y} 0) (unit 1)\n'
            f'\t\t(exclude_from_sim no) (in_bom {bom_str}) (on_board {bom_str}) (dnp {dnp_str})\n'
            f'\t\t(fields_autoplaced yes) (uuid "{su}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x} {y - 3.0} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Value" "{val}" (at {x} {y + 3.0} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Footprint" "{LIB_NAME}:{fp}" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Datasheet" "" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Description" "" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016)))){lcsc_prop}\n'
            f'{pins_xml}\n'
            f'\t\t(instances (project "{self.project_name}" (path "/{self.root_uuid}" (reference "{ref}") (unit 1))))\n'
            f'\t)'
        )
        for pnum, (dx, dy, side) in SYM_PINS[sym].items():
            px, py = sch_pin(dx, dy, x, y)
            net = nets.get(pnum, "NC")
            if net == "NC":
                self.items.append(f'\t(no_connect (at {px} {py}) (uuid "{self._u("nc")}"))')
            else:
                if side == "L":
                    wx, wy, rot, just = round(px - 2.54, 2), py, 180, "right"
                elif side == "R":
                    wx, wy, rot, just = round(px + 2.54, 2), py, 0, "left"
                else:
                    wx, wy, rot, just = px, round(py + 2.54, 2), 270, "right"
                self.items.append(
                    f'\t(wire (pts (xy {px} {py}) (xy {wx} {wy})) (stroke (width 0) (type default)) (uuid "{self._u("w")}"))'
                )
                self.items.append(
                    f'\t(global_label "{net}" (shape bidirectional) (at {wx} {wy} {rot}) (fields_autoplaced yes)\n'
                    f'\t\t(effects (font (size 1.016 1.016)) (justify {just})) (uuid "{self._u("gl")}")\n'
                    f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {wx} {wy} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
                    f'\t)'
                )

    def render(self) -> str:
        embedded = build_sym_text(prefix=f"{LIB_NAME}:")
        return (
            f'(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
            f'\t(uuid "{self.root_uuid}")\n\t(paper "A2")\n'
            f'\t(title_block\n\t\t(title "{self.title}")\n\t\t(comment 1 "{self.comment}")\n\t)\n'
            f'\t(lib_symbols\n{embedded}\n\t)\n'
            + "\n".join(self.items)
            + f'\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
        )


def build_main_schematic() -> None:
    s = SchematicBuilder(
        PROJECT_NAME,
        "hygrothermograph-calendar v3.0 (Single PCB = Screen Backplate)",
        "ESP32-C3 SuperMini SMD + GDEY027T91 unbent dog-leg FPC + GY-SHT40 SMD + TS-1187A x2 (front B.Cu) + DW01A/FS8205A/AO3401A",
    )

    s.add_box(20, 20, 205, 70, "Power Flags (ERC)")
    for idx, net in enumerate(("GND", "VBUS", "B_POS", "B_NEG", "DW_VCC")):
        s.add_sym("PWR_FLAG", f"#FLG0{idx+1}", "PWR_FLAG", "", 36 + idx * 34, 50, {"1": net}, in_bom=False)

    s.add_box(20, 80, 195, 225, "1. USB-C Charging (Left Edge) & TP4056 (500 mA + 0-45 C NTC)")
    s.add_sym("USB_C_6P", "J1", "TYPE-C-31-M-17", "USB-C-SMD_10P-P1.00-L6.8-W8.9", 55, 115, {
        "2": "VBUS", "5": "VBUS", "3": "CC1", "4": "CC2", "1": "GND", "6": "GND", "0": "GND"
    }, lcsc="C283540")
    s.add_sym("R_0805", "R1", "5.1k", "R0805", 55, 142, {"1": "CC1", "2": "GND"})
    s.add_sym("R_0805", "R2", "5.1k", "R0805", 55, 157, {"1": "CC2", "2": "GND"})
    s.add_sym("TP4056", "U2", "TP4056", "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP", 125, 125, {
        "4": "VBUS", "8": "VBUS", "1": "NTC_TEMP", "2": "PROG", "3": "GND", "9": "GND",
        "5": "VBAT", "7": "CHRG_N", "6": "STDBY_N"
    }, lcsc="C382139")
    s.add_sym("R_0805", "R3", "2.4k", "R0805", 125, 158, {"1": "PROG", "2": "GND"})
    s.add_sym("R_0805", "R11", "5.1k", "R0805", 125, 173, {"1": "VBUS", "2": "NTC_TEMP"})
    s.add_sym("NTC_0805", "RT1", "10k B3950", "R0805", 125, 188, {"1": "NTC_TEMP", "2": "GND"}, lcsc="C2892549")
    s.add_sym("R_0805", "R12", "51k", "R0805", 125, 203, {"1": "NTC_TEMP", "2": "GND"})
    s.add_sym("LED_CHRG", "LED1", "RED", "LED0805-RD", 172, 108, {"2": "VBUS", "1": "CHRG_A"}, lcsc="C84256")
    s.add_sym("R_0805", "R4", "1k", "R0805", 172, 123, {"1": "CHRG_A", "2": "CHRG_N"})
    s.add_sym("LED_STDBY", "LED2", "GREEN", "LED0805-R-RD", 172, 143, {"1": "VBUS", "2": "STDBY_A"}, lcsc="C2297")
    s.add_sym("R_0805", "R5", "1k", "R0805", 172, 158, {"1": "STDBY_A", "2": "STDBY_N"})

    s.add_box(20, 235, 195, 395, "2. Bare 18650 Protection (DW01A+FS8205A+AO3401A), LM66100 & ADC")
    s.add_sym("JST_PH_2P", "J3", "S2B-PH-SM4-TB", "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN", 55, 262, {
        "1": "B_POS", "2": "B_NEG", "3": "GND", "4": "GND"
    }, lcsc="C295747")
    s.add_sym("Q_PMOS_AO3401A", "Q2", "AO3401A", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", 120, 255, {
        "1": "GND", "2": "VBAT", "3": "B_POS"
    }, lcsc="C15127")
    s.add_sym("DW01A", "U5", "DW01A", "SOT-23-6", 55, 298, {
        "1": "DW_OD", "2": "DW_CS", "3": "DW_OC", "4": "NC", "5": "DW_VCC", "6": "B_NEG"
    }, lcsc="C351410")
    s.add_sym("FS8205A", "U6", "FS8205A", "SOT-23-6", 120, 298, {
        "1": "B_NEG", "2": "FS_DRAIN", "3": "GND", "4": "DW_OD", "5": "DW_OC", "6": "FS_DRAIN"
    }, lcsc="C2830320")
    s.add_sym("R_0805", "R16", "100R", "R0805", 55, 326, {"1": "B_POS", "2": "DW_VCC"})
    s.add_sym("C_0805", "C17", "100nF 50V", "C0805", 55, 342, {"1": "DW_VCC", "2": "B_NEG"}, lcsc="C49678")
    s.add_sym("R_0805", "R17", "1k", "R0805", 55, 358, {"1": "DW_CS", "2": "GND"})

    s.add_sym("LM66100DCK", "U3", "LM66100DCKR", "SOT-363_SC-70-6", 120, 330, {
        "1": "VBAT", "3": "GND", "2": "GND", "6": "VSYS", "5": "NC", "4": "NC"
    }, lcsc="C2869734")
    s.add_sym("D_MBR0530", "D4", "B5819W", "SOD-123_L2.7-W1.6-LS3.7-RD-1", 120, 358, {
        "2": "VBUS", "1": "VSYS"
    }, lcsc="C8598")
    s.add_sym("C_0805", "C1", "10uF 25V", "C0805", 168, 255, {"1": "VBUS", "2": "GND"}, lcsc="C15850")
    s.add_sym("C_0805", "C2", "10uF 25V", "C0805", 168, 272, {"1": "VBAT", "2": "GND"}, lcsc="C15850")
    s.add_sym("C_0805", "C3", "10uF 25V", "C0805", 168, 289, {"1": "VSYS", "2": "GND"}, lcsc="C15850")
    s.add_sym("R_0805", "R13", "470k", "R0805", 168, 326, {"1": "VBAT", "2": "VBAT_ADC"})
    s.add_sym("R_0805", "R14", "470k", "R0805", 168, 342, {"1": "VBAT_ADC", "2": "GND"})
    s.add_sym("C_0805", "C6", "100nF 50V", "C0805", 168, 358, {"1": "VBAT_ADC", "2": "GND"}, lcsc="C49678")

    s.add_box(205, 20, 360, 210, "3. MCU — ESP32-C3 SuperMini (SMD) & Front Buttons (TS-1187A on B.Cu)")
    s.add_sym("ESP32-C3-SuperMini", "U1", "ESP32-C3 SuperMini", "ESP32-C3-SuperMini_2x8P_SMD", 282, 85, {
        "1": "EPD_MOSI", "2": "EPD_DC", "3": "EPD_RST", "4": "NC",
        "5": "NC", "6": "EPD_BUSY", "7": "I2C_SDA", "8": "I2C_SCL",
        "9": "BTN_CAL", "10": "BTN_FCST", "11": "EPD_CS", "12": "VBAT_ADC",
        "13": "EPD_SCK", "14": "3V3", "15": "GND", "16": "VSYS",
    })
    s.add_sym("R_0805", "R8", "10k", "R0805", 238, 138, {"1": "3V3", "2": "EPD_CS"})
    s.add_sym("R_0805", "R6", "100k", "R0805", 280, 138, {"1": "3V3", "2": "BTN_CAL"})
    s.add_sym("R_0805", "R7", "100k", "R0805", 322, 138, {"1": "3V3", "2": "BTN_FCST"})
    s.add_sym("C_0805", "C4", "100nF 50V", "C0805", 280, 155, {"1": "BTN_CAL", "2": "GND"}, lcsc="C49678")
    s.add_sym("C_0805", "C5", "100nF 50V", "C0805", 322, 155, {"1": "BTN_FCST", "2": "GND"}, lcsc="C49678")
    s.add_sym("TS-1187A", "SW1", "TS-1187A (CAL)", "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", 280, 182,
              {"1": "BTN_CAL", "2": "BTN_CAL", "3": "GND", "4": "GND"}, lcsc="C318884")
    s.add_sym("TS-1187A", "SW2", "TS-1187A (FCST)", "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", 325, 182,
              {"1": "BTN_FCST", "2": "BTN_FCST", "3": "GND", "4": "GND"}, lcsc="C318884")

    s.add_box(205, 220, 360, 310, "4. GY-SHT40 Module (Built-in pull-ups & 100nF — no external R9/R10/C7)")
    s.add_sym("GY-SHT40", "U4", "GY-SHT40", "GY-SHT40_13x12_Left4P_SMD", 262, 255, {
        "1": "3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"
    })

    s.add_box(370, 20, 565, 365, "5. GDEY027T91 (SSD1680) 24P Top-Contact ZIF (B.Cu, unbent dog-leg FPC) & Boost")
    s.add_sym("AFC07-S24ECC-00", "J2", "AFC07-S24ECC-00", "FPC-SMD_24P-P0.50_AFC07-S24ECC-00", 435, 95, {
        "1": "EPD_VCOM", "2": "EPD_VGL", "3": "EPD_VSL", "4": "EPD_VGH",
        "5": "EPD_VSH1", "6": "EPD_VPP", "7": "EPD_VDD", "8": "GND",
        "9": "3V3", "10": "3V3", "11": "EPD_MOSI", "12": "EPD_SCK",
        "13": "EPD_CS", "14": "EPD_DC", "15": "EPD_RST", "16": "EPD_BUSY",
        "17": "GND", "18": "NC", "19": "NC", "20": "EPD_VSH2",
        "21": "NC", "22": "EPD_RESE", "23": "EPD_GDR", "24": "NC",
        "25": "GND", "26": "GND",
    }, lcsc="C11092")
    s.add_sym("L_47uH", "L1", "47uH", "IND-SMD_L4.9-W4.9_CDRH4D28C", 415, 165, {"1": "3V3", "2": "EPD_SW"}, lcsc="C17627941")
    s.add_sym("Q_NMOS_SI2302", "Q1", "AO3400A", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", 415, 195, {
        "1": "EPD_GDR", "3": "EPD_SW", "2": "EPD_RESE"
    }, lcsc="C20917")
    s.add_sym("R_0805", "R15", "2.2R", "R0805", 415, 225, {"1": "EPD_RESE", "2": "GND"})
    s.add_sym("D_MBR0530", "D1", "B5819W", "SOD-123_L2.7-W1.6-LS3.7-RD-1", 495, 165, {"2": "EPD_SW", "1": "EPD_VGH"}, lcsc="C8598")
    s.add_sym("D_MBR0530", "D2", "B5819W", "SOD-123_L2.7-W1.6-LS3.7-RD-1", 495, 185, {"2": "EPD_SW", "1": "EPD_CP"}, lcsc="C8598")
    s.add_sym("D_MBR0530", "D3", "B5819W", "SOD-123_L2.7-W1.6-LS3.7-RD-1", 495, 205, {"1": "EPD_VGL", "2": "EPD_CP"}, lcsc="C8598")

    cap_nets = [
        ("C8", "EPD_VCOM", "GND"), ("C9", "EPD_VGL", "GND"), ("C10", "EPD_VSL", "GND"),
        ("C11", "EPD_VGH", "GND"), ("C12", "EPD_VSH1", "GND"), ("C13", "EPD_VPP", "GND"),
        ("C14", "EPD_VDD", "GND"), ("C15", "EPD_VSH2", "GND"), ("C16", "EPD_SW", "EPD_CP"),
    ]
    for idx, (ref, n1, n2) in enumerate(cap_nets):
        col, row = idx // 5, idx % 5
        s.add_sym("C_0805", ref, "1uF 50V", "C0805", 415 + col * 85, 260 + row * 19, {"1": n1, "2": n2}, lcsc="C28323")

    (EDA_DIR / f"{PROJECT_NAME}.kicad_sch").write_text(s.render(), encoding="utf-8")


# ---------------------------------------------------------------------------
# 4. Freerouting Helper (uses local pixi.toml openjdk!)
# ---------------------------------------------------------------------------
def find_pixi_java() -> str:
    local_java = PROJ_DIR / ".pixi" / "envs" / "default" / "Library" / "bin" / "java.exe"
    if local_java.exists():
        return str(local_java)
    local_java2 = PROJ_DIR / ".pixi" / "envs" / "default" / "bin" / "java"
    if local_java2.exists():
        return str(local_java2)
    return "java"


def ensure_freerouting_jar() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jar = OUT_DIR / "freerouting.jar"
    if jar.exists() and jar.stat().st_size > 1_000_000:
        return jar
    req = urllib.request.Request(
        "https://api.github.com/repos/freerouting/freerouting/releases/latest",
        headers={"User-Agent": "blocke-eda"},
    )
    data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    assets = [a for a in data["assets"] if a["name"].endswith(".jar") and "source" not in a["name"].lower()]
    url = assets[0]["browser_download_url"]
    print(f"Downloading {url} -> {jar}")
    urllib.request.urlretrieve(url, jar)
    return jar


# ---------------------------------------------------------------------------
# 5. KiCad 10 Single-PCB Layout & Freerouting 45-deg Routing
# ---------------------------------------------------------------------------
def build_pcb() -> None:
    import pcbnew

    def mm(v: float) -> int:
        return pcbnew.FromMM(v)

    def v2(x: float, y: float) -> pcbnew.VECTOR2I:
        return pcbnew.VECTOR2I(mm(x), mm(y))

    def add_edge_seg(board: pcbnew.BOARD, x0: float, y0: float, x1: float, y1: float) -> None:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.05))
        s.SetStart(v2(x0, y0))
        s.SetEnd(v2(x1, y1))
        board.Add(s)

    def add_edge_arc(board: pcbnew.BOARD, cx: float, cy: float, sx: float, sy: float, ang_deg: float) -> None:
        a = pcbnew.PCB_SHAPE(board)
        a.SetShape(pcbnew.SHAPE_T_ARC)
        a.SetLayer(pcbnew.Edge_Cuts)
        a.SetWidth(mm(0.05))
        a.SetCenter(v2(cx, cy))
        a.SetStart(v2(sx, sy))
        a.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang_deg, pcbnew.DEGREES_T))
        board.Add(a)

    def add_silk_text(board: pcbnew.BOARD, txt: str, x: float, y: float, size: float = 0.85, layer=pcbnew.F_SilkS) -> None:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt)
        t.SetPosition(v2(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.14))
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)

    def add_net(board: pcbnew.BOARD, name: str, net_map: dict) -> pcbnew.NETINFO_ITEM:
        if name in net_map:
            return net_map[name]
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        net_map[name] = ni
        return ni

    def place_fp(
        board: pcbnew.BOARD, fp_name: str, ref: str, val: str, x: float, y: float, rot_deg: float,
        pad_nets: dict[str, str], net_map: dict, lcsc: str = "", ref_offset: tuple[float, float] | None = None,
        back: bool = False, hide_ref: bool = False,
    ) -> pcbnew.FOOTPRINT:
        fp = pcbnew.FootprintLoad(str(LOCAL_PRETTY), fp_name)
        assert fp is not None, f"Failed loading {fp_name}"
        fp.SetReference(ref)
        fp.SetValue(val)
        fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, fp_name))
        fp.SetPosition(v2(x, y))
        board.Add(fp)
        if back:
            fp.Flip(v2(x, y), False)
        fp.SetOrientationDegrees(rot_deg)
        if lcsc:
            fp.SetField("LCSC", lcsc)
        if ref_offset is not None:
            fp.Reference().SetPosition(v2(x + ref_offset[0], y + ref_offset[1]))
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.80), mm(0.80)))
        fp.Reference().SetTextThickness(mm(0.13))
        if hide_ref:
            fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            pnum = pad.GetNumber()
            nname = pad_nets.get(pnum, "")
            if nname and nname != "NC":
                pad.SetNet(add_net(board, nname, net_map))
        return fp

    def add_zone_keepout(board: pcbnew.BOARD, x0: float, y0: float, x1: float, y1: float) -> None:
        for lyr in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(board)
            z.SetLayer(lyr)
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            ol = z.Outline()
            ol.NewOutline()
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                ol.Append(mm(x), mm(y))
            board.Add(z)

    def add_gnd_zone(board: pcbnew.BOARD, net_map: dict, x0: float, y0: float, x1: float, y1: float, layer) -> None:
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(add_net(board, "GND", net_map))
        z.SetLocalClearance(mm(0.20))
        z.SetMinThickness(mm(0.16))
        z.SetThermalReliefGap(mm(0.18))
        z.SetThermalReliefSpokeWidth(mm(0.22))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(0)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(mm(x), mm(y))
        board.Add(z)

    def add_via(board: pcbnew.BOARD, x: float, y: float, net_name: str, net_map: dict, size: float = 0.60, drill: float = 0.30) -> None:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(v2(x, y))
        v.SetWidth(mm(size))
        v.SetDrill(mm(drill))
        v.SetNet(add_net(board, net_name, net_map))
        board.Add(v)

    b = pcbnew.BOARD()
    ds = b.GetDesignSettings()
    ds.SetAuxOrigin(v2(100.0, 100.0))
    ds.m_TrackMinWidth = mm(0.15)
    ds.m_ViasMinSize = mm(0.60)
    ds.m_MinClearance = mm(0.15)
    ds.m_CopperEdgeClearance = mm(0.25)

    # JLCPCB-friendly netclasses exported to Specctra DSN for Freerouting!
    ns = ds.m_NetSettings
    default_nc = ns.GetDefaultNetclass()
    default_nc.SetTrackWidth(mm(0.18))
    default_nc.SetClearance(mm(0.15))
    default_nc.SetViaDiameter(mm(0.60))
    default_nc.SetViaDrill(mm(0.30))
    pwr_nc = pcbnew.NETCLASS("Power")
    pwr_nc.SetTrackWidth(mm(0.28))
    pwr_nc.SetClearance(mm(0.18))
    pwr_nc.SetViaDiameter(mm(0.60))
    pwr_nc.SetViaDrill(mm(0.30))
    ns.SetNetclass("Power", pwr_nc)
    for pn in ("VBUS", "VBAT", "VSYS", "3V3", "B_POS", "B_NEG"):
        ns.SetNetclassPatternAssignment(pn, "Power")

    net_map: dict = {}
    ox, oy = 100.0, 100.0
    hx, hy, r = BOARD_W / 2.0, BOARD_H / 2.0, BOARD_R

    # Rounded-rectangle 99.8 x 54.0 mm outline (NO FPC notch needed — unbent flat dog-leg FPC!)
    add_edge_seg(b, ox - hx + r, oy - hy, ox + hx - r, oy - hy)
    add_edge_arc(b, ox + hx - r, oy - hy + r, ox + hx - r, oy - hy, 90.0)
    add_edge_seg(b, ox + hx, oy - hy + r, ox + hx, oy + hy - r)
    add_edge_arc(b, ox + hx - r, oy + hy - r, ox + hx, oy + hy - r, 90.0)
    add_edge_seg(b, ox + hx - r, oy + hy, ox - hx + r, oy + hy)
    add_edge_arc(b, ox - hx + r, oy + hy - r, ox - hx + r, oy + hy, 90.0)
    add_edge_seg(b, ox - hx, oy + hy - r, ox - hx, oy - hy + r)
    add_edge_arc(b, ox - hx + r, oy - hy + r, ox - hx, oy - hy + r, 90.0)

    # Horizontal thermal isolation slot separating upper-left USB-C/TP4056 from lower-left GY-SHT40
    # Starts at dx=-45.8 (leaving 4.1 mm clear corridor on far left for 3V3 / copper edge clearance >= 0.25 mm)
    tslot = [(ox - 45.8, oy - 3.0), (ox - 24.0, oy - 3.0), (ox - 24.0, oy - 2.0), (ox - 45.8, oy - 2.0)]
    for i in range(4):
        add_edge_seg(b, *tslot[i], *tslot[(i + 1) % 4])
    # Rule area keepout margin (0.35 mm) around thermal slot so Freerouting honors board-edge clearance
    add_zone_keepout(b, ox - 46.15, oy - 3.35, ox - 23.65, oy - 1.65)

    # 4x M2.2 NPTH mounting holes outside the display glass Y ∈ [-22.90, +22.90]
    for idx, (mx, my) in enumerate(MOUNT_HOLES):
        place_fp(b, "MountingHole_2.2mm_M2_NPTH", f"H{idx+1}", "M2", ox + mx, oy + my, 0, {}, net_map, hide_ref=True)

    # ---------------- FRONT FACE (B.Cu, ONLY 3 hand-soldered parts!) ----------------
    # J2 AFC07-S24ECC-00 top-contact ZIF: mouth opens LEFT (-X) at X≈+40.41, pads at X≈+46.66,
    # pad 1 (EPD_VCOM = GD pin 24) at TOP (dy=+14.86), pad 24 (NC = GD pin 1) at BOTTOM (dy=+3.36)!
    j2_fp = place_fp(b, "FPC-SMD_24P-P0.50_AFC07-S24ECC-00", "J2", "AFC07-S24ECC-00", ox + FPC_TIP_X, oy + FPC_CY, -90, {
        "1": "EPD_VCOM", "2": "EPD_VGL", "3": "EPD_VSL", "4": "EPD_VGH",
        "5": "EPD_VSH1", "6": "EPD_VPP", "7": "EPD_VDD", "8": "GND",
        "9": "3V3", "10": "3V3", "11": "EPD_MOSI", "12": "EPD_SCK",
        "13": "EPD_CS", "14": "EPD_DC", "15": "EPD_RST", "16": "EPD_BUSY",
        "17": "GND", "18": "NC", "19": "NC", "20": "EPD_VSH2",
        "21": "NC", "22": "EPD_RESE", "23": "EPD_GDR", "24": "NC",
        "25": "GND", "26": "GND",
    }, net_map, lcsc="C11092", ref_offset=(0, 9.8), back=True)

    # Verify J2 exact orientation right in Python!
    j2_pads = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j2_fp.Pads()}
    print("J2 B.Cu pads check:", "p1=", tuple(round(v, 2) for v in j2_pads["1"]), "p24=", tuple(round(v, 2) for v in j2_pads["24"]), "p25=", tuple(round(v, 2) for v in j2_pads["25"]))
    # If flipped orientation put p1 below p24 or pads on left of tabs, auto-fix to +90
    if j2_pads["1"][1] < j2_pads["24"][1] or j2_pads["1"][0] < j2_pads["25"][0]:
        for rot_try in (90, -90, 0, 180):
            j2_fp.SetOrientationDegrees(rot_try)
            tp = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j2_fp.Pads()}
            if tp["1"][1] > tp["24"][1] and tp["1"][0] > tp["25"][0]:
                j2_pads = tp
                print(f"J2 auto-oriented to rot={rot_try}: p1={tuple(round(v,2) for v in tp['1'])}, p24={tuple(round(v,2) for v in tp['24'])}, p25={tuple(round(v,2) for v in tp['25'])}")
                break
    assert j2_pads["1"][1] > j2_pads["24"][1] and j2_pads["1"][0] > j2_pads["25"][0], f"J2 orientation wrong: {j2_pads['1']}, {j2_pads['24']}, {j2_pads['25']}"

    # Front tactile switches (TS-1187A C318884, 12.0 mm vertical pitch, clear of dog-leg FPC X_max=+34.60!)
    place_fp(b, "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", "SW1", "TS-1187A", ox + 42.0, oy - 4.5, 0,
             {"1": "BTN_CAL", "2": "BTN_CAL", "3": "GND", "4": "GND"}, net_map, lcsc="C318884", ref_offset=(0, 4.0), back=True)
    place_fp(b, "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", "SW2", "TS-1187A", ox + 42.0, oy - 16.5, 0,
             {"1": "BTN_FCST", "2": "BTN_FCST", "3": "GND", "4": "GND"}, net_map, lcsc="C318884", ref_offset=(0, -4.0), back=True)

    # ---------------- BACK FACE (F.Cu, single 10x10 cm hot-plate SMD reflow!) ----------------
    # USB-C J1 on LEFT (-X) edge, mouth opening LEFT (-X)
    j1_fp = place_fp(b, "USB-C-SMD_10P-P1.00-L6.8-W8.9", "J1", "TYPE-C-31-M-17", ox - 46.2, oy + 10.5, 90,
                     {"2": "VBUS", "5": "VBUS", "3": "CC1", "4": "CC2", "1": "GND", "6": "GND", "0": "GND"},
                     net_map, lcsc="C283540", ref_offset=(3.5, 0))
    j1_pads = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j1_fp.Pads()}
    if j1_pads["2"][0] < j1_pads["0"][0]:
        j1_fp.SetOrientationDegrees(-90)
        j1_pads = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j1_fp.Pads()}
    print("J1 LEFT USB-C check:", "rot=", j1_fp.GetOrientationDegrees(), "p2=", tuple(round(v, 2) for v in j1_pads["2"]), "p0=", tuple(round(v, 2) for v in j1_pads["0"]))

    # TP4056 + NTC + LEDs (upper-left, separated from GY-SHT40 by horizontal thermal slot!)
    place_fp(b, "R0805", "R1", "5.1k", ox - 38.0, oy + 16.5, 0, {"1": "CC1", "2": "GND"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R2", "5.1k", ox - 37.5, oy + 13.0, 0, {"1": "CC2", "2": "GND"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C1", "10uF", ox - 38.0, oy + 9.8, 0, {"1": "VBUS", "2": "GND"}, net_map, lcsc="C15850", ref_offset=(0, -1.6))
    place_fp(b, "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP", "U2", "TP4056", ox - 29.5, oy + 14.0, 0,
             {"4": "VBUS", "8": "VBUS", "1": "NTC_TEMP", "2": "PROG", "3": "GND", "9": "GND",
              "5": "VBAT", "7": "CHRG_N", "6": "STDBY_N"},
             net_map, lcsc="C382139", ref_offset=(0, 4.2))
    add_via(b, ox - 29.5, oy + 14.0, "GND", net_map, size=2.0, drill=1.2)
    place_fp(b, "R0805", "R3", "2.4k", ox - 34.5, oy + 6.5, 0, {"1": "PROG", "2": "GND"}, net_map, ref_offset=(0, -1.5))
    place_fp(b, "R0805", "R11", "5.1k", ox - 29.5, oy + 6.5, 0, {"1": "VBUS", "2": "NTC_TEMP"}, net_map, ref_offset=(0, -1.5))
    place_fp(b, "R0805", "RT1", "10k B3950", ox - 24.5, oy + 6.5, 0, {"1": "NTC_TEMP", "2": "GND"}, net_map, lcsc="C2892549", ref_offset=(0, -1.5))
    place_fp(b, "R0805", "R12", "51k", ox - 24.5, oy + 3.5, 0, {"1": "NTC_TEMP", "2": "GND"}, net_map, ref_offset=(0, -1.5))
    place_fp(b, "LED0805-RD", "LED1", "RED", ox - 34.5, oy + 21.5, 0, {"2": "VBUS", "1": "CHRG_A"}, net_map, lcsc="C84256", ref_offset=(0, 1.5))
    place_fp(b, "R0805", "R4", "1k", ox - 29.5, oy + 21.5, 0, {"1": "CHRG_A", "2": "CHRG_N"}, net_map, ref_offset=(0, 1.5))
    place_fp(b, "LED0805-R-RD", "LED2", "GREEN", ox - 24.5, oy + 21.5, 0, {"1": "VBUS", "2": "STDBY_A"}, net_map, lcsc="C2297", ref_offset=(0, 1.5))
    place_fp(b, "R0805", "R5", "1k", ox - 19.5, oy + 21.5, 0, {"1": "STDBY_A", "2": "STDBY_N"}, net_map, ref_offset=(0, 1.5))

    # GY-SHT40 SMD (lower-left, directly behind cool intake vents, below horizontal thermal slot!)
    # Built-in I2C pull-ups & 100nF cap on module -> R9/R10/C7 intentionally removed!
    place_fp(b, "GY-SHT40_13x12_Left4P_SMD", "U4", "GY-SHT40", ox - 39.0, oy - 14.0, 0,
             {"1": "3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}, net_map, ref_offset=(0, 7.2))

    # MCU — ESP32-C3 SuperMini castellated SMD (top-center, antenna facing +Y top edge!)
    place_fp(b, "ESP32-C3-SuperMini_2x8P_SMD", "U1", "ESP32-C3 SuperMini", ox - 2.0, oy + 12.5, 180, {
        "1": "EPD_MOSI", "2": "EPD_DC", "3": "EPD_RST", "4": "NC",
        "5": "NC", "6": "EPD_BUSY", "7": "I2C_SDA", "8": "I2C_SCL",
        "9": "BTN_CAL", "10": "BTN_FCST", "11": "EPD_CS", "12": "VBAT_ADC",
        "13": "EPD_SCK", "14": "3V3", "15": "GND", "16": "VSYS",
    }, net_map, ref_offset=(0, -12.6))
    # Antenna RF keepout at +Y top edge of SuperMini (rot=180 puts ANT at +Y!)
    add_zone_keepout(b, ox - 6.0, oy + 19.0, ox + 2.0, oy + 24.5)

    # Bare 18650 JST-PH Header J3 + DW01A + FS8205A + AO3401A + LM66100 + ADC divider (bottom-center)
    place_fp(b, "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN", "J3", "S2B-PH-SM4-TB", ox - 18.0, oy - 18.5, 0,
             {"1": "B_POS", "2": "B_NEG", "3": "GND", "4": "GND"}, net_map, lcsc="C295747", ref_offset=(0, -3.8))
    place_fp(b, "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "Q2", "AO3401A", ox - 18.0, oy - 10.5, 0,
             {"1": "GND", "2": "VBAT", "3": "B_POS"}, net_map, lcsc="C15127", ref_offset=(0, 2.2))
    place_fp(b, "SOT-23-6", "U5", "DW01A", ox - 8.5, oy - 14.5, 0,
             {"1": "DW_OD", "2": "DW_CS", "3": "DW_OC", "4": "NC", "5": "DW_VCC", "6": "B_NEG"},
             net_map, lcsc="C351410", ref_offset=(0, 2.5))
    place_fp(b, "SOT-23-6", "U6", "FS8205A", ox - 8.5, oy - 20.5, 0,
             {"1": "B_NEG", "2": "FS_DRAIN", "3": "GND", "4": "DW_OD", "5": "DW_OC", "6": "FS_DRAIN"},
             net_map, lcsc="C2830320", ref_offset=(0, -2.5))
    place_fp(b, "R0805", "R16", "100R", ox - 18.0, oy - 6.5, 0, {"1": "B_POS", "2": "DW_VCC"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "C0805", "C17", "100nF", ox - 8.5, oy - 9.0, 0, {"1": "DW_VCC", "2": "B_NEG"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R17", "1k", ox - 2.0, oy - 20.5, 0, {"1": "DW_CS", "2": "GND"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C2", "10uF", ox - 2.0, oy - 14.5, 0, {"1": "VBAT", "2": "GND"}, net_map, lcsc="C15850", ref_offset=(0, 1.6))

    place_fp(b, "SOT-363_SC-70-6", "U3", "LM66100DCKR", ox + 5.0, oy - 14.5, 0,
             {"1": "VBAT", "3": "GND", "2": "GND", "6": "VSYS", "5": "NC", "4": "NC"},
             net_map, lcsc="C2869734", ref_offset=(0, 2.2))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D4", "B5819W", ox + 5.0, oy - 20.5, 0, {"2": "VBUS", "1": "VSYS"}, net_map, lcsc="C8598", ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C3", "10uF", ox + 11.5, oy - 20.5, 0, {"1": "VSYS", "2": "GND"}, net_map, lcsc="C15850", ref_offset=(0, -1.6))
    place_fp(b, "R0805", "R13", "470k", ox + 11.5, oy - 14.5, 0, {"1": "VBAT", "2": "VBAT_ADC"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R14", "470k", ox + 11.5, oy - 11.0, 0, {"1": "VBAT_ADC", "2": "GND"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "C0805", "C6", "100nF", ox + 11.5, oy - 7.5, 0, {"1": "VBAT_ADC", "2": "GND"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))

    # Pull-ups & debounce (upper-right of SuperMini)
    place_fp(b, "R0805", "R8", "10k", ox + 14.0, oy + 18.0, 0, {"1": "3V3", "2": "EPD_CS"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R6", "100k", ox + 14.0, oy + 14.5, 0, {"1": "3V3", "2": "BTN_CAL"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "C0805", "C4", "100nF", ox + 14.0, oy + 11.0, 0, {"1": "BTN_CAL", "2": "GND"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R7", "100k", ox + 14.0, oy + 7.5, 0, {"1": "3V3", "2": "BTN_FCST"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "C0805", "C5", "100nF", ox + 14.0, oy + 4.0, 0, {"1": "BTN_FCST", "2": "GND"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))

    # SSD1680 Boost & Charge-Pump (right half of F.Cu, close to J2 on B.Cu!)
    place_fp(b, "IND-SMD_L4.9-W4.9_CDRH4D28C", "L1", "47uH", ox + 35.0, oy + 14.0, 0,
             {"1": "3V3", "2": "EPD_SW"}, net_map, lcsc="C17627941", ref_offset=(0, 3.6))
    place_fp(b, "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "Q1", "AO3400A", ox + 35.0, oy + 6.5, 0,
             {"1": "EPD_GDR", "3": "EPD_SW", "2": "EPD_RESE"}, net_map, lcsc="C20917", ref_offset=(0, 2.2))
    place_fp(b, "R0805", "R15", "2.2R", ox + 40.5, oy + 6.5, 0, {"1": "EPD_RESE", "2": "GND"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D1", "B5819W", ox + 35.0, oy - 1.5, 0, {"2": "EPD_SW", "1": "EPD_VGH"}, net_map, lcsc="C8598", ref_offset=(0, 1.6))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D2", "B5819W", ox + 35.0, oy - 5.5, 0, {"2": "EPD_SW", "1": "EPD_CP"}, net_map, lcsc="C8598", ref_offset=(0, 1.6))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D3", "B5819W", ox + 35.0, oy - 9.5, 0, {"1": "EPD_VGL", "2": "EPD_CP"}, net_map, lcsc="C8598", ref_offset=(0, 1.6))

    cap_placements = [
        ("C8", "EPD_VCOM", "GND", 24.5, 16.0),
        ("C9", "EPD_VGL", "GND", 24.5, 12.5),
        ("C10", "EPD_VSL", "GND", 24.5, 9.0),
        ("C11", "EPD_VGH", "GND", 24.5, 5.5),
        ("C12", "EPD_VSH1", "GND", 24.5, 2.0),
        ("C13", "EPD_VPP", "GND", 24.5, -1.5),
        ("C14", "EPD_VDD", "GND", 24.5, -5.0),
        ("C15", "EPD_VSH2", "GND", 24.5, -8.5),
        ("C16", "EPD_SW", "EPD_CP", 24.5, -12.5),
    ]
    for ref, n1, n2, cx, cy in cap_placements:
        place_fp(b, "C0805", ref, "1uF", ox + cx, oy + cy, 0, {"1": n1, "2": n2}, net_map, lcsc="C28323", ref_offset=(-3.2, 0))

    # Silkscreen markings
    add_silk_text(b, "hygrothermograph-calendar v3.0", ox, oy - 24.8, 0.85, pcbnew.F_SilkS)
    add_silk_text(b, "GY-SHT40 VENT", ox - 39.0, oy - 22.8, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "18650 B+ / B-", ox - 18.0, oy - 24.8, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "CAL", ox + 42.0, oy + 0.5, 0.80, pcbnew.B_SilkS)
    add_silk_text(b, "FCST", ox + 42.0, oy - 11.5, 0.80, pcbnew.B_SilkS)
    add_silk_text(b, "TOP CONTACT FPC", ox + 36.0, oy + 19.5, 0.75, pcbnew.B_SilkS)

    # GND Copper Pours (F.Cu + B.Cu)
    add_gnd_zone(b, net_map, ox - hx + 0.6, oy - hy + 0.6, ox + hx - 0.6, oy + hy - 0.6, pcbnew.F_Cu)
    add_gnd_zone(b, net_map, ox - hx + 0.6, oy - hy + 0.6, ox + hx - 0.6, oy + hy - 0.6, pcbnew.B_Cu)

    # Solid connection on tiny 0.3 mm J2 GND pads to prevent 1-spoke starved_thermal
    for pad in j2_fp.Pads():
        if pad.GetNetname() == "GND" and pad.GetNumber() in ("8", "17"):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    # Save unrouted board & export Specctra DSN for Freerouting 45-deg push-and-shove routing
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pcb_path = EDA_DIR / f"{PROJECT_NAME}.kicad_pcb"
    dsn_path = OUT_DIR / "board.dsn"
    ses_path = OUT_DIR / "board.ses"
    pcbnew.SaveBoard(str(pcb_path), b)
    assert pcbnew.ExportSpecctraDSN(b, str(dsn_path)), "ExportSpecctraDSN failed!"

    jar = ensure_freerouting_jar()
    java_exe = find_pixi_java()
    print(f"Running Freerouting 45-deg router: {java_exe} -jar {jar.name} -de {dsn_path.name} -do {ses_path.name} -mp 25")
    r = subprocess.run(
        [java_exe, "-jar", str(jar), "-de", str(dsn_path), "-do", str(ses_path), "-mp", "25", "-l", "en"],
        capture_output=True, text=True, timeout=180,
    )
    if r.returncode != 0 or not ses_path.exists():
        print("FREEROUTING STDOUT:\n", r.stdout[-2000:])
        print("FREEROUTING STDERR:\n", r.stderr[-2000:])
        raise RuntimeError(f"Freerouting failed with rc={r.returncode}")
    print("Freerouting completed OK! Importing SES...")

    b_routed = pcbnew.LoadBoard(str(pcb_path))
    assert pcbnew.ImportSpecctraSES(b_routed, str(ses_path)), "ImportSpecctraSES failed!"
    # Remove any sub-0.15 mm Freerouting neckdown stubs (e.g. DW_CS) cleanly
    for t in b_routed.GetTracks():
        if not isinstance(t, pcbnew.PCB_VIA) and t.GetWidth() < mm(0.15):
            t.SetWidth(mm(0.15))
    # Mirror B.Cu back silkscreen text properly inside KiCad 10
    for item in b_routed.GetDrawings():
        if isinstance(item, pcbnew.PCB_TEXT) and item.GetLayer() == pcbnew.B_SilkS:
            item.SetMirrored(True)
    # Add 2 safe GND stitching vias away from signals (connects B.Cu island ground zones)
    net_gnd = b_routed.FindNet("GND")
    for vx, vy in ((ox - 47.5, oy - 19.5), (ox - 47.5, oy + 22.0), (ox + 45.0, oy - 21.0), (ox + 15.0, oy - 24.0)):
        v = pcbnew.PCB_VIA(b_routed)
        v.SetPosition(v2(vx, vy))
        v.SetWidth(mm(0.60))
        v.SetDrill(mm(0.30))
        v.SetNet(net_gnd)
        b_routed.Add(v)
    filler = pcbnew.ZONE_FILLER(b_routed)
    filler.Fill(b_routed.Zones())
    pcbnew.SaveBoard(str(pcb_path), b_routed)

    # Audit track angles (verify 45-deg octilinear, NOT 90-deg staircase!)
    n_ortho = n_45 = n_other = 0
    for t in b_routed.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            continue
        dx = pcbnew.ToMM(t.GetEnd().x - t.GetStart().x)
        dy = pcbnew.ToMM(t.GetEnd().y - t.GetStart().y)
        if math.hypot(dx, dy) < 1e-4:
            continue
        ang = abs(math.degrees(math.atan2(abs(dy), abs(dx))))
        if ang < 1.0 or ang > 89.0:
            n_ortho += 1
        elif 44.0 <= ang <= 46.0:
            n_45 += 1
        else:
            n_other += 1
    print(f"Track angle audit: ortho={n_ortho}, 45deg={n_45}, other={n_other}")
    print("Saved v3.0 Freerouting-routed PCB and schematic.")


def main() -> None:
    setup_project_files()
    (EDA_DIR / f"{LIB_NAME}.kicad_sym").write_text(build_sym_text(prefix=""), encoding="utf-8")
    build_main_schematic()
    build_pcb()


if __name__ == "__main__":
    main()
