"""Parametric SolidCraft enclosure builder for hygrothermograph-calendar.

Generates Git-friendly native .json designs + STEP/STL exports + snapshots in output/.

Dimensions grounded in:
  - GDEY027T91 landscape (FPC right): 70.42 x 45.80 x 1.00 mm, AA 57.29 x 38.19 mm (-2.75 mm X offset)
  - Single 18650 battery holder: 76.0 x 21.0 x 19.0 mm (horizontal low rear base)
  - Two top buttons (Calendar / Forecast): 16.0 x 8.0 mm keycaps, 36 mm pitch
  - SHT40 isolated left-side vent bay (4 horizontal slots above 18650, away from TP4056 / ESP32 heat)
  - USB-C charging port (TYPE-C-31-M-17) on rear back plate just above 18650 bay
  - Standardized M3 DIN912 screws + M3x5x5.0 heat-set inserts (dia 4.5 x 6.0 mm boss holes)
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess

SCRIPT_DIR = Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
OUT_DIR = ENC_DIR / "output"

# Core geometry constants (mm)
OUTER_W = 90.0
WALL = 2.6
BASE_D = 46.0
FRONT_CHIN_H = 6.0
TILT_DEG = 68.0
TILT_RAD = math.radians(TILT_DEG)
COS = math.cos(TILT_RAD)
SIN = math.sin(TILT_RAD)
SLOPE_LEN = 62.0

TOP_Y = SLOPE_LEN * COS
TOP_Z = FRONT_CHIN_H + SLOPE_LEN * SIN
BACK_BEVEL = 4.0

SLOPED_MID = 31.0
WIN_CX = -2.75  # AA shifted left because FPC exits right
WIN_W = 59.0
WIN_H = 39.8

BACK_T = 2.8
INNER_BACK_Y = BASE_D - BACK_T

# Standardized M3 heat-set insert bosses (joined solidly into inner side walls)
BOSS_XS = (-38.1, 38.1)
BOSS_ZS = (26.5, 51.5)
BOSS_OD = 9.0
BOSS_ID = 4.5
BOSS_LEN = 10.0

FRONT_PLANE = {
    "origin": [0, round(SLOPED_MID * COS, 4), round(FRONT_CHIN_H + SLOPED_MID * SIN, 4)],
    "x_dir": [1, 0, 0],
    "y_dir": [0, round(COS, 6), round(SIN, 6)],
}


def rr(cx: float, cy: float, w: float, h: float, r: float) -> dict:
    return {
        "command": "sketch.rectangle.rounded",
        "params": {
            "p0": [round(cx - w / 2, 3), round(cy - h / 2, 3)],
            "p1": [round(cx + w / 2, 3), round(cy + h / 2, 3)],
            "radius": r,
        },
    }


def run_solidcraft(label: str, commands: list[dict], save_path: Path, exports: list[Path] | None = None) -> None:
    tmp_script = OUT_DIR / f"_tmp_{label}.json"
    tmp_script.write_text(json.dumps({"commands": commands}, indent=2), encoding="utf-8")
    args = ["solidcraft", "run", str(tmp_script), "--save", str(save_path)]
    for exp in exports or []:
        args.extend(["--out", str(exp)])
    try:
        print(f"\n=== Building {label} ===")
        subprocess.run(args, check=True)
    finally:
        if tmp_script.exists():
            tmp_script.unlink()


def eval_part(file_path: Path) -> None:
    print(f"\n=== Checking {file_path.name} ===")
    res = subprocess.run(["solidcraft", "eval", "--in", str(file_path)], capture_output=True, text=True, check=True)
    parsed = json.loads(res.stdout)
    for b in parsed.get("bodies", []):
        mn = ",".join(f"{v:.1f}" for v in b["bbox"]["min"])
        mx = ",".join(f"{v:.1f}" for v in b["bbox"]["max"])
        shells = b.get("kernel", {}).get("shells")
        print(
            f"  Body {b['name']}: closed={b['closed']}, shells={shells}, "
            f"vol={b['volume_mm3']:.1f} mm3, faces={b['faces']}, bbox=[{mn}]..[{mx}]"
        )
        if b["closed"] is not True:
            raise RuntimeError(f"Body {b['name']} is NOT closed!")
        if shells != 1:
            raise RuntimeError(f"Body {b['name']} has shells={shells} (expected 1)!")
    if parsed.get("open_bodies_skipped", 0) > 0:
        raise RuntimeError(f"open_bodies_skipped = {parsed['open_bodies_skipped']}")


def snap(file_path: Path, out_png: Path, view: str) -> None:
    subprocess.run(
        ["solidcraft", "snapshot", str(file_path), "--out", str(out_png), "--view", view, "--width", "960", "--height", "720"],
        check=True,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    btn_cy = (TOP_Y + BASE_D - BACK_BEVEL) / 2

    main_shell_cmds = [
        {"command": "sketch.create", "params": {"plane": "YZ", "name": "OuterProfile"}},
        {
            "command": "sketch.line",
            "params": {
                "points": [
                    [0, 0],
                    [BASE_D, 0],
                    [BASE_D, round(TOP_Z - BACK_BEVEL, 3)],
                    [BASE_D - BACK_BEVEL, round(TOP_Z, 3)],
                    [round(TOP_Y, 3), round(TOP_Z, 3)],
                    [0, FRONT_CHIN_H],
                ],
                "closed": True,
            },
        },
        {
            "command": "solid.extrude",
            "params": {
                "sketch": "OuterProfile",
                "distance": OUTER_W,
                "direction": "symmetric",
                "operation": "new_body",
                "body_name": "MainShell",
            },
        },
        {"command": "solid.shell", "params": {"bodies": ["MainShell"], "faces": [[0, BASE_D, 25]], "thickness": WALL}},
        {"command": "sketch.create", "params": {"plane": FRONT_PLANE, "name": "DisplayWindow"}},
        rr(WIN_CX, 0, WIN_W, WIN_H, 1.5),
        {
            "command": "solid.extrude",
            "params": {"sketch": "DisplayWindow", "distance": 10.0, "direction": "negative", "operation": "cut", "target": ["MainShell"]},
        },
        {"command": "sketch.create", "params": {"plane": "XY", "offset": round(TOP_Z, 3), "name": "TopButtons"}},
        rr(-18, btn_cy, 16.0, 8.0, 2.0),
        rr(18, btn_cy, 16.0, 8.0, 2.0),
        {
            "command": "solid.extrude",
            "params": {"sketch": "TopButtons", "distance": 10.0, "direction": "negative", "operation": "cut", "target": ["MainShell"]},
        },
        # 4 horizontal SHT40 ventilation slots positioned above the 18650 battery bay (Z = 26..38 mm)
        {"command": "sketch.create", "params": {"plane": "YZ", "offset": -(OUTER_W / 2), "name": "Sht40Vents"}},
        *[rr(26, vz, 13.0, 2.0, 0.9) for vz in (26, 30, 34, 38)],
        {
            "command": "solid.extrude",
            "params": {"sketch": "Sht40Vents", "distance": 8.0, "direction": "positive", "operation": "cut", "target": ["MainShell"]},
        },
        # 4 internal M3x5x5.0 heat-set insert bosses joined cleanly into side walls
        {"command": "sketch.create", "params": {"plane": "XZ", "offset": round(INNER_BACK_Y, 3), "name": "M3Bosses"}},
        *[
            step
            for bx in BOSS_XS
            for bz in BOSS_ZS
            for step in (
                {"command": "sketch.circle.center", "params": {"center": [bx, -bz], "radius": BOSS_OD / 2}},
                {"command": "sketch.circle.center", "params": {"center": [bx, -bz], "radius": BOSS_ID / 2}},
            )
        ],
        {
            "command": "solid.extrude",
            "params": {"sketch": "M3Bosses", "distance": BOSS_LEN, "direction": "negative", "operation": "join", "target": ["MainShell"]},
        },
        {
            "command": "appearance.assign",
            "params": {"bodies": ["MainShell"], "color": "#E8E6DF", "pbr": {"metallic": 0.0, "roughness": 0.65, "dielectric_ior": 1.5}},
        },
    ]

    lid_clear = 0.25
    lid_w = OUTER_W - 2 * WALL - 2 * lid_clear
    lid_z0 = WALL + lid_clear
    lid_z1 = TOP_Z - BACK_BEVEL - WALL - lid_clear
    lid_h = lid_z1 - lid_z0
    lid_zc = (lid_z0 + lid_z1) / 2

    back_plate_cmds = [
        {"command": "sketch.create", "params": {"plane": "XZ", "offset": round(INNER_BACK_Y, 3), "name": "BackPlateOutline"}},
        rr(0, -lid_zc, lid_w, lid_h, 2.0),
        *[
            {"command": "sketch.circle.center", "params": {"center": [bx, -bz], "radius": 1.7}}
            for bx in BOSS_XS
            for bz in BOSS_ZS
        ],
        rr(0, -26.5, 10.0, 4.0, 1.8),  # USB-C charging port right above 18650 bay
        {
            "command": "solid.extrude",
            "params": {"sketch": "BackPlateOutline", "distance": BACK_T, "direction": "positive", "operation": "new_body", "body_name": "BackPlate"},
        },
        {
            "command": "appearance.assign",
            "params": {"bodies": ["BackPlate"], "color": "#5A5E63", "pbr": {"metallic": 0.0, "roughness": 0.6, "dielectric_ior": 1.5}},
        },
    ]

    button_caps_cmds = [
        {"command": "sketch.create", "params": {"plane": "XY", "offset": round(TOP_Z - WALL - 1.6, 3), "name": "CapFlange"}},
        rr(-18, btn_cy, 18.4, 10.4, 2.4),
        rr(18, btn_cy, 18.4, 10.4, 2.4),
        {
            "command": "solid.extrude",
            "params": {"sketch": "CapFlange", "distance": 1.6, "direction": "positive", "operation": "new_body", "body_name": "ButtonCaps"},
        },
        {"command": "sketch.create", "params": {"plane": "XY", "offset": round(TOP_Z - WALL, 3), "name": "CapTop"}},
        rr(-18, btn_cy, 15.4, 7.4, 1.8),
        rr(18, btn_cy, 15.4, 7.4, 1.8),
        {
            "command": "solid.extrude",
            "params": {"sketch": "CapTop", "distance": round(WALL + 2.2, 3), "direction": "positive", "operation": "join", "target": ["ButtonCaps"]},
        },
        {
            "command": "appearance.assign",
            "params": {"bodies": ["ButtonCaps", "ButtonCaps (2)"], "color": "#2B2E33", "pbr": {"metallic": 0.0, "roughness": 0.5, "dielectric_ior": 1.5}},
        },
    ]

    main_path = ENC_DIR / "main_shell.json"
    back_path = ENC_DIR / "back_plate.json"
    caps_path = ENC_DIR / "button_caps.json"

    run_solidcraft("main_shell", main_shell_cmds, main_path, [OUT_DIR / "main_shell.step", OUT_DIR / "main_shell.stl"])
    run_solidcraft("back_plate", back_plate_cmds, back_path, [OUT_DIR / "back_plate.step", OUT_DIR / "back_plate.stl"])
    run_solidcraft("button_caps", button_caps_cmds, caps_path, [OUT_DIR / "button_caps.step", OUT_DIR / "button_caps.stl"])

    asm_cmds = [
        *main_shell_cmds,
        *back_plate_cmds,
        *button_caps_cmds,
        {"command": "sketch.create", "params": {"plane": "XY", "offset": 2.8, "name": "Ref18650Sketch"}},
        rr(0, 31.7, 76.0, 21.0, 2.0),
        {
            "command": "solid.extrude",
            "params": {"sketch": "Ref18650Sketch", "distance": 19.0, "direction": "positive", "operation": "new_body", "body_name": "Ref18650Holder"},
        },
        {"command": "appearance.assign", "params": {"bodies": ["Ref18650Holder"], "color": "#2F6FB4", "opacity": 0.55}},
    ]
    asm_path = ENC_DIR / "assembly_preview.json"
    run_solidcraft("assembly_preview", asm_cmds, asm_path)

    eval_part(main_path)
    eval_part(back_path)
    eval_part(caps_path)

    snap(asm_path, OUT_DIR / "enclosure_iso.png", "iso")
    snap(asm_path, OUT_DIR / "enclosure_back.png", "back")
    snap(asm_path, OUT_DIR / "enclosure_left.png", "left")
    print("\nEnclosure build & validation finished.")


if __name__ == "__main__":
    main()
