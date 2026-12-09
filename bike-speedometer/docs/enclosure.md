# Waterproofing & Enclosure Design (SolidCraft + JLCPCB 3D Printing)

Target: **Portrait Garmin quarter-turn quick-release (`佳明快拆`), rain/splash/wash protection (IP65–IP67 DIY)** using light-colored heat-resistant 3D-printed parts and inexpensive off-the-shelf sealing materials.

> **Status:** **Phase C complete** — rebuilt in [enclosure/](../enclosure/) (`56.0 × 111.0 × 22.8 mm` flat-bottom main housing, `~27–28 mm` with off-the-shelf Garmin 3M VHB male adapter attached; `closed: true`, `open_bodies_skipped: 0`, `print_faces` `all_set: true`, verified with 117-body B-rep（边界表示实体几何） collision checking + multi-view & cross-section renders) around the `44.0 × 81.0 mm` PCB and [../model/](../model/README.md) reference assemblies.

## Summer Thermal & Print Material Requirements (Mandatory)

- **Print Color & Material:** Must be printed in **white or light-grey heat-resistant material** to minimize solar heat absorption during summer outdoor rides (black shells run +10–15°C hotter in direct sun, threatening `GDEY027T91`'s `50°C` operating limit and LiPo safety):
  - **Recommended JLCPCB SLS (Best outdoor toughness & heat resistance):** **White Nylon `PA12`** (`~90–100°C` HDT, impact-tough, resists cracking around M2 pilot holes, prints outer fillets cleanly without supports; seal seams carefully / optional clear coat).
  - **Recommended JLCPCB SLA (Lowest cost & smoothest surface):** **`9000R` / `9000HE` White** or **`LEDO 6060` White** resin (dense & waterproof, `~56–60°C` HDT — spray a thin anti-UV clear coat for prolonged outdoor sun, and quarter-turn detach when parking in summer sun).
  - **Recommended FDM:** **White or light-grey `ASA` / `PETG`** (`ASA` offers top UV resistance and `~100°C` HDT; never use PLA, which softens near `55°C`, and avoid black nylon/resin; note outer bottom fillets print cleanest on SLA/SLS).
- **CAD Appearance Convention:** All SolidCraft enclosure bodies in Phase C use white/light-grey colors: `BottomTub` (`#e5e7eb`), `TopBezel` (`#f4f5f7`), and `ButtonCap` (`#d1d5db`).

## Phase C Frozen 2.7" Envelope & Z-Stackup (`56.0 × 111.0 × 22.8 mm`)

- **Outer Envelope:** **`56.0 mm (W) × 111.0 mm (L) × 22.8 mm (H)`** (`X ∈ [-28.0, +28.0]`, `Y ∈ [-53.0, +58.0]`, `Z ∈ [0.00, +22.80]`, `R 5.0 mm` corners, `2.8 mm` walls; flat `Z = 0.00` bottom prints with zero supports and accepts an off-the-shelf 3M VHB Garmin quarter-turn male adapter, `~27–28 mm` total mounted height). The `+3.0 mm` south chin extension provides room for a stress-free `R = 2.40 mm` 180° U-bend on the e-ink FPC. All exposed exterior edges use smooth ergonomic fillets (`R 1.5 mm` top outer rim, `R 1.0 mm` bottom outer rim), while cutouts use crisp 45° chamfers (`1.2 mm` viewing window opening, `0.5 mm` button bore and USB-C recess rim; the `Z = +18.60` mating seam stays flush for waterproofing).
- **Front Lens (Off-the-Shelf Tempered Glass):** `45.0 × 66.0 × 0.33 mm` (`R 1.5 mm` corners, centered at `(0.0, +2.0)`) 3.0" 3:2 full-transparent camera tempered glass bonded directly onto `GDEY027T91`'s `FrontLaminate` (`45.80 × 66.42 mm`, stopping cleanly above the bottom FPC glass ledge). `TopBezel` provides a **`40.4 × 59.6 mm`** (`R 1.5 mm`) viewing window centered on `ActiveArea` (`(0.0, +2.75)`) and a `45.8 × 66.8 mm` pocket (`0.50 mm` inner perimeter clearance) sealed with **`3M VHB 4905`** (`0.5 mm` clear closed-cell waterproof tape, trimmed lengthwise from a `5 mm`/`10 mm` roll to `~2 mm` strips and corner-sealed with **`B-7000`**) or a continuous bead of **`B-7000` transparent gel adhesive** (prefer `B-7000` over runny `705`; use `TopBezel` with a temporary `~0.6 mm` shim（垫片） as a dry alignment jig or low-tack masking tape hinge method when bonding the glass to the panel). *(Verify exact dimensions of the received tempered glass before final print.)*
- **Top Forehead GNSS Bay:** Dedicated upper cradle (`19.0 × 19.0 mm` pocket centered at `(0.0, +45.7)` with a `6.5 mm` coax exit notch toward `J4` at `(+15.5, +28.5)`) housing the **`18×18×4 mm` active GPS+BDS ceramic patch antenna** (`6.3 mm` total height, `Z = +14.70 .. +21.00`) directly beneath a **`1.60 mm` thin white RF-transparent radome（天线罩）** (`Z = +21.20 .. +22.80`), kept completely clear of the e-ink glass and battery.
- **Screwless PCB Retention & Foam Backing:** `BottomTub` side support ledges (`Z = +15.50`), lateral/end locating ribs (`Z = +15.40 .. +17.00`, `PcbTabNL` fused to the `-X` wall and `PcbTabNR` fused to the GNSS cradle), and two `TopBezel` bottom-chin clamping posts (`(±15.0, -46.0)`, `Z = +17.15`) hold the **`44.0 × 81.0 mm`** carrier PCB without `M2` PCB screws. Place a **`1.5 mm` single-sided adhesive black EVA foam pad** (`40 × 66 mm`, `Z = +17.10 .. +18.60`) between `B.Cu` and the e-ink glass backing for shock absorption and electrical insulation (avoid EPE pearl foam（珍珠棉）, which permanently compresses in summer heat).
  - **Note on the two symmetric `Ø 3.2 mm` cylinders above USB-C (`ClampPostPL`/`ClampPostPR`):** The two small `Ø 3.2 mm` downward posts on the underside of `TopBezel` at `(±15.0, -46.0)` (one directly above `J1` USB-C and one symmetric on the right) are **intentional screwless PCB hold-down posts**, not stray artifacts. Because the carrier PCB uses no mounting screws, these posts press lightly onto `B.Cu` (`0.05 mm` nominal clearance) when closed so plugging/unplugging USB-C or pressing `SW1` cannot lift or flex the south edge of the PCB.
- **Battery Bay:** **`7.5 × 41.8 × 64.5 mm`** cavity (`X ∈ [-20.9, +20.9]`, `Y ∈ [-39.0, +25.5]`, `Z = +2.40 .. +9.90`) beneath the PCB for the **`604060` (`~1500–2200 mAh`)** LiPo cell (`40 × 60 × 6 mm` + `3 mm` PCM（电池保护板） + foam/silicone thermal pad buffer). An electrically insulating silicone thermal pad (`导热硅胶垫`) may optionally be used as the soft cushion between the `604060` bottom face and the shaded bottom floor (keep `TP4056` thermally isolated from the battery and never couple the battery to sunlit top/side walls).

| Z Range (`mm`) | Layer / Component | Notes |
| :--- | :--- | :--- |
| `0.00 .. +2.40` | `2.40 mm` flat bottom floor | Solid waterproof floor; bonds 3M VHB Garmin male adapter at `(0.0, -4.0)` |
| `+2.40 .. +9.90` | `604060` LiPo battery bay | `7.5 × 41.8 × 64.5 mm` cavity |
| `+9.90 .. +15.50` | `F.Cu` tall-component clearance | `ESP32-C3-Zero` (`4.8 mm`), `J3` (`4.5 mm`), `J1` (`3.2 mm`) |
| `+15.50 .. +17.10` | `44.0 × 81.0 × 1.6 mm` carrier PCB | `X ∈ [-22.0, +22.0]`, `Y ∈ [-48.0, +33.0]` |
| `+17.10 .. +18.60` | `1.5 mm` EVA foam + `SW1` | `SW1` plunger top at `Z = +18.685` |
| `+18.60 .. +19.60` | `GDEY027T91` 2.7" e-ink panel | `45.80 × 70.42 × 1.00 mm` centered at `(0.0, 0.0)` |
| `+19.60 .. +19.93` | `45.0 × 66.0 × 0.33 mm` tempered glass | Centered at `(0.0, +2.0)` in `TopBezel` `0.50 mm` `3M 4905` / `B-7000` seal pocket |
| `+21.20 .. +22.80` | `TopBezel` roof / GNSS radome | `1.60 mm` radome over `(0.0, +45.7)` GNSS bay |

## Shell Closure, Single Button, USB-C & Barometer Vent

- **Bottom-up screw closure:** 4× stock **`M2.0 × 16 mm`** stainless DIN912 screws (`parts/non-lcsc-bom.csv`) inserted from deepened bottom corner counterbores（沉头孔） (`(±24.0, -49.2)` and `(±24.0, +54.0)`, seat at `Z = +5.60 mm` inside `R = 3.20 mm` lower bosses, reachable with a standard L-shaped `1.5 mm` hex Allen key) into `Ø 1.75 mm` blind pilot holes（盲孔底孔） in `TopBezel` (`3.00 mm` thread engagement), keeping the top face screw-free.
- **Perimeter lap joint（子母口搭接缝）:** `BottomTub` step lip (`1.30 mm` outer wall, `Z = +17.40 .. +18.60`, with a `1.50 mm` horizontal inner step at `Z = +17.40`) mating with `TopBezel` inner skirt (`1.25 mm` wall, `0.25 mm` radial clearance), sealed with **`B-7000`** or **`704` paste neutral-cure RTV silicone** (see exact procedure below).
- **Captive rigid button（内嵌防脱按键帽） + continuous silicone membrane (`ButtonCap`, IP67):** Centered on the bottom chin over `SW1` at `(0.0, -44.2)`. Rigid `ButtonCap` inserted from inside `TopBezel` (`+1.10 mm` proud at `Z = +23.90`), sealed behind by a **`Ø 9.8 mm × 0.3 mm` soft silicone sheet disc** (`Z = +18.70 .. +19.00`, Shore 30A–50A（邵氏硬度）, seated in a `Ø 10.0 mm` `BtnMemCut` recess) bonded `360°` with **`704` non-sag paste neutral-cure RTV silicone** (do not substitute `B-7000`, which does not bond silicone rubber). This provides `0.015 mm` static clearance above `SW1`'s KiCad `B.Cu` plunger（开关按柱） (`Z = +18.685`).
- **E-ink FPC Exit Relief (`TopBezel`) & Stress-Free U-Bend:** Underside relief pocket (`23.4 × 3.8 × 1.5 mm`, `X ∈ [-7.2, +16.2]`, `Y ∈ [-38.80, -35.00]`, `Z ∈ [+18.00, +19.50]`) immediately south of `EinkPocketCut`, giving the folded 24-pin `GDEY027T91` FPC a `0.60 mm` straight glass-edge exit buffer followed by a single smooth **`R = 2.40 mm` 180° semicircle U-bend** (`17×` flex thickness) through the `23.5 × 3.4 mm` PCB slot (`Y ∈ [-39.0, -35.6]`) into `J2`.
- **Widened GNSS Coax Notch (`BottomTub`):** `X ∈ [-1.5, +13.0]`, `Y ∈ [+35.0, +41.0]`, `Z ∈ [+12.5, +18.5]` exit notch in the forehead GNSS cradle so the `Ø 1.13 mm` U.FL coaxial cable routes cleanly from `GnssActivePatch` to `J4` (`(+15.5, +28.5)`) without touching `BottomTub`, `CarrierPCB`, or `R10`.
- **USB-C cutout (`J1`):** Stepped outer plug-boot recess (`13.0 × 7.0 mm`, `2.2 mm` deep around `9.6 × 3.8 mm` inner port) on the sheltered `-Y` rear wall at `(-14.5, -53.0, Z = +13.90)` for full USB-C plug engagement, sealed with a **silicone USB-C dust/water plug** while riding.
- **Barometer vent (`DPS310`):** `Ø 1.2 mm` pressure-equalization pinhole through the `2.40 mm` flat bottom floor at `(+1.5, +28.0)` aligned near `DPS310` (`(+1.5, +27.5)`), `≥ 13.5 mm` clear of a centered Garmin adapter at `(0.0, -4.0)` and `2.5 mm` north of the battery bay, backed internally by a `Ø 9.0 × 0.3 mm` alignment recess for an adhesive **ePTFE（膨体聚四氟乙烯）waterproof breathable membrane（防水透气膜） patch**. Keep the exterior Garmin adapter strictly clear of the `(+1.5, +28.0)` pinhole.

### `TopBezel` / `BottomTub` Seam Sealing Procedure

For full step-by-step build instructions, see [Assembly Guide (English)](assembly.md) or [装配指南 (中文)](assembly.zh-CN.md).

- **Sealing Geometry:** `BottomTub` provides a `1.30 mm` outer lip (`Z = +17.40 .. +18.60`) and a `1.50 mm` wide horizontal inner step at `Z = +17.40` that mates with the `1.25 mm` `TopBezel` inner skirt (`0.25 mm` radial clearance).
- **Sealant Choice:**
  - **`B-7000` transparent gel adhesive (Recommended):** Built-in fine metal needle tip, non-sagging, invisible on white/light-grey shells, and heat-softenable (`~60–70°C`) for future rework.
  - **`704` non-sag paste neutral-cure RTV silicone:** Maximum outdoor UV/thermal durability; dispense using a syringe with an `18G–20G` blunt needle.
- **Step-by-Step Procedure:**
  1. **Dry-fit, bench-test, and pre-thread:** Confirm all internal electronics work, wires are clear, and the dry shell closes flush. Pre-thread the `4× M2.0 × 16 mm` screws dry into `TopBezel`'s `Ø 1.75 mm` blind pilot holes to cut threads and blow out print dust.
  2. **Clean:** Wipe both mating lap-joint surfaces with IPA（异丙醇） and let dry completely.
  3. **Dispense closed bead:** Lay a continuous, unbroken `Ø 0.8–1.0 mm` bead strictly along the `BottomTub` horizontal inner step (`Z = +17.40`) and the inner corner of the `1.30 mm` lip. Keep the bead completely clear of the four corner screw bosses/holes (`(±24.0, -49.2)`, `(±24.0, +54.0)`) and the `J1` USB-C port.
  4. **Mate and cross-tighten:** Allow `B-7000` to tack for `1–2 min` (mate immediately for `704`), press `TopBezel` straight down until flush, and tighten the 4 screws in a diagonal cross pattern (`BL → TR → BR → TL`) in two passes until snug without stripping the blind resin/PETG holes (optional tiny dab under each screw head for extra shaft sealing).
  5. **Cure and trim:** Do **not** wipe wet squeeze-out. Cure **24 hours** at room temperature, then peel any cured exterior bead cleanly with a bamboo toothpick.
  6. **Rework / opening:** Remove all 4 screws; for `B-7000`, gently warm only the perimeter seam (`~60–70°C`, keeping heat away from the LiPo and `GDEY027T91` `50°C` limit) and pry slowly; for `704`, slice carefully around the seam with a thin blade. Clean all cured residue with IPA before re-sealing.

## Garmin Quarter-Turn Quick-Release Mount（佳明四分之一圈快拆底座）

- **Flat bottom interface (`Z = 0.00`):** Accepts any off-the-shelf injection-molded **3M VHB Garmin Edge male quarter-turn adapter** (`Ø 30–35 mm` round or `37 × 37 mm` square, nylon/PC).
- **Recommended bonding center:** Center the adapter at **`(0.0, -4.0)`** (aligned with the battery + display center of mass), keeping **`≥ 13.5 mm`** clear of the `(+1.5, +28.0)` barometer vent pinhole and **`> 24 mm`** clear of all four corner screw counterbores.
- **Handlebar / stem mount:** Pairs with any standard Garmin quarter-turn stem or out-front mount (`把立/延伸码表架`) for quick quarter-turn removal for anti-theft and indoor charging.
- **Bonding prep:** Clean the `Z = 0.00` flat bottom thoroughly with IPA, press firmly for `30 s`, and cure **24 hours** before riding; optionally loop a safety tether around the stem/bars on rough terrain.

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
| `SiliconeMembrane` <-> `SW1` (`sw_smd_5x5_h1p5`) | `0.015 mm` | Clears KiCad `B.Cu` plunger (`Z = +18.685`) unpressed |
| `JstPhr2Plug` <-> `J3` (`jst_s2b_ph_sm4_tb`) | `0.050 mm` | Mated at inward-facing `+X_enc` mouth (`X = -12.07`) |
| `BatteryWireBundle` <-> `Battery604060` (`PouchCell`) | `0.300 mm` | Clears cell top (`Z = +8.90`) & `Esp32C3Zero` |
| `EinkFpcFlex` <-> `TopBezel` / `CarrierPCB` | `0.260 mm` / `0.181 mm` | Smooth `R = 2.40 mm` U-bend inside `3.4 mm` slot |
| `EinkFpcFlex` / `Stiffener` / `Contacts` <-> `J2` (`lock`) | `0.050 mm` | Aligned to `J2` ZIF mouth (`Y = -24.95`) |
| `GnssCoaxCable` <-> `J4` (`U.FL`) / `CoaxExit` | `0.055 mm` / `0.050 mm` | Clears `BottomTub`, `CarrierPCB`, and `R10` |
| `ButtonCap` <-> `TopBezel` / `SW1` | `0.200 mm` / `0.315 mm` | Radial bore clearance / vertical plunger gap |

## PCB Conformal Coating

Apply silicone or acrylic conformal coating（三防漆） to both sides of the assembled PCB—**strictly masking the `DPS310` top pressure port**, `J2` FPC contacts, `SW1` actuator, and `J1`/Zero USB-C interiors.
