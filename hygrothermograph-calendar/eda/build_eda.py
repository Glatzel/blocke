"""Generate KiCad 10 schematic, symbol library, footprints, and Freerouting 45-deg routed
2-layer PCB for hygrothermograph-calendar v7.2 (EXACT match to locked v7.2 enclosure!).

Board: 81.2 x 56.2 x 1.6 mm (aux_axis_origin at 100.0, 100.0; JLCPCB <=100x100 free tier)
  - Right-handed PCB <-> Enclosure mapping (F.Cu faces REAR +Y_enc=8.20, B.Cu faces FRONT Y_enc=6.60):
        dx_kicad = -X_enc
        dy_kicad = 31.00 - Z_enc
  - 100% single-sided F.Cu SMD/THT assembly (ZERO components on B.Cu!).
  - Exact locked outline:
      * 4 corner reliefs clearing FrontShell RearBoss pillars
      * Open-left (dx=-40.6..-30.0, dy=-16.2..+9.5) C-shaped FPC notch
      * Top button recess (dx=-32.5..-1.8, dy=-28.1..-24.2) + 3 stop-pillar notches to dy=-23.1
      * Horizontal thermal isolation milled slot (dx=+24.0..+38.2, dy=-1.5..-0.5)
      * 4x M2.2 NPTH holes at (+32.0, +-26.0) and (-34.5, +-26.0)
  - Key v7.2 changes:
      * SW1 (CAL) & SW2 (FCST): 6x6x4.3 mm H=3.15 mm compact right-angle tactile switches
        (TC-1102N-C-A1-B / TS-1102-4316 — NOT the 8.5 mm long-stem C406159!)
      * U4 (GY-SHT40): Unshrouded 1x4P 2.54 mm 90-deg bent pin header (PinHeader_1x04_P2.54mm_Horizontal_SHT40)
      * J2 (AFC07-S24ECC-00, C11092): Moved to F.Cu, mouth facing -dx FPC notch
      * Removed redundant DW01A (U5), FS8205A (U6), R16, C17, R17 (124065 LiPo has built-in 5-way PCM)
      * Kept AO3401A (Q2) reverse-polarity protection, TP4056 (500 mA + NTC), LM66100, VBAT ADC
  - Routing: Specctra DSN -> Freerouting (45-deg push-and-shove) -> SES -> GND zone refill.

Usage (via KiCad bundled Python):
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

# Shared v7.3 mechanical coordinates (exact match to enclosure/verify_assembly.py)
# Trimmed straight +X_enc edge (ZERO FPC C-notch, ZERO left cantilever), 6x M2x6 (3 top + 3 bottom!)
BOARD_W = 73.6
BOARD_H = 56.2
MOUNT_HOLES = [
    (32.00, 26.00),    # H1 bottom-right (KiCad F.Cu view)
    (32.00, -26.00),   # H2 top-right
    (-29.50, 26.00),   # H3 bottom-left (pulled inward, straight edge)
    (-29.80, -26.00),  # H4 top-left (solid 6.1x6.1 mm corner, zero cantilever!)
    (5.50, -26.00),    # H5 top-center
    (5.50, 26.00),     # H6 bottom-center
]

# J2 AFC07-S24ECC-00 on F.Cu (X_enc = +25.778 -> dx = -25.778, Z_enc = 40.11 -> dy = -9.11)
# Shift slightly inward to dx = -24.40 so F.CrtYd clears FPC notch (-30.00) cleanly
J2_DX = -24.40
J2_DY = -9.11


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
]

OBSOLETE_FPS = [
    "SOT-23-6.kicad_mod",
    "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5.kicad_mod",
    "GY-SHT40_13x12_Left4P_SMD.kicad_mod",
    "SW_Tactile_SKHH_Angled.kicad_mod",
    "ESP32-C3-SuperMini_2x8P.kicad_mod",
    "GY-SHT40_13x12_Left4P.kicad_mod",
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

    def add_line(fp: pcbnew.FOOTPRINT, x0: float, y0: float, x1: float, y1: float, layer, width: float = 0.12) -> None:
        ln = pcbnew.PCB_SHAPE(fp)
        ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
        ln.SetStart(v2(x0, y0))
        ln.SetEnd(v2(x1, y1))
        ln.SetLayer(layer)
        ln.SetWidth(mm(width))
        fp.Add(ln)

    def add_text(fp: pcbnew.FOOTPRINT, txt: str, x: float, y: float, size: float = 0.80, layer=pcbnew.F_SilkS) -> None:
        t = pcbnew.PCB_TEXT(fp)
        t.SetText(txt)
        t.SetPosition(v2(x, y))
        t.SetLayer(layer)
        t.SetTextSize(v2(size, size))
        t.SetTextThickness(mm(0.12))
        fp.Add(t)

    def add_smd_pad(fp: pcbnew.FOOTPRINT, num: str, x: float, y: float, w: float = 2.2, h: float = 1.6) -> None:
        pad = pcbnew.PAD(fp)
        pad.SetNumber(num)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT)
        pad.SetPosition(v2(x, y))
        pad.SetSize(v2(w, h))
        pad.SetLayerSet(pad.SMDMask())
        fp.Add(pad)

    def add_tht_pad(
        fp: pcbnew.FOOTPRINT, num: str, x: float, y: float, size: float = 1.7, drill: float = 1.0,
        shape=pcbnew.PAD_SHAPE_CIRCLE,
    ) -> None:
        pad = pcbnew.PAD(fp)
        pad.SetNumber(num)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        pad.SetShape(shape)
        pad.SetPosition(v2(x, y))
        pad.SetSize(v2(size, size))
        pad.SetDrillSize(v2(drill, drill))
        pad.SetLayerSet(pad.PTHMask())
        fp.Add(pad)

    def save_fp(fp: pcbnew.FOOTPRINT, name: str, model_block: str = "") -> None:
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
        if model_block:
            last_p = fp_txt.rfind(")")
            fp_txt = fp_txt[:last_p] + "\n" + model_block + "\n)"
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
    add_text(sm, "USB-C", 0, -9.4, 0.80, pcbnew.F_SilkS)
    add_text(sm, "ANT", 0, 9.1, 0.80, pcbnew.F_SilkS)
    for i in range(8):
        add_smd_pad(sm, str(i + 1), -7.62, -8.89 + i * 2.54, 2.2, 1.55)
    for i in range(8):
        add_smd_pad(sm, str(9 + i), 7.62, 8.89 - i * 2.54, 2.2, 1.55)
    save_fp(sm, "ESP32-C3-SuperMini_2x8P_SMD")

    # 2. Unshrouded 1x4P 2.54 mm 90-deg bent pin header for vertical GY-SHT40 (pins bend +X = toward -X_enc left vents!)
    hdr = pcbnew.FOOTPRINT(tmp_b)
    hdr.SetReference("REF**")
    hdr.SetValue("PinHeader_1x04_P2.54mm_Horizontal_SHT40")
    hdr.Reference().SetPosition(v2(-2.2, -2.0))
    hdr.Value().SetPosition(v2(0.0, 10.2))
    hdr.Reference().SetTextSize(v2(0.80, 0.80))
    hdr.Reference().SetTextThickness(mm(0.12))
    hdr.Value().SetVisible(False)
    hdr.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    # THT pads: Pin 1 VIN (rect), Pin 2 GND, Pin 3 SCL, Pin 4 SDA
    add_tht_pad(hdr, "1", 0.0, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_RECT)
    add_tht_pad(hdr, "2", 0.0, 2.54, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_tht_pad(hdr, "3", 0.0, 5.08, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_tht_pad(hdr, "4", 0.0, 7.62, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    # Silkscreen outline for 2.54 mm bar + bent pin arrows pointing +X (-X_enc vents)
    add_rect(hdr, -1.27, -1.27, 1.27, 8.89, pcbnew.F_SilkS, 0.12)
    add_rect(hdr, -1.27, -1.27, 1.27, 8.89, pcbnew.F_Fab, 0.10)
    for i, lbl in enumerate(("VIN", "GND", "SCL", "SDA")):
        py = i * 2.54
        add_line(hdr, 1.27, py, 3.10, py, pcbnew.F_SilkS, 0.15)
        add_text(hdr, lbl, -3.2, py, 0.80, pcbnew.F_SilkS)
    # Keep courtyard strictly inside board edge dx = +40.6 when placed at dx = +37.0
    # Omit untrimmed 6 mm KiCad STEP model (assembly.json supplies exact 3.4 mm trimmed bent pins + GY-SHT40!)
    add_rect(hdr, -1.40, -1.40, 3.30, 9.02, pcbnew.F_CrtYd, 0.05)
    save_fp(hdr, "PinHeader_1x04_P2.54mm_Horizontal_SHT40")

    # 3. Compact 6x6x4.3 mm right-angle tactile switch (TC-1102N-C-A1-B / TS-1102-4316, H=3.15 mm!)
    #    Plunger tip at y = -3.15 mm from pin line y = 0 (NOT the 5.85 mm tall C406159 stem!).
    sw = pcbnew.FOOTPRINT(tmp_b)
    sw.SetReference("REF**")
    sw.SetValue("SW_Tactile_TC1102N_H3p15")
    sw.Reference().SetPosition(v2(2.25, 4.35))
    sw.Value().SetPosition(v2(2.25, 5.60))
    sw.Reference().SetTextSize(v2(0.80, 0.80))
    sw.Reference().SetTextThickness(mm(0.12))
    sw.Value().SetVisible(False)
    sw.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    add_tht_pad(sw, "1", 0.0, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_tht_pad(sw, "2", 4.5, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    # Metal bracket mounting tabs (unnumbered)
    add_tht_pad(sw, "", -1.25, 2.50, 2.2, 1.3, pcbnew.PAD_SHAPE_CIRCLE)
    add_tht_pad(sw, "", 5.75, 2.50, 2.2, 1.3, pcbnew.PAD_SHAPE_CIRCLE)
    # Body (6.0 mm wide x 5.7 mm deep) + short plunger (H=3.15 mm from pin line y=0)
    add_rect(sw, -1.50, -2.20, 6.00, 3.50, pcbnew.F_Fab, 0.10)
    add_rect(sw, 0.60, -3.15, 3.90, -2.20, pcbnew.F_Fab, 0.10)
    # Silkscreen avoiding THT pads, recess edge, and stop-pillar notches (plunger drawn on F.Fab only!)
    add_line(sw, -1.60, -0.60, 6.10, -0.60, pcbnew.F_SilkS, 0.12)
    add_line(sw, -1.60, -0.60, -1.60, 1.15, pcbnew.F_SilkS, 0.12)
    add_line(sw, 6.10, -0.60, 6.10, 1.15, pcbnew.F_SilkS, 0.12)
    add_line(sw, 0.15, 3.55, 4.35, 3.55, pcbnew.F_SilkS, 0.12)
    add_rect(sw, -2.45, -3.40, 6.95, 3.70, pcbnew.F_CrtYd, 0.05)
    save_fp(sw, "SW_Tactile_TC1102N_H3p15")


def setup_project_files() -> None:
    LOCAL_PRETTY.mkdir(parents=True, exist_ok=True)
    for old in OBSOLETE_FPS:
        p = LOCAL_PRETTY / old
        if p.exists():
            p.unlink()
    for fn in REF_FPS:
        src = REF_PRETTY / fn
        if src.exists():
            txt = src.read_text(encoding="utf-8")
            txt = re.sub(r'\t\(model "\$\{KIPRJMOD\}/[^"]+".*?\n\t\)\n?', "", txt, flags=re.S)
            (LOCAL_PRETTY / fn).write_text(txt, encoding="utf-8")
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
		(property "Footprint" "{LIB_NAME}:PinHeader_1x04_P2.54mm_Horizontal_SHT40" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "GY-SHT40 vertical on unshrouded 1x4P 2.54mm 90-deg bent pin header (VIN/GND/SCL/SDA)" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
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
	(symbol "{prefix}TC-1102N"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "SW" (at -5.08 4.50 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "TC-1102N-C-A1-B" (at -5.08 -4.50 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:SW_Tactile_TC1102N_H3p15" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "6x6x4.3mm right-angle THT tactile switch (H=3.15mm short stem)" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "TC-1102N_0_1"
			(rectangle (start -5.08 2.54) (end 5.08 -2.54) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "TC-1102N_1_1"
			(pin passive line (at -7.62 0.0 0) (length 2.54) (name "1" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin passive line (at 7.62 0.0 180) (length 2.54) (name "2" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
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
# 3. Schematic Builder (v7.2: protected 124065 LiPo -> NO DW01A/FS8205A!)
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
    "TC-1102N": {"1": (-7.62, 0.0, "L"), "2": (7.62, 0.0, "R")},
    "PWR_FLAG": {"1": (0, 0, "D")},
}


class SchematicBuilder:
    def __init__(self, project_name: str, title: str, comment: str) -> None:
        self.project_name = project_name
        self.root_uuid = uid(f"sch_root_{project_name}_v72")
        self.title = title
        self.comment = comment
        self.items: list[str] = []
        self.seq = 0

    def _u(self, tag: str) -> str:
        self.seq += 1
        return uid(f"{self.project_name}_v72_{tag}_{self.seq}")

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
        fp_field = f"{LIB_NAME}:{fp}" if fp else ""
        self.items.append(
            f'\t(symbol (lib_id "{LIB_NAME}:{sym}") (at {x} {y} 0) (unit 1)\n'
            f'\t\t(exclude_from_sim no) (in_bom {bom_str}) (on_board {bom_str}) (dnp {dnp_str})\n'
            f'\t\t(fields_autoplaced yes) (uuid "{su}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x} {y - 3.0} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Value" "{val}" (at {x} {y + 3.0} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Footprint" "{fp_field}" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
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
        "hygrothermograph-calendar v7.2 (Single-Sided F.Cu PCB, 81.2x56.2mm)",
        "ESP32-C3 SuperMini + GDEY027T91 F.Cu ZIF + GY-SHT40 bent 1x4P + TC-1102N H=3.15 x2 + 124065 protected LiPo + AO3401A + TP4056 + LM66100",
    )

    s.add_box(20, 20, 175, 70, "Power Flags (ERC)")
    for idx, net in enumerate(("GND", "VBUS", "B_POS")):
        s.add_sym("PWR_FLAG", f"#FLG0{idx+1}", "PWR_FLAG", "", 40 + idx * 45, 50, {"1": net}, in_bom=False)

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

    s.add_box(20, 235, 195, 365, "2. 124065 Protected LiPo, AO3401A Reverse-Polarity, LM66100 & ADC")
    s.add_sym("JST_PH_2P", "J3", "S2B-PH-SM4-TB", "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN", 55, 265, {
        "1": "B_POS", "2": "GND", "3": "GND", "4": "GND"
    }, lcsc="C295747")
    s.add_sym("Q_PMOS_AO3401A", "Q2", "AO3401A", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", 115, 265, {
        "1": "GND", "2": "VBAT", "3": "B_POS"
    }, lcsc="C15127")
    s.add_sym("LM66100DCK", "U3", "LM66100DCKR", "SOT-363_SC-70-6", 115, 305, {
        "1": "VBAT", "3": "GND", "2": "GND", "6": "VSYS", "5": "NC", "4": "NC"
    }, lcsc="C2869734")
    s.add_sym("D_MBR0530", "D4", "B5819W", "SOD-123_L2.7-W1.6-LS3.7-RD-1", 115, 338, {
        "2": "VBUS", "1": "VSYS"
    }, lcsc="C8598")
    s.add_sym("C_0805", "C1", "10uF 25V", "C0805", 168, 255, {"1": "VBUS", "2": "GND"}, lcsc="C15850")
    s.add_sym("C_0805", "C2", "10uF 25V", "C0805", 168, 272, {"1": "VBAT", "2": "GND"}, lcsc="C15850")
    s.add_sym("C_0805", "C3", "10uF 25V", "C0805", 168, 289, {"1": "VSYS", "2": "GND"}, lcsc="C15850")
    s.add_sym("R_0805", "R13", "470k", "R0805", 168, 314, {"1": "VBAT", "2": "VBAT_ADC"})
    s.add_sym("R_0805", "R14", "470k", "R0805", 168, 330, {"1": "VBAT_ADC", "2": "GND"})
    s.add_sym("C_0805", "C6", "100nF 50V", "C0805", 168, 346, {"1": "VBAT_ADC", "2": "GND"}, lcsc="C49678")

    s.add_box(205, 20, 360, 210, "3. MCU — ESP32-C3 SuperMini & Top Buttons (TC-1102N H=3.15)")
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
    s.add_sym("TC-1102N", "SW1", "TC-1102N (CAL)", "SW_Tactile_TC1102N_H3p15", 280, 182,
              {"1": "BTN_CAL", "2": "GND"})
    s.add_sym("TC-1102N", "SW2", "TC-1102N (FCST)", "SW_Tactile_TC1102N_H3p15", 325, 182,
              {"1": "BTN_FCST", "2": "GND"})

    s.add_box(205, 220, 360, 310, "4. GY-SHT40 Module (1x4P 2.54mm 90-deg Bent Header, built-in pull-ups)")
    s.add_sym("GY-SHT40", "U4", "GY-SHT40", "PinHeader_1x04_P2.54mm_Horizontal_SHT40", 262, 255, {
        "1": "3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"
    })

    s.add_box(370, 20, 565, 365, "5. GDEY027T91 (SSD1680) 24P Top-Contact ZIF (F.Cu) & Boost")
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
# 5. KiCad 10 Single-Sided F.Cu PCB Layout & Freerouting 45-deg Routing
# ---------------------------------------------------------------------------
def build_pcb() -> None:
    import pcbnew

    def mm(v: float) -> int:
        return pcbnew.FromMM(v)

    def v2(x: float, y: float) -> pcbnew.VECTOR2I:
        return pcbnew.VECTOR2I(mm(x), mm(y))

    def add_edge_poly(board: pcbnew.BOARD, pts: list[tuple[float, float]]) -> None:
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            s = pcbnew.PCB_SHAPE(board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.05))
            s.SetStart(v2(x0, y0))
            s.SetEnd(v2(x1, y1))
            board.Add(s)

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
    for pn in ("VBUS", "VBAT", "VSYS", "3V3", "B_POS"):
        ns.SetNetclassPatternAssignment(pn, "Power")

    net_map: dict = {}
    ox, oy = 100.0, 100.0
    hx, hy = BOARD_W / 2.0, BOARD_H / 2.0

    # Single continuous closed clockwise Edge.Cuts polygon (v7.3: 73.6 x 56.2 mm, ZERO FPC notch,
    # only 2 -X_enc corner reliefs, shifted top button recess + 3 stop-pillar notches!)
    outline_dxdy = [
        (-33.0, -28.1),
        (-26.9, -28.1), (-26.9, -24.2),
        (-26.2, -24.2), (-26.2, -23.1), (-23.4, -23.1), (-23.4, -24.2),
        (-13.8, -24.2), (-13.8, -23.1), (-10.2, -23.1), (-10.2, -24.2),
        (-0.5, -24.2), (-0.5, -23.1), (2.1, -23.1), (2.1, -24.2),
        (2.9, -24.2), (2.9, -28.1),
        (37.0, -28.1), (37.0, -22.8), (40.6, -22.8),
        (40.6, 22.8), (37.0, 22.8), (37.0, 28.1),
        (-33.0, 28.1),
    ]
    add_edge_poly(b, [(ox + x, oy + y) for x, y in outline_dxdy])

    # Horizontal thermal isolation milled slot separating upper-right USB-C/TP4056 from lower-right GY-SHT40
    add_edge_poly(b, [(ox + 24.0, oy - 1.5), (ox + 38.2, oy - 1.5), (ox + 38.2, oy - 0.5), (ox + 24.0, oy - 0.5)])
    add_zone_keepout(b, ox + 23.65, oy - 1.85, ox + 38.55, oy - 0.15)

    # 4x M2.2 NPTH mounting holes
    for idx, (mx, my) in enumerate(MOUNT_HOLES, 1):
        place_fp(b, "MountingHole_2.2mm_M2_NPTH", f"H{idx}", "M2", ox + mx, oy + my, 0, {}, net_map, hide_ref=True)

    # ---------------- 100% SINGLE-SIDED F.Cu PLACEMENT (ZERO parts on B.Cu!) ----------------
    # 1. J1 USB-C on +dx edge (left outer wall -X_enc), mouth opening +dx!
    j1_fp = place_fp(b, "USB-C-SMD_10P-P1.00-L6.8-W8.9", "J1", "TYPE-C-31-M-17", ox + 36.0, oy - 16.0, -90,
                     {"2": "VBUS", "5": "VBUS", "3": "CC1", "4": "CC2", "1": "GND", "6": "GND", "0": "GND"},
                     net_map, lcsc="C283540", ref_offset=(-3.5, -6.0))
    for rot_try in (-90, 90, 0, 180):
        j1_fp.SetOrientationDegrees(rot_try)
        tp = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j1_fp.Pads()}
        p0_xs = [pcbnew.ToMM(p.GetPosition().x) - ox for p in j1_fp.Pads() if p.GetNumber() == "0"]
        if tp["2"][0] < sum(p0_xs) / len(p0_xs) - 1.0:
            print(f"J1 oriented rot={rot_try}: p2={tuple(round(v, 2) for v in tp['2'])}, p0_avg_x={round(sum(p0_xs)/len(p0_xs), 2)}")
            break

    # 2. U4 GY-SHT40 unshrouded 1x4P 2.54 mm 90-deg bent pin header (pins bend +dx toward -X_enc left vents)
    place_fp(b, "PinHeader_1x04_P2.54mm_Horizontal_SHT40", "U4", "GY-SHT40", ox + 37.00, oy + 4.19, 0,
             {"1": "3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}, net_map, ref_offset=(-2.8, -2.0))

    # 3. SW1 (CAL) & SW2 (FCST) compact 6x6x4.3 mm H=3.15 mm right-angle tactile switches
    place_fp(b, "SW_Tactile_TC1102N_H3p15", "SW1", "TC-1102N-C-A1-B", ox - 6.75, oy - 21.95, 0,
             {"1": "BTN_CAL", "2": "GND"}, net_map, ref_offset=(2.25, 4.35))
    place_fp(b, "SW_Tactile_TC1102N_H3p15", "SW2", "TC-1102N-C-A1-B", ox - 21.75, oy - 21.95, 0,
             {"1": "BTN_FCST", "2": "GND"}, net_map, ref_offset=(2.25, 4.35))

    # 4. J2 AFC07-S24ECC-00 24P top-contact ZIF on F.Cu, mouth facing -dx FPC notch!
    #    Pad 1 (EPD_VCOM = GD pin 24) at TOP (-dy ~ -14.86), Pad 24 (NC) at BOTTOM (-3.36), pads dx > tabs dx
    j2_fp = place_fp(b, "FPC-SMD_24P-P0.50_AFC07-S24ECC-00", "J2", "AFC07-S24ECC-00", ox + J2_DX, oy + J2_DY, -90, {
        "1": "EPD_VCOM", "2": "EPD_VGL", "3": "EPD_VSL", "4": "EPD_VGH",
        "5": "EPD_VSH1", "6": "EPD_VPP", "7": "EPD_VDD", "8": "GND",
        "9": "3V3", "10": "3V3", "11": "EPD_MOSI", "12": "EPD_SCK",
        "13": "EPD_CS", "14": "EPD_DC", "15": "EPD_RST", "16": "EPD_BUSY",
        "17": "GND", "18": "NC", "19": "NC", "20": "EPD_VSH2",
        "21": "NC", "22": "EPD_RESE", "23": "EPD_GDR", "24": "NC",
        "25": "GND", "26": "GND",
    }, net_map, lcsc="C11092", ref_offset=(0, 8.8), back=False)
    for rot_try in (-90, 90, 0, 180):
        j2_fp.SetOrientationDegrees(rot_try)
        tp = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j2_fp.Pads()}
        if tp["1"][1] < tp["24"][1] and tp["1"][0] > tp["25"][0]:
            print(f"J2 F.Cu oriented rot={rot_try}: p1={tuple(round(v,2) for v in tp['1'])}, p24={tuple(round(v,2) for v in tp['24'])}, p25={tuple(round(v,2) for v in tp['25'])}")
            break
    else:
        raise RuntimeError(f"Failed orienting J2: {tp['1']}, {tp['24']}, {tp['25']}")

    # 5. U1 ESP32-C3 SuperMini (castellated SMD, ceramic antenna toward -dy top edge!)
    place_fp(b, "ESP32-C3-SuperMini_2x8P_SMD", "U1", "ESP32-C3 SuperMini", ox + 3.0, oy - 1.5, 180, {
        "1": "EPD_MOSI", "2": "EPD_DC", "3": "EPD_RST", "4": "NC",
        "5": "NC", "6": "EPD_BUSY", "7": "I2C_SDA", "8": "I2C_SCL",
        "9": "BTN_CAL", "10": "BTN_FCST", "11": "EPD_CS", "12": "VBAT_ADC",
        "13": "EPD_SCK", "14": "3V3", "15": "GND", "16": "VSYS",
    }, net_map, ref_offset=(0, 12.6))
    add_zone_keepout(b, ox - 0.5, oy - 13.0, ox + 6.5, oy - 8.0)

    # 6. TP4056 charger block (upper-right, strictly above horizontal thermal slot dy = -1.5)
    place_fp(b, "R0805", "R1", "5.1k", ox + 28.5, oy - 19.5, 0, {"1": "CC1", "2": "GND"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "R0805", "R2", "5.1k", ox + 28.5, oy - 16.0, 0, {"1": "CC2", "2": "GND"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C1", "10uF", ox + 28.5, oy - 12.5, 0, {"1": "VBUS", "2": "GND"}, net_map, lcsc="C15850", ref_offset=(0, 1.6))
    place_fp(b, "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP", "U2", "TP4056", ox + 22.5, oy - 14.5, 0,
             {"4": "VBUS", "8": "VBUS", "1": "NTC_TEMP", "2": "PROG", "3": "GND", "9": "GND",
              "5": "VBAT", "7": "CHRG_N", "6": "STDBY_N"},
             net_map, lcsc="C382139", ref_offset=(0, -4.1))
    add_via(b, ox + 22.5, oy - 14.5, "GND", net_map, size=1.4, drill=0.7)
    place_fp(b, "R0805", "R3", "2.4k", ox + 27.0, oy - 6.5, 0, {"1": "PROG", "2": "GND"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R11", "5.1k", ox + 22.5, oy - 6.5, 0, {"1": "VBUS", "2": "NTC_TEMP"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "R0805", "RT1", "10k B3950", ox + 18.0, oy - 6.5, 0, {"1": "NTC_TEMP", "2": "GND"}, net_map, lcsc="C2892549", ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R12", "51k", ox + 18.0, oy - 3.0, 0, {"1": "NTC_TEMP", "2": "GND"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "LED0805-RD", "LED1", "RED", ox + 27.0, oy - 23.0, 0, {"2": "VBUS", "1": "CHRG_A"}, net_map, lcsc="C84256", ref_offset=(0, -1.6))
    place_fp(b, "R0805", "R4", "1k", ox + 22.5, oy - 23.0, 0, {"1": "CHRG_A", "2": "CHRG_N"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "LED0805-R-RD", "LED2", "GREEN", ox + 18.0, oy - 23.0, 0, {"1": "VBUS", "2": "STDBY_A"}, net_map, lcsc="C2297", ref_offset=(0, -1.6))
    place_fp(b, "R0805", "R5", "1k", ox + 18.0, oy - 19.5, 0, {"1": "STDBY_A", "2": "STDBY_N"}, net_map, ref_offset=(0, -1.6))

    # 7. Battery JST-PH J3 + AO3401A + LM66100 + B5819W + VBAT ADC (lower-right/center)
    j3_fp = place_fp(b, "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN", "J3", "S2B-PH-SM4-TB", ox + 25.5, oy + 16.5, 90,
                     {"1": "B_POS", "2": "GND", "3": "GND", "4": "GND"},
                     net_map, lcsc="C295747", ref_offset=(0, 5.2))
    for rot_try in (90, -90, 0, 180):
        j3_fp.SetOrientationDegrees(rot_try)
        tp = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - ox, pcbnew.ToMM(p.GetPosition().y) - oy) for p in j3_fp.Pads()}
        if tp["1"][0] < tp["3"][0]:  # pads on -dx, mouth opens +dx toward -X_enc battery wire channel
            print(f"J3 oriented rot={rot_try}: p1={tuple(round(v, 2) for v in tp['1'])}, p3={tuple(round(v, 2) for v in tp['3'])}")
            break

    place_fp(b, "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "Q2", "AO3401A", ox + 22.0, oy + 9.5, 0,
             {"1": "GND", "2": "VBAT", "3": "B_POS"}, net_map, lcsc="C15127", ref_offset=(0, -2.2))
    place_fp(b, "SOT-363_SC-70-6", "U3", "LM66100DCKR", ox + 22.0, oy + 4.5, 0,
             {"1": "VBAT", "3": "GND", "2": "GND", "6": "VSYS", "5": "NC", "4": "NC"},
             net_map, lcsc="C2869734", ref_offset=(0, -2.1))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D4", "B5819W", ox + 16.0, oy + 4.5, 0, {"2": "VBUS", "1": "VSYS"}, net_map, lcsc="C8598", ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C2", "10uF", ox + 16.0, oy + 9.0, 0, {"1": "VBAT", "2": "GND"}, net_map, lcsc="C15850", ref_offset=(0, 1.6))
    place_fp(b, "C0805", "C3", "10uF", ox + 16.0, oy + 13.0, 0, {"1": "VSYS", "2": "GND"}, net_map, lcsc="C15850", ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R13", "470k", ox + 16.0, oy + 17.5, 0, {"1": "VBAT", "2": "VBAT_ADC"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R14", "470k", ox + 16.0, oy + 21.0, 0, {"1": "VBAT_ADC", "2": "GND"}, net_map, ref_offset=(0, 1.6))
    place_fp(b, "C0805", "C6", "100nF", ox + 22.0, oy + 24.0, 0, {"1": "VBAT_ADC", "2": "GND"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))

    # 8. Pull-ups & button debounce (below U1)
    place_fp(b, "R0805", "R8", "10k", ox + 3.0, oy + 13.0, 0, {"1": "3V3", "2": "EPD_CS"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "R0805", "R6", "100k", ox + 3.0, oy + 16.5, 0, {"1": "3V3", "2": "BTN_CAL"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C4", "100nF", ox + 3.0, oy + 20.0, 0, {"1": "BTN_CAL", "2": "GND"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))
    place_fp(b, "R0805", "R7", "100k", ox + 9.0, oy + 16.5, 0, {"1": "3V3", "2": "BTN_FCST"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "C0805", "C5", "100nF", ox + 9.0, oy + 20.0, 0, {"1": "BTN_FCST", "2": "GND"}, net_map, lcsc="C49678", ref_offset=(0, 1.6))

    # 9. SSD1680 Boost & Charge-Pump right next to J2
    place_fp(b, "IND-SMD_L4.9-W4.9_CDRH4D28C", "L1", "47uH", ox - 12.5, oy + 17.5, 0,
             {"1": "3V3", "2": "EPD_SW"}, net_map, lcsc="C17627941", ref_offset=(0, -3.5))
    place_fp(b, "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "Q1", "AO3400A", ox - 19.5, oy + 17.5, 0,
             {"1": "EPD_GDR", "3": "EPD_SW", "2": "EPD_RESE"}, net_map, lcsc="C20917", ref_offset=(0, -2.2))
    place_fp(b, "R0805", "R15", "2.2R", ox - 25.0, oy + 17.5, 0, {"1": "EPD_RESE", "2": "GND"}, net_map, ref_offset=(0, -1.6))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D1", "B5819W", ox - 11.5, oy + 22.0, 0, {"2": "EPD_SW", "1": "EPD_VGH"}, net_map, lcsc="C8598", ref_offset=(0, 1.6))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D2", "B5819W", ox - 17.5, oy + 22.0, 0, {"2": "EPD_SW", "1": "EPD_CP"}, net_map, lcsc="C8598", ref_offset=(0, 1.6))
    place_fp(b, "SOD-123_L2.7-W1.6-LS3.7-RD-1", "D3", "B5819W", ox - 23.5, oy + 22.0, 0, {"1": "EPD_VGL", "2": "EPD_CP"}, net_map, lcsc="C8598", ref_offset=(0, 1.6))

    cap_placements = [
        ("C8", "EPD_VCOM", "GND", -17.0, -12.5),
        ("C9", "EPD_VGL", "GND", -17.0, -9.0),
        ("C10", "EPD_VSL", "GND", -17.0, -5.5),
        ("C11", "EPD_VGH", "GND", -17.0, -2.0),
        ("C12", "EPD_VSH1", "GND", -17.0, 1.5),
        ("C13", "EPD_VPP", "GND", -10.5, -12.5),
        ("C14", "EPD_VDD", "GND", -10.5, -9.0),
        ("C15", "EPD_VSH2", "GND", -10.5, -5.5),
        ("C16", "EPD_SW", "EPD_CP", -10.5, -2.0),
    ]
    for ref, n1, n2, cx, cy in cap_placements:
        place_fp(b, "C0805", ref, "1uF", ox + cx, oy + cy, 0, {"1": n1, "2": n2}, net_map, lcsc="C28323", ref_offset=(0, -1.55))

    # Clear F.SilkS markings (strictly >=0.80 mm height, away from pads and edges)
    add_silk_text(b, "hygrothermograph-calendar v7.3", ox - 8.5, oy + 26.2, 0.85, pcbnew.F_SilkS)
    add_silk_text(b, "BAT + / -", ox + 25.5, oy + 21.8, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "GY-SHT40 BENT 90", ox + 31.0, oy + 1.5, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "USB-C 5V", ox + 27.5, oy - 26.2, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "CAL", ox - 4.5, oy - 16.0, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "FCST", ox - 19.5, oy - 16.0, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "J2 TOP CONTACT", ox - 17.5, oy + 6.0, 0.80, pcbnew.F_SilkS)

    # GND Copper Pours (F.Cu + B.Cu)
    add_gnd_zone(b, net_map, ox - 32.5, oy - hy + 0.5, ox + 40.1, oy + hy - 0.5, pcbnew.F_Cu)
    add_gnd_zone(b, net_map, ox - 32.5, oy - hy + 0.5, ox + 40.1, oy + hy - 0.5, pcbnew.B_Cu)

    # Solid connection + explicit fanout GND stitching vias on J2.8 and J2.17 (prevents unconnected F.Cu islands)
    for pad in j2_fp.Pads():
        if pad.GetNetname() == "GND" and pad.GetNumber() in ("8", "17"):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            px_i, py_i = pad.GetPosition().x, pad.GetPosition().y
            vx_i = px_i - mm(1.50)
            seg = pcbnew.PCB_TRACK(b)
            seg.SetLayer(pcbnew.F_Cu)
            seg.SetStart(pcbnew.VECTOR2I(px_i, py_i))
            seg.SetEnd(pcbnew.VECTOR2I(vx_i, py_i))
            seg.SetWidth(mm(0.20))
            seg.SetNet(add_net(b, "GND", net_map))
            b.Add(seg)
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(vx_i, py_i))
            v.SetWidth(mm(0.60))
            v.SetDrill(mm(0.30))
            v.SetNet(add_net(b, "GND", net_map))
            b.Add(v)

    # Save unrouted board & export Specctra DSN for Freerouting 45-deg routing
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
    for t in b_routed.GetTracks():
        if not isinstance(t, pcbnew.PCB_VIA) and t.GetWidth() < mm(0.15):
            t.SetWidth(mm(0.15))

    # Remove ONLY truly dangling non-GND vias (check BOTH tracks and pads on BOTH layers!)
    dangling_removed = 0
    all_tracks = list(b_routed.GetTracks())
    segs = [t for t in all_tracks if not isinstance(t, pcbnew.PCB_VIA)]
    all_pads = [p for fp in b_routed.GetFootprints() for p in fp.Pads()]
    for t in all_tracks:
        if not isinstance(t, pcbnew.PCB_VIA) or t.GetNetname() == "GND":
            continue
        vp = t.GetPosition()
        tnet = t.GetNetname()
        layers_hit = set()
        for s in segs:
            if s.GetNetname() != tnet:
                continue
            d1 = math.hypot(pcbnew.ToMM(vp.x - s.GetStart().x), pcbnew.ToMM(vp.y - s.GetStart().y))
            d2 = math.hypot(pcbnew.ToMM(vp.x - s.GetEnd().x), pcbnew.ToMM(vp.y - s.GetEnd().y))
            if d1 < 0.05 or d2 < 0.05:
                layers_hit.add(s.GetLayer())
        for p in all_pads:
            if p.GetNetname() != tnet:
                continue
            dp = math.hypot(pcbnew.ToMM(vp.x - p.GetPosition().x), pcbnew.ToMM(vp.y - p.GetPosition().y))
            if dp < 0.65:
                for lyr in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if p.IsOnLayer(lyr):
                        layers_hit.add(lyr)
        if len(layers_hit) < 2:
            b_routed.Remove(t)
            dangling_removed += 1
    if dangling_removed:
        print(f"Removed {dangling_removed} dangling non-GND via(s).")

    # GND stitching vias in quiet perimeter areas (inside trimmed dx >= -33.0 edge!)
    net_gnd = b_routed.FindNet("GND")
    for vx, vy in ((ox + 33.5, oy - 6.0), (ox + 33.5, oy + 19.0), (ox - 20.0, oy + 25.8), (ox - 3.0, oy + 25.5), (ox + 26.0, oy - 10.5), (ox + 12.0, oy + 25.5), (ox - 30.5, oy - 19.5)):
        v = pcbnew.PCB_VIA(b_routed)
        v.SetPosition(v2(vx, vy))
        v.SetWidth(mm(0.60))
        v.SetDrill(mm(0.30))
        v.SetNet(net_gnd)
        b_routed.Add(v)

    filler = pcbnew.ZONE_FILLER(b_routed)
    filler.Fill(b_routed.Zones())

    # Auto-stitch every remaining unstitched F.Cu GND copper island to B.Cu
    def seg_dist_mm(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
        dx, dy = x2 - x1, y2 - y1
        if dx == 0 and dy == 0:
            return math.hypot(px - x1, py - y1)
        tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

    segs_all = [(s.GetNetname(), pcbnew.ToMM(s.GetStart().x), pcbnew.ToMM(s.GetStart().y), pcbnew.ToMM(s.GetEnd().x), pcbnew.ToMM(s.GetEnd().y), pcbnew.ToMM(s.GetWidth())) for s in b_routed.GetTracks() if not isinstance(s, pcbnew.PCB_VIA)]
    pads_all = [(p.GetNetname(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) * 0.5) for fp in b_routed.GetFootprints() for p in fp.Pads()]
    vias_all = [(v.GetNetname(), pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y)) for v in b_routed.GetTracks() if isinstance(v, pcbnew.PCB_VIA)]
    tie_pts = [(v.GetPosition().x, v.GetPosition().y) for v in b_routed.GetTracks() if isinstance(v, pcbnew.PCB_VIA) and v.GetNetname() == "GND"]
    for fp in b_routed.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                tie_pts.append((p.GetPosition().x, p.GetPosition().y))

    bcu_polys = [z.GetFilledPolysList(pcbnew.B_Cu) for z in b_routed.Zones() if z.GetNetname() == "GND" and z.GetLayer() == pcbnew.B_Cu]
    stitched_extra = 0
    for z in b_routed.Zones():
        if z.GetNetname() != "GND" or z.GetLayer() != pcbnew.F_Cu:
            continue
        pl = z.GetFilledPolysList(pcbnew.F_Cu)
        for k in range(pl.OutlineCount()):
            poly = pl.Outline(k)
            if any(poly.PointInside(pcbnew.VECTOR2I(x, y)) for x, y in tie_pts):
                continue
            bb = poly.BBox()
            x0, x1 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetRight())
            y0, y1 = pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetBottom())
            placed = False
            step = 0.45
            yy = y0 + 0.35
            while yy <= y1 - 0.35 and not placed:
                xx = x0 + 0.35
                while xx <= x1 - 0.35 and not placed:
                    pt_i = pcbnew.VECTOR2I(mm(xx), mm(yy))
                    if poly.PointInside(pt_i) and any(bp.Outline(j).PointInside(pt_i) for bp in bcu_polys for j in range(bp.OutlineCount())):
                        ok = True
                        for nn, sx1, sy1, sx2, sy2, sw in segs_all:
                            if nn != "GND" and seg_dist_mm(xx, yy, sx1, sy1, sx2, sy2) < 0.30 + sw * 0.5 + 0.25:
                                ok = False; break
                        if ok:
                            for nn, px1, py1, pr in pads_all:
                                if nn != "GND" and math.hypot(xx - px1, yy - py1) < 0.30 + pr + 0.30:
                                    ok = False; break
                        if ok:
                            for nn, vx1, vy1 in vias_all:
                                if math.hypot(xx - vx1, yy - vy1) < 0.90:
                                    ok = False; break
                        if ok:
                            v = pcbnew.PCB_VIA(b_routed)
                            v.SetPosition(pt_i)
                            v.SetWidth(mm(0.60))
                            v.SetDrill(mm(0.30))
                            v.SetNet(net_gnd)
                            b_routed.Add(v)
                            vias_all.append(("GND", xx, yy))
                            tie_pts.append((pt_i.x, pt_i.y))
                            stitched_extra += 1
                            placed = True
                    xx += step
                yy += step
    if stitched_extra:
        print(f"Auto-stitched {stitched_extra} F.Cu GND island(s) to B.Cu.")
        filler.Fill(b_routed.Zones())
    pcbnew.SaveBoard(str(pcb_path), b_routed)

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
    print("Saved v7.3 Freerouting-routed PCB and schematic.")


def main() -> None:
    setup_project_files()
    (EDA_DIR / f"{LIB_NAME}.kicad_sym").write_text(build_sym_text(prefix=""), encoding="utf-8")
    build_main_schematic()
    build_pcb()


if __name__ == "__main__":
    main()
