import json
import os
import pathlib
import shutil
import subprocess
import tempfile

def _find_tool(env_var, exe_name, *rel_candidates):
    val = os.environ.get(env_var) or shutil.which(exe_name)
    if val:
        return val
    home = pathlib.Path.home()
    for rel in rel_candidates:
        cand = home / rel
        if cand.exists():
            return str(cand)
    return exe_name


SOLIDCRAFT = _find_tool("SOLIDCRAFT_CLI", "solidcraft-cli", ".pixi/envs/base/bin/solidcraft-cli.exe")
KICAD_CLI = _find_tool("KICAD_CLI", "kicad-cli", ".pixi/envs/base/kicad/bin/kicad-cli.exe")
ENC_DIR = pathlib.Path(__file__).resolve().parent
BIKE_DIR = ENC_DIR.parent
REPO_ROOT = BIKE_DIR.parent
MODEL_DIR = REPO_ROOT / "model"
MODEL_OUT = MODEL_DIR / "output"
EDA_DIR = BIKE_DIR / "eda"
EDA_OUT = EDA_DIR / "output"
ENC_OUT = ENC_DIR / "output"

# Shared frozen mechanical parameters (mm) — Plan A (+3.0 mm south chin)
P = {
    "outer_w": 56.0,
    "outer_l": 111.0,
    "y_mid": 2.5,          # Y span [-53.0, +58.0]
    "corner_r": 5.0,
    "wall": 2.8,           # Inner cavity: 50.4 x 105.4 (X: +/-25.2, Y: -50.2..+55.2)
    "saddle_h": 9.2,       # Bottom at Z = -9.20
    "saddle_r": 19.0,      # Arch center Z = -24.50 -> crown at Z = -5.50
    "saddle_cz": -24.5,
    "strap_w": 30.0,       # Y in [-15.0, +15.0]
    "strap_h": 3.4,        # Z in [-3.50, -0.10]
    "strap_z_bot": -3.50,
    "floor_t": 2.50,       # Z in [-0.10, +2.40]
    "tub_h": 22.60,        # Tub rim at Z = +22.60
    "lip_h": 1.20,         # Lap joint Z = +21.40..+22.60
    "bezel_h": 4.20,       # TopBezel top at Z = +26.80
    "pcb_z_bot": 19.50,
    "pcb_z_top": 21.10,
    "screw_x": 24.0,
    "screw_y_bot": -49.2,
    "screw_y_top": 54.0,
    "usbc_x": -14.5,
    "usbc_y_wall": -53.0,
    "usbc_z": 17.90,
    "vent_x": 1.5,
    "vent_y": 28.0,
    "btn_x": 0.0,
    "btn_y": -44.2,
    "gnss_y": 45.7,        # Y in [+36.2, +55.2]
}


def cmd(name, params):
    return {"command": name, "params": params}


def add_rounded_box(cmds, name_prefix, w, l, h, cx, cy, z_bot, r, op="new_body", body_name=None, targets=None):
    is_tool = (op != "new_body")
    tool_body = f"Tool_{name_prefix}" if is_tool else body_name
    box_p = {
        "length": w,
        "width": l,
        "height": h,
        "center": [cx, cy, z_bot + h / 2.0],
        "operation": "new_body",
        "name": f"{name_prefix}Box",
    }
    if tool_body:
        box_p["body_name"] = tool_body
    cmds.append(cmd("solid.box", box_p))
    if r > 0:
        zm = z_bot + h / 2.0
        hx, hy = w / 2.0, l / 2.0
        cmds.append(cmd("solid.fillet", {
            "edges": [
                [cx + hx, cy + hy, zm],
                [cx - hx, cy + hy, zm],
                [cx + hx, cy - hy, zm],
                [cx - hx, cy - hy, zm],
            ],
            "radius": r,
            "name": f"{name_prefix}Fillet",
        }))
    if is_tool:
        cmds.append(cmd("solid.combine", {
            "target": targets[0],
            "tools": [tool_body],
            "operation": op,
            "name": f"{name_prefix}Combine",
        }))


def add_cyl_extrude(cmds, sk_name, ext_name, cx, cy, r, z_bot, dist, op, body_name=None, targets=None):
    cp = {
        "radius": r,
        "height": dist,
        "base": [cx, cy, z_bot],
        "axis": [0, 0, 1],
        "operation": op,
        "name": ext_name,
    }
    if body_name:
        cp["body_name"] = body_name
    if targets:
        cp["targets"] = targets
    cmds.append(cmd("solid.cylinder", cp))


def build_bottom_tub_cmds(standalone=True):
    cmds = []
    # 1. Outer solid block Z = -9.20 .. +22.60
    add_rounded_box(
        cmds, "TubOuter",
        P["outer_w"], P["outer_l"], P["tub_h"] + P["saddle_h"],
        0.0, P["y_mid"], -P["saddle_h"], P["corner_r"],
        op="new_body", body_name="BottomTub",
    )

    # 2. Inner cavity cut Z = +2.40 .. +23.60 (50.4 x 102.4)
    in_w = P["outer_w"] - 2 * P["wall"]
    in_l = P["outer_l"] - 2 * P["wall"]
    add_rounded_box(
        cmds, "TubCavity",
        in_w, in_l, 21.20,
        0.0, P["y_mid"], 2.40, 2.4,
        op="cut", targets=["BottomTub"],
    )

    # 3. Join internal screw bosses (4x R=2.3mm, Z = +2.0 .. +22.60)
    boss_pts = [
        ("BL", -P["screw_x"], P["screw_y_bot"]),
        ("BR", P["screw_x"], P["screw_y_bot"]),
        ("TL", -P["screw_x"], P["screw_y_top"]),
        ("TR", P["screw_x"], P["screw_y_top"]),
    ]
    for tag, bx, by in boss_pts:
        add_cyl_extrude(
            cmds, f"BossSk{tag}", f"BossJoin{tag}",
            bx, by, 2.3, 2.0, 20.60,
            "join", targets=["BottomTub"],
        )

    # 4. Join screwless PCB side support ledges (Z = +2.0 .. +19.50) & locating ribs (Z = +19.40 .. +21.00)
    for tag, sx in [("L", -23.2), ("R", 23.2)]:
        cmds.append(cmd("solid.box", {
            "length": 4.6, "width": 70.0, "height": 17.50,
            "center": [sx, -4.0, 2.0 + 17.50 / 2.0],
            "operation": "join", "targets": ["BottomTub"], "name": f"PcbLedge{tag}",
        }))
    for tag, sx in [("L", -23.825), ("R", 23.825)]:
        cmds.append(cmd("solid.box", {
            "length": 3.35, "width": 70.0, "height": 1.60,
            "center": [sx, -4.0, 19.40 + 0.80],
            "operation": "join", "targets": ["BottomTub"], "name": f"PcbSideRib{tag}",
        }))
    # North locating tabs at Y = +33.15 .. +36.15 (NL fused to -X wall; NR at X=-5.5 fused to GnssCradleJoin)
    cmds.append(cmd("solid.box", {
        "length": 8.8, "width": 3.0, "height": 1.60,
        "center": [-20.9, 34.65, 19.40 + 0.80],
        "operation": "join", "targets": ["BottomTub"], "name": "PcbTabNL",
    }))
    cmds.append(cmd("solid.box", {
        "length": 4.0, "width": 3.0, "height": 1.60,
        "center": [-5.5, 34.65, 19.40 + 0.80],
        "operation": "join", "targets": ["BottomTub"], "name": "PcbTabNR",
    }))
    for tag, tx in [("SL", -6.0), ("SR", 10.0)]:
        cmds.append(cmd("solid.box", {
            "length": 4.0, "width": 2.35, "height": 1.60,
            "center": [tx, -49.325, 19.40 + 0.80],
            "operation": "join", "targets": ["BottomTub"], "name": f"PcbTab{tag}",
        }))

    # 5. Top Forehead GNSS Cradle Block + widened coax exit notch toward J4 (+15.5, +28.5)
    cmds.append(cmd("solid.box", {
        "length": 23.0, "width": 19.7, "height": 19.50,
        "center": [0.0, 45.65, 2.0 + 19.50 / 2.0],
        "operation": "join", "targets": ["BottomTub"], "name": "GnssCradleJoin",
    }))
    cmds.append(cmd("solid.box", {
        "length": 19.0, "width": 19.3, "height": 3.80,
        "center": [0.0, 45.85, 18.70 + 1.90],
        "operation": "cut", "targets": ["BottomTub"], "name": "GnssPocketCut",
    }))
    # Widened GNSS coax notch: X in [-1.5, +13.0], Y in [+35.0, +41.0], Z in [+16.5, +22.5]
    cmds.append(cmd("solid.box", {
        "length": 14.5, "width": 6.0, "height": 6.00,
        "center": [5.75, 38.00, 19.50],
        "operation": "cut", "targets": ["BottomTub"], "name": "GnssCoaxNotchCut",
    }))

    # 6. Perimeter lap joint step on BottomTub rim
    add_rounded_box(
        cmds, "TubLapStep",
        P["outer_w"] - 2.60, P["outer_l"] - 2.60, 2.20,
        0.0, P["y_mid"], P["tub_h"] - P["lip_h"], 3.7,
        op="cut", targets=["BottomTub"],
    )

    # 7. Screw through-holes & counterbores
    for tag, bx, by in boss_pts:
        add_cyl_extrude(
            cmds, f"ThruSk{tag}", f"ThruCut{tag}",
            bx, by, 1.15, 0.50, 23.10,
            "cut", targets=["BottomTub"],
        )
        add_cyl_extrude(
            cmds, f"CbSk{tag}", f"CbCut{tag}",
            bx, by, 2.10, -9.60, 10.10,
            "cut", targets=["BottomTub"],
        )

    # 8. Stepped USB-C cutout at (-14.5, -53.0, Z = +17.90)
    cmds.append(cmd("solid.box", {
        "length": 9.6, "width": 4.5, "height": 3.8,
        "center": [P["usbc_x"], -51.75, P["usbc_z"]],
        "operation": "new_body", "body_name": "Tool_UsbcInner", "name": "UsbcInnerCut",
    }))
    cmds.append(cmd("solid.fillet", {
        "edges": [
            [P["usbc_x"] + 4.8, -51.75, P["usbc_z"] + 1.9],
            [P["usbc_x"] - 4.8, -51.75, P["usbc_z"] + 1.9],
            [P["usbc_x"] + 4.8, -51.75, P["usbc_z"] - 1.9],
            [P["usbc_x"] - 4.8, -51.75, P["usbc_z"] - 1.9],
        ],
        "radius": 1.3,
        "name": "UsbcInnerFillet",
    }))
    cmds.append(cmd("solid.combine", {
        "target": "BottomTub", "tools": ["Tool_UsbcInner"], "operation": "cut", "name": "UsbcInnerCombine",
    }))
    cmds.append(cmd("solid.box", {
        "length": 13.0, "width": 3.2, "height": 7.0,
        "center": [P["usbc_x"], -52.40, P["usbc_z"]],
        "operation": "new_body", "body_name": "Tool_UsbcBoot", "name": "UsbcBootCut",
    }))
    cmds.append(cmd("solid.fillet", {
        "edges": [
            [P["usbc_x"] + 6.5, -52.40, P["usbc_z"] + 3.5],
            [P["usbc_x"] - 6.5, -52.40, P["usbc_z"] + 3.5],
            [P["usbc_x"] + 6.5, -52.40, P["usbc_z"] - 3.5],
            [P["usbc_x"] - 6.5, -52.40, P["usbc_z"] - 3.5],
        ],
        "radius": 2.2,
        "name": "UsbcBootFillet",
    }))
    cmds.append(cmd("solid.combine", {
        "target": "BottomTub", "tools": ["Tool_UsbcBoot"], "operation": "cut", "name": "UsbcBootCombine",
    }))

    # 9. Concave stem saddle arch (R = 19.0 mm)
    cmds.append(cmd("solid.cylinder", {
        "radius": P["saddle_r"],
        "height": 115.0,
        "base": [0.0, -55.0, P["saddle_cz"]],
        "axis": [0, 1, 0],
        "operation": "cut",
        "targets": ["BottomTub"],
        "name": "SaddleArchCut",
    }))

    # 10. 30.0 x 3.4 mm Velcro strap pass-through tunnel
    cmds.append(cmd("solid.box", {
        "length": 60.0, "width": P["strap_w"], "height": P["strap_h"],
        "center": [0.0, 0.0, P["strap_z_bot"] + P["strap_h"] / 2.0],
        "operation": "new_body", "body_name": "Tool_StrapTunnel", "name": "StrapTunnelCut",
    }))
    cmds.append(cmd("solid.fillet", {
        "edges": [
            [0.0, P["strap_w"] / 2.0, P["strap_z_bot"]],
            [0.0, -P["strap_w"] / 2.0, P["strap_z_bot"]],
            [0.0, P["strap_w"] / 2.0, P["strap_z_bot"] + P["strap_h"]],
            [0.0, -P["strap_w"] / 2.0, P["strap_z_bot"] + P["strap_h"]],
        ],
        "radius": 1.0,
        "name": "StrapTunnelFillet",
    }))
    cmds.append(cmd("solid.combine", {
        "target": "BottomTub", "tools": ["Tool_StrapTunnel"], "operation": "cut", "name": "StrapTunnelCombine",
    }))

    # 11. Barometer vent pinhole + ePTFE recess
    add_cyl_extrude(
        cmds, "VentSk", "VentCut",
        P["vent_x"], P["vent_y"], 0.60, -9.60, 12.60,
        "cut", targets=["BottomTub"],
    )
    add_cyl_extrude(
        cmds, "EptfeRecessSk", "EptfeRecessCut",
        P["vent_x"], P["vent_y"], 4.50, 2.10, 0.40,
        "cut", targets=["BottomTub"],
    )

    cmds.append(cmd("appearance.assign", {"bodies": ["BottomTub"], "color": "#e5e7eb"}))
    if standalone:
        cmds.append(cmd("body.print_face", {"body": "BottomTub", "point": [20.0, 25.0, -P["saddle_h"]]}))
        cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def build_top_bezel_cmds(standalone=True):
    cmds = []
    z_base = P["tub_h"]
    # 1. Outer bezel roof Z = +22.60 .. +26.80
    add_rounded_box(
        cmds, "BezelOuter",
        P["outer_w"], P["outer_l"], P["bezel_h"],
        0.0, P["y_mid"], z_base, P["corner_r"],
        op="new_body", body_name="TopBezel",
    )

    # 2. Inner perimeter skirt Z = +21.40 .. +22.70
    add_rounded_box(
        cmds, "SkirtOuter",
        P["outer_w"] - 3.10, P["outer_l"] - 3.10, P["lip_h"] + 0.10,
        0.0, P["y_mid"], z_base - P["lip_h"], 3.45,
        op="join", targets=["TopBezel"],
    )
    add_rounded_box(
        cmds, "SkirtInnerCut",
        P["outer_w"] - 2 * P["wall"], P["outer_l"] - 2 * P["wall"], P["lip_h"] + 0.30,
        0.0, P["y_mid"], z_base - P["lip_h"] - 0.10, 2.4,
        op="cut", targets=["TopBezel"],
    )

    # 3. 2x bottom-chin PCB clamping posts at (+/-15.0, -46.0)
    for tag, px in [("PL", -15.0), ("PR", 15.0)]:
        add_cyl_extrude(
            cmds, f"ClampPostSk{tag}", f"ClampPostJoin{tag}",
            px, -46.0, 1.6, 21.15, 1.65,
            "join", targets=["TopBezel"],
        )

    # 4. GDEY027T91 panel pocket (46.60 x 71.20, Z = +22.00 .. +23.60)
    cmds.append(cmd("solid.box", {
        "length": 46.60, "width": 71.20, "height": 1.60,
        "center": [0.0, 0.0, 22.00 + 0.80],
        "operation": "cut", "targets": ["TopBezel"], "name": "EinkPocketCut",
    }))

    # 4b. Underside FPC exit relief pocket south of EinkPocketCut (Y in [-38.80, -35.00], Z in [+22.00, +23.50])
    cmds.append(cmd("solid.box", {
        "length": 23.40, "width": 3.80, "height": 1.50,
        "center": [4.50, -36.90, 22.00 + 0.75],
        "operation": "cut", "targets": ["TopBezel"], "name": "EinkFpcReliefCut",
    }))

    # 5. TemperedGlass lens pocket (45.80 x 66.80, R 1.8, Z = +23.50 .. +24.43)
    add_rounded_box(
        cmds, "GlassPocket",
        45.80, 66.80, 0.93,
        0.0, 2.0, 23.50, 1.8,
        op="cut", targets=["TopBezel"],
    )

    # 6. Viewing Window (40.40 x 59.60, R 1.5)
    add_rounded_box(
        cmds, "ViewWin",
        40.40, 59.60, 4.00,
        0.0, 2.75, 23.50, 1.5,
        op="cut", targets=["TopBezel"],
    )

    # 7. Top Forehead GNSS Radome Recess
    cmds.append(cmd("solid.box", {
        "length": 19.20, "width": 19.20, "height": 3.20,
        "center": [0.0, P["gnss_y"], 22.00 + 1.60],
        "operation": "cut", "targets": ["TopBezel"], "name": "GnssRadomeCut",
    }))

    # 8. 4x M2.0 blind pilot holes
    boss_pts = [
        ("BL", -P["screw_x"], P["screw_y_bot"]),
        ("BR", P["screw_x"], P["screw_y_bot"]),
        ("TL", -P["screw_x"], P["screw_y_top"]),
        ("TR", P["screw_x"], P["screw_y_top"]),
    ]
    for tag, bx, by in boss_pts:
        add_cyl_extrude(
            cmds, f"PilotSk{tag}", f"PilotCut{tag}",
            bx, by, 0.875, 22.00, 3.80,
            "cut", targets=["TopBezel"],
        )

    # 9. Single button cavities at (0.0, -41.2) — BtnMemCut R=5.00 mm (Y_max=-36.20, clear of FPC bend)
    # Membrane sits at Z = +22.70 .. +23.00 (clears SW1 plunger at Z_enc = +22.685)
    add_cyl_extrude(
        cmds, "BtnMemSk", "BtnMemCut",
        P["btn_x"], P["btn_y"], 5.00, 22.00, 1.00,
        "cut", targets=["TopBezel"],
    )
    add_cyl_extrude(
        cmds, "BtnFlangeSk", "BtnFlangeCut",
        P["btn_x"], P["btn_y"], 4.40, 22.90, 1.50,
        "cut", targets=["TopBezel"],
    )
    add_cyl_extrude(
        cmds, "BtnThruSk", "BtnThruCut",
        P["btn_x"], P["btn_y"], 3.70, 24.30, 3.20,
        "cut", targets=["TopBezel"],
    )

    cmds.append(cmd("appearance.assign", {"bodies": ["TopBezel"], "color": "#f4f5f7"}))
    if standalone:
        cmds.append(cmd("body.print_face", {"body": "TopBezel", "point": [0.0, 45.0, z_base + P["bezel_h"]]}))
        cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def build_button_cap_cmds(standalone=True):
    cmds = []
    bx, by = P["btn_x"], P["btn_y"]
    add_cyl_extrude(
        cmds, "CapFlangeSk", "CapFlangeExtrude",
        bx, by, 4.20, 23.00, 1.00,
        "new_body", body_name="ButtonCap",
    )
    add_cyl_extrude(
        cmds, "CapStemSk", "CapStemExtrude",
        bx, by, 3.40, 24.00, 3.90,
        "join", targets=["ButtonCap"],
    )
    cmds.append(cmd("solid.fillet", {
        "edges": [[bx + 3.40, by, 27.90]],
        "radius": 1.0,
        "name": "CapTopFillet",
    }))
    cmds.append(cmd("solid.fillet", {
        "edges": [[bx + 3.40, by, 24.00]],
        "radius": 0.4,
        "name": "CapRootFillet",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["ButtonCap"], "color": "#d1d5db"}))
    if standalone:
        cmds.append(cmd("body.print_face", {"body": "ButtonCap", "point": [bx, by, 23.00]}))
        cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def add_eink_and_fpc_cmds(cmds):
    """Add strict GDEY027T91 panel (recessed ActiveArea) + folded 3D 24-pin FPC into J2."""
    # 1. GlassSubstrate: 45.80 x 70.42 x 0.50 mm, Z = +22.60 .. +23.10
    cmds.append(cmd("solid.box", {
        "length": 45.80, "width": 70.42, "height": 0.50,
        "center": [0.0, 0.0, 22.85],
        "operation": "new_body", "body_name": "EinkGlass", "name": "EinkGlassBox",
    }))
    # 2. FrontLaminate: 45.80 x 66.42 x 0.50 mm, Z = +23.10 .. +23.60, with ActiveArea pocket cut
    cmds.append(cmd("solid.box", {
        "length": 45.80, "width": 66.42, "height": 0.50,
        "center": [0.0, 2.0, 23.35],
        "operation": "new_body", "body_name": "EinkFrontLam", "name": "EinkFrontLamBox",
    }))
    cmds.append(cmd("solid.box", {
        "length": 38.19, "width": 57.29, "height": 0.04,
        "center": [0.0, 2.75, 23.60],
        "operation": "cut", "targets": ["EinkFrontLam"], "name": "EinkActivePocketCut",
    }))
    # 3. ActiveArea: 38.19 x 57.29 x 0.02 mm, Z = +23.58 .. +23.60 (0.000 mm3 overlap)
    cmds.append(cmd("solid.box", {
        "length": 38.19, "width": 57.29, "height": 0.02,
        "center": [0.0, 2.75, 23.59],
        "operation": "new_body", "body_name": "EinkActiveArea", "name": "EinkActiveAreaBox",
    }))

    # 4. Smooth stress-free 180-deg semicircle U-bend FPC (0.14 mm polyimide flex, R_mid = 2.40 mm)
    # 4a. Glass-ledge bond + 0.60 mm straight exit buffer: X in [-6.50, +5.50], Y in [-35.81, -33.21], Z in [+23.10, +23.24]
    cmds.append(cmd("solid.box", {
        "length": 12.00, "width": 2.60, "height": 0.14,
        "center": [-0.50, -34.51, 23.17],
        "operation": "new_body", "body_name": "EinkFpcFlex", "name": "FpcBondBox",
    }))
    # 4b. 180-deg semicircle U-bend centered at (Y_c = -35.81, Z_c = +20.77), R_in=2.33, R_out=2.47
    # Extruded across full X in [-6.50, +15.36] (width 21.86 mm), then trimmed to exact developable L-step dog-leg
    import math as _m
    yc, zc = -35.81, 20.77
    r_in, r_out = 2.33, 2.47
    n_seg = 16
    outer_pts = [
        [yc - r_out * _m.sin(_m.pi * k / n_seg), zc + r_out * _m.cos(_m.pi * k / n_seg)]
        for k in range(n_seg + 1)
    ]
    inner_pts = [
        [yc - r_in * _m.sin(_m.pi * k / n_seg), zc + r_in * _m.cos(_m.pi * k / n_seg)]
        for k in range(n_seg, -1, -1)
    ]
    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [-6.50, 0.0, 0.0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]},
        "name": "FpcUbendSk",
    }))
    cmds.append(cmd("sketch.line", {"points": outer_pts + inner_pts, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.extrude", {
        "sketch": "FpcUbendSk", "distance": 21.86, "direction": "positive",
        "operation": "join", "targets": ["EinkFpcFlex"], "name": "FpcUbendExt",
    }))
    # Trim top half X > +5.50 before s=2.0 mm (Z > +22.80)
    cmds.append(cmd("solid.box", {
        "length": 10.50, "width": 3.50, "height": 1.20,
        "center": [10.75, -37.25, 23.40],
        "operation": "cut", "targets": ["EinkFpcFlex"], "name": "FpcUbendTopTrim",
    }))
    # Trim bottom half X < +2.86 after s=4.0 mm (Z < +21.15)
    cmds.append(cmd("solid.box", {
        "length": 9.86, "width": 3.50, "height": 3.15,
        "center": [-2.07, -37.25, 19.575],
        "operation": "cut", "targets": ["EinkFpcFlex"], "name": "FpcUbendBotTrim",
    }))

    # 4c. Horizontal tail along F.Cu into J2 mouth (Y in [-35.81, -24.95], Z in [+18.30, +18.44])
    cmds.append(cmd("solid.box", {
        "length": 12.50, "width": 10.86, "height": 0.14,
        "center": [9.11, -30.38, 18.37],
        "operation": "join", "targets": ["EinkFpcFlex"], "name": "FpcTailBox",
    }))

    # 4d. FPC Stiffener (0.16 mm on +Z side facing F.Cu, Y in [-29.95, -24.95], Z in [+18.44, +18.60])
    cmds.append(cmd("solid.box", {
        "length": 12.50, "width": 5.00, "height": 0.16,
        "center": [9.11, -27.45, 18.52],
        "operation": "new_body", "body_name": "EinkFpcStiffener", "name": "FpcStiffBox",
    }))
    # 4e. FPC Gold Contacts (11.80 x 3.65 x 0.02 mm on -Z side facing away from F.Cu, Z in [+18.28, +18.30])
    cmds.append(cmd("solid.box", {
        "length": 11.80, "width": 3.65, "height": 0.02,
        "center": [9.11, -26.775, 18.29],
        "operation": "new_body", "body_name": "EinkFpcContacts", "name": "FpcContactsBox",
    }))

    cmds.append(cmd("appearance.assign", {"bodies": ["EinkGlass"], "color": "#cfd6dc"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["EinkFrontLam"], "color": "#f2f2ee"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["EinkActiveArea"], "color": "#111827"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["EinkFpcFlex"], "color": "#c47a2c"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["EinkFpcStiffener"], "color": "#2b4c7e"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["EinkFpcContacts"], "color": "#d4af37"}))


def add_gnss_coax_cmds(cmds):
    """Add routed dia 1.13 mm GNSS coaxial cable from GnssActivePatch (0, +37.2, 19.45) to J4 (+15.5, +28.5, 18.20)."""
    # Smooth 3-segment swept path:
    # 1. Vertical/sloped drop from CoaxExit (0, 36.8, 19.45) down to Z=17.55 at (0, 36.8)
    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [0.0, 0.0, 17.55], "x_dir": [1, 0, 0], "y_dir": [0, 1, 0]},
        "name": "CoaxRunPathSk",
    }))
    cmds.append(cmd("sketch.line", {
        "points": [[0.0, 36.50], [9.50, 36.50], [15.50, 33.80], [15.50, 28.50]],
        "closed": False,
    }))
    cmds.append(cmd("sketch.fillet", {"a": "l1", "b": "l2", "radius": 2.5}))
    cmds.append(cmd("sketch.fillet", {"a": "l2", "b": "l3", "radius": 2.5}))
    cmds.append(cmd("sketch.finish", {}))

    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [0.0, 36.50, 17.55], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]},
        "name": "CoaxProfSk",
    }))
    cmds.append(cmd("sketch.circle.center", {"center": [0.0, 0.0], "radius": 0.565}))
    cmds.append(cmd("sketch.finish", {}))

    cmds.append(cmd("solid.sweep", {
        "sketch": "CoaxProfSk",
        "path_sketch": "CoaxRunPathSk",
        "path": ["l1", "a1", "l2", "a2", "l3"],
        "operation": "new_body",
        "body_name": "GnssCoaxCable",
        "name": "CoaxRunSweep",
    }))
    # Vertical riser at GnssActivePatch exit (0, 36.50, Z=17.55..19.45) + short bridge to CoaxExit (Y=37.20)
    cmds.append(cmd("solid.cylinder", {
        "radius": 0.565, "height": 1.90, "base": [0.0, 36.50, 17.55], "axis": [0, 0, 1],
        "operation": "join", "targets": ["GnssCoaxCable"], "name": "CoaxAntRiser",
    }))
    cmds.append(cmd("solid.cylinder", {
        "radius": 0.565, "height": 0.65, "base": [0.0, 36.50, 19.45], "axis": [0, 1, 0],
        "operation": "join", "targets": ["GnssCoaxCable"], "name": "CoaxAntStubJoin",
    }))
    # Vertical U.FL plug riser at J4 (15.50, 28.50, Z=17.55..18.20)
    cmds.append(cmd("solid.cylinder", {
        "radius": 0.565, "height": 0.65, "base": [15.50, 28.50, 17.55], "axis": [0, 0, 1],
        "operation": "join", "targets": ["GnssCoaxCable"], "name": "CoaxUflRiser",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["GnssCoaxCable"], "color": "#1e293b"}))


def build_assembly_cmds():
    cmds = []
    # Insert standalone enclosure parts
    cmds.append(cmd("component.insert_design", {"path": str(ENC_DIR / "bottom_tub.json"), "name": "BottomTubComp"}))
    cmds.append(cmd("component.insert_design", {"path": str(ENC_DIR / "top_bezel.json"), "name": "TopBezelComp"}))
    cmds.append(cmd("component.insert_design", {"path": str(ENC_DIR / "button_cap.json"), "name": "ButtonCapComp"}))

    # Insert real KiCad PCB STEP (B.Cu at Z=+21.10, F.Cu at Z=+19.50, Y_enc = Y_pcb - 48.0)
    pcb_mat = [-1, 0, 0, 22.0, 0, 1, 0, -48.0, 0, 0, -1, 21.10, 0, 0, 0, 1]
    cmds.append(cmd("file.insert_step", {
        "path": str(EDA_OUT / "bike-speedometer-pcb.step"),
        "name": "KiCadPCB",
        "matrix": pcb_mat,
        "link": True,
    }))

    # Insert off-board component models
    cmds.append(cmd("component.insert_design", {
        "path": str(MODEL_DIR / "lipo_104060.json"),
        "name": "Battery104060",
        "translate": [0.0, -8.5, 2.9],
    }))
    cmds.append(cmd("component.insert_design", {
        "path": str(MODEL_DIR / "gnss_active_18x18.json"),
        "name": "GnssActivePatch",
        "translate": [0.0, P["gnss_y"], 18.7],
    }))
    cmds.append(cmd("component.insert_design", {
        "path": str(MODEL_DIR / "tempered_glass_45x66.json"),
        "name": "TemperedGlass",
        "translate": [0.0, 2.0, 23.6],
    }))

    # Add strict E-ink panel + smooth U-bend FPC + GNSS coax + mated JST PHR-2 battery plug & wire bundle
    add_eink_and_fpc_cmds(cmds)
    add_gnss_coax_cmds(cmds)

    # Mated JST PHR-2 battery plug (at inward-facing J3 mouth X=-12.125, extending +3.50 mm inward to X=-8.575)
    cmds.append(cmd("solid.box", {
        "length": 3.50, "width": 5.80, "height": 4.40,
        "center": [-10.325, -7.50, 17.25],
        "operation": "new_body", "body_name": "JstPhr2Plug", "name": "JstPhr2PlugBox",
    }))
    # 26AWG twin-lead battery wire bundle (dia 2.0 mm) curving from PHR-2 rear (-8.55, -7.50, 17.25) to PCM (0, +23.0, 14.20)
    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [0.0, 0.0, 14.20], "x_dir": [1, 0, 0], "y_dir": [0, 1, 0]},
        "name": "BatWirePathSk",
    }))
    cmds.append(cmd("sketch.line", {
        "points": [[-3.50, -7.50], [-1.00, 0.00], [0.00, 23.00]],
        "closed": False,
    }))
    cmds.append(cmd("sketch.fillet", {"a": "l1", "b": "l2", "radius": 4.0}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [-3.50, -7.50, 14.20], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]},
        "name": "BatWireProfSk",
    }))
    cmds.append(cmd("sketch.circle.center", {"center": [0.0, 0.0], "radius": 1.00}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.sweep", {
        "sketch": "BatWireProfSk", "path_sketch": "BatWirePathSk", "path": ["l1", "a1", "l2"],
        "operation": "new_body", "body_name": "BatteryWireBundle", "name": "BatWireSweep",
    }))
    # Entry bridge from JstPhr2Plug rear (-8.55, -7.50, 17.25) to (-3.50, -7.50, 14.20)
    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [0.0, -7.50, 0.0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]},
        "name": "BatWireEntryPathSk",
    }))
    cmds.append(cmd("sketch.line", {
        "points": [[-8.55, 17.25], [-5.50, 17.25], [-3.50, 14.20]],
        "closed": False,
    }))
    cmds.append(cmd("sketch.fillet", {"a": "l1", "b": "l2", "radius": 2.2}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("sketch.create", {
        "plane": {"origin": [-8.55, -7.50, 17.25], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]},
        "name": "BatWireEntryProfSk",
    }))
    cmds.append(cmd("sketch.circle.center", {"center": [0.0, 0.0], "radius": 1.00}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(cmd("solid.sweep", {
        "sketch": "BatWireEntryProfSk", "path_sketch": "BatWireEntryPathSk", "path": ["l1", "a1", "l2"],
        "operation": "join", "targets": ["BatteryWireBundle"], "name": "BatWireEntrySweep",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["JstPhr2Plug"], "color": "#f1f5f9"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["BatteryWireBundle"], "color": "#dc2626"}))

    cmds.append(cmd("solid.box", {
        "length": 40.0, "width": 66.0, "height": 1.50,
        "center": [0.0, -1.0, 21.85],
        "operation": "new_body", "body_name": "EvaFoamPad", "name": "RefEvaFoam",
    }))
    cmds.append(cmd("solid.cylinder", {
        "radius": 4.90, "height": 0.30,
        "base": [P["btn_x"], P["btn_y"], 22.70], "axis": [0, 0, 1],
        "operation": "new_body", "body_name": "SiliconeMembrane", "name": "RefMemExtrude",
    }))
    cmds.append(cmd("appearance.assign", {"bodies": ["EvaFoamPad"], "color": "#1f2937"}))
    cmds.append(cmd("appearance.assign", {"bodies": ["SiliconeMembrane"], "color": "#f97316"}))
    cmds.append(cmd("file.save", {
        "path": str(ENC_DIR / "assembly.json"),
        "format": "json",
        "linked_bodies": False,
        "cache": False,
        "overwrite": True,
    }))
    cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def export_reference_models():
    MODEL_OUT.mkdir(parents=True, exist_ok=True)
    for model_json in sorted(MODEL_DIR.glob("*.json")):
        out_step = MODEL_OUT / f"{model_json.stem}.step"
        r = subprocess.run(
            [SOLIDCRAFT, "run", "--in", str(model_json), "--out", str(out_step)],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            raise SystemExit(f"FAILED exporting {model_json.name}:\n{r.stdout}\n{r.stderr}")
    print(f"Exported reference model STEPs to {MODEL_OUT.relative_to(REPO_ROOT)}")


def export_kicad_pcb_step():
    EDA_OUT.mkdir(parents=True, exist_ok=True)
    pcb_path = EDA_DIR / "bike-speedometer.kicad_pcb"
    out_step = EDA_OUT / "bike-speedometer-pcb.step"
    r = subprocess.run(
        [KICAD_CLI, "pcb", "export", "step", "--drill-origin", "--subst-models", "-f", "-o", str(out_step), str(pcb_path)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise SystemExit(f"FAILED kicad-cli step export:\n{r.stdout}\n{r.stderr}")
    if "Could not add 3D model" in (r.stdout + r.stderr):
        raise SystemExit(f"Missing 3D model warning in kicad-cli output:\n{r.stdout}\n{r.stderr}")
    print(f"Exported KiCad PCB STEP to {out_step.relative_to(REPO_ROOT)}")


def run_build(tmp_dir, script_name, cmds, save_name, out_paths=()):
    sp = tmp_dir / script_name
    sp.write_text(json.dumps({"commands": cmds}, indent=2), encoding="utf-8")
    args = [SOLIDCRAFT, "run", str(sp)]
    if save_name:
        args.extend(["--save", str(ENC_DIR / save_name)])
    for op in out_paths:
        args.extend(["--out", str(op)])
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"FAILED {script_name}:\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}")
        raise SystemExit(r.returncode)
    data = json.loads(r.stdout)
    if data.get("open_bodies_skipped"):
        raise SystemExit(f"{script_name}: open_bodies_skipped={data.get('open_bodies_skipped')}")
    print(f"Built {save_name or 'assembly.json'} OK (warnings={len(data.get('warnings', []))})")


def make_assembly_paths_relative(asm_path: pathlib.Path):
    """Ensure no machine-specific absolute paths are stored in assembly.json."""
    txt = asm_path.read_text(encoding="utf-8")
    replacements = [
        (str(ENC_DIR).replace("\\", "\\\\") + "\\\\", ""),
        (str(ENC_DIR).replace("\\", "/") + "/", ""),
        (str(BIKE_DIR).replace("\\", "\\\\") + "\\\\", "../"),
        (str(BIKE_DIR).replace("\\", "/") + "/", "../"),
        (str(REPO_ROOT).replace("\\", "\\\\") + "\\\\", "../../"),
        (str(REPO_ROOT).replace("\\", "/") + "/", "../../"),
    ]
    for old, new in replacements:
        txt = txt.replace(old, new)
    asm_path.write_text(txt, encoding="utf-8")


def run_collision_and_clearance(tmp_dir):
    chk_script = tmp_dir / "run_asm_collision.json"
    chk_script.write_text(json.dumps({"commands": [
        cmd("inspect.interference", {"skip_within": "component"}),
        cmd("inspect.clearance", {"clearance": 0.40, "skip_within": "component"}),
    ]}, indent=2), encoding="utf-8")
    r = subprocess.run(
        [SOLIDCRAFT, "run", str(chk_script), "--in", str(ENC_DIR / "assembly.json"), "--results"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        print("COLLISION CHECK FAILED:\n", r.stderr)
        raise SystemExit(r.returncode)
    steps = json.loads(r.stdout)
    itf = steps[0]
    clr = steps[1]
    print(f"\n=== INTERFERENCE REPORT ===")
    print(f"Checked solid bodies: {itf.get('checked')} | Interferences: {itf.get('count')} | Unchecked: {len(itf.get('unchecked', []))}")
    for x in itf.get("interferences", []):
        print(f"  CLASH: {x['a']} <-> {x['b']} | vol={x['volume_mm3']:.4f} mm3 | center={[round(v, 2) for v in x['center']]}")
    for u in itf.get("unchecked", []):
        print(f"  UNCHECKED: {u}")

    print(f"\n=== CLEARANCE REPORT (< 0.40 mm) ===")
    print(f"Overlaps: {len(clr.get('overlaps', []))} | Near pairs: {len(clr.get('near', []))} | Unchecked: {clr.get('unchecked_count')}")
    for n in clr.get("near", []):
        if n["distance_mm"] > 1e-4:
            print(f"  NEAR: {n['a']} <-> {n['b']} | dist={n['distance_mm']:.4f} mm | at={[round(v, 2) for v in n['from']]}")
    return itf.get("count", 0), len(itf.get("unchecked", []))


def main():
    ENC_OUT.mkdir(parents=True, exist_ok=True)
    export_reference_models()
    export_kicad_pcb_step()
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = pathlib.Path(td)
        run_build(tmp_dir, "build_bottom_tub.json", build_bottom_tub_cmds(True), "bottom_tub.json",
                  [ENC_OUT / "bottom_tub.step", ENC_OUT / "bottom_tub.stl"])
        run_build(tmp_dir, "build_top_bezel.json", build_top_bezel_cmds(True), "top_bezel.json",
                  [ENC_OUT / "top_bezel.step", ENC_OUT / "top_bezel.stl"])
        run_build(tmp_dir, "build_button_cap.json", build_button_cap_cmds(True), "button_cap.json",
                  [ENC_OUT / "button_cap.step", ENC_OUT / "button_cap.stl"])
        run_build(tmp_dir, "build_assembly.json", build_assembly_cmds(), None,
                  [ENC_OUT / "assembly.step"])
        make_assembly_paths_relative(ENC_DIR / "assembly.json")
        clashes, unchecked = run_collision_and_clearance(tmp_dir)
    if clashes > 0 or unchecked > 0:
        raise SystemExit(1)
    print("\nALL COLLISION CHECKS PASSED (0 interferences, 0 unchecked)!")


if __name__ == "__main__":
    main()
