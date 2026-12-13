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


SOLIDCRAFT = _find_tool(
    "SOLIDCRAFT_CLI", "solidcraft-cli", ".pixi/envs/base/bin/solidcraft-cli.exe"
)
KICAD_CLI = _find_tool(
    "KICAD_CLI", "kicad-cli", ".pixi/envs/base/kicad/bin/kicad-cli.exe"
)
ENC_DIR = pathlib.Path(__file__).resolve().parent
BIKE_DIR = ENC_DIR.parent
REPO_ROOT = BIKE_DIR.parent
MODEL_DIR = REPO_ROOT / "model"
MODEL_OUT = MODEL_DIR / "output"
EDA_DIR = BIKE_DIR / "eda"
EDA_OUT = EDA_DIR / "output"
ENC_OUT = ENC_DIR / "output"

# Shared frozen mechanical parameters (mm) — Compact Layout + 6-Axis IMU
P = {
    "outer_w": 56.0,
    "outer_l": 101.35,
    "y_mid": -10.325,  # Y span [-61.00, +40.35]
    "corner_r": 5.0,
    "wall": 2.8,  # Inner cavity: 50.4 x 95.75 (X: +/-25.2, Y: -58.20..+37.55)
    "floor_t": 2.40,  # Flat bottom floor Z = 0.00 .. +2.40 (for 3M VHB Garmin adapter)
    "tub_h": 18.60,  # Tub rim at Z = +18.60 (total housing 22.80 mm with 604060 battery)
    "lip_h": 1.20,  # Lap joint Z = +17.40..+18.60
    "bezel_h": 4.20,  # TopBezel top at Z = +22.80
    "cb_seat_z": 5.60,  # Deepened counterbore seat for stock M2.0 x 16 mm screws
    "pcb_z_bot": 15.50,
    "pcb_z_top": 17.10,
    "screw_x": 24.0,
    "screw_y_bot": -57.0,
    "screw_y_top": 36.35,
    "usbc_x_wall": -28.0,
    "usbc_y": -25.0,
    "usbc_z": 13.90,
    "vent_x": 1.5,
    "vent_y": 28.0,
    "btn_x": 16.0,
    "btn_y": -46.5,
    "gnss_x": -9.5,
    "gnss_y": -48.7,  # Y in [-58.2, -39.2] (bottom-left chin)
}


def cmd(name, params):
    return {"command": name, "params": params}


def add_rounded_box(
    cmds,
    name_prefix,
    w,
    l,
    h,
    cx,
    cy,
    z_bot,
    r,
    op="new_body",
    body_name=None,
    targets=None,
):
    is_tool = op != "new_body"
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
        cmds.append(
            cmd(
                "solid.fillet",
                {
                    "edges": [
                        [cx + hx, cy + hy, zm],
                        [cx - hx, cy + hy, zm],
                        [cx + hx, cy - hy, zm],
                        [cx - hx, cy - hy, zm],
                    ],
                    "radius": r,
                    "name": f"{name_prefix}Fillet",
                },
            )
        )
    if is_tool:
        cmds.append(
            cmd(
                "solid.combine",
                {
                    "target": targets[0],  # ty: ignore[not-subscriptable]
                    "tools": [tool_body],
                    "operation": op,
                    "name": f"{name_prefix}Combine",
                },
            )
        )


def add_cyl_extrude(
    cmds, sk_name, ext_name, cx, cy, r, z_bot, dist, op, body_name=None, targets=None
):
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
    # 1. Outer solid block Z = 0.00 .. +18.60 (flat bottom for Garmin VHB adapter)
    add_rounded_box(
        cmds,
        "TubOuter",
        P["outer_w"],
        P["outer_l"],
        P["tub_h"],
        0.0,
        P["y_mid"],
        0.0,
        P["corner_r"],
        op="new_body",
        body_name="BottomTub",
    )

    # 2. Inner cavity cut Z = +2.40 .. +19.60 (50.4 x 105.4)
    in_w = P["outer_w"] - 2 * P["wall"]
    in_l = P["outer_l"] - 2 * P["wall"]
    add_rounded_box(
        cmds,
        "TubCavity",
        in_w,
        in_l,
        17.20,
        0.0,
        P["y_mid"],
        2.40,
        2.4,
        op="cut",
        targets=["BottomTub"],
    )

    # 3. Join stepped internal screw bosses (4x, lower R=3.20mm for deepened M2x16 counterbore + upper R=2.30mm)
    boss_pts = [
        ("BL", -P["screw_x"], P["screw_y_bot"]),
        ("BR", P["screw_x"], P["screw_y_bot"]),
        ("TL", -P["screw_x"], P["screw_y_top"]),
        ("TR", P["screw_x"], P["screw_y_top"]),
    ]
    for tag, bx, by in boss_pts:
        add_cyl_extrude(
            cmds,
            f"BossLowerSk{tag}",
            f"BossLower{tag}",
            bx,
            by,
            3.20,
            0.50,
            7.10,
            "join",
            targets=["BottomTub"],
        )
        add_cyl_extrude(
            cmds,
            f"BossUpperSk{tag}",
            f"BossUpper{tag}",
            bx,
            by,
            2.30,
            7.00,
            11.60,
            "join",
            targets=["BottomTub"],
        )

    # 4. Join screwless PCB side support ledges (Z = +2.0 .. +15.50) & locating ribs (Z = +15.40 .. +17.00)
    # Left (-X) ledge split around J1 USB-C (Y in [-29.5, -20.5])
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 4.6,
                "width": 49.0,
                "height": 13.50,
                "center": [-23.2, 6.5, 2.0 + 13.50 / 2.0],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbLedgeL_N",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 4.6,
                "width": 3.5,
                "height": 13.50,
                "center": [-23.2, -33.25, 2.0 + 13.50 / 2.0],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbLedgeL_S",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 3.35,
                "width": 49.0,
                "height": 1.60,
                "center": [-23.825, 6.5, 15.40 + 0.80],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbSideRibL_N",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 3.35,
                "width": 3.5,
                "height": 1.60,
                "center": [-23.825, -33.25, 15.40 + 0.80],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbSideRibL_S",
            },
        )
    )
    # Right (+X) ledge extended down bottom-right chin (Y in [-51.0, +31.0])
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 4.6,
                "width": 82.0,
                "height": 13.50,
                "center": [23.2, -10.0, 2.0 + 13.50 / 2.0],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbLedgeR",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 3.35,
                "width": 82.0,
                "height": 1.60,
                "center": [23.825, -10.0, 15.40 + 0.80],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbSideRibR",
            },
        )
    )
    # North locating tabs fused to north inner wall (Y = +37.55)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 8.0,
                "width": 4.70,
                "height": 1.60,
                "center": [-14.0, 35.50, 15.40 + 0.80],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbTabNL",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 8.0,
                "width": 4.70,
                "height": 1.60,
                "center": [14.0, 35.50, 15.40 + 0.80],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbTabNR",
            },
        )
    )
    # South locating tab on bottom-right chin fused to south inner wall (Y = -58.2)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 8.0,
                "width": 5.35,
                "height": 1.60,
                "center": [15.0, -55.825, 15.40 + 0.80],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "PcbTabSR",
            },
        )
    )
    # SW1 tactile switch support post (Z = +2.0 .. +15.45, backing PCB under SW1)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 10.0,
                "width": 8.0,
                "height": 13.45,
                "center": [16.0, -46.5, 2.0 + 13.45 / 2.0],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "Sw1SupportPost",
            },
        )
    )

    # 5. Bottom-left Chin GNSS Cradle Block + coax exit notch facing +Y
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 22.0,
                "width": 19.6,
                "height": 15.50,
                "center": [P["gnss_x"], -48.7, 2.0 + 15.50 / 2.0],
                "operation": "join",
                "targets": ["BottomTub"],
                "name": "GnssCradleJoin",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 18.8,
                "width": 18.8,
                "height": 3.80,
                "center": [P["gnss_x"], P["gnss_y"], 14.70 + 1.90],
                "operation": "cut",
                "targets": ["BottomTub"],
                "name": "GnssPocketCut",
            },
        )
    )
    # GNSS coax exit notch facing +Y: X in [-11.5, -7.5], Y in [-41.8, -38.6], Z in [+9.50, +18.50]
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 4.0,
                "width": 3.2,
                "height": 9.00,
                "center": [P["gnss_x"], -40.2, 9.50 + 4.50],
                "operation": "cut",
                "targets": ["BottomTub"],
                "name": "GnssCoaxNotchCut",
            },
        )
    )

    # 6. Perimeter lap joint step on BottomTub rim + 0.20 mm corner-boss relief under EinkGlass
    add_rounded_box(
        cmds,
        "TubLapStep",
        P["outer_w"] - 2.60,
        P["outer_l"] - 2.60,
        2.20,
        0.0,
        P["y_mid"],
        P["tub_h"] - P["lip_h"],
        3.7,
        op="cut",
        targets=["BottomTub"],
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 46.20,
                "width": 70.82,
                "height": 0.30,
                "center": [0.0, 0.0, 18.55],
                "operation": "cut",
                "targets": ["BottomTub"],
                "name": "EinkBossReliefCut",
            },
        )
    )

    # 7. Screw through-holes & deepened counterbores (stock M2.0 x 16 mm, seat at Z = +9.60)
    for tag, bx, by in boss_pts:
        add_cyl_extrude(
            cmds,
            f"ThruSk{tag}",
            f"ThruCut{tag}",
            bx,
            by,
            1.15,
            P["cb_seat_z"],
            14.00,
            "cut",
            targets=["BottomTub"],
        )
        add_cyl_extrude(
            cmds,
            f"CbSk{tag}",
            f"CbCut{tag}",
            bx,
            by,
            2.10,
            -0.40,
            P["cb_seat_z"] + 0.40,
            "cut",
            targets=["BottomTub"],
        )

    # 8. Stepped USB-C cutout on left -X wall at (-28.0, -25.0, Z = +13.90)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 4.5,
                "width": 9.6,
                "height": 3.8,
                "center": [-26.25, P["usbc_y"], P["usbc_z"]],
                "operation": "new_body",
                "body_name": "Tool_UsbcInner",
                "name": "UsbcInnerCut",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [
                    [-26.25, P["usbc_y"] + 4.8, P["usbc_z"] + 1.9],
                    [-26.25, P["usbc_y"] - 4.8, P["usbc_z"] + 1.9],
                    [-26.25, P["usbc_y"] + 4.8, P["usbc_z"] - 1.9],
                    [-26.25, P["usbc_y"] - 4.8, P["usbc_z"] - 1.9],
                ],
                "radius": 1.3,
                "name": "UsbcInnerFillet",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.combine",
            {
                "target": "BottomTub",
                "tools": ["Tool_UsbcInner"],
                "operation": "cut",
                "name": "UsbcInnerCombine",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 3.7,
                "width": 13.0,
                "height": 6.6,
                "center": [-26.65, P["usbc_y"], P["usbc_z"]],
                "operation": "new_body",
                "body_name": "Tool_UsbcBoot",
                "name": "UsbcBootCut",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [
                    [-26.65, P["usbc_y"] + 6.5, P["usbc_z"] + 3.3],
                    [-26.65, P["usbc_y"] - 6.5, P["usbc_z"] + 3.3],
                    [-26.65, P["usbc_y"] + 6.5, P["usbc_z"] - 3.3],
                    [-26.65, P["usbc_y"] - 6.5, P["usbc_z"] - 3.3],
                ],
                "radius": 2.2,
                "name": "UsbcBootFillet",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.combine",
            {
                "target": "BottomTub",
                "tools": ["Tool_UsbcBoot"],
                "operation": "cut",
                "name": "UsbcBootCombine",
            },
        )
    )

    # 9. Barometer vent pinhole + ePTFE recess through flat floor (Z = 0.00 .. +2.40)
    add_cyl_extrude(
        cmds,
        "VentSk",
        "VentCut",
        P["vent_x"],
        P["vent_y"],
        0.60,
        -0.40,
        3.40,
        "cut",
        targets=["BottomTub"],
    )
    add_cyl_extrude(
        cmds,
        "EptfeRecessSk",
        "EptfeRecessCut",
        P["vent_x"],
        P["vent_y"],
        4.50,
        2.10,
        0.40,
        "cut",
        targets=["BottomTub"],
    )

    # 10. Ergonomic outer bottom fillet & 45-deg USB-C outer recess chamfer
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [[0.0, P["y_mid"] + P["outer_l"] / 2.0, 0.0]],
                "radius": 1.0,
                "name": "TubBotFillet",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.chamfer",
            {
                "edges": [[P["usbc_x_wall"], P["usbc_y"], P["usbc_z"] - 3.3]],
                "distance": 0.5,
                "name": "UsbcRimChamfer",
            },
        )
    )

    cmds.append(cmd("appearance.assign", {"bodies": ["BottomTub"], "color": "#e5e7eb"}))
    if standalone:
        cmds.append(
            cmd("body.print_face", {"body": "BottomTub", "point": [0.0, 0.0, 0.0]})
        )
        cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def build_top_bezel_cmds(standalone=True):
    cmds = []
    z_base = P["tub_h"]
    # 1. Outer bezel roof Z = +22.60 .. +26.80
    add_rounded_box(
        cmds,
        "BezelOuter",
        P["outer_w"],
        P["outer_l"],
        P["bezel_h"],
        0.0,
        P["y_mid"],
        z_base,
        P["corner_r"],
        op="new_body",
        body_name="TopBezel",
    )

    # 2. Inner perimeter skirt Z = +21.40 .. +22.70
    add_rounded_box(
        cmds,
        "SkirtOuter",
        P["outer_w"] - 3.10,
        P["outer_l"] - 3.10,
        P["lip_h"] + 0.10,
        0.0,
        P["y_mid"],
        z_base - P["lip_h"],
        3.45,
        op="join",
        targets=["TopBezel"],
    )
    add_rounded_box(
        cmds,
        "SkirtInnerCut",
        P["outer_w"] - 2 * P["wall"],
        P["outer_l"] - 2 * P["wall"],
        P["lip_h"] + 0.30,
        0.0,
        P["y_mid"],
        z_base - P["lip_h"] - 0.10,
        2.4,
        op="cut",
        targets=["TopBezel"],
    )

    # 3. 2x bottom-right chin PCB clamping posts
    for tag, px, py, rad in [("PR1", 8.5, -51.0, 1.6), ("PR2", 20.0, -40.5, 1.3)]:
        add_cyl_extrude(
            cmds,
            f"ClampPostSk{tag}",
            f"ClampPostJoin{tag}",
            px,
            py,
            rad,
            17.15,
            1.65,
            "join",
            targets=["TopBezel"],
        )

    # 4. GDEY027T91 panel pocket (46.20 x 70.82, Z = +18.00 .. +19.60)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 46.20,
                "width": 70.82,
                "height": 1.60,
                "center": [0.0, 0.0, 18.00 + 0.80],
                "operation": "cut",
                "targets": ["TopBezel"],
                "name": "EinkPocketCut",
            },
        )
    )

    # 4b. Underside FPC exit relief pocket south of EinkPocketCut (Y in [-38.80, -35.00], Z in [+18.00, +19.50])
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 23.40,
                "width": 3.80,
                "height": 1.50,
                "center": [4.50, -36.90, 18.00 + 0.75],
                "operation": "cut",
                "targets": ["TopBezel"],
                "name": "EinkFpcReliefCut",
            },
        )
    )

    # 5. TemperedGlass lens pocket (45.80 x 66.80, R 1.8, Z = +19.50 .. +20.43)
    add_rounded_box(
        cmds,
        "GlassPocket",
        45.80,
        66.80,
        0.93,
        0.0,
        2.0,
        19.50,
        1.8,
        op="cut",
        targets=["TopBezel"],
    )

    # 6. Viewing Window (40.40 x 59.60, R 1.5)
    add_rounded_box(
        cmds,
        "ViewWin",
        40.40,
        59.60,
        4.00,
        0.0,
        2.75,
        19.50,
        1.5,
        op="cut",
        targets=["TopBezel"],
    )

    # 7. Bottom-left Chin GNSS Radome Recess
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 19.00,
                "width": 19.00,
                "height": 3.20,
                "center": [P["gnss_x"], P["gnss_y"], 18.00 + 1.60],
                "operation": "cut",
                "targets": ["TopBezel"],
                "name": "GnssRadomeCut",
            },
        )
    )

    # 8. 4x M2.0 blind pilot holes
    boss_pts = [
        ("BL", -P["screw_x"], P["screw_y_bot"]),
        ("BR", P["screw_x"], P["screw_y_bot"]),
        ("TL", -P["screw_x"], P["screw_y_top"]),
        ("TR", P["screw_x"], P["screw_y_top"]),
    ]
    for tag, bx, by in boss_pts:
        if tag in ("TL", "TR"):
            add_cyl_extrude(
                cmds,
                f"PilotClearSk{tag}",
                f"PilotClearCut{tag}",
                bx,
                by,
                1.05,
                18.00,
                1.60,
                "cut",
                targets=["TopBezel"],
            )
            add_cyl_extrude(
                cmds,
                f"PilotSk{tag}",
                f"PilotCut{tag}",
                bx,
                by,
                0.875,
                19.50,
                2.50,
                "cut",
                targets=["TopBezel"],
            )
        else:
            add_cyl_extrude(
                cmds,
                f"PilotSk{tag}",
                f"PilotCut{tag}",
                bx,
                by,
                0.875,
                18.00,
                3.80,
                "cut",
                targets=["TopBezel"],
            )

    # 9. Single button cavities at (0.0, -44.2) — BtnMemCut R=5.00 mm (clear of FPC bend)
    # Membrane sits at Z = +18.70 .. +19.00 (clears SW1 plunger at Z_enc = +18.685)
    add_cyl_extrude(
        cmds,
        "BtnMemSk",
        "BtnMemCut",
        P["btn_x"],
        P["btn_y"],
        5.00,
        18.00,
        1.00,
        "cut",
        targets=["TopBezel"],
    )
    add_cyl_extrude(
        cmds,
        "BtnFlangeSk",
        "BtnFlangeCut",
        P["btn_x"],
        P["btn_y"],
        4.40,
        18.90,
        1.50,
        "cut",
        targets=["TopBezel"],
    )
    add_cyl_extrude(
        cmds,
        "BtnThruSk",
        "BtnThruCut",
        P["btn_x"],
        P["btn_y"],
        3.70,
        20.30,
        3.20,
        "cut",
        targets=["TopBezel"],
    )

    # 10. Ergonomic outer top fillet & 45-deg chamfers on viewing window and button bore
    z_top = z_base + P["bezel_h"]
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [[0.0, P["y_mid"] + P["outer_l"] / 2.0, z_top]],
                "radius": 1.5,
                "name": "BezelTopFillet",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.chamfer",
            {
                "edges": [[0.0, 32.55, z_top]],
                "distance": 1.2,
                "name": "ViewWinChamfer",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.chamfer",
            {
                "edges": [[P["btn_x"] + 3.70, P["btn_y"], z_top]],
                "distance": 0.5,
                "name": "BtnRimChamfer",
            },
        )
    )

    cmds.append(cmd("appearance.assign", {"bodies": ["TopBezel"], "color": "#f4f5f7"}))
    if standalone:
        cmds.append(
            cmd(
                "body.print_face",
                {"body": "TopBezel", "point": [0.0, 36.30, z_base + P["bezel_h"]]},
            )
        )
        cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def build_button_cap_cmds(standalone=True):
    cmds = []
    bx, by = P["btn_x"], P["btn_y"]
    add_cyl_extrude(
        cmds,
        "CapFlangeSk",
        "CapFlangeExtrude",
        bx,
        by,
        4.20,
        19.00,
        1.00,
        "new_body",
        body_name="ButtonCap",
    )
    add_cyl_extrude(
        cmds,
        "CapStemSk",
        "CapStemExtrude",
        bx,
        by,
        3.40,
        20.00,
        3.90,
        "join",
        targets=["ButtonCap"],
    )
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [[bx + 3.40, by, 23.90]],
                "radius": 1.0,
                "name": "CapTopFillet",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.fillet",
            {
                "edges": [[bx + 3.40, by, 20.00]],
                "radius": 0.4,
                "name": "CapRootFillet",
            },
        )
    )
    cmds.append(cmd("appearance.assign", {"bodies": ["ButtonCap"], "color": "#d1d5db"}))
    if standalone:
        cmds.append(
            cmd("body.print_face", {"body": "ButtonCap", "point": [bx, by, 19.00]})
        )
        cmds.append(cmd("document.inspect", {"measure": True}))
    return cmds


def add_eink_and_fpc_cmds(cmds):
    """Add GDEY027T91 panel and folded 3D 24-pin FPC commands.

    Parameters
    ----------
    cmds : list
        Command list to append SolidCraft commands to.
    """
    # 1. GlassSubstrate: 45.80 x 70.42 x 0.50 mm, Z = +18.60 .. +19.10
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 45.80,
                "width": 70.42,
                "height": 0.50,
                "center": [0.0, 0.0, 18.85],
                "operation": "new_body",
                "body_name": "EinkGlass",
                "name": "EinkGlassBox",
            },
        )
    )
    # 2. FrontLaminate: 45.80 x 66.42 x 0.50 mm, Z = +19.10 .. +19.60, with ActiveArea pocket cut
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 45.80,
                "width": 66.42,
                "height": 0.50,
                "center": [0.0, 2.0, 19.35],
                "operation": "new_body",
                "body_name": "EinkFrontLam",
                "name": "EinkFrontLamBox",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 38.19,
                "width": 57.29,
                "height": 0.04,
                "center": [0.0, 2.75, 19.60],
                "operation": "cut",
                "targets": ["EinkFrontLam"],
                "name": "EinkActivePocketCut",
            },
        )
    )
    # 3. ActiveArea: 38.19 x 57.29 x 0.02 mm, Z = +19.58 .. +19.60 (0.000 mm3 overlap)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 38.19,
                "width": 57.29,
                "height": 0.02,
                "center": [0.0, 2.75, 19.59],
                "operation": "new_body",
                "body_name": "EinkActiveArea",
                "name": "EinkActiveAreaBox",
            },
        )
    )

    # 4. Smooth stress-free 180-deg semicircle U-bend FPC (0.14 mm polyimide flex, R_mid = 2.40 mm)
    # 4a. Glass-ledge bond + 0.60 mm straight exit buffer: X in [-6.50, +5.50], Y in [-35.81, -33.21], Z in [+19.10, +19.24]
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 12.00,
                "width": 2.60,
                "height": 0.14,
                "center": [-0.50, -34.51, 19.17],
                "operation": "new_body",
                "body_name": "EinkFpcFlex",
                "name": "FpcBondBox",
            },
        )
    )
    # 4b. 180-deg semicircle U-bend centered at (Y_c = -35.81, Z_c = +16.77), R_in=2.33, R_out=2.47
    # Extruded across full X in [-6.50, +15.36] (width 21.86 mm), then trimmed to exact developable L-step dog-leg
    import math as _m

    yc, zc = -35.81, 16.77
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
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [-6.50, 0.0, 0.0],
                    "x_dir": [0, 1, 0],
                    "y_dir": [0, 0, 1],
                },
                "name": "FpcUbendSk",
            },
        )
    )
    cmds.append(cmd("sketch.line", {"points": outer_pts + inner_pts, "closed": True}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "solid.extrude",
            {
                "sketch": "FpcUbendSk",
                "distance": 21.86,
                "direction": "positive",
                "operation": "join",
                "targets": ["EinkFpcFlex"],
                "name": "FpcUbendExt",
            },
        )
    )
    # Trim top half X > +5.50 before s=2.0 mm (Z > +18.80)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 10.50,
                "width": 3.50,
                "height": 1.20,
                "center": [10.75, -37.25, 19.40],
                "operation": "cut",
                "targets": ["EinkFpcFlex"],
                "name": "FpcUbendTopTrim",
            },
        )
    )
    # Trim bottom half X < +2.86 after s=4.0 mm (Z < +17.15)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 9.86,
                "width": 3.50,
                "height": 3.15,
                "center": [-2.07, -37.25, 15.575],
                "operation": "cut",
                "targets": ["EinkFpcFlex"],
                "name": "FpcUbendBotTrim",
            },
        )
    )

    # 4c. Horizontal tail along F.Cu into J2 mouth (Y in [-35.81, -24.95], Z in [+14.30, +14.44])
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 12.50,
                "width": 10.86,
                "height": 0.14,
                "center": [9.11, -30.38, 14.37],
                "operation": "join",
                "targets": ["EinkFpcFlex"],
                "name": "FpcTailBox",
            },
        )
    )

    # 4d. FPC Stiffener (0.16 mm on +Z side facing F.Cu, Y in [-29.95, -24.95], Z in [+14.44, +14.60])
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 12.50,
                "width": 5.00,
                "height": 0.16,
                "center": [9.11, -27.45, 14.52],
                "operation": "new_body",
                "body_name": "EinkFpcStiffener",
                "name": "FpcStiffBox",
            },
        )
    )
    # 4e. FPC Gold Contacts (11.80 x 3.65 x 0.02 mm on -Z side facing away from F.Cu, Z in [+14.28, +14.30])
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 11.80,
                "width": 3.65,
                "height": 0.02,
                "center": [9.11, -26.775, 14.29],
                "operation": "new_body",
                "body_name": "EinkFpcContacts",
                "name": "FpcContactsBox",
            },
        )
    )

    cmds.append(cmd("appearance.assign", {"bodies": ["EinkGlass"], "color": "#cfd6dc"}))
    cmds.append(
        cmd("appearance.assign", {"bodies": ["EinkFrontLam"], "color": "#f2f2ee"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["EinkActiveArea"], "color": "#111827"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["EinkFpcFlex"], "color": "#c47a2c"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["EinkFpcStiffener"], "color": "#2b4c7e"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["EinkFpcContacts"], "color": "#d4af37"})
    )


def add_gnss_coax_cmds(cmds):
    """Add routed 1.13 mm GNSS coaxial cable commands from patch to J4.

    Parameters
    ----------
    cmds : list
        Command list to append SolidCraft commands to.
    """
    # Horizontal run at Z = +10.50 (> 1.0 mm above Battery604060 top Z=+8.90, > 2.5 mm below F.Cu parts)
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [0.0, 0.0, 10.50],
                    "x_dir": [1, 0, 0],
                    "y_dir": [0, 1, 0],
                },
                "name": "CoaxRunPathSk",
            },
        )
    )
    cmds.append(
        cmd(
            "sketch.line",
            {
                "points": [
                    [-9.50, -39.40],
                    [-9.50, -36.50],
                    [15.50, -36.50],
                    [15.50, 8.50],
                ],
                "closed": False,
            },
        )
    )
    cmds.append(cmd("sketch.fillet", {"a": "l1", "b": "l2", "radius": 2.5}))
    cmds.append(cmd("sketch.fillet", {"a": "l2", "b": "l3", "radius": 2.5}))
    cmds.append(cmd("sketch.finish", {}))

    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [-9.50, -39.40, 10.50],
                    "x_dir": [1, 0, 0],
                    "y_dir": [0, 0, 1],
                },
                "name": "CoaxProfSk",
            },
        )
    )
    cmds.append(cmd("sketch.circle.center", {"center": [0.0, 0.0], "radius": 0.565}))
    cmds.append(cmd("sketch.finish", {}))

    cmds.append(
        cmd(
            "solid.sweep",
            {
                "sketch": "CoaxProfSk",
                "path_sketch": "CoaxRunPathSk",
                "path": ["l1", "a1", "l2", "a2", "l3"],
                "operation": "new_body",
                "body_name": "GnssCoaxCable",
                "name": "CoaxRunSweep",
            },
        )
    )
    # Vertical drop riser at (-9.50, -39.40, Z=10.50..15.45) + short bridge to CoaxExit (Y=-40.20)
    cmds.append(
        cmd(
            "solid.cylinder",
            {
                "radius": 0.565,
                "height": 4.95,
                "base": [-9.50, -39.40, 10.50],
                "axis": [0, 0, 1],
                "operation": "join",
                "targets": ["GnssCoaxCable"],
                "name": "CoaxAntRiser",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.cylinder",
            {
                "radius": 0.565,
                "height": 0.80,
                "base": [-9.50, -40.20, 15.45],
                "axis": [0, 1, 0],
                "operation": "join",
                "targets": ["GnssCoaxCable"],
                "name": "CoaxAntStubJoin",
            },
        )
    )
    # Vertical U.FL plug riser at J4 (15.50, 8.50, Z=10.50..14.20)
    cmds.append(
        cmd(
            "solid.cylinder",
            {
                "radius": 0.565,
                "height": 3.70,
                "base": [15.50, 8.50, 10.50],
                "axis": [0, 0, 1],
                "operation": "join",
                "targets": ["GnssCoaxCable"],
                "name": "CoaxUflRiser",
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["GnssCoaxCable"], "color": "#1e293b"})
    )


def build_assembly_cmds():
    cmds = []
    # Insert standalone enclosure parts
    cmds.append(
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "bottom_tub.json"), "name": "BottomTubComp"},
        )
    )
    cmds.append(
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "top_bezel.json"), "name": "TopBezelComp"},
        )
    )
    cmds.append(
        cmd(
            "component.insert_design",
            {"path": str(ENC_DIR / "button_cap.json"), "name": "ButtonCapComp"},
        )
    )

    # Insert real KiCad PCB STEP (B.Cu at Z=+17.10, F.Cu at Z=+15.50, Y_enc = Y_pcb - 53.0)
    pcb_mat = [-1, 0, 0, 22.0, 0, 1, 0, -53.0, 0, 0, -1, 17.10, 0, 0, 0, 1]
    cmds.append(
        cmd(
            "file.insert_step",
            {
                "path": str(EDA_OUT / "bike-speedometer-pcb.step"),
                "name": "KiCadPCB",
                "matrix": pcb_mat,
                "link": True,
            },
        )
    )

    # Insert off-board component models
    cmds.append(
        cmd(
            "component.insert_design",
            {
                "path": str(MODEL_DIR / "lipo_604060.json"),
                "name": "Battery604060",
                "translate": [0.0, -8.5, 2.9],
            },
        )
    )
    cmds.append(
        cmd(
            "component.insert_design",
            {
                "path": str(MODEL_DIR / "gnss_active_18x18.json"),
                "name": "GnssActivePatch",
                "matrix": [
                    -1,
                    0,
                    0,
                    P["gnss_x"],
                    0,
                    -1,
                    0,
                    P["gnss_y"],
                    0,
                    0,
                    1,
                    14.7,
                    0,
                    0,
                    0,
                    1,
                ],
            },
        )
    )
    cmds.append(
        cmd(
            "component.insert_design",
            {
                "path": str(MODEL_DIR / "tempered_glass_45x66.json"),
                "name": "TemperedGlass",
                "translate": [0.0, 2.0, 19.6],
            },
        )
    )

    # Add strict E-ink panel + smooth U-bend FPC + GNSS coax + mated JST PHR-2 battery plug & wire bundle
    add_eink_and_fpc_cmds(cmds)
    add_gnss_coax_cmds(cmds)

    # Mated JST PHR-2 battery plug (at inward-facing J3 mouth X=-12.125, extending +3.50 mm inward to X=-8.575)
    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 3.50,
                "width": 5.80,
                "height": 4.40,
                "center": [-10.325, -7.50, 13.25],
                "operation": "new_body",
                "body_name": "JstPhr2Plug",
                "name": "JstPhr2PlugBox",
            },
        )
    )
    # 26AWG twin-lead battery wire bundle (dia 2.0 mm) curving from PHR-2 rear (-8.55, -7.50, 13.25) to PCM (0, +23.0, 10.20)
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [0.0, 0.0, 10.20],
                    "x_dir": [1, 0, 0],
                    "y_dir": [0, 1, 0],
                },
                "name": "BatWirePathSk",
            },
        )
    )
    cmds.append(
        cmd(
            "sketch.line",
            {
                "points": [[-3.50, -7.50], [-1.00, 0.00], [0.00, 23.00]],
                "closed": False,
            },
        )
    )
    cmds.append(cmd("sketch.fillet", {"a": "l1", "b": "l2", "radius": 4.0}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [-3.50, -7.50, 10.20],
                    "x_dir": [0, 1, 0],
                    "y_dir": [0, 0, 1],
                },
                "name": "BatWireProfSk",
            },
        )
    )
    cmds.append(cmd("sketch.circle.center", {"center": [0.0, 0.0], "radius": 1.00}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "solid.sweep",
            {
                "sketch": "BatWireProfSk",
                "path_sketch": "BatWirePathSk",
                "path": ["l1", "a1", "l2"],
                "operation": "new_body",
                "body_name": "BatteryWireBundle",
                "name": "BatWireSweep",
            },
        )
    )
    # Entry bridge from JstPhr2Plug rear (-8.55, -7.50, 13.25) to (-3.50, -7.50, 10.20)
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [0.0, -7.50, 0.0],
                    "x_dir": [1, 0, 0],
                    "y_dir": [0, 0, 1],
                },
                "name": "BatWireEntryPathSk",
            },
        )
    )
    cmds.append(
        cmd(
            "sketch.line",
            {
                "points": [[-8.55, 13.25], [-5.50, 13.25], [-3.50, 10.20]],
                "closed": False,
            },
        )
    )
    cmds.append(cmd("sketch.fillet", {"a": "l1", "b": "l2", "radius": 2.2}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "sketch.create",
            {
                "plane": {
                    "origin": [-8.55, -7.50, 13.25],
                    "x_dir": [0, 1, 0],
                    "y_dir": [0, 0, 1],
                },
                "name": "BatWireEntryProfSk",
            },
        )
    )
    cmds.append(cmd("sketch.circle.center", {"center": [0.0, 0.0], "radius": 1.00}))
    cmds.append(cmd("sketch.finish", {}))
    cmds.append(
        cmd(
            "solid.sweep",
            {
                "sketch": "BatWireEntryProfSk",
                "path_sketch": "BatWireEntryPathSk",
                "path": ["l1", "a1", "l2"],
                "operation": "join",
                "targets": ["BatteryWireBundle"],
                "name": "BatWireEntrySweep",
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["JstPhr2Plug"], "color": "#f1f5f9"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["BatteryWireBundle"], "color": "#dc2626"})
    )

    cmds.append(
        cmd(
            "solid.box",
            {
                "length": 38.0,
                "width": 64.0,
                "height": 1.50,
                "center": [0.0, -1.0, 17.85],
                "operation": "new_body",
                "body_name": "EvaFoamPad",
                "name": "RefEvaFoam",
            },
        )
    )
    cmds.append(
        cmd(
            "solid.cylinder",
            {
                "radius": 4.90,
                "height": 0.30,
                "base": [P["btn_x"], P["btn_y"], 18.70],
                "axis": [0, 0, 1],
                "operation": "new_body",
                "body_name": "SiliconeMembrane",
                "name": "RefMemExtrude",
            },
        )
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["EvaFoamPad"], "color": "#1f2937"})
    )
    cmds.append(
        cmd("appearance.assign", {"bodies": ["SiliconeMembrane"], "color": "#f97316"})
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


def export_reference_models():
    MODEL_OUT.mkdir(parents=True, exist_ok=True)
    for model_json in sorted(MODEL_DIR.glob("*.json")):
        out_step = MODEL_OUT / f"{model_json.stem}.step"
        r = subprocess.run(
            [SOLIDCRAFT, "run", "--in", str(model_json), "--out", str(out_step)],
            capture_output=True,
            text=True,
            check=True,
        )
        if r.returncode != 0:
            raise SystemExit(
                f"FAILED exporting {model_json.name}:\n{r.stdout}\n{r.stderr}"
            )
    print(f"Exported reference model STEPs to {MODEL_OUT.relative_to(REPO_ROOT)}")


def export_kicad_pcb_step():
    EDA_OUT.mkdir(parents=True, exist_ok=True)
    pcb_path = EDA_DIR / "bike-speedometer.kicad_pcb"
    out_step = EDA_OUT / "bike-speedometer-pcb.step"
    r = subprocess.run(
        [
            KICAD_CLI,
            "pcb",
            "export",
            "step",
            "--drill-origin",
            "--subst-models",
            "-f",
            "-o",
            str(out_step),
            str(pcb_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    if r.returncode != 0:
        raise SystemExit(f"FAILED kicad-cli step export:\n{r.stdout}\n{r.stderr}")
    if "Could not add 3D model" in (r.stdout + r.stderr):
        raise SystemExit(
            f"Missing 3D model warning in kicad-cli output:\n{r.stdout}\n{r.stderr}"
        )
    print(f"Exported KiCad PCB STEP to {out_step.relative_to(REPO_ROOT)}")


def run_build(tmp_dir, script_name, cmds, save_name, out_paths=()):
    sp = tmp_dir / script_name
    sp.write_text(json.dumps({"commands": cmds}, indent=2), encoding="utf-8")
    args = [SOLIDCRAFT, "run", str(sp)]
    if save_name:
        args.extend(["--save", str(ENC_DIR / save_name)])
    for op in out_paths:
        args.extend(["--out", str(op)])
    r = subprocess.run(
        args,
        capture_output=True,
        text=True,
        check=True,
    )
    if r.returncode != 0:
        print(f"FAILED {script_name}:\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}")
        raise SystemExit(r.returncode)
    data = json.loads(r.stdout)
    if data.get("open_bodies_skipped"):
        raise SystemExit(
            f"{script_name}: open_bodies_skipped={data.get('open_bodies_skipped')}"
        )
    print(
        f"Built {save_name or 'assembly.json'} OK (warnings={len(data.get('warnings', []))})"
    )


def make_assembly_paths_relative(asm_path: pathlib.Path):
    """Ensure no machine-specific absolute paths are stored in assembly.json.

    Parameters
    ----------
    asm_path : pathlib.Path
        Path to the saved ``assembly.json`` file to rewrite in place.
    """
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
    chk_script.write_text(
        json.dumps(
            {
                "commands": [
                    cmd("inspect.interference", {"skip_within": "component"}),
                    cmd(
                        "inspect.clearance",
                        {"clearance": 0.40, "skip_within": "component"},
                    ),
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    r = subprocess.run(
        [
            SOLIDCRAFT,
            "run",
            str(chk_script),
            "--in",
            str(ENC_DIR / "assembly.json"),
            "--results",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    if r.returncode != 0:
        print("COLLISION CHECK FAILED:\n", r.stderr)
        raise SystemExit(r.returncode)
    steps = json.loads(r.stdout)
    itf = steps[0]
    clr = steps[1]
    print("\n=== INTERFERENCE REPORT ===")
    print(
        f"Checked solid bodies: {itf.get('checked')} | Interferences: {itf.get('count')} | Unchecked: {len(itf.get('unchecked', []))}"
    )
    for x in itf.get("interferences", []):
        print(
            f"  CLASH: {x['a']} <-> {x['b']} | vol={x['volume_mm3']:.4f} mm3 | center={[round(v, 2) for v in x['center']]}"
        )
    for u in itf.get("unchecked", []):
        print(f"  UNCHECKED: {u}")

    print("\n=== CLEARANCE REPORT (< 0.40 mm) ===")
    print(
        f"Overlaps: {len(clr.get('overlaps', []))} | Near pairs: {len(clr.get('near', []))} | Unchecked: {clr.get('unchecked_count')}"
    )
    for n in clr.get("near", []):
        if n["distance_mm"] > 1e-4:
            print(
                f"  NEAR: {n['a']} <-> {n['b']} | dist={n['distance_mm']:.4f} mm | at={[round(v, 2) for v in n['from']]}"
            )
    return itf.get("count", 0), len(itf.get("unchecked", []))


def main():
    ENC_OUT.mkdir(parents=True, exist_ok=True)
    export_reference_models()
    export_kicad_pcb_step()
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = pathlib.Path(td)
        run_build(
            tmp_dir,
            "build_bottom_tub.json",
            build_bottom_tub_cmds(True),
            "bottom_tub.json",
            [ENC_OUT / "bottom_tub.step", ENC_OUT / "bottom_tub.stl"],
        )
        run_build(
            tmp_dir,
            "build_top_bezel.json",
            build_top_bezel_cmds(True),
            "top_bezel.json",
            [ENC_OUT / "top_bezel.step", ENC_OUT / "top_bezel.stl"],
        )
        run_build(
            tmp_dir,
            "build_button_cap.json",
            build_button_cap_cmds(True),
            "button_cap.json",
            [ENC_OUT / "button_cap.step", ENC_OUT / "button_cap.stl"],
        )
        run_build(
            tmp_dir,
            "build_assembly.json",
            build_assembly_cmds(),
            None,
            [ENC_OUT / "assembly.step"],
        )
        make_assembly_paths_relative(ENC_DIR / "assembly.json")
        clashes, unchecked = run_collision_and_clearance(tmp_dir)
    if clashes > 0 or unchecked > 0:
        raise SystemExit(1)
    print("\nALL COLLISION CHECKS PASSED (0 interferences, 0 unchecked)!")


if __name__ == "__main__":
    main()
