# SolidCraft Component Models

Shared parametric SolidCraft native plain-text (`.json`) 3D reference models for off-board hardware components. Generated binary exports (`.step`, `.stl`, `.png`, `.sc`) belong in `output/` (gitignored).

## Models

| File | Component | Key Dimensions | Coordinate Convention & Notes |
| :--- | :--- | :--- | :--- |
| [gdey027t91.json](gdey027t91.json) | Dalian Good Display `GDEY027T91` (2.7" E-Ink, `264×176`, `SSD1680`) | `45.80 × 70.42 × 1.04 mm` panel (`45.80 × 94.42 mm` overall with FPC) | Origin at panel center on rear glass face (`Z = 0` back, `+Z` display face). Exact 1:1 from DXF: `GlassSubstrate` (`45.800 × 70.420 × 0.500`), `FplLayer` (`39.792 × 62.796 × 0.220` w/ `R 1.0` bottom-left notch), `PsLayer` (`43.092 × 66.096 × 0.320` w/ `R 2.0` bottom-left notch), tapered perimeter moisture-seal `EdgeSealGel` (sloping from `PS` edge down to `TFT` outer edge, covering `CogIc`), `ActiveArea` (`38.192 × 57.288`, `+2.750 mm` Y offset), `CogIc` (`9.541 × 0.981 × 0.300`), and 24-pin `0.5 mm` dog-leg FPC (`24.00 × 12.50 mm`, `0.14 mm` flex / `0.16 mm` stiffener（排线补强片）, `CONTACT SIDE = +Z`, `Pin 1` on `-X`). |
| [lipo_104060.json](lipo_104060.json) | `104060` 3.7 V `3000 mAh` LiPo soft-pack cell with PCM（电池保护板） | `40.0 × 60.0 × 10.0 mm` cell (`40.0 × 69.0 × 10.0 mm` incl. PCM + leads) | Origin at cell footprint center on bottom face (`Z = 0` bottom, `Z = +10.0 mm` top). `34.0 × 3.0 × 3.0 mm` PCM strip + red/black lead stubs exit `+Y`. |
| [lipo_604060.json](lipo_604060.json) | `604060` 3.7 V `~1500–2200 mAh` LiPo soft-pack cell with PCM（电池保护板） | `40.0 × 60.0 × 6.0 mm` cell (`40.0 × 69.0 × 6.0 mm` incl. PCM + leads) | Origin at cell footprint center on bottom face (`Z = 0` bottom, `Z = +6.0 mm` top). `34.0 × 3.0 × 3.0 mm` PCM strip + red/black lead stubs exit `+Y`. |
| [esp32_c3_zero.json](esp32_c3_zero.json) | Waveshare `ESP32-C3-Zero` (castellated（邮票孔） SMD) | `18.0 × 23.5 × 4.8 mm` (`18.0 × 24.5 mm` incl. USB-C overhang) | Origin at PCB center on bottom face (`Z = 0` rests on carrier PCB). USB-C at `+Y` (`1.0 mm` overhang), 2.4 GHz ceramic antenna at `-Y`. |
| [gnss_active_18x18.json](gnss_active_18x18.json) | Active GPS+BDS ceramic patch antenna (`18×18×4 mm`) | `18.0 × 18.0 × 6.3 mm` (`18.0 × 19.5 mm` incl. `1.5 mm` strain-relief exit) | Origin at shield-can bottom center (`Z = 0` mounts on shelf, `+Z` skyward radiating face). Includes `1.5 mm` shield can, `0.8 mm` LNA（低噪声放大器） PCB, `4.0 mm` ceramic patch, and `-Y` coax stub. |
| [tempered_glass_45x66.json](tempered_glass_45x66.json) | 3.0" 3:2 full-transparent camera tempered glass protector | `45.0 × 66.0 × 0.33 mm` (`R 1.5 mm` corners) | Origin at center on rear OCA（光学透明胶） face (`Z = 0` bonds directly onto `GDEY027T91` front laminate, `Z = +0.33 mm` top). |
| [tempered_glass_45x67.json](tempered_glass_45x67.json) | 3.0" 3:2 full-transparent camera tempered glass protector (`67 mm`) | `45.0 × 67.0 × 0.33 mm` (`R 1.5 mm` corners) | Origin at center on rear face (`Z = 0` faces panel, `Z = +0.33 mm` top). Used in `hygrothermograph-calendar` v7.0 with `T-9000` and dual-step locating ledges. |
| [atgm336h_5n31.json](atgm336h_5n31.json) | Zhongke Micro `ATGM336H-5N31` GPS+BDS receiver module | `10.10 × 9.70 × 2.40 mm` | Origin at PCB bottom center (`Z = 0` rests on carrier PCB). `0.60 mm` substrate + `1.80 mm` EMI shield can. |
| [jst_s2b_ph_sm4_tb.json](jst_s2b_ph_sm4_tb.json) | JST `S2B-PH-SM4-TB` right-angle 2-pin SMD battery header | `7.90 × 7.60 × 4.50 mm` | Origin at PCB pad plane (`Z = 0`, zero protrusion below `Z = 0`). Mating mouth opens `+Y`, rear leads at `-Y`. |
| [sw_smd_5x5_h1p5.json](sw_smd_5x5_h1p5.json) | `5.1 × 5.1 × 1.5 mm` low-profile 4-pin SMD tactile switch | `5.10 × 5.10 × 1.50 mm` (`6.90 mm` across leads) | Origin at PCB pad plane (`Z = 0`). `1.10 mm` body + `Ø 2.60 × 0.40 mm` plunger（开关按柱） (`Z = +1.50 mm`). |

## Export

```bash
solidcraft-cli run --in gdey027t91.json --out output/gdey027t91.step
solidcraft-cli run --in lipo_104060.json --out output/lipo_104060.step
solidcraft-cli run --in lipo_604060.json --out output/lipo_604060.step
solidcraft-cli run --in esp32_c3_zero.json --out output/esp32_c3_zero.step
solidcraft-cli run --in gnss_active_18x18.json --out output/gnss_active_18x18.step
solidcraft-cli run --in tempered_glass_45x66.json --out output/tempered_glass_45x66.step
solidcraft-cli run --in tempered_glass_45x67.json --out output/tempered_glass_45x67.step
solidcraft-cli run --in atgm336h_5n31.json --out output/atgm336h_5n31.step
solidcraft-cli run --in jst_s2b_ph_sm4_tb.json --out output/jst_s2b_ph_sm4_tb.step
solidcraft-cli run --in sw_smd_5x5_h1p5.json --out output/sw_smd_5x5_h1p5.step
```
