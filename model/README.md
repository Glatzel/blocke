# SolidCraft Component Models

Shared parametric SolidCraft native plain-text (`.json`) 3D reference models for off-board hardware components. Generated binary exports (`.step`, `.stl`, `.png`, `.sc`) belong in `output/` (gitignored).

## Models

| File | Component | Key Dimensions | Coordinate Convention & Notes |
| :--- | :--- | :--- | :--- |
| [gdey027t91.json](gdey027t91.json) | Dalian Good Display `GDEY027T91` (2.7" E-Ink, `264×176`, `SSD1680`) | `45.80 × 70.42 × 1.00 mm` panel (`45.80 × 94.42 mm` overall with FPC) | Origin at panel center on rear glass face (`Z = 0` back, `+Z` display face). Active area `38.19 × 57.29 mm` (`L 3.80 / R 3.81 / T 3.82 / B 9.31 mm`); 24-pin `0.5 mm` FPC (`24.00 × 12.50 mm`, `+9.11 mm` right offset, `0.14 mm` flex / `0.30 mm` at `5.00 mm` stiffener); `CONTACT SIDE = +Z`, `Pin 1` on left (`X = +3.36 mm`). |
| [lipo_104060.json](lipo_104060.json) | `104060` 3.7 V `3000 mAh` LiPo soft-pack cell with PCM | `40.0 × 60.0 × 10.0 mm` cell (`40.0 × 69.0 × 10.0 mm` incl. PCM + leads) | Origin at cell footprint center on bottom face (`Z = 0` bottom, `Z = +10.0 mm` top). `34.0 × 3.0 × 3.0 mm` PCM strip + red/black lead stubs exit `+Y`. |
| [esp32_c3_zero.json](esp32_c3_zero.json) | Waveshare `ESP32-C3-Zero` (castellated SMD) | `18.0 × 23.5 × 4.8 mm` (`18.0 × 24.5 mm` incl. USB-C overhang) | Origin at PCB center on bottom face (`Z = 0` rests on carrier PCB). USB-C at `+Y` (`1.0 mm` overhang), 2.4 GHz ceramic antenna at `-Y`. |
| [gnss_active_18x18.json](gnss_active_18x18.json) | Active GPS+BDS ceramic patch antenna (`18×18×4 mm`) | `18.0 × 18.0 × 6.3 mm` (`18.0 × 23.0 mm` incl. coax exit) | Origin at shield-can bottom center (`Z = 0` mounts on shelf, `+Z` skyward radiating face). Includes `1.5 mm` shield can, `0.8 mm` LNA PCB, `4.0 mm` ceramic patch, and `-Y` coax stub. |
| [tempered_glass_45x66.json](tempered_glass_45x66.json) | 3.0" 3:2 full-transparent camera tempered glass protector | `45.0 × 66.0 × 0.33 mm` (`R 1.5 mm` corners) | Origin at center on rear OCA face (`Z = 0` bonds directly onto `GDEY027T91` front laminate, `Z = +0.33 mm` top). |

## Export

```bash
solidcraft-cli run --in gdey027t91.json --out output/gdey027t91.step
solidcraft-cli run --in lipo_104060.json --out output/lipo_104060.step
solidcraft-cli run --in esp32_c3_zero.json --out output/esp32_c3_zero.step
solidcraft-cli run --in gnss_active_18x18.json --out output/gnss_active_18x18.step
solidcraft-cli run --in tempered_glass_45x66.json --out output/tempered_glass_45x66.step
```
