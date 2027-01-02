"""Shared KiCad 10 footprint exporter (`eda-lib/footprints/blocke.pretty`).

Follows the Reference-First rule: prefers copying official KiCad 10 standard
footprints and already-verified project footprints over hand-drawing approximations.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

# 1. Verified footprints copied directly from tested projects in this repo.
VERIFIED_PROJECT_COPIES: list[tuple[str, str]] = [
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "R0805.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "C0805.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "SOD-123_L2.7-W1.6-LS3.7-RD-1.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "LED0805-RD.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "LED0805-R-RD.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "SOT-363_SC-70-6.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "USB-C-SMD_10P-P1.00-L6.8-W8.9.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "FPC-SMD_24P-P0.50_AFC07-S24ECC-00.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "IND-SMD_L4.9-W4.9_CDRH4D28C.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "PinHeader_1x04_P2.54mm_Horizontal_SHT40.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "PinHeader_1x04_P2.54mm_Buttons.kicad_mod",
    ),
    (
        "hygrothermograph-calendar/eda/hygrothermograph-calendar.pretty",
        "MountingHole_2.2mm_M2_NPTH.kicad_mod",
    ),
    (
        "bike-speedometer/eda/bike-speedometer.pretty",
        "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5.kicad_mod",
    ),
    (
        "bike-speedometer/eda/bike-speedometer.pretty",
        "ESP32-C3-Zero_Castellated.kicad_mod",
    ),
]

# 2. Official KiCad 10 standard library footprints copied verbatim (zero manual guesswork!).
OFFICIAL_KICAD_COPIES: list[str] = [
    "RF_Module.pretty/ESP32-C3-WROOM-02U.kicad_mod",
    "Connector_USB.pretty/USB_C_Receptacle_HRO_TYPE-C-31-M-12.kicad_mod",
    "Sensor_Humidity.pretty/Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad.kicad_mod",
    "Rotary_Encoder.pretty/RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm.kicad_mod",
    "Package_SO.pretty/TSSOP-8_4.4x3mm_P0.65mm.kicad_mod",
    "Package_TO_SOT_SMD.pretty/SOT-23-5.kicad_mod",
    "Package_TO_SOT_SMD.pretty/SOT-23-6.kicad_mod",
    "Battery.pretty/BatteryHolder_Keystone_1042_1x18650.kicad_mod",
]


def find_kicad_footprints_dir(repo_root: Path) -> Path | None:
    candidates: list[Path] = []
    if conda_prefix := os.environ.get("CONDA_PREFIX"):
        candidates.append(
            Path(conda_prefix) / "kicad" / "share" / "kicad" / "footprints"
        )
        candidates.append(Path(conda_prefix) / "share" / "kicad" / "footprints")
    candidates.append(
        repo_root
        / "hygrothermograph-calendar"
        / ".pixi"
        / "envs"
        / "default"
        / "kicad"
        / "share"
        / "kicad"
        / "footprints"
    )
    for cand in candidates:
        if cand.exists():
            return cand
    return None


def _fp_wrap(name: str, descr: str, attr: str, body: str) -> str:
    return (
        f'(footprint "{name}"\n'
        f"\t(version 20241229)\n"
        f'\t(generator "blocke_eda")\n'
        f'\t(generator_version "10.0")\n'
        f'\t(layer "F.Cu")\n'
        f'\t(descr "{descr}")\n'
        f"\t(attr {attr})\n"
        f"{body}\n"
        f")\n"
    )


def _rect(
    x0: float, y0: float, x1: float, y1: float, layer: str, width: float = 0.12
) -> str:
    return (
        f"\t(fp_rect (start {x0} {y0}) (end {x1} {y1}) "
        f'(stroke (width {width}) (type solid)) (fill none) (layer "{layer}"))'
    )


def _smd(num: str, x: float, y: float, w: float, h: float) -> str:
    return (
        f'\t(pad "{num}" smd roundrect (at {x} {y}) (size {w} {h}) '
        f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))'
    )


def _props(ref_y: float, val_y: float, val_text: str) -> str:
    return (
        f'\t(property "Reference" "REF**" (at 0 {ref_y} 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
        f'\t(property "Value" "{val_text}" (at 0 {val_y} 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))'
    )


def _gen_21700_holder() -> str:
    # Draft placeholder only — replace with LCSC/EasyEDA CAD for the ordered SKU before fab.
    hx, hy, pad_x = 42.0, 12.25, 43.0
    lines = [
        _props(-13.8, 13.8, "BH-21700-B1BJ001"),
        _rect(-hx, -hy, hx, hy, "F.SilkS", 0.15),
        _rect(-hx, -hy, hx, hy, "F.Fab", 0.10),
        _rect(-pad_x - 3.0, -hy - 1.0, pad_x + 3.0, hy + 1.0, "F.CrtYd", 0.05),
        '\t(fp_text user "+" (at -38.0 0 0) (layer "F.SilkS") (effects (font (size 2.5 2.5) (thickness 0.35))))',
        '\t(fp_text user "-" (at 38.0 0 0) (layer "F.SilkS") (effects (font (size 2.5 2.5) (thickness 0.35))))',
        _smd("1", -pad_x, 0.0, 4.5, 6.0),
        _smd("2", pad_x, 0.0, 4.5, 6.0),
    ]
    return _fp_wrap(
        "BatteryHolder_21700_SMD_BH-21700-B1BJ001",
        "21700 SMD holder placeholder (import exact LCSC/EasyEDA footprint for ordered SKU before fab)",
        "smd",
        "\n".join(lines),
    )


def _gen_buzzer_8585() -> str:
    lines = [
        _props(-5.5, 5.5, "Buzzer 8.5x8.5"),
        _rect(-4.25, -4.25, 4.25, 4.25, "F.SilkS", 0.15),
        _rect(-4.25, -4.25, 4.25, 4.25, "F.Fab", 0.10),
        _rect(-5.2, -5.0, 5.2, 5.0, "F.CrtYd", 0.05),
        '\t(fp_text user "+" (at -3.0 -3.0 0) (layer "F.SilkS") (effects (font (size 1.2 1.2) (thickness 0.2))))',
        _smd("1", -3.9, 0.0, 2.2, 2.6),
        _smd("2", 3.9, 0.0, 2.2, 2.6),
    ]
    return _fp_wrap(
        "Buzzer_SMD_8.5x8.5mm",
        "8.5x8.5mm SMD passive electromagnetic buzzer (verify against ordered SKU before fab)",
        "smd",
        "\n".join(lines),
    )


def export_footprints(repo_root: Path, out_pretty: Path) -> list[str]:
    out_pretty.mkdir(parents=True, exist_ok=True)
    # Remove any stale footprints from earlier runs before rebuilding cleanly
    for stale in out_pretty.glob("*.kicad_mod"):
        stale.unlink()

    exported: list[str] = []

    for rel_dir, fname in VERIFIED_PROJECT_COPIES:
        src = repo_root / rel_dir / fname
        if not src.exists():
            raise FileNotFoundError(f"Missing verified project footprint: {src}")
        shutil.copy2(src, out_pretty / fname)
        exported.append(fname)

    kicad_fp_dir = find_kicad_footprints_dir(repo_root)
    if kicad_fp_dir is None:
        raise FileNotFoundError(
            "KiCad 10 official footprints directory not found; run via pixi environment with kicad installed."
        )
    for rel in OFFICIAL_KICAD_COPIES:
        src = kicad_fp_dir / rel
        if not src.exists():
            raise FileNotFoundError(f"Missing official KiCad 10 footprint: {src}")
        shutil.copy2(src, out_pretty / src.name)
        exported.append(src.name)

    draft_fallbacks = {
        "BatteryHolder_21700_SMD_BH-21700-B1BJ001.kicad_mod": _gen_21700_holder(),
        "Buzzer_SMD_8.5x8.5mm.kicad_mod": _gen_buzzer_8585(),
    }
    for fname, content in draft_fallbacks.items():
        (out_pretty / fname).write_text(content, encoding="utf-8")
        exported.append(fname)

    return sorted(exported)
