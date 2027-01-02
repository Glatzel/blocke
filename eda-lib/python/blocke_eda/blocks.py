"""All 13 reusable circuit blocks for blocke with spacious, zero-overlap layouts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import parts as P
from .schematic import PortDef, SchematicBuilder


@dataclass(frozen=True)
class BlockMeta:
    name: str
    title: str
    status: str  # "Verified" or "Draft"
    summary: str
    ref_base: int
    paper: str
    ports: tuple[PortDef, ...]
    builder: Callable[..., None]


def _net(net_map: dict[str, str], default_name: str, net_prefix: str = "") -> str:
    if default_name in net_map:
        return net_map[default_name]
    return f"{net_prefix}{default_name}" if net_prefix else default_name


def _place_ports(
    sch: SchematicBuilder,
    ports: tuple[PortDef, ...],
    x_left: float,
    x_right: float,
    y_top: float,
) -> None:
    li = 0
    ri = 0
    for port in ports:
        if port.side == "L":
            sch.add_port(port, x_left, y_top + li * 7.62)
            li += 1
        else:
            sch.add_port(port, x_right, y_top + ri * 7.62)
            ri += 1


# ---------------------------------------------------------------------------
# 1. E-Ink 24P 0.5mm FPC Driver (DESPI-C02 V1.0 Exact, SSD1680) [Verified]
# ---------------------------------------------------------------------------
EINK_PORTS: tuple[PortDef, ...] = (
    PortDef("3V3", "passive", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("EPD_MOSI", "input", "L"),
    PortDef("EPD_SCK", "input", "L"),
    PortDef("EPD_CS", "input", "L"),
    PortDef("EPD_DC", "input", "L"),
    PortDef("EPD_RST", "input", "L"),
    PortDef("EPD_BUSY", "output", "R"),
)


def add_eink_24p_ssd1680(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 400,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 250,
        oy + 255,
        "E-Ink 24P 0.5mm FPC (DESPI-C02 V1.0 Exact / SSD1680) [Verified]",
    )
    if emit_ports:
        _place_ports(sch, EINK_PORTS, ox - 7.62, ox + 257.62, oy + 25.4)

    # Top-left: 24P ZIF FPC connector (half_h=17.78 -> top ~28, bottom ~70)
    sch.add_part(
        P.FPC_24P_EPD,
        f"J{ref_base + 1}",
        ox + 60,
        oy + 48,
        {
            "1": "EPD_VCOM",
            "2": "EPD_PREVGL",
            "3": "EPD_VSL",
            "4": "EPD_PREVGH",
            "5": "EPD_VSH",
            "6": "EPD_VPP",
            "7": "EPD_VDD",
            "8": g("GND"),
            "9": g("3V3"),
            "10": g("3V3"),
            "11": g("EPD_MOSI"),
            "12": g("EPD_SCK"),
            "13": g("EPD_CS"),
            "14": g("EPD_DC"),
            "15": g("EPD_RST"),
            "16": g("EPD_BUSY"),
            "17": "EPD_BS",
            "18": "NC",
            "19": "NC",
            "20": "EPD_VGH_CAP",
            "21": "EPD_VGL_CAP",
            "22": "EPD_RESE",
            "23": "EPD_GDR",
            "24": "NC",
            "25": g("GND"),
            "26": g("GND"),
        },
    )

    # Top-right: Boost + charge-pump diodes & control resistors (x = ox+155, ox+210)
    sch.add_part(
        P.L_10U, f"L{ref_base + 1}", ox + 150, oy + 28, {"1": g("3V3"), "2": "EPD_SW"}
    )
    sch.add_part(
        P.Q_AO3400A,
        f"Q{ref_base + 1}",
        ox + 150,
        oy + 52,
        {"1": "EPD_GDR", "3": "EPD_SW", "2": "EPD_RESE"},
    )
    sch.add_part(
        P.R_3R, f"R{ref_base + 1}", ox + 150, oy + 76, {"1": "EPD_RESE", "2": g("GND")}
    )
    sch.add_part(
        P.R_10K, f"R{ref_base + 2}", ox + 150, oy + 96, {"1": "EPD_GDR", "2": g("GND")}
    )

    sch.add_part(
        P.D_B5819W,
        f"D{ref_base + 1}",
        ox + 212,
        oy + 28,
        {"2": "EPD_SW", "1": "EPD_PREVGH"},
    )
    sch.add_part(
        P.D_B5819W,
        f"D{ref_base + 2}",
        ox + 212,
        oy + 48,
        {"2": "EPD_CP", "1": g("GND")},
    )
    sch.add_part(
        P.D_B5819W,
        f"D{ref_base + 3}",
        ox + 212,
        oy + 68,
        {"2": "EPD_PREVGL", "1": "EPD_CP"},
    )
    sch.add_part(
        P.R_3R, f"R{ref_base + 3}", ox + 212, oy + 88, {"1": "EPD_BS", "2": g("GND")}
    )
    sch.add_part(
        P.R_10K,
        f"R{ref_base + 4}",
        ox + 212,
        oy + 108,
        {"1": g("3V3"), "2": g("EPD_CS")},
    )

    # Bottom: 12 charge-pump & decoupling capacitors in 3 wide columns x 4 spacious rows
    caps = [
        (P.C_1U, "EPD_VCOM", g("GND")),
        (P.C_4U7, "EPD_PREVGL", g("GND")),
        (P.C_4U7, "EPD_VSL", g("GND")),
        (P.C_4U7, "EPD_PREVGH", g("GND")),
        (P.C_4U7, "EPD_VSH", g("GND")),
        (P.C_4U7, "EPD_VGH_CAP", g("GND")),
        (P.C_4U7, "EPD_VGL_CAP", g("GND")),
        (P.C_1U, "EPD_VPP", g("GND")),
        (P.C_1U, "EPD_VDD", g("GND")),
        (P.C_4U7, "EPD_SW", "EPD_CP"),
        (P.C_4U7, g("3V3"), g("GND")),
        (P.C_1U, g("3V3"), g("GND")),
    ]
    for idx, (cap, n1, n2) in enumerate(caps):
        col, row = idx // 4, idx % 4
        sch.add_part(
            cap,
            f"C{ref_base + 1 + idx}",
            ox + 48 + col * 80,
            oy + 145 + row * 22,
            {"1": n1, "2": n2},
        )


# ---------------------------------------------------------------------------
# 2. Shared 1S Li-Ion Charger + Reverse-Polarity + Ideal Diode Power Core
# ---------------------------------------------------------------------------
POWER_1S_PORTS: tuple[PortDef, ...] = (
    PortDef("GND", "passive", "L"),
    PortDef("VBUS", "output", "R"),
    PortDef("VBAT", "output", "R"),
    PortDef("VSYS", "output", "R"),
    PortDef("VBAT_ADC", "output", "R"),
)


def _add_1s_charger_and_path(
    sch: SchematicBuilder,
    ox: float,
    oy: float,
    ref_base: int,
    prog_r: P.PartSpec,
    nets: dict[str, str],
) -> None:
    g = lambda k: _net(nets, k)

    # Column 1 (x = ox + 46): USB-C 6P + CC1/CC2 5.1k
    sch.add_part(
        P.USB_C_6P,
        f"J{ref_base + 1}",
        ox + 46,
        oy + 38,
        {
            "2": g("VBUS"),
            "5": g("VBUS"),
            "3": "CC1",
            "4": "CC2",
            "1": g("GND"),
            "6": g("GND"),
            "0": g("GND"),
        },
    )
    sch.add_part(
        P.R_5K1, f"R{ref_base + 1}", ox + 46, oy + 68, {"1": "CC1", "2": g("GND")}
    )
    sch.add_part(
        P.R_5K1, f"R{ref_base + 2}", ox + 46, oy + 88, {"1": "CC2", "2": g("GND")}
    )

    # Column 2 (x = ox + 132): TP4056 + PROG + NTC divider + power path
    sch.add_part(
        P.TP4056,
        f"U{ref_base + 1}",
        ox + 132,
        oy + 40,
        {
            "4": g("VBUS"),
            "8": g("VBUS"),
            "1": "NTC_TEMP",
            "2": "PROG",
            "3": g("GND"),
            "9": g("GND"),
            "5": g("VBAT"),
            "7": "CHRG_N",
            "6": "STDBY_N",
        },
    )
    sch.add_part(
        prog_r, f"R{ref_base + 3}", ox + 132, oy + 72, {"1": "PROG", "2": g("GND")}
    )
    sch.add_part(
        P.R_5K1,
        f"R{ref_base + 4}",
        ox + 132,
        oy + 92,
        {"1": g("VBUS"), "2": "NTC_TEMP"},
    )
    sch.add_part(
        P.NTC_10K,
        f"RT{ref_base + 1}",
        ox + 132,
        oy + 112,
        {"1": "NTC_TEMP", "2": g("GND")},
    )
    sch.add_part(
        P.R_51K,
        f"R{ref_base + 5}",
        ox + 132,
        oy + 132,
        {"1": "NTC_TEMP", "2": g("GND")},
    )

    sch.add_part(
        P.Q_AO3401A,
        f"Q{ref_base + 1}",
        ox + 132,
        oy + 162,
        {"1": g("GND"), "2": g("VBAT"), "3": "B_POS"},
    )
    sch.add_part(
        P.LM66100,
        f"U{ref_base + 2}",
        ox + 132,
        oy + 196,
        {
            "1": g("VBAT"),
            "3": g("VSYS"),
            "2": g("GND"),
            "6": g("VSYS"),
            "5": "NC",
            "4": "NC",
        },
    )
    sch.add_part(
        P.D_B5819W,
        f"D{ref_base + 1}",
        ox + 132,
        oy + 228,
        {"2": g("VBUS"), "1": g("VSYS")},
    )

    # Column 3 (x = ox + 216): Dual status LEDs + bulk caps + low-Iq VBAT ADC divider
    sch.add_part(
        P.LED_RED,
        f"LED{ref_base + 1}",
        ox + 216,
        oy + 28,
        {"1": g("VBUS"), "2": "CHRG_A"},
    )
    sch.add_part(
        P.R_1K, f"R{ref_base + 6}", ox + 216, oy + 48, {"1": "CHRG_A", "2": "CHRG_N"}
    )
    sch.add_part(
        P.LED_GREEN,
        f"LED{ref_base + 2}",
        ox + 216,
        oy + 68,
        {"1": g("VBUS"), "2": "STDBY_A"},
    )
    sch.add_part(
        P.R_1K, f"R{ref_base + 7}", ox + 216, oy + 88, {"1": "STDBY_A", "2": "STDBY_N"}
    )

    sch.add_part(
        P.C_10U, f"C{ref_base + 1}", ox + 216, oy + 114, {"1": g("VBUS"), "2": g("GND")}
    )
    sch.add_part(
        P.C_10U, f"C{ref_base + 2}", ox + 216, oy + 134, {"1": g("VBAT"), "2": g("GND")}
    )
    sch.add_part(
        P.C_10U, f"C{ref_base + 3}", ox + 216, oy + 154, {"1": g("VSYS"), "2": g("GND")}
    )
    sch.add_part(
        P.R_470K,
        f"R{ref_base + 8}",
        ox + 216,
        oy + 178,
        {"1": g("VBAT"), "2": g("VBAT_ADC")},
    )
    sch.add_part(
        P.R_470K,
        f"R{ref_base + 9}",
        ox + 216,
        oy + 198,
        {"1": g("VBAT_ADC"), "2": g("GND")},
    )
    sch.add_part(
        P.C_100N,
        f"C{ref_base + 4}",
        ox + 216,
        oy + 218,
        {"1": g("VBAT_ADC"), "2": g("GND")},
    )


def add_power_lipo_1s_tp4056(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 100,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 265,
        oy + 250,
        "Power: 1S Protected LiPo + TP4056 (500mA, NTC) + AO3401A + LM66100 v8.1 [Verified]",
    )
    if emit_ports:
        _place_ports(sch, POWER_1S_PORTS, ox - 7.62, ox + 272.62, oy + 25.4)

    sch.add_part(
        P.JST_PH_2P,
        f"J{ref_base + 2}",
        ox + 46,
        oy + 162,
        {"1": "B_POS", "2": g("GND"), "3": g("GND"), "4": g("GND")},
    )
    _add_1s_charger_and_path(sch, ox, oy, ref_base, P.R_2K4, nm)


def _add_cylinder_1s_with_protection(
    sch: SchematicBuilder,
    origin: tuple[float, float],
    ref_base: int,
    cell_part: P.PartSpec,
    box_title: str,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(ox, oy, ox + 265, oy + 325, box_title)
    if emit_ports:
        _place_ports(sch, POWER_1S_PORTS, ox - 7.62, ox + 272.62, oy + 25.4)

    # Column 1 bottom: Battery holder + DW01A RC network
    sch.add_part(
        cell_part, f"BT{ref_base + 1}", ox + 46, oy + 128, {"1": "B_POS", "2": "B_NEG"}
    )
    sch.add_part(
        P.R_100R,
        f"R{ref_base + 10}",
        ox + 46,
        oy + 160,
        {"1": "B_POS", "2": "PROT_VDD"},
    )
    sch.add_part(
        P.C_100N, f"C{ref_base + 5}", ox + 46, oy + 180, {"1": "PROT_VDD", "2": "B_NEG"}
    )
    sch.add_part(
        P.R_1K, f"R{ref_base + 11}", ox + 46, oy + 200, {"1": "PROT_CS", "2": g("GND")}
    )
    sch.add_part(
        P.DW01A,
        f"U{ref_base + 3}",
        ox + 46,
        oy + 236,
        {
            "5": "PROT_VDD",
            "2": "PROT_CS",
            "6": "B_NEG",
            "1": "PROT_OD",
            "3": "PROT_OC",
            "4": "NC",
        },
    )
    # Column 2 bottom: FS8205A dual MOSFET
    sch.add_part(
        P.FS8205A,
        f"Q{ref_base + 2}",
        ox + 132,
        oy + 268,
        {
            "1": "PROT_D12",
            "8": "PROT_D12",
            "2": "B_NEG",
            "3": "B_NEG",
            "4": "PROT_OD",
            "5": "PROT_OC",
            "6": g("GND"),
            "7": g("GND"),
        },
    )
    # Column 3 bottom: Power flags for isolated B_NEG and PROT_VDD rails
    sch.add_sym(
        "PWR_FLAG",
        f"#FLG{ref_base + 1}",
        "PWR_FLAG",
        "",
        ox + 200,
        oy + 262,
        {"1": "B_NEG"},
        in_bom=False,
    )
    sch.add_sym(
        "PWR_FLAG",
        f"#FLG{ref_base + 2}",
        "PWR_FLAG",
        "",
        ox + 232,
        oy + 262,
        {"1": "PROT_VDD"},
        in_bom=False,
    )
    sch.add_note(
        ox + 12,
        oy + 305,
        "Ref: DW01A + FS8205A datasheet. 1A charge (1.2k PROG); add GND thermal vias under TP4056 EP.",
        size=1.1,
    )
    _add_1s_charger_and_path(sch, ox, oy, ref_base, P.R_1K2, nm)


def add_power_18650_1s(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 200,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    _add_cylinder_1s_with_protection(
        sch,
        origin,
        ref_base,
        P.BATT_18650,
        "Power: 1S 18650 + DW01A/FS8205A Protection + TP4056 (1A) + LM66100 v8.1 [Draft]",
        nets=nets,
        emit_ports=emit_ports,
    )


def add_power_21700_1s(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 300,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    _add_cylinder_1s_with_protection(
        sch,
        origin,
        ref_base,
        P.BATT_21700,
        "Power: 1S 21700 + DW01A/FS8205A Protection + TP4056 (1A) + LM66100 v8.1 [Draft]",
        nets=nets,
        emit_ports=emit_ports,
    )


# ---------------------------------------------------------------------------
# 3. ME6211C33M5G-N 3.3V 500mA LDO [Draft] & USB-C 16P Native USB 2.0 [Draft]
# ---------------------------------------------------------------------------
LDO_3V3_PORTS: tuple[PortDef, ...] = (
    PortDef("VIN", "input", "L"),
    PortDef("EN", "input", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("VOUT_3V3", "output", "R"),
)


def add_power_ldo_me6211_3v3(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 700,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox, oy, ox + 170, oy + 100, "Power: ME6211C33M5G-N 3.3V 500mA LDO [Draft]"
    )
    if emit_ports:
        _place_ports(sch, LDO_3V3_PORTS, ox - 7.62, ox + 177.62, oy + 25.4)

    sch.add_part(
        P.ME6211_3V3,
        f"U{ref_base + 1}",
        ox + 84,
        oy + 38,
        {"1": g("VIN"), "2": g("GND"), "3": g("EN"), "4": "NC", "5": g("VOUT_3V3")},
    )
    sch.add_part(
        P.C_1U, f"C{ref_base + 1}", ox + 46, oy + 76, {"1": g("VIN"), "2": g("GND")}
    )
    sch.add_part(
        P.C_10U,
        f"C{ref_base + 2}",
        ox + 124,
        oy + 76,
        {"1": g("VOUT_3V3"), "2": g("GND")},
    )


USB_C_16P_PORTS: tuple[PortDef, ...] = (
    PortDef("GND", "passive", "L"),
    PortDef("VBUS", "output", "R"),
    PortDef("USB_DP", "bidirectional", "R"),
    PortDef("USB_DN", "bidirectional", "R"),
)


def add_usb_c_16p_native(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 750,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 185,
        oy + 125,
        "USB: TYPE-C-31-M-12 16P USB 2.0 (Native ESP32-C3 USB-JTAG + 5V VBUS) [Draft]",
    )
    if emit_ports:
        _place_ports(sch, USB_C_16P_PORTS, ox - 7.62, ox + 192.62, oy + 25.4)

    sch.add_part(
        P.USB_C_16P,
        f"J{ref_base + 1}",
        ox + 92,
        oy + 48,
        {
            "A4": g("VBUS"),
            "A9": g("VBUS"),
            "B4": g("VBUS"),
            "B9": g("VBUS"),
            "A6": g("USB_DP"),
            "B6": g("USB_DP"),
            "A7": g("USB_DN"),
            "B7": g("USB_DN"),
            "A5": "CC1",
            "B5": "CC2",
            "A8": "NC",
            "B8": "NC",
            "A1": g("GND"),
            "A12": g("GND"),
            "B1": g("GND"),
            "B12": g("GND"),
            "SH": g("GND"),
        },
    )
    sch.add_part(
        P.R_5K1, f"R{ref_base + 1}", ox + 52, oy + 100, {"1": "CC1", "2": g("GND")}
    )
    sch.add_part(
        P.R_5K1, f"R{ref_base + 2}", ox + 132, oy + 100, {"1": "CC2", "2": g("GND")}
    )


# ---------------------------------------------------------------------------
# 4. SHT40 Sensors: Breakout Module [Verified] & Bare IC + 3 Passives [Draft]
# ---------------------------------------------------------------------------
I2C_SENSOR_PORTS: tuple[PortDef, ...] = (
    PortDef("3V3", "passive", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("I2C_SDA", "bidirectional", "R"),
    PortDef("I2C_SCL", "input", "R"),
)


def add_sensor_gy_sht40(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 600,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 175,
        oy + 90,
        "Sensor: GY-SHT40 Breakout Module (No Duplicate Passives) [Verified]",
    )
    if emit_ports:
        _place_ports(sch, I2C_SENSOR_PORTS, ox - 7.62, ox + 182.62, oy + 25.4)

    sch.add_part(
        P.GY_SHT40,
        f"U{ref_base + 1}",
        ox + 88,
        oy + 42,
        {"1": g("I2C_SDA"), "2": g("I2C_SCL"), "3": g("GND"), "4": g("3V3")},
    )
    sch.add_note(
        ox + 12,
        oy + 72,
        "GY-SHT40 module already has 10k I2C pull-ups & 100nF decoupling.",
        size=1.1,
    )


def add_sensor_sht40_ic(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 650,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 235,
        oy + 115,
        "Sensor: Bare SHT40-AD1B DFN-4 + 100nF + 2x 10k Pull-Ups (Sensirion Ref) [Draft]",
    )
    if emit_ports:
        _place_ports(sch, I2C_SENSOR_PORTS, ox - 7.62, ox + 242.62, oy + 25.4)

    sch.add_part(
        P.SHT40_IC,
        f"U{ref_base + 1}",
        ox + 118,
        oy + 38,
        {"1": g("I2C_SDA"), "2": g("I2C_SCL"), "3": g("3V3"), "4": g("GND")},
    )
    sch.add_part(
        P.C_100N, f"C{ref_base + 1}", ox + 46, oy + 78, {"1": g("3V3"), "2": g("GND")}
    )
    sch.add_part(
        P.R_10K,
        f"R{ref_base + 1}",
        ox + 118,
        oy + 78,
        {"1": g("3V3"), "2": g("I2C_SDA")},
    )
    sch.add_part(
        P.R_10K,
        f"R{ref_base + 2}",
        ox + 190,
        oy + 78,
        {"1": g("3V3"), "2": g("I2C_SCL")},
    )
    sch.add_note(
        ox + 12,
        oy + 98,
        "Official KiCad Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad footprint.",
        size=1.1,
    )


# ---------------------------------------------------------------------------
# 5. MCUs: ESP32-C3-WROOM-02U-N4 (Production Wi-Fi/BLE, IPEX) & Waveshare ESP32-C3-Zero (Lab)
# ---------------------------------------------------------------------------
ESP32_C3_WROOM_02U_PORTS: tuple[PortDef, ...] = (
    PortDef("3V3", "passive", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("GPIO4", "bidirectional", "L"),
    PortDef("GPIO5", "bidirectional", "L"),
    PortDef("GPIO6", "bidirectional", "L"),
    PortDef("GPIO7", "bidirectional", "L"),
    PortDef("GPIO8", "bidirectional", "L"),
    PortDef("GPIO9", "bidirectional", "L"),
    PortDef("GPIO10", "bidirectional", "L"),
    PortDef("GPIO0", "bidirectional", "R"),
    PortDef("GPIO1", "bidirectional", "R"),
    PortDef("GPIO2", "bidirectional", "R"),
    PortDef("GPIO3", "bidirectional", "R"),
    PortDef("USB_DP", "bidirectional", "R"),
    PortDef("USB_DN", "bidirectional", "R"),
    PortDef("GPIO20_RX", "bidirectional", "R"),
    PortDef("GPIO21_TX", "bidirectional", "R"),
)


def add_mcu_esp32c3_wroom02u(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 500,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    """Add Espressif ESP32-C3-WROOM-02U-N4 reference circuit.

    Parameters
    ----------
    sch : SchematicBuilder
        Schematic builder instance to populate.
    origin : tuple of float, optional
        Top-left placement origin in millimeters.
    ref_base : int, optional
        Starting reference designator number.
    nets : dict of str to str, optional
        Mapping of port names to net names.
    emit_ports : bool, optional
        Whether to emit hierarchical sheet ports.
    """
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 245,
        oy + 225,
        "MCU: ESP32-C3-WROOM-02U-N4 (Espressif Ref: IPEX Ant, 18P 1.27mm, Native USB) [Draft]",
    )
    if emit_ports:
        _place_ports(sch, ESP32_C3_WROOM_02U_PORTS, ox - 7.62, ox + 252.62, oy + 20.32)

    sch.add_part(
        P.ESP32_C3_WROOM_02U,
        f"U{ref_base + 1}",
        ox + 122,
        oy + 54,
        {
            "1": g("3V3"),
            "2": "EN",
            "3": g("GPIO4"),
            "4": g("GPIO5"),
            "5": g("GPIO6"),
            "6": g("GPIO7"),
            "7": g("GPIO8"),
            "8": g("GPIO9"),
            "9": g("GND"),
            "19": g("GND"),
            "10": g("GPIO10"),
            "11": g("GPIO20_RX"),
            "12": g("GPIO21_TX"),
            "13": g("USB_DN"),
            "14": g("USB_DP"),
            "15": g("GPIO3"),
            "16": g("GPIO2"),
            "17": g("GPIO1"),
            "18": g("GPIO0"),
        },
    )
    # Column 1 (x = ox + 46): 3V3 decoupling
    sch.add_part(
        P.C_10U, f"C{ref_base + 1}", ox + 46, oy + 110, {"1": g("3V3"), "2": g("GND")}
    )
    sch.add_part(
        P.C_100N, f"C{ref_base + 2}", ox + 46, oy + 132, {"1": g("3V3"), "2": g("GND")}
    )

    # Column 2 (x = ox + 122): EN RC delay + RST button
    sch.add_part(
        P.R_10K, f"R{ref_base + 1}", ox + 122, oy + 110, {"1": g("3V3"), "2": "EN"}
    )
    sch.add_part(
        P.C_1U, f"C{ref_base + 3}", ox + 122, oy + 132, {"1": "EN", "2": g("GND")}
    )
    sch.add_part(
        P.SW_TS1187A,
        f"SW{ref_base + 1}",
        ox + 122,
        oy + 162,
        {"1": "EN", "3": "EN", "2": g("GND"), "4": g("GND")},
        value_override="SW_RST",
    )

    # Column 3 (x = ox + 198): Strapping pull-ups + BOOT button
    sch.add_part(
        P.R_10K,
        f"R{ref_base + 2}",
        ox + 198,
        oy + 110,
        {"1": g("3V3"), "2": g("GPIO2")},
    )
    sch.add_part(
        P.R_10K,
        f"R{ref_base + 3}",
        ox + 198,
        oy + 130,
        {"1": g("3V3"), "2": g("GPIO8")},
    )
    sch.add_part(
        P.R_10K,
        f"R{ref_base + 4}",
        ox + 198,
        oy + 150,
        {"1": g("3V3"), "2": g("GPIO9")},
    )
    sch.add_part(
        P.SW_TS1187A,
        f"SW{ref_base + 2}",
        ox + 198,
        oy + 180,
        {"1": g("GPIO9"), "3": g("GPIO9"), "2": g("GND"), "4": g("GND")},
        value_override="SW_BOOT",
    )
    sch.add_note(
        ox + 12,
        oy + 202,
        "Ref: Espressif ESP32-C3-WROOM-02U Datasheet & DevKitC. Pair with 2.4GHz IPEX FPC antenna.\nAvoid pulling GPIO2/GPIO8 LOW at boot; hold SW_BOOT + tap SW_RST for USB download.",
        size=1.1,
    )


ESP32_C3_ZERO_PORTS: tuple[PortDef, ...] = (
    PortDef("VSYS", "input", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("3V3", "output", "L"),
    PortDef("GPIO0", "bidirectional", "L"),
    PortDef("GPIO1", "bidirectional", "L"),
    PortDef("GPIO2", "bidirectional", "L"),
    PortDef("GPIO3", "bidirectional", "L"),
    PortDef("GPIO4", "bidirectional", "L"),
    PortDef("GPIO5", "bidirectional", "L"),
    PortDef("GPIO21", "bidirectional", "R"),
    PortDef("GPIO20", "bidirectional", "R"),
    PortDef("GPIO19", "bidirectional", "R"),
    PortDef("GPIO18", "bidirectional", "R"),
    PortDef("GPIO10", "bidirectional", "R"),
    PortDef("GPIO9", "bidirectional", "R"),
    PortDef("GPIO8", "bidirectional", "R"),
    PortDef("GPIO7", "bidirectional", "R"),
    PortDef("GPIO6", "bidirectional", "R"),
)


def add_mcu_esp32c3_zero(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 550,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 195,
        oy + 120,
        "MCU: Waveshare ESP32-C3-Zero (Lab / Prototyping) [Verified]",
    )
    if emit_ports:
        _place_ports(sch, ESP32_C3_ZERO_PORTS, ox - 7.62, ox + 202.62, oy + 20.32)

    sch.add_part(
        P.ESP32_C3_ZERO,
        f"U{ref_base + 1}",
        ox + 98,
        oy + 54,
        {
            "1": g("VSYS"),
            "2": g("GND"),
            "3": g("3V3"),
            "4": g("GPIO0"),
            "5": g("GPIO1"),
            "6": g("GPIO2"),
            "7": g("GPIO3"),
            "8": g("GPIO4"),
            "9": g("GPIO5"),
            "10": g("GPIO6"),
            "11": g("GPIO7"),
            "12": g("GPIO8"),
            "13": g("GPIO9"),
            "14": g("GPIO10"),
            "15": g("GPIO18"),
            "16": g("GPIO19"),
            "17": g("GPIO20"),
            "18": g("GPIO21"),
        },
    )
    sch.add_note(
        ox + 12,
        oy + 100,
        "For bench prototyping & experiments. Use ESP32-C3-WROOM-02U-N4 for Wi-Fi/BLE production PCBs.",
        size=1.1,
    )


# ---------------------------------------------------------------------------
# 6. UI: Hardware RC-Debounced Button [Verified] & EC11 Rotary Encoder [Draft]
# ---------------------------------------------------------------------------
BUTTON_RC_PORTS: tuple[PortDef, ...] = (
    PortDef("3V3", "passive", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("BTN_OUT", "output", "R"),
)


def add_ui_button_rc(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 800,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 180,
        oy + 95,
        "UI: Active-Low Tactile Button + 100k/100nF RC Debounce [Verified]",
    )
    if emit_ports:
        _place_ports(sch, BUTTON_RC_PORTS, ox - 7.62, ox + 187.62, oy + 25.4)

    sch.add_part(
        P.R_100K,
        f"R{ref_base + 1}",
        ox + 48,
        oy + 38,
        {"1": g("3V3"), "2": g("BTN_OUT")},
    )
    sch.add_part(
        P.C_100N,
        f"C{ref_base + 1}",
        ox + 48,
        oy + 62,
        {"1": g("BTN_OUT"), "2": g("GND")},
    )
    sch.add_part(
        P.SW_TS1187A,
        f"SW{ref_base + 1}",
        ox + 128,
        oy + 50,
        {"1": g("BTN_OUT"), "3": g("BTN_OUT"), "2": g("GND"), "4": g("GND")},
    )


EC11_PORTS: tuple[PortDef, ...] = (
    PortDef("3V3", "passive", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("ENC_A", "output", "R"),
    PortDef("ENC_B", "output", "R"),
    PortDef("ENC_SW", "output", "R"),
)


def add_ui_ec11_encoder(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 850,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    """Add vertical THT EC11 rotary encoder UI block.

    Parameters
    ----------
    sch : SchematicBuilder
        Schematic builder instance to populate.
    origin : tuple of float, optional
        Top-left placement origin in millimeters.
    ref_base : int, optional
        Starting reference designator number.
    nets : dict of str to str, optional
        Mapping of port names to net names.
    emit_ports : bool, optional
        Whether to emit hierarchical sheet ports.
    """
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 245,
        oy + 125,
        "UI: Vertical THT EC11 Rotary Encoder (Alps Official Footprint) [Draft]",
    )
    if emit_ports:
        _place_ports(sch, EC11_PORTS, ox - 7.62, ox + 252.62, oy + 25.4)

    sch.add_part(
        P.EC11_ENCODER,
        f"SW{ref_base + 1}",
        ox + 48,
        oy + 58,
        {
            "A": g("ENC_A"),
            "C": g("GND"),
            "B": g("ENC_B"),
            "S1": g("ENC_SW"),
            "S2": g("GND"),
            "MP": g("GND"),
        },
    )
    for idx, sig in enumerate(("ENC_A", "ENC_B", "ENC_SW")):
        sch.add_part(
            P.R_10K,
            f"R{ref_base + 1 + idx}",
            ox + 128,
            oy + 36 + idx * 28,
            {"1": g("3V3"), "2": g(sig)},
        )
        sch.add_part(
            P.C_100N,
            f"C{ref_base + 1 + idx}",
            ox + 198,
            oy + 36 + idx * 28,
            {"1": g(sig), "2": g("GND")},
        )


# ---------------------------------------------------------------------------
# 7. Audio: Passive Buzzer Low-Side Driver [Draft]
# ---------------------------------------------------------------------------
BUZZER_PORTS: tuple[PortDef, ...] = (
    PortDef("VSYS", "passive", "L"),
    PortDef("GND", "passive", "L"),
    PortDef("BZ_PWM", "input", "L"),
)


def add_audio_buzzer_passive(
    sch: SchematicBuilder,
    origin: tuple[float, float] = (50.0, 20.0),
    ref_base: int = 900,
    nets: dict[str, str] | None = None,
    emit_ports: bool = True,
) -> None:
    ox, oy = origin
    nm = nets or {}
    g = lambda k: _net(nm, k)

    sch.add_box(
        ox,
        oy,
        ox + 185,
        oy + 105,
        "Audio: Passive 8.5x8.5mm Buzzer (AO3400A + B5819W Flyback) [Draft]",
    )
    if emit_ports:
        _place_ports(sch, BUZZER_PORTS, ox - 7.62, ox + 192.62, oy + 25.4)

    sch.add_part(
        P.BUZZER_PASSIVE,
        f"BZ{ref_base + 1}",
        ox + 52,
        oy + 38,
        {"1": g("VSYS"), "2": "BZ_NEG"},
    )
    sch.add_part(
        P.D_B5819W,
        f"D{ref_base + 1}",
        ox + 132,
        oy + 38,
        {"1": g("VSYS"), "2": "BZ_NEG"},
    )
    sch.add_part(
        P.R_10K, f"R{ref_base + 1}", ox + 52, oy + 76, {"1": g("BZ_PWM"), "2": g("GND")}
    )
    sch.add_part(
        P.Q_AO3400A,
        f"Q{ref_base + 1}",
        ox + 132,
        oy + 76,
        {"1": g("BZ_PWM"), "3": "BZ_NEG", "2": g("GND")},
    )


ALL_BLOCKS: tuple[BlockMeta, ...] = (
    BlockMeta(
        "eink_24p_ssd1680",
        "24P 0.5mm E-Ink Driver (DESPI-C02 V1.0 / SSD1680)",
        "Verified",
        "Complete 24P top-contact FPC boost + charge pump + 4-wire SPI + CS pull-up",
        400,
        "A3",
        EINK_PORTS,
        add_eink_24p_ssd1680,
    ),
    BlockMeta(
        "power_lipo_1s_tp4056",
        "1S Protected Pouch LiPo Power (TP4056 500mA + LM66100 v8.1)",
        "Verified",
        "USB-C 6P + TP4056 (500mA, NTC) + JST-PH + AO3401A + LM66100 (CE=VSYS) + B5819W + VBAT ADC",
        100,
        "A3",
        POWER_1S_PORTS,
        add_power_lipo_1s_tp4056,
    ),
    BlockMeta(
        "power_18650_1s",
        "1S 18650 Power + DW01A/FS8205A Protection (TP4056 1A)",
        "Draft",
        "18650 Keystone-1042 holder + DW01A/FS8205A protection + TP4056 1A + NTC + AO3401A + LM66100 v8.1 + ADC",
        200,
        "A2",
        POWER_1S_PORTS,
        add_power_18650_1s,
    ),
    BlockMeta(
        "power_21700_1s",
        "1S 21700 Power + DW01A/FS8205A Protection (TP4056 1A)",
        "Draft",
        "21700 SMD holder + DW01A/FS8205A protection + TP4056 1A + NTC + AO3401A + LM66100 v8.1 + ADC",
        300,
        "A2",
        POWER_1S_PORTS,
        add_power_21700_1s,
    ),
    BlockMeta(
        "power_ldo_me6211_3v3",
        "ME6211C33M5G-N 3.3V 500mA LDO",
        "Draft",
        "Low-noise 3.3V 500mA LDO with 1uF input & 10uF output MLCCs and EN pin",
        700,
        "A4",
        LDO_3V3_PORTS,
        add_power_ldo_me6211_3v3,
    ),
    BlockMeta(
        "usb_c_16p_native",
        "USB-C 16P Native USB 2.0 (TYPE-C-31-M-12)",
        "Draft",
        "HRO 16P USB-C receptacle (official footprint) + 2x 5.1k CC1/CC2 + D+/D- for native ESP32-C3 USB-JTAG",
        750,
        "A3",
        USB_C_16P_PORTS,
        add_usb_c_16p_native,
    ),
    BlockMeta(
        "mcu_esp32c3_wroom02u",
        "ESP32-C3-WROOM-02U-N4 Production Core (IPEX External Antenna)",
        "Draft",
        "Espressif official reference: 18P 1.27mm castellated + IPEX + EN RC + RST/BOOT + strapping pull-ups + native USB",
        500,
        "A3",
        ESP32_C3_WROOM_02U_PORTS,
        add_mcu_esp32c3_wroom02u,
    ),
    BlockMeta(
        "mcu_esp32c3_zero",
        "Waveshare ESP32-C3-Zero Lab / Prototyping Core",
        "Verified",
        "Waveshare ESP32-C3-Zero breakout module for bench experiments and firmware bring-up",
        550,
        "A3",
        ESP32_C3_ZERO_PORTS,
        add_mcu_esp32c3_zero,
    ),
    BlockMeta(
        "sensor_gy_sht40",
        "GY-SHT40 Breakout Module Header",
        "Verified",
        "1x4P 2.54mm bent header for GY-SHT40 module (reuses module pull-ups & decoupling)",
        600,
        "A4",
        I2C_SENSOR_PORTS,
        add_sensor_gy_sht40,
    ),
    BlockMeta(
        "sensor_sht40_ic",
        "Bare SHT40-AD1B DFN-4 + 3 Passives (Sensirion Ref)",
        "Draft",
        "Bare Sensirion SHT40-AD1B-R2 IC (official footprint) + 100nF VDD cap + 2x 10k I2C pull-ups",
        650,
        "A3",
        I2C_SENSOR_PORTS,
        add_sensor_sht40_ic,
    ),
    BlockMeta(
        "ui_button_rc",
        "Active-Low Tactile Button (100k + 100nF RC)",
        "Verified",
        "TS-1187A SMD button with 100k pull-up + 100nF hardware debounce capacitor",
        800,
        "A4",
        BUTTON_RC_PORTS,
        add_ui_button_rc,
    ),
    BlockMeta(
        "ui_ec11_encoder",
        "Vertical THT EC11 Rotary Encoder (RC Filtered)",
        "Draft",
        "Alps EC11E vertical THT official footprint with 3x 10k pull-ups + 3x 100nF RC filters",
        850,
        "A3",
        EC11_PORTS,
        add_ui_ec11_encoder,
    ),
    BlockMeta(
        "audio_buzzer_passive",
        "Passive 8.5x8.5mm SMD Buzzer Driver",
        "Draft",
        "AO3400A low-side MOSFET + 10k gate pull-down + B5819W flyback diode",
        900,
        "A4",
        BUZZER_PORTS,
        add_audio_buzzer_passive,
    ),
)
