"""Deterministic 1-bit pixel UI generator for GDEY027T91 (264x176 B&W e-ink).

Uses pinned Fusion Pixel 12px + GNU Unifont 16px BDF bitmap fonts, continuous
upright rounded-square digits, and a pure-Python ISO/IEC 18004 V3-M QR encoder.

Usage:
    python hygrothermograph-calendar/ui/scripts/fetch_fonts.py
    python hygrothermograph-calendar/ui/scripts/generate_ui.py [--export-frames DIR]
"""

from __future__ import annotations

import argparse
import math
import re
from dataclasses import dataclass
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
UI_DIR = SCRIPT_DIR.parent
FONTS_DIR = UI_DIR / "fonts"

BDF_12 = FONTS_DIR / "fusion12" / "fusion-pixel-12px-proportional-zh_hans.bdf"
BDF_16 = FONTS_DIR / "unifont" / "unifont-16.bdf"


# --- ISO/IEC 18004 QR Code Generator (Version 3-M, 29x29, Byte mode, UTF-8) ---
def generate_qr_matrix(payload: str) -> list[list[int]]:
    size = 29
    data_cw = 44
    ec_cw = 26

    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]

    def gf_mul(a: int, b: int) -> int:
        return 0 if (a == 0 or b == 0) else exp[log[a] + log[b]]

    def rs_encode(data: bytearray, ec_len: int) -> bytearray:
        gen = [1]
        for i in range(ec_len):
            nxt = [0] * (len(gen) + 1)
            for j, g in enumerate(gen):
                nxt[j] ^= g
                nxt[j + 1] ^= gf_mul(g, exp[i])
            gen = nxt
        res = bytearray(len(data) + ec_len)
        res[: len(data)] = data
        for i in range(len(data)):
            coef = res[i]
            if coef:
                for j, g in enumerate(gen):
                    res[i + j] ^= gf_mul(g, coef)
        return res[len(data) :]

    raw = payload.encode("utf-8")
    if len(raw) > data_cw - 2:
        raise ValueError(f"QR payload too long for V3-M: {len(raw)}")

    bits: list[int] = []

    def push(val: int, n: int) -> None:
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    push(0b0100, 4)
    push(len(raw), 8)
    for b in raw:
        push(b, 8)
    push(0, min(4, data_cw * 8 - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)

    data = bytearray(data_cw)
    idx = 0
    for i in range(0, len(bits), 8):
        byte = 0
        for j in range(8):
            byte = (byte << 1) | bits[i + j]
        data[idx] = byte
        idx += 1
    pads = (0xEC, 0x11)
    p = 0
    while idx < data_cw:
        data[idx] = pads[p & 1]
        idx += 1
        p += 1

    full = data + rs_encode(data, ec_cw)

    def mask_fn(mask: int, r: int, c: int) -> bool:
        if mask == 0:
            return (r + c) % 2 == 0
        if mask == 1:
            return r % 2 == 0
        if mask == 2:
            return c % 3 == 0
        if mask == 3:
            return (r + c) % 3 == 0
        if mask == 4:
            return (r // 2 + c // 3) % 2 == 0
        if mask == 5:
            return ((r * c) % 2) + ((r * c) % 3) == 0
        if mask == 6:
            return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
        return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0

    def format_bits(ec_bits: int, mask: int) -> int:
        d = (ec_bits << 3) | mask
        rem = d << 10
        for i in range(14, 9, -1):
            if (rem >> i) & 1:
                rem ^= 0b10100110111 << (i - 10)
        return ((d << 10) | rem) ^ 0b101010000010010

    def build(mask: int) -> list[list[int]]:
        m = [[-1] * size for _ in range(size)]
        res = [[0] * size for _ in range(size)]

        def set_px(r: int, c: int, v: int) -> None:
            if 0 <= r < size and 0 <= c < size:
                m[r][c] = 1 if v else 0
                res[r][c] = 1

        def finder(r0: int, c0: int) -> None:
            for dr in range(-1, 8):
                for dc in range(-1, 8):
                    r, c = r0 + dr, c0 + dc
                    if not (0 <= r < size and 0 <= c < size):
                        continue
                    if dr in (-1, 7) or dc in (-1, 7):
                        set_px(r, c, 0)
                    else:
                        dark = (
                            dr in (0, 6)
                            or dc in (0, 6)
                            or (2 <= dr <= 4 and 2 <= dc <= 4)
                        )
                        set_px(r, c, 1 if dark else 0)

        finder(0, 0)
        finder(0, size - 7)
        finder(size - 7, 0)

        for dr in range(-2, 3):
            for dc in range(-2, 3):
                dist = max(abs(dr), abs(dc))
                set_px(22 + dr, 22 + dc, 1 if dist in (0, 2) else 0)

        for i in range(8, size - 8):
            set_px(6, i, 1 if i % 2 == 0 else 0)
            set_px(i, 6, 1 if i % 2 == 0 else 0)
        set_px(size - 8, 8, 1)

        for i in range(9):
            res[8][i] = 1
            res[i][8] = 1
        for i in range(8):
            res[8][size - 1 - i] = 1
            res[size - 1 - i][8] = 1

        cw_bits: list[int] = []
        for cw in full:
            for i in range(7, -1, -1):
                cw_bits.append((cw >> i) & 1)
        cw_bits.extend([0] * 7)

        bi = 0
        upward = True
        col = size - 1
        while col > 0:
            if col == 6:
                col -= 1
            for i in range(size):
                r = (size - 1 - i) if upward else i
                for dc in range(2):
                    c = col - dc
                    if not res[r][c]:
                        bit = cw_bits[bi] if bi < len(cw_bits) else 0
                        bi += 1
                        m[r][c] = bit ^ (1 if mask_fn(mask, r, c) else 0)
            upward = not upward
            col -= 2

        fmt = format_bits(0b00, mask)
        for i in range(6):
            m[8][i] = (fmt >> (14 - i)) & 1
        m[8][7] = (fmt >> 8) & 1
        m[8][8] = (fmt >> 7) & 1
        m[7][8] = (fmt >> 6) & 1
        for i in range(6):
            m[5 - i][8] = (fmt >> (5 - i)) & 1
        for i in range(7):
            m[size - 1 - i][8] = (fmt >> (14 - i)) & 1
        for i in range(8):
            m[8][size - 8 + i] = (fmt >> (7 - i)) & 1
        return m

    def score(m: list[list[int]]) -> int:
        s = 0
        for r in range(size):
            run = 1
            for c in range(1, size):
                if m[r][c] == m[r][c - 1]:
                    run += 1
                else:
                    if run >= 5:
                        s += 3 + (run - 5)
                    run = 1
            if run >= 5:
                s += 3 + (run - 5)
        for c in range(size):
            run = 1
            for r in range(1, size):
                if m[r][c] == m[r - 1][c]:
                    run += 1
                else:
                    if run >= 5:
                        s += 3 + (run - 5)
                    run = 1
            if run >= 5:
                s += 3 + (run - 5)
        for r in range(size - 1):
            for c in range(size - 1):
                v = m[r][c]
                if v == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                    s += 3
        dark = sum(m[r][c] for r in range(size) for c in range(size))
        s += int(abs((dark * 100) / (size * size) - 50) // 5) * 10
        return s

    best_m = None
    best_s = 10**9
    for mask in range(8):
        cand = build(mask)
        sc = score(cand)
        if sc < best_s:
            best_s = sc
            best_m = cand
    assert best_m is not None
    return best_m


# --- Minimal BDF parser ---
@dataclass
class Glyph:
    dwx: int
    bbw: int
    bbh: int
    bbx: int
    bby: int
    rows: list[str]


@dataclass
class BitmapFont:
    glyphs: dict[int, Glyph]
    ascent: int
    descent: int


def load_bdf(path: Path) -> BitmapFont:
    if not path.exists():
        raise FileNotFoundError(
            f"Font not found: {path}\n"
            "Run: python hygrothermograph-calendar/ui/scripts/fetch_fonts.py"
        )
    glyphs: dict[int, Glyph] = {}
    enc: int | None = None
    dwx = bbw = bbh = bbx = bby = 0
    in_bitmap = False
    rows: list[str] = []
    ascent = descent = 0

    with path.open("r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("FONT_ASCENT "):
                ascent = int(line[12:])
            elif line.startswith("FONT_DESCENT "):
                descent = int(line[13:])
            elif line.startswith("ENCODING "):
                enc = int(line[9:])
            elif line.startswith("DWIDTH "):
                dwx = int(line.split()[1])
            elif line.startswith("BBX "):
                parts = list(map(int, line.split()[1:]))
                bbw, bbh, bbx, bby = parts
            elif line == "BITMAP":
                in_bitmap = True
                rows = []
            elif line == "ENDCHAR":
                if enc is not None and enc >= 0:
                    glyphs[enc] = Glyph(dwx, bbw, bbh, bbx, bby, rows)
                enc = None
                in_bitmap = False
                rows = []
            elif in_bitmap and line:
                rows.append(line)

    return BitmapFont(glyphs=glyphs, ascent=ascent, descent=descent)


# --- 1-bit pixel framebuffer ---
class Canvas:
    def __init__(self, w: int, h: int) -> None:
        self.w = w
        self.h = h
        self.px = bytearray(w * h)

    def set(self, x: float, y: float, c: int = 1) -> None:
        px, py = math.floor(x + 0.5), math.floor(y + 0.5)
        if 0 <= px < self.w and 0 <= py < self.h:
            self.px[py * self.w + px] = 1 if c else 0

    def rect(self, x: int, y: int, w: int, h: int, c: int = 1) -> None:
        for dy in range(h):
            for dx in range(w):
                self.set(x + dx, y + dy, c)

    def round_rect(self, x: int, y: int, w: int, h: int, r: int, c: int = 1) -> None:
        for dy in range(h):
            for dx in range(w):
                inside = True
                if r == 1:
                    if dx in (0, w - 1) and dy in (0, h - 1):
                        inside = False
                elif r == 2:
                    cx = 1 - dx if dx < 2 else (dx - (w - 2) if dx >= w - 2 else -1)
                    cy = 1 - dy if dy < 2 else (dy - (h - 2) if dy >= h - 2 else -1)
                    if cx >= 0 and cy >= 0 and cx + cy >= 2:
                        inside = False
                elif r >= 3:
                    cx = (
                        r - 0.5 - dx
                        if dx < r
                        else (dx - (w - r - 0.5) if dx >= w - r else 0.0)
                    )
                    cy = (
                        r - 0.5 - dy
                        if dy < r
                        else (dy - (h - r - 0.5) if dy >= h - r else 0.0)
                    )
                    if cx * cx + cy * cy > r * r:
                        inside = False
                if inside:
                    self.set(x + dx, y + dy, c)

    def round_rect_stroke(
        self, x: int, y: int, w: int, h: int, r: int, t: int = 1, c: int = 1
    ) -> None:
        self.round_rect(x, y, w, h, r, c)
        self.round_rect(
            x + t, y + t, w - 2 * t, h - 2 * t, max(0, r - t), 0 if c else 1
        )

    def line(
        self, x0: float, y0: float, x1: float, y1: float, c: int = 1, thick: int = 1
    ) -> None:
        px0, py0 = math.floor(x0 + 0.5), math.floor(y0 + 0.5)
        px1, py1 = math.floor(x1 + 0.5), math.floor(y1 + 0.5)
        dx = abs(px1 - px0)
        sx = 1 if px0 < px1 else -1
        dy = -abs(py1 - py0)
        sy = 1 if py0 < py1 else -1
        err = dx + dy
        off = thick // 2
        while True:
            if thick <= 1:
                self.set(px0, py0, c)
            else:
                self.rect(px0 - off, py0 - off, thick, thick, c)
            if px0 == px1 and py0 == py1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                px0 += sx
            if e2 <= dx:
                err += dx
                py0 += sy

    def dashed_h_line(
        self,
        x0: int,
        x1: int,
        y: int,
        on_len: int = 2,
        off_len: int = 2,
        t: int = 1,
        c: int = 1,
    ) -> None:
        period = on_len + off_len
        for x in range(x0, x1 + 1):
            if (x - x0) % period < on_len:
                self.rect(x, y, 1, t, c)

    def dashed_v_line(
        self,
        x: int,
        y0: int,
        y1: int,
        on_len: int = 2,
        off_len: int = 2,
        t: int = 1,
        c: int = 1,
    ) -> None:
        period = on_len + off_len
        for y in range(y0, y1 + 1):
            if (y - y0) % period < on_len:
                self.rect(x, y, t, 1, c)

    def dashed_line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        on_len: int = 4,
        off_len: int = 3,
        thick: int = 2,
        c: int = 1,
    ) -> None:
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        steps = math.ceil(dist)
        period = on_len + off_len
        off = thick // 2
        for i in range(steps + 1):
            if i % period < on_len:
                self.rect(
                    round(x0 + dx * i / dist) - off,
                    round(y0 + dy * i / dist) - off,
                    thick,
                    thick,
                    c,
                )

    def circle_fill(self, cx: float, cy: float, r: float, c: int = 1) -> None:
        lim = math.ceil(r)
        for dy in range(-lim, lim + 1):
            for dx in range(-lim, lim + 1):
                if dx * dx + dy * dy <= r * r + 0.2:
                    self.set(cx + dx, cy + dy, c)

    def circle_stroke(
        self, cx: float, cy: float, r: float, t: float = 1, c: int = 1
    ) -> None:
        r_out = r + 0.2
        r_in = max(0.0, r - t)
        lim = math.ceil(r + 1)
        for dy in range(-lim, lim + 1):
            for dx in range(-lim, lim + 1):
                d2 = dx * dx + dy * dy
                if r_in * r_in < d2 <= r_out * r_out:
                    self.set(cx + dx, cy + dy, c)

    def measure(self, font: BitmapFont, s: str, bold: bool = False) -> int:
        w = 0
        for ch in s:
            g = font.glyphs.get(ord(ch))
            if g is None:
                print(f"[warn] MISSING GLYPH U+{ord(ch):04X} ({ch})")
                w += 8
            else:
                w += g.dwx
        return w + 1 if bold else w

    def text(
        self,
        font: BitmapFont,
        s: str,
        x: float,
        baseline_y: int,
        c: int = 1,
        align: str = "left",
        bold: bool = False,
    ) -> int:
        total_w = self.measure(font, s, bold)
        if align == "center":
            cx = round(x - total_w / 2)
        elif align == "right":
            cx = round(x - total_w)
        else:
            cx = round(x)
        for ch in s:
            g = font.glyphs.get(ord(ch))
            if g is None:
                cx += 8
                continue
            for row_i, hex_row in enumerate(g.rows):
                py = baseline_y - (g.bby + g.bbh - 1 - row_i)
                for col_i in range(g.bbw):
                    nibble = int(hex_row[col_i // 4], 16)
                    if (nibble >> (3 - (col_i % 4))) & 1:
                        self.set(cx + g.bbx + col_i, py, c)
                        if bold:
                            self.set(cx + g.bbx + col_i + 1, py, c)
            cx += g.dwx
        return cx

    def solid_digit(
        self,
        ch: str,
        x: int,
        y: int,
        w: int,
        h: int,
        t: int,
        chamfer: int = 2,
        c: int = 1,
    ) -> None:
        mid_y = round((h - t) / 2)

        def bar(bx: int, by: int, bw: int, bh: int) -> None:
            self.rect(x + bx, y + by, bw, bh, c)

        if ch == "0":
            bar(0, 0, w, t)
            bar(0, h - t, w, t)
            bar(0, 0, t, h)
            bar(w - t, 0, t, h)
        elif ch == "1":
            bar(w - t, 0, t, h)
        elif ch == "2":
            bar(0, 0, w, t)
            bar(w - t, 0, t, mid_y + t)
            bar(0, mid_y, w, t)
            bar(0, mid_y, t, h - mid_y)
            bar(0, h - t, w, t)
        elif ch == "3":
            ind = round(t * 0.4)
            bar(0, 0, w, t)
            bar(w - t, 0, t, h)
            bar(ind, mid_y, w - ind, t)
            bar(0, h - t, w, t)
        elif ch == "4":
            bar(0, 0, t, mid_y + t)
            bar(0, mid_y, w, t)
            bar(w - t, 0, t, h)
        elif ch == "5":
            bar(0, 0, w, t)
            bar(0, 0, t, mid_y + t)
            bar(0, mid_y, w, t)
            bar(w - t, mid_y, t, h - mid_y)
            bar(0, h - t, w, t)
        elif ch == "6":
            bar(0, 0, w, t)
            bar(0, 0, t, h)
            bar(0, mid_y, w, t)
            bar(w - t, mid_y, t, h - mid_y)
            bar(0, h - t, w, t)
        elif ch == "7":
            bar(0, 0, w, t)
            bar(w - t, 0, t, h)
        elif ch == "8":
            bar(0, 0, w, t)
            bar(0, mid_y, w, t)
            bar(0, h - t, w, t)
            bar(0, 0, t, h)
            bar(w - t, 0, t, h)
        elif ch == "9":
            bar(0, 0, w, t)
            bar(0, 0, t, mid_y + t)
            bar(0, mid_y, w, t)
            bar(w - t, 0, t, h)
            bar(0, h - t, w, t)
        else:
            return

        bg = 0 if c else 1
        if chamfer >= 1:
            if ch in "0235689":
                self.set(x, y, bg)
            if ch in "02356789":
                self.set(x + w - 1, y, bg)
            if ch in "0235689":
                self.set(x, y + h - 1, bg)
            if ch in "0235689":
                self.set(x + w - 1, y + h - 1, bg)
        if chamfer >= 2:
            if ch in "0235689":
                self.set(x + 1, y, bg)
                self.set(x, y + 1, bg)
            if ch in "02356789":
                self.set(x + w - 2, y, bg)
                self.set(x + w - 1, y + 1, bg)
            if ch in "0235689":
                self.set(x + 1, y + h - 1, bg)
                self.set(x, y + h - 2, bg)
            if ch in "0235689":
                self.set(x + w - 2, y + h - 1, bg)
                self.set(x + w - 1, y + h - 2, bg)

    def solid_number(
        self,
        s: str,
        x: int,
        y: int,
        w: int,
        h: int,
        t: int,
        gap: int,
        dot_size: int,
        chamfer: int = 2,
        c: int = 1,
    ) -> int:
        cx = x
        for ch in s:
            if ch == ".":
                self.round_rect(cx, y + h - dot_size, dot_size, dot_size, 1, c)
                cx += dot_size + gap
            else:
                self.solid_digit(ch, cx, y, w, h, t, chamfer, c)
                cx += w + gap
        return cx - gap

    def sprite(self, x: int, y: int, rows: list[str], fg: int = 1, bg: int = 0) -> None:
        for r, row in enumerate(rows):
            for col, ch in enumerate(row):
                if ch == "#":
                    self.set(x + col, y + r, fg)
                elif ch == ".":
                    self.set(x + col, y + r, bg)

    def to_svg_path(self) -> str:
        parts: list[str] = []
        for y in range(self.h):
            row_off = y * self.w
            x = 0
            while x < self.w:
                if self.px[row_off + x]:
                    x0 = x
                    while x < self.w and self.px[row_off + x]:
                        x += 1
                    parts.append(f"M{x0} {y}h{x - x0}v1h-{x - x0}z")
                else:
                    x += 1
        return "".join(parts)

    def to_svg(self, title: str) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" shape-rendering="crispEdges">\n'
            f"  <title>{title}</title>\n"
            f'  <rect width="{self.w}" height="{self.h}" fill="#FFFFFF"/>\n'
            f'  <path fill="#000000" d="{self.to_svg_path()}"/>\n'
            "</svg>\n"
        )

    def to_packed_1bit(self) -> bytes:
        bpr = self.w // 8
        out = bytearray([0xFF] * (bpr * self.h))
        for y in range(self.h):
            row_off = y * self.w
            for x in range(self.w):
                if self.px[row_off + x]:
                    out[y * bpr + (x >> 3)] &= ~(1 << (7 - (x & 7)))
        return bytes(out)


# --- 1-bit pixel icons ---
def draw_wifi_icon(cv: Canvas, cx: int, cy: int, c: int = 1) -> None:
    cv.circle_fill(cx, cy + 5, 1.4, c)
    for a in range(-50, 51, 5):
        rad = math.radians(a)
        x1, y1 = cx + math.sin(rad) * 4.5, cy + 5 - math.cos(rad) * 4.5
        x2, y2 = cx + math.sin(rad) * 8.5, cy + 5 - math.cos(rad) * 8.5
        cv.set(x1, y1, c)
        cv.set(x1, y1 + 1, c)
        cv.set(x2, y2, c)
        cv.set(x2, y2 + 1, c)


def draw_battery_icon(cv: Canvas, x: int, y: int, level: int = 3, c: int = 1) -> None:
    cv.round_rect_stroke(x, y, 22, 12, 1, 1, c)
    cv.rect(x + 22, y + 3, 2, 6, c)
    for i in range(level):
        cv.rect(x + 3 + i * 5, y + 3, 4, 6, c)


def draw_droplet_large(cv: Canvas, cx: int, cy: int) -> None:
    cv.sprite(
        cx - 8,
        cy - 9,
        [
            "       ##       ",
            "      ####      ",
            "     ##..##     ",
            "     #....#     ",
            "    ##....##    ",
            "   ##......##   ",
            "   #........#   ",
            "  ##........##  ",
            "  #..........#  ",
            " ##..........## ",
            " #...#........# ",
            " #..##........# ",
            " #..##........# ",
            " ##..##......## ",
            " ##...###....## ",
            "  ##........##  ",
            "   ###....###   ",
            "     ######     ",
        ],
    )


def draw_droplet_small(cv: Canvas, cx: int, cy: int) -> None:
    cv.sprite(
        cx - 4,
        cy - 5,
        [
            "    #    ",
            "   ###   ",
            "  ##.##  ",
            " ##...## ",
            " #.....# ",
            "##.....##",
            "#..#....#",
            "#..#....#",
            "##.#...##",
            " ###.### ",
            "   ###   ",
        ],
    )


def draw_thermometer_small(cv: Canvas, cx: int, cy: int) -> None:
    cv.sprite(
        cx - 3,
        cy - 7,
        [
            "  ###  ",
            " #...# ",
            " #...# ",
            " #.#.# ",
            " #.#.# ",
            " #.#.# ",
            " #.#.# ",
            "##.#.##",
            "#..#..#",
            "#.###.#",
            "#.###.#",
            "#..#..#",
            " ## ## ",
            "  ###  ",
        ],
    )


def draw_umbrella_small(cv: Canvas, x: int, y: int, fg: int = 0) -> None:
    cv.sprite(
        x,
        y,
        [
            "     #     ",
            "   #####   ",
            " ######### ",
            "###########",
            "###########",
            "     #     ",
            "     #     ",
            "     #     ",
            "   # #     ",
            "    #      ",
        ],
        fg,
        0 if fg else 1,
    )


def draw_big_celsius(cv: Canvas, x: int, y: int) -> None:
    cv.circle_stroke(x + 3, y + 3, 3.2, 2, 1)
    cx, cy, w, h, t = x + 9, y + 2, 14, 21, 4
    cv.rect(cx, cy, w, t, 1)
    cv.rect(cx, cy, t, h, 1)
    cv.rect(cx, cy + h - t, w, t, 1)
    cv.set(cx, cy, 0)
    cv.set(cx + w - 1, cy, 0)
    cv.set(cx, cy + h - 1, 0)
    cv.set(cx + w - 1, cy + h - 1, 0)


def draw_big_percent(cv: Canvas, x: int, y: int, size: int = 18) -> None:
    if size >= 20:
        cv.circle_stroke(x + 4, y + 4, 3.6, 2, 1)
        cv.circle_stroke(x + 15, y + 17, 3.6, 2, 1)
        cv.line(x + 16, y + 2, x + 3, y + 19, 1, 3)
    else:
        cv.circle_stroke(x + 3, y + 3, 3, 2, 1)
        cv.circle_stroke(x + 12, y + 14, 3, 2, 1)
        cv.line(x + 13, y + 1, x + 2, y + 16, 1, 3)


def draw_cloud_base(cv: Canvas, ox: int, oy: int, w: int = 44) -> None:
    if w == 44:
        rows = [
            "                ########                ",
            "              ##........##              ",
            "             #............#             ",
            "            #..............#            ",
            "            #..............#            ",
            "           #................#           ",
            "        ####................##          ",
            "      ##......................####      ",
            "     #............................#     ",
            "    #..............................#    ",
            "   #................................#   ",
            "   #................................#   ",
            "   #................................#   ",
            "    #..............................#    ",
            "     ##..........................##     ",
            "       ##########################       ",
        ]
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch == "#":
                    cv.rect(ox + c, oy + r, 2, 2, 1)
                elif ch == ".":
                    cv.set(ox + c, oy + r, 0)
    else:
        rows = [
            "          ######            ",
            "        ##......##          ",
            "       #..........#         ",
            "      #............#        ",
            "   ####............###      ",
            "  #...................##    ",
            " #......................#   ",
            " #......................#   ",
            "#........................#  ",
            "#........................#  ",
            " #......................#   ",
            "  ######################    ",
        ]
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch == "#":
                    cv.rect(ox + c, oy + r, 1, 2, 1)
                elif ch == ".":
                    cv.set(ox + c, oy + r, 0)


def draw_weather_big_rain(cv: Canvas, ox: int, oy: int) -> None:
    draw_cloud_base(cv, ox, oy, 44)
    cv.line(ox + 12, oy + 20, ox + 9, oy + 27, 1, 2)
    cv.line(ox + 21, oy + 20, ox + 18, oy + 27, 1, 2)
    cv.line(ox + 30, oy + 20, ox + 27, oy + 27, 1, 2)


def draw_weather_big_cloudy(cv: Canvas, ox: int, oy: int) -> None:
    cv.circle_stroke(ox + 31, oy + 7, 6, 2, 1)
    cv.line(ox + 31, oy - 3, ox + 31, oy - 1, 1, 2)
    cv.line(ox + 41, oy + 7, ox + 43, oy + 7, 1, 2)
    cv.line(ox + 38, oy + 0, ox + 40, oy - 2, 1, 2)
    cv.line(ox + 24, oy + 0, ox + 22, oy - 2, 1, 2)
    draw_cloud_base(cv, ox - 2, oy + 7, 44)


def draw_weather_med_rain(cv: Canvas, ox: int, oy: int) -> None:
    draw_cloud_base(cv, ox, oy, 28)
    cv.line(ox + 8, oy + 16, ox + 6, oy + 20, 1, 2)
    cv.line(ox + 14, oy + 16, ox + 12, oy + 20, 1, 2)
    cv.line(ox + 20, oy + 16, ox + 18, oy + 20, 1, 2)


def draw_weather_med_cloudy(cv: Canvas, ox: int, oy: int) -> None:
    cv.circle_stroke(ox + 20, oy + 6, 4.5, 1.5, 1)
    cv.line(ox + 20, oy - 1, ox + 20, oy + 0, 1, 1)
    cv.line(ox + 27, oy + 6, ox + 28, oy + 6, 1, 1)
    cv.line(ox + 25, oy + 1, ox + 26, oy + 0, 1, 1)
    draw_cloud_base(cv, ox, oy + 5, 28)


def draw_weather_med_sun(cv: Canvas, ox: int, oy: int) -> None:
    cx, cy = ox + 14, oy + 11
    cv.circle_stroke(cx, cy, 5.5, 2, 1)
    for x0, y0, x1, y1 in [
        (0, -10, 0, -8),
        (0, 8, 0, 10),
        (-10, 0, -8, 0),
        (8, 0, 10, 0),
        (-7, -7, -5, -5),
        (5, 5, 7, 7),
        (7, -7, 5, -5),
        (-7, 7, -5, 5),
    ]:
        cv.line(cx + x0, cy + y0, cx + x1, cy + y1, 1, 2)


def draw_weather_med_overcast(cv: Canvas, ox: int, oy: int) -> None:
    draw_cloud_base(cv, ox + 3, oy + 1, 28)
    draw_cloud_base(cv, ox - 1, oy + 6, 28)


def draw_qr(cv: Canvas, ox: int, oy: int, payload: str) -> None:
    m = generate_qr_matrix(payload)
    size = len(m)
    scale = 3
    quiet = 4
    box = (size + quiet * 2) * scale
    cv.rect(ox, oy, box, box, 0)
    cv.round_rect_stroke(ox, oy, box, box, 0, 1, 1)
    for r in range(size):
        for c in range(size):
            if m[r][c]:
                cv.rect(
                    ox + (c + quiet) * scale, oy + (r + quiet) * scale, scale, scale, 1
                )


def build_home(
    f12: BitmapFont, f16: BitmapFont, has_rain: bool, solar_term: str | None = None
) -> Canvas:
    """Locked Home Scheme B: weather forecast on top, oversized temp/humidity bottom-left,
    desk-calendar date/weekday/lunar/(optional solar term) bottom-right. No page dots."""
    cv = Canvas(264, 176)

    # Top bar (y=0..38): weather icon + bold condition + range + precip alert pill + battery
    if has_rain:
        draw_weather_med_rain(cv, 3, 7)
        cv.text(f16, "小雨", 35, 25, 1, "left", True)
        cv.text(f16, "12~19℃", 71, 25, 1, "left", True)
        cv.round_rect(133, 6, 98, 24, 3, 1)
        draw_umbrella_small(cv, 139, 13, 0)
        cv.text(f12, "1时后小雨", 190, 22, 0, "center")
    else:
        draw_weather_med_cloudy(cv, 3, 6)
        cv.text(f16, "多云", 35, 25, 1, "left", True)
        cv.text(f16, "11~20℃", 71, 25, 1, "left", True)
        cv.round_rect_stroke(133, 6, 98, 24, 3, 1, 1)
        cv.text(f12, "近期无降水", 182, 22, 1, "center")

    draw_battery_icon(cv, 236, 12, 3, 1)
    cv.rect(0, 35, 264, 2, 1)

    # Bottom-left (x=0..162, y=37..175): maximized temp & humidity filling available height
    end_t = cv.solid_number("23.5", 4, 42, 34, 70, 9, 4, 8, 2, 1)
    draw_big_celsius(cv, end_t + 4, 43)
    cv.dashed_h_line(4, 156, 118, 3, 3, 1, 1)

    draw_droplet_large(cv, 17, 149)
    end_h = cv.solid_number("58", 35, 123, 36, 50, 9, 8, 8, 2, 1)
    draw_big_percent(cv, end_h + 7, 149, 20)

    # Vertical divider
    cv.rect(162, 39, 2, 135, 1)

    # Bottom-right (x=164..263, y=37..175): large desk-calendar date + weekday + lunar + solar term
    cx = 214
    cv.text(f16, "12月", cx, 55, 1, "center", True)
    cv.solid_number("20", cx - 32, 60, 28, 42, 8, 8, 6, 2, 1)

    if solar_term:
        cv.round_rect(cx - 46, 108, 44, 22, 3, 1)
        cv.text(f16, "周日", cx - 24, 125, 0, "center")
        cv.round_rect_stroke(cx + 2, 108, 44, 22, 3, 2, 1)
        cv.text(f16, solar_term, cx + 24, 125, 1, "center", True)
        cv.text(f16, "冬月十二", cx, 155, 1, "center", True)
        cv.text(f12, "丙午年 2026", cx, 171, 1, "center")
    else:
        cv.round_rect(cx - 28, 109, 56, 23, 3, 1)
        cv.text(f16, "周日", cx, 126, 0, "center")
        cv.text(f16, "冬月十二", cx, 154, 1, "center", True)
        cv.text(f12, "丙午年 2026", cx, 171, 1, "center")
    return cv


def build_calendar(f16: BitmapFont) -> Canvas:
    cv = Canvas(264, 176)
    cv.text(f16, "2026年12月", 4, 18, 1, "left", True)
    cv.text(f16, "丙午马年", 260, 18, 1, "right", True)

    cv.round_rect(2, 22, 260, 21, 2, 1)
    cols = [20, 57, 94, 132, 170, 207, 244]
    for i, d in enumerate(["一", "二", "三", "四", "五", "六", "日"]):
        cv.text(f16, d, cols[i], 39, 0, "center", True)
    for y in (63, 84, 105, 126):
        cv.dashed_h_line(4, 260, y, 2, 3, 1, 1)

    weeks = [
        [None, 1, 2, 3, 4, 5, 6],
        [7, 8, 9, 10, 11, 12, 13],
        [14, 15, 16, 17, 18, 19, 20],
        [21, 22, 23, 24, 25, 26, 27],
        [28, 29, 30, 31, None, None, None],
    ]
    row_base = [59, 80, 101, 122, 143]
    for r, wk in enumerate(weeks):
        for c, day in enumerate(wk):
            if day is None:
                continue
            if day == 20:
                cv.round_rect(cols[c] - 15, row_base[r] - 15, 30, 19, 3, 1)
                cv.text(f16, str(day), cols[c], row_base[r], 0, "center", True)
            else:
                cv.text(f16, str(day), cols[c], row_base[r], 1, "center", True)
                if day == 22:
                    cv.rect(cols[c] - 11, row_base[r] + 2, 22, 2, 1)

    cv.rect(0, 149, 264, 2, 1)
    cv.text(f16, "农历冬月十二", 4, 170, 1, "left", True)
    cv.round_rect_stroke(148, 153, 112, 21, 2, 2, 1)
    cv.text(f16, "22日 冬至", 204, 170, 1, "center", True)
    return cv


def build_forecast(f12: BitmapFont, f16: BitmapFont) -> Canvas:
    cv = Canvas(264, 176)
    cv.text(f16, "未来4天预报", 4, 19, 1, "left", True)
    cv.rect(162, 12, 18, 2, 1)
    cv.circle_fill(171, 13, 3, 1)
    cv.text(f16, "高", 183, 19, 1, "left", True)
    cv.rect(210, 12, 5, 2, 1)
    cv.rect(223, 12, 5, 2, 1)
    cv.circle_stroke(219, 13, 3, 1, 1)
    cv.text(f16, "低", 232, 19, 1, "left", True)
    cv.rect(0, 24, 264, 2, 1)

    cols = [33, 99, 165, 231]
    for x in (66, 132, 198):
        cv.dashed_v_line(x, 28, 95, 2, 3, 1, 1)

    cv.round_rect(6, 28, 54, 20, 2, 1)
    cv.text(f16, "今天", cols[0], 44, 0, "center", True)
    cv.text(f16, "周一", cols[1], 44, 1, "center", True)
    cv.text(f16, "周二", cols[2], 44, 1, "center", True)
    cv.text(f16, "周三", cols[3], 44, 1, "center", True)

    draw_weather_med_rain(cv, cols[0] - 14, 52)
    draw_weather_med_cloudy(cv, cols[1] - 14, 52)
    draw_weather_med_sun(cv, cols[2] - 14, 52)
    draw_weather_med_overcast(cv, cols[3] - 14, 52)

    for i, w in enumerate(["小雨", "多云", "晴", "阴"]):
        cv.text(f16, w, cols[i], 93, 1, "center", True)

    highs = [19, 17, 20, 16]
    lows = [12, 9, 10, 8]
    y_of = lambda t: round(154 - (t - 8) * (34 / 12))

    for i in range(3):
        cv.line(cols[i], y_of(highs[i]), cols[i + 1], y_of(highs[i + 1]), 1, 2)
        cv.dashed_line(
            cols[i], y_of(lows[i]), cols[i + 1], y_of(lows[i + 1]), 4, 3, 2, 1
        )
    for i, t in enumerate(highs):
        y = y_of(t)
        cv.circle_fill(cols[i], y, 3.5, 1)
        cv.text(f16, f"{t}°", cols[i] + 3, y - 6, 1, "center", True)
    for i, t in enumerate(lows):
        y = y_of(t)
        cv.circle_fill(cols[i], y, 3.5, 0)
        cv.circle_stroke(cols[i], y, 3.5, 1.5, 1)
        cv.text(f16, f"{t}°", cols[i] + 3, y + 19, 1, "center", True)
    return cv


def build_wifi(f12: BitmapFont, f16: BitmapFont) -> Canvas:
    cv = Canvas(264, 176)
    draw_wifi_icon(cv, 15, 14, 1)
    cv.text(f16, "无线网络配网", 29, 20, 1, "left", True)
    cv.text(f12, "请家人协助", 260, 18, 1, "right")
    cv.rect(0, 25, 264, 2, 1)

    draw_qr(cv, 6, 33, "WIFI:T:WPA;S:暖居;P:12345678;;")
    cv.text(f16, "扫码连接热点", 61, 166, 1, "center", True)

    cv.round_rect_stroke(125, 33, 134, 30, 3, 1, 1)
    draw_thermometer_small(cv, 136, 48)
    cv.text(f16, "23.5℃", 144, 54, 1, "left", True)
    cv.dashed_v_line(203, 39, 57, 2, 2, 1, 1)
    draw_droplet_small(cv, 212, 48)
    cv.text(f16, "58%", 220, 54, 1, "left", True)

    cv.round_rect(125, 69, 134, 23, 3, 1)
    cv.circle_fill(142, 80, 2.5, 0)
    cv.text(f16, "等待手机配网", 150, 86, 0, "left")

    cv.text(f12, "1.热点：暖居", 126, 111)
    cv.text(f12, "2.密码：12345678", 126, 129)
    cv.text(f12, "3.打开：192.168.4.1", 126, 147)
    cv.text(f12, "配网后自动校时返回主页", 126, 166)
    return cv


def inner_svg(svg_path: Path) -> str:
    s = svg_path.read_text(encoding="utf-8")
    s = re.sub(r"^[\s\S]*?<svg[^>]*>", "", s)
    s = re.sub(r"</svg>\s*$", "", s)
    s = re.sub(r"<title>[\s\S]*?</title>", "", s)
    return s


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate 1-bit pixel SVGs and optional .bin frames."
    )
    parser.add_argument(
        "--export-frames",
        type=Path,
        help="Directory to write packed 1-bit .bin framebuffers.",
    )
    args = parser.parse_args()

    f12 = load_bdf(BDF_12)
    f16 = load_bdf(BDF_16)
    print(f"Loaded F12 ({len(f12.glyphs)} glyphs) & F16 ({len(f16.glyphs)} glyphs)")

    items = [
        (
            "01-home-rain.svg",
            "主页（有降水+节气）— 264×176 点阵像素版",
            build_home(f12, f16, True, "冬至"),
        ),
        (
            "02-home-clear.svg",
            "主页（无降水，无节气）— 264×176 点阵像素版",
            build_home(f12, f16, False, None),
        ),
        ("03-calendar.svg", "副一屏：月历 — 264×176 点阵像素版", build_calendar(f16)),
        (
            "04-forecast.svg",
            "副二屏：未来4天预报 — 264×176 点阵像素版",
            build_forecast(f12, f16),
        ),
        (
            "05-wifi.svg",
            "副三屏：无线网络配网 — 264×176 点阵像素版",
            build_wifi(f12, f16),
        ),
    ]

    for name, title, cv in items:
        out = cv.to_svg(title)
        (UI_DIR / name).write_text(out, encoding="utf-8")
        print(f"Wrote {name} ({len(out)} bytes)")

    if args.export_frames:
        out_dir = args.export_frames.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, _, cv in items:
            bin_name = name.removesuffix(".svg").replace("-", "_") + ".bin"
            buf = cv.to_packed_1bit()
            (out_dir / bin_name).write_bytes(buf)
            print(f"Exported {bin_name} ({len(buf)} bytes)")

    pad, gap_x, header_h, gap_y = 16, 16, 22, 20
    cell_w, cell_h = 264, 176
    total_w = pad * 2 + cell_w * 3 + gap_x * 2
    total_h = pad + 26 + (header_h + cell_h) * 2 + gap_y + pad

    slots = [
        ("01-home-rain.svg", "主页（有降水）", 0, 0),
        ("02-home-clear.svg", "主页（无降水）", 1, 0),
        ("03-calendar.svg", "副一屏：月历", 2, 0),
        ("04-forecast.svg", "副二屏：4天预报与温度曲线", 0, 1),
        ("05-wifi.svg", "副三屏：无线网络配网", 1, 1),
    ]

    body = ""
    for fname, label, col, row in slots:
        x = pad + col * (cell_w + gap_x)
        y = pad + 26 + row * (header_h + cell_h + gap_y)
        body += (
            f'  <g transform="translate({x}, {y})">\n'
            f'    <text x="0" y="15" font-size="12" font-weight="700" fill="#1A1A1A">{label}</text>\n'
            f'    <rect x="-1" y="{header_h - 1}" width="{cell_w + 2}" height="{cell_h + 2}" fill="#222222"/>\n'
            f'    <svg x="0" y="{header_h}" width="{cell_w}" height="{cell_h}" viewBox="0 0 264 176" '
            f'shape-rendering="crispEdges">{inner_svg(UI_DIR / fname)}</svg>\n'
            "  </g>\n"
        )

    lx = pad + 2 * (cell_w + gap_x)
    ly = pad + 26 + (header_h + cell_h + gap_y)
    body += (
        f'  <g transform="translate({lx}, {ly})">\n'
        f'    <text x="0" y="15" font-size="12" font-weight="700" fill="#1A1A1A">说明（1:1 原始像素）</text>\n'
        f'    <rect x="0" y="{header_h}" width="{cell_w}" height="{cell_h}" fill="#FFFFFF" stroke="#BBBBBB" stroke-width="1"/>\n'
        f'    <g font-size="12" fill="#222222">\n'
        f'      <text x="12" y="{header_h + 26}" font-weight="700">全部按 1:1 输出（264×176 / 屏）</text>\n'
        f'      <text x="12" y="{header_h + 52}">• 已固定方案 B，取消全部四点页码</text>\n'
        f'      <text x="12" y="{header_h + 76}">• 首页右下支持当日节气高亮徽章</text>\n'
        f'      <text x="12" y="{header_h + 100}">• 温度 70px / 湿度 50px / 日期 42px</text>\n'
        f'      <text x="12" y="{header_h + 124}">• 中文优先 Unifont 16 加粗大字号</text>\n'
        f'      <text x="12" y="{header_h + 152}" fill="#555555">可由 pixi run gen-ui 完整复现</text>\n'
        f"    </g>\n"
        "  </g>\n"
    )

    preview_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" '
        f"viewBox=\"0 0 {total_w} {total_h}\" font-family=\"'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif\">\n"
        "  <title>温湿度计带日历 — 1:1 点阵像素总览</title>\n"
        f'  <rect width="{total_w}" height="{total_h}" fill="#EDEDEA"/>\n'
        f'  <text x="{pad}" y="{pad + 14}" font-size="14" font-weight="700" fill="#1A1A1A">'
        "温湿度计带日历 · 1:1 点阵像素界面总览（每屏 264×176）</text>\n"
        f"{body}</svg>\n"
    )
    (UI_DIR / "preview-all.svg").write_text(preview_svg, encoding="utf-8")
    print(f"Wrote preview-all.svg ({total_w}x{total_h})")


if __name__ == "__main__":
    main()
