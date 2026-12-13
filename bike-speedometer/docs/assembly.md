# Assembly Guide (English)

**Language:** English | [简体中文](assembly.zh-CN.md)

Step-by-step workbench assembly, waterproofing, and pre-ride verification guide for the `bike-speedometer` (`56.0 × 101.35 × 22.8 mm` flat-bottom portrait shell, `44.0 × 86.0 mm` L-shaped carrier PCB, `GDEY027T91` 2.7" e-ink display).

For full specifications and CAD coordinates, see [bom.md](bom.md), [hardware.md](hardware.md), and [enclosure.md](enclosure.md).

## Tools & Consumables Checklist

### Shared Stock (`parts/non-lcsc-bom.csv`)

- **Adhesives & Tapes:**
  - `B-7000` transparent gel adhesive (with precision needle tip)
  - `704` non-sag paste（膏状不流淌） neutral-cure RTV（室温硫化） silicone (white, for silicone rubber & high-temp/UV sealing)
  - `3M VHB 4905` clear closed-cell acrylic foam tape (`0.5 mm` thick, `5 mm` or `10 mm` roll)
  - Low-tack masking tape (`10–15 mm` wide, for hinge-method glass alignment & masking)
  - `Kapton` high-temp polyimide tape (`10 mm` wide)
  - `1.5 mm` single-sided adhesive black EVA foam sheet (cut to `38 × 64 mm` for `B.Cu` backing)
- **Fasteners:** `4× M2.0 × 16 mm` stainless DIN912 socket cap screws (stock item)
  - `10 × 10 cm` constant-temperature hot plate
  - `Sn42Bi58` (`138°C`) syringe solder paste + `22G`/`25G` blunt needles
  - No-clean tacky flux paste, `2.0 mm` desoldering wick（吸锡带）, `ESD-15` + `ESD-12` tweezers

### Project-Specific Parts & Bench Tools (`docs/bom.md`)

- **Shell:** White/light-grey heat-resistant 3D-printed `BottomTub`, `TopBezel`, `ButtonCap` (`SLA 9000R` / `ASA` / `PETG`)
- **Optics & Display:** `GDEY027T91` 2.7" e-ink panel (`45.80 × 70.42 × 1.00 mm`), `45.0 × 66.0 × 0.33 mm` full-transparent 3.0" camera tempered glass
- **Power & RF:** `604060` (`~1500–2200 mAh`) 1S LiPo with JST-PH 2.0 `PHR-2` plug, `18×18×4 mm` active GPS+BDS ceramic patch antenna (`7–10 cm` U.FL pigtail)
- **Waterproofing & Mount:** `Ø 9.8 × 0.3 mm` soft silicone disc (Shore 30A–50A), `Ø 5–8 mm` adhesive ePTFE（膨体聚四氟乙烯） waterproof breathable vent patch, USB-C silicone plug, 3M VHB Garmin Edge male quarter-turn adapter (`Ø 30–35 mm` or `37 × 37 mm`) + standard Garmin stem/out-front mount, silicone/acrylic conformal coating（三防漆）
- **Bench Tools:** Standard L-shaped `1.5 mm` hex Allen key, isopropyl alcohol (IPA（异丙醇）) + lint-free swabs, `18G–20G` blunt syringe (if dispensing `704`), metal ruler + sharp craft knife, bamboo toothpicks, `~0.6 mm` temporary card/paper shim（垫片） (`45 × 65 mm`)

---

## Stage 0 — Pre-Assembly Inspection & Dry-Fit

1. **Inspect 3D-printed parts:**
   - Verify `BottomTub`, `TopBezel`, and `ButtonCap` are printed in **white or light-grey heat-resistant material** (`SLA 9000R`, `ASA`, or `PETG`) to avoid summer solar overheating.
   - Check that the `Ø 1.2 mm` barometer pinhole at `(+1.5, +28.0)` in `BottomTub` is completely clear of resin/support debris.
   - If using FDM (`PETG`/`ASA`), optionally wipe a ultra-thin sealing coat of `704` or `B-7000` onto the `BottomTub` lap-joint step and `TopBezel` glass ledge to fill layer lines, then let cure before assembly.
2. **Verify tempered glass fit:** Drop the unpeeled `45.0 × 66.0 × 0.33 mm` tempered glass into `TopBezel`'s `GlassPocket` (`45.8 × 66.8 mm`) to confirm it drops in freely with `~0.4 mm` clearance per side.
3. **Test `ButtonCap` travel & inspect `TopBezel` PCB clamping posts:** Drop `ButtonCap` into `TopBezel` from the inside (`BtnThruCut` / `BtnFlangeCut` at `(+16.0, -46.5)`) and confirm it slides smoothly without binding. Note that the two cylinders (`ClampPostPR1` at `(+8.5, -51.0)` and `ClampPostPR2` at `(+20.0, -40.5)`) on the underside of `TopBezel` are **intentional screwless PCB hold-down posts** (do not trim them off; they prevent the bottom-right chin of the PCB from lifting when pressing `SW1`).
4. **Pre-thread enclosure screws dry:** Thread all `4× M2.0 × 16 mm` screws dry into `TopBezel`'s `Ø 1.75 mm` blind pilot holes（盲孔底孔） (`(±24.0, -57.0)` and `(±24.0, +36.35)`) to cut clean threads, then back them out and blow out all print dust.

> [!CAUTION]
> **Battery Reverse-Polarity Warning:** `TP4056` (`U5`) has **NO reverse-polarity protection**. Before plugging the `604060` LiPo into `J3` (`S2B-PH-SM4-TB`) at any stage, visually verify that the red (`+`) and black (`-`) wires match the bold `+` / `-` silkscreen on `F.Cu` (`J3` is rotated `90°`, mouth opening inward `+X_enc`).

---

## Stage 1 — Carrier PCB Assembly, Bench Verification & Conformal Coating

1. **Single-sided `F.Cu` hot-plate reflow:**
   - Pre-tin `U3` (`DPS310XTSA1`, `VLGA-8`), `U4` (`LSM6DS3TR-C`, `0.5 mm`-pitch `LGA-14`), and `U6` (`LM66100DCKR`, `SC-70-6`) pads thinly with an iron, level flat with `2.0 mm` desoldering wick, and apply a light coat of tacky no-clean flux. **Keep solder paste and flux strictly out of `DPS310`'s top pressure-sensing port, and never ultrasonic-clean the board.**
   - Dispense `Sn42Bi58` paste on the remaining `F.Cu` pads (`U1` `ESP32-C3-Zero` castellated（邮票孔） pads, `U2` `ATGM336H`, `U5` `TP4056` + `1.2/2.0 mm` thermal via, `J1`–`J4`, `L1`/`L2`, `Q1`/`Q2`, `D1`–`D4`, `0805` passives; leave `R21` DNP if IMU Wake-on-Motion is not needed) and reflow on the `10 × 10 cm` hot plate.
2. **Hand-solder `SW1` on `B.Cu`:** After `F.Cu` cools, hand-solder `SW1` (`TS-1187A-B-A-B`) onto `B.Cu` at `(6.00, 6.50)`. *(Optional: desolder the onboard WS2812 RGB LED on `ESP32-C3-Zero` to reduce deep-sleep draw from `~0.6–1.0 mA` to `~60 µA`.)*
3. **Bench smoke test (before coating or sealing):**
   - Flash firmware via `ESP32-C3-Zero`'s onboard USB-C port.
   - Plug USB-C into `J1` and verify `~500 mA` charging (`LED1`/`LED2`), `VSYS`/`3V3` rails, and `VBAT_ADC` (`GPIO1`).
   - Verify `DPS310` (`I2C0` `0x76`), `LSM6DS3TR-C` (`I2C0` `0x6A`), `ATGM336H` + active antenna (`UART1`, `GPIO0` load switch), `GDEY027T91` partial/full refresh (`J2`), and `SW1` (`GPIO3`) deep-sleep wakeup.
4. **Conformal coating:**
   - Mask `DPS310`'s top pressure port (tiny `Kapton` dot), `J2` ZIF mouth/contacts, `SW1` actuator, `J1`/Zero USB-C interiors, `J3`, and `J4` with `Kapton` or low-tack masking tape.
   - Brush silicone or acrylic conformal coating onto both sides of the PCB, cure fully, then remove all masking tape.

---

## Stage 2 — `TopBezel` Waterproofing (Button, Glass & E-Ink)

### 2A. Captive Button & Silicone Membrane

1. Insert `ButtonCap` from the inside of `TopBezel` (`+1.10 mm` proud on the outside).
2. Clean the `Ø 10.0 mm` `BtnMemCut` recess (`Z = +18.70 .. +19.00`) and the `Ø 9.8 × 0.3 mm` silicone disc with IPA and let dry.
3. Apply a continuous `360°` ring of **`704` non-sag paste neutral-cure RTV silicone** around the `BtnMemCut` shelf, press the silicone disc flat into the recess, and wipe off only gross excess on the top rim—keeping the center flexible.

> [!IMPORTANT]
> **Use `704` paste RTV silicone ONLY for the silicone membrane.** Do **not** substitute `B-7000` (it does not bond to silicone rubber) and do **not** use runny `705` (it will wick into the `0.20 mm` `ButtonCap` bore and lock the button).

### 2B. Bond Tempered Glass onto `GDEY027T91`

Choose either alignment method before sealing into `TopBezel`:

- **Method A — `TopBezel` Dry Alignment Jig (Recommended, Zero Rework Risk):**
  1. Place `TopBezel` face-down on a clean mat (no adhesive in `GlassPocket` yet).
  2. Cut a temporary `45 × 65 mm` card/paper shim (`~0.6 mm` thick) and lay it flat inside `GlassPocket` (`Z = +20.43`). This raises the glass adhesive face `~0.1 mm` above `EinkPocket`'s floor so the panel cannot catch on the step edge.
  3. Peel the protective liner off the `45.0 × 66.0 × 0.33 mm` tempered glass and drop it **adhesive-side up** into `GlassPocket` (`±0.4 mm` auto-centering).
  4. Wipe `GDEY027T91`'s front laminate dust-free, then lower the panel **display-side down** along `EinkPocket`'s walls (`46.2 × 70.8 mm`, `±0.2 mm` auto-centering).
  5. Lightly press around the panel perimeter to bond the glass without air bubbles, then lift out the bonded panel + glass assembly and discard the temporary shim.
- **Method B — Desk Hinge Method:**
  1. Clean `GDEY027T91` and rest the unpeeled tempered glass on top, centered (`0.4 mm` inset on left/right, stopping just above the `-Y` FPC glass ledge).
  2. Tape one long edge with two strips of **low-tack masking tape** as a book-style hinge.
  3. Flip the glass open, peel the liner, and fold it smoothly back onto the panel while squeezing out air.

### 2C. Seal Bonded Glass + Panel into `TopBezel`

Clean the `2.30–3.95 mm` wide inner sealing ledge (`Z = +20.43`) around `ViewWin` with IPA and let dry. Choose one of the two sealing methods:

- **Option 1 — `3M VHB 4905` (`0.5 mm`) + `B-7000` Corner Dots (Recommended, Cleanest):**
  1. Stick a strip of `5 mm` or `10 mm` wide `3M VHB 4905` onto a clean cutting mat with its red PE liner still on, and slice lengthwise against a metal ruler with a sharp craft knife into **`~2 mm` wide strips**.
  2. Apply four continuous `~2 mm` strips along the `Z = +20.43` sealing ledge around `ViewWin`, **butting all four corners tightly together** (butt joints（对接拼缝）) with no gaps.
  3. Peel the red liners, align the bonded panel + glass with the `-Y` FPC pointing toward `EinkFpcReliefCut`, and lower it straight into `EinkPocket`.
  4. Press **only around the outer perimeter** of the panel (never press the center of the e-ink glass).
  5. Dispense a tiny dot of **`B-7000`** at each of the four corner butt joints to guarantee a watertight seal.
- **Option 2 — `B-7000` Continuous Gel Bead:**
  1. Using `B-7000`'s metal needle tip, lay an unbroken `Ø 0.8–1.0 mm` closed bead along the **outer third** of the `Z = +20.43` ledge (`1.2–1.5 mm` away from `ViewWin`'s inner edge). Keep the bead clear of the `-Y` FPC exit zone.
  2. Lower the bonded panel + glass straight into `EinkPocket` and press **only around the perimeter**.
  3. Flip `TopBezel` over to visually confirm a continuous `360°` wet seal around the window. If any small bead squeezes into `ViewWin`, **do not wipe it wet**—let it cure **24 hours**, then peel it off cleanly in one strip using a bamboo toothpick.

---

## Stage 3 — `BottomTub` Electronics, Battery, Antenna & FPC Assembly

1. **Barometer breather membrane (`DPS310`):** Clean `EptfeRecessCut` (`Ø 9.0 × 0.3 mm` at `(+1.5, +28.0)`) with IPA and stick the adhesive **ePTFE waterproof breathable membrane patch** centered over the `Ø 1.2 mm` pinhole.
2. **Battery (`604060` `~1500–2200 mAh`):** Seat the cell in the `7.5 × 41.8 × 64.5 mm` lower bay (`Z = +2.40 .. +9.90`) with its PCM（电池保护板） facing `+Y` and leads routed cleanly toward `(-3.5, -7.5)`. Optional: place a thin insulating silicone thermal pad or EVA strip on the shaded bottom floor beneath the cell; never thermally couple the cell to sunlit top/side walls or `TP4056`.
3. **Active GNSS patch antenna (`18×18×4 mm`):** Press the antenna into the bottom-left chin cradle (`18.8 × 18.8 mm` at `(-9.5, -48.7)`, ceramic radiating face `+Z` up, coax exiting `+Y`) and guide its `Ø 1.13 mm` (`7–10 cm`) U.FL pigtail through `GnssCoaxNotchCut` (`X ∈ [-11.5, -7.5]`, `Y ∈ [-41.8, -38.6]`) along `Z = +10.50` across to `J4` (`(+15.5, +8.5)`).
4. **Connect RF & battery to PCB:**
   - Snap the U.FL coax plug onto `J4` (`(+15.5, +8.5)`).
   - **Re-verify `+`/`-` polarity**, then plug the JST `PHR-2` battery connector into `J3` (`(-16.5, -7.5)`).
5. **Apply `1.5 mm` EVA foam backing:** Stick the `38 × 64 mm × 1.5 mm` single-sided adhesive black EVA foam pad onto `B.Cu` (between PCB and e-ink glass), leaving **`SW1`** (`(6.00, 6.50)`) and the **open-left FPC slot** (`y_pcb 14.0..17.4`) completely uncovered.
6. **Connect `GDEY027T91` 24-pin FPC (`J2`):**
   - Gently guide the FPC tail down through the PCB's open-left FPC slot, forming a smooth **`R = 2.40 mm` 180° semicircle U-bend** (never crease sharply).
   - Insert the stiffened FPC tail squarely into top-contact ZIF（零插拔力排线座） `J2` (`AFC07-S24ECC-00`, gold contacts facing `-Z` away from `F.Cu`, blue stiffener facing `F.Cu`) and flip the actuator latch closed.
7. **Seat carrier PCB in `BottomTub`:** Lower the PCB onto `BottomTub`'s side ledges (`PcbLedgeL_N/S`, `PcbLedgeR`, `Sw1SupportPost`, `Z = +15.50`) and locating ribs/tabs (`PcbTabNL/NR`, `PcbTabSR`). Verify `J1` USB-C aligns cleanly with the left `-X` wall cutout at `(-28.0, -25.0)` and no wires are pinched under the PCB.

---

## Stage 4 — Top/Bottom Shell Closure & Waterproof Seam Sealing

Perform a quick dry close first to verify `TopBezel` seats completely flush on `BottomTub` with zero wire pinching, then seal:

1. **Clean lap joint（子母口搭接缝）:** Wipe `BottomTub`'s perimeter step (`Z = +17.40`) and `TopBezel`'s `1.25 mm` inner skirt with IPA and let dry.
2. **Dispense closed perimeter bead:** Using **`B-7000`** (recommended: fine needle tip, heat-softenable rework) or **`704` paste neutral-cure RTV silicone** (`18G–20G` blunt needle), lay a continuous, unbroken `Ø 0.8–1.0 mm` bead strictly along the `BottomTub` horizontal inner step (`1.50 mm` wide at `Z = +17.40`) and the inner corner of the `1.30 mm` outer lip.
   - Keep the sealant **completely clear** of the four corner screw bosses/holes (`(±24.0, -57.0)`, `(±24.0, +36.35)`) and the `J1` USB-C port.
3. **Mate & cross-tighten screws:**
   - Let `B-7000` tack for `1–2 min` (mate immediately if using `704`).
   - Align `TopBezel` straight over `BottomTub` (confirming `TopBezel`'s two bottom-right chin clamping posts `ClampPostPR1`/`ClampPostPR2` clear wires) and press straight down until flush.
   - Insert the `4× M2.0 × 16 mm` screws through the deepened bottom corner counterbores（沉头孔） (`Z = +5.60 mm`, using a standard L-shaped `1.5 mm` hex key; optionally adding a tiny dab of `B-7000`/`704` under each screw head for shaft sealing) and tighten in a **diagonal cross pattern (`BL → TR → BR → TL`) in two passes** until snug—do **not** over-torque and strip the blind resin/PETG pilot holes.
4. **Cure & clean exterior seam:** Do **not** wipe wet squeeze-out. Let cure **24 hours** at room temperature, then peel any cured exterior bead cleanly with a bamboo toothpick.
5. **Future rework / opening:** Remove all 4 screws. For `B-7000`, warm **only the perimeter seam** gently (`~60–70°C`, keeping heat away from the LiPo and `GDEY027T91`'s `50°C` limit) and pry evenly around the joint; for `704`, slice carefully around the seam with a thin craft blade. Clean all cured residue with IPA before re-sealing.

---

## Stage 5 — Garmin Quick-Release Mounting & Final Pre-Ride Checklist

1. **Bond Garmin male adapter:** Clean the flat `Z = 0.00` bottom of `BottomTub` with IPA and let dry. Peel the 3M VHB backing off the Garmin Edge male quarter-turn adapter and center it at **`(0.0, -9.5)`**—**strictly keeping the `Ø 1.2 mm` barometer vent pinhole at `(+1.5, +28.0)` and the 4 corner screw counterbores uncovered**. Press firmly for `30 s` and let the VHB bond cure for **24 hours** before riding.
2. **Test quarter-turn lock:** Twist onto your standard Garmin stem/out-front mount (`90°` quarter-turn) to verify a crisp, rattle-free lock (optionally attach a safety tether on rough trails).
3. **Seal USB-C port:** Insert the **silicone USB-C dust/water plug** firmly into the `J1` stepped boot recess before every ride.

### Pre-Ride Verification Checklist

- [ ] Battery polarity verified against `J3` `+`/`-` silkscreen before connection.
- [ ] `GDEY027T91` displays sharp partial and full refresh with no bubbles or dust under tempered glass.
- [ ] Single button (`ButtonCap`) clicks cleanly (`SW1` tactile feel) and triggers short press, double-press, and 2 s hold.
- [ ] GNSS acquires fix outdoors (`GPS...` clears) and `DPS310` pressure/altitude responds normally.
- [ ] `Ø 1.2 mm` barometer pinhole is covered internally by ePTFE membrane and unobstructed externally by the Garmin adapter.
- [ ] Glass bezel, `ButtonCap` silicone membrane (`704`), `TopBezel`/`BottomTub` lap joint, and 3M VHB Garmin adapter cured for 24 h with zero gaps.
- [ ] All `4× M2.0 × 16 mm` screws snugged evenly; USB-C silicone plug seated.
- [ ] Garmin quarter-turn mount locks solidly onto the handlebar/stem mount with zero play.
