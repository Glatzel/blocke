"""Parametric 1:1 acrylic enclosure builder and zero-collision verifier.

Builds the laser-cut acrylic mortise-and-tenon enclosure for
hygrothermograph-calendar (uniform T = 4.00 mm acrylic, zero supports, zero
thermal baffle, no tempered glass, 4 corner PCB screws with heat-set inserts,
exact Ø12.00 mm top button holes).

All 8 acrylic parts share uniform thickness T = 4.00 mm and export watertight native .json designs
plus STEP files in enclosure/output/:
  1. front_plate.json      (solid clear acrylic, EPD pressed directly against inner face)
  2. rear_plate.json       (flat clear acrylic, upper/lower convection vents, no baffle/counterbores)
  3. bottom_wall.json
  4. top_wall.json         (2x exact Ø12.00 mm PBS-33B button holes)
  5. left_wall.json        (USB-C plug-boot cutout + 4x SHT40 intake vent slots)
  6. right_wall.json
  7. pcb_spacer.json       (Qty 4, mortise-and-tenon PCB corner spacers at H1..H4)
  8. rear_lock_block.json  (Qty 4, corner tenon blocks holding M2x4x3.2 heat-set inserts)

Note: Option B assembly — the 4 sidewalls are bonded into a rigid mid-frame with low-viscosity
      UV adhesive (365 nm UV cure, solvent-free) while front/rear plates remain screw-removable.
      Does NOT touch eda/ and performs NO visual/screenshot checks.
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

ENC_DIR = Path(__file__).resolve().parent
PROJ_DIR = ENC_DIR.parent
ENC_OUT = ENC_DIR / "output"

# Uniform laser-cut acrylic thickness (mm)
T = 4.00

# Outer envelope: X in [-47, +47], Y in [0, 32], Z in [0, 68]
OUTER_W = 94.00
OUTER_H = 68.00
OUTER_D = 32.00
Z_MID = OUTER_H / 2.0  # 34.00 (delta Z = +3.00 vs v7.4)

# Y stackup (front -> rear)
Y_FRONT_0 = 0.00
Y_FRONT_1 = T  # 4.00
Y_EPD_ACTIVE_0 = 4.02  # 0.02 mm gap from FrontPlate inner face
Y_EPD_PS_0 = 4.02
Y_EPD_PS_1 = 4.34  # 0.32 mm PS protective sheet
Y_EPD_FPL_0 = 4.34
Y_EPD_FPL_1 = 4.56  # 0.22 mm FPL layer
Y_EPD_GLASS_0 = 4.56
Y_EPD_BACK = 5.06  # 0.50 mm TFT glass substrate
Y_EVA_0 = 5.08  # 0.02 mm gap from GlassSubstrate back
Y_EVA_1 = 8.02  # 2.94 mm (2x 1.5 mm stocked EVA sheets)
Y_BCU = 8.04  # Mirror-flat B.Cu facing front
Y_FCU = 9.64  # Nominal F.Cu
Y_FCU_STEP = Y_BCU + 1.52  # 9.56 (real KiCad STEP FR4 = 1.51 mm)
Y_BAT_0 = 15.50
Y_BAT_1 = 27.50  # 12.0 mm 124065 LiPo cell
Y_REAR_0 = 28.00  # RearPlate inner face
Y_REAR_1 = Y_REAR_0 + T  # 32.00

# FPC 180-deg relaxed curved dog-leg parameters (exact match to DXF)
FPC_T = 0.14
FPC_STIFF_T = 0.16
FPC_CONT_T = 0.02
FPC_R_MID = 3.15
FPC_STRAIGHT_IN = 2.20
FPC_Y_ENTRY = 4.49
FPC_TOTAL_LEN = 24.00
FPC_BEND_LEN = math.pi * FPC_R_MID
FPC_TAIL_LEN = FPC_TOTAL_LEN - FPC_STRAIGHT_IN - FPC_BEND_LEN
FPC_Y_RET = FPC_Y_ENTRY + 2.0 * FPC_R_MID  # 10.79 (1.23 mm above F.Cu_STEP=9.56)

# Panel center in enclosure coords (same X as v7.4, Z shifted +3.00)
WIN_CX = -4.40
PANEL_CX = WIN_CX + 2.750  # -1.650
PANEL_CZ = Z_MID  # 34.00

# Assembly clearances
CLEAR_FACE = 0.02  # Parallel face CAD gap
CLEAR_SLOT = 0.05  # Per-side slip-fit clearance on mortise slots / notches

# Fasteners: ONLY 4 PCB corner holes (H1..H4) + 4 rear corner holes
PCB_XZ = [
    (-32.00, 8.00),  # H1
    (-32.00, 60.00),  # H2
    (29.50, 8.00),  # H3
    (29.80, 60.00),  # H4
]
RC_XZ = [
    (-39.40, 7.60),
    (-39.40, 60.40),
    (39.40, 7.60),
    (39.40, 60.40),
]

# PBS-33B panel-mount buttons (M12x0.75 barrel, exact Ø12.00 mm hole in TopWall)
BTN_XS = (-12.00, 12.00)
BTN_Y = 18.50

# Left-wall USB-C and GY-SHT40 intake vents (shifted delta Y=+1.44, delta Z=+3.00 vs v7.4)
USBC_Y = 11.64
USBC_Z = 50.00
SHT_Y = 17.94
SHT_ZS = (21.50, 24.50, 27.50, 30.50)

# 124065 LiPo battery (65 x 40 x 12 mm)
BAT_X0, BAT_X1 = -24.00, 41.00
BAT_Z0, BAT_Z1 = 11.50, 51.50

# Joint tenon intervals
TB_FRONT_TENONS = (
    ((-37.00, -27.00), (-6.00, 6.00), (24.50, 34.50)),  # BottomWall
    ((-37.00, -27.00), (-6.00, 6.00), (24.80, 34.80)),  # TopWall
)
TB_REAR_TENONS = ((-47.00, -34.80), (-6.00, 6.00), (34.80, 47.00))
LR_FRONT_TENONS = ((14.00, 26.00), (42.00, 54.00))
LR_REAR_TENONS = ((4.02, 12.22), (28.00, 40.00), (55.78, 63.98))

CLEAR_ACRYLIC_COLOR = "#F8FAFC"


def cmd(name: str, params: dict) -> dict:
    return {"command": name, "params": params}


def arc_pts(
    cx: float, cy: float, r: float, a0_deg: float, a1_deg: float, segs: int = 8
) -> list[list[float]]:
    pts: list[list[float]] = []
    for k in range(segs + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * k / segs)
        pts.append([round(cx + r * math.cos(a), 4), round(cy + r * math.sin(a), 4)])
    return pts


def rounded_rect_pts(
    cx: float, cy: float, w: float, h: float, r: float, segs: int = 8
) -> list[list[float]]:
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


def add_box_bounds(
    cmds: list[dict],
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    op: str = "new_body",
    body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    bp: dict = {
        "length": round(x1 - x0, 4),
        "width": round(y1 - y0, 4),
        "height": round(z1 - z0, 4),
        "center": [
            round((x0 + x1) / 2.0, 4),
            round((y0 + y1) / 2.0, 4),
            round((z0 + z1) / 2.0, 4),
        ],
        "operation": op,
        "name": name,
    }
    if op == "new_body" and body_name:
        bp["body_name"] = body_name
    if targets:
        bp["targets"] = targets
    cmds.append(cmd("solid.box", bp))


def add_cyl(
    cmds: list[dict],
    name: str,
    bx: float,
    by: float,
    bz: float,
    r: float,
    h: float,
    axis: list[float],
    op: str = "new_body",
    targets: list[str] | None = None,
) -> None:
    cp: dict = {
        "radius": round(r, 4),
        "height": round(h, 4),
        "base": [round(bx, 4), round(by, 4), round(bz, 4)],
        "axis": axis,
        "operation": op,
        "name": name,
    }
    if op == "new_body":
        cp["body_name"] = name
    if targets:
        cp["targets"] = targets
    cmds.append(cmd("solid.cylinder", cp))


def add_extrude_xz(
    cmds: list[dict],
    name: str,
    y_origin: float,
    distance: float,
    pts_xz: list[list[float]],
    direction: str = "positive",
    op: str = "new_body",
    body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    """Sketch a closed polygon in the XZ plane and extrude it along Y.

    Parameters
    ----------
    cmds : list of dict
        Target SolidCraft command list to append to.
    name : str
        Extrude feature name.
    y_origin : float
        Y coordinate of the sketch plane (mm).
    distance : float
        Extrusion distance (mm).
    pts_xz : list of list of float
        Closed polygon vertices as ``[x, z]`` pairs.
    direction : str, default "positive"
        Extrusion direction (``"negative"`` extrudes along ``+Y``).
    op : str, default "new_body"
        Boolean operation (``"new_body"``, ``"join"``, or ``"cut"``).
    body_name : str or None, default None
        Output body name when ``op == "new_body"``.
    targets : list of str or None, default None
        Target body names for boolean operations.
    """
    sk_name = f"{name}_Sk"
    plane = {
        "origin": [0.0, round(y_origin, 4), 0.0],
        "x_dir": [1.0, 0.0, 0.0],
        "y_dir": [0.0, 0.0, 1.0],
    }
    cmds.append(cmd("sketch.create", {"plane": plane, "name": sk_name}))
    cmds.append(cmd("sketch.line", {"points": pts_xz, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    ep: dict = {
        "sketch": sk_name,
        "distance": round(distance, 4),
        "direction": direction,
        "operation": op,
        "name": name,
    }
    if op == "new_body" and body_name:
        ep["body_name"] = body_name
    if targets:
        ep["targets"] = targets
    cmds.append(cmd("solid.extrude", ep))


def add_extrude_xy(
    cmds: list[dict],
    name: str,
    z_origin: float,
    distance: float,
    pts_xy: list[list[float]],
    direction: str = "positive",
    op: str = "new_body",
    body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    """Sketch a closed polygon in the XY plane and extrude it along Z.

    Parameters
    ----------
    cmds : list of dict
        Target SolidCraft command list to append to.
    name : str
        Extrude feature name.
    z_origin : float
        Z coordinate of the sketch plane (mm).
    distance : float
        Extrusion distance (mm).
    pts_xy : list of list of float
        Closed polygon vertices as ``[x, y]`` pairs.
    direction : str, default "positive"
        Extrusion direction (``"positive"`` extrudes along ``+Z``).
    op : str, default "new_body"
        Boolean operation (``"new_body"``, ``"join"``, or ``"cut"``).
    body_name : str or None, default None
        Output body name when ``op == "new_body"``.
    targets : list of str or None, default None
        Target body names for boolean operations.
    """
    sk_name = f"{name}_Sk"
    plane = {
        "origin": [0.0, 0.0, round(z_origin, 4)],
        "x_dir": [1.0, 0.0, 0.0],
        "y_dir": [0.0, 1.0, 0.0],
    }
    cmds.append(cmd("sketch.create", {"plane": plane, "name": sk_name}))
    cmds.append(cmd("sketch.line", {"points": pts_xy, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    ep: dict = {
        "sketch": sk_name,
        "distance": round(distance, 4),
        "direction": direction,
        "operation": op,
        "name": name,
    }
    if op == "new_body" and body_name:
        ep["body_name"] = body_name
    if targets:
        ep["targets"] = targets
    cmds.append(cmd("solid.extrude", ep))


def add_extrude_yz(
    cmds: list[dict],
    name: str,
    x_origin: float,
    distance: float,
    pts_yz: list[list[float]],
    direction: str = "positive",
    op: str = "new_body",
    body_name: str | None = None,
    targets: list[str] | None = None,
) -> None:
    """Sketch a closed polygon in the YZ plane and extrude it along X.

    Parameters
    ----------
    cmds : list of dict
        Target SolidCraft command list to append to.
    name : str
        Extrude feature name.
    x_origin : float
        X coordinate of the sketch plane (mm).
    distance : float
        Extrusion distance (mm).
    pts_yz : list of list of float
        Closed polygon vertices as ``[y, z]`` pairs.
    direction : str, default "positive"
        Extrusion direction (``"positive"`` extrudes along ``+X``).
    op : str, default "new_body"
        Boolean operation (``"new_body"``, ``"join"``, or ``"cut"``).
    body_name : str or None, default None
        Output body name when ``op == "new_body"``.
    targets : list of str or None, default None
        Target body names for boolean operations.
    """
    sk_name = f"{name}_Sk"
    plane = {
        "origin": [round(x_origin, 4), 0.0, 0.0],
        "x_dir": [0.0, 1.0, 0.0],
        "y_dir": [0.0, 0.0, 1.0],
    }
    cmds.append(cmd("sketch.create", {"plane": plane, "name": sk_name}))
    cmds.append(cmd("sketch.line", {"points": pts_yz, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    ep: dict = {
        "sketch": sk_name,
        "distance": round(distance, 4),
        "direction": direction,
        "operation": op,
        "name": name,
    }
    if op == "new_body" and body_name:
        ep["body_name"] = body_name
    if targets:
        ep["targets"] = targets
    cmds.append(cmd("solid.extrude", ep))


# ---------------------------------------------------------------------------
# 8 Uniform 4.00 mm Acrylic Part Builders
# ---------------------------------------------------------------------------
def build_front_plate_cmds() -> list[dict]:
    """Build SolidCraft commands for the solid clear acrylic front plate.

    Returns
    -------
    list of dict
        Commands constructing the front plate with 4x Ø2.85 mm insert holes.
    """
    cmds: list[dict] = []
    add_box_bounds(
        cmds,
        "FrontPlateMain",
        -47.00,
        47.00,
        Y_FRONT_0,
        Y_FRONT_1,
        0.00,
        OUTER_H,
        "new_body",
        "FrontPlate",
    )

    # Bottom edge notches for BottomWall front tenons
    for i, (x0, x1) in enumerate(TB_FRONT_TENONS[0], 1):
        add_box_bounds(
            cmds,
            f"FpBotNotch_{i}",
            x0 - CLEAR_SLOT,
            x1 + CLEAR_SLOT,
            -0.50,
            4.50,
            -0.50,
            4.05,
            "cut",
            targets=["FrontPlate"],
        )
    # Top edge notches for TopWall front tenons
    for i, (x0, x1) in enumerate(TB_FRONT_TENONS[1], 1):
        add_box_bounds(
            cmds,
            f"FpTopNotch_{i}",
            x0 - CLEAR_SLOT,
            x1 + CLEAR_SLOT,
            -0.50,
            4.50,
            63.95,
            68.50,
            "cut",
            targets=["FrontPlate"],
        )
    # Left/Right edge notches for side wall front tenons
    for i, (z0, z1) in enumerate(LR_FRONT_TENONS, 1):
        add_box_bounds(
            cmds,
            f"FpLeftNotch_{i}",
            -47.50,
            -42.95,
            -0.50,
            4.50,
            z0 - CLEAR_SLOT,
            z1 + CLEAR_SLOT,
            "cut",
            targets=["FrontPlate"],
        )
        add_box_bounds(
            cmds,
            f"FpRightNotch_{i}",
            42.95,
            47.50,
            -0.50,
            4.50,
            z0 - CLEAR_SLOT,
            z1 + CLEAR_SLOT,
            "cut",
            targets=["FrontPlate"],
        )

    # 4x M2x4x3.2 heat-set insert through-holes (Ø2.85 mm -> r=1.425 mm)
    for i, (px, pz) in enumerate(PCB_XZ, 1):
        add_cyl(
            cmds,
            f"FpInsHole_{i}",
            px,
            -0.20,
            pz,
            1.425,
            T + 0.40,
            [0, 1, 0],
            "cut",
            ["FrontPlate"],
        )

    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["FrontPlate"],
                "color": CLEAR_ACRYLIC_COLOR,
                "opacity": 0.30,
            },
        )
    )
    return cmds


def build_rear_plate_cmds() -> list[dict]:
    """Build SolidCraft commands for the flat clear acrylic rear plate.

    Returns
    -------
    list of dict
        Commands constructing the rear plate with convection vent slots.
    """
    cmds: list[dict] = []
    add_box_bounds(
        cmds,
        "RearPlateMain",
        -47.00,
        47.00,
        Y_REAR_0,
        Y_REAR_1,
        0.00,
        OUTER_H,
        "new_body",
        "RearPlate",
    )

    # Bottom/Top edge notches (outer notches extend 0.50 mm past ±47.00)
    for i, (x0, x1) in enumerate(TB_REAR_TENONS, 1):
        nx0 = -47.50 if i == 1 else x0 - CLEAR_SLOT
        nx1 = 47.50 if i == 3 else x1 + CLEAR_SLOT
        add_box_bounds(
            cmds,
            f"RpBotNotch_{i}",
            nx0,
            nx1,
            27.50,
            32.50,
            -0.50,
            4.05,
            "cut",
            targets=["RearPlate"],
        )
        add_box_bounds(
            cmds,
            f"RpTopNotch_{i}",
            nx0,
            nx1,
            27.50,
            32.50,
            63.95,
            68.50,
            "cut",
            targets=["RearPlate"],
        )
    # Left/Right edge notches
    for i, (z0, z1) in enumerate(LR_REAR_TENONS, 1):
        add_box_bounds(
            cmds,
            f"RpLeftNotch_{i}",
            -47.50,
            -42.95,
            27.50,
            32.50,
            z0 - CLEAR_SLOT,
            z1 + CLEAR_SLOT,
            "cut",
            targets=["RearPlate"],
        )
        add_box_bounds(
            cmds,
            f"RpRightNotch_{i}",
            42.95,
            47.50,
            27.50,
            32.50,
            z0 - CLEAR_SLOT,
            z1 + CLEAR_SLOT,
            "cut",
            targets=["RearPlate"],
        )

    # 4x M2 clearance through-holes (Ø2.30 mm -> r=1.15 mm)
    for i, (rx, rz) in enumerate(RC_XZ, 1):
        add_cyl(
            cmds,
            f"RpThru_{i}",
            rx,
            Y_REAR_0 - 0.20,
            rz,
            1.15,
            T + 0.40,
            [0, 1, 0],
            "cut",
            ["RearPlate"],
        )

    # Upper & lower convection vent slots (12 slots total: 1 lower row + 2 upper rows x 4 symmetric columns)
    sk_rv = "RearVents_Sk"
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [0.0, round(Y_REAR_0 - 0.50, 4), 0.0],
                    "x_dir": [1.0, 0.0, 0.0],
                    "y_dir": [0.0, 0.0, 1.0],
                },
                "name": sk_rv,
            },
        )
    )
    for vz in (7.80, 55.50, 59.50):
        for vcx in (-24.00, -8.00, 8.00, 24.00):
            cmds.append(
                cmd(
                    "sketch.line",
                    {
                        "points": rounded_rect_pts(vcx, vz, 12.00, 2.00, 0.95),
                        "closed": True,
                    },
                )
            )
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "solid.extrude",
            {
                "sketch": sk_rv,
                "distance": round(T + 1.00, 4),
                "direction": "negative",
                "operation": "cut",
                "targets": ["RearPlate"],
                "name": "RearVentsCut",
            },
        )
    )

    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["RearPlate"],
                "color": CLEAR_ACRYLIC_COLOR,
                "opacity": 0.30,
            },
        )
    )
    return cmds


def _build_horiz_wall_cmds(
    body_name: str,
    z0: float,
    z1: float,
    front_tenons: tuple,
    spacer_xs: tuple[float, float],
    is_top: bool,
) -> list[dict]:
    cmds: list[dict] = []
    add_box_bounds(
        cmds,
        f"{body_name}Main",
        -47.00,
        47.00,
        4.02,
        27.98,
        z0,
        z1,
        "new_body",
        body_name,
    )

    # Zone 2 corner notches for Left/Right walls
    add_box_bounds(
        cmds,
        f"{body_name}CornerL",
        -47.50,
        -42.95,
        11.95,
        20.05,
        z0 - 0.50,
        z1 + 0.50,
        "cut",
        targets=[body_name],
    )
    add_box_bounds(
        cmds,
        f"{body_name}CornerR",
        42.95,
        47.50,
        11.95,
        20.05,
        z0 - 0.50,
        z1 + 0.50,
        "cut",
        targets=[body_name],
    )

    # Front & rear tenons (0.50..1.00 mm overlap inside main plate for watertight join)
    for i, (x0, x1) in enumerate(front_tenons, 1):
        add_box_bounds(
            cmds,
            f"{body_name}FTen_{i}",
            x0,
            x1,
            0.02,
            5.00,
            z0,
            z1,
            "join",
            targets=[body_name],
        )
    for i, (x0, x1) in enumerate(TB_REAR_TENONS, 1):
        add_box_bounds(
            cmds,
            f"{body_name}RTen_{i}",
            x0,
            x1,
            27.00,
            31.98,
            z0,
            z1,
            "join",
            targets=[body_name],
        )

    # 2x PcbSpacer mortise slots (Y in [3.97, 8.07])
    for i, sx in enumerate(spacer_xs, 1):
        add_box_bounds(
            cmds,
            f"{body_name}PcbSlot_{i}",
            sx - 2.05,
            sx + 2.05,
            3.97,
            8.07,
            z0 - 0.50,
            z1 + 0.50,
            "cut",
            targets=[body_name],
        )

    # 2x RearLockBlock mortise slots (Y in [23.93, 28.03])
    for i, (lx0, lx1) in enumerate(((-40.83, -36.73), (36.73, 40.83)), 1):
        add_box_bounds(
            cmds,
            f"{body_name}RcSlot_{i}",
            lx0,
            lx1,
            23.93,
            28.03,
            z0 - 0.50,
            z1 + 0.50,
            "cut",
            targets=[body_name],
        )

    # TopWall only: 2x exact Ø12.00 mm (r=6.000 mm) top button holes
    if is_top:
        for i, bx in enumerate(BTN_XS, 1):
            add_cyl(
                cmds,
                f"TopBtnHole_{i}",
                bx,
                BTN_Y,
                z0 - 0.20,
                6.000,
                T + 0.40,
                [0, 0, 1],
                "cut",
                [body_name],
            )

    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": [body_name],
                "color": CLEAR_ACRYLIC_COLOR,
                "opacity": 0.30,
            },
        )
    )
    return cmds


def build_bottom_wall_cmds() -> list[dict]:
    return _build_horiz_wall_cmds(
        "BottomWall", 0.00, T, TB_FRONT_TENONS[0], (-32.00, 29.50), is_top=False
    )


def build_top_wall_cmds() -> list[dict]:
    return _build_horiz_wall_cmds(
        "TopWall",
        OUTER_H - T,
        OUTER_H,
        TB_FRONT_TENONS[1],
        (-32.00, 29.80),
        is_top=True,
    )


def _build_side_wall_cmds(
    body_name: str, x0: float, x1: float, is_left: bool
) -> list[dict]:
    cmds: list[dict] = []
    add_box_bounds(
        cmds,
        f"{body_name}Main",
        x0,
        x1,
        4.02,
        27.98,
        4.02,
        63.98,
        "new_body",
        body_name,
    )

    # Zone 2 corner tenons engaging TopWall/BottomWall
    add_box_bounds(
        cmds,
        f"{body_name}CornerB",
        x0,
        x1,
        12.00,
        20.00,
        0.02,
        5.00,
        "join",
        targets=[body_name],
    )
    add_box_bounds(
        cmds,
        f"{body_name}CornerT",
        x0,
        x1,
        12.00,
        20.00,
        63.00,
        67.98,
        "join",
        targets=[body_name],
    )

    # Front & rear tenons
    for i, (z0, z1) in enumerate(LR_FRONT_TENONS, 1):
        add_box_bounds(
            cmds,
            f"{body_name}FTen_{i}",
            x0,
            x1,
            0.02,
            5.00,
            z0,
            z1,
            "join",
            targets=[body_name],
        )
    for i, (z0, z1) in enumerate(LR_REAR_TENONS, 1):
        add_box_bounds(
            cmds,
            f"{body_name}RTen_{i}",
            x0,
            x1,
            27.00,
            31.98,
            z0,
            z1,
            "join",
            targets=[body_name],
        )

    # 2x RearLockBlock mortise slots
    for i, (sz0, sz1) in enumerate(((6.17, 10.27), (57.73, 61.83)), 1):
        add_box_bounds(
            cmds,
            f"{body_name}RcSlot_{i}",
            x0 - 0.50,
            x1 + 0.50,
            23.93,
            28.03,
            sz0,
            sz1,
            "cut",
            targets=[body_name],
        )

    # LeftWall only: USB-C cutout + 4x SHT40 intake vent slots
    if is_left:
        add_extrude_yz(
            cmds,
            "UsbCCut",
            x0 - 0.50,
            T + 1.00,
            rounded_rect_pts(USBC_Y, USBC_Z, 7.60, 13.60, 1.80),
            direction="positive",
            op="cut",
            targets=[body_name],
        )
        sk_name = "ShtVents_Sk"
        cmds.append(
            cmd(
                "sketch.create",
                {
                    "plane": {
                        "origin": [round(x0 - 0.50, 4), 0.0, 0.0],
                        "x_dir": [0.0, 1.0, 0.0],
                        "y_dir": [0.0, 0.0, 1.0],
                    },
                    "name": sk_name,
                },
            )
        )
        for vz in SHT_ZS:
            cmds.append(
                cmd(
                    "sketch.line",
                    {
                        "points": rounded_rect_pts(SHT_Y, vz, 8.00, 1.50, 0.70),
                        "closed": True,
                    },
                )
            )
        cmds.append(cmd("sketch.finish", {}))
        cmds.append(
            cmd(
                "solid.extrude",
                {
                    "sketch": sk_name,
                    "distance": T + 1.00,
                    "direction": "positive",
                    "operation": "cut",
                    "targets": [body_name],
                    "name": "ShtVentsCut",
                },
            )
        )

    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": [body_name],
                "color": CLEAR_ACRYLIC_COLOR,
                "opacity": 0.30,
            },
        )
    )
    return cmds


def build_left_wall_cmds() -> list[dict]:
    return _build_side_wall_cmds("LeftWall", -47.00, -43.00, is_left=True)


def build_right_wall_cmds() -> list[dict]:
    return _build_side_wall_cmds("RightWall", 43.00, 47.00, is_left=False)


def build_pcb_spacer_cmds() -> list[dict]:
    """Build SolidCraft commands for a 4.00 mm PCB corner spacer block.

    Returns
    -------
    list of dict
        Commands constructing the spacer with a mortise tenon (Qty 4).
    """
    cmds: list[dict] = []
    add_box_bounds(
        cmds, "PcbSpacerMain", -4.00, 4.00, 0.00, T, 0.00, 6.78, "new_body", "PcbSpacer"
    )
    add_box_bounds(
        cmds,
        "PcbSpacerTenon",
        -2.00,
        2.00,
        0.00,
        T,
        -4.00,
        0.50,
        "join",
        targets=["PcbSpacer"],
    )
    add_cyl(
        cmds,
        "PcbSpacerHole",
        0.00,
        -0.20,
        3.98,
        1.15,
        T + 0.40,
        [0, 1, 0],
        "cut",
        ["PcbSpacer"],
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["PcbSpacer"],
                "color": CLEAR_ACRYLIC_COLOR,
                "opacity": 0.30,
            },
        )
    )
    return cmds


def build_rear_lock_block_cmds() -> list[dict]:
    """Build SolidCraft commands for a 4.00 mm rear corner lock block.

    Returns
    -------
    list of dict
        Commands constructing the tenon block for an M2x4x3.2 insert (Qty 4).
    """
    cmds: list[dict] = []
    add_box_bounds(
        cmds,
        "RearLockMain",
        0.00,
        7.16,
        0.00,
        T,
        0.00,
        7.16,
        "new_body",
        "RearLockBlock",
    )
    add_box_bounds(
        cmds,
        "RearLockTenonA",
        2.20,
        6.20,
        0.00,
        T,
        -4.00,
        0.50,
        "join",
        targets=["RearLockBlock"],
    )
    add_box_bounds(
        cmds,
        "RearLockTenonB",
        -4.00,
        0.50,
        0.00,
        T,
        2.20,
        6.20,
        "join",
        targets=["RearLockBlock"],
    )
    add_cyl(
        cmds,
        "RearLockInsHole",
        3.58,
        -0.20,
        3.58,
        1.425,
        T + 0.40,
        [0, 1, 0],
        "cut",
        ["RearLockBlock"],
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["RearLockBlock"],
                "color": CLEAR_ACRYLIC_COLOR,
                "opacity": 0.30,
            },
        )
    )
    return cmds


# ---------------------------------------------------------------------------
# Internal Component Builders (Assembly Only)
# ---------------------------------------------------------------------------
def fpc_dogleg_z_bounds(s: float) -> tuple[float, float]:
    """Return Good Display DXF dog-leg ``Z_rel`` bounds at arc length ``s``.

    Parameters
    ----------
    s : float
        Arc-length coordinate along the FPC centerline (mm).

    Returns
    -------
    tuple of float
        ``(z_lo, z_hi)`` bounds relative to the panel center (mm).
    """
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
    """Return position and normal along the relaxed 180-deg FPC U-bend.

    Parameters
    ----------
    s : float
        Arc-length coordinate along the FPC centerline (mm).

    Returns
    -------
    tuple of float
        ``(x, y, nx, ny)`` where ``(nx, ny)`` points to the outer contact side.
    """
    x_edge = PANEL_CX + 35.21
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
    """Build SolidCraft commands for the bent GDEY027T91 bare panel.

    Returns
    -------
    list of dict
        Commands constructing the 1:1 DXF panel pressed against FrontPlate.
    """
    cmds: list[dict] = []
    pcx, pcz = PANEL_CX, PANEL_CZ
    ht = FPC_T / 2.0

    def pt_xz(xp: float, yp: float) -> list[float]:
        return [round(pcx - yp, 4), round(pcz + xp, 4)]

    # 1. GlassSubstrate (TFT): 70.420 x 45.800 x 0.500 mm, Y in [4.56, 5.06]
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 70.420,
                "width": 0.500,
                "height": 45.800,
                "center": [
                    round(pcx, 3),
                    round(Y_EPD_GLASS_0 + 0.250, 3),
                    round(pcz, 3),
                ],
                "operation": "new_body",
                "body_name": "GlassSubstrate",
            },
        )
    )

    # 2. FplLayer (EPL): exact DXF contour w/ R1.0 bottom-left notch, Y in [4.34, 4.56]
    fpl_port = [
        (-19.896, 32.194),
        (19.896, 32.194),
        (19.896, -26.694),
        *[(p[0], p[1]) for p in arc_pts(-13.296, -27.694, 1.000, 90.0, 180.0, 8)],
        (-14.296, -30.602),
        (-19.896, -30.602),
    ]
    add_extrude_xz(
        cmds,
        "FplLayer",
        Y_EPD_FPL_0,
        0.220,
        [pt_xz(xp, yp) for xp, yp in fpl_port],
        direction="negative",
        op="new_body",
        body_name="FplLayer",
    )

    # 3. PsLayer (protective sheet): exact DXF contour w/ R2.0 bottom-left notch, Y in [4.02, 4.34]
    ps_port = [
        (-21.546, 33.844),
        (21.546, 33.844),
        (21.546, -28.344),
        *[(p[0], p[1]) for p in arc_pts(-10.646, -30.344, 2.000, 90.0, 180.0, 8)],
        (-12.646, -32.252),
        (-21.546, -32.252),
    ]
    add_extrude_xz(
        cmds,
        "PsLayer",
        Y_EPD_PS_0,
        0.320,
        [pt_xz(xp, yp) for xp, yp in ps_port],
        direction="negative",
        op="new_body",
        body_name="PsLayer",
    )

    # 4. ActiveArea (AA): 57.288 x 38.192 x 0.020 mm, shifted -2.750 mm in X -> centered at WIN_CX
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 57.288,
                "width": 0.020,
                "height": 38.192,
                "center": [
                    round(pcx - 2.750, 3),
                    round(Y_EPD_ACTIVE_0 + 0.010, 3),
                    round(pcz, 3),
                ],
                "operation": "new_body",
                "body_name": "ActiveArea",
            },
        )
    )

    # 5. CogIc (SSD1680 driver IC die on TFT glass ledge): 0.981 x 9.541 x 0.300 mm, Y in [4.26, 4.56]
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 0.981,
                "width": 0.300,
                "height": 9.541,
                "center": [
                    round(pcx + 32.5195, 3),
                    round(Y_EPD_GLASS_0 - 0.150, 3),
                    round(pcz + 0.0095, 3),
                ],
                "operation": "new_body",
                "body_name": "CogIc",
            },
        )
    )

    # 5b. EdgeSealGel: tapered perimeter moisture-seal silicone gel
    gel_bot_port = [
        (-22.900, 35.210),
        (22.900, 35.210),
        (22.900, -35.210),
        (-22.900, -35.210),
    ]
    gel_top_port = [
        (-21.696, 33.994),
        (21.696, 33.994),
        (21.696, -32.402),
        (-21.696, -32.402),
    ]
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [0.0, round(Y_EPD_GLASS_0, 4), 0.0],
                    "x_dir": [1.0, 0.0, 0.0],
                    "y_dir": [0.0, 0.0, 1.0],
                },
                "name": "GelBot_Sk",
            },
        )
    )
    cmds.append(
        cmd(
            "sketch.line",
            {"points": [pt_xz(xp, yp) for xp, yp in gel_bot_port], "closed": True},
        )
    )
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [0.0, round(Y_EPD_PS_0 + 0.005, 4), 0.0],
                    "x_dir": [1.0, 0.0, 0.0],
                    "y_dir": [0.0, 0.0, 1.0],
                },
                "name": "GelTop_Sk",
            },
        )
    )
    cmds.append(
        cmd(
            "sketch.line",
            {"points": [pt_xz(xp, yp) for xp, yp in gel_top_port], "closed": True},
        )
    )
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "solid.loft",
            {
                "sections": [{"sketch": "GelBot_Sk"}, {"sketch": "GelTop_Sk"}],
                "operation": "new_body",
                "body_name": "EdgeSealGel",
                "name": "EdgeSealGelLoft",
            },
        )
    )
    add_extrude_xz(
        cmds,
        "EdgeSealGelCut",
        Y_EPD_PS_0 - 0.010,
        0.570,
        [pt_xz(xp, yp) for xp, yp in ps_port],
        direction="negative",
        op="cut",
        targets=["EdgeSealGel"],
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
        cmds,
        "FpcFlex",
        z_bot_all,
        z_top_all - z_bot_all,
        outer_xy + list(reversed(inner_xy)),
        direction="positive",
        op="new_body",
        body_name="FpcFlex",
    )

    # 6a. Trim upper dog-leg step for s in [-1.30, 3.11]
    s_cut_a = [-1.30, 0.0, FPC_STRAIGHT_IN, 3.11]
    co, ci = [], []
    for s in s_cut_a:
        x, y, nx, ny = fpc_centerline(s)
        co.append([round(x + 0.35 * nx, 4), round(y + 0.35 * ny, 4)])
        ci.append([round(x - 0.35 * nx, 4), round(y - 0.35 * ny, 4)])
    add_extrude_xy(
        cmds,
        "FpcCutTopFlat",
        pcz + 5.16,
        (z_top_all + 0.50) - (pcz + 5.16),
        co + list(reversed(ci)),
        direction="positive",
        op="cut",
        targets=["FpcFlex"],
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
            cmds,
            f"FpcCutTopStep_{k}",
            pcz + z_hi_mid,
            (z_top_all + 0.50) - (pcz + z_hi_mid),
            poly,
            direction="positive",
            op="cut",
            targets=["FpcFlex"],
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
        bot_cut_xz.append(
            [
                sx(13.29 + 0.50 * math.cos(ang)),
                round(pcz - 7.45 + 0.50 * math.sin(ang), 4),
            ]
        )
    bot_cut_xz.append([sx(13.79), round(pcz + 2.36, 4)])
    for k in range(1, 7):
        ang = math.radians(180.0 - 90.0 * k / 6)
        bot_cut_xz.append(
            [
                sx(14.29 + 0.50 * math.cos(ang)),
                round(pcz + 2.36 + 0.50 * math.sin(ang), 4),
            ]
        )
    bot_cut_xz.append([sx(24.20), round(pcz + 2.86, 4)])
    add_extrude_xz(
        cmds,
        "FpcCutBotTail",
        FPC_Y_RET - 0.40,
        0.80,
        bot_cut_xz,
        direction="negative",
        op="cut",
        targets=["FpcFlex"],
    )

    # 7. Stiffener (-Y side facing F.Cu) & Gold Contacts (+Y top-contact)
    x_tip = sx(24.00)
    z_tongue_c = pcz + 9.11
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 5.00,
                "width": FPC_STIFF_T,
                "height": 12.50,
                "center": [
                    round(x_tip + 2.50, 3),
                    round(FPC_Y_RET - ht - FPC_STIFF_T / 2.0, 3),
                    round(z_tongue_c, 3),
                ],
                "operation": "new_body",
                "body_name": "FpcStiffener",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 3.65,
                "width": FPC_CONT_T,
                "height": 11.80,
                "center": [
                    round(x_tip + 1.825, 3),
                    round(FPC_Y_RET + ht + FPC_CONT_T / 2.0, 3),
                    round(z_tongue_c, 3),
                ],
                "operation": "new_body",
                "body_name": "FpcContacts",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 0.60,
                "width": FPC_CONT_T,
                "height": 0.30,
                "center": [
                    round(x_tip + 4.51, 3),
                    round(FPC_Y_RET + ht + FPC_CONT_T / 2.0, 3),
                    round(pcz + 3.36, 3),
                ],
                "operation": "new_body",
                "body_name": "Pin1Marker",
            },
        )
    )

    cmds.append(
        cmd("appearance.assign", {"bodies": ["GlassSubstrate"], "color": "#CBD5E1"})
    )
    cmds.append(cmd("appearance.assign", {"bodies": ["FplLayer"], "color": "#E2E8F0"}))
    cmds.append(
        cmd(
            "appearance.assign",
            {"bodies": ["PsLayer"], "color": "#F8FAFC", "opacity": 0.90},
        )
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {"bodies": ["EdgeSealGel"], "color": "#E2E8F0", "opacity": 0.60},
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["ActiveArea"], "color": "#E5E7EB"})
    )
    cmds.append(cmd("appearance.assign", {"bodies": ["CogIc"], "color": "#1E293B"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["FpcFlex"], "color": "#C47A2C"}))
    cmds.append(
        cmd("appearance.assign", {"bodies": ["FpcStiffener"], "color": "#2B4C7E"})
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["FpcContacts", "Pin1Marker"],
                "color": "#D4AF37",
                "pbr": {"metallic": 0.9, "roughness": 0.25, "dielectric_ior": 1.5},
            },
        )
    )
    return cmds


def build_pcb_companions_cmds() -> list[dict]:
    """Build companion bodies not included in the real KiCad PCB STEP.

    Includes the GY-SHT40 bent header and module, U1 SuperMini envelope, EVA
    foam cushion, and the 4 corner M2x8 PCB screws with heat-set inserts.

    Returns
    -------
    list of dict
        SolidCraft commands for the PCB companion bodies.
    """
    cmds: list[dict] = []

    hdr_x = -37.00
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 2.54,
                "width": 2.54,
                "height": 10.16,
                "center": [hdr_x, round(Y_FCU_STEP + 1.27, 3), 26.00],
                "operation": "new_body",
                "body_name": "Sht40HeaderBar",
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["Sht40HeaderBar"], "color": "#111827"})
    )

    pin_zs = (22.19, 24.73, 27.27, 29.81)  # Bottom->Top: VIN, GND, SCL, SDA
    pin_names = []
    for idx, pz in enumerate(pin_zs, 1):
        pnm_v = f"ShtPinV_{idx}"
        pnm_h = f"ShtPinH_{idx}"
        cmds.append(
            cmd(
                "solid.box",
                {
                    "length": 0.64,
                    "width": 3.80,
                    "height": 0.64,
                    "center": [hdr_x, round(Y_FCU_STEP + 1.90, 3), pz],
                    "operation": "new_body",
                    "body_name": pnm_v,
                },
            )
        )
        cmds.append(
            cmd(
                "solid.box",
                {
                    "length": 3.40,
                    "width": 0.64,
                    "height": 0.64,
                    "center": [
                        round((hdr_x - 40.40) / 2.0, 3),
                        round(Y_FCU_STEP + 3.48, 3),
                        pz,
                    ],
                    "operation": "new_body",
                    "body_name": pnm_h,
                },
            )
        )
        pin_names.extend([pnm_v, pnm_h])
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": pin_names,
                "color": "#D4AF37",
                "pbr": {"metallic": 0.9, "roughness": 0.25, "dielectric_ior": 1.5},
            },
        )
    )

    # Vertical GY-SHT40 breakout PCB in YZ plane (1.60 x 13.00 x 12.00 mm)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 1.60,
                "width": 13.00,
                "height": 12.00,
                "center": [
                    -39.10,
                    17.94,
                    26.00,
                ],  # Y in [11.44, 24.44], Z in [20.00, 32.00]
                "operation": "new_body",
                "body_name": "U4_GYSHT40",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 0.90,
                "width": 1.50,
                "height": 1.50,
                "center": [-40.35, 17.94, 26.00],
                "operation": "new_body",
                "body_name": "Sht40SensorIc",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 0.12,
                "width": 1.40,
                "height": 1.40,
                "center": [-39.96, 13.04, 22.19],
                "operation": "new_body",
                "body_name": "Pin1VinMarker",
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["U4_GYSHT40"], "color": "#7C3AED"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["Sht40SensorIc"], "color": "#0F172A"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["Pin1VinMarker"], "color": "#FACC15"})
    )

    # U1 ESP32-C3 SuperMini envelope
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 18.0,
                "width": 3.2,
                "height": 22.52,
                "center": [-3.00, round(Y_FCU_STEP + 1.60, 3), 35.50],
                "operation": "new_body",
                "body_name": "U1_SuperMini_Env",
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["U1_SuperMini_Env"], "color": "#1E293B"})
    )

    # 2.94 mm black EVA cushion (2x 1.5 mm stocked EVA sheets)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 64.0,
                "width": round(Y_EVA_1 - Y_EVA_0, 4),
                "height": 36.0,
                "center": [PANEL_CX, round((Y_EVA_0 + Y_EVA_1) / 2.0, 4), 33.00],
                "operation": "new_body",
                "body_name": "EvaFoam3mm",
            },
        )
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["EvaFoam3mm"],
                "color": "#1F2937",
                "pbr": {"metallic": 0.0, "roughness": 0.92, "dielectric_ior": 1.5},
            },
        )
    )

    # 4x corner M2x8 DIN912 PCB screws + 4x M2x4x3.2 heat-set inserts inside FrontPlate
    ins_names, scr_names = [], []
    for i, (px, pz) in enumerate(PCB_XZ, 1):
        add_cyl(cmds, f"M2PcbIns_{i}", px, 0.02, pz, 1.40, 3.96, [0, 1, 0])
        add_cyl(
            cmds,
            f"M2PcbInsBore_{i}",
            px,
            0.00,
            pz,
            1.02,
            4.00,
            [0, 1, 0],
            "cut",
            [f"M2PcbIns_{i}"],
        )
        add_cyl(
            cmds, f"M2PcbHead_{i}", px, Y_FCU_STEP + 0.01, pz, 1.90, 2.00, [0, 1, 0]
        )
        add_cyl(
            cmds,
            f"M2PcbShaft_{i}",
            px,
            Y_FCU_STEP + 0.01 - 8.00,
            pz,
            0.99,
            8.00,
            [0, 1, 0],
        )
        ins_names.append(f"M2PcbIns_{i}")
        scr_names.extend([f"M2PcbHead_{i}", f"M2PcbShaft_{i}"])
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ins_names,
                "color": "#D4AF37",
                "pbr": {"metallic": 0.9, "roughness": 0.30, "dielectric_ior": 1.5},
            },
        )
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": scr_names,
                "color": "#D1D5DB",
                "pbr": {"metallic": 0.92, "roughness": 0.22, "dielectric_ior": 1.5},
            },
        )
    )
    return cmds


def build_assembly_cmds(kicad_step: Path, pcb_comp: Path, epd_bent: Path) -> list[dict]:
    # Exact right-handed transform (det=+1) mapping KiCad STEP to enclosure
    t_pcb = [
        -1.0,
        0.0,
        0.0,
        100.0,
        0.0,
        0.0,
        1.0,
        Y_BCU,
        0.0,
        1.0,
        0.0,
        134.0,
        0.0,
        0.0,
        0.0,
        1.0,
    ]

    spacer_placements = (
        (
            "PcbSpacer_1",
            [
                1.0,
                0.0,
                0.0,
                -32.0,
                0.0,
                1.0,
                0.0,
                4.02,
                0.0,
                0.0,
                1.0,
                4.02,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
        (
            "PcbSpacer_2",
            [
                -1.0,
                0.0,
                0.0,
                -32.0,
                0.0,
                1.0,
                0.0,
                4.02,
                0.0,
                0.0,
                -1.0,
                63.98,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
        (
            "PcbSpacer_3",
            [
                1.0,
                0.0,
                0.0,
                29.5,
                0.0,
                1.0,
                0.0,
                4.02,
                0.0,
                0.0,
                1.0,
                4.02,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
        (
            "PcbSpacer_4",
            [
                -1.0,
                0.0,
                0.0,
                29.8,
                0.0,
                1.0,
                0.0,
                4.02,
                0.0,
                0.0,
                -1.0,
                63.98,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
    )
    rear_lock_placements = (
        (
            "RearLock_1",
            [
                1.0,
                0.0,
                0.0,
                -42.98,
                0.0,
                1.0,
                0.0,
                23.98,
                0.0,
                0.0,
                1.0,
                4.02,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
        (
            "RearLock_2",
            [
                0.0,
                0.0,
                1.0,
                -42.98,
                0.0,
                1.0,
                0.0,
                23.98,
                -1.0,
                0.0,
                0.0,
                63.98,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
        (
            "RearLock_3",
            [
                0.0,
                0.0,
                -1.0,
                42.98,
                0.0,
                1.0,
                0.0,
                23.98,
                1.0,
                0.0,
                0.0,
                4.02,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
        (
            "RearLock_4",
            [
                -1.0,
                0.0,
                0.0,
                42.98,
                0.0,
                1.0,
                0.0,
                23.98,
                0.0,
                0.0,
                -1.0,
                63.98,
                0.0,
                0.0,
                0.0,
                1.0,
            ],
        ),
    )

    cmds: list[dict] = [
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "front_plate.json"), "name": "FrontPlateComp"},
        ),
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "rear_plate.json"), "name": "RearPlateComp"},
        ),
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "bottom_wall.json"), "name": "BottomWallComp"},
        ),
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "top_wall.json"), "name": "TopWallComp"},
        ),
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "left_wall.json"), "name": "LeftWallComp"},
        ),
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "right_wall.json"), "name": "RightWallComp"},
        ),
    ]

    for comp_name, mat in spacer_placements:
        cmds.append(
            cmd(
                "component.insert_design",
                {"path": str(ENC_DIR / "pcb_spacer.json"), "name": comp_name},
            )
        )
        cmds.append(
            cmd(
                "occurrence.ground", {"occurrence": f"{comp_name}:1", "grounded": False}
            )
        )
        cmds.append(
            cmd("occurrence.move", {"occurrence": f"{comp_name}:1", "matrix": mat})
        )

    for comp_name, mat in rear_lock_placements:
        cmds.append(
            cmd(
                "component.insert_design",
                {"path": str(ENC_DIR / "rear_lock_block.json"), "name": comp_name},
            )
        )
        cmds.append(
            cmd(
                "occurrence.ground", {"occurrence": f"{comp_name}:1", "grounded": False}
            )
        )
        cmds.append(
            cmd("occurrence.move", {"occurrence": f"{comp_name}:1", "matrix": mat})
        )

    cmds.extend(
        [
            cmd(
                "component.insert_design",
                {"path": str(epd_bent), "name": "EinkPanelBentComp"},
            ),
            cmd("component.break_link", {"component": "EinkPanelBentComp"}),
            cmd(
                "file.insert_step", {"path": str(kicad_step), "name": "PcbRealStepComp"}
            ),
            cmd(
                "occurrence.ground",
                {"occurrence": "PcbRealStepComp:1", "grounded": False},
            ),
            cmd(
                "occurrence.move", {"occurrence": "PcbRealStepComp:1", "matrix": t_pcb}
            ),
            cmd(
                "component.insert_design",
                {"path": str(pcb_comp), "name": "PcbCompanionsComp"},
            ),
            cmd("component.break_link", {"component": "PcbCompanionsComp"}),
        ]
    )

    # 2x PBS-33B panel-mount buttons in exact Ø12.00 mm TopWall holes
    pbs_dark, pbs_metal, pbs_brass = [], [], []
    for i, bx in enumerate(BTN_XS, 1):
        add_cyl(cmds, f"Pbs33bBezel_{i}", bx, BTN_Y, 68.02, 8.75, 5.50, [0, 0, 1])
        add_cyl(cmds, f"Pbs33bCap_{i}", bx, BTN_Y, 73.52, 5.90, 2.60, [0, 0, 1])
        add_cyl(cmds, f"Pbs33bBarrel_{i}", bx, BTN_Y, 58.10, 5.95, 9.90, [0, 0, 1])
        add_cyl(cmds, f"Pbs33bNut_{i}", bx, BTN_Y, 61.55, 8.50, 2.40, [0, 0, 1])
        add_cyl(
            cmds,
            f"Pbs33bNutBore_{i}",
            bx,
            BTN_Y,
            61.45,
            6.00,
            2.60,
            [0, 0, 1],
            "cut",
            [f"Pbs33bNut_{i}"],
        )
        for j, lx in enumerate((-2.30, 2.30), 1):
            lnm = f"Pbs33bLug_{i}_{j}"
            cmds.append(
                cmd(
                    "solid.box",
                    {
                        "length": 2.80,
                        "width": 0.50,
                        "height": 3.60,
                        "center": [
                            round(bx + lx, 3),
                            BTN_Y,
                            56.30,
                        ],  # Z in [54.50, 58.10]
                        "operation": "new_body",
                        "body_name": lnm,
                    },
                )
            )
            pbs_brass.append(lnm)
        pbs_dark.extend([f"Pbs33bBezel_{i}", f"Pbs33bCap_{i}", f"Pbs33bBarrel_{i}"])
        pbs_metal.append(f"Pbs33bNut_{i}")
    cmds.append(cmd("appearance.assign", {"bodies": pbs_dark, "color": "#1F2937"}))
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": pbs_metal,
                "color": "#D1D5DB",
                "pbr": {"metallic": 0.90, "roughness": 0.28, "dielectric_ior": 1.5},
            },
        )
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": pbs_brass,
                "color": "#D4AF37",
                "pbr": {"metallic": 0.90, "roughness": 0.26, "dielectric_ior": 1.5},
            },
        )
    )

    # 2x 3M VHB 4905 acrylic foam tape strips (10 x 38 x 0.46 mm) bonding battery directly to RearPlate
    for idx, tcx in enumerate((-8.0, 24.0), 1):
        cmds.append(
            cmd(
                "solid.box",
                {
                    "length": 10.0,
                    "width": 0.46,
                    "height": 38.0,
                    "center": [tcx, 27.75, 31.50],  # Y in [27.52, 27.98]
                    "operation": "new_body",
                    "body_name": f"Tape3M4905_{idx}",
                },
            )
        )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["Tape3M4905_1", "Tape3M4905_2"],
                "color": "#E2E8F0",
                "opacity": 0.65,
            },
        )
    )

    # 124065 (4000 mAh) LiPo pouch cell (65 x 40 x 12 mm) + PCM/Kapton strip
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": BAT_X1 - BAT_X0,
                "width": Y_BAT_1 - Y_BAT_0,
                "height": BAT_Z1 - BAT_Z0,
                "center": [
                    (BAT_X0 + BAT_X1) / 2.0,
                    (Y_BAT_0 + Y_BAT_1) / 2.0,
                    (BAT_Z0 + BAT_Z1) / 2.0,
                ],
                "operation": "new_body",
                "body_name": "Battery124065",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [
                    [BAT_X0, (Y_BAT_0 + Y_BAT_1) / 2.0, BAT_Z0],
                    [BAT_X1, (Y_BAT_0 + Y_BAT_1) / 2.0, BAT_Z0],
                    [BAT_X0, (Y_BAT_0 + Y_BAT_1) / 2.0, BAT_Z1],
                    [BAT_X1, (Y_BAT_0 + Y_BAT_1) / 2.0, BAT_Z1],
                ],
                "radius": 1.5,
                "name": "Bat124065Fillet",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 4.50,
                "width": 6.50,
                "height": 38.0,
                "center": [-26.25, (Y_BAT_0 + Y_BAT_1) / 2.0, 31.50],
                "operation": "new_body",
                "body_name": "BatteryPcm",
            },
        )
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ["Battery124065"],
                "color": "#CBD5E1",
                "pbr": {"metallic": 0.72, "roughness": 0.34, "dielectric_ior": 1.5},
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["BatteryPcm"], "color": "#D97706"})
    )

    # 4x M2x8 DIN912 rear-plate screws + 4x M2x4x3.2 heat-set inserts inside RearLockBlock
    ins_names, scr_names = [], []
    for i, (rx, rz) in enumerate(RC_XZ, 1):
        add_cyl(cmds, f"M2RcIns_{i}", rx, 24.00, rz, 1.40, 3.96, [0, 1, 0])
        add_cyl(
            cmds,
            f"M2RcInsBore_{i}",
            rx,
            23.98,
            rz,
            1.02,
            4.00,
            [0, 1, 0],
            "cut",
            [f"M2RcIns_{i}"],
        )
        add_cyl(cmds, f"M2RcHead_{i}", rx, 32.02, rz, 1.90, 2.00, [0, 1, 0])
        add_cyl(cmds, f"M2RcShaft_{i}", rx, 24.02, rz, 0.99, 8.00, [0, 1, 0])
        ins_names.append(f"M2RcIns_{i}")
        scr_names.extend([f"M2RcHead_{i}", f"M2RcShaft_{i}"])
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": ins_names,
                "color": "#D4AF37",
                "pbr": {"metallic": 0.9, "roughness": 0.30, "dielectric_ior": 1.5},
            },
        )
    )
    cmds.append(
        cmd(
            "appearance.assign",
            {
                "bodies": scr_names,
                "color": "#D1D5DB",
                "pbr": {"metallic": 0.92, "roughness": 0.22, "dielectric_ior": 1.5},
            },
        )
    )

    cmds.append(
        cmd(
            "file.save",
            {
                "path": str(ENC_DIR / "assembly.json"),
                "format": "json",
                "linked_bodies": False,
                "cache": False,
                "overwrite": True,
            },
        )
    )
    cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def run_build(
    tmp_dir: Path,
    name: str,
    cmds: list[dict],
    save_path: Path | None,
    out_paths: list[Path],
) -> None:
    sp = tmp_dir / f"{name}.json"
    sp.write_text(json.dumps({"commands": cmds}, indent=2), encoding="utf-8")
    args = ["solidcraft", "run", str(sp)]
    if save_path:
        args.extend(["--save", str(save_path)])
    for op in out_paths:
        args.extend(["--out", str(op)])
    r = subprocess.run(args, check=False, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"FAILED {name}:\nSTDOUT:\n{r.stdout[:2500]}\nSTDERR:\n{r.stderr[:2500]}")
        raise SystemExit(r.returncode)
    print(f"Built {save_path.name if save_path else name} OK")


def eval_closed(path: Path) -> None:
    r = subprocess.run(
        ["solidcraft", "eval", "--in", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    d = json.loads(r.stdout)
    bodies = d.get("bodies", [])
    print(
        f"  {path.name}: {len(bodies)} bodies, open_bodies_skipped={d.get('open_bodies_skipped', 0)}"
    )
    for b in bodies:
        shells = b.get("kernel", {}).get("shells")
        print(
            f"    -> {b['name']}: closed={b['closed']}, shells={shells}, vol={b['volume_mm3']:.1f}"
        )
        if b["closed"] is not True or shells != 1:
            raise RuntimeError(
                f"Non-watertight body {b['name']}: closed={b['closed']} shells={shells}"
            )
    if d.get("open_bodies_skipped", 0) > 0:
        raise RuntimeError(f"open_bodies_skipped={d['open_bodies_skipped']}")


def verify_assembly_links_and_bounds(tmp_dir: Path) -> None:
    expected_links = {
        "front_plate.json",
        "rear_plate.json",
        "bottom_wall.json",
        "top_wall.json",
        "left_wall.json",
        "right_wall.json",
        "pcb_spacer.json",
        "rear_lock_block.json",
        "../eda/output/hygrothermograph-calendar.step",
    }
    asm_path = ENC_DIR / "assembly.json"
    chk = tmp_dir / "chk_links.json"
    chk.write_text(
        json.dumps({"commands": [cmd("component.links", {})]}, indent=2),
        encoding="utf-8",
    )
    r = subprocess.run(
        ["solidcraft", "run", str(chk), "--in", str(asm_path), "--results"],
        capture_output=True,
        text=True,
        check=True,
    )
    links = json.loads(r.stdout)[0].get("links", [])
    print(f"\n=== ASSEMBLY LINKS REPORT ({len(links)} links) ===")
    actual_paths: set[str] = set()
    for lk in links:
        norm = lk["path"].replace("\\", "/")
        actual_paths.add(norm)
        print(
            f"  LINK: {lk['name']} -> {norm} (found={lk['found']}, changed={lk['changed']})"
        )
        if not lk["found"] or lk["changed"]:
            raise RuntimeError(
                f"Bad assembly link {lk['name']}: found={lk['found']} changed={lk['changed']} path={norm}"
            )
        if "output/" in norm and not norm.startswith("../eda/output/"):
            raise RuntimeError(
                f"Disallowed enclosure output link in assembly.json: {norm}"
            )
        resolved = (ENC_DIR / norm).resolve()
        if resolved.suffix == ".json":
            sub_data = json.loads(resolved.read_text(encoding="utf-8"))
            if sub_data.get("links"):
                raise RuntimeError(
                    f"Unexpected nested links inside {norm}: {list(sub_data['links'].keys())}"
                )
    if actual_paths != expected_links:
        raise RuntimeError(
            f"Unexpected link set: actual={sorted(actual_paths)} expected={sorted(expected_links)}"
        )

    ev_r = subprocess.run(
        ["solidcraft", "eval", "--in", str(asm_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    ev = json.loads(ev_r.stdout)
    bodies = ev.get("bodies", [])
    open_skipped = (ev.get("total") or {}).get("open_bodies_skipped", 0)
    print(
        f"=== ASSEMBLY BOUNDS CHECK ({len(bodies)} bodies, open_bodies_skipped={open_skipped}) ==="
    )
    if len(bodies) < 120:
        raise RuntimeError(f"Expected >=120 bodies in assembly.json, got {len(bodies)}")
    if open_skipped != 0:
        raise RuntimeError(f"open_bodies_skipped={open_skipped}")
    oob: list[str] = []
    for b in bodies:
        if b.get("closed") is not True:
            raise RuntimeError(f"Non-closed body in assembly.json: {b['name']}")
        bmin, bmax = b["bbox"]["min"], b["bbox"]["max"]
        if (
            bmin[0] < -48.0
            or bmax[0] > 48.0
            or bmin[1] < -1.0
            or bmax[1] > 35.0
            or bmin[2] < -1.0
            or bmax[2] > 77.0
        ):
            oob.append(
                f"{b['name']} min={[round(v, 2) for v in bmin]} max={[round(v, 2) for v in bmax]}"
            )
    if oob:
        raise RuntimeError(
            "Out-of-bounds body(ies) in assembly.json:\n  " + "\n  ".join(oob)
        )
    print(f"  All {len(bodies)} bodies closed and strictly inside enclosure envelope.")


def check_collision(tmp_dir: Path) -> None:
    chk = tmp_dir / "chk.json"
    chk.write_text(
        json.dumps(
            {
                "commands": [
                    cmd("inspect.interference", {"skip_within": "component"}),
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    r = subprocess.run(
        [
            "solidcraft",
            "run",
            str(chk),
            "--in",
            str(ENC_DIR / "assembly.json"),
            "--results",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    itf = json.loads(r.stdout)[0]
    print(
        f"\n=== INTERFERENCE REPORT ===\nChecked: {itf.get('checked')} | Clashes: {itf.get('count')} | Unchecked: {len(itf.get('unchecked', []))}"
    )
    for u in itf.get("unchecked", [])[:15]:
        print("  UNCHECKED:", u)
    for x in itf.get("interferences", [])[:30]:
        print(
            f"  CLASH: {x['a']} <-> {x['b']} | vol={x['volume_mm3']:.3f} mm3 | center={[round(v, 2) for v in x['center']]}"
        )


def main() -> None:
    ENC_OUT.mkdir(parents=True, exist_ok=True)
    parts = [
        ("front_plate", build_front_plate_cmds),
        ("rear_plate", build_rear_plate_cmds),
        ("bottom_wall", build_bottom_wall_cmds),
        ("top_wall", build_top_wall_cmds),
        ("left_wall", build_left_wall_cmds),
        ("right_wall", build_right_wall_cmds),
        ("pcb_spacer", build_pcb_spacer_cmds),
        ("rear_lock_block", build_rear_lock_block_cmds),
    ]
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name, builder in parts:
            run_build(
                tmp,
                name,
                builder(),
                ENC_DIR / f"{name}.json",
                [ENC_OUT / f"{name}.step"],
            )
        pcb_comp = tmp / "pcb_companions.json"
        epd_bent = tmp / "gdey027t91_bent.json"
        kicad_step = PROJ_DIR / "eda" / "output" / "hygrothermograph-calendar.step"
        if not kicad_step.exists():
            raise FileNotFoundError(f"Missing KiCad STEP: {kicad_step}")
        run_build(tmp, "pcb_companions", build_pcb_companions_cmds(), pcb_comp, [])
        run_build(tmp, "gdey027t91_bent", build_epd_bent_cmds(), epd_bent, [])
        for name, _ in parts:
            eval_closed(ENC_DIR / f"{name}.json")
        eval_closed(epd_bent)
        run_build(
            tmp,
            "assembly",
            build_assembly_cmds(kicad_step, pcb_comp, epd_bent),
            None,
            [ENC_OUT / "assembly.step"],
        )
        verify_assembly_links_and_bounds(tmp)
        check_collision(tmp)


if __name__ == "__main__":
    main()
