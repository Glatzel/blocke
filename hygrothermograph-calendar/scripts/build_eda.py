"""Generate KiCad 10 schematic, symbol library, footprints, and PCB.

Produces a Freerouting 45-deg routed 2-layer PCB for hygrothermograph-calendar
v8.1 (pure rectangular 75.2 x 56.2 mm PCB, 4 corner mounting holes H1..H4 only,
E-ink circuit 100% aligned with DESPI-C02_SCH V1.0.pdf).

Board: 75.2 x 56.2 x 1.6 mm (aux_axis_origin at 100.0, 100.0; JLCPCB <=100x100 free tier)
  - Right-handed PCB <-> Enclosure mapping (F.Cu faces REAR +Y_enc=9.64, B.Cu faces FRONT Y_enc=8.04):
        dx_kicad = -X_enc
        dy_kicad = 34.00 - Z_enc
  - 100% single-sided F.Cu SMD/THT assembly (ZERO components on B.Cu!).
  - Pure 4-vertex rectangular outline (no internal cutouts, no corner reliefs, no thermal slot).
  - 4x M2.2 NPTH corner mounting holes at (+32.0, +-26.0), (-29.5, +26.0), (-29.8, -26.0).
  - Key v8.1 updates (zero BOM changes vs v8.0):
      * E-ink circuit 100% matched to DESPI-C02_SCH V1.0.pdf:
        L1=10uH 1A (C350665, left/right electrode silkscreen bars), Q1=AO3400A (C20917), R15=3R (RESE, C17660), R16=10k (GDR pull-down), R17=3R (BS->GND 4-wire SPI),
        C8/C13/C14/C19=1uF 50V (C28323), C9/C10/C11/C12/C15/C16/C17/C18=4.7uF 25V (C1779)
      * LED1 (LED_CHRG) symbol polarity fixed to match LED0805-RD.kicad_mod (1=A, 2=K)
      * U3 (LM66100DCKR): Pin 3 (CE) tied to VSYS (VOUT) for automatic reverse-current blocking (fixes v8.0 backfeed when SuperMini USB is plugged in with battery attached)
      * U4 (GY-SHT40): Unshrouded 1x4P 2.54 mm 90-deg bent pin header (SDA/SCL/GND/VIN)
      * J4 (PBS-33B x2): 1x4P 2.54 mm PTH wire pads (CAL/GND/GND/FCST)
      * J2 (AFC07-S24ECC-00, C11092): F.Cu, mouth facing -dx edge
  - Routing: Specctra DSN -> Freerouting (45-deg push-and-shove) -> SES -> GND zone refill.

Usage (via Pixi, using the ``kicad`` package's bundled Python):
    pixi run build-eda
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import urllib.request
import uuid
from pathlib import Path

PROJ_DIR = Path(__file__).resolve().parent.parent
EDA_DIR = PROJ_DIR / "eda"
REPO_ROOT = PROJ_DIR.parent
OUT_DIR = EDA_DIR / "output"
REF_EDA = REPO_ROOT / "bike-speedometer" / "eda"
REF_PRETTY = REF_EDA / "bike-speedometer.pretty"
LOCAL_PRETTY = EDA_DIR / "hygrothermograph-calendar.pretty"

LIB_NAME = "hygrothermograph-calendar"
PROJECT_NAME = "hygrothermograph-calendar"
NS = uuid.UUID("c7f2a801-4d19-4b88-9e32-55a10f8c3001")

# Shared v8.0 mechanical coordinates (exact match to uniform 4.00 mm acrylic enclosure)
# Pure rectangular 75.2 x 56.2 mm PCB, 4 corner mounting holes H1..H4 only!
BOARD_W = 75.2
BOARD_H = 56.2
MOUNT_HOLES = [
    (32.00, 26.00),  # H1 bottom-right (KiCad F.Cu view)
    (32.00, -26.00),  # H2 top-right
    (-29.50, 26.00),  # H3 bottom-left
    (-29.80, -26.00),  # H4 top-left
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
    "SW_Tactile_TC1102N_H3p15.kicad_mod",
]


def create_custom_footprints_with_pcbnew() -> None:
    import pcbnew

    def mm(v: float) -> int:
        return pcbnew.FromMM(v)

    def v2(x: float, y: float) -> pcbnew.VECTOR2I:
        return pcbnew.VECTOR2I(mm(x), mm(y))

    def add_rect(
        fp: pcbnew.FOOTPRINT,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        layer,
        width: float = 0.12,
    ) -> None:
        r = pcbnew.PCB_SHAPE(fp)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(v2(x0, y0))
        r.SetEnd(v2(x1, y1))
        r.SetLayer(layer)
        r.SetWidth(mm(width))
        r.SetFilled(False)
        fp.Add(r)

    def add_line(
        fp: pcbnew.FOOTPRINT,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        layer,
        width: float = 0.12,
    ) -> None:
        ln = pcbnew.PCB_SHAPE(fp)
        ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
        ln.SetStart(v2(x0, y0))
        ln.SetEnd(v2(x1, y1))
        ln.SetLayer(layer)
        ln.SetWidth(mm(width))
        fp.Add(ln)

    def add_text(
        fp: pcbnew.FOOTPRINT,
        txt: str,
        x: float,
        y: float,
        size: float = 0.80,
        layer=pcbnew.F_SilkS,
    ) -> None:
        t = pcbnew.PCB_TEXT(fp)
        t.SetText(txt)
        t.SetPosition(v2(x, y))
        t.SetLayer(layer)
        t.SetTextSize(v2(size, size))
        t.SetTextThickness(mm(0.12))
        fp.Add(t)

    def add_smd_pad(
        fp: pcbnew.FOOTPRINT,
        num: str,
        x: float,
        y: float,
        w: float = 2.2,
        h: float = 1.6,
    ) -> None:
        pad = pcbnew.PAD(fp)
        pad.SetNumber(num)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT)
        pad.SetPosition(v2(x, y))
        pad.SetSize(v2(w, h))
        pad.SetLayerSet(pad.SMDMask())
        fp.Add(pad)

    def add_pth_pad(
        fp: pcbnew.FOOTPRINT,
        num: str,
        x: float,
        y: float,
        size: float = 1.7,
        drill: float = 1.0,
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
        fp_txt = txt[start:end].replace(
            f'(footprint "{LIB_NAME}:{name}"', f'(footprint "{name}"', 1
        )
        if model_block:
            last_p = fp_txt.rfind(")")
            fp_txt = fp_txt[:last_p] + "\n" + model_block + "\n)"
        out = LOCAL_PRETTY / f"{name}.kicad_mod"
        out.write_text(fp_txt + "\n", encoding="utf-8")
        assert pcbnew.FootprintLoad(str(LOCAL_PRETTY), name) is not None, (
            f"Failed to reload {out}"
        )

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
    add_text(sm, "G5", -4.7, -8.89, 0.80, pcbnew.F_SilkS)
    add_text(sm, "5V", 4.7, -8.89, 0.80, pcbnew.F_SilkS)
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
    # THT pads: Pin 1 SDA (rect, top), Pin 2 SCL, Pin 3 GND, Pin 4 VIN (bottom)
    # Matches standard purple GY-SHT40 rotated 90 deg CCW (sensor IC facing -X vents, pins on -Y front edge)
    add_pth_pad(hdr, "1", 0.0, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_RECT)
    add_pth_pad(hdr, "2", 0.0, 2.54, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_pth_pad(hdr, "3", 0.0, 5.08, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_pth_pad(hdr, "4", 0.0, 7.62, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    # Silkscreen outline for 2.54 mm bar + bent pin arrows pointing +X (-X_enc vents)
    add_rect(hdr, -1.27, -1.27, 1.27, 8.89, pcbnew.F_SilkS, 0.12)
    add_rect(hdr, -1.27, -1.27, 1.27, 8.89, pcbnew.F_Fab, 0.10)
    for i, lbl in enumerate(("SDA", "SCL", "GND", "VIN")):
        py = i * 2.54
        add_line(hdr, 1.27, py, 3.10, py, pcbnew.F_SilkS, 0.15)
        add_text(hdr, lbl, -3.2, py, 0.80, pcbnew.F_SilkS)
    # Keep courtyard strictly inside board edge dx = +40.6 when placed at dx = +37.0
    # Omit untrimmed 6 mm KiCad STEP model (assembly.json supplies exact 3.4 mm trimmed bent pins + GY-SHT40!)
    add_rect(hdr, -1.40, -1.40, 3.30, 9.02, pcbnew.F_CrtYd, 0.05)
    save_fp(hdr, "PinHeader_1x04_P2.54mm_Horizontal_SHT40")

    # 3. 1x4P 2.54 mm PTH wire-pad header (J4) for 2x panel-mount PBS-33B buttons (2 dedicated holes per button!)
    #    Pad 1 (+3.81, left in enc): CAL | Pad 2 (+1.27): GND | Pad 3 (-1.27): GND | Pad 4 (-3.81, right in enc): FCST
    btn = pcbnew.FOOTPRINT(tmp_b)
    btn.SetReference("REF**")
    btn.SetValue("PinHeader_1x04_P2.54mm_Buttons")
    btn.Reference().SetPosition(v2(0.0, 2.20))
    btn.Value().SetPosition(v2(0.0, 3.50))
    btn.Reference().SetTextSize(v2(0.80, 0.80))
    btn.Reference().SetTextThickness(mm(0.12))
    btn.Value().SetVisible(False)
    btn.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    add_pth_pad(btn, "1", 3.81, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_RECT)
    add_pth_pad(btn, "2", 1.27, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_pth_pad(btn, "3", -1.27, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_pth_pad(btn, "4", -3.81, 0.0, 1.7, 1.0, pcbnew.PAD_SHAPE_CIRCLE)
    add_rect(btn, -5.08, -1.27, 5.08, 1.27, pcbnew.F_SilkS, 0.12)
    add_rect(btn, -5.08, -1.27, 5.08, 1.27, pcbnew.F_Fab, 0.10)
    add_text(btn, "CAL", 3.81, -2.20, 0.80, pcbnew.F_SilkS)
    add_text(btn, "FCST", -3.81, -2.20, 0.80, pcbnew.F_SilkS)
    add_rect(btn, -5.10, -1.40, 5.10, 1.40, pcbnew.F_CrtYd, 0.05)
    save_fp(btn, "PinHeader_1x04_P2.54mm_Buttons")


def patch_local_footprint(fn: str, txt: str) -> str:
    """Apply verified v8.0 hardware fixes locally after copying from REF_PRETTY.

    Parameters
    ----------
    fn : str
        Footprint filename (``*.kicad_mod``).
    txt : str
        Raw footprint file contents.

    Returns
    -------
    str
        Patched footprint contents.
    """
    if fn == "USB-C-SMD_10P-P1.00-L6.8-W8.9.kicad_mod":
        assert txt.count("(drill oval 1.2 0.6)") == 4, (
            "Expected 4 USB-C shield slot drills"
        )
        txt = txt.replace("(drill oval 1.2 0.6)", "(drill oval 0.6 1.2)")
    elif fn == "FPC-SMD_24P-P0.50_AFC07-S24ECC-00.kicad_mod":
        txt_new = txt.replace(
            '(descr "Hirose FH12, FFC/FPC connector, FH12-24S-0.5SH, 24 Pins per row (https://www.hirose.com/product/en/products/FH12/FH12-24S-0.5SH(55)/)")',
            '(descr "Jushuo AFC07-S24ECC-00 land pattern (mounting tabs matched to Jushuo AFC07-S24)")',
        )
        assert txt_new != txt, "Expected J2 descr string"
        txt = txt_new
        txt, n25 = re.subn(
            r'(\(pad "25" smd rect\s+\(at )-7\.65 1\.4(\)\s+\(size )1\.8 2\.2(\))',
            r"\g<1>-7.4 0.5\g<2>2 3\g<3>",
            txt,
        )
        txt, n26 = re.subn(
            r'(\(pad "26" smd rect\s+\(at )7\.65 1\.4(\)\s+\(size )1\.8 2\.2(\))',
            r"\g<1>7.4 0.5\g<2>2 3\g<3>",
            txt,
        )
        assert n25 == 1 and n26 == 1, (
            f"Expected J2 pads 25/26 updated once, got {n25}/{n26}"
        )
        # Remove F.SilkS side lines that overlap shifted 2.0x3.0 mounting pads (y in [-1.0, +2.0])
        for side_x in ("-7.65", "7.65"):
            txt, ns = re.subn(
                rf'\t\(fp_line\s+\(start {re.escape(side_x)} -1\.3\)\s+\(end {re.escape(side_x)} 0\.04\)\s+\(stroke\s+\(width 0\.12\)\s+\(type solid\)\s+\)\s+\(layer "F\.SilkS"\)\s+\)\n?',
                "",
                txt,
            )
            assert ns == 1, (
                f"Expected J2 silk line at x={side_x} removed once, got {ns}"
            )
    elif fn == "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN.kicad_mod":
        txt, n4 = re.subn(
            r'(\(pad "4" smd rect\s+\(at )-3\.35 2(\)\s+\(size )1\.5 1\.55(\))',
            r"\g<1>-3.35 2.9251\g<2>1.5 3.4\g<3>",
            txt,
        )
        assert n4 == 1, f"Expected J3 pad 4 updated once, got {n4}"
    elif fn == "IND-SMD_L4.9-W4.9_CDRH4D28C.kicad_mod":
        # Replace 45-deg diagonal pads with official Sumida CDRH4D28 (CDRH4D28NP-100NC, C350665)
        # recommended land pattern: 5.3 mm outer span, 1.5 mm inner gap, 1.9 mm length, 4.5 mm width.
        txt, ns = re.subn(
            r'(\t\(fp_line\b.*?\(layer "F\.CrtYd"\).*?\n\t\)\n)(?=\t\(pad "1")',
            (
                "\t(fp_line\n"
                "\t\t(start -1.2 -2.65)\n"
                "\t\t(end 1.2 -2.65)\n"
                "\t\t(stroke\n"
                "\t\t\t(width 0.15)\n"
                "\t\t\t(type solid)\n"
                "\t\t)\n"
                '\t\t(layer "F.SilkS")\n'
                "\t)\n"
                "\t(fp_line\n"
                "\t\t(start -1.2 2.65)\n"
                "\t\t(end 1.2 2.65)\n"
                "\t\t(stroke\n"
                "\t\t\t(width 0.15)\n"
                "\t\t\t(type solid)\n"
                "\t\t)\n"
                '\t\t(layer "F.SilkS")\n'
                "\t)\n"
                "\t(fp_line\n"
                "\t\t(start -2.95 -1.6)\n"
                "\t\t(end -2.95 1.6)\n"
                "\t\t(stroke\n"
                "\t\t\t(width 0.25)\n"
                "\t\t\t(type solid)\n"
                "\t\t)\n"
                '\t\t(layer "F.SilkS")\n'
                "\t)\n"
                "\t(fp_line\n"
                "\t\t(start 2.95 -1.6)\n"
                "\t\t(end 2.95 1.6)\n"
                "\t\t(stroke\n"
                "\t\t\t(width 0.25)\n"
                "\t\t\t(type solid)\n"
                "\t\t)\n"
                '\t\t(layer "F.SilkS")\n'
                "\t)\n"
                "\t(fp_rect\n"
                "\t\t(start -3.2 -2.85)\n"
                "\t\t(end 3.2 2.85)\n"
                "\t\t(stroke\n"
                "\t\t\t(width 0.05)\n"
                "\t\t\t(type solid)\n"
                "\t\t)\n"
                "\t\t(fill no)\n"
                '\t\t(layer "F.CrtYd")\n'
                "\t)\n"
            ),
            txt,
            count=1,
            flags=re.DOTALL,
        )
        assert ns == 1, f"Expected L1 silk/crtyd block replaced once, got {ns}"
        txt, np1 = re.subn(
            r'(\(pad "1" smd rect\s+\(at )-1\.8561 -1\.8561 315(\)\s+\(size )1\.25 2(\))',
            r"\g<1>-1.7 0\g<2>1.9 4.5\g<3>",
            txt,
        )
        txt, np2 = re.subn(
            r'(\(pad "2" smd rect\s+\(at )1\.8561 1\.8561 315(\)\s+\(size )1\.25 2(\))',
            r"\g<1>1.7 0\g<2>1.9 4.5\g<3>",
            txt,
        )
        assert np1 == 1 and np2 == 1, (
            f"Expected L1 pads 1/2 updated once, got {np1}/{np2}"
        )
    return txt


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
            txt = re.sub(
                r'\t\(model "\$\{KIPRJMOD\}/[^"]+".*?\n\t\)\n?',
                "",
                txt,
                flags=re.DOTALL,
            )
            txt = patch_local_footprint(fn, txt)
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

    # Fix LED_CHRG polarity to match LED0805-RD.kicad_mod (pad 1 = Anode at -X, pad 2 = Cathode at +X)
    ref_sym = re.sub(
        r'\t\(symbol "LED_CHRG_0_1".*?(?=\t\t\(embedded_fonts no\))',
        (
            '\t\t(symbol "LED_CHRG_0_1"\n'
            "\t\t\t(polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27) (xy 1.27 0) (xy -1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))\n"
            "\t\t\t(polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))\n"
            "\t\t)\n"
            '\t\t(symbol "LED_CHRG_1_1"\n'
            "\t\t\t(pin passive line (at -5.08 0 0) (length 3.81)\n"
            '\t\t\t\t(name "A" (effects (font (size 1.016 1.016))))\n'
            '\t\t\t\t(number "1" (effects (font (size 1.016 1.016))))\n'
            "\t\t\t)\n"
            "\t\t\t(pin passive line (at 5.08 0 180) (length 3.81)\n"
            '\t\t\t\t(name "K" (effects (font (size 1.016 1.016))))\n'
            '\t\t\t\t(number "2" (effects (font (size 1.016 1.016))))\n'
            "\t\t\t)\n"
            "\t\t)\n"
        ),
        ref_sym,
        count=1,
        flags=re.DOTALL,
    )

    # Rename L_47uH -> L_10uH to match DESPI-C02_SCH V1.0.pdf (10uH 1A inductor)
    ref_sym = (
        ref_sym.replace('"L_47uH"', '"L_10uH"')
        .replace('"L_47uH_0_1"', '"L_10uH_0_1"')
        .replace('"L_47uH_1_1"', '"L_10uH_1_1"')
    )
    ref_sym = ref_sym.replace('(property "Value" "47uH"', '(property "Value" "10uH 1A"')

    # Update AFC07-S24ECC-00 pin labels to match DESPI-C02_SCH V1.0.pdf (Pad k = P1 pin 25 - k)
    for old_lbl, new_lbl in (
        ('"P23_VGL"', '"P23_PREVGL"'),
        ('"P21_VGH"', '"P21_PREVGH"'),
        ('"P20_VSH1"', '"P20_VSH"'),
        ('"P5_VSH2"', '"P5_VGH"'),
        ('"P4_NC"', '"P4_VGL"'),
    ):
        ref_sym = ref_sym.replace(old_lbl, new_lbl)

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
		(property "Description" "GY-SHT40 vertical on unshrouded 1x4P 2.54mm 90-deg bent pin header (SDA/SCL/GND/VIN)" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "GY-SHT40_0_1"
			(rectangle (start -7.62 5.08) (end 7.62 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "GY-SHT40_1_1"
			(pin bidirectional line (at -10.16 3.81 0) (length 2.54) (name "SDA" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin input line (at -10.16 1.27 0) (length 2.54) (name "SCL" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at -10.16 -1.27 0) (length 2.54) (name "GND" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin power_in line (at -10.16 -3.81 0) (length 2.54) (name "VIN" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
		)
		(embedded_fonts no)
	)
	(symbol "{prefix}BTN_HDR_4P"
		(pin_names (offset 1.016))
		(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)
		(property "Reference" "J" (at -7.62 6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Value" "PBS-33B x2" (at -7.62 -6.35 0) (effects (font (size 1.15 1.15)) (justify left)))
		(property "Footprint" "{LIB_NAME}:PinHeader_1x04_P2.54mm_Buttons" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(property "Description" "1x4P 2.54mm wire pads for 2x panel-mount PBS-33B momentary buttons" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))
		(symbol "BTN_HDR_4P_0_1"
			(rectangle (start -7.62 5.08) (end 7.62 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "BTN_HDR_4P_1_1"
			(pin passive line (at -10.16 3.81 0) (length 2.54) (name "CAL" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))
			(pin passive line (at -10.16 1.27 0) (length 2.54) (name "GND1" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))
			(pin passive line (at -10.16 -1.27 0) (length 2.54) (name "GND2" (effects (font (size 1.016 1.016)))) (number "3" (effects (font (size 1.016 1.016)))))
			(pin passive line (at -10.16 -3.81 0) (length 2.54) (name "FCST" (effects (font (size 1.016 1.016)))) (number "4" (effects (font (size 1.016 1.016)))))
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
    "L_10uH": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "D_MBR0530": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "LED_CHRG": {"1": (-5.08, 0, "L"), "2": (5.08, 0, "R")},
    "LED_STDBY": {"2": (-5.08, 0, "L"), "1": (5.08, 0, "R")},
    "USB_C_6P": {
        "2": (-10.16, 3.81, "L"),
        "5": (-10.16, 1.27, "L"),
        "3": (-10.16, -1.27, "L"),
        "4": (-10.16, -3.81, "L"),
        "1": (10.16, 3.81, "R"),
        "6": (10.16, 1.27, "R"),
        "0": (10.16, -1.27, "R"),
    },
    "TP4056": {
        "4": (-11.43, 6.35, "L"),
        "8": (-11.43, 3.81, "L"),
        "1": (-11.43, 1.27, "L"),
        "2": (-11.43, -1.27, "L"),
        "3": (-11.43, -3.81, "L"),
        "9": (-11.43, -6.35, "L"),
        "5": (11.43, 6.35, "R"),
        "7": (11.43, 3.81, "R"),
        "6": (11.43, 1.27, "R"),
    },
    "JST_PH_2P": {
        "1": (-10.16, 1.27, "L"),
        "2": (-10.16, -1.27, "L"),
        "3": (10.16, 1.27, "R"),
        "4": (10.16, -1.27, "R"),
    },
    "LM66100DCK": {
        "1": (-10.16, 2.54, "L"),
        "3": (-10.16, 0.0, "L"),
        "2": (-10.16, -2.54, "L"),
        "6": (10.16, 2.54, "R"),
        "5": (10.16, 0.0, "R"),
        "4": (10.16, -2.54, "R"),
    },
    "ESP32-C3-SuperMini": {
        "1": (-13.97, 8.89, "L"),
        "2": (-13.97, 6.35, "L"),
        "3": (-13.97, 3.81, "L"),
        "4": (-13.97, 1.27, "L"),
        "5": (-13.97, -1.27, "L"),
        "6": (-13.97, -3.81, "L"),
        "7": (-13.97, -6.35, "L"),
        "8": (-13.97, -8.89, "L"),
        "16": (13.97, 8.89, "R"),
        "15": (13.97, 6.35, "R"),
        "14": (13.97, 3.81, "R"),
        "13": (13.97, 1.27, "R"),
        "12": (13.97, -1.27, "R"),
        "11": (13.97, -3.81, "R"),
        "10": (13.97, -6.35, "R"),
        "9": (13.97, -8.89, "R"),
    },
    "GY-SHT40": {
        "1": (-10.16, 3.81, "L"),
        "2": (-10.16, 1.27, "L"),
        "3": (-10.16, -1.27, "L"),
        "4": (-10.16, -3.81, "L"),
    },
    "AFC07-S24ECC-00": {
        **{str(i): (-15.24, 15.24 - (i - 1) * 2.54, "L") for i in range(1, 14)},
        **{str(i): (15.24, 15.24 - (i - 14) * 2.54, "R") for i in range(14, 27)},
    },
    "Q_NMOS_SI2302": {
        "1": (-7.62, 1.27, "L"),
        "3": (7.62, 1.27, "R"),
        "2": (7.62, -1.27, "R"),
    },
    "Q_PMOS_AO3401A": {
        "1": (-7.62, 1.27, "L"),
        "2": (7.62, 1.27, "R"),
        "3": (7.62, -1.27, "R"),
    },
    "BTN_HDR_4P": {
        "1": (-10.16, 3.81, "L"),
        "2": (-10.16, 1.27, "L"),
        "3": (-10.16, -1.27, "L"),
        "4": (-10.16, -3.81, "L"),
    },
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
        self,
        sym: str,
        ref: str,
        val: str,
        fp: str,
        x: float,
        y: float,
        nets: dict[str, str],
        lcsc: str = "",
        dnp: bool = False,
        in_bom: bool = True,
    ) -> None:
        x = round(round(x / 2.54) * 2.54, 2)
        y = round(round(y / 2.54) * 2.54, 2)
        su = self._u(f"sym_{ref}")
        pins_xml = "\n".join(
            f'\t\t(pin "{p}" (uuid "{self._u(f"p_{ref}_{p}")}"))' for p in SYM_PINS[sym]
        )
        dnp_str = "yes" if dnp else "no"
        bom_str = "yes" if in_bom else "no"
        lcsc_prop = (
            f'\n\t\t(property "LCSC" "{lcsc}" (at {x} {y} 0) (hide yes) (effects (font (size 1.0 1.0))))'
            if lcsc
            else ""
        )
        fp_field = f"{LIB_NAME}:{fp}" if fp else ""
        self.items.append(
            f'\t(symbol (lib_id "{LIB_NAME}:{sym}") (at {x} {y} 0) (unit 1)\n'
            f"\t\t(exclude_from_sim no) (in_bom {bom_str}) (on_board {bom_str}) (dnp {dnp_str})\n"
            f'\t\t(fields_autoplaced yes) (uuid "{su}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x} {y - 3.0} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Value" "{val}" (at {x} {y + 3.0} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Footprint" "{fp_field}" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Datasheet" "" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Description" "" (at {x} {y} 0) (hide yes) (effects (font (size 1.016 1.016)))){lcsc_prop}\n'
            f"{pins_xml}\n"
            f'\t\t(instances (project "{self.project_name}" (path "/{self.root_uuid}" (reference "{ref}") (unit 1))))\n'
            f"\t)"
        )
        for pnum, (dx, dy, side) in SYM_PINS[sym].items():
            px, py = sch_pin(dx, dy, x, y)
            net = nets.get(pnum, "NC")
            if net == "NC":
                self.items.append(
                    f'\t(no_connect (at {px} {py}) (uuid "{self._u("nc")}"))'
                )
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
                    f"\t)"
                )

    def render(self) -> str:
        embedded = build_sym_text(prefix=f"{LIB_NAME}:")
        return (
            f'(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n'
            f'\t(uuid "{self.root_uuid}")\n\t(paper "A2")\n'
            f'\t(title_block\n\t\t(title "{self.title}")\n\t\t(rev "v8.1")\n\t\t(comment 1 "{self.comment}")\n\t)\n'
            f"\t(lib_symbols\n{embedded}\n\t)\n"
            + "\n".join(self.items)
            + '\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
        )


def build_main_schematic() -> None:
    s = SchematicBuilder(
        PROJECT_NAME,
        "hygrothermograph-calendar v8.1 (Single-Sided F.Cu PCB, Pure Rect 75.2x56.2mm)",
        "ESP32-C3 SuperMini + GDEY027T91 (DESPI-C02 V1.0 exact) + GY-SHT40 + J4 PBS-33B x2 + 124065 LiPo + AO3401A + TP4056 + LM66100",
    )

    s.add_box(20, 20, 175, 70, "Power Flags (ERC)")
    for idx, net in enumerate(("GND", "VBUS", "B_POS")):
        s.add_sym(
            "PWR_FLAG",
            f"#FLG0{idx + 1}",
            "PWR_FLAG",
            "",
            40 + idx * 45,
            50,
            {"1": net},
            in_bom=False,
        )

    s.add_box(
        20, 80, 195, 225, "1. USB-C Charging (Left Edge) & TP4056 (500 mA + 0-45 C NTC)"
    )
    s.add_sym(
        "USB_C_6P",
        "J1",
        "TYPE-C-31-M-17",
        "USB-C-SMD_10P-P1.00-L6.8-W8.9",
        55,
        115,
        {
            "2": "VBUS",
            "5": "VBUS",
            "3": "CC1",
            "4": "CC2",
            "1": "GND",
            "6": "GND",
            "0": "GND",
        },
        lcsc="C283540",
    )
    s.add_sym(
        "R_0805",
        "R1",
        "5.1k",
        "R0805",
        55,
        142,
        {"1": "CC1", "2": "GND"},
        lcsc="C27834",
    )
    s.add_sym(
        "R_0805",
        "R2",
        "5.1k",
        "R0805",
        55,
        157,
        {"1": "CC2", "2": "GND"},
        lcsc="C27834",
    )
    s.add_sym(
        "TP4056",
        "U2",
        "TP4056",
        "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP",
        125,
        125,
        {
            "4": "VBUS",
            "8": "VBUS",
            "1": "NTC_TEMP",
            "2": "PROG",
            "3": "GND",
            "9": "GND",
            "5": "VBAT",
            "7": "CHRG_N",
            "6": "STDBY_N",
        },
        lcsc="C382139",
    )
    s.add_sym(
        "R_0805",
        "R3",
        "2.4k",
        "R0805",
        125,
        158,
        {"1": "PROG", "2": "GND"},
        lcsc="C17526",
    )
    s.add_sym(
        "R_0805",
        "R11",
        "5.1k",
        "R0805",
        125,
        173,
        {"1": "VBUS", "2": "NTC_TEMP"},
        lcsc="C27834",
    )
    s.add_sym(
        "NTC_0805",
        "RT1",
        "10k B3950",
        "R0805",
        125,
        188,
        {"1": "NTC_TEMP", "2": "GND"},
        lcsc="C2892549",
    )
    s.add_sym(
        "R_0805",
        "R12",
        "51k",
        "R0805",
        125,
        203,
        {"1": "NTC_TEMP", "2": "GND"},
        lcsc="C17737",
    )
    s.add_sym(
        "LED_CHRG",
        "LED1",
        "RED",
        "LED0805-RD",
        172,
        108,
        {"1": "VBUS", "2": "CHRG_A"},
        lcsc="C84256",
    )
    s.add_sym(
        "R_0805",
        "R4",
        "1k",
        "R0805",
        172,
        123,
        {"1": "CHRG_A", "2": "CHRG_N"},
        lcsc="C17513",
    )
    s.add_sym(
        "LED_STDBY",
        "LED2",
        "GREEN",
        "LED0805-R-RD",
        172,
        143,
        {"1": "VBUS", "2": "STDBY_A"},
        lcsc="C2297",
    )
    s.add_sym(
        "R_0805",
        "R5",
        "1k",
        "R0805",
        172,
        158,
        {"1": "STDBY_A", "2": "STDBY_N"},
        lcsc="C17513",
    )

    s.add_box(
        20,
        235,
        195,
        365,
        "2. 124065 Protected LiPo, AO3401A Reverse-Polarity, LM66100 & ADC",
    )
    s.add_sym(
        "JST_PH_2P",
        "J3",
        "S2B-PH-SM4-TB",
        "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN",
        55,
        265,
        {"1": "B_POS", "2": "GND", "3": "GND", "4": "GND"},
        lcsc="C295747",
    )
    s.add_sym(
        "Q_PMOS_AO3401A",
        "Q2",
        "AO3401A",
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        115,
        265,
        {"1": "GND", "2": "VBAT", "3": "B_POS"},
        lcsc="C15127",
    )
    s.add_sym(
        "LM66100DCK",
        "U3",
        "LM66100DCKR",
        "SOT-363_SC-70-6",
        115,
        305,
        {"1": "VBAT", "3": "VSYS", "2": "GND", "6": "VSYS", "5": "NC", "4": "NC"},
        lcsc="C2869734",
    )
    s.add_sym(
        "D_MBR0530",
        "D4",
        "B5819W",
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        115,
        338,
        {"2": "VBUS", "1": "VSYS"},
        lcsc="C8598",
    )
    s.add_sym(
        "C_0805",
        "C1",
        "10uF 25V",
        "C0805",
        168,
        255,
        {"1": "VBUS", "2": "GND"},
        lcsc="C15850",
    )
    s.add_sym(
        "C_0805",
        "C2",
        "10uF 25V",
        "C0805",
        168,
        272,
        {"1": "VBAT", "2": "GND"},
        lcsc="C15850",
    )
    s.add_sym(
        "C_0805",
        "C3",
        "10uF 25V",
        "C0805",
        168,
        289,
        {"1": "VSYS", "2": "GND"},
        lcsc="C15850",
    )
    s.add_sym(
        "R_0805",
        "R13",
        "470k",
        "R0805",
        168,
        314,
        {"1": "VBAT", "2": "VBAT_ADC"},
        lcsc="C17709",
    )
    s.add_sym(
        "R_0805",
        "R14",
        "470k",
        "R0805",
        168,
        330,
        {"1": "VBAT_ADC", "2": "GND"},
        lcsc="C17709",
    )
    s.add_sym(
        "C_0805",
        "C6",
        "100nF 50V",
        "C0805",
        168,
        346,
        {"1": "VBAT_ADC", "2": "GND"},
        lcsc="C49678",
    )

    s.add_box(
        205,
        20,
        360,
        210,
        "3. MCU — ESP32-C3 SuperMini & Button Wire Pads (J4 -> PBS-33B x2)",
    )
    s.add_sym(
        "ESP32-C3-SuperMini",
        "U1",
        "ESP32-C3 SuperMini",
        "ESP32-C3-SuperMini_2x8P_SMD",
        282,
        85,
        {
            "1": "EPD_MOSI",
            "2": "EPD_DC",
            "3": "EPD_RST",
            "4": "NC",
            "5": "NC",
            "6": "EPD_BUSY",
            "7": "I2C_SDA",
            "8": "I2C_SCL",
            "9": "BTN_CAL",
            "10": "BTN_FCST",
            "11": "EPD_CS",
            "12": "VBAT_ADC",
            "13": "EPD_SCK",
            "14": "3V3",
            "15": "GND",
            "16": "VSYS",
        },
    )
    s.add_sym(
        "R_0805",
        "R8",
        "10k",
        "R0805",
        238,
        138,
        {"1": "3V3", "2": "EPD_CS"},
        lcsc="C17414",
    )
    s.add_sym(
        "R_0805",
        "R6",
        "100k",
        "R0805",
        280,
        138,
        {"1": "3V3", "2": "BTN_CAL"},
        lcsc="C149504",
    )
    s.add_sym(
        "R_0805",
        "R7",
        "100k",
        "R0805",
        322,
        138,
        {"1": "3V3", "2": "BTN_FCST"},
        lcsc="C149504",
    )
    s.add_sym(
        "C_0805",
        "C4",
        "100nF 50V",
        "C0805",
        280,
        155,
        {"1": "BTN_CAL", "2": "GND"},
        lcsc="C49678",
    )
    s.add_sym(
        "C_0805",
        "C5",
        "100nF 50V",
        "C0805",
        322,
        155,
        {"1": "BTN_FCST", "2": "GND"},
        lcsc="C49678",
    )
    s.add_sym(
        "BTN_HDR_4P",
        "J4",
        "PBS-33B x2",
        "PinHeader_1x04_P2.54mm_Buttons",
        300,
        185,
        {"1": "BTN_CAL", "2": "GND", "3": "GND", "4": "BTN_FCST"},
    )

    s.add_box(
        205,
        220,
        360,
        310,
        "4. GY-SHT40 Module (1x4P 2.54mm 90-deg Bent Header: SDA/SCL/GND/VIN)",
    )
    s.add_sym(
        "GY-SHT40",
        "U4",
        "GY-SHT40",
        "PinHeader_1x04_P2.54mm_Horizontal_SHT40",
        262,
        255,
        {"1": "I2C_SDA", "2": "I2C_SCL", "3": "GND", "4": "3V3"},
    )

    s.add_box(
        370,
        20,
        565,
        385,
        "5. GDEY027T91 (DESPI-C02 V1.0 Exact) 24P Top-Contact ZIF (F.Cu)",
    )
    s.add_sym(
        "AFC07-S24ECC-00",
        "J2",
        "AFC07-S24ECC-00",
        "FPC-SMD_24P-P0.50_AFC07-S24ECC-00",
        435,
        95,
        {
            "1": "EPD_VCOM",
            "2": "EPD_PREVGL",
            "3": "EPD_VSL",
            "4": "EPD_PREVGH",
            "5": "EPD_VSH",
            "6": "EPD_VPP",
            "7": "EPD_VDD",
            "8": "GND",
            "9": "3V3",
            "10": "3V3",
            "11": "EPD_MOSI",
            "12": "EPD_SCK",
            "13": "EPD_CS",
            "14": "EPD_DC",
            "15": "EPD_RST",
            "16": "EPD_BUSY",
            "17": "EPD_BS",
            "18": "NC",
            "19": "NC",
            "20": "EPD_VGH_CAP",
            "21": "EPD_VGL_CAP",
            "22": "EPD_RESE",
            "23": "EPD_GDR",
            "24": "NC",
            "25": "GND",
            "26": "GND",
        },
        lcsc="C11092",
    )
    s.add_sym(
        "L_10uH",
        "L1",
        "10uH 1A",
        "IND-SMD_L4.9-W4.9_CDRH4D28C",
        415,
        160,
        {"1": "3V3", "2": "EPD_SW"},
        lcsc="C350665",
    )
    s.add_sym(
        "Q_NMOS_SI2302",
        "Q1",
        "AO3400A",
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        415,
        185,
        {"1": "EPD_GDR", "3": "EPD_SW", "2": "EPD_RESE"},
        lcsc="C20917",
    )
    s.add_sym(
        "R_0805",
        "R15",
        "3R",
        "R0805",
        415,
        210,
        {"1": "EPD_RESE", "2": "GND"},
        lcsc="C17660",
    )
    s.add_sym(
        "R_0805",
        "R16",
        "10k",
        "R0805",
        415,
        228,
        {"1": "EPD_GDR", "2": "GND"},
        lcsc="C17414",
    )
    s.add_sym(
        "R_0805",
        "R17",
        "3R",
        "R0805",
        495,
        228,
        {"1": "EPD_BS", "2": "GND"},
        lcsc="C17660",
    )
    s.add_sym(
        "D_MBR0530",
        "D1",
        "B5819W",
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        495,
        160,
        {"2": "EPD_SW", "1": "EPD_PREVGH"},
        lcsc="C8598",
    )
    s.add_sym(
        "D_MBR0530",
        "D2",
        "B5819W",
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        495,
        180,
        {"2": "EPD_CP", "1": "GND"},
        lcsc="C8598",
    )
    s.add_sym(
        "D_MBR0530",
        "D3",
        "B5819W",
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        495,
        200,
        {"2": "EPD_PREVGL", "1": "EPD_CP"},
        lcsc="C8598",
    )

    cap_nets = [
        ("C8", "1uF 50V", "C28323", "EPD_VCOM", "GND"),
        ("C9", "4.7uF 25V", "C1779", "EPD_PREVGL", "GND"),
        ("C10", "4.7uF 25V", "C1779", "EPD_VSL", "GND"),
        ("C11", "4.7uF 25V", "C1779", "EPD_PREVGH", "GND"),
        ("C12", "4.7uF 25V", "C1779", "EPD_VSH", "GND"),
        ("C15", "4.7uF 25V", "C1779", "EPD_VGH_CAP", "GND"),
        ("C17", "4.7uF 25V", "C1779", "EPD_VGL_CAP", "GND"),
        ("C13", "1uF 50V", "C28323", "EPD_VPP", "GND"),
        ("C14", "1uF 50V", "C28323", "EPD_VDD", "GND"),
        ("C16", "4.7uF 25V", "C1779", "EPD_SW", "EPD_CP"),
        ("C18", "4.7uF 25V", "C1779", "3V3", "GND"),
        ("C19", "1uF 50V", "C28323", "3V3", "GND"),
    ]
    for idx, (ref, val, lcsc, n1, n2) in enumerate(cap_nets):
        col, row = idx // 6, idx % 6
        s.add_sym(
            "C_0805",
            ref,
            val,
            "C0805",
            415 + col * 85,
            255 + row * 19,
            {"1": n1, "2": n2},
            lcsc=lcsc,
        )

    (EDA_DIR / f"{PROJECT_NAME}.kicad_sch").write_text(s.render(), encoding="utf-8")


# ---------------------------------------------------------------------------
# 4. Freerouting Helper (uses local pixi.toml openjdk!)
# ---------------------------------------------------------------------------
def find_pixi_java() -> str:
    if java := shutil.which("java"):
        return java
    for rel in ("Library/bin/java.exe", "bin/java"):
        cand = PROJ_DIR / ".pixi" / "envs" / "default" / rel
        if cand.exists():
            return str(cand)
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
    assets = [
        a
        for a in data["assets"]
        if a["name"].endswith(".jar") and "source" not in a["name"].lower()
    ]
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

    def add_silk_text(
        board: pcbnew.BOARD,
        txt: str,
        x: float,
        y: float,
        size: float = 0.85,
        layer=pcbnew.F_SilkS,
    ) -> None:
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
        board: pcbnew.BOARD,
        fp_name: str,
        ref: str,
        val: str,
        x: float,
        y: float,
        rot_deg: float,
        pad_nets: dict[str, str],
        net_map: dict,
        lcsc: str = "",
        ref_offset: tuple[float, float] | None = None,
        back: bool = False,
        hide_ref: bool = False,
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
        for fld in fp.GetFields():
            if fld.GetName() != "Reference":
                fld.SetVisible(False)
                if fld.GetName() == "LCSC":
                    fld.SetLayer(pcbnew.B_Fab if back else pcbnew.F_Fab)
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

    def add_zone_keepout(
        board: pcbnew.BOARD, x0: float, y0: float, x1: float, y1: float
    ) -> None:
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

    def add_gnd_zone(
        board: pcbnew.BOARD,
        net_map: dict,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        layer,
    ) -> None:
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

    def add_via(
        board: pcbnew.BOARD,
        x: float,
        y: float,
        net_name: str,
        net_map: dict,
        size: float = 0.60,
        drill: float = 0.30,
    ) -> None:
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
    for net_name in ("VBUS", "VBAT", "VSYS", "3V3", "B_POS"):
        ns.SetNetclassPatternAssignment(net_name, "Power")

    net_map: dict = {}
    ox, oy = 100.0, 100.0
    hy = BOARD_H / 2.0

    # Pure 4-vertex rectangular Edge.Cuts polygon (75.2 x 56.2 mm, zero cutouts/slots!)
    outline_dxdy = [
        (-33.0, -28.1),
        (42.2, -28.1),
        (42.2, 28.1),
        (-33.0, 28.1),
    ]
    add_edge_poly(b, [(ox + x, oy + y) for x, y in outline_dxdy])

    # 4x M2.2 NPTH mounting holes
    for idx, (mx, my) in enumerate(MOUNT_HOLES, 1):
        place_fp(
            b,
            "MountingHole_2.2mm_M2_NPTH",
            f"H{idx}",
            "M2",
            ox + mx,
            oy + my,
            0,
            {},
            net_map,
            hide_ref=True,
        )

    # ---------------- 100% SINGLE-SIDED F.Cu PLACEMENT (ZERO parts on B.Cu!) ----------------
    # 1. J1 USB-C on extended upper-left tongue (+dx edge -> X_enc = -42.50, flush to left inner wall -42.60!)
    j1_fp = place_fp(
        b,
        "USB-C-SMD_10P-P1.00-L6.8-W8.9",
        "J1",
        "TYPE-C-31-M-17",
        ox + 37.8,
        oy - 16.0,
        -90,
        {
            "2": "VBUS",
            "5": "VBUS",
            "3": "CC1",
            "4": "CC2",
            "1": "GND",
            "6": "GND",
            "0": "GND",
        },
        net_map,
        lcsc="C283540",
        ref_offset=(-3.5, -6.0),
    )
    for rot_try in (-90, 90, 0, 180):
        j1_fp.SetOrientationDegrees(rot_try)
        tp = {
            p.GetNumber(): (
                pcbnew.ToMM(p.GetPosition().x) - ox,
                pcbnew.ToMM(p.GetPosition().y) - oy,
            )
            for p in j1_fp.Pads()
        }
        p0_xs = [
            pcbnew.ToMM(p.GetPosition().x) - ox
            for p in j1_fp.Pads()
            if p.GetNumber() == "0"
        ]
        if tp["2"][0] < sum(p0_xs) / len(p0_xs) - 1.0:
            print(
                f"J1 oriented rot={rot_try}: p2={tuple(round(v, 2) for v in tp['2'])}, p0_avg_x={round(sum(p0_xs) / len(p0_xs), 2)}"
            )
            break

    # 2. U4 GY-SHT40 unshrouded 1x4P 2.54 mm 90-deg bent pin header (top->bottom: SDA/SCL/GND/VIN)
    place_fp(
        b,
        "PinHeader_1x04_P2.54mm_Horizontal_SHT40",
        "U4",
        "GY-SHT40",
        ox + 37.00,
        oy + 4.19,
        0,
        {"1": "I2C_SDA", "2": "I2C_SCL", "3": "GND", "4": "3V3"},
        net_map,
        ref_offset=(-2.8, -2.0),
    )

    # 3. J4 1x4P 2.54 mm PTH wire pads for 2x panel-mount PBS-33B momentary buttons
    place_fp(
        b,
        "PinHeader_1x04_P2.54mm_Buttons",
        "J4",
        "PBS-33B x2",
        ox + 0.0,
        oy - 22.5,
        0,
        {"1": "BTN_CAL", "2": "GND", "3": "GND", "4": "BTN_FCST"},
        net_map,
        ref_offset=(0.0, 2.2),
    )

    # 4. J2 AFC07-S24ECC-00 24P top-contact ZIF on F.Cu (DESPI-C02 V1.0 exact pin mapping!)
    #    Pad 1 (EPD_VCOM = P1.24) at TOP (-dy ~ -14.86), Pad 24 (NC = P1.1) at BOTTOM (-3.36)
    j2_fp = place_fp(
        b,
        "FPC-SMD_24P-P0.50_AFC07-S24ECC-00",
        "J2",
        "AFC07-S24ECC-00",
        ox + J2_DX,
        oy + J2_DY,
        -90,
        {
            "1": "EPD_VCOM",
            "2": "EPD_PREVGL",
            "3": "EPD_VSL",
            "4": "EPD_PREVGH",
            "5": "EPD_VSH",
            "6": "EPD_VPP",
            "7": "EPD_VDD",
            "8": "GND",
            "9": "3V3",
            "10": "3V3",
            "11": "EPD_MOSI",
            "12": "EPD_SCK",
            "13": "EPD_CS",
            "14": "EPD_DC",
            "15": "EPD_RST",
            "16": "EPD_BUSY",
            "17": "EPD_BS",
            "18": "NC",
            "19": "NC",
            "20": "EPD_VGH_CAP",
            "21": "EPD_VGL_CAP",
            "22": "EPD_RESE",
            "23": "EPD_GDR",
            "24": "NC",
            "25": "GND",
            "26": "GND",
        },
        net_map,
        lcsc="C11092",
        ref_offset=(0, 10.2),
        back=False,
    )
    for rot_try in (-90, 90, 0, 180):
        j2_fp.SetOrientationDegrees(rot_try)
        tp = {
            p.GetNumber(): (
                pcbnew.ToMM(p.GetPosition().x) - ox,
                pcbnew.ToMM(p.GetPosition().y) - oy,
            )
            for p in j2_fp.Pads()
        }
        if tp["1"][1] < tp["24"][1] and tp["1"][0] > tp["25"][0]:
            print(
                f"J2 F.Cu oriented rot={rot_try}: p1={tuple(round(v, 2) for v in tp['1'])}, p24={tuple(round(v, 2) for v in tp['24'])}, p25={tuple(round(v, 2) for v in tp['25'])}"
            )
            break
    else:
        raise RuntimeError(f"Failed orienting J2: {tp['1']}, {tp['24']}, {tp['25']}")

    # 5. U1 ESP32-C3 SuperMini (castellated SMD, ceramic antenna toward -dy top edge!)
    place_fp(
        b,
        "ESP32-C3-SuperMini_2x8P_SMD",
        "U1",
        "ESP32-C3 SuperMini",
        ox + 3.0,
        oy - 1.5,
        180,
        {
            "1": "EPD_MOSI",
            "2": "EPD_DC",
            "3": "EPD_RST",
            "4": "NC",
            "5": "NC",
            "6": "EPD_BUSY",
            "7": "I2C_SDA",
            "8": "I2C_SCL",
            "9": "BTN_CAL",
            "10": "BTN_FCST",
            "11": "EPD_CS",
            "12": "VBAT_ADC",
            "13": "EPD_SCK",
            "14": "3V3",
            "15": "GND",
            "16": "VSYS",
        },
        net_map,
        ref_offset=(0, 12.6),
    )
    add_zone_keepout(b, ox - 0.5, oy - 13.0, ox + 6.5, oy - 8.0)

    # 6. TP4056 charger block
    place_fp(
        b,
        "R0805",
        "R1",
        "5.1k",
        ox + 28.5,
        oy - 19.5,
        0,
        {"1": "CC1", "2": "GND"},
        net_map,
        lcsc="C27834",
        ref_offset=(0, -1.6),
    )
    place_fp(
        b,
        "R0805",
        "R2",
        "5.1k",
        ox + 28.5,
        oy - 16.0,
        0,
        {"1": "CC2", "2": "GND"},
        net_map,
        lcsc="C27834",
        ref_offset=(0, -1.6),
    )
    place_fp(
        b,
        "C0805",
        "C1",
        "10uF 25V",
        ox + 28.5,
        oy - 12.5,
        0,
        {"1": "VBUS", "2": "GND"},
        net_map,
        lcsc="C15850",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP",
        "U2",
        "TP4056",
        ox + 22.5,
        oy - 14.5,
        0,
        {
            "4": "VBUS",
            "8": "VBUS",
            "1": "NTC_TEMP",
            "2": "PROG",
            "3": "GND",
            "9": "GND",
            "5": "VBAT",
            "7": "CHRG_N",
            "6": "STDBY_N",
        },
        net_map,
        lcsc="C382139",
        ref_offset=(0, -4.1),
    )
    add_via(b, ox + 22.5, oy - 14.5, "GND", net_map, size=1.4, drill=0.7)
    place_fp(
        b,
        "R0805",
        "R3",
        "2.4k",
        ox + 27.0,
        oy - 6.5,
        0,
        {"1": "PROG", "2": "GND"},
        net_map,
        lcsc="C17526",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "R0805",
        "R11",
        "5.1k",
        ox + 22.5,
        oy - 6.5,
        0,
        {"1": "VBUS", "2": "NTC_TEMP"},
        net_map,
        lcsc="C27834",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "R0805",
        "RT1",
        "10k B3950",
        ox + 18.0,
        oy - 6.5,
        0,
        {"1": "NTC_TEMP", "2": "GND"},
        net_map,
        lcsc="C2892549",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "R0805",
        "R12",
        "51k",
        ox + 18.0,
        oy - 3.0,
        0,
        {"1": "NTC_TEMP", "2": "GND"},
        net_map,
        lcsc="C17737",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "LED0805-RD",
        "LED1",
        "RED",
        ox + 27.0,
        oy - 23.0,
        0,
        {"1": "VBUS", "2": "CHRG_A"},
        net_map,
        lcsc="C84256",
        ref_offset=(0, -1.6),
    )
    place_fp(
        b,
        "R0805",
        "R4",
        "1k",
        ox + 22.5,
        oy - 23.0,
        0,
        {"1": "CHRG_A", "2": "CHRG_N"},
        net_map,
        lcsc="C17513",
        ref_offset=(0, -1.6),
    )
    place_fp(
        b,
        "LED0805-R-RD",
        "LED2",
        "GREEN",
        ox + 18.0,
        oy - 23.0,
        0,
        {"1": "VBUS", "2": "STDBY_A"},
        net_map,
        lcsc="C2297",
        ref_offset=(0, -1.6),
    )
    place_fp(
        b,
        "R0805",
        "R5",
        "1k",
        ox + 18.0,
        oy - 19.5,
        0,
        {"1": "STDBY_A", "2": "STDBY_N"},
        net_map,
        lcsc="C17513",
        ref_offset=(0, -1.6),
    )

    # 7. Battery JST-PH J3 + AO3401A + LM66100 + B5819W + VBAT ADC (lower-right/center)
    j3_fp = place_fp(
        b,
        "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN",
        "J3",
        "S2B-PH-SM4-TB",
        ox + 25.5,
        oy + 16.5,
        90,
        {"1": "B_POS", "2": "GND", "3": "GND", "4": "GND"},
        net_map,
        lcsc="C295747",
        ref_offset=(0, 5.2),
    )
    for rot_try in (90, -90, 0, 180):
        j3_fp.SetOrientationDegrees(rot_try)
        tp = {
            p.GetNumber(): (
                pcbnew.ToMM(p.GetPosition().x) - ox,
                pcbnew.ToMM(p.GetPosition().y) - oy,
            )
            for p in j3_fp.Pads()
        }
        if (
            tp["1"][0] < tp["3"][0]
        ):  # pads on -dx, mouth opens +dx toward -X_enc battery wire channel
            print(
                f"J3 oriented rot={rot_try}: p1={tuple(round(v, 2) for v in tp['1'])}, p2={tuple(round(v, 2) for v in tp['2'])}, p3={tuple(round(v, 2) for v in tp['3'])}"
            )
            break

    place_fp(
        b,
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        "Q2",
        "AO3401A",
        ox + 22.0,
        oy + 9.5,
        0,
        {"1": "GND", "2": "VBAT", "3": "B_POS"},
        net_map,
        lcsc="C15127",
        ref_offset=(0, -2.2),
    )
    u3_fp = place_fp(
        b,
        "SOT-363_SC-70-6",
        "U3",
        "LM66100DCKR",
        ox + 22.0,
        oy + 4.5,
        0,
        {"1": "VBAT", "3": "VSYS", "2": "GND", "6": "VSYS", "5": "NC", "4": "NC"},
        net_map,
        lcsc="C2869734",
        ref_offset=(0, -2.1),
    )
    for pad in u3_fp.Pads():
        if pad.GetNumber() == "2":
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    place_fp(
        b,
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        "D4",
        "B5819W",
        ox + 16.0,
        oy + 4.5,
        0,
        {"2": "VBUS", "1": "VSYS"},
        net_map,
        lcsc="C8598",
        ref_offset=(0, -1.6),
    )
    place_fp(
        b,
        "C0805",
        "C2",
        "10uF 25V",
        ox + 16.0,
        oy + 9.0,
        0,
        {"1": "VBAT", "2": "GND"},
        net_map,
        lcsc="C15850",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "C0805",
        "C3",
        "10uF 25V",
        ox + 16.0,
        oy + 13.0,
        0,
        {"1": "VSYS", "2": "GND"},
        net_map,
        lcsc="C15850",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "R0805",
        "R13",
        "470k",
        ox + 16.0,
        oy + 17.5,
        0,
        {"1": "VBAT", "2": "VBAT_ADC"},
        net_map,
        lcsc="C17709",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "R0805",
        "R14",
        "470k",
        ox + 16.0,
        oy + 21.0,
        0,
        {"1": "VBAT_ADC", "2": "GND"},
        net_map,
        lcsc="C17709",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "C0805",
        "C6",
        "100nF 50V",
        ox + 22.0,
        oy + 24.0,
        0,
        {"1": "VBAT_ADC", "2": "GND"},
        net_map,
        lcsc="C49678",
        ref_offset=(0, 1.6),
    )

    # 8. Pull-ups & button debounce (relocated clear of U1 downward-facing USB-C flashing lane!)
    place_fp(
        b,
        "R0805",
        "R8",
        "10k",
        ox - 10.5,
        oy + 3.5,
        0,
        {"1": "3V3", "2": "EPD_CS"},
        net_map,
        lcsc="C17414",
        ref_offset=(0, -1.55),
    )
    place_fp(
        b,
        "R0805",
        "R6",
        "100k",
        ox + 10.0,
        oy - 23.0,
        0,
        {"1": "3V3", "2": "BTN_CAL"},
        net_map,
        lcsc="C149504",
        ref_offset=(0, -1.55),
    )
    place_fp(
        b,
        "C0805",
        "C4",
        "100nF 50V",
        ox + 10.0,
        oy - 19.5,
        0,
        {"1": "BTN_CAL", "2": "GND"},
        net_map,
        lcsc="C49678",
        ref_offset=(0, 1.55),
    )
    place_fp(
        b,
        "R0805",
        "R7",
        "100k",
        ox - 10.5,
        oy - 23.0,
        0,
        {"1": "3V3", "2": "BTN_FCST"},
        net_map,
        lcsc="C149504",
        ref_offset=(0, -1.55),
    )
    place_fp(
        b,
        "C0805",
        "C5",
        "100nF 50V",
        ox - 10.5,
        oy - 19.5,
        0,
        {"1": "BTN_FCST", "2": "GND"},
        net_map,
        lcsc="C49678",
        ref_offset=(0, 1.55),
    )

    # 9. SSD1680 Boost & Charge-Pump right next to J2 (DESPI-C02_SCH V1.0.pdf exact!)
    place_fp(
        b,
        "IND-SMD_L4.9-W4.9_CDRH4D28C",
        "L1",
        "10uH 1A",
        ox - 12.5,
        oy + 16.5,
        0,
        {"1": "3V3", "2": "EPD_SW"},
        net_map,
        lcsc="C350665",
        ref_offset=(0, -3.5),
    )
    place_fp(
        b,
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        "Q1",
        "AO3400A",
        ox - 19.5,
        oy + 16.5,
        0,
        {"1": "EPD_GDR", "3": "EPD_SW", "2": "EPD_RESE"},
        net_map,
        lcsc="C20917",
        ref_offset=(0, -2.2),
    )
    place_fp(
        b,
        "R0805",
        "R15",
        "3R",
        ox - 25.0,
        oy + 16.5,
        0,
        {"1": "EPD_RESE", "2": "GND"},
        net_map,
        lcsc="C17660",
        ref_offset=(0, -1.55),
    )
    place_fp(
        b,
        "R0805",
        "R16",
        "10k",
        ox - 25.0,
        oy + 12.5,
        0,
        {"1": "EPD_GDR", "2": "GND"},
        net_map,
        lcsc="C17414",
        ref_offset=(0, -1.55),
    )
    place_fp(
        b,
        "R0805",
        "R17",
        "3R",
        ox - 10.5,
        oy - 3.5,
        0,
        {"1": "EPD_BS", "2": "GND"},
        net_map,
        lcsc="C17660",
        ref_offset=(0, -1.55),
    )
    place_fp(
        b,
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        "D1",
        "B5819W",
        ox - 11.5,
        oy + 22.5,
        0,
        {"2": "EPD_SW", "1": "EPD_PREVGH"},
        net_map,
        lcsc="C8598",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        "D2",
        "B5819W",
        ox - 17.5,
        oy + 22.5,
        0,
        {"2": "EPD_CP", "1": "GND"},
        net_map,
        lcsc="C8598",
        ref_offset=(0, 1.6),
    )
    place_fp(
        b,
        "SOD-123_L2.7-W1.6-LS3.7-RD-1",
        "D3",
        "B5819W",
        ox - 23.5,
        oy + 22.5,
        0,
        {"2": "EPD_PREVGL", "1": "EPD_CP"},
        net_map,
        lcsc="C8598",
        ref_offset=(0, 1.6),
    )

    cap_placements = [
        ("C8", "1uF 50V", "C28323", "EPD_VCOM", "GND", -17.0, -14.0),
        ("C9", "4.7uF 25V", "C1779", "EPD_PREVGL", "GND", -17.0, -10.5),
        ("C10", "4.7uF 25V", "C1779", "EPD_VSL", "GND", -17.0, -7.0),
        ("C11", "4.7uF 25V", "C1779", "EPD_PREVGH", "GND", -17.0, -3.5),
        ("C12", "4.7uF 25V", "C1779", "EPD_VSH", "GND", -17.0, 0.0),
        ("C17", "4.7uF 25V", "C1779", "EPD_VGL_CAP", "GND", -17.0, 3.5),
        ("C15", "4.7uF 25V", "C1779", "EPD_VGH_CAP", "GND", -17.0, 7.0),
        ("C13", "1uF 50V", "C28323", "EPD_VPP", "GND", -10.5, -14.0),
        ("C14", "1uF 50V", "C28323", "EPD_VDD", "GND", -10.5, -10.5),
        ("C19", "1uF 50V", "C28323", "3V3", "GND", -10.5, -7.0),
        ("C16", "4.7uF 25V", "C1779", "EPD_SW", "EPD_CP", -10.5, 0.0),
        ("C18", "4.7uF 25V", "C1779", "3V3", "GND", -10.5, 7.0),
    ]
    for ref, val, lcsc, n1, n2, cx, cy in cap_placements:
        place_fp(
            b,
            "C0805",
            ref,
            val,
            ox + cx,
            oy + cy,
            0,
            {"1": n1, "2": n2},
            net_map,
            lcsc=lcsc,
            ref_offset=(0, -1.55),
        )

    # Clear F.SilkS markings (strictly >=0.80 mm height, away from pads and edges)
    add_silk_text(
        b, "hygrothermograph-calendar v8.1", ox - 8.5, oy + 26.2, 0.85, pcbnew.F_SilkS
    )
    add_silk_text(b, "BAT + / -", ox + 28.5, oy + 22.8, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "GY-SHT40 BENT 90", ox + 31.0, oy + 1.5, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "USB-C 5V", ox + 27.5, oy - 26.2, 0.80, pcbnew.F_SilkS)
    add_silk_text(b, "J2 TOP", ox - 24.4, oy + 4.0, 0.80, pcbnew.F_SilkS)

    # GND Copper Pours (F.Cu + B.Cu)
    add_gnd_zone(
        b, net_map, ox - 32.5, oy - hy + 0.5, ox + 41.7, oy + hy - 0.5, pcbnew.F_Cu
    )
    add_gnd_zone(
        b, net_map, ox - 32.5, oy - hy + 0.5, ox + 41.7, oy + hy - 0.5, pcbnew.B_Cu
    )

    # Solid connection + explicit fanout GND stitching via on J2.8 (J2.17 is now EPD_BS!)
    for pad in j2_fp.Pads():
        if pad.GetNetname() == "GND" and pad.GetNumber() == "8":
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

    # Prevent Freerouting from placing vias on SMD pads (no resin-filled via-in-pad on JLCPCB free tier).
    # Specctra DSN uses um with negated Y: (x_um, -y_um). via_keepout blocks only vias, never tracks/pads.
    vk_lines: list[str] = []
    for fp in b.GetFootprints():
        ref = str(fp.GetReference())
        for p in fp.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if ref == "U2" and p.GetNumber() == "9":
                continue
            bb = p.GetBoundingBox()
            x0 = round(pcbnew.ToMM(bb.GetLeft()) * 1000)
            x1 = round(pcbnew.ToMM(bb.GetRight()) * 1000)
            y0 = round(-pcbnew.ToMM(bb.GetTop()) * 1000)
            y1 = round(-pcbnew.ToMM(bb.GetBottom()) * 1000)
            vk_lines.append(
                f'    (via_keepout "" (polygon F.Cu 0  {x0} {y0}  {x1} {y0}  {x1} {y1}  {x0} {y1}  {x0} {y0}))'
            )
    dsn_txt = dsn_path.read_text(encoding="utf-8")
    dsn_txt_new, n_ins = re.subn(
        r"(\n\s*\(via\s+\")",
        "\n" + "\n".join(vk_lines) + r"\1",
        dsn_txt,
        count=1,
    )
    assert n_ins == 1, (
        "Failed to inject via_keepout polygons into Specctra DSN (structure) block"
    )
    dsn_path.write_text(dsn_txt_new, encoding="utf-8")

    jar = ensure_freerouting_jar()
    java_exe = find_pixi_java()
    print(
        f"Running Freerouting 45-deg router: {java_exe} -jar {jar.name} -de {dsn_path.name} -do {ses_path.name} -mp 25"
    )
    r = subprocess.run(
        [
            java_exe,
            "-jar",
            str(jar),
            "-de",
            str(dsn_path),
            "-do",
            str(ses_path),
            "-mp",
            "25",
            "-l",
            "en",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=180,
    )
    if r.returncode != 0 or not ses_path.exists():
        print("FREEROUTING STDOUT:\n", r.stdout[-2000:])
        print("FREEROUTING STDERR:\n", r.stderr[-2000:])
        raise RuntimeError(f"Freerouting failed with rc={r.returncode}")
    print("Freerouting completed OK! Importing SES...")

    b_routed = pcbnew.LoadBoard(str(pcb_path))
    assert pcbnew.ImportSpecctraSES(b_routed, str(ses_path)), (
        "ImportSpecctraSES failed!"
    )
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
            d1 = math.hypot(
                pcbnew.ToMM(vp.x - s.GetStart().x), pcbnew.ToMM(vp.y - s.GetStart().y)
            )
            d2 = math.hypot(
                pcbnew.ToMM(vp.x - s.GetEnd().x), pcbnew.ToMM(vp.y - s.GetEnd().y)
            )
            if d1 < 0.05 or d2 < 0.05:
                layers_hit.add(s.GetLayer())
        for p in all_pads:
            if p.GetNetname() != tnet:
                continue
            dp = math.hypot(
                pcbnew.ToMM(vp.x - p.GetPosition().x),
                pcbnew.ToMM(vp.y - p.GetPosition().y),
            )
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
    for vx, vy in (
        (ox + 33.5, oy - 6.0),
        (ox + 33.5, oy + 19.0),
        (ox - 20.0, oy + 25.8),
        (ox - 3.0, oy + 25.5),
        (ox + 26.0, oy - 10.5),
        (ox + 12.0, oy + 25.5),
        (ox - 30.5, oy - 19.5),
    ):
        v = pcbnew.PCB_VIA(b_routed)
        v.SetPosition(v2(vx, vy))
        v.SetWidth(mm(0.60))
        v.SetDrill(mm(0.30))
        v.SetNet(net_gnd)
        b_routed.Add(v)

    filler = pcbnew.ZONE_FILLER(b_routed)
    filler.Fill(b_routed.Zones())

    # Auto-stitch every remaining unstitched F.Cu GND copper island to B.Cu
    def seg_dist_mm(
        px: float, py: float, x1: float, y1: float, x2: float, y2: float
    ) -> float:
        dx, dy = x2 - x1, y2 - y1
        if dx == 0 and dy == 0:
            return math.hypot(px - x1, py - y1)
        tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

    segs_all = [
        (
            s.GetNetname(),
            pcbnew.ToMM(s.GetStart().x),
            pcbnew.ToMM(s.GetStart().y),
            pcbnew.ToMM(s.GetEnd().x),
            pcbnew.ToMM(s.GetEnd().y),
            pcbnew.ToMM(s.GetWidth()),
        )
        for s in b_routed.GetTracks()
        if not isinstance(s, pcbnew.PCB_VIA)
    ]
    pads_all = []
    for fp in b_routed.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            pads_all.append(
                (
                    p.GetNetname(),
                    pcbnew.ToMM(bb.GetLeft()),
                    pcbnew.ToMM(bb.GetTop()),
                    pcbnew.ToMM(bb.GetRight()),
                    pcbnew.ToMM(bb.GetBottom()),
                )
            )
    vias_all = [
        (v.GetNetname(), pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y))
        for v in b_routed.GetTracks()
        if isinstance(v, pcbnew.PCB_VIA)
    ]
    tie_pts = [
        (v.GetPosition().x, v.GetPosition().y)
        for v in b_routed.GetTracks()
        if isinstance(v, pcbnew.PCB_VIA) and v.GetNetname() == "GND"
    ]
    for fp in b_routed.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                tie_pts.append((p.GetPosition().x, p.GetPosition().y))

    bcu_polys = [
        z.GetFilledPolysList(pcbnew.B_Cu)
        for z in b_routed.Zones()
        if z.GetNetname() == "GND" and z.GetLayer() == pcbnew.B_Cu
    ]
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
            step = 0.25
            yy = y0 + 0.30
            while yy <= y1 - 0.30 and not placed:
                xx = x0 + 0.30
                while xx <= x1 - 0.30 and not placed:
                    pt_i = pcbnew.VECTOR2I(mm(xx), mm(yy))
                    if poly.PointInside(pt_i) and any(
                        bp.Outline(j).PointInside(pt_i)
                        for bp in bcu_polys
                        for j in range(bp.OutlineCount())
                    ):
                        ok = True
                        for nn, sx1, sy1, sx2, sy2, sw in segs_all:
                            if (
                                nn != "GND"
                                and seg_dist_mm(xx, yy, sx1, sy1, sx2, sy2)
                                < 0.30 + sw * 0.5 + 0.20
                            ):
                                ok = False
                                break
                        if ok:
                            for nn, px0, py0, px1, py1 in pads_all:
                                ddx = max(px0 - xx, 0.0, xx - px1)
                                ddy = max(py0 - yy, 0.0, yy - py1)
                                if math.hypot(ddx, ddy) < 0.30 + 0.20:
                                    ok = False
                                    break
                        if ok:
                            for nn, vx1, vy1 in vias_all:
                                if math.hypot(xx - vx1, yy - vy1) < 0.90:
                                    ok = False
                                    break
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
    print("Saved v8.1 Freerouting-routed PCB and schematic.")


def main() -> None:
    setup_project_files()
    (EDA_DIR / f"{LIB_NAME}.kicad_sym").write_text(
        build_sym_text(prefix=""), encoding="utf-8"
    )
    build_main_schematic()
    build_pcb()


if __name__ == "__main__":
    main()
