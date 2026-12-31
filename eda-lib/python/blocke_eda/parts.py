"""Verified LCSC C# part catalog aligned with parts/lcsc-bom.csv."""

from dataclasses import dataclass

LIB_NAME = "blocke"


@dataclass(frozen=True)
class PartSpec:
    symbol: str
    value: str
    footprint: str
    lcsc: str = ""
    description: str = ""


# Passives (0805 1% UNI-ROYAL / Samsung MLCC whitelist)
R_3R = PartSpec("R_0805", "3R", "R0805", "C17660", "3 ohm 1% 0805")
R_100R = PartSpec("R_0805", "100R", "R0805", "C17408", "100 ohm 1% 0805")
R_1K = PartSpec("R_0805", "1k", "R0805", "C17513", "1k ohm 1% 0805")
R_1K2 = PartSpec("R_0805", "1.2k", "R0805", "C17379", "1.2k ohm 1% 0805 (TP4056 1A)")
R_2K4 = PartSpec("R_0805", "2.4k", "R0805", "C17526", "2.4k ohm 1% 0805 (TP4056 500mA)")
R_5K1 = PartSpec("R_0805", "5.1k", "R0805", "C27834", "5.1k ohm 1% 0805")
R_10K = PartSpec("R_0805", "10k", "R0805", "C17414", "10k ohm 1% 0805")
R_51K = PartSpec("R_0805", "51k", "R0805", "C17737", "51k ohm 1% 0805")
R_100K = PartSpec("R_0805", "100k", "R0805", "C149504", "100k ohm 1% 0805")
R_470K = PartSpec("R_0805", "470k", "R0805", "C17709", "470k ohm 1% 0805")
NTC_10K = PartSpec(
    "NTC_0805", "10k B3950", "R0805", "C2892549", "10k 1% B3950 0805 NTC"
)

C_100N = PartSpec("C_0805", "100nF 50V", "C0805", "C49678", "100nF 50V X7R 0805")
C_1U = PartSpec("C_0805", "1uF 50V", "C0805", "C28323", "1uF 50V X7R 0805")
C_4U7 = PartSpec("C_0805", "4.7uF 25V", "C0805", "C1779", "4.7uF 25V X5R 0805")
C_10U = PartSpec("C_0805", "10uF 25V", "C0805", "C15850", "10uF 25V X5R 0805")
C_22U = PartSpec("C_0805", "22uF 25V", "C0805", "C45783", "22uF 25V X5R 0805")

# Inductors, diodes, LEDs, MOSFETs
L_10U = PartSpec(
    "L_10uH",
    "10uH 1A",
    "IND-SMD_L4.9-W4.9_CDRH4D28C",
    "C350665",
    "10uH 1A shielded power inductor (with electrode silkscreen bars)",
)
D_B5819W = PartSpec(
    "D_B5819W",
    "B5819W",
    "SOD-123_L2.7-W1.6-LS3.7-RD-1",
    "C8598",
    "40V 1A Schottky diode SOD-123",
)
LED_RED = PartSpec("LED_CHRG", "RED", "LED0805-RD", "C84256", "0805 Red LED")
LED_GREEN = PartSpec(
    "LED_STDBY", "GREEN", "LED0805-R-RD", "C2297", "0805 Emerald Green LED"
)
Q_AO3401A = PartSpec(
    "Q_PMOS_AO3401A",
    "AO3401A",
    "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
    "C15127",
    "P-MOSFET -30V -4A SOT-23",
)
Q_AO3400A = PartSpec(
    "Q_NMOS_AO3400A",
    "AO3400A",
    "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
    "C20917",
    "N-MOSFET 30V 5.7A SOT-23",
)

# Power ICs & connectors
USB_C_6P = PartSpec(
    "USB_C_6P",
    "TYPE-C-31-M-17",
    "USB-C-SMD_10P-P1.00-L6.8-W8.9",
    "C283540",
    "USB-C 6-pin power-only receptacle",
)
USB_C_16P = PartSpec(
    "USB_C_16P",
    "TYPE-C-31-M-12",
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "C165948",
    "USB-C 16-pin USB 2.0 receptacle (HRO official footprint, native ESP32-C3 USB)",
)
TP4056 = PartSpec(
    "TP4056",
    "TP4056",
    "ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP",
    "C382139",
    "1S Li-Ion linear charger ESOP-8",
)
LM66100 = PartSpec(
    "LM66100DCK",
    "LM66100DCKR",
    "SOT-363_SC-70-6",
    "C2869734",
    "1.5A ideal diode SC-70-6",
)
DW01A = PartSpec(
    "DW01A",
    "DW01A",
    "SOT-23-6",
    "C351410",
    "1S Li-Ion battery protection IC SOT-23-6 (official KiCad IPC footprint)",
)
FS8205A = PartSpec(
    "FS8205A",
    "FS8205A",
    "TSSOP-8_4.4x3mm_P0.65mm",
    "C16052",
    "Dual N-MOSFET 20V 9A TSSOP-8 (official KiCad IPC footprint)",
)
ME6211_3V3 = PartSpec(
    "ME6211C33M5G",
    "ME6211C33M5G-N",
    "SOT-23-5",
    "C82942",
    "3.3V 500mA low-noise LDO SOT-23-5 (official KiCad IPC footprint)",
)
JST_PH_2P = PartSpec(
    "JST_PH_2P",
    "S2B-PH-SM4-TB",
    "CONN-SMD_P2.00_S2B-PH-SM4-TB-LF-SN",
    "C295747",
    "JST-PH 2.0mm 2P right-angle SMD battery header",
)
BATT_18650 = PartSpec(
    "BATT_18650_1S",
    "Keystone-1042 / 18650 SMD",
    "BatteryHolder_Keystone_1042_1x18650",
    "C2988620",
    "18650 horizontal SMD cell holder (Keystone 1042 KiCad official footprint; verify against ordered SKU)",
)
BATT_21700 = PartSpec(
    "BATT_21700_1S",
    "BH-21700-B1BJ001",
    "BatteryHolder_21700_SMD_BH-21700-B1BJ001",
    "C20606791",
    "21700 horizontal SMD cell holder (verify vendor CAD from LCSC before fab)",
)

# Display, sensors, MCUs, UI, audio
FPC_24P_EPD = PartSpec(
    "AFC07-S24ECC-00",
    "AFC07-S24ECC-00",
    "FPC-SMD_24P-P0.50_AFC07-S24ECC-00",
    "C11092",
    "24P 0.5mm top-contact ZIF FPC connector (DESPI-C02 V1.0)",
)
GY_SHT40 = PartSpec(
    "GY-SHT40",
    "GY-SHT40",
    "PinHeader_1x04_P2.54mm_Horizontal_SHT40",
    "",
    "GY-SHT40 breakout module on 1x4P 2.54mm bent header",
)
SHT40_IC = PartSpec(
    "SHT40-AD1B",
    "SHT40-AD1B-R2",
    "Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad",
    "C2909890",
    "Sensirion SHT40-AD1B DFN-4 bare sensor IC (official KiCad Sensirion footprint)",
)
ESP32_C3_WROOM_02U = PartSpec(
    "ESP32-C3-WROOM-02U",
    "ESP32-C3-WROOM-02U-N4",
    "ESP32-C3-WROOM-02U",
    "C2926676",
    "Official Espressif ESP32-C3-WROOM-02U-N4 (18-pin 1.27mm castellated, IPEX/U.FL external antenna)",
)
ESP32_C3_ZERO = PartSpec(
    "ESP32-C3-Zero",
    "Waveshare ESP32-C3-Zero",
    "ESP32-C3-Zero_Castellated",
    "",
    "Waveshare ESP32-C3-Zero prototyping/experiment module",
)
SW_TS1187A = PartSpec(
    "SW_4P",
    "TS-1187A",
    "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5",
    "C318884",
    "5.1x5.1mm SMD tactile momentary switch",
)
EC11_ENCODER = PartSpec(
    "EC11_ENCODER",
    "EC11-20P-SW",
    "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm",
    "",
    "Vertical THT EC11 rotary encoder (official KiCad Alps EC11E footprint)",
)
BUZZER_PASSIVE = PartSpec(
    "BUZZER_PASSIVE",
    "Buzzer 8.5x8.5 3-5V",
    "Buzzer_SMD_8.5x8.5mm",
    "",
    "8.5x8.5mm SMD passive electromagnetic buzzer (2.7kHz/4kHz)",
)
