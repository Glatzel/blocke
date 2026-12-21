"""Parametric 1:1 UPRIGHT RECTANGULAR UNIBODY enclosure builder & zero-collision verifier
for hygrothermograph-calendar v6.1 (MARGIN-RICH ENCLOSURE-FIRST iteration with placeholder PCB).

Satisfies all locked v6.1 user requirements:
  1. Pure rectangular side profile (98.0 x 62.0 x 31.0 mm, upright on Z=0, NO tilt/trapezoid).
  2. Equal 3-side slim bezel: viewing window 59.0 x 39.8 mm at (X=-8.40, Z=31.00)
     -> Left = Top = Bottom = 11.10 mm exact, Right control bar = 27.90 mm.
  3. 0.30 mm T-9000 perimeter adhesive bond line between FrontShell lip and 0.33 mm tempered glass.
  4. Relaxed curved 180-deg dog-leg FPC (Good Display news/69.html + easy plug-in slack):
     - 3.0 mm EVA stack (2x 1.5 mm stocked EVA) raises F.Cu to Y=8.20 mm.
     - 3.10 mm straight COG buffer (1.03 mm air gap to front inner wall!) + R_mid=3.125 mm
       smooth semicircle U-bend + 11.0825 mm return tail (total developed path = 24.00 mm).
     - J2 top-contact ZIF placed closer to glass right edge (mouth at X=+26.1 mm) for easy insertion.
  5. Two front horizontal bar buttons ABOVE and BELOW the FPC (TS-1187A on B.Cu, axial press!):
     - SW1 at (+38.00, 50.50) and SW2 at (+38.00, 11.50), 10.0 x 4.4 mm bars with 0.40 mm FDM gap.
  6. 124065 (4000 mAh) PROTECTED LiPo pouch + 5-way PCM/Kapton fold + dedicated wire-exit channel
     (75.0 x 42.4 x 14.7 mm clear bay + 1.0 mm compressible EVA = 15.7 mm total depth):
     - 65.0 x 40.0 x 12.0 mm cell + 4.5 x 6.5 x 38.0 mm PCM/Kapton strip + 4.0 mm dedicated
       open wire-exit & bend-radius channel in front of the baffle wall.
     - Separated from F.Cu by 1.0 mm EVA pad and from GY-SHT40 by monolithic L-shaped baffle on RearCover.
     RECORDED PCB IMPACT (for upcoming eda/build_eda.py & docs/bom.md update AFTER enclosure approval):
       - Because the 124065 pouch integrates 5-way hardware protection (overcharge / overdischarge /
         overcurrent / short-circuit / overvoltage), REMOVE redundant onboard DW01A (C351410),
         FS8205A (C2830320), and their passives.
       - KEEP TP4056 (low charge current ~400-500 mA to minimize heating) + NTC 10k + LM66100
         ideal diode + AO3401A power-path switch + J3 (S2B-PH-SM4-TB) with explicit "+ / -"
         silkscreen polarity marking (verify Taobao/PDD plug pinout before connecting).
       - Add a 3-sided U-shaped thermal relief milled slot around GY-SHT40 on the PCB and keep
         TP4056/ESP32-C3 on the far right/middle (> 25 mm from GY-SHT40).
  7. ZERO floating/overhanging pillars (0 deg overhang):
     - 4x FULL-LENGTH rear-cover corner pillars (Y=1.80..27.90, merged into side + floor/roof walls).
     - 4x FULL-LENGTH PCB standoff pillars (Y=1.80..6.58, merged to inner front wall).
  8. 100% unobstructed straight -Y screwdriver access for all 4x M2x6 PCB screws and 4x M2x8 rear screws.

Prints 3 watertight parts (all closed=true, shells=1, open_bodies_skipped=0):
  1. front_shell.json  (upright rectangular unibody, 98.0 x 62.0 x 31.0 mm)
  2. rear_cover.json   (flush 3.00 mm rear panel + SHT40 L-baffle + battery retention ledges)
  3. button_caps.json  (2 flanged front horizontal bar keycaps above & below FPC)
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import tempfile

ENC_DIR = Path(__file__).resolve().parent
PROJ_DIR = ENC_DIR.parent
MODEL_DIR = PROJ_DIR.parent / "model"
ENC_OUT = ENC_DIR / "output"

# Frozen v6.1 margin-rich upright rectangular unibody parameters (mm)
# Coordinate system: X = width [-49, +49], Y = depth [0 front .. 31 rear], Z = height [0 bottom .. 62 top]
OUTER_W = 98.0
OUTER_H = 62.0
OUTER_D = 31.0
WALL = 2.40
FRONT_LIP = 2.00

# Y stackup (front -> rear) with extra T-9000, FPC air gap & swelling margin
Y_T9000_0 = 2.00
Y_T9000_1 = 2.30
Y_GLASS_0 = 2.30
Y_GLASS_1 = 2.63
Y_EPD_ACTIVE_0 = 2.65       # 0.02 mm gap from tempered glass (prevents SMLib coplanar unchecked pair)
Y_EPD_FPL_0 = 2.67
Y_EPD_GLASS_0 = 3.17        # FPC root midline Y=3.10 (Y in [3.03, 3.17]) -> 1.03 mm clear of front wall!
Y_EPD_BACK = 3.67
Y_EVA_0 = 3.69              # 0.02 mm gap from GlassSubstrate back
Y_EVA_1 = 6.58              # 2.89 mm (2x 1.5 mm stocked EVA sheets)
Y_BCU = 6.60                # Mirror-flat B.Cu facing front (0.02 mm clear of EVA)
Y_FCU = 8.20                # F.Cu facing open back (PCB thickness = 1.60 mm)
Y_FCU_COMP_MAX = 12.20      # 4.00 mm SMD component zone
Y_BAT_EVA_0 = 12.22         # 0.02 mm clear of SMD envelope
Y_BAT_EVA_1 = 13.18         # 0.96 mm (1.0 mm EVA insulating/thermal pad)
Y_LAP_SHELF = 27.90         # RearCover lap shelf (3.10 mm deep from OUTER_D=31.00)

# FPC 180-deg relaxed curved dog-leg parameters (exact match to 3814156599GDEY027T91--CAD.pdf)
FPC_T = 0.14
FPC_STIFF_T = 0.16
FPC_CONT_T = 0.02
FPC_R_MID = 3.125           # >1.5x Good Display news/69.html minimum (R >= 2.0 mm)
FPC_STRAIGHT_IN = 3.10      # Generous straight COG stress-relief buffer past glass edge
FPC_Y_ENTRY = 3.10          # FPC midline leaving panel (1.03 mm clear of front inner wall Y=2.00!)
FPC_TOTAL_LEN = 24.00       # Glass edge (Y_port=-35.21) to tongue tip (Y_port=-59.21)
FPC_BEND_LEN = math.pi * FPC_R_MID                            # 9.8175 mm
FPC_TAIL_LEN = FPC_TOTAL_LEN - FPC_STRAIGHT_IN - FPC_BEND_LEN  # 11.0825 mm
FPC_Y_RET = FPC_Y_ENTRY + 2.0 * FPC_R_MID                     # 9.35 mm (1.15 mm above F.Cu=8.20)

WIN_CX = -8.40              # Left = (-8.40-29.50)-(-49.0) = 11.10 mm! Right bar = 27.90 mm!
WIN_CZ = 31.00              # Top = Bottom = 31.00 - 19.90 = 11.10 mm!

P = {
    "outer_w": OUTER_W,
    "outer_h": OUTER_H,
    "outer_d": OUTER_D,
    "wall": WALL,
    "front_lip": FRONT_LIP,
    # 3-side equal slim bezel: Left = Top = Bottom = 11.10 mm
    "win_w": 59.0,
    "win_h": 39.8,
    "win_cx": WIN_CX,
    "win_cz": WIN_CZ,
    # GDEY027T91 active area shifted -2.745 mm in X relative to panel center
    "panel_cx": WIN_CX + 2.745,   # -5.655 -> glass X in [-40.865, +29.555], Z in [8.10, 53.90]
    "panel_cz": WIN_CZ,
    "glass_cx": WIN_CX + 0.745,   # -7.655 -> 66.0 x 45.0 tempered glass
    "glass_cz": WIN_CZ,
    # Placeholder PCB (87.6 x 56.2 x 1.60 mm, corner reliefs + open-right C-shaped FPC notch)
    "pcb_w": 87.6,
    "pcb_h": 56.2,
    "pcb_t": 1.60,
    "pcb_cz": 31.00,
    "pcb_notch_x0": 29.00,
    "pcb_notch_z0": 21.50,
    "pcb_notch_z1": 47.20,
    # 4x M2x6 PCB mounting holes (strictly outside glass Z in [8.10, 53.90] -> 0.65 mm boss gap!)
    "pcb_xz": [(-35.50, 5.20), (-35.50, 56.80), (34.50, 5.20), (34.50, 56.80)],
    "pcb_boss_r": 2.25,
    # 4x FULL-LENGTH rear-cover corner pillars (Y=1.80..27.90, merged into side + floor/roof walls)
    "rc_thick": 3.00,
    "rc_lap": 3.10,
    "rc_rim": 1.40,
    "rc_xz": [(-44.50, 4.60), (-44.50, 57.40), (44.50, 4.60), (44.50, 57.40)],
    "rc_boss_r": 2.90,
    # Front horizontal bar buttons ABOVE and BELOW the FPC (TS-1187A on B.Cu!)
    "btn_x": 38.00,
    "btn_zs": (50.50, 11.50),
    # Left-wall USB-C J1 (shifted to Y=10.20 so zero green PCB edge shows inside!) & GY-SHT40 vents
    "usbc_z": 47.00,
    "usbc_y": 10.20,
    "sht_y": 10.00,
    "sht_zs": (18.50, 21.50, 24.50, 27.50),
    # 124065 (4000 mAh) protected LiPo pouch (65x40x12) + 4.5x6.5x38.0 PCM/Kapton + 4.0 mm wire-exit channel
    "bat_eva_cx": 10.35,
    "bat_eva_cz": 31.00,
    "bat_x0": -19.90,
    "bat_x1": 45.10,
    "bat_z0": 11.00,
    "bat_z1": 51.00,
    "bat_y0": 13.50,
    "bat_y1": 25.50,
}


def cmd(name: str, params: dict) -> dict:
    return {"command": name, "params": params}


def rounded_rect_pts(cx: float, cy: float, w: float, h: float, r: float, segs: int = 8) -> list[list[float]]:
    hx, hy = w / 2.0, h / 2.0
    r = min(r, hx - 0.01, hy - 0.01)
    corners = [
        (cx + hx - r, cy - hy + r, -90.0, 0.0),
        (cx + hx - r, cy + hy - r, 0.0, 90.0),
        (cx - hx + r, cy + hy - r, 90.0, 180.0),
        (cx - hx + r, cy - hy + r, 180.0, 270.0),
    ]
    pts: list[list[float]] = []
    for ox, oy, a0, a1 in corners:
        for k in range(segs + 1):
            a = math.radians(a0 + (a1 - a0) * k / segs)
            pts.append([round(ox + r * math.cos(a), 4), round(oy + r * math.sin(a), 4)])
    return pts


def add_cyl(
    cmds: list[dict], name: str, bx: float, by: float, bz: float, r: float, h: float, axis: list[float],
    op: str = "new_body", targets: list[str] | None = None,
) -> None:
    cp: dict = {
        "radius": round(r, 3), "height": round(h, 3),
        "base": [round(bx, 3), round(by, 3), round(bz, 3)],
        "axis": axis, "operation": op, "name": name,
    }
    if op == "new_body":
        cp["body_name"] = name
    if targets:
        cp["targets"] = targets
    cmds.append(cmd("solid.cylinder", cp))


def add_extrude_xz(
    cmds: list[dict], name: str, y_origin: float, distance: float, pts_xz: list[list[float]],
    direction: str = "positive", op: str = "new_body", body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    """Sketch in XZ plane (sketch x=+X, sketch y=+Z).
    Note: x_dir x y_dir = (1,0,0) x (0,0,1) = (0,-1,0), so direction='negative' extrudes along +Y!
    """
    sk_name = f"{name}_Sk"
    plane = {"origin": [0.0, round(y_origin, 4), 0.0], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}
    cmds.append(cmd("sketch.create", {"plane": plane, "name": sk_name}))
    cmds.append(cmd("sketch.line", {"points": pts_xz, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    ep: dict = {"sketch": sk_name, "distance": round(distance, 4), "direction": direction, "operation": op, "name": name}
    if op == "new_body" and body_name:
        ep["body_name"] = body_name
    if targets:
        ep["targets"] = targets
    cmds.append(cmd("solid.extrude", ep))


def add_extrude_xy(
    cmds: list[dict], name: str, z_origin: float, distance: float, pts_xy: list[list[float]],
    direction: str = "positive", op: str = "new_body", body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    """Sketch in XY plane (sketch x=+X, sketch y=+Y). direction='positive' extrudes along +Z."""
    sk_name = f"{name}_Sk"
    plane = {"origin": [0.0, 0.0, round(z_origin, 4)], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 1.0, 0.0]}
    cmds.append(cmd("sketch.create", {"plane": plane, "name": sk_name}))
    cmds.append(cmd("sketch.line", {"points": pts_xy, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    ep: dict = {"sketch": sk_name, "distance": round(distance, 4), "direction": direction, "operation": op, "name": name}
    if op == "new_body" and body_name:
        ep["body_name"] = body_name
    if targets:
        ep["targets"] = targets
    cmds.append(cmd("solid.extrude", ep))


def add_extrude_yz(
    cmds: list[dict], name: str, x_origin: float, distance: float, pts_yz: list[list[float]],
    direction: str = "positive", op: str = "new_body", body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    """Sketch in YZ plane (sketch x=+Y, sketch y=+Z). direction='positive' extrudes along +X."""
    sk_name = f"{name}_Sk"
    plane = {"origin": [round(x_origin, 4), 0.0, 0.0], "x_dir": [0.0, 1.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}
    cmds.append(cmd("sketch.create", {"plane": plane, "name": sk_name}))
    cmds.append(cmd("sketch.line", {"points": pts_yz, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    ep: dict = {"sketch": sk_name, "distance": round(distance, 4), "direction": direction, "operation": op, "name": name}
    if op == "new_body" and body_name:
        ep["body_name"] = body_name
    if targets:
        ep["targets"] = targets
    cmds.append(cmd("solid.extrude", ep))


def build_front_shell_cmds() -> list[dict]:
    """Upright rectangular unibody (94 x 61 x 30 mm): zero seam on front/top/bottom/left/right."""
    cmds: list[dict] = []
    ow, oh, od, wall = P["outer_w"], P["outer_h"], P["outer_d"], P["wall"]
    hx = ow / 2.0
    lap_y = Y_LAP_SHELF  # 26.90 mm

    # 1. Outer solid rectangular block: X in [-47, +47], Y in [0, 30], Z in [0, 61]
    cmds.append(cmd("solid.box", {
        "length": ow, "width": od, "height": oh,
        "center": [0.0, od / 2.0, oh / 2.0],
        "operation": "new_body", "body_name": "FrontShell",
    }))

    # Ergonomic R=2.5 mm fillets on the 4 depth-running outer corners
    cmds.append(cmd("solid.fillet", {
        "edges": [
            [-hx, od / 2.0, 0.0],
            [hx, od / 2.0, 0.0],
            [-hx, od / 2.0, oh],
            [hx, od / 2.0, oh],
        ],
        "radius": 2.5, "name": "OuterSideFillet",
    }))
    # Crisp 1.0 mm front chamfer and 0.8 mm rear chamfer (keeps 0.60 mm flat rim outside 1.40 mm rear lap!)
    cmds.append(cmd("solid.chamfer", {
        "edges": [
            [0.0, 0.0, 0.0],
            [0.0, 0.0, oh],
            [-hx, 0.0, oh / 2.0],
            [hx, 0.0, oh / 2.0],
        ],
        "distance": 1.0, "name": "FrontEdgeChamf",
    }))
    cmds.append(cmd("solid.chamfer", {
        "edges": [
            [0.0, od, 0.0],
            [0.0, od, oh],
            [-hx, od, oh / 2.0],
            [hx, od, oh / 2.0],
        ],
        "distance": 0.8, "name": "RearEdgeChamf",
    }))

    # 2. Hollow interior cavity from rear Y=31.0 forward to Y=FRONT_LIP (2.00 mm front bezel skin)
    cmds.append(cmd("solid.box", {
        "length": ow - 2.0 * wall,
        "width": (od + 1.0) - FRONT_LIP,
        "height": oh - 2.0 * wall,
        "center": [0.0, (FRONT_LIP + od + 1.0) / 2.0, oh / 2.0],
        "operation": "cut", "targets": ["FrontShell"], "name": "InnerCav",
    }))

    # 3. Rear lap-joint recess (Y in [26.90, 30.50], 1.40 mm rim) so RearCover sits flush on back
    lap_w = ow - 2.0 * P["rc_rim"]
    lap_h = oh - 2.0 * P["rc_rim"]
    add_extrude_xz(
        cmds, "RearLapCut", lap_y, P["rc_lap"] + 1.0,
        rounded_rect_pts(0.0, oh / 2.0, lap_w, lap_h, 2.8),
        direction="negative", op="cut", targets=["FrontShell"],
    )

    # 4. 4x FULL-LENGTH continuous rear-cover corner pillars (Y=1.80..26.90, 0 deg overhang!)
    # Sinks 0.20 mm into front skin, 0.80 mm into side walls, 0.80 mm into floor/roof -> single solid body!
    rc_len = lap_y - 1.80
    for i, (rx, rz) in enumerate(P["rc_xz"], 1):
        add_cyl(cmds, f"RearBoss_{i}", rx, 1.80, rz, P["rc_boss_r"], rc_len, [0, 1, 0], "join", ["FrontShell"])
        add_cyl(cmds, f"RearInsHole_{i}", rx, lap_y - 5.05, rz, 1.425, 5.15, [0, 1, 0], "cut", ["FrontShell"])

    # 5. 4x FULL-LENGTH continuous PCB standoff pillars (Y=1.80..6.58, 0 deg overhang!)
    # Blind Ø2.85 x 4.8 mm insert bores from Y=1.80..6.65 leave 1.80 mm solid front skin!
    st_len = (Y_BCU - 0.02) - 1.80
    for i, (px, pz) in enumerate(P["pcb_xz"], 1):
        add_cyl(cmds, f"PcbBoss_{i}", px, 1.80, pz, P["pcb_boss_r"], st_len, [0, 1, 0], "join", ["FrontShell"])
        add_cyl(cmds, f"PcbInsHole_{i}", px, 1.75, pz, 1.425, 4.90, [0, 1, 0], "cut", ["FrontShell"])

    # 6. Viewing window (59.0 x 39.8 mm, Left=Top=Bottom=10.60 mm exact!) + 0.8 mm chamfer
    add_extrude_xz(
        cmds, "ViewWin", -0.5, FRONT_LIP + 1.0,
        rounded_rect_pts(P["win_cx"], P["win_cz"], P["win_w"], P["win_h"], 1.5),
        direction="negative", op="cut", targets=["FrontShell"],
    )
    add_extrude_xz(
        cmds, "ViewWinChamf", -0.5, 1.3,
        rounded_rect_pts(P["win_cx"], P["win_cz"], P["win_w"] + 1.6, P["win_h"] + 1.6, 2.0),
        direction="negative", op="cut", targets=["FrontShell"],
    )

    # 7. Two front horizontal bar button cutouts above & below FPC (10.8 x 5.2 mm, R1.8 -> 0.40 mm FDM gap!)
    for i, bz in enumerate(P["btn_zs"], 1):
        add_extrude_xz(
            cmds, f"FrontBtnCut_{i}", -0.5, FRONT_LIP + 1.0,
            rounded_rect_pts(P["btn_x"], bz, 10.8, 5.2, 1.8),
            direction="negative", op="cut", targets=["FrontShell"],
        )

    # 8. Left-wall (-X=-49.0) upper USB-C opening aligned with J1 (Z=47.0, Y=10.20 -> zero green PCB edge!)
    add_extrude_yz(
        cmds, "UsbCInnerCut", -hx - 0.5, wall + 1.5,
        rounded_rect_pts(P["usbc_y"], P["usbc_z"], 4.0, 10.2, 1.2),
        direction="positive", op="cut", targets=["FrontShell"],
    )
    add_extrude_yz(
        cmds, "UsbCRecessCut", -hx - 0.5, 1.6 + 0.5,
        rounded_rect_pts(P["usbc_y"], P["usbc_z"], 7.2, 13.6, 1.6),
        direction="positive", op="cut", targets=["FrontShell"],
    )

    # 9. Left-wall (-X=-47.0) horizontal GY-SHT40 intake vents (Y in [7.1, 12.5], isolated sensor alcove!)
    sk_name = "Vents_Sk"
    cmds.append(cmd("sketch.create", {"plane": {"origin": [-hx - 0.5, 0.0, 0.0], "x_dir": [0.0, 1.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}, "name": sk_name}))
    for vz in P["sht_zs"]:
        cmds.append(cmd("sketch.line", {"points": rounded_rect_pts(P["sht_y"], vz, 5.4, 1.5, 0.70), "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.extrude", {"sketch": sk_name, "distance": wall + 1.5, "direction": "positive", "operation": "cut", "targets": ["FrontShell"], "name": "VentsCut"}))

    cmds.append(cmd("appearance.assign", {
        "bodies": ["FrontShell"], "color": "#F5F4F0",
        "pbr": {"metallic": 0.0, "roughness": 0.58, "dielectric_ior": 1.5},
    }))
    return cmds


def build_rear_cover_cmds() -> list[dict]:
    """Flush flat 3.00 mm rear panel + monolithic SHT40 thermal isolation baffle + 124065 retention ribs."""
    cmds: list[dict] = []
    rc_w = P["outer_w"] - 2.0 * P["rc_rim"] - 0.40   # 90.8 mm
    rc_h = P["outer_h"] - 2.0 * P["rc_rim"] - 0.40   # 57.8 mm
    rc_y0 = Y_LAP_SHELF                              # 26.90 mm (shifted +0.02 in assembly -> [26.92, 29.92])

    add_extrude_xz(
        cmds, "RearCover", rc_y0, P["rc_thick"],
        rounded_rect_pts(0.0, P["outer_h"] / 2.0, rc_w, rc_h, 2.6),
        direction="negative", op="new_body", body_name="RearCover",
    )

    # Monolithic L-shaped SHT40 thermal isolation baffle on RearCover (keeps battery/PCM/TP4056 heat out
    # of sensor alcove while leaving a 4.0 mm wire-exit channel in front of PCM X in [-28.40, -24.40]!)
    baffle_y0 = 12.50
    baffle_y1 = rc_y0 + 0.05
    cmds.append(cmd("solid.box", {
        "length": 1.60, "width": baffle_y1 - baffle_y0, "height": 21.5,
        "center": [-29.20, (baffle_y0 + baffle_y1) / 2.0, 22.25],
        "operation": "join", "targets": ["RearCover"], "name": "ThermalBaffleVert",
    }))
    cmds.append(cmd("solid.box", {
        "length": 17.40, "width": baffle_y1 - baffle_y0, "height": 1.60,
        "center": [-37.10, (baffle_y0 + baffle_y1) / 2.0, 33.80],
        "operation": "join", "targets": ["RearCover"], "name": "ThermalBaffleTop",
    }))

    # Battery retention ledges (3.5 mm tall framing ribs along bottom Z=8.8..9.8 & top Z=52.2..53.2)
    rib_y0 = rc_y0 - 3.50
    rib_y1 = rc_y0 + 0.05
    for rname, zc in (("BatRetBot", 9.30), ("BatRetTop", 52.70)):
        cmds.append(cmd("solid.box", {
            "length": 60.0, "width": rib_y1 - rib_y0, "height": 1.00,
            "center": [11.00, (rib_y0 + rib_y1) / 2.0, zc],
            "operation": "join", "targets": ["RearCover"], "name": rname,
        }))

    # 4 identical flush counterbored M2x8 holes (Ø4.4 x 2.0 mm CB -> 1.0 mm solid flange)
    for i, (rx, rz) in enumerate(P["rc_xz"], 1):
        add_cyl(cmds, f"RcCB_{i}", rx, rc_y0 + P["rc_thick"] - 2.00, rz, 2.2, 2.20, [0, 1, 0], "cut", ["RearCover"])
        add_cyl(cmds, f"RcThru_{i}", rx, rc_y0 - 0.20, rz, 1.15, P["rc_thick"] + 0.40, [0, 1, 0], "cut", ["RearCover"])

    cmds.append(cmd("appearance.assign", {
        "bodies": ["RearCover"], "color": "#E5E7EB",
        "pbr": {"metallic": 0.0, "roughness": 0.62, "dielectric_ior": 1.5},
    }))
    return cmds


def build_button_caps_cmds() -> list[dict]:
    """Two front horizontal bar keycaps above & below FPC (axial press directly onto TS-1187A on B.Cu)."""
    cmds: list[dict] = []
    bx = P["btn_x"]
    for name, bz in (("ButtonCap_Cal", P["btn_zs"][0]), ("ButtonCap_Fcst", P["btn_zs"][1])):
        # Captive flange behind front inner wall (Y in [2.05, 3.05], 12.4 x 6.4 mm, R2.0)
        add_extrude_xz(
            cmds, f"{name}_Flg", 2.05, 1.00,
            rounded_rect_pts(bx, bz, 12.4, 6.4, 2.0),
            direction="negative", op="new_body", body_name=name,
        )
        # Visible horizontal bar (Y in [-1.20, 2.05], 10.0 x 4.4 mm, R1.6 -> proud 1.20 mm in front!)
        add_extrude_xz(
            cmds, f"{name}_Bar", -1.20, 3.25,
            rounded_rect_pts(bx, bz, 10.0, 4.4, 1.6),
            direction="negative", op="join", targets=[name],
        )
        # Actuation stem (Y in [3.05, 5.05], 5.0 x 3.8 mm, R1.2 -> 0.05 mm clear of TS-1187A at Y=5.10!)
        add_extrude_xz(
            cmds, f"{name}_Stem", 3.05, 2.00,
            rounded_rect_pts(bx, bz, 5.0, 3.8, 1.2),
            direction="negative", op="join", targets=[name],
        )
    cmds.append(cmd("appearance.assign", {
        "bodies": ["ButtonCap_Cal", "ButtonCap_Fcst"], "color": "#2C3035",
        "pbr": {"metallic": 0.0, "roughness": 0.48, "dielectric_ior": 1.5},
    }))
    return cmds


def fpc_dogleg_z_bounds(s: float) -> tuple[float, float]:
    """Exact Good Display 3814156599GDEY027T91--CAD.pdf dog-leg Z_rel bounds vs arc length s."""
    if s <= 3.11:
        z_hi = 5.16
    elif s < 3.61:
        d = s - 3.11
        z_hi = 5.66 - math.sqrt(max(0.0, 0.25 - d * d))
    elif s < 4.11:
        d = 4.11 - s
        z_hi = 14.86 + math.sqrt(max(0.0, 0.25 - d * d))
    else:
        z_hi = 15.36

    if s <= 13.29:
        z_lo = -7.95
    elif s < 13.79:
        d = s - 13.29
        z_lo = -7.45 + math.sqrt(max(0.0, 0.25 - d * d))
    elif s < 14.29:
        d = 14.29 - s
        z_lo = 2.36 - math.sqrt(max(0.0, 0.25 - d * d))
    else:
        z_lo = 2.86
    return z_lo, z_hi


def fpc_centerline(s: float) -> tuple[float, float, float, float]:
    """Return (x, y, nx, ny) along relaxed 180-deg U-bend (normal points to outer CONTACT SIDE)."""
    x_edge = P["panel_cx"] + 35.21       # +31.055 mm
    x_bend_c = x_edge + FPC_STRAIGHT_IN  # +34.155 mm
    y_bend_c = FPC_Y_ENTRY + FPC_R_MID   # +6.20 mm
    if s <= FPC_STRAIGHT_IN:
        return (x_edge + s, FPC_Y_ENTRY, 0.0, -1.0)
    if s <= FPC_STRAIGHT_IN + FPC_BEND_LEN:
        th = (s - FPC_STRAIGHT_IN) / FPC_R_MID  # 0 .. pi
        x = x_bend_c + FPC_R_MID * math.sin(th)
        y = y_bend_c - FPC_R_MID * math.cos(th)
        return (x, y, math.sin(th), -math.cos(th))
    ds = s - (FPC_STRAIGHT_IN + FPC_BEND_LEN)
    return (x_bend_c - ds, FPC_Y_RET, 0.0, 1.0)


def build_epd_bent_cmds() -> list[dict]:
    """Build exact GDEY027T91 bare panel + relaxed curved 180-deg dog-leg FPC matching Good Display CAD."""
    cmds: list[dict] = []
    pcx, pcz = P["panel_cx"], P["panel_cz"]
    ht = FPC_T / 2.0

    # 1. Bare panel layers (GlassSubstrate, FplLayer, ActiveArea)
    cmds.append(cmd("solid.box", {
        "length": 70.42, "width": 0.50, "height": 45.80,
        "center": [round(pcx, 3), round(Y_EPD_GLASS_0 + 0.25, 3), round(pcz, 3)],
        "operation": "new_body", "body_name": "GlassSubstrate",
    }))
    cmds.append(cmd("solid.box", {
        "length": 66.42, "width": 0.50, "height": 45.80,
        "center": [round(pcx - 2.00, 3), round(Y_EPD_FPL_0 + 0.25, 3), round(pcz, 3)],
        "operation": "new_body", "body_name": "FplLayer",
    }))
    cmds.append(cmd("solid.box", {
        "length": 57.29, "width": 0.02, "height": 38.19,
        "center": [round(pcx - 2.745, 3), round(Y_EPD_ACTIVE_0 + 0.01, 3), round(pcz, 3)],
        "operation": "new_body", "body_name": "ActiveArea",
    }))

    # 2. Full curved U-bend ribbon across Z in [pcz - 7.95, pcz + 15.36] (s in [-1.20, 24.00])
    s_pts = [-1.20, 0.0, FPC_STRAIGHT_IN]
    n_arc = 24
    for i in range(1, n_arc):
        s_pts.append(FPC_STRAIGHT_IN + FPC_BEND_LEN * i / n_arc)
    s_pts.extend([FPC_STRAIGHT_IN + FPC_BEND_LEN, FPC_TOTAL_LEN])

    outer_xy, inner_xy = [], []
    for s in s_pts:
        x, y, nx, ny = fpc_centerline(s)
        outer_xy.append([round(x + ht * nx, 4), round(y + ht * ny, 4)])
        inner_xy.append([round(x - ht * nx, 4), round(y - ht * ny, 4)])
    ribbon_xy = outer_xy + list(reversed(inner_xy))

    z_bot_all = pcz - 7.95
    z_top_all = pcz + 15.36
    add_extrude_xy(
        cmds, "FpcFlex", z_bot_all, z_top_all - z_bot_all,
        ribbon_xy, direction="positive", op="new_body", body_name="FpcFlex",
    )

    # 3a. Trim upper dog-leg step for s in [-1.30, 3.11] (constant Z_hi = pcz + 5.16)
    s_cut_a = [-1.30, 0.0, FPC_STRAIGHT_IN, 3.11]
    co, ci = [], []
    for s in s_cut_a:
        x, y, nx, ny = fpc_centerline(s)
        co.append([round(x + 0.35 * nx, 4), round(y + 0.35 * ny, 4)])
        ci.append([round(x - 0.35 * nx, 4), round(y - 0.35 * ny, 4)])
    add_extrude_xy(
        cmds, "FpcCutTopFlat", pcz + 5.16, (z_top_all + 0.50) - (pcz + 5.16),
        co + list(reversed(ci)), direction="positive", op="cut", targets=["FpcFlex"],
    )

    # 3b. Smooth radial step cuts for upper R0.50 S-curve transition (s in [3.11, 4.11])
    n_step = 10
    for k in range(n_step):
        s0 = 3.11 + 1.00 * k / n_step
        s1 = 3.11 + 1.00 * (k + 1) / n_step
        _, z_hi_mid = fpc_dogleg_z_bounds(0.5 * (s0 + s1))
        if z_hi_mid >= 15.30:
            continue
        x0, y0, nx0, ny0 = fpc_centerline(s0)
        x1, y1, nx1, ny1 = fpc_centerline(s1)
        poly = [
            [round(x0 + 0.35 * nx0, 4), round(y0 + 0.35 * ny0, 4)],
            [round(x1 + 0.35 * nx1, 4), round(y1 + 0.35 * ny1, 4)],
            [round(x1 - 0.35 * nx1, 4), round(y1 - 0.35 * ny1, 4)],
            [round(x0 - 0.35 * nx0, 4), round(y0 - 0.35 * ny0, 4)],
        ]
        add_extrude_xy(
            cmds, f"FpcCutTopStep_{k}", pcz + z_hi_mid, (z_top_all + 0.50) - (pcz + z_hi_mid),
            poly, direction="positive", op="cut", targets=["FpcFlex"],
        )

    # 3c. Trim lower dog-leg step on flat return tail (s in [13.29, 24.00]) with exact R0.50 arcs!
    x_bend_c = pcx + 35.21 + FPC_STRAIGHT_IN
    s_ret0 = FPC_STRAIGHT_IN + FPC_BEND_LEN  # 12.9960 mm

    def sx(s: float) -> float:
        return round(x_bend_c - (s - s_ret0), 4)

    bot_cut_xz: list[list[float]] = [
        [sx(24.20), round(z_bot_all - 0.50, 4)],
        [sx(13.29), round(z_bot_all - 0.50, 4)],
        [sx(13.29), round(pcz - 7.95, 4)],
    ]
    for k in range(1, 7):
        ang = math.radians(-90.0 + 90.0 * k / 6)
        s_a = 13.29 + 0.50 * math.cos(ang)
        z_a = -7.45 + 0.50 * math.sin(ang)
        bot_cut_xz.append([sx(s_a), round(pcz + z_a, 4)])
    bot_cut_xz.append([sx(13.79), round(pcz + 2.36, 4)])
    for k in range(1, 7):
        ang = math.radians(180.0 - 90.0 * k / 6)
        s_a = 14.29 + 0.50 * math.cos(ang)
        z_a = 2.36 + 0.50 * math.sin(ang)
        bot_cut_xz.append([sx(s_a), round(pcz + z_a, 4)])
    bot_cut_xz.append([sx(24.20), round(pcz + 2.86, 4)])
    add_extrude_xz(
        cmds, "FpcCutBotTail", FPC_Y_RET - 0.40, 0.80,
        bot_cut_xz, direction="negative", op="cut", targets=["FpcFlex"],
    )

    # 4. Tongue Stiffener (-Y side facing F.Cu!) & Gold Contacts (+Y top-contact!)
    x_tip = sx(24.00)            # +23.151 mm
    z_tongue_c = pcz + 9.11      # +39.61 mm
    cmds.append(cmd("solid.box", {
        "length": 5.00, "width": FPC_STIFF_T, "height": 12.50,
        "center": [round(x_tip + 2.50, 3), round(FPC_Y_RET - ht - FPC_STIFF_T / 2.0, 3), round(z_tongue_c, 3)],
        "operation": "new_body", "body_name": "FpcStiffener",
    }))
    cmds.append(cmd("solid.box", {
        "length": 3.65, "width": FPC_CONT_T, "height": 11.80,
        "center": [round(x_tip + 1.825, 3), round(FPC_Y_RET + ht + FPC_CONT_T / 2.0, 3), round(z_tongue_c, 3)],
        "operation": "new_body", "body_name": "FpcContacts",
    }))
    cmds.append(cmd("solid.box", {
        "length": 0.60, "width": FPC_CONT_T, "height": 0.30,
        "center": [round(x_tip + 4.51, 3), round(FPC_Y_RET + ht + FPC_CONT_T / 2.0, 3), round(pcz + 3.36, 3)],
        "operation": "new_body", "body_name": "Pin1Marker",
    }))

    cmds.append(cmd("appearance.assign", {"bodies": ["GlassSubstrate"], "color": "#CBD5E1"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["FplLayer"], "color": "#F3F4F6"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["ActiveArea"], "color": "#E5E7EB"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["FpcFlex"], "color": "#C47A2C"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["FpcStiffener"], "color": "#2B4C7E"}))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["FpcContacts", "Pin1Marker"], "color": "#D4AF37",
        "pbr": {"metallic": 0.9, "roughness": 0.25, "dielectric_ior": 1.5},
    }))
    return cmds


def build_placeholder_pcb_cmds() -> list[dict]:
    """Placeholder PCB (84.0 x 55.2 x 1.60 mm) with corner reliefs + C-shaped open-right FPC notch."""
    cmds: list[dict] = []
    pw, ph, pt, cz = P["pcb_w"], P["pcb_h"], P["pcb_t"], P["pcb_cz"]
    hx = pw / 2.0  # 42.0 mm
    nx0, nz0, nz1 = P["pcb_notch_x0"], P["pcb_notch_z0"], P["pcb_notch_z1"]

    add_extrude_xz(
        cmds, "PcbPlaceholder", Y_BCU, pt,
        rounded_rect_pts(0.0, cz, pw, ph, 1.5),
        direction="negative", op="new_body", body_name="PcbPlaceholder",
    )
    # 4 corner-relief cuts clearing full-length rear corner pillars (X in [±39.8, ±44.5], Z <= 8.5 / >= 53.5)
    for cname, cx0, cx1, cz0, cz1 in (
        ("PcbRelBL", -44.5, -39.8, 2.5, 8.5),
        ("PcbRelTL", -44.5, -39.8, 53.5, 59.5),
        ("PcbRelBR", 39.8, 44.5, 2.5, 8.5),
        ("PcbRelTR", 39.8, 44.5, 53.5, 59.5),
    ):
        cmds.append(cmd("solid.box", {
            "length": cx1 - cx0, "width": pt + 1.0, "height": cz1 - cz0,
            "center": [(cx0 + cx1) / 2.0, Y_BCU + pt / 2.0, (cz0 + cz1) / 2.0],
            "operation": "cut", "targets": ["PcbPlaceholder"], "name": cname,
        }))
    # Open-right C-shaped FPC notch (X in [29.00, 44.50], Z in [21.50, 47.20])
    cmds.append(cmd("solid.box", {
        "length": (hx + 1.0) - nx0, "width": pt + 1.0, "height": nz1 - nz0,
        "center": [(nx0 + hx + 1.0) / 2.0, Y_BCU + pt / 2.0, (nz0 + nz1) / 2.0],
        "operation": "cut", "targets": ["PcbPlaceholder"], "name": "PcbFpcNotch",
    }))
    for i, (px, pz) in enumerate(P["pcb_xz"], 1):
        add_cyl(cmds, f"PcbHole_{i}", px, Y_BCU - 0.5, pz, 1.10, pt + 1.0, [0, 1, 0], "cut", ["PcbPlaceholder"])
    cmds.append(cmd("appearance.assign", {"bodies": ["PcbPlaceholder"], "color": "#15803D"}))

    # Top-contact J2 ZIF (AFC07-S24ECC-00) on F.Cu (X in [19.9, 26.1], Y in [8.20, 10.20], mouth +X!)
    z_tongue_c = P["panel_cz"] + 9.11  # +40.11 mm
    j2_cx = 23.00                      # X in [19.90, 26.10]
    cmds.append(cmd("solid.box", {
        "length": 6.2, "width": 2.0, "height": 15.3,
        "center": [round(j2_cx, 3), round(Y_FCU + 1.00, 3), round(z_tongue_c, 3)],
        "operation": "new_body", "body_name": "J2_ZIF_Placeholder",
    }))
    cmds.append(cmd("solid.box", {
        "length": 5.0, "width": 0.48, "height": 12.9,
        "center": [round(j2_cx + 0.70, 3), round(FPC_Y_RET - 0.07, 3), round(z_tongue_c, 3)],
        "operation": "cut", "targets": ["J2_ZIF_Placeholder"], "name": "J2_Slot",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["J2_ZIF_Placeholder"], "color": "#D97706"}))

    # Front B.Cu tactile switches SW1/SW2 (TS-1187A 5.1 x 5.1 x 1.5 mm, Y in [5.10, 6.60])
    for name, bz in (("SW1_TS1187A", P["btn_zs"][0]), ("SW2_TS1187A", P["btn_zs"][1])):
        cmds.append(cmd("solid.box", {
            "length": 5.1, "width": 1.50, "height": 5.1,
            "center": [P["btn_x"], round(Y_BCU - 0.75, 3), bz],
            "operation": "new_body", "body_name": name,
        }))
    cmds.append(cmd("appearance.assign", {"bodies": ["SW1_TS1187A", "SW2_TS1187A"], "color": "#4B5563"}))

    # F.Cu SMD component envelopes (all <= Y=12.20 mm, safely ahead of EvaBatPad Y>=12.22!)
    fcu_parts = [
        ("J1_USBC_Env", 6.8, 3.2, 8.9, -40.4, 9.80, P["usbc_z"], "#9CA3AF"),
        ("U1_SuperMini_Env", 18.0, 3.2, 22.52, -6.0, Y_FCU + 1.6, 31.0, "#1E293B"),
        ("U4_GYSHT40_Env", 13.0, 2.8, 12.0, -37.5, Y_FCU + 1.4, 23.0, "#7C3AED"),
        ("J3_JSTPH_Env", 8.0, 3.8, 6.0, -34.0, Y_FCU + 1.9, 38.5, "#F3F4F6"),
        ("L1_47uH_Env", 5.0, 3.0, 5.0, 12.0, Y_FCU + 1.5, 18.0, "#374151"),
    ]
    for name, lx, wy, hz_p, cx, cy, cz_p, col in fcu_parts:
        cmds.append(cmd("solid.box", {
            "length": lx, "width": wy, "height": hz_p,
            "center": [cx, round(cy, 3), cz_p],
            "operation": "new_body", "body_name": name,
        }))
        cmds.append(cmd("appearance.assign", {"bodies": [name], "color": col}))

    # 2.94 mm black EVA cushion (2x 1.5 mm stocked EVA sheets, Y in [3.64, 6.58])
    cmds.append(cmd("solid.box", {
        "length": 64.0, "width": Y_EVA_1 - Y_EVA_0, "height": 40.0,
        "center": [P["panel_cx"], (Y_EVA_0 + Y_EVA_1) / 2.0, P["panel_cz"]],
        "operation": "new_body", "body_name": "EvaFoam3mm",
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["EvaFoam3mm"], "color": "#1F2937",
        "pbr": {"metallic": 0.0, "roughness": 0.92, "dielectric_ior": 1.5},
    }))

    # 4x M2x6 PCB screws (straight -Y access!) + 4x M2x4x3.2 hollow brass inserts
    ins_names, scr_names = [], []
    for i, (px, pz) in enumerate(P["pcb_xz"], 1):
        add_cyl(cmds, f"M2PcbIns_{i}", px, 1.82, pz, 1.42, 4.00, [0, 1, 0])
        add_cyl(cmds, f"M2PcbInsBore_{i}", px, 1.77, pz, 1.05, 4.10, [0, 1, 0], "cut", [f"M2PcbIns_{i}"])
        add_cyl(cmds, f"M2PcbHead_{i}", px, Y_FCU + 0.02, pz, 1.9, 1.80, [0, 1, 0])
        add_cyl(cmds, f"M2PcbShaft_{i}", px, 2.22, pz, 1.0, Y_FCU - 2.20, [0, 1, 0])
        ins_names.append(f"M2PcbIns_{i}")
        scr_names.extend([f"M2PcbHead_{i}", f"M2PcbShaft_{i}"])
    cmds.append(cmd("appearance.assign", {
        "bodies": ins_names, "color": "#D4AF37",
        "pbr": {"metallic": 0.9, "roughness": 0.30, "dielectric_ior": 1.5},
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": scr_names, "color": "#D1D5DB",
        "pbr": {"metallic": 0.92, "roughness": 0.22, "dielectric_ior": 1.5},
    }))
    return cmds


def build_t9000_ring_cmds() -> list[dict]:
    # Visual 0.30 mm T-9000 perimeter adhesive bond ring (Y in [2.01, 2.29]).
    cmds: list[dict] = []
    add_extrude_xz(
        cmds, "T9000Ring", Y_T9000_0 + 0.01, 0.28,
        rounded_rect_pts(P["glass_cx"], P["glass_cz"], 66.0, 45.0, 1.5),
        direction="negative", op="new_body", body_name="T9000BondRing",
    )
    add_extrude_xz(
        cmds, "T9000Hole", Y_T9000_0 - 0.10, 0.50,
        rounded_rect_pts(P["win_cx"], P["win_cz"], P["win_w"], P["win_h"], 1.5),
        direction="negative", op="cut", targets=["T9000BondRing"],
    )
    cmds.append(cmd("appearance.assign", {
        "bodies": ["T9000BondRing"], "color": "#94A3B8", "opacity": 0.45,
    }))
    return cmds


def build_assembly_cmds(pcb_ph: Path, epd_bent: Path, t9000: Path) -> list[dict]:
    # +0.02 mm offset on RearCover avoids coplanar contact at Y_LAP_SHELF=26.90 (Y in [26.92, 29.92])
    t_rc = [1, 0, 0, 0, 0, 1, 0, 0.02, 0, 0, 1, 0, 0, 0, 0, 1]
    t_glass = [
        0.0, -1.0, 0.0, P["glass_cx"],
        0.0, 0.0, -1.0, Y_GLASS_1,
        1.0, 0.0, 0.0, P["glass_cz"],
        0.0, 0.0, 0.0, 1.0,
    ]

    cmds: list[dict] = [
        cmd("component.insert_design", {"path": str(ENC_DIR / "front_shell.json"), "name": "FrontShellComp"}),
        cmd("component.insert_design", {"path": str(ENC_DIR / "rear_cover.json"), "name": "RearCoverComp", "matrix": t_rc}),
        cmd("component.insert_design", {"path": str(ENC_DIR / "button_caps.json"), "name": "ButtonCapsComp"}),
        cmd("component.insert_design", {"path": str(t9000), "name": "T9000BondComp"}),
        cmd("component.insert_design", {"path": str(MODEL_DIR / "tempered_glass_45x66.json"), "name": "TemperedGlassComp", "matrix": t_glass}),
        cmd("component.insert_design", {"path": str(epd_bent), "name": "EinkPanelBentComp"}),
        cmd("component.insert_design", {"path": str(pcb_ph), "name": "PcbPlaceholderComp"}),
    ]

    # 0.96 mm EVA insulating/thermal pad (70.0 x 42.0 mm, Y in [12.22, 13.18], X in [-24.65, +45.35])
    cmds.append(cmd("solid.box", {
        "length": 70.0, "width": Y_BAT_EVA_1 - Y_BAT_EVA_0, "height": 42.0,
        "center": [P["bat_eva_cx"], (Y_BAT_EVA_0 + Y_BAT_EVA_1) / 2.0, P["bat_eva_cz"]],
        "operation": "new_body", "body_name": "EvaBatPad",
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["EvaBatPad"], "color": "#111827",
        "pbr": {"metallic": 0.0, "roughness": 0.90, "dielectric_ior": 1.5},
    }))

    # 124065 (4000 mAh) LiPo pouch cell (65.0 x 40.0 x 12.0 mm) + PCM/Kapton strip on -X end
    cmds.append(cmd("solid.box", {
        "length": P["bat_x1"] - P["bat_x0"],
        "width": P["bat_y1"] - P["bat_y0"],
        "height": P["bat_z1"] - P["bat_z0"],
        "center": [(P["bat_x0"] + P["bat_x1"]) / 2.0, (P["bat_y0"] + P["bat_y1"]) / 2.0, (P["bat_z0"] + P["bat_z1"]) / 2.0],
        "operation": "new_body", "body_name": "Battery124065",
    }))
    cmds.append(cmd("solid.fillet", {
        "edges": [
            [P["bat_x0"], (P["bat_y0"] + P["bat_y1"]) / 2.0, P["bat_z0"]],
            [P["bat_x1"], (P["bat_y0"] + P["bat_y1"]) / 2.0, P["bat_z0"]],
            [P["bat_x0"], (P["bat_y0"] + P["bat_y1"]) / 2.0, P["bat_z1"]],
            [P["bat_x1"], (P["bat_y0"] + P["bat_y1"]) / 2.0, P["bat_z1"]],
        ],
        "radius": 1.5, "name": "Bat124065Fillet",
    }))
    # 5-way protection board (PCM) + yellow Kapton fold envelope (4.5 x 6.5 x 38.0 mm)
    # X in [-24.40, -19.90] -> dedicated 4.00 mm open wire-exit channel X in [-28.40, -24.40]!
    cmds.append(cmd("solid.box", {
        "length": 4.50, "width": 6.50, "height": 38.0,
        "center": [-22.15, (P["bat_y0"] + P["bat_y1"]) / 2.0, 31.00],
        "operation": "new_body", "body_name": "BatteryPcm",
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["Battery124065"], "color": "#CBD5E1",
        "pbr": {"metallic": 0.72, "roughness": 0.34, "dielectric_ior": 1.5},
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["BatteryPcm"], "color": "#D97706"}))

    # 4x M2x8 rear-cover screws + 4x M2x4x3.2 hollow brass inserts
    ins_names, scr_names = [], []
    for i, (rx, rz) in enumerate(P["rc_xz"], 1):
        add_cyl(cmds, f"M2RcIns_{i}", rx, Y_LAP_SHELF - 4.05, rz, 1.42, 4.00, [0, 1, 0])
        add_cyl(cmds, f"M2RcInsBore_{i}", rx, Y_LAP_SHELF - 4.15, rz, 1.05, 4.20, [0, 1, 0], "cut", [f"M2RcIns_{i}"])
        add_cyl(cmds, f"M2RcHead_{i}", rx, 29.00, rz, 1.9, 1.85, [0, 1, 0])
        add_cyl(cmds, f"M2RcShaft_{i}", rx, 23.02, rz, 1.0, 5.98, [0, 1, 0])
        ins_names.append(f"M2RcIns_{i}")
        scr_names.extend([f"M2RcHead_{i}", f"M2RcShaft_{i}"])
    cmds.append(cmd("appearance.assign", {
        "bodies": ins_names, "color": "#D4AF37",
        "pbr": {"metallic": 0.9, "roughness": 0.30, "dielectric_ior": 1.5},
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": scr_names, "color": "#D1D5DB",
        "pbr": {"metallic": 0.92, "roughness": 0.22, "dielectric_ior": 1.5},
    }))

    cmds.append(cmd("file.save", {"path": str(ENC_DIR / "assembly.json"), "format": "json", "linked_bodies": False, "cache": False, "overwrite": True}))
    cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def run_build(tmp_dir: Path, name: str, cmds: list[dict], save_path: Path | None, out_paths: list[Path]) -> None:
    sp = tmp_dir / f"{name}.json"
    sp.write_text(json.dumps({"commands": cmds}, indent=2), encoding="utf-8")
    args = ["solidcraft", "run", str(sp)]
    if save_path:
        args.extend(["--save", str(save_path)])
    for op in out_paths:
        args.extend(["--out", str(op)])
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"FAILED {name}:\nSTDOUT:\n{r.stdout[:2500]}\nSTDERR:\n{r.stderr[:2500]}")
        raise SystemExit(r.returncode)
    print(f"Built {save_path.name if save_path else name} OK")


def eval_closed(path: Path) -> None:
    r = subprocess.run(["solidcraft", "eval", "--in", str(path)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    bodies = d.get("bodies", [])
    print(f"  {path.name}: {len(bodies)} bodies, open_bodies_skipped={d.get('open_bodies_skipped', 0)}")
    for b in bodies:
        shells = b.get("kernel", {}).get("shells")
        print(f"    -> {b['name']}: closed={b['closed']}, shells={shells}, vol={b['volume_mm3']:.1f}")
        if b["closed"] is not True or shells != 1:
            raise RuntimeError(f"Non-watertight body {b['name']}: closed={b['closed']} shells={shells}")
    if d.get("open_bodies_skipped", 0) > 0:
        raise RuntimeError(f"open_bodies_skipped={d['open_bodies_skipped']}")


def check_collision(tmp_dir: Path) -> None:
    chk = tmp_dir / "chk.json"
    chk.write_text(json.dumps({"commands": [
        cmd("inspect.interference", {"skip_within": "component"}),
    ]}, indent=2), encoding="utf-8")
    r = subprocess.run(["solidcraft", "run", str(chk), "--in", str(ENC_DIR / "assembly.json"), "--results"], capture_output=True, text=True, check=True)
    itf = json.loads(r.stdout)[0]
    print(f"\n=== INTERFERENCE REPORT ===\nChecked: {itf.get('checked')} | Clashes: {itf.get('count')} | Unchecked: {len(itf.get('unchecked', []))}")
    for u in itf.get("unchecked", [])[:15]:
        print("  UNCHECKED:", u)
    for x in itf.get("interferences", [])[:30]:
        print(f"  CLASH: {x['a']} <-> {x['b']} | vol={x['volume_mm3']:.3f} mm3 | center={[round(v, 2) for v in x['center']]}")


def main() -> None:
    ENC_OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        run_build(tmp, "front_shell", build_front_shell_cmds(), ENC_DIR / "front_shell.json", [ENC_OUT / "front_shell.step", ENC_OUT / "front_shell.stl"])
        run_build(tmp, "rear_cover", build_rear_cover_cmds(), ENC_DIR / "rear_cover.json", [ENC_OUT / "rear_cover.step", ENC_OUT / "rear_cover.stl"])
        run_build(tmp, "button_caps", build_button_caps_cmds(), ENC_DIR / "button_caps.json", [ENC_OUT / "button_caps.step", ENC_OUT / "button_caps.stl"])
        pcb_ph = ENC_OUT / "pcb_placeholder.json"
        epd_bent = ENC_OUT / "gdey027t91_bent.json"
        t9000 = ENC_OUT / "t9000_bond_ring.json"
        run_build(tmp, "pcb_placeholder", build_placeholder_pcb_cmds(), pcb_ph, [])
        run_build(tmp, "gdey027t91_bent", build_epd_bent_cmds(), epd_bent, [])
        run_build(tmp, "t9000_bond_ring", build_t9000_ring_cmds(), t9000, [])
        eval_closed(ENC_DIR / "front_shell.json")
        eval_closed(ENC_DIR / "rear_cover.json")
        eval_closed(ENC_DIR / "button_caps.json")
        eval_closed(epd_bent)
        run_build(tmp, "assembly", build_assembly_cmds(pcb_ph, epd_bent, t9000), None, [ENC_OUT / "assembly.step"])
        check_collision(tmp)


if __name__ == "__main__":
    main()
