"""KiCad 10 symbol library (`blocke.kicad_sym`) generator and pin/box geometry maps."""

from __future__ import annotations

from dataclasses import dataclass

from .parts import LIB_NAME


@dataclass(frozen=True)
class PinDef:
    number: str
    name: str
    etype: str
    x: float
    y: float
    side: str  # "L", "R", "U", "D"
    length: float = 2.54


def _rot_for_side(side: str) -> int:
    return {"L": 0, "R": 180, "U": 270, "D": 90}[side]


def _box_symbol(
    name: str,
    ref: str,
    val: str,
    footprint: str,
    desc: str,
    half_w: float,
    half_h: float,
    pins: list[PinDef],
    lcsc: str = "",
    prefix: str = "",
) -> str:
    fp_full = f"{LIB_NAME}:{footprint}" if footprint else ""
    lcsc_line = (
        f'\n\t\t(property "LCSC" "{lcsc}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))'
        if lcsc
        else ""
    )
    pin_lines = []
    for p in pins:
        rot = _rot_for_side(p.side)
        pin_lines.append(
            f"\t\t\t(pin {p.etype} line (at {p.x} {p.y} {rot}) (length {p.length}) "
            f'(name "{p.name}" (effects (font (size 1.016 1.016)))) '
            f'(number "{p.number}" (effects (font (size 1.016 1.016)))))'
        )
    pins_block = "\n".join(pin_lines)
    ref_y = round(half_h + 1.9, 2)
    val_y = round(-half_h - 1.9, 2)
    return (
        f'\t(symbol "{prefix}{name}"\n'
        f"\t\t(pin_names (offset 1.016))\n"
        f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)\n"
        f'\t\t(property "Reference" "{ref}" (at 0 {ref_y} 0) (effects (font (size 1.15 1.15))))\n'
        f'\t\t(property "Value" "{val}" (at 0 {val_y} 0) (effects (font (size 1.15 1.15))))\n'
        f'\t\t(property "Footprint" "{fp_full}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Description" "{desc}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016)))){lcsc_line}\n'
        f'\t\t(symbol "{name}_0_1"\n'
        f"\t\t\t(rectangle (start {-half_w} {half_h}) (end {half_w} {-half_h}) (stroke (width 0.254) (type default)) (fill (type background)))\n"
        f"\t\t)\n"
        f'\t\t(symbol "{name}_1_1"\n'
        f"{pins_block}\n"
        f"\t\t)\n"
        f"\t\t(embedded_fonts no)\n"
        f"\t)"
    )


def _two_pin_passive(
    name: str,
    ref: str,
    val: str,
    footprint: str,
    desc: str,
    lcsc: str = "",
    prefix: str = "",
) -> str:
    fp_full = f"{LIB_NAME}:{footprint}" if footprint else ""
    lcsc_line = (
        f'\n\t\t(property "LCSC" "{lcsc}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))'
        if lcsc
        else ""
    )
    return (
        f'\t(symbol "{prefix}{name}"\n'
        f"\t\t(pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))\n"
        f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)\n"
        f'\t\t(property "Reference" "{ref}" (at 0 2.54 0) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Value" "{val}" (at 0 -2.54 0) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Footprint" "{fp_full}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Description" "{desc}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016)))){lcsc_line}\n'
        f'\t\t(symbol "{name}_0_1"\n'
        f"\t\t\t(rectangle (start -2.54 1.016) (end 2.54 -1.016) (stroke (width 0.254) (type default)) (fill (type none)))\n"
        f"\t\t)\n"
        f'\t\t(symbol "{name}_1_1"\n'
        f'\t\t\t(pin passive line (at -5.08 0 0) (length 2.54) (name "1" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))\n'
        f'\t\t\t(pin passive line (at 5.08 0 180) (length 2.54) (name "2" (effects (font (size 1.016 1.016)))) (number "2" (effects (font (size 1.016 1.016)))))\n'
        f"\t\t)\n"
        f"\t\t(embedded_fonts no)\n"
        f"\t)"
    )


def _diode_symbol(
    name: str,
    ref: str,
    val: str,
    footprint: str,
    desc: str,
    left_pin: tuple[str, str],
    right_pin: tuple[str, str],
    point_left: bool,
    lcsc: str = "",
    prefix: str = "",
) -> str:
    fp_full = f"{LIB_NAME}:{footprint}" if footprint else ""
    lcsc_line = (
        f'\n\t\t(property "LCSC" "{lcsc}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))'
        if lcsc
        else ""
    )
    if point_left:
        tri = "(xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)"
        bar = "(xy -1.27 1.27) (xy -1.27 -1.27)"
    else:
        tri = "(xy -1.27 1.27) (xy -1.27 -1.27) (xy 1.27 0) (xy -1.27 1.27)"
        bar = "(xy 1.27 1.27) (xy 1.27 -1.27)"
    return (
        f'\t(symbol "{prefix}{name}"\n'
        f"\t\t(pin_names (offset 0.508) (hide yes))\n"
        f"\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (in_pos_files yes) (duplicate_pin_numbers_are_jumpers no)\n"
        f'\t\t(property "Reference" "{ref}" (at 0 2.54 0) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Value" "{val}" (at 0 -2.54 0) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Footprint" "{fp_full}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Description" "{desc}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016)))){lcsc_line}\n'
        f'\t\t(symbol "{name}_0_1"\n'
        f"\t\t\t(polyline (pts {tri}) (stroke (width 0.254) (type default)) (fill (type none)))\n"
        f"\t\t\t(polyline (pts {bar}) (stroke (width 0.254) (type default)) (fill (type none)))\n"
        f"\t\t)\n"
        f'\t\t(symbol "{name}_1_1"\n'
        f'\t\t\t(pin passive line (at -5.08 0 0) (length 3.81) (name "{left_pin[1]}" (effects (font (size 1.016 1.016)))) (number "{left_pin[0]}" (effects (font (size 1.016 1.016)))))\n'
        f'\t\t\t(pin passive line (at 5.08 0 180) (length 3.81) (name "{right_pin[1]}" (effects (font (size 1.016 1.016)))) (number "{right_pin[0]}" (effects (font (size 1.016 1.016)))))\n'
        f"\t\t)\n"
        f"\t\t(embedded_fonts no)\n"
        f"\t)"
    )


def _pwr_flag_symbol(prefix: str = "") -> str:
    return (
        f'\t(symbol "{prefix}PWR_FLAG"\n'
        f"\t\t(power) (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))\n"
        f"\t\t(exclude_from_sim no) (in_bom no) (on_board no) (in_pos_files no) (duplicate_pin_numbers_are_jumpers no)\n"
        f'\t\t(property "Reference" "#FLG" (at 0 1.905 0) (hide yes) (effects (font (size 1.27 1.27))))\n'
        f'\t\t(property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.016 1.016))))\n'
        f'\t\t(property "Footprint" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))\n'
        f'\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))\n'
        f'\t\t(property "Description" "Power flag for ERC" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))\n'
        f'\t\t(symbol "PWR_FLAG_0_1"\n'
        f"\t\t\t(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none)))\n"
        f"\t\t)\n"
        f'\t\t(symbol "PWR_FLAG_1_1"\n'
        f'\t\t\t(pin power_out line (at 0 0 90) (length 0) (name "pwr" (effects (font (size 1.016 1.016)))) (number "1" (effects (font (size 1.016 1.016)))))\n'
        f"\t\t)\n"
        f"\t\t(embedded_fonts no)\n"
        f"\t)"
    )


# Generously sized symbol boxes so left/right pin names never crowd or touch.
BOX_SPECS: list[tuple[str, str, str, str, str, float, float, list[PinDef], str]] = [
    (
        "USB_C_6P",
        "J",
        "TYPE-C-31-M-17",
        "USB-C-SMD_10P-P1.00-L6.8-W8.9",
        "USB Type-C 6-pin power-only receptacle",
        10.16,
        6.35,
        [
            PinDef("2", "VBUS_1", "passive", -12.7, 3.81, "L"),
            PinDef("5", "VBUS_2", "passive", -12.7, 1.27, "L"),
            PinDef("3", "CC1", "passive", -12.7, -1.27, "L"),
            PinDef("4", "CC2", "passive", -12.7, -3.81, "L"),
            PinDef("1", "GND_1", "passive", 12.7, 3.81, "R"),
            PinDef("6", "GND_2", "passive", 12.7, 1.27, "R"),
            PinDef("0", "SHIELD", "passive", 12.7, -1.27, "R"),
        ],
        "C283540",
    ),
    (
        "USB_C_16P",
        "J",
        "TYPE-C-31-M-12",
        "USB_C_Receptacle_HRO_TYPE-C-31-M-12",
        "USB Type-C 16-pin USB 2.0 receptacle (HRO official footprint)",
        12.7,
        12.7,
        [
            PinDef("A4", "VBUS_A4", "passive", -15.24, 10.16, "L"),
            PinDef("A9", "VBUS_A9", "passive", -15.24, 7.62, "L"),
            PinDef("B4", "VBUS_B4", "passive", -15.24, 5.08, "L"),
            PinDef("B9", "VBUS_B9", "passive", -15.24, 2.54, "L"),
            PinDef("A6", "DP1", "bidirectional", -15.24, 0.0, "L"),
            PinDef("B6", "DP2", "bidirectional", -15.24, -2.54, "L"),
            PinDef("A7", "DN1", "bidirectional", -15.24, -5.08, "L"),
            PinDef("B7", "DN2", "bidirectional", -15.24, -7.62, "L"),
            PinDef("A5", "CC1", "passive", 15.24, 10.16, "R"),
            PinDef("B5", "CC2", "passive", 15.24, 7.62, "R"),
            PinDef("A8", "SBU1", "passive", 15.24, 5.08, "R"),
            PinDef("B8", "SBU2", "passive", 15.24, 2.54, "R"),
            PinDef("A1", "GND_A1", "passive", 15.24, 0.0, "R"),
            PinDef("A12", "GND_A12", "passive", 15.24, -2.54, "R"),
            PinDef("B1", "GND_B1", "passive", 15.24, -5.08, "R"),
            PinDef("B12", "GND_B12", "passive", 15.24, -7.62, "R"),
            PinDef("SH", "SHIELD", "passive", 15.24, -10.16, "R"),
        ],
        "C165948",
    ),
    (
        "TP4056",
        "U",
        "TP4056",
        "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP",
        "1S Li-Ion linear charger IC ESOP-8",
        10.16,
        8.89,
        [
            PinDef("4", "VCC", "power_in", -12.7, 6.35, "L"),
            PinDef("8", "CE", "input", -12.7, 3.81, "L"),
            PinDef("1", "TEMP", "input", -12.7, 1.27, "L"),
            PinDef("2", "PROG", "passive", -12.7, -1.27, "L"),
            PinDef("3", "GND", "power_in", -12.7, -3.81, "L"),
            PinDef("9", "EPAD", "power_in", -12.7, -6.35, "L"),
            PinDef("5", "BAT", "power_out", 12.7, 6.35, "R"),
            PinDef("7", "~{CHRG}", "open_collector", 12.7, 3.81, "R"),
            PinDef("6", "~{STDBY}", "open_collector", 12.7, 1.27, "R"),
        ],
        "C382139",
    ),
    (
        "JST_PH_2P",
        "J",
        "S2B-PH-SM4-TB",
        "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN",
        "JST-PH 2.0mm 2P right-angle SMD battery header",
        8.89,
        3.81,
        [
            PinDef("1", "VBAT+", "passive", -11.43, 1.27, "L"),
            PinDef("2", "GND-", "passive", -11.43, -1.27, "L"),
            PinDef("3", "MP1", "passive", 11.43, 1.27, "R"),
            PinDef("4", "MP2", "passive", 11.43, -1.27, "R"),
        ],
        "C295747",
    ),
    (
        "BATT_18650_1S",
        "BT",
        "Keystone-1042",
        "BatteryHolder_Keystone_1042_1x18650",
        "18650 horizontal SMD cell holder (Keystone 1042 official KiCad footprint)",
        8.89,
        3.81,
        [
            PinDef("1", "B+", "passive", -11.43, 1.27, "L"),
            PinDef("2", "B-", "passive", -11.43, -1.27, "L"),
        ],
        "C2988620",
    ),
    (
        "BATT_21700_1S",
        "BT",
        "BH-21700-B1BJ001",
        "BatteryHolder_21700_SMD_BH-21700-B1BJ001",
        "21700 horizontal SMD cell holder",
        8.89,
        3.81,
        [
            PinDef("1", "B+", "passive", -11.43, 1.27, "L"),
            PinDef("2", "B-", "passive", -11.43, -1.27, "L"),
        ],
        "C20606791",
    ),
    (
        "DW01A",
        "U",
        "DW01A",
        "SOT-23-6",
        "1S Li-Ion battery protection IC SOT-23-6",
        8.89,
        5.08,
        [
            PinDef("5", "VDD", "power_in", -11.43, 2.54, "L"),
            PinDef("2", "CS", "input", -11.43, 0.0, "L"),
            PinDef("6", "GND", "power_in", -11.43, -2.54, "L"),
            PinDef("1", "OD", "output", 11.43, 2.54, "R"),
            PinDef("3", "OC", "output", 11.43, 0.0, "R"),
            PinDef("4", "TD", "no_connect", 11.43, -2.54, "R"),
        ],
        "C351410",
    ),
    (
        "FS8205A",
        "Q",
        "FS8205A",
        "TSSOP-8_4.4x3mm_P0.65mm",
        "Dual N-Channel MOSFET 20V 9A TSSOP-8",
        10.16,
        6.35,
        [
            PinDef("1", "D12_1", "passive", -12.7, 3.81, "L"),
            PinDef("2", "S1_2", "passive", -12.7, 1.27, "L"),
            PinDef("3", "S1_3", "passive", -12.7, -1.27, "L"),
            PinDef("4", "G1", "input", -12.7, -3.81, "L"),
            PinDef("8", "D12_8", "passive", 12.7, 3.81, "R"),
            PinDef("7", "S2_7", "passive", 12.7, 1.27, "R"),
            PinDef("6", "S2_6", "passive", 12.7, -1.27, "R"),
            PinDef("5", "G2", "input", 12.7, -3.81, "R"),
        ],
        "C16052",
    ),
    (
        "LM66100DCK",
        "U",
        "LM66100DCKR",
        "SOT-363_SC-70-6",
        "1.5A ideal diode SC-70-6",
        8.89,
        5.08,
        [
            PinDef("1", "VIN", "power_in", -11.43, 2.54, "L"),
            PinDef("3", "~{CE}", "input", -11.43, 0.0, "L"),
            PinDef("2", "GND", "power_in", -11.43, -2.54, "L"),
            PinDef("6", "VOUT", "power_out", 11.43, 2.54, "R"),
            PinDef("5", "ST", "open_collector", 11.43, 0.0, "R"),
            PinDef("4", "NC", "no_connect", 11.43, -2.54, "R"),
        ],
        "C2869734",
    ),
    (
        "ME6211C33M5G",
        "U",
        "ME6211C33M5G-N",
        "SOT-23-5",
        "3.3V 500mA low-noise LDO SOT-23-5",
        8.89,
        5.08,
        [
            PinDef("1", "VIN", "power_in", -11.43, 2.54, "L"),
            PinDef("3", "CE", "input", -11.43, 0.0, "L"),
            PinDef("2", "VSS", "power_in", -11.43, -2.54, "L"),
            PinDef("5", "VOUT", "power_out", 11.43, 2.54, "R"),
            PinDef("4", "NC", "no_connect", 11.43, -2.54, "R"),
        ],
        "C82942",
    ),
    (
        "Q_PMOS_AO3401A",
        "Q",
        "AO3401A",
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        "P-MOSFET -30V -4A SOT-23",
        6.35,
        3.81,
        [
            PinDef("1", "G", "input", -8.89, 1.27, "L"),
            PinDef("2", "S", "passive", 8.89, 1.27, "R"),
            PinDef("3", "D", "passive", 8.89, -1.27, "R"),
        ],
        "C15127",
    ),
    (
        "Q_NMOS_AO3400A",
        "Q",
        "AO3400A",
        "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
        "N-MOSFET 30V 5.7A SOT-23",
        6.35,
        3.81,
        [
            PinDef("1", "G", "input", -8.89, 1.27, "L"),
            PinDef("3", "D", "passive", 8.89, 1.27, "R"),
            PinDef("2", "S", "passive", 8.89, -1.27, "R"),
        ],
        "C20917",
    ),
    (
        "AFC07-S24ECC-00",
        "J",
        "AFC07-S24ECC-00",
        "FPC-SMD_24P-P0.50_AFC07-S24ECC-00",
        "24P 0.5mm top-contact ZIF FPC connector (DESPI-C02 V1.0)",
        15.24,
        17.78,
        [
            PinDef("1", "P24_VCOM", "passive", -17.78, 15.24, "L"),
            PinDef("2", "P23_PREVGL", "passive", -17.78, 12.7, "L"),
            PinDef("3", "P22_VSL", "passive", -17.78, 10.16, "L"),
            PinDef("4", "P21_PREVGH", "passive", -17.78, 7.62, "L"),
            PinDef("5", "P20_VSH", "passive", -17.78, 5.08, "L"),
            PinDef("6", "P19_VPP", "passive", -17.78, 2.54, "L"),
            PinDef("7", "P18_VDD", "passive", -17.78, 0.0, "L"),
            PinDef("8", "P17_VSS", "passive", -17.78, -2.54, "L"),
            PinDef("9", "P16_VCI", "passive", -17.78, -5.08, "L"),
            PinDef("10", "P15_VDDIO", "passive", -17.78, -7.62, "L"),
            PinDef("11", "P14_SDA", "passive", -17.78, -10.16, "L"),
            PinDef("12", "P13_SCL", "passive", -17.78, -12.7, "L"),
            PinDef("13", "P12_CS", "passive", -17.78, -15.24, "L"),
            PinDef("14", "P11_DC", "passive", 17.78, 15.24, "R"),
            PinDef("15", "P10_RST", "passive", 17.78, 12.7, "R"),
            PinDef("16", "P9_BUSY", "passive", 17.78, 10.16, "R"),
            PinDef("17", "P8_BS1", "passive", 17.78, 7.62, "R"),
            PinDef("18", "P7_TSDA", "passive", 17.78, 5.08, "R"),
            PinDef("19", "P6_TSCL", "passive", 17.78, 2.54, "R"),
            PinDef("20", "P5_VGH", "passive", 17.78, 0.0, "R"),
            PinDef("21", "P4_VGL", "passive", 17.78, -2.54, "R"),
            PinDef("22", "P3_RESE", "passive", 17.78, -5.08, "R"),
            PinDef("23", "P2_GDR", "passive", 17.78, -7.62, "R"),
            PinDef("24", "P1_NC", "passive", 17.78, -10.16, "R"),
            PinDef("25", "MP1", "passive", 17.78, -12.7, "R"),
            PinDef("26", "MP2", "passive", 17.78, -15.24, "R"),
        ],
        "C11092",
    ),
    (
        "ESP32-C3-WROOM-02U",
        "U",
        "ESP32-C3-WROOM-02U-N4",
        "ESP32-C3-WROOM-02U",
        "Official Espressif ESP32-C3-WROOM-02U-N4 (18P 1.27mm castellated, IPEX/U.FL connector)",
        15.24,
        13.97,
        [
            PinDef("1", "3V3", "power_in", -17.78, 11.43, "L"),
            PinDef("2", "EN", "input", -17.78, 8.89, "L"),
            PinDef("3", "IO4", "bidirectional", -17.78, 6.35, "L"),
            PinDef("4", "IO5", "bidirectional", -17.78, 3.81, "L"),
            PinDef("5", "IO6", "bidirectional", -17.78, 1.27, "L"),
            PinDef("6", "IO7", "bidirectional", -17.78, -1.27, "L"),
            PinDef("7", "IO8", "bidirectional", -17.78, -3.81, "L"),
            PinDef("8", "IO9_BOOT", "bidirectional", -17.78, -6.35, "L"),
            PinDef("9", "GND", "power_in", -17.78, -8.89, "L"),
            PinDef("19", "EPAD_GND", "power_in", -17.78, -11.43, "L"),
            PinDef("18", "IO0", "bidirectional", 17.78, 11.43, "R"),
            PinDef("17", "IO1", "bidirectional", 17.78, 8.89, "R"),
            PinDef("16", "IO2", "bidirectional", 17.78, 6.35, "R"),
            PinDef("15", "IO3", "bidirectional", 17.78, 3.81, "R"),
            PinDef("14", "IO19_USB_DP", "bidirectional", 17.78, 1.27, "R"),
            PinDef("13", "IO18_USB_DN", "bidirectional", 17.78, -1.27, "R"),
            PinDef("12", "IO21_TXD", "bidirectional", 17.78, -3.81, "R"),
            PinDef("11", "IO20_RXD", "bidirectional", 17.78, -6.35, "R"),
            PinDef("10", "IO10", "bidirectional", 17.78, -8.89, "R"),
        ],
        "C2926676",
    ),
    (
        "ESP32-C3-Zero",
        "U",
        "Waveshare ESP32-C3-Zero",
        "ESP32-C3-Zero_Castellated",
        "Waveshare ESP32-C3-Zero prototyping/experiment module",
        12.7,
        12.7,
        [
            PinDef("1", "5V_VSYS", "power_in", -15.24, 10.16, "L"),
            PinDef("2", "GND", "power_in", -15.24, 7.62, "L"),
            PinDef("3", "3V3", "power_out", -15.24, 5.08, "L"),
            PinDef("4", "GPIO0", "bidirectional", -15.24, 2.54, "L"),
            PinDef("5", "GPIO1", "bidirectional", -15.24, 0.0, "L"),
            PinDef("6", "GPIO2", "bidirectional", -15.24, -2.54, "L"),
            PinDef("7", "GPIO3", "bidirectional", -15.24, -5.08, "L"),
            PinDef("8", "GPIO4", "bidirectional", -15.24, -7.62, "L"),
            PinDef("9", "GPIO5", "bidirectional", -15.24, -10.16, "L"),
            PinDef("18", "GPIO21", "bidirectional", 15.24, 10.16, "R"),
            PinDef("17", "GPIO20", "bidirectional", 15.24, 7.62, "R"),
            PinDef("16", "GPIO19", "bidirectional", 15.24, 5.08, "R"),
            PinDef("15", "GPIO18", "bidirectional", 15.24, 2.54, "R"),
            PinDef("14", "GPIO10", "bidirectional", 15.24, 0.0, "R"),
            PinDef("13", "GPIO9", "bidirectional", 15.24, -2.54, "R"),
            PinDef("12", "GPIO8", "bidirectional", 15.24, -5.08, "R"),
            PinDef("11", "GPIO7", "bidirectional", 15.24, -7.62, "R"),
            PinDef("10", "GPIO6", "bidirectional", 15.24, -10.16, "R"),
        ],
        "",
    ),
    (
        "GY-SHT40",
        "U",
        "GY-SHT40",
        "PinHeader_1x04_P2.54mm_Horizontal_SHT40",
        "GY-SHT40 breakout module on 1x4P 2.54mm bent header",
        8.89,
        5.08,
        [
            PinDef("1", "SDA", "bidirectional", -11.43, 3.81, "L"),
            PinDef("2", "SCL", "input", -11.43, 1.27, "L"),
            PinDef("3", "GND", "power_in", -11.43, -1.27, "L"),
            PinDef("4", "VIN", "power_in", -11.43, -3.81, "L"),
        ],
        "",
    ),
    (
        "SHT40-AD1B",
        "U",
        "SHT40-AD1B-R2",
        "Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad",
        "Sensirion SHT40-AD1B DFN-4 bare humidity/temperature sensor IC",
        8.89,
        5.08,
        [
            PinDef("1", "SDA", "bidirectional", -11.43, 2.54, "L"),
            PinDef("2", "SCL", "input", -11.43, -2.54, "L"),
            PinDef("3", "VDD", "power_in", 11.43, 2.54, "R"),
            PinDef("4", "VSS", "power_in", 11.43, -2.54, "R"),
        ],
        "C2909890",
    ),
    (
        "SW_4P",
        "SW",
        "TS-1187A",
        "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5",
        "5.1x5.1mm SMD tactile momentary switch",
        6.35,
        3.81,
        [
            PinDef("1", "A1", "passive", -8.89, 1.27, "L"),
            PinDef("3", "A2", "passive", -8.89, -1.27, "L"),
            PinDef("2", "B1", "passive", 8.89, 1.27, "R"),
            PinDef("4", "B2", "passive", 8.89, -1.27, "R"),
        ],
        "C318884",
    ),
    (
        "EC11_ENCODER",
        "SW",
        "EC11-20P-SW",
        "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm",
        "Vertical THT EC11 rotary encoder (official KiCad Alps EC11E pad names)",
        8.89,
        6.35,
        [
            PinDef("A", "A", "passive", -11.43, 3.81, "L"),
            PinDef("C", "C_GND", "passive", -11.43, 1.27, "L"),
            PinDef("B", "B", "passive", -11.43, -1.27, "L"),
            PinDef("S1", "SW1", "passive", 11.43, 3.81, "R"),
            PinDef("S2", "SW2", "passive", 11.43, 1.27, "R"),
            PinDef("MP", "MOUNT", "passive", 11.43, -1.27, "R"),
        ],
        "",
    ),
    (
        "BUZZER_PASSIVE",
        "BZ",
        "Buzzer 8.5x8.5",
        "Buzzer_SMD_8.5x8.5mm",
        "8.5x8.5mm SMD passive electromagnetic buzzer (3-5V)",
        6.35,
        3.81,
        [
            PinDef("1", "+", "passive", -8.89, 1.27, "L"),
            PinDef("2", "-", "passive", -8.89, -1.27, "L"),
        ],
        "",
    ),
]


def build_sym_pins() -> dict[str, dict[str, tuple[float, float, str]]]:
    pins: dict[str, dict[str, tuple[float, float, str]]] = {
        "R_0805": {"1": (-5.08, 0.0, "L"), "2": (5.08, 0.0, "R")},
        "C_0805": {"1": (-5.08, 0.0, "L"), "2": (5.08, 0.0, "R")},
        "NTC_0805": {"1": (-5.08, 0.0, "L"), "2": (5.08, 0.0, "R")},
        "L_10uH": {"1": (-5.08, 0.0, "L"), "2": (5.08, 0.0, "R")},
        "D_B5819W": {"1": (-5.08, 0.0, "L"), "2": (5.08, 0.0, "R")},
        "LED_CHRG": {"1": (-5.08, 0.0, "L"), "2": (5.08, 0.0, "R")},
        "LED_STDBY": {"2": (-5.08, 0.0, "L"), "1": (5.08, 0.0, "R")},
        "PWR_FLAG": {"1": (0.0, 0.0, "D")},
    }
    for name, *_rest, pdefs, _lcsc in BOX_SPECS:
        pins[name] = {p.number: (p.x, p.y, p.side) for p in pdefs}
    return pins


def build_sym_boxes() -> dict[str, tuple[float, float]]:
    """Build half-width and half-height bounds for each symbol body.

    Returns
    -------
    dict of str to tuple of (float, float)
        Mapping from symbol name to ``(half_w, half_h)`` in millimeters.
    """
    boxes: dict[str, tuple[float, float]] = {
        "R_0805": (2.54, 1.016),
        "C_0805": (2.54, 1.016),
        "NTC_0805": (2.54, 1.016),
        "L_10uH": (2.54, 1.016),
        "D_B5819W": (1.27, 1.27),
        "LED_CHRG": (1.27, 1.27),
        "LED_STDBY": (1.27, 1.27),
        "PWR_FLAG": (1.016, 2.54),
    }
    for name, _ref, _val, _fp, _desc, hw, hh, _pdefs, _lcsc in BOX_SPECS:
        boxes[name] = (hw, hh)
    return boxes


SYM_PINS: dict[str, dict[str, tuple[float, float, str]]] = build_sym_pins()
SYM_BOXES: dict[str, tuple[float, float]] = build_sym_boxes()


def build_symbol_entries(prefix: str = "") -> str:
    parts_list = [
        _two_pin_passive(
            "R_0805", "R", "R", "R0805", "0805 Thick Film Resistor", prefix=prefix
        ),
        _two_pin_passive(
            "C_0805", "C", "C", "C0805", "0805 MLCC Capacitor", prefix=prefix
        ),
        _two_pin_passive(
            "NTC_0805",
            "RT",
            "10k B3950",
            "R0805",
            "10k B3950 0805 NTC Thermistor",
            lcsc="C2892549",
            prefix=prefix,
        ),
        _two_pin_passive(
            "L_10uH",
            "L",
            "10uH 1A",
            "IND-SMD_L4.9-W4.9_CDRH4D28C",
            "10uH 1A Shielded Power Inductor",
            lcsc="C350665",
            prefix=prefix,
        ),
        _diode_symbol(
            "D_B5819W",
            "D",
            "B5819W",
            "SOD-123_L2.7-W1.6-LS3.7-RD-1",
            "40V 1A Schottky Diode SOD-123",
            left_pin=("1", "K"),
            right_pin=("2", "A"),
            point_left=True,
            lcsc="C8598",
            prefix=prefix,
        ),
        _diode_symbol(
            "LED_CHRG",
            "LED",
            "RED",
            "LED0805-RD",
            "0805 Red LED",
            left_pin=("1", "A"),
            right_pin=("2", "K"),
            point_left=False,
            lcsc="C84256",
            prefix=prefix,
        ),
        _diode_symbol(
            "LED_STDBY",
            "LED",
            "GREEN",
            "LED0805-R-RD",
            "0805 Emerald Green LED",
            left_pin=("2", "K"),
            right_pin=("1", "A"),
            point_left=True,
            lcsc="C2297",
            prefix=prefix,
        ),
    ]
    for name, ref, val, fp, desc, hw, hh, pdefs, lcsc in BOX_SPECS:
        parts_list.append(
            _box_symbol(
                name, ref, val, fp, desc, hw, hh, pdefs, lcsc=lcsc, prefix=prefix
            )
        )
    parts_list.append(_pwr_flag_symbol(prefix=prefix))
    return "\n".join(parts_list)


def build_symbol_library() -> str:
    body = build_symbol_entries(prefix="")
    return (
        '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "blocke_eda")\n'
        '\t(generator_version "10.0")\n'
        f"{body}\n)\n"
    )
