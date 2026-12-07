# Waterproofing & Enclosure Design (SolidCraft + JLCPCB 3D Printing)

Target: **Portrait stem-mounted (`把立竖向`), rain/splash/wash protection (IP65–IP67 DIY)** using 3D-printed parts and inexpensive off-the-shelf sealing materials.

> **Status:** Phase 2C parametric 3D CAD scripts completed in **SolidCraft** ([enclosure/](../enclosure/)) using frozen Phase 2B PCB mechanical coordinates from [hardware.md](hardware.md). Binary `.sc`, `.step`, and `.stl` files are generated outputs and gitignored.

## Portrait Stem-Mounted Envelope & Stackup

- **Outer body dimensions:** **47.0 mm (W) × 82.0 mm (L) × 29.0 mm (H)** (`Z = -9.0 .. +20.0 mm`, `corner_r = 4.5 mm`), with the lower stem-mount section **100% flush** with the upper housing (zero step or ledge around the perimeter).
- **Z-Stackup (Top → Bottom, `Z = 0` = bottom floor outer face):**
  1. **Top Bezel (`TopBezel`, `Z = 14.3 .. 20.0 mm`):** `24.2 × 49.0 mm` viewing cutout with `30.4 × 60.4 × 1.6 mm` recessed pocket for a `1.5 mm` clear acrylic / polycarbonate lens bonded with **neutral-cure RTV silicone**.
  2. **2.13" E-Ink Panel (`Z = 15.1 .. 16.3 mm`):** `29.2 × 59.2 mm` (`GDEY0213B74`), rotated `180°` so its FPC wraps cleanly over the `+Y` top edge to `J2`.
  3. **Carrier PCB (`Z = 13.5 .. 15.1 mm`):** `34.0 × 66.0 × 1.6 mm` mounted **upside-down** (`X = 17.0 - x_pcb`, `Y = y_pcb - 37.0`) onto 4× `M2.0` internal standoffs (`(±14.21, +25.99)` and `(±14.21, -27.35)` mm, `OD 4.8 mm`, `ID 1.8 mm`), with the 49 Top SMD components facing down into the battery bay and `SW1` facing up on the bottom-front chin `(0.0, -32.43)`.
  4. **Battery Bay (`Z = 2.5 .. 13.5 mm`):** `1S 600–800 mAh` LiPo cell (`~6 × 25 × 40 mm`) beneath the PCB.

## Shell, Closure & Perimeter Seal

- **Two-part housing:** [bottom_tub.json](../enclosure/bottom_tub.json) + [top_bezel.json](../enclosure/top_bezel.json) + captive rigid [button_cap.json](../enclosure/button_cap.json) (combined in [assembly.json](../enclosure/assembly.json), which includes a 6-layer native **`Exploded View`** separating `BottomTub`, `PCB_Ref`, `EInk_Ref`, `SiliconeMembrane_Ref`, `ButtonCap`, and `TopBezel` vertically along `+Z`—switch between `Exploded View` and `None`/Assembled in SolidCraft).
- **Ergonomic & print-friendly fillets:** `TopBezel` features an `R 2.2 mm` outer top rim fillet, `R 0.5 mm` viewing cutout fillet, and `R 0.6 mm` button bore lead-in; `ButtonCap` has an `R 1.0 mm` domed top and `R 0.4 mm` stem root fillet; `BottomTub` has an `R 1.0 mm` bottom outer perimeter fillet, `R 0.3 mm` stem-arch edge fillet, `R 0.8 mm` anti-chafe strap tunnel rim fillets, and `R 0.5 mm` USB-C port lead-in.
- **Bottom-up screw closure:** **4× `M2.0 × 14 mm` stainless screws** inserted from the 4 flush bottom corner counterbores (`(±19.8, ±36.5)` mm, `Z = -9.0 .. +2.5 mm`) thread into `4.4 mm` deep blind pilot holes (`Ø 1.8 mm`) in `TopBezel`, keeping the top face completely screw-free for waterproofing.
- **Perimeter lap joint:** `BottomTub` has a `1.4 mm` outer step lip (`Z = 14.3 .. 15.5 mm`) mating with `TopBezel`'s `1.2 mm` inner skirt (`0.3 mm` radial assembly clearance). Apply a thin bead of **neutral-cure RTV silicone** or printed TPU gasket inside the step channel before tightening.

## Single Button, USB-C & Barometer Vent

- **Captive rigid button + continuous silicone membrane (`ButtonCap`, IP67):** Centered on the rear/bottom chin `(0.0, -32.43)` mm directly over `SW1` (`Z = 16.6 mm`). Insert the rigid 3D-printed `ButtonCap` (`Ø 6.8 mm` stem, `Ø 8.4 × 1.0 mm` flange) from inside `TopBezel` into the `Ø 7.4 / Ø 9.0 mm` stepped bore (`Z = 16.9 .. 18.2 mm`, `0.3 mm` radial and axial play). Then bond a **`Ø 10.5 mm × 0.3 mm` soft silicone sheet disc** (Shore 30A–50A) continuously `360°` onto `TopBezel`'s unbroken `Ø 9.0 .. Ø 10.8 mm` sealing shelf at `Z = 16.9 mm` using **neutral-cure RTV silicone** (704/705), completely sealing the opening behind the button while transmitting crisp tactile clicks to `SW1`.
- **USB-C cutout (`J1`):** Slot (`10.6 × 5.2 mm`, `R = 2.6 mm`) through the sheltered `-Y` rear wall at **`X = +10.14 mm, Z = 11.9 mm`**. Seal with a **$0.10 silicone USB-C dust/water plug** while riding.
- **Barometer vent (`J5`):** `Ø 1.2 mm` pressure-equalization pinhole through the bottom floor at **`X = -10.05 mm, Y = -20.62 mm`** so the `J5` barometer measures ambient air pressure accurately for altitude/climb tracking. Stick an adhesive **ePTFE waterproof breathable membrane patch** on the inside floor over the pinhole. Because `|Y| = 20.62 mm` lies outside the `28.0 mm` strap tunnel (`|Y| <= 14.0 mm`), the vent exits cleanly into the sheltered rear concave stem arch.

## Stem Mount (`把立固定`)

- **Concave stem saddle (`R = 19 mm`):** Molded seamlessly end-to-end across the flush `47.0 × 82.0 mm` bottom (`Z = -9.0 .. 0.0 mm`, concave arch `Z = -5.8 .. -9.0 mm`); line with a `2 mm` stick-on EPDM anti-slip pad.
- **Elastic Velcro strap pass-through tunnel (`魔术贴弹性绑带孔`):** `28.0 mm (W) × 3.2 mm (H)` rounded-rectangle horizontal tunnel (`R = 1.2 mm`, `Y = -14.0 .. +14.0 mm`, `Z = -3.8 .. -0.6 mm`) cutting cleanly through `±X` above the concave arch, with a `2.0 mm` lower arch bridge and a solid `3.1 mm` waterproof floor wall separating the tunnel from the interior battery bay (`Z >= 2.5 mm`). Zero protruding side lugs and zero through-holes into the electronics cavity.

## JLCPCB 3D Printing Guide

The files in [enclosure/](../enclosure/) (`*.json`) are **SolidCraft native plain-text design files**, directly openable in the SolidCraft Desktop GUI while keeping Git zero-binary. Export `.step` / `.stl` files into `enclosure/output/` (gitignored) with `solidcraft-cli`:

```bash
cd bike-speedometer/enclosure
solidcraft-cli run --in bottom_tub.json --out output/bottom_tub.step --out output/bottom_tub.stl
solidcraft-cli run --in top_bezel.json --out output/top_bezel.step --out output/top_bezel.stl
solidcraft-cli run --in button_cap.json --out output/button_cap.step --out output/button_cap.stl
solidcraft-cli run --in assembly.json --out output/assembly.step
```

| Part | Upload File (`enclosure/output/`) | Recommended JLCPCB Material | Notes |
| :--- | :--- | :--- | :--- |
| Bottom Tub | `bottom_tub.step` (or `.stl`) | **MJF PA12** (Black Nylon) or **SLA 8001/9000R** | `PA12` is toughest for stem straps & self-tapping `M2.0` screws |
| Top Bezel | `top_bezel.step` (or `.stl`) | **MJF PA12** (Black Nylon) or **SLA 8001/9000R** | Print face set to flat top (`Z = 20 mm`) |
| Button Cap | `button_cap.step` (or `.stl`) | **MJF PA12** or **SLA** | Rigid cap: `Ø 8.4 mm` flange, `Ø 6.8 mm` stem (sealed behind by `Ø 10.5 × 0.3 mm` silicone disc) |

## PCB Conformal Coating

Apply silicone or acrylic conformal coating to both sides of the assembled PCB (masking the barometer sensor port, `J2` FPC contacts, `SW1` actuator, and `J1`/Zero USB-C interiors).
