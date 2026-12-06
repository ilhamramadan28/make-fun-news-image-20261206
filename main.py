#!/usr/bin/env python3
"""The World Today - Sunday 6 December 2026.

Draws a one-page newspaper front page (1024x1024 PNG) summing up four
verified world stories of 6 December 2026, using only the Python 3.13
standard library. No network, no files besides this source, no Pillow.
Writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png) with
mode 0644. Fully deterministic: two runs write identical bytes.
"""

import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (250, 247, 238)
WHITE = (255, 255, 255)
INK = (18, 18, 18)
GREY = (110, 108, 100)
RED = (158, 28, 28)
NAVY = (28, 58, 118)
ORANGE = (178, 62, 18)
GOLD = (146, 104, 16)
SPACE = (16, 32, 84)

# 5x7 bitmap font, uppercase only. Each glyph is 7 rows of 5 bits.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x, y, w, h, color):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.w), min(y + h, self.h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = color

    def rect(self, x, y, w, h, color, t=1):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def line(self, x0, y0, x1, y1, color):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, color)

    def circle_outline(self, cx, cy, r, color):
        steps = max(24, r * 4)
        for k in range(steps):
            a = 2 * 3.141592653589793 * k / steps
            self.set(int(cx + r * _cos(a)), int(cy + r * _sin(a)), color)

    def triangle(self, ax, ay, bx, by, cx, cy, color):
        # Filled triangle via scanlines.
        ys = sorted([(ax, ay), (bx, by), (cx, cy)], key=lambda p: p[1])
        (x0, y0), (x1, y1), (x2, y2) = ys
        for y in range(y0, y2 + 1):
            xs = []
            for (px0, py0, px1, py1) in ((x0, y0, x1, y1), (x1, y1, x2, y2),
                                         (x0, y0, x2, y2)):
                if py0 == py1:
                    continue
                if min(py0, py1) <= y <= max(py0, py1):
                    t = (y - py0) / (py1 - py0)
                    xs.append(int(px0 + t * (px1 - px0)))
            if len(xs) >= 2:
                self.hline(min(xs), y, max(xs) - min(xs) + 1, color)


def _cos(a):
    # Cosine via Taylor around 0 with range reduction; deterministic.
    while a > 3.141592653589793:
        a -= 2 * 3.141592653589793
    while a < -3.141592653589793:
        a += 2 * 3.141592653589793
    x2 = a * a
    return 1 - x2 / 2 + x2 * x2 / 24 - x2 * x2 * x2 / 720


def _sin(a):
    return _cos(a - 1.5707963267948966)


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(cv, x, y, s, scale, color):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == "1":
                    cv.fill_rect(cx + col * scale, y + row * scale,
                                 scale, scale, color)
        cx += 6 * scale


def draw_text_centered(cv, y, s, scale, color, x0=0, x1=W):
    w = text_width(s, scale)
    draw_text(cv, x0 + (x1 - x0 - w) // 2, y, s, scale, color)


def wrap_text(s, max_chars):
    lines, cur = [], ""
    for word in s.split(" "):
        if cur and len(cur) + 1 + len(word) > max_chars:
            lines.append(cur)
            cur = word
        else:
            cur = cur + " " + word if cur else word
    if cur:
        lines.append(cur)
    return lines


def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]

    def chunk(typ, data):
        return (struct.pack(">I", len(data)) + typ + data +
                struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)


# ---------------------------------------------------------------------------
# Illustrations. Each draws inside a (x, y, w, h) box.
# ---------------------------------------------------------------------------

def art_flag(cv, x, y, w, h):
    # US flag: 13 stripes, blue canton with a grid of stars.
    stripe = h // 13
    for i in range(13):
        cv.fill_rect(x, y + i * stripe, w, stripe,
                     (178, 34, 52) if i % 2 == 0 else WHITE)
    cw, chh = w * 2 // 5, stripe * 7
    cv.fill_rect(x, y, cw, chh, NAVY)
    for r in range(4):
        for c in range(5):
            sx = x + 12 + c * (cw - 20) // 4
            sy = y + 5 + r * (chh - 10) // 3
            cv.fill_rect(sx, sy, 3, 3, WHITE)


def art_tunnel(cv, x, y, w, h):
    # Dark tunnel mouth, smoke, and flames.
    cv.fill_rect(x, y, w, h, (32, 32, 36))
    cv.fill_rect(x, y, w, 8, (70, 70, 74))
    for (sx, sy, r) in ((x + w // 4, y + 16, 9), (x + w // 2, y + 10, 12),
                        (x + 3 * w // 4, y + 18, 8)):
        cv.circle(sx, sy, r, (120, 120, 124))
    cx = x + w // 2
    cv.triangle(cx - 34, y + h - 6, cx - 8, y + 34, cx + 6, y + h - 6,
                (226, 88, 16))
    cv.triangle(cx - 14, y + h - 6, cx + 2, y + 52, cx + 26, y + h - 6,
                (240, 180, 20))
    cv.triangle(cx - 8, y + h - 6, cx, y + 66, cx + 12, y + h - 6,
                (250, 240, 120))
    cv.fill_rect(x, y + h - 8, w, 8, (16, 16, 18))


def art_mine(cv, x, y, w, h):
    # Mountain, dark mine mouth, scattered gold.
    cv.fill_rect(x, y, w, h, (232, 222, 200))
    cv.triangle(x + 10, y + h, x + w // 2 - 30, y + 8, x + w - 90, y + h,
                (122, 88, 52))
    cv.triangle(x + w // 2, y + h, x + w - 20, y + 26, x + w - 6, y + h,
                (96, 68, 40))
    mx, my = x + w // 2 - 34, y + h - 52
    cv.fill_rect(mx, my + 14, 68, 38, (20, 18, 16))
    cv.circle(mx + 34, my + 14, 34, (20, 18, 16))
    for (gx, gy) in ((x + 30, y + 22), (x + 70, y + 40), (x + w - 60, y + 18),
                     (x + w - 30, y + 46), (x + w // 2 + 60, y + 30)):
        cv.fill_rect(gx, gy, 6, 6, (212, 160, 20))
    cv.fill_rect(x, y + h - 6, w, 6, (96, 68, 40))


def art_space(cv, x, y, w, h):
    # Night sky, stars, Earth arc, a satellite on its orbit.
    cv.fill_rect(x, y, w, h, SPACE)
    stars = ((14, 12), (60, 30), (110, 10), (170, 26), (230, 12),
             (300, 34), (360, 14), (410, 30), (40, 52), (330, 56),
             (200, 44), (260, 60), (90, 66), (150, 58))
    for sx, sy in stars:
        cv.fill_rect(x + sx, y + sy, 3, 3, WHITE)
    cv.circle(x + w - 36, y + h - 36, 36, (38, 98, 178))
    cv.circle(x + w - 36, y + h - 36, 28, (52, 130, 200))
    cv.circle_outline(x + w // 2, y + h // 2 + 6, 50, (180, 190, 220))
    sx, sy = x + w // 2 - 8, y + 18
    cv.fill_rect(sx - 34, sy + 6, 30, 12, (52, 110, 200))
    cv.fill_rect(sx + 26, sy + 6, 30, 12, (52, 110, 200))
    cv.fill_rect(sx - 8, sy, 24, 24, (200, 204, 210))
    cv.fill_rect(sx - 2, sy + 8, 12, 8, (240, 240, 240))
    cv.line(sx + 8, sy, sx + 8, sy - 10, WHITE)


# ---------------------------------------------------------------------------
# Stories. (kicker, headline lines, body, source, art, band color)
# ---------------------------------------------------------------------------

STORIES = [
    ("UNITED STATES - TEXAS",
     ["FORT HOOD SHOOTER", "EXECUTED"],
     "NIDAL HASAN, WHO KILLED 13 PEOPLE AT FORT HOOD IN 2009, WAS "
     "EXECUTED BY FIRING SQUAD ON SATURDAY - THE FIRST US MILITARY "
     "EXECUTION SINCE 1961.",
     "SOURCE: REUTERS", art_flag, NAVY),
    ("CHINA - FUJIAN",
     ["26 DIE IN TUNNEL", "FIRE IN CHINA"],
     "A TRUCK FIRE IN THE JIKENG TUNNEL TRAPPED A BUS BEHIND IT. "
     "22 DIED AT THE SCENE, 4 MORE IN HOSPITAL. THE DRIVER WAS "
     "DETAINED AS THE INVESTIGATION BEGAN.",
     "SOURCE: CCTV / AFP", art_tunnel, ORANGE),
    ("PAKISTAN - BALOCHISTAN",
     ["8 KILLED IN MINE", "SIEGE IN PAKISTAN"],
     "GUNMEN STORMED BARRICK'S REKO DIQ COPPER-GOLD MINE AND TOOK "
     "DOZENS HOSTAGE. TROOPS FREED THE SITE AND ALL 7 ATTACKERS "
     "WERE KILLED.",
     "SOURCE: REUTERS / CNN", art_mine, GOLD),
    ("SPACE - UNITED STATES",
     ["CHINA TESTED SPACE", "WEAPON"],
     "BEIJING FIRED A WEAPON FROM AN ORBITAL SATELLITE IN OCTOBER, "
     "A TOP US ADMIRAL SAID ON SATURDAY, WARNING OF A NEW MILITARY "
     "CHALLENGE IN SPACE.",
     "SOURCE: REUTERS", art_space, SPACE),
]


def draw_panel(cv, x, y, w, h, story):
    kicker, headlines, body, source, art, band = story
    cv.fill_rect(x, y, w, h, WHITE)
    cv.rect(x, y, w, h, INK, 2)
    cv.fill_rect(x, y, w, 10, band)
    draw_text(cv, x + 20, y + 22, kicker, 2, band)
    hy = y + 46
    for line in headlines:
        draw_text(cv, x + 20, hy, line, 3, INK)
        hy += 28
    ax, ay, aw, ah = x + 20, y + 112, w - 40, 96
    cv.rect(ax - 2, ay - 2, aw + 4, ah + 4, INK, 1)
    art(cv, ax, ay, aw, ah)
    by = y + 226
    for line in wrap_text(body, 36):
        draw_text(cv, x + 20, by, line, 2, INK)
        by += 17
    draw_text(cv, x + 20, y + h - 30, source, 2, GREY)


def draw_page(cv):
    cv.rect(16, 16, W - 32, H - 32, INK, 3)
    draw_text_centered(cv, 44, "THE WORLD TODAY", 6, INK)
    cv.hline(64, 100, W - 128, INK, 3)
    draw_text_centered(cv, 116, "SUNDAY 6 DECEMBER 2026", 3, RED)
    draw_text_centered(cv, 148, "FOUR STORIES THAT SHAPED THE DAY", 2, INK)
    cv.hline(64, 176, W - 128, INK, 2)
    positions = [(24, 192), (524, 192), (24, 592), (524, 592)]
    for pos, story in zip(positions, STORIES):
        draw_panel(cv, pos[0], pos[1], 476, 384, story)
    draw_text_centered(
        cv, 988, "SOURCES: REUTERS, CCTV, AFP, CNN - ALL STORIES VERIFIED 6 DEC 2026",
        2, GREY)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(W, H, PAPER)
    draw_page(cv)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(cv, path)
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
