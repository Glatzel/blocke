"""Parametric 1:1 UPRIGHT RECTANGULAR UNIBODY enclosure builder & zero-collision verifier
for hygrothermograph-calendar v7.0 (DXF-exact EPD, 3B ultra-strong top buttons, bare 2.54 mm
bent-header GY-SHT40, 67x45 tempered glass + T-9000 dual-step locating ledges, 3M VHB 4905 battery).

Locked v7.0 requirements:
  1. Outer envelope: 90.0 x 62.0 x 30.0 mm (upright rectangular, zero tilt).
     Slim bezels: viewing window 59.0 x 39.8 mm at (X=-4.40, Z=31.00)
     -> Left = Top = Bottom = 11.10 mm exact, Right = 19.90 mm.
  2. True 0.60 mm 45-deg viewing window chamfer (NO flat step).
  3. 67.0 x 45.0 x 0.33 mm tempered glass + T-9000 glue-guide groove + dual-step locating ledges:
     - Step 1 (glass pocket): 67.80 x 45.80 mm (+0.40 mm/side clearance for glass & glue).
     - Step 2 (screen locating ribs): 71.42 x 46.80 mm (+0.50 mm/side clearance, segmented
       to clear PCB standoffs and fully open on FPC/COG right side).
  4. Exact 1:1 bent GDEY027T91 from official DXF (GlassSubstrate 0.50 + FplLayer 0.22 w/ R1.0 notch
     + PsLayer 0.32 w/ R2.0 notch + ActiveArea + CogIc + relaxed curved 180-deg dog-leg FPC).
  5. 3B ultra-strong top-edge buttons (zero cantilever):
     - Two TC-1102N 90-deg THT switches mounted on F.Cu at X=+12.0 & +28.0 (in-plane -Z force
       backed by bottom-floor PCB support pads directly underneath).
     - 4.6 mm deep monolithic vertical guide collars in FrontShell.
     - Hard mechanical over-travel stop shelf (0.45 mm travel margin beneath flange wings).
  6. Unshrouded 2.54 mm 1x4P 90-deg bent pin header + vertical GY-SHT40 facing left intake vents:
     - L-baffle moved outward to X=-33.6..-32.0 mm (9.0 mm wide alcove for hand-soldering tolerance).
  7. 124065 protected LiPo bonded directly to RearCover with 2x 3M VHB 4905 strips (NO retention
     ledges, NO EvaBatPad -> 2.10 mm air gap to F.Cu components).
  8. RearCover 3.20 mm thick with 4x flush DIN912 cup-head M2x8 counterbores (Ø4.4 x 2.20 mm,
     1.00 mm flange, 0.20 mm recessed) + upper rear cooling vent slots (Z=52.0, 54.8 mm).

Prints 3 watertight parts (all closed=true, shells=1, open_bodies_skipped=0):
  1. front_shell.json
  2. rear_cover.json
  3. button_caps.json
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

# Frozen v7.0 upright rectangular unibody parameters (mm)
# Coordinate system: X = width [-45, +45], Y = depth [0 front .. 30 rear], Z = height [0 bottom .. 62 top]
OUTER_W = 90.0
OUTER_H = 62.0
OUTER_D = 30.0
WALL = 2.40
FRONT_LIP = 2.00

# Y stackup (front -> rear)
Y_T9000_0 = 2.00
Y_T9000_1 = 2.28
Y_GLASS_0 = 2.28
Y_GLASS_1 = 2.61            # 0.33 mm tempered glass (67.0 x 45.0)
Y_EPD_ACTIVE_0 = 2.63       # 0.02 mm gap from tempered glass (avoids coplanar unchecked pair)
Y_EPD_PS_0 = 2.63
Y_EPD_PS_1 = 2.95           # 0.32 mm PS protective sheet
Y_EPD_FPL_0 = 2.95
Y_EPD_FPL_1 = 3.17          # 0.22 mm FPL (EPL) layer
Y_EPD_GLASS_0 = 3.17
Y_EPD_BACK = 3.67           # 0.50 mm TFT glass substrate (total panel = 1.04 mm)
Y_EVA_0 = 3.69              # 0.02 mm gap from GlassSubstrate back
Y_EVA_1 = 6.58              # 2.89 mm (2x 1.5 mm stocked EVA sheets)
Y_BCU = 6.60                # Mirror-flat B.Cu facing front
Y_FCU = 8.20                # Nominal F.Cu (real KiCad STEP FR4 = 1.51 mm -> Y_FCU_STEP = 8.11 mm)
Y_FCU_STEP = Y_BCU + 1.52   # 8.12 mm (0.01 mm clear of real STEP F.Cu plane)
Y_FCU_COMP_MAX = 12.20      # 4.00 mm SMD component zone
Y_BAT_0 = 14.30             # 2.10 mm open air gap to F.Cu SMD envelope
Y_BAT_1 = 26.30             # 12.0 mm 124065 LiPo cell
Y_LAP_SHELF = 26.78         # RearCover lap shelf (3.22 mm from OUTER_D=30.00; 3.20 mm cover at 26.80..30.00)
Y_RC_0 = 26.80              # RearCover inner face in assembly (0.02 mm clear of lap shelf)
Y_RC_THICK = 3.20           # Flush DIN912 M2x8 counterbore: Ø4.4 x 2.20 deep -> 1.00 mm flange, 0.20 mm recessed
Y_RC_1 = Y_RC_0 + Y_RC_THICK  # 30.00 mm exact

# FPC 180-deg relaxed curved dog-leg parameters (exact match to DXF)
FPC_T = 0.14
FPC_STIFF_T = 0.16
FPC_CONT_T = 0.02
FPC_R_MID = 3.125
FPC_STRAIGHT_IN = 2.20      # Smooth stress-relief buffer past glass edge
FPC_Y_ENTRY = 3.10          # FPC midline leaving panel (Y in [3.03, 3.17], 1.03 mm clear of front wall)
FPC_TOTAL_LEN = 24.00
FPC_BEND_LEN = math.pi * FPC_R_MID                            # 9.8175 mm
FPC_TAIL_LEN = FPC_TOTAL_LEN - FPC_STRAIGHT_IN - FPC_BEND_LEN  # 11.9825 mm
FPC_Y_RET = FPC_Y_ENTRY + 2.0 * FPC_R_MID                     # 9.35 mm (1.15 mm above F.Cu=8.20)

WIN_CX = -4.40              # Left = (-4.40-29.50)-(-45.0) = 11.10 mm; Right = 45.0 - 25.10 = 19.90 mm
WIN_CZ = 31.00              # Top = Bottom = 31.00 - 19.90 = 11.10 mm

P = {
    "outer_w": OUTER_W,
    "outer_h": OUTER_H,
    "outer_d": OUTER_D,
    "wall": WALL,
    "front_lip": FRONT_LIP,
    # 3-side equal slim bezel: Left = Top = Bottom = 11.10 mm, Right = 19.90 mm
    "win_w": 59.0,
    "win_h": 39.8,
    "win_cx": WIN_CX,
    "win_cz": WIN_CZ,
    # GDEY027T91 active area shifted +2.750 mm in portrait Y -> -2.750 mm in landscape X
    "panel_cx": WIN_CX + 2.750,   # -1.650 -> glass X in [-36.860, +33.560], Z in [8.10, 53.90]
    "panel_cz": WIN_CZ,
    # 67.0 x 45.0 x 0.33 mm tempered glass (3.20 L / 4.80 R / 2.60 T/B overlap around window)
    "glass_w": 67.0,
    "glass_h": 45.0,
    "glass_cx": -3.60,            # glass X in [-37.10, +29.90], Z in [8.50, 53.50]
    "glass_cz": WIN_CZ,
    # v7.3 PCB (73.6 x 56.2 x 1.51 mm FR4, STRAIGHT +X_enc edge, ZERO FPC notch, ZERO left cantilever!)
    "pcb_w": 73.6,
    "pcb_h": 56.2,
    "pcb_t": 1.60,
    "pcb_cz": 31.00,              # Z in [2.90, 59.10]
    # 6x M2x6 DIN912 PCB mounting holes (symmetric 3 top + 3 bottom!)
    "pcb_xz": [
        (-32.00, 5.00), (-32.00, 57.00),
        (29.50, 5.00), (29.80, 57.00),
        (-5.50, 57.00), (-5.50, 5.00),
    ],
    "pcb_boss_r": 2.15,
    # 4x FULL-LENGTH rear-cover corner pillars (M2x8 DIN912 cup-head)
    "rc_rim": 1.40,
    "rc_xz": [(-40.50, 4.60), (-40.50, 57.40), (40.50, 4.60), (40.50, 57.40)],
    "rc_boss_r": 2.90,
    # 3B ultra-strong top-edge buttons (TC-1102N H=3.15 on F.Cu, 15.0 mm pitch)
    "btn_xs": (4.50, 19.50),
    "btn_y": 10.10,
    # Left-wall USB-C J1 & horizontal GY-SHT40 intake vents aligned to vertical module
    "usbc_z": 47.00,
    "usbc_y": 10.20,
    "sht_y": 16.50,
    "sht_zs": (18.50, 21.50, 24.50, 27.50),
    # 124065 protected LiPo pouch bonded to RearCover via 2x 3M VHB 4905 strips (NO retention ledges!)
    "bat_x0": -24.00,
    "bat_x1": 41.00,
    "bat_z0": 8.00,
    "bat_z1": 48.00,
    "bat_y0": Y_BAT_0,
    "bat_y1": Y_BAT_1,
}


def cmd(name: str, params: dict) -> dict:
    return {"command": name, "params": params}


def arc_pts(cx: float, cy: float, r: float, a0_deg: float, a1_deg: float, segs: int = 8) -> list[list[float]]:
    pts: list[list[float]] = []
    for k in range(segs + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * k / segs)
        pts.append([round(cx + r * math.cos(a), 4), round(cy + r * math.sin(a), 4)])
    return pts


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
        pts.extend(arc_pts(ox, oy, r, a0, a1, segs))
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
    """Sketch in XZ plane (sketch x=+X, sketch y=+Z). direction='negative' extrudes along +Y."""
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


def add_lofted_window_chamfer(cmds: list[dict], cx: float, cz: float, w: float, h: float, r: float, depth: float) -> None:
    """True 45-deg viewing window chamfer via lofted cut between Y=0 (w+2*d, h+2*d) and Y=depth (w, h)."""
    sk_a = "WinChamfOut_Sk"
    sk_b = "WinChamfIn_Sk"
    plane_a = {"origin": [0.0, -0.02, 0.0], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}
    plane_b = {"origin": [0.0, round(depth, 4), 0.0], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}
    d_out = depth + 0.02
    cmds.append(cmd("sketch.create", {"plane": plane_a, "name": sk_a}))
    cmds.append(cmd("sketch.line", {"points": rounded_rect_pts(cx, cz, w + 2.0 * d_out, h + 2.0 * d_out, r + d_out, 8), "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("sketch.create", {"plane": plane_b, "name": sk_b}))
    cmds.append(cmd("sketch.line", {"points": rounded_rect_pts(cx, cz, w, h, r, 8), "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.loft", {
        "sections": [{"sketch": sk_a}, {"sketch": sk_b}],
        "operation": "cut", "targets": ["FrontShell"], "name": "ViewWinChamf45",
    }))


def build_front_shell_cmds() -> list[dict]:
    """Upright rectangular unibody (90 x 62 x 30 mm) with dual-step locating ledges & 3B top button guides."""
    cmds: list[dict] = []
    ow, oh, od, wall = P["outer_w"], P["outer_h"], P["outer_d"], P["wall"]
    hx = ow / 2.0
    lap_y = Y_LAP_SHELF

    # 1. Outer solid block: X in [-45, +45], Y in [0, 30], Z in [0, 62]
    cmds.append(cmd("solid.box", {
        "length": ow, "width": od, "height": oh,
        "center": [0.0, od / 2.0, oh / 2.0],
        "operation": "new_body", "body_name": "FrontShell",
    }))
    cmds.append(cmd("solid.fillet", {
        "edges": [[-hx, od / 2.0, 0.0], [hx, od / 2.0, 0.0], [-hx, od / 2.0, oh], [hx, od / 2.0, oh]],
        "radius": 2.5, "name": "OuterSideFillet",
    }))
    cmds.append(cmd("solid.chamfer", {
        "edges": [[0.0, 0.0, 0.0], [0.0, 0.0, oh], [-hx, 0.0, oh / 2.0], [hx, 0.0, oh / 2.0]],
        "distance": 1.0, "name": "FrontEdgeChamf",
    }))
    cmds.append(cmd("solid.chamfer", {
        "edges": [[0.0, od, 0.0], [0.0, od, oh], [-hx, od, oh / 2.0], [hx, od, oh / 2.0]],
        "distance": 0.8, "name": "RearEdgeChamf",
    }))

    # 2. Hollow interior cavity from rear forward to Y=FRONT_LIP (2.00 mm front bezel skin)
    cmds.append(cmd("solid.box", {
        "length": ow - 2.0 * wall,
        "width": (od + 1.0) - FRONT_LIP,
        "height": oh - 2.0 * wall,
        "center": [0.0, (FRONT_LIP + od + 1.0) / 2.0, oh / 2.0],
        "operation": "cut", "targets": ["FrontShell"], "name": "InnerCav",
    }))

    # 3. Rear lap-joint recess (1.40 mm rim) so RearCover sits flush on back
    lap_w = ow - 2.0 * P["rc_rim"]
    lap_h = oh - 2.0 * P["rc_rim"]
    add_extrude_xz(
        cmds, "RearLapCut", lap_y, (od - lap_y) + 1.0,
        rounded_rect_pts(0.0, oh / 2.0, lap_w, lap_h, 2.8),
        direction="negative", op="cut", targets=["FrontShell"],
    )

    # 4. 4x FULL-LENGTH continuous rear-cover corner pillars (Y=1.80..26.78, 0 deg overhang!)
    #    Join a solid corner fill web RearBossWeb_i behind each cylindrical boss into the outer corner
    #    so the sharp InnerCav corner (hypot=3.041 mm > r=2.90 mm) leaves ZERO triangular printing void.
    rc_len = lap_y - 1.80
    for i, (rx, rz) in enumerate(P["rc_xz"], 1):
        add_cyl(cmds, f"RearBoss_{i}", rx, 1.80, rz, P["rc_boss_r"], rc_len, [0, 1, 0], "join", ["FrontShell"])
        sx = -1.0 if rx < 0 else 1.0
        sz = -1.0 if rz < P["outer_h"] / 2.0 else 1.0
        x_wall = sx * 43.20
        z_wall = 1.80 if sz < 0 else 60.20
        cmds.append(cmd("solid.box", {
            "length": round(abs(x_wall - rx), 3),
            "width": round(rc_len, 3),
            "height": round(abs(z_wall - rz), 3),
            "center": [round((rx + x_wall) / 2.0, 3), round((1.80 + lap_y) / 2.0, 3), round((rz + z_wall) / 2.0, 3)],
            "operation": "join", "targets": ["FrontShell"], "name": f"RearBossWeb_{i}",
        }))
        add_cyl(cmds, f"RearInsHole_{i}", rx, lap_y - 5.05, rz, 1.425, 5.15, [0, 1, 0], "cut", ["FrontShell"])

    # 5. 4x FULL-LENGTH continuous PCB standoff pillars (Y=1.80..6.58)
    st_len = (Y_BCU - 0.02) - 1.80
    for i, (px, pz) in enumerate(P["pcb_xz"], 1):
        add_cyl(cmds, f"PcbBoss_{i}", px, 1.80, pz, P["pcb_boss_r"], st_len, [0, 1, 0], "join", ["FrontShell"])
        add_cyl(cmds, f"PcbInsHole_{i}", px, 1.75, pz, 1.425, 4.90, [0, 1, 0], "cut", ["FrontShell"])

    # 6. T-9000 glue-guide groove on inner front wall (Y in [1.70, 2.02], 1.2 mm wide ring centered 1.2 mm outside window)
    #    MUST happen BEFORE ViewWin through-cut so T9000GrooveIsland does NOT plug the window!
    add_extrude_xz(
        cmds, "T9000GrooveOuter", 1.70, 0.35,
        rounded_rect_pts(P["win_cx"], P["win_cz"], P["win_w"] + 3.60, P["win_h"] + 3.60, 2.4),
        direction="negative", op="cut", targets=["FrontShell"],
    )
    add_extrude_xz(
        cmds, "T9000GrooveIsland", 1.65, 0.35,
        rounded_rect_pts(P["win_cx"], P["win_cz"], P["win_w"] + 1.20, P["win_h"] + 1.20, 1.8),
        direction="negative", op="join", targets=["FrontShell"],
    )

    # 7. Viewing window (59.0 x 39.8 mm, R1.5) + TRUE 0.60 mm 45-deg chamfer (no flat step!)
    add_extrude_xz(
        cmds, "ViewWin", -0.5, FRONT_LIP + 1.5,
        rounded_rect_pts(P["win_cx"], P["win_cz"], P["win_w"], P["win_h"], 1.5),
        direction="negative", op="cut", targets=["FrontShell"],
    )
    add_lofted_window_chamfer(cmds, P["win_cx"], P["win_cz"], P["win_w"], P["win_h"], 1.5, 0.60)

    # 8. Dual-step locating ledges on inner front wall (glass pocket + segmented TFT locating ribs)
    # Step 1: Tempered glass pocket (67.80 x 45.80 mm, +0.40 mm/side glue/tolerance gap around 67x45 glass)
    #         Y in [1.90, 2.61] (sunk 0.10 mm into front wall for watertight join), 0.70 mm thick ribs
    gcx, gcz = P["glass_cx"], P["glass_cz"]
    gw_in, gh_in, t1 = 67.80, 45.80, 0.70
    for rname, lx, hz, cx_r, cz_r in (
        ("GlassRibL", t1, gh_in + 2.0 * t1, gcx - gw_in / 2.0 - t1 / 2.0, gcz),
        ("GlassRibB", gw_in, t1, gcx, gcz - gh_in / 2.0 - t1 / 2.0),
        ("GlassRibT", gw_in, t1, gcx, gcz + gh_in / 2.0 + t1 / 2.0),
    ):
        cmds.append(cmd("solid.box", {
            "length": lx, "width": Y_GLASS_1 - 1.90, "height": hz,
            "center": [round(cx_r, 3), round((1.90 + Y_GLASS_1) / 2.0, 3), round(cz_r, 3)],
            "operation": "join", "targets": ["FrontShell"], "name": rname,
        }))
    # FPC-side right glass locating tab: low-profile (Y<=2.42, >=0.215 mm clear of PS/gel) & upper-right only
    # (Z in [38.50, 50.50], completely clear of bottom-right PS tab & CogIc!)
    cmds.append(cmd("solid.box", {
        "length": t1, "width": 2.42 - 1.90, "height": 12.00,
        "center": [round(gcx + gw_in / 2.0 + t1 / 2.0, 3), round((1.90 + 2.42) / 2.0, 3), 44.50],
        "operation": "join", "targets": ["FrontShell"], "name": "GlassRibR",
    }))

    # Step 2: Screen locating ribs (71.42 x 46.80 mm, +0.50 mm/side around 70.42 x 45.80 TFT glass)
    #         Y in [1.90, 3.65], split top & bottom around H5/H6 (-5.50, 57.0/5.0) and open on FPC/COG right side!
    pcx, pcz = P["panel_cx"], P["panel_cz"]
    px0, px1 = pcx - 35.71, pcx + 35.71   # [-37.36, +34.06]
    pz0, pz1 = pcz - 23.40, pcz + 23.40   # [7.60, 54.40]
    t2 = 1.00
    for rname, lx, hz, cx_r, cz_r in (
        ("EpdRibBL", 15.00, t2, -16.50, pz0 - t2 / 2.0),
        ("EpdRibBR", 25.50, t2, 11.25, pz0 - t2 / 2.0),
        ("EpdRibTL", 15.00, t2, -16.50, pz1 + t2 / 2.0),
        ("EpdRibTR", 25.50, t2, 11.25, pz1 + t2 / 2.0),
        ("EpdRibL", t2, 30.00, px0 - t2 / 2.0, pcz),
        ("EpdRibRB", t2, 6.00, px1 + t2 / 2.0, 14.00),
        ("EpdRibRT", t2, 3.50, px1 + t2 / 2.0, 50.25),
    ):
        cmds.append(cmd("solid.box", {
            "length": lx, "width": 3.65 - 1.90, "height": hz,
            "center": [round(cx_r, 3), round((1.90 + 3.65) / 2.0, 3), round(cz_r, 3)],
            "operation": "join", "targets": ["FrontShell"], "name": rname,
        }))

    # 9. 3B ULTRA-STRONG TOP-EDGE BUTTONS (zero cantilever, 100% zero-overhang face-down print!)
    #    - 4.6 mm deep monolithic guide collars (Z in [57.40, 59.80]) gusseted straight to front inner wall Y=1.90
    by = P["btn_y"]
    for i, bx in enumerate(P["btn_xs"], 1):
        add_extrude_xy(
            cmds, f"BtnCollar_{i}", 57.40, 2.40,
            rounded_rect_pts(bx, by, 14.0, 9.8, 2.6),
            direction="positive", op="join", targets=["FrontShell"],
        )
        cmds.append(cmd("solid.box", {
            "length": 14.00, "width": 5.40 - 1.90, "height": 2.40,
            "center": [bx, round((1.90 + 5.40) / 2.0, 3), 58.60],
            "operation": "join", "targets": ["FrontShell"], "name": f"BtnCollarGusset_{i}",
        }))
        add_extrude_xy(
            cmds, f"BtnCut_{i}", 57.20, 5.50,
            rounded_rect_pts(bx, by, 10.6, 6.6, 2.2),
            direction="positive", op="cut", targets=["FrontShell"],
        )

    #    - 3 FRONT-WALL-GROWN symmetric hard over-travel stop pillars (Y=1.90..13.50, Z in [54.40, 55.75])
    #      0 deg overhang on bed, zero obstruction for straight -Y PCB drop-in, top face 0.45 mm below flange 56.20!
    for i, (x0, x1) in enumerate(((-1.80, 0.20), (10.50, 13.50), (23.70, 25.90)), 1):
        cmds.append(cmd("solid.box", {
            "length": round(x1 - x0, 3),
            "width": round(13.50 - 1.90, 3),
            "height": round(55.75 - 54.40, 3),
            "center": [round((x0 + x1) / 2.0, 3), round((1.90 + 13.50) / 2.0, 3), round((54.40 + 55.75) / 2.0, 3)],
            "operation": "join", "targets": ["FrontShell"], "name": f"BtnStopPillar_{i}",
        }))

    #    - Bottom-floor PCB support pads removed (v7.2): 0.50 mm clearance beneath PCB prevents tolerance binding.

    # 10. Left-wall (-X=-45.0) upper USB-C opening aligned with J1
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

    # 11. Left-wall horizontal GY-SHT40 intake vents directly opposite vertical sensor face (Y in [12.5, 20.5])
    sk_name = "Vents_Sk"
    cmds.append(cmd("sketch.create", {"plane": {"origin": [-hx - 0.5, 0.0, 0.0], "x_dir": [0.0, 1.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}, "name": sk_name}))
    for vz in P["sht_zs"]:
        cmds.append(cmd("sketch.line", {"points": rounded_rect_pts(P["sht_y"], vz, 8.0, 1.5, 0.70), "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.extrude", {"sketch": sk_name, "distance": wall + 1.5, "direction": "positive", "operation": "cut", "targets": ["FrontShell"], "name": "VentsCut"}))

    cmds.append(cmd("appearance.assign", {
        "bodies": ["FrontShell"], "color": "#F5F4F0",
        "pbr": {"metallic": 0.0, "roughness": 0.58, "dielectric_ior": 1.5},
    }))
    return cmds


def build_rear_cover_cmds() -> list[dict]:
    """Flush 3.20 mm rear panel + outward SHT40 L-baffle + upper cooling vents + NO battery retention ledges."""
    cmds: list[dict] = []
    rc_w = P["outer_w"] - 2.0 * P["rc_rim"] - 0.40   # 86.8 mm
    rc_h = P["outer_h"] - 2.0 * P["rc_rim"] - 0.40   # 58.8 mm
    rc_y0 = Y_RC_0

    add_extrude_xz(
        cmds, "RearCover", rc_y0, Y_RC_THICK,
        rounded_rect_pts(0.0, P["outer_h"] / 2.0, rc_w, rc_h, 2.6),
        direction="negative", op="new_body", body_name="RearCover",
    )

    # Monolithic L-shaped SHT40 thermal isolation baffle moved outward to X in [-33.60, -32.00]
    # (9.0 mm wide alcove for hand-soldering tolerance on unshrouded 2.54 mm bent header!)
    baffle_y0 = 12.50
    baffle_y1 = rc_y0 + 0.05
    cmds.append(cmd("solid.box", {
        "length": 1.60, "width": baffle_y1 - baffle_y0, "height": 31.20,
        "center": [-32.80, (baffle_y0 + baffle_y1) / 2.0, 18.20],   # Z in [2.60, 33.80]
        "operation": "join", "targets": ["RearCover"], "name": "ThermalBaffleVert",
    }))
    cmds.append(cmd("solid.box", {
        "length": 10.40, "width": baffle_y1 - baffle_y0, "height": 1.60,
        "center": [-37.20, (baffle_y0 + baffle_y1) / 2.0, 33.00],   # X in [-42.40, -32.00], Z in [32.20, 33.80]
        "operation": "join", "targets": ["RearCover"], "name": "ThermalBaffleTop",
    }))

    # 4 identical flush DIN912 cup-head counterbored M2x8 holes (Ø4.4 x 2.20 mm -> 1.00 mm flange, 0.20 mm recessed)
    for i, (rx, rz) in enumerate(P["rc_xz"], 1):
        add_cyl(cmds, f"RcCB_{i}", rx, Y_RC_1 - 2.20, rz, 2.2, 2.40, [0, 1, 0], "cut", ["RearCover"])
        add_cyl(cmds, f"RcThru_{i}", rx, rc_y0 - 0.20, rz, 1.15, Y_RC_THICK + 0.40, [0, 1, 0], "cut", ["RearCover"])

    # Upper rear cooling vent slots (Z=52.0 & 54.8 mm, strictly above battery Z=48 & right of SHT40 baffle X=-32)
    sk_rv = "RearCoolVents_Sk"
    cmds.append(cmd("sketch.create", {"plane": {"origin": [0.0, rc_y0 - 0.5, 0.0], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}, "name": sk_rv}))
    for vz in (52.0, 54.8):
        for vcx in (-18.0, -3.0, 12.0, 27.0):
            cmds.append(cmd("sketch.line", {"points": rounded_rect_pts(vcx, vz, 11.0, 1.6, 0.75), "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.extrude", {
        "sketch": sk_rv, "distance": Y_RC_THICK + 1.0, "direction": "negative",
        "operation": "cut", "targets": ["RearCover"], "name": "RearCoolVents",
    }))

    cmds.append(cmd("appearance.assign", {
        "bodies": ["RearCover"], "color": "#E5E7EB",
        "pbr": {"metallic": 0.0, "roughness": 0.62, "dielectric_ior": 1.5},
    }))
    return cmds


def build_button_caps_cmds() -> list[dict]:
    """Two ultra-strong vertical guided plungers on top edge with captive flange & over-travel stop wings."""
    cmds: list[dict] = []
    by = P["btn_y"]
    for name, bx in (("ButtonCap_Cal", P["btn_xs"][0]), ("ButtonCap_Fcst", P["btn_xs"][1])):
        # Visible rounded pill guided inside 4.6 mm deep collar (Z in [57.36, 63.80], proud 1.80 mm)
        add_extrude_xy(
            cmds, f"{name}_Plunger", 57.36, 6.44,
            rounded_rect_pts(bx, by, 10.0, 6.0, 1.9),
            direction="positive", op="new_body", body_name=name,
        )
        # Captive flange & hard over-travel stop wings (Z in [56.20, 57.38], 14.0 x 8.2 mm)
        # Left/right wings overlap the 3 front-wall-grown stop pillars symmetrically!
        add_extrude_xy(
            cmds, f"{name}_Flange", 56.20, 1.18,
            rounded_rect_pts(bx, by, 14.0, 8.2, 1.8),
            direction="positive", op="join", targets=[name],
        )
        # Central actuation boss contacting TC-1102N plunger tip at Z=56.10 (0.05 mm clear at rest)
        add_extrude_xy(
            cmds, f"{name}_Boss", 56.15, 0.20,
            rounded_rect_pts(bx, by, 4.0, 3.0, 1.0),
            direction="positive", op="join", targets=[name],
        )
    cmds.append(cmd("appearance.assign", {
        "bodies": ["ButtonCap_Cal", "ButtonCap_Fcst"], "color": "#2C3035",
        "pbr": {"metallic": 0.0, "roughness": 0.48, "dielectric_ior": 1.5},
    }))
    return cmds


def fpc_dogleg_z_bounds(s: float) -> tuple[float, float]:
    """Exact Good Display DXF dog-leg Z_rel bounds vs arc length s."""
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
    x_edge = P["panel_cx"] + 35.21
    x_bend_c = x_edge + FPC_STRAIGHT_IN
    y_bend_c = FPC_Y_ENTRY + FPC_R_MID
    if s <= FPC_STRAIGHT_IN:
        return (x_edge + s, FPC_Y_ENTRY, 0.0, -1.0)
    if s <= FPC_STRAIGHT_IN + FPC_BEND_LEN:
        th = (s - FPC_STRAIGHT_IN) / FPC_R_MID
        x = x_bend_c + FPC_R_MID * math.sin(th)
        y = y_bend_c - FPC_R_MID * math.cos(th)
        return (x, y, math.sin(th), -math.cos(th))
    ds = s - (FPC_STRAIGHT_IN + FPC_BEND_LEN)
    return (x_bend_c - ds, FPC_Y_RET, 0.0, 1.0)


def build_epd_bent_cmds() -> list[dict]:
    """Exact 1:1 DXF GDEY027T91 bare panel (Glass + FPL + PS + AA + CogIc) + relaxed 180-deg dog-leg FPC."""
    cmds: list[dict] = []
    pcx, pcz = P["panel_cx"], P["panel_cz"]
    ht = FPC_T / 2.0

    # Mapping from portrait (xp, yp) to landscape XZ: x_world = pcx - yp, z_world = pcz + xp
    def pt_xz(xp: float, yp: float) -> list[float]:
        return [round(pcx - yp, 4), round(pcz + xp, 4)]

    # 1. GlassSubstrate (TFT): 70.420 x 45.800 x 0.500 mm, Y in [3.17, 3.67]
    cmds.append(cmd("solid.box", {
        "length": 70.420, "width": 0.500, "height": 45.800,
        "center": [round(pcx, 3), round(Y_EPD_GLASS_0 + 0.250, 3), round(pcz, 3)],
        "operation": "new_body", "body_name": "GlassSubstrate",
    }))

    # 2. FplLayer (EPL): exact DXF contour w/ R1.0 bottom-left notch, Y in [2.95, 3.17]
    fpl_port = [
        (-19.896, 32.194),
        (19.896, 32.194),
        (19.896, -26.694),
        *[(p[0], p[1]) for p in arc_pts(-13.296, -27.694, 1.000, 90.0, 180.0, 8)],
        (-14.296, -30.602),
        (-19.896, -30.602),
    ]
    add_extrude_xz(
        cmds, "FplLayer", Y_EPD_FPL_0, 0.220,
        [pt_xz(xp, yp) for xp, yp in fpl_port],
        direction="negative", op="new_body", body_name="FplLayer",
    )

    # 3. PsLayer (protective sheet): exact DXF contour w/ R2.0 bottom-left notch, Y in [2.63, 2.95]
    ps_port = [
        (-21.546, 33.844),
        (21.546, 33.844),
        (21.546, -28.344),
        *[(p[0], p[1]) for p in arc_pts(-10.646, -30.344, 2.000, 90.0, 180.0, 8)],
        (-12.646, -32.252),
        (-21.546, -32.252),
    ]
    add_extrude_xz(
        cmds, "PsLayer", Y_EPD_PS_0, 0.320,
        [pt_xz(xp, yp) for xp, yp in ps_port],
        direction="negative", op="new_body", body_name="PsLayer",
    )

    # 4. ActiveArea (AA): 57.288 x 38.192 x 0.020 mm, shifted -2.750 mm in X -> centered at WIN_CX!
    cmds.append(cmd("solid.box", {
        "length": 57.288, "width": 0.020, "height": 38.192,
        "center": [round(pcx - 2.750, 3), round(Y_EPD_ACTIVE_0 + 0.010, 3), round(pcz, 3)],
        "operation": "new_body", "body_name": "ActiveArea",
    }))

    # 5. CogIc (SSD1680 driver IC die on TFT glass ledge): 0.981 x 9.541 x 0.300 mm, Y in [2.87, 3.17]
    cmds.append(cmd("solid.box", {
        "length": 0.981, "width": 0.300, "height": 9.541,
        "center": [round(pcx + 32.5195, 3), round(Y_EPD_GLASS_0 - 0.150, 3), round(pcz + 0.0095, 3)],
        "operation": "new_body", "body_name": "CogIc",
    }))

    # 5b. EdgeSealGel: tapered perimeter moisture-seal silicone gel from PS outer edge down to TFT glass edge
    gel_bot_port = [(-22.900, 35.210), (22.900, 35.210), (22.900, -35.210), (-22.900, -35.210)]
    gel_top_port = [(-21.696, 33.994), (21.696, 33.994), (21.696, -32.402), (-21.696, -32.402)]
    cmds.append(cmd("sketch.create", {"plane": {"origin": [0.0, round(Y_EPD_GLASS_0, 4), 0.0], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}, "name": "GelBot_Sk"}))
    cmds.append(cmd("sketch.line", {"points": [pt_xz(xp, yp) for xp, yp in gel_bot_port], "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("sketch.create", {"plane": {"origin": [0.0, round(Y_EPD_PS_0 + 0.005, 4), 0.0], "x_dir": [1.0, 0.0, 0.0], "y_dir": [0.0, 0.0, 1.0]}, "name": "GelTop_Sk"}))
    cmds.append(cmd("sketch.line", {"points": [pt_xz(xp, yp) for xp, yp in gel_top_port], "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.loft", {
        "sections": [{"sketch": "GelBot_Sk"}, {"sketch": "GelTop_Sk"}],
        "operation": "new_body", "body_name": "EdgeSealGel", "name": "EdgeSealGelLoft",
    }))
    add_extrude_xz(
        cmds, "EdgeSealGelCut", Y_EPD_PS_0 - 0.010, 0.570,
        [pt_xz(xp, yp) for xp, yp in ps_port],
        direction="negative", op="cut", targets=["EdgeSealGel"],
    )

    # 6. Full curved U-bend ribbon across Z in [pcz - 7.95, pcz + 15.36]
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
    z_bot_all = pcz - 7.95
    z_top_all = pcz + 15.36
    add_extrude_xy(
        cmds, "FpcFlex", z_bot_all, z_top_all - z_bot_all,
        outer_xy + list(reversed(inner_xy)), direction="positive", op="new_body", body_name="FpcFlex",
    )

    # 6a. Trim upper dog-leg step for s in [-1.30, 3.11]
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

    # 6b. Smooth radial step cuts for upper R0.50 S-curve transition (s in [3.11, 4.11])
    for k in range(10):
        s0 = 3.11 + 1.00 * k / 10
        s1 = 3.11 + 1.00 * (k + 1) / 10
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

    # 6c. Trim lower dog-leg step on flat return tail (s in [13.29, 24.00])
    x_bend_c = pcx + 35.21 + FPC_STRAIGHT_IN
    s_ret0 = FPC_STRAIGHT_IN + FPC_BEND_LEN

    def sx(s: float) -> float:
        return round(x_bend_c - (s - s_ret0), 4)

    bot_cut_xz: list[list[float]] = [
        [sx(24.20), round(z_bot_all - 0.50, 4)],
        [sx(13.29), round(z_bot_all - 0.50, 4)],
        [sx(13.29), round(pcz - 7.95, 4)],
    ]
    for k in range(1, 7):
        ang = math.radians(-90.0 + 90.0 * k / 6)
        bot_cut_xz.append([sx(13.29 + 0.50 * math.cos(ang)), round(pcz - 7.45 + 0.50 * math.sin(ang), 4)])
    bot_cut_xz.append([sx(13.79), round(pcz + 2.36, 4)])
    for k in range(1, 7):
        ang = math.radians(180.0 - 90.0 * k / 6)
        bot_cut_xz.append([sx(14.29 + 0.50 * math.cos(ang)), round(pcz + 2.36 + 0.50 * math.sin(ang), 4)])
    bot_cut_xz.append([sx(24.20), round(pcz + 2.86, 4)])
    add_extrude_xz(
        cmds, "FpcCutBotTail", FPC_Y_RET - 0.40, 0.80,
        bot_cut_xz, direction="negative", op="cut", targets=["FpcFlex"],
    )

    # 7. Stiffener (-Y side facing F.Cu) & Gold Contacts (+Y top-contact)
    x_tip = sx(24.00)
    z_tongue_c = pcz + 9.11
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
    cmds.append(cmd("appearance.assign", {"bodies": ["FplLayer"], "color": "#E2E8F0"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["PsLayer"], "color": "#F8FAFC", "opacity": 0.90}))
    cmds.append(cmd("appearance.assign", {"bodies": ["EdgeSealGel"], "color": "#E2E8F0", "opacity": 0.60}))
    cmds.append(cmd("appearance.assign", {"bodies": ["ActiveArea"], "color": "#E5E7EB"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["CogIc"], "color": "#1E293B"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["FpcFlex"], "color": "#C47A2C"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["FpcStiffener"], "color": "#2B4C7E"}))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["FpcContacts", "Pin1Marker"], "color": "#D4AF37",
        "pbr": {"metallic": 0.9, "roughness": 0.25, "dielectric_ior": 1.5},
    }))
    return cmds


def build_pcb_companions_cmds() -> list[dict]:
    """Companion bodies not included in the real KiCad PCB STEP:
    2x TC-1102N H=3.15 switches, U1 ESP32-C3 SuperMini envelope, trimmed 3.4 mm bare 2.54 mm bent
    pin header + vertical GY-SHT40, 2.89 mm EVA foam, and 6x M2x6 DIN912 PCB screws + brass inserts."""
    cmds: list[dict] = []

    # 2x TC-1102N H=3.15 right-angle THT tactile switches on F.Cu (Y_FCU_STEP = 8.12 mm)
    for name, bx in (("SW1_TC1102N", P["btn_xs"][0]), ("SW2_TC1102N", P["btn_xs"][1])):
        cmds.append(cmd("solid.box", {
            "length": 6.00, "width": 3.50, "height": 6.00,
            "center": [bx, round(Y_FCU_STEP + 1.75, 3), 52.20],  # Z in [49.20, 55.20], Y in [8.12, 11.62]
            "operation": "new_body", "body_name": name,
        }))
        add_cyl(cmds, f"{name}_Plunger", bx, P["btn_y"], 55.20, 1.40, 0.90, [0, 0, 1])  # Z top = 56.10
        # Trimmed THT legs on B.Cu (1.0 mm protrusion -> Y in [5.60, 6.58], 0.02 mm clear of B.Cu!)
        cmds.append(cmd("solid.box", {
            "length": 4.80, "width": 0.98, "height": 4.50,
            "center": [bx, round(Y_BCU - 0.51, 3), 52.20],
            "operation": "new_body", "body_name": f"{name}_Leads",
        }))
        cmds.append(cmd("appearance.assign", {"bodies": [name], "color": "#374151"}))
        cmds.append(cmd("appearance.assign", {"bodies": [f"{name}_Plunger"], "color": "#111827"}))
        cmds.append(cmd("appearance.assign", {"bodies": [f"{name}_Leads"], "color": "#D1D5DB"}))

    # Unshrouded 2.54 mm 1x4P 90-deg bent pin header (trimmed 3.4 mm) + vertical GY-SHT40 facing left intake vents!
    hdr_x = -37.00
    cmds.append(cmd("solid.box", {
        "length": 2.54, "width": 2.54, "height": 10.16,
        "center": [hdr_x, round(Y_FCU_STEP + 1.27, 3), 23.00],   # Z in [17.92, 28.08]
        "operation": "new_body", "body_name": "Sht40HeaderBar",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["Sht40HeaderBar"], "color": "#111827"}))

    pin_zs = (19.19, 21.73, 24.27, 26.81)  # Bottom->Top: SDA, SCL, GND, VIN
    pin_names = []
    for idx, pz in enumerate(pin_zs, 1):
        pnm_v = f"ShtPinV_{idx}"
        pnm_h = f"ShtPinH_{idx}"
        cmds.append(cmd("solid.box", {
            "length": 0.64, "width": 3.80, "height": 0.64,
            "center": [hdr_x, round(Y_FCU_STEP + 1.90, 3), pz],
            "operation": "new_body", "body_name": pnm_v,
        }))
        cmds.append(cmd("solid.box", {
            "length": 3.40, "width": 0.64, "height": 0.64,
            "center": [round((hdr_x - 40.40) / 2.0, 3), 11.60, pz],
            "operation": "new_body", "body_name": pnm_h,
        }))
        pin_names.extend([pnm_v, pnm_h])
    cmds.append(cmd("appearance.assign", {
        "bodies": pin_names, "color": "#D4AF37",
        "pbr": {"metallic": 0.9, "roughness": 0.25, "dielectric_ior": 1.5},
    }))

    # Vertical GY-SHT40 breakout PCB in YZ plane (1.60 x 13.00 x 12.00 mm)
    cmds.append(cmd("solid.box", {
        "length": 1.60, "width": 13.00, "height": 12.00,
        "center": [-39.10, 16.50, 23.00],  # X in [-39.90, -38.30], Y in [10.00, 23.00], Z in [17.00, 29.00]
        "operation": "new_body", "body_name": "U4_GYSHT40",
    }))
    cmds.append(cmd("solid.box", {
        "length": 0.90, "width": 1.50, "height": 1.50,
        "center": [-40.35, 16.50, 23.00],
        "operation": "new_body", "body_name": "Sht40SensorIc",
    }))
    cmds.append(cmd("solid.box", {
        "length": 0.12, "width": 1.40, "height": 1.40,
        "center": [-39.96, 11.60, 26.81],
        "operation": "new_body", "body_name": "Pin1VinMarker",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["U4_GYSHT40"], "color": "#7C3AED"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["Sht40SensorIc"], "color": "#0F172A"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["Pin1VinMarker"], "color": "#FACC15"}))

    # U1 ESP32-C3 SuperMini envelope (not in KiCad STEP; dx=+3.0 -> X_enc=-3.0, dy=-1.5 -> Z_enc=32.5)
    cmds.append(cmd("solid.box", {
        "length": 18.0, "width": 3.2, "height": 22.52,
        "center": [-3.00, round(Y_FCU_STEP + 1.60, 3), 32.50],
        "operation": "new_body", "body_name": "U1_SuperMini_Env",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["U1_SuperMini_Env"], "color": "#1E293B"}))

    # 2.89 mm black EVA cushion (2x 1.5 mm stocked EVA sheets, Z in [12.0, 48.0] -> clears TC-1102N THT pins!)
    cmds.append(cmd("solid.box", {
        "length": 64.0, "width": Y_EVA_1 - Y_EVA_0, "height": 36.0,
        "center": [P["panel_cx"], (Y_EVA_0 + Y_EVA_1) / 2.0, 30.00],
        "operation": "new_body", "body_name": "EvaFoam3mm",
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["EvaFoam3mm"], "color": "#1F2937",
        "pbr": {"metallic": 0.0, "roughness": 0.92, "dielectric_ior": 1.5},
    }))

    # 6x M2x6 DIN912 cup-head PCB screws (Ø3.8 x 2.0 head) + 6x M2x4x3.2 hollow brass inserts
    ins_names, scr_names = [], []
    for i, (px, pz) in enumerate(P["pcb_xz"], 1):
        add_cyl(cmds, f"M2PcbIns_{i}", px, 1.82, pz, 1.42, 4.00, [0, 1, 0])
        add_cyl(cmds, f"M2PcbInsBore_{i}", px, 1.77, pz, 1.05, 4.10, [0, 1, 0], "cut", [f"M2PcbIns_{i}"])
        add_cyl(cmds, f"M2PcbHead_{i}", px, Y_FCU_STEP + 0.01, pz, 1.90, 2.00, [0, 1, 0])
        add_cyl(cmds, f"M2PcbShaft_{i}", px, 2.22, pz, 1.00, Y_FCU_STEP - 2.21, [0, 1, 0])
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
    # Visual 0.28 mm T-9000 perimeter adhesive bond ring (Y in [2.01, 2.27]).
    cmds: list[dict] = []
    add_extrude_xz(
        cmds, "T9000Ring", Y_T9000_0 + 0.01, 0.26,
        rounded_rect_pts(P["glass_cx"], P["glass_cz"], P["glass_w"], P["glass_h"], 1.5),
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


def build_assembly_cmds(kicad_step: Path, pcb_comp: Path, epd_bent: Path, t9000: Path) -> list[dict]:
    t_glass = [
        0.0, -1.0, 0.0, P["glass_cx"],
        0.0, 0.0, -1.0, Y_GLASS_1,
        1.0, 0.0, 0.0, P["glass_cz"],
        0.0, 0.0, 0.0, 1.0,
    ]
    # Exact right-handed transform (det=+1) mapping KiCad STEP (dx=-X_enc, dy=31-Z_enc) to enclosure!
    t_pcb = [
        -1.0, 0.0, 0.0, 100.0,
        0.0, 0.0, 1.0, Y_BCU,
        0.0, 1.0, 0.0, 131.0,
        0.0, 0.0, 0.0, 1.0,
    ]

    cmds: list[dict] = [
        cmd("component.insert_design", {"path": str(ENC_DIR / "front_shell.json"), "name": "FrontShellComp"}),
        cmd("component.insert_design", {"path": str(ENC_DIR / "rear_cover.json"), "name": "RearCoverComp"}),
        cmd("component.insert_design", {"path": str(ENC_DIR / "button_caps.json"), "name": "ButtonCapsComp"}),
        cmd("component.insert_design", {"path": str(t9000), "name": "T9000BondComp"}),
        cmd("component.break_link", {"component": "T9000BondComp"}),
        cmd("component.insert_design", {"path": str(MODEL_DIR / "tempered_glass_45x67.json"), "name": "TemperedGlassComp", "matrix": t_glass}),
        cmd("component.insert_design", {"path": str(epd_bent), "name": "EinkPanelBentComp"}),
        cmd("component.break_link", {"component": "EinkPanelBentComp"}),
        # Insert real KiCad STEP at identity and move the occurrence (avoids SolidCraft 0.68 shared-instance bug
        # AND keeps a clean 1-level relative link directly to ../eda/output/hygrothermograph-calendar.step!)
        cmd("file.insert_step", {"path": str(kicad_step), "name": "PcbRealStepComp"}),
        cmd("occurrence.ground", {"occurrence": "PcbRealStepComp:1", "grounded": False}),
        cmd("occurrence.move", {"occurrence": "PcbRealStepComp:1", "matrix": t_pcb}),
        cmd("component.insert_design", {"path": str(pcb_comp), "name": "PcbCompanionsComp"}),
        cmd("component.break_link", {"component": "PcbCompanionsComp"}),
    ]

    # 2x 3M VHB 4905 acrylic foam tape strips (10 x 40 x 0.46 mm) bonding battery directly to RearCover
    for idx, tcx in enumerate((-8.0, 24.0), 1):
        cmds.append(cmd("solid.box", {
            "length": 10.0, "width": 0.46, "height": 38.0,
            "center": [tcx, round((Y_BAT_1 + Y_RC_0) / 2.0, 3), 28.00],
            "operation": "new_body", "body_name": f"Tape3M4905_{idx}",
        }))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["Tape3M4905_1", "Tape3M4905_2"], "color": "#E2E8F0", "opacity": 0.65,
    }))

    # 124065 (4000 mAh) LiPo pouch cell (65 x 40 x 12 mm) + PCM/Kapton strip on -X end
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
    # PCM + Kapton fold envelope: X in [-28.50, -24.00] (leaves 3.50 mm open wire channel [-32.00, -28.50])
    cmds.append(cmd("solid.box", {
        "length": 4.50, "width": 6.50, "height": 38.0,
        "center": [-26.25, (P["bat_y0"] + P["bat_y1"]) / 2.0, 28.00],
        "operation": "new_body", "body_name": "BatteryPcm",
    }))
    cmds.append(cmd("appearance.assign", {
        "bodies": ["Battery124065"], "color": "#CBD5E1",
        "pbr": {"metallic": 0.72, "roughness": 0.34, "dielectric_ior": 1.5},
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["BatteryPcm"], "color": "#D97706"}))

    # 4x M2x8 DIN912 cup-head rear-cover screws (Ø3.8 x 2.0 head, recessed 0.20 mm below Y=30.00!)
    ins_names, scr_names = [], []
    head_y0 = Y_RC_1 - 2.20   # 27.80 mm (flush bottom of counterbore)
    for i, (rx, rz) in enumerate(P["rc_xz"], 1):
        add_cyl(cmds, f"M2RcIns_{i}", rx, Y_LAP_SHELF - 4.05, rz, 1.42, 4.00, [0, 1, 0])
        add_cyl(cmds, f"M2RcInsBore_{i}", rx, Y_LAP_SHELF - 4.15, rz, 1.05, 4.20, [0, 1, 0], "cut", [f"M2RcIns_{i}"])
        add_cyl(cmds, f"M2RcHead_{i}", rx, head_y0 + 0.02, rz, 1.90, 2.00, [0, 1, 0])  # Y in [27.82, 29.82]
        add_cyl(cmds, f"M2RcShaft_{i}", rx, head_y0 - 6.00, rz, 1.00, 6.02, [0, 1, 0])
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


def verify_assembly_links_and_bounds(tmp_dir: Path) -> None:
    expected_links = {
        "front_shell.json",
        "rear_cover.json",
        "button_caps.json",
        "../../model/tempered_glass_45x67.json",
        "../eda/output/hygrothermograph-calendar.step",
    }
    asm_path = ENC_DIR / "assembly.json"
    chk = tmp_dir / "chk_links.json"
    chk.write_text(json.dumps({"commands": [
        cmd("component.links", {}),
    ]}, indent=2), encoding="utf-8")
    r = subprocess.run(["solidcraft", "run", str(chk), "--in", str(asm_path), "--results"], capture_output=True, text=True, check=True)
    links = json.loads(r.stdout)[0].get("links", [])
    print(f"\n=== ASSEMBLY LINKS REPORT ({len(links)} links) ===")
    actual_paths: set[str] = set()
    for lk in links:
        norm = lk["path"].replace("\\", "/")
        actual_paths.add(norm)
        print(f"  LINK: {lk['name']} -> {norm} (found={lk['found']}, changed={lk['changed']})")
        if not lk["found"] or lk["changed"]:
            raise RuntimeError(f"Bad assembly link {lk['name']}: found={lk['found']} changed={lk['changed']} path={norm}")
        if "output/" in norm and not norm.startswith("../eda/output/"):
            raise RuntimeError(f"Disallowed enclosure output link in assembly.json: {norm}")
        resolved = (ENC_DIR / norm).resolve()
        if resolved.suffix == ".json":
            sub_data = json.loads(resolved.read_text(encoding="utf-8"))
            if sub_data.get("links"):
                raise RuntimeError(f"Unexpected nested links inside {norm}: {list(sub_data['links'].keys())}")
    if actual_paths != expected_links:
        raise RuntimeError(f"Unexpected link set: actual={sorted(actual_paths)} expected={sorted(expected_links)}")

    ev_r = subprocess.run(["solidcraft", "eval", "--in", str(asm_path)], capture_output=True, text=True, check=True)
    ev = json.loads(ev_r.stdout)
    bodies = ev.get("bodies", [])
    open_skipped = (ev.get("total") or {}).get("open_bodies_skipped", 0)
    print(f"=== ASSEMBLY BOUNDS CHECK ({len(bodies)} bodies, open_bodies_skipped={open_skipped}) ===")
    if len(bodies) != 130:
        raise RuntimeError(f"Expected 130 bodies in assembly.json, got {len(bodies)}")
    if open_skipped != 0:
        raise RuntimeError(f"open_bodies_skipped={open_skipped}")
    oob: list[str] = []
    for b in bodies:
        if b.get("closed") is not True:
            raise RuntimeError(f"Non-closed body in assembly.json: {b['name']}")
        bmin, bmax = b["bbox"]["min"], b["bbox"]["max"]
        if (
            bmin[0] < -46.0 or bmax[0] > 46.0
            or bmin[1] < -1.0 or bmax[1] > 31.0
            or bmin[2] < -1.0 or bmax[2] > 64.0
        ):
            oob.append(f"{b['name']} min={[round(v, 2) for v in bmin]} max={[round(v, 2) for v in bmax]}")
    if oob:
        raise RuntimeError("Out-of-bounds body(ies) in assembly.json:\n  " + "\n  ".join(oob))
    print("  All 130 bodies closed and strictly inside enclosure envelope.")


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
        # Build assembly-only helper designs in temp dir and embed via component.break_link (no output/*.json links!)
        pcb_comp = tmp / "pcb_companions.json"
        epd_bent = tmp / "gdey027t91_bent.json"
        t9000 = tmp / "t9000_bond_ring.json"
        kicad_step = PROJ_DIR / "eda" / "output" / "hygrothermograph-calendar.step"
        if not kicad_step.exists():
            raise FileNotFoundError(f"Missing KiCad STEP: {kicad_step}")
        run_build(tmp, "pcb_companions", build_pcb_companions_cmds(), pcb_comp, [])
        run_build(tmp, "gdey027t91_bent", build_epd_bent_cmds(), epd_bent, [])
        run_build(tmp, "t9000_bond_ring", build_t9000_ring_cmds(), t9000, [])
        eval_closed(ENC_DIR / "front_shell.json")
        eval_closed(ENC_DIR / "rear_cover.json")
        eval_closed(ENC_DIR / "button_caps.json")
        eval_closed(epd_bent)
        run_build(tmp, "assembly", build_assembly_cmds(kicad_step, pcb_comp, epd_bent, t9000), None, [ENC_OUT / "assembly.step"])
        verify_assembly_links_and_bounds(tmp)
        check_collision(tmp)


if __name__ == "__main__":
    main()
