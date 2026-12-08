# Waterproofing & Enclosure Design (SolidCraft + JLCPCB 3D Printing)

Target: **Portrait stem-mounted (`把立竖向`), rain/splash/wash protection (IP65–IP67 DIY)** using light-colored heat-resistant 3D-printed parts and inexpensive off-the-shelf sealing materials.

> **Status:** **Phase C complete** — rebuilt in [enclosure/](../enclosure/) (`56.0 × 111.0 × 36.0 mm` total height including `9.2 mm` stem saddle / `26.8 mm` main housing; `closed: true`, `open_bodies_skipped: 0`, `print_faces` `all_set: true`, verified with 117-body B-rep collision checking + multi-view & cross-section renders) around the `44.0 × 81.0 mm` PCB and [../model/](../model/README.md) reference assemblies.

## Summer Thermal & Print Material Requirements (Mandatory)

- **Print Color & Material:** Must be printed in **white or light-grey heat-resistant material** to minimize solar heat absorption during summer outdoor rides (black shells run +10–15°C hotter in direct sun, threatening `GDEY027T91`'s `50°C` operating limit and LiPo safety):
  - **Recommended JLCPCB SLA:** **9000R White** or **LEDO 6060 White** resin.
  - **Recommended FDM / MJF:** **White or light-grey ASA / PETG** (never use PLA, which softens near `55°C`, and avoid black nylon/resin).
- **CAD Appearance Convention:** All SolidCraft enclosure bodies in Phase C use white/light-grey colors: `BottomTub` (`#e5e7eb`), `TopBezel` (`#f4f5f7`), and `ButtonCap` (`#d1d5db`).

## Phase C Frozen 2.7" Envelope & Z-Stackup (`56.0 × 111.0 mm`)

- **Outer Envelope:** **`56.0 mm (W) × 111.0 mm (L)`** (`X ∈ [-28.0, +28.0]`, `Y ∈ [-53.0, +58.0]`, `R 5.0 mm` corners, `2.8 mm` walls; `36.0 mm` total height from `Z = -9.20` saddle foot to `Z = +26.80` bezel top). The `+3.0 mm` south chin extension provides room for a stress-free `R = 2.40 mm` 180° U-bend on the e-ink FPC.
- **Front Lens (Off-the-Shelf Tempered Glass):** `45.0 × 66.0 × 0.33 mm` (`R 1.5 mm` corners, centered at `(0.0, +2.0)`) 3.0" 3:2 full-transparent camera tempered glass bonded directly onto `GDEY027T91`'s `FrontLaminate` (`45.80 × 66.42 mm`, stopping cleanly above the bottom FPC glass ledge). `TopBezel` provides a **`40.4 × 59.6 mm`** (`R 1.5 mm`) viewing window centered on `ActiveArea` (`(0.0, +2.75)`) and a `45.8 × 66.8 mm` pocket (`0.50 mm` inner perimeter clearance) filled with **neutral-cure RTV silicone (704/705)**. *(Verify exact dimensions of the received tempered glass before final print.)*
- **Top Forehead GNSS Bay:** Dedicated upper cradle (`19.0 × 19.0 mm` pocket centered at `(0.0, +45.7)` with a `6.5 mm` coax exit notch toward `J4` at `(+15.5, +28.5)`) housing the **`18×18×4 mm` active GPS+BDS ceramic patch antenna** (`6.3 mm` total height, `Z = +18.70 .. +25.00`) directly beneath a **`1.60 mm` thin white RF-transparent radome** (`Z = +25.20 .. +26.80`), kept completely clear of the e-ink glass and battery.
- **Screwless PCB Retention & Foam Backing:** `BottomTub` side support ledges (`Z = +19.50`), lateral/end locating ribs (`Z = +19.50 .. +21.00`, `PcbTabNL` fused to the `-X` wall and `PcbTabNR` fused to the GNSS cradle), and two `TopBezel` bottom-chin clamping posts (`(±15.0, -46.0)`, `Z = +21.15`) hold the **`44.0 × 81.0 mm`** carrier PCB without `M2` PCB screws. Place a **`1.5 mm` single-sided adhesive black EVA foam pad** (`40 × 66 mm`, `Z = +21.10 .. +22.60`) between `B.Cu` and the e-ink glass backing for shock absorption and electrical insulation (avoid EPE pearl foam, which permanently compresses in summer heat).
- **Battery Bay:** **`11.5 × 41.8 × 64.5 mm`** cavity (`X ∈ [-20.9, +20.9]`, `Y ∈ [-39.0, +25.5]`, `Z = +2.40 .. +13.90`) beneath the PCB for the **`104060` (`3000 mAh`)** LiPo cell (`40 × 60 × 10 mm` + `3 mm` PCM + foam/silicone thermal pad buffer). An electrically insulating silicone thermal pad (`导热硅胶垫`) may optionally be used as the soft cushion between the `104060` bottom face and the shaded stem-side floor (keep `TP4056` thermally isolated from the battery and never couple the battery to sunlit top/side walls).

| Z Range (`mm`) | Layer / Component | Notes |
| :--- | :--- | :--- |
| `-9.20 .. -5.50` | `R 19.0 mm` concave stem saddle | Center `(X=0, Z=-24.5)`, crown at `Z = -5.50` |
| `-3.50 .. -0.10` | `30.0 × 3.4 mm` strap tunnel | `Y ∈ [-15.0, +15.0]`, `2.0 mm` bridge below, `2.5 mm` floor above |
| `+2.40 .. +13.90` | `104060` 3000 mAh battery bay | `11.5 × 41.8 × 64.5 mm` cavity |
| `+13.90 .. +19.50` | `F.Cu` tall-component clearance | `ESP32-C3-Zero` (`4.8 mm`), `J3` (`4.5 mm`), `J1` (`3.2 mm`) |
| `+19.50 .. +21.10` | `44.0 × 81.0 × 1.6 mm` carrier PCB | `X ∈ [-22.0, +22.0]`, `Y ∈ [-48.0, +33.0]` |
| `+21.10 .. +22.60` | `1.5 mm` EVA foam + `SW1` | `SW1` plunger top at `Z = +22.685` |
| `+22.60 .. +23.60` | `GDEY027T91` 2.7" e-ink panel | `45.80 × 70.42 × 1.00 mm` centered at `(0.0, 0.0)` |
| `+23.60 .. +23.93` | `45.0 × 66.0 × 0.33 mm` tempered glass | Centered at `(0.0, +2.0)` in `TopBezel` RTV pocket |
| `+25.20 .. +26.80` | `TopBezel` roof / GNSS radome | `1.60 mm` radome over `(0.0, +45.7)` GNSS bay |

## Shell Closure, Single Button, USB-C & Barometer Vent

- **Bottom-up screw closure:** 4× `M2.0 × 25 mm` stainless screws inserted from flush bottom corner counterbores (`(±24.0, -49.2)` and `(±24.0, +54.0)`) into `Ø 1.75 mm` blind pilot holes in `TopBezel`, keeping the top face screw-free.
- **Perimeter lap joint:** `BottomTub` step lip (`1.30 mm` wall, `Z = +21.40 .. +22.60`) mating with `TopBezel` inner skirt (`1.25 mm` wall, `0.25 mm` radial clearance), sealed with a thin bead of **neutral-cure RTV silicone** or printed TPU gasket.
- **Captive rigid button + continuous silicone membrane (`ButtonCap`, IP67):** Centered on the bottom chin over `SW1` at `(0.0, -44.2)`. Rigid `ButtonCap` inserted from inside `TopBezel` (`+1.10 mm` proud at `Z = +27.90`), sealed behind by a **`Ø 9.8 mm × 0.3 mm` soft silicone sheet disc** (`Z = +22.70 .. +23.00`, Shore 30A–50A, seated in a `Ø 10.0 mm` `BtnMemCut` recess) bonded `360°` with neutral-cure RTV silicone. This provides `0.015 mm` static clearance above `SW1`'s KiCad `B.Cu` plunger (`Z = +22.685`).
- **E-ink FPC Exit Relief (`TopBezel`) & Stress-Free U-Bend:** Underside relief pocket (`23.4 × 3.8 × 1.5 mm`, `X ∈ [-7.2, +16.2]`, `Y ∈ [-38.80, -35.00]`, `Z ∈ [+22.00, +23.50]`) immediately south of `EinkPocketCut`, giving the folded 24-pin `GDEY027T91` FPC a `0.60 mm` straight glass-edge exit buffer followed by a single smooth **`R = 2.40 mm` 180° semicircle U-bend** (`17×` flex thickness) through the `23.5 × 3.4 mm` PCB slot (`Y ∈ [-39.0, -35.6]`) into `J2`.
- **Widened GNSS Coax Notch (`BottomTub`):** `X ∈ [-1.5, +13.0]`, `Y ∈ [+35.0, +41.0]`, `Z ∈ [+16.5, +22.5]` exit notch in the forehead GNSS cradle so the `Ø 1.13 mm` U.FL coaxial cable routes cleanly from `GnssActivePatch` to `J4` (`(+15.5, +28.5)`) without touching `BottomTub`, `CarrierPCB`, or `R10`.
- **USB-C cutout (`J1`):** Stepped outer plug-boot recess (`13.0 × 7.0 mm`, `2.2 mm` deep around `9.6 × 3.8 mm` inner port) on the sheltered `-Y` rear wall at `(-14.5, -53.0, Z = +17.90)` for full USB-C plug engagement, sealed with a **silicone USB-C dust/water plug** while riding.
- **Barometer vent (`DPS310`):** `Ø 1.2 mm` pressure-equalization pinhole through the bottom floor at `(+1.5, +28.0)` aligned near `DPS310` (`(+1.5, +27.5)`), `13.0 mm` clear of the `30 mm` strap tunnel and `2.5 mm` north of the battery bay, backed internally by a `Ø 9.0 × 0.3 mm` alignment recess for an adhesive **ePTFE waterproof breathable membrane patch**.

## Stem Mount (`把立固定`)

- **Concave stem saddle (`R = 19 mm`):** Molded flush across the bottom, lined with a `2 mm` stick-on EPDM or EVA anti-slip pad.
- **Elastic Velcro strap pass-through tunnel (`魔术贴弹性绑带孔`):** **`30.0 mm (W) × 3.4 mm (H)`** rounded-rectangle (`R 1.0 mm`) horizontal tunnel (`Y ∈ [-15.0, +15.0]`, `Z ∈ [-3.50, -0.10]`) cutting cleanly through `±X` above the concave arch, separated from the electronics/battery bay by a `2.5 mm` solid waterproof floor wall.

## SolidCraft & Printing Workflow

Design files in [enclosure/](../enclosure/) (`*.json`) are **SolidCraft native plain-text design files**. Export `.step` / `.stl` files into `enclosure/output/` (gitignored) with `solidcraft-cli`:

```bash
cd bike-speedometer/enclosure
solidcraft-cli run --in bottom_tub.json --out output/bottom_tub.step --out output/bottom_tub.stl
solidcraft-cli run --in top_bezel.json --out output/top_bezel.step --out output/top_bezel.stl
solidcraft-cli run --in button_cap.json --out output/button_cap.step --out output/button_cap.stl
solidcraft-cli run --in assembly.json --out output/assembly.step
```

## Strict MCAD + ECAD Collision & Clearance Verification

[verify_assembly.py](../enclosure/verify_assembly.py) exports all [model/](../model/README.md) STEPs and the real 93-body KiCad PCB STEP (`bike-speedometer/eda/output/bike-speedometer-pcb.step`, gitignored), rebuilds the enclosure parts and [assembly.json](../enclosure/assembly.json) (with portable relative links, `linked_bodies: false`, smooth `R = 2.40 mm` 180° U-bend e-ink FPC, routed `Ø 1.13 mm` GNSS coax, and mated JST `PHR-2` battery plug + 26AWG wire bundle), and runs SolidCraft exact B-rep `inspect.interference` and `inspect.clearance` across all **117 solid bodies** (`0` interferences, `0` unchecked bodies):

```bash
python bike-speedometer/enclosure/verify_assembly.py
```

| Interface Pair | Verified Minimum Clearance | Notes |
| :--- | :--- | :--- |
| `SiliconeMembrane` <-> `SW1` (`sw_smd_5x5_h1p5`) | `0.015 mm` | Clears KiCad `B.Cu` plunger (`Z = +22.685`) unpressed |
| `JstPhr2Plug` <-> `J3` (`jst_s2b_ph_sm4_tb`) | `0.050 mm` | Mated at inward-facing `+X_enc` mouth (`X = -12.07`) |
| `BatteryWireBundle` <-> `Battery104060` (`PouchCell`) | `0.300 mm` | Clears cell top (`Z = +12.90`) & `Esp32C3Zero` |
| `EinkFpcFlex` <-> `TopBezel` / `CarrierPCB` | `0.260 mm` / `0.181 mm` | Smooth `R = 2.40 mm` U-bend inside `3.4 mm` slot |
| `EinkFpcFlex` / `Stiffener` / `Contacts` <-> `J2` (`lock`) | `0.050 mm` | Aligned to `J2` ZIF mouth (`Y = -24.95`) |
| `GnssCoaxCable` <-> `J4` (`U.FL`) / `CoaxExit` | `0.055 mm` / `0.050 mm` | Clears `BottomTub`, `CarrierPCB`, and `R10` |
| `ButtonCap` <-> `TopBezel` / `SW1` | `0.200 mm` / `0.315 mm` | Radial bore clearance / vertical plunger gap |

## PCB Conformal Coating

Apply silicone or acrylic conformal coating to both sides of the assembled PCB—**strictly masking the `DPS310` top pressure port**, `J2` FPC contacts, `SW1` actuator, and `J1`/Zero USB-C interiors.
