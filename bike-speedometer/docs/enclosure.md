# Waterproofing & Enclosure Design (SolidCraft + JLCPCB 3D Printing)

Target: **Portrait stem-mounted (`把立竖向`), rain/splash/wash protection (IP65–IP67 DIY)** using 3D-printed parts and inexpensive off-the-shelf sealing materials.

> **Status:** Phase 2C parametric 3D CAD scripts completed in **SolidCraft** ([enclosure/scripts/](../enclosure/scripts/)) using frozen Phase 2B PCB mechanical coordinates from [hardware.md](hardware.md). Binary `.sc`, `.step`, and `.stl` files are generated outputs and gitignored.

## Portrait Stem-Mounted Envelope & Stackup

- **Outer body dimensions:** **47.0 mm (W) × 82.0 mm (L) × 20.0 mm (H)** (plus `3.5 mm` concave stem saddle below `Z = 0` and `4.5 mm` side O-ring hook lugs, total envelope `56.0 × 82.0 × 23.5 mm`).
- **Z-Stackup (Top → Bottom, `Z = 0` = bottom floor outer face):**
  1. **Top Bezel (`TopBezel`, `Z = 14.3 .. 20.0 mm`):** `24.2 × 49.0 mm` viewing cutout with `30.4 × 60.4 × 1.6 mm` recessed pocket for a `1.5 mm` clear acrylic / polycarbonate lens bonded with **neutral-cure RTV silicone**.
  2. **2.13" E-Ink Panel (`Z = 15.1 .. 16.3 mm`):** `29.2 × 59.2 mm` (`GDEY0213B74`), rotated `180°` so its FPC wraps cleanly over the `+Y` top edge to `J2`.
  3. **Carrier PCB (`Z = 13.5 .. 15.1 mm`):** `34.0 × 66.0 × 1.6 mm` mounted **upside-down** (`X = 17.0 - x_pcb`, `Y = y_pcb - 37.0`) onto 4× `M2.0` internal standoffs (`(±14.21, +25.99)` and `(±14.21, -27.35)` mm, `OD 4.8 mm`, `ID 1.8 mm`), with the 49 Top SMD components facing down into the battery bay and `SW1` facing up on the bottom-front chin `(0.0, -32.43)`.
  4. **Battery Bay (`Z = 2.5 .. 13.5 mm`):** `1S 600–800 mAh` LiPo cell (`~6 × 25 × 40 mm`) beneath the PCB.

## Shell, Closure & Perimeter Seal

- **Two-part housing:** [bottom_tub.json](../enclosure/scripts/bottom_tub.json) + [top_bezel.json](../enclosure/scripts/top_bezel.json) + captive [button_cap.json](../enclosure/scripts/button_cap.json) (combined in [assembly.json](../enclosure/scripts/assembly.json)).
- **Bottom-up screw closure:** **4× `M2.0 × 14 mm` stainless screws** inserted from the bottom counterbores (`(±19.8, ±36.5)` mm) thread into `4.4 mm` deep blind pilot holes (`Ø 1.8 mm`) in `TopBezel`, keeping the top face completely screw-free for waterproofing.
- **Perimeter lap joint:** `BottomTub` has a `1.4 mm` outer step lip (`Z = 14.3 .. 15.5 mm`) mating with `TopBezel`'s `1.2 mm` inner skirt (`0.3 mm` radial assembly clearance). Apply a thin bead of **neutral-cure RTV silicone** or printed TPU gasket inside the step channel before tightening.

## Single Button, USB-C & Barometer Vent

- **Captive button (`ButtonCap`):** Centered on the rear/bottom chin `(0.0, -32.43)` mm directly over `SW1`. Retain inside `TopBezel`'s `Ø 7.4 / Ø 10.0 mm` stepped bore, optionally backed by a thin silicone boot or RTV bead around the flange for IP65 sealing.
- **USB-C cutout (`J1`):** Slot (`10.6 × 5.2 mm`, `R = 2.6 mm`) through the sheltered `-Y` rear wall at **`X = +10.14 mm, Z = 11.9 mm`**. Seal with a **$0.10 silicone USB-C dust/water plug** while riding.
- **Barometer vent (`J5`):** `Ø 1.2 mm` pinhole through the bottom floor at **`X = -10.05 mm, Y = -20.62 mm`**. Stick an adhesive **ePTFE waterproof breathable membrane patch** on the inside floor over the pinhole.

## Stem Mount (`把立固定`)

- **Concave stem saddle (`R = 19 mm`):** Molded under `BottomTub` (`Z = -3.5 .. 0.0 mm`); line with a `2 mm` stick-on EPDM anti-slip pad.
- **4× Side hook lugs:** Molded along `±X` flanks at `Y = ±19.0 mm` for crossed EPDM/silicone O-ring straps (zero through-holes into the electronics cavity).

## JLCPCB 3D Printing Guide

Run the SolidCraft scripts in [enclosure/scripts/](../enclosure/scripts/) to regenerate `.step` / `.stl` files into `enclosure/output/` (gitignored):

| Part | Upload File (`enclosure/output/`) | Recommended JLCPCB Material | Notes |
| :--- | :--- | :--- | :--- |
| Bottom Tub | `bottom_tub.step` (or `.stl`) | **MJF PA12** (Black Nylon) or **SLA 8001/9000R** | `PA12` is toughest for stem straps & self-tapping `M2.0` screws |
| Top Bezel | `top_bezel.step` (or `.stl`) | **MJF PA12** (Black Nylon) or **SLA 8001/9000R** | Print face set to flat top (`Z = 20 mm`) |
| Button Cap | `button_cap.step` (or `.stl`) | **MJF PA12** or **SLA** (or **TPU** if available) | Captive flange `Ø 9.2 mm`, stem `Ø 6.8 mm` |

## PCB Conformal Coating

Apply silicone or acrylic conformal coating to both sides of the assembled PCB (masking the barometer sensor port, `J2` FPC contacts, `SW1` actuator, and `J1`/Zero USB-C interiors).
