#!/usr/bin/env python3
"""Draw the Cutest Puppy — one original cute puppy, drawn with code.

Pure Python 3 stdlib (zlib/struct for PNG encoding). No network, no
randomness, no timestamps: the output is fully deterministic.
Writes a 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png).
SPDX-License-Identifier: MIT
"""

import os
import struct
import sys
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 243, 224)
CREAM_BOT = (255, 214, 178)
GLOW = (255, 250, 238)
FUR = (233, 176, 114)          # warm golden fur
FUR_DARK = (176, 120, 58)      # floppy ears
FUR_DARK2 = (146, 96, 44)
EAR_INNER = (205, 141, 74)
FUR_LIGHT = (247, 227, 192)    # muzzle / chest
NOSE = (58, 42, 34)
EYE = (43, 29, 22)
TONGUE = (242, 139, 155)
TONGUE_DARK = (226, 110, 128)
BLUSH = (242, 160, 160)
COLLAR = (217, 79, 79)
GOLD = (242, 193, 78)
BOW = (244, 130, 160)
INK = (90, 58, 38)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def set_px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def blend_px(x, y, c, a):
    """Alpha-blend colour c (0..1 alpha) over the pixel at x, y."""
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = int(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def hline(x0, x1, y, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x0 > x1:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + 3 * n] = bytes(c) * n


def hline_blend(x0, x1, y, c, a):
    if y < 0 or y >= H:
        return
    for x in range(max(0, x0), min(W - 1, x1) + 1):
        blend_px(x, y, c, a)


def ellipse(cx, cy, rx, ry, c, blend=1.0):
    """Filled axis-aligned ellipse (scanline)."""
    for dy in range(-ry, ry + 1):
        t = 1.0 - (dy * dy) / float(ry * ry)
        if t < 0:
            continue
        dx = int(rx * (t ** 0.5))
        if blend >= 1.0:
            hline(cx - dx, cx + dx, cy + dy, c)
        else:
            hline_blend(cx - dx, cx + dx, cy + dy, c, blend)


def ellipse_rot(cx, cy, rx, ry, deg, c):
    """Filled ellipse rotated by deg degrees (scanline, per-row transform)."""
    import math
    th = math.radians(deg)
    co, si = math.cos(th), math.sin(th)
    # bounding box half-height
    ext_y = int(abs(rx * si) + abs(ry * co)) + 1
    for dy in range(-ext_y, ext_y + 1):
        # solve for x range: point (x, dy) rotated back into ellipse frame
        # local coords: u = x*co + dy*si, v = -x*si + dy*co
        # (u/rx)^2 + (v/ry)^2 <= 1  -> quadratic in x
        a = (co * co) / (rx * rx) + (si * si) / (ry * ry)
        b = 2 * dy * si * co * (1.0 / (rx * rx) - 1.0 / (ry * ry))
        cc = (dy * dy) * ((si * si) / (rx * rx) + (co * co) / (ry * ry)) - 1.0
        disc = b * b - 4 * a * cc
        if disc < 0:
            continue
        sq = disc ** 0.5
        x0 = int((-b - sq) / (2 * a))
        x1 = int((-b + sq) / (2 * a))
        hline(cx + x0, cx + x1, cy + dy, c)


def polygon(points, c):
    """Filled polygon (scanline edge walk)."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0, y1 = max(0, min(ys)), min(H - 1, max(ys))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, y0p = points[i]
            x1, y1p = points[(i + 1) % n]
            if (y0p <= y < y1p) or (y1p <= y < y0p):
                t = (y - y0p) / float(y1p - y0p)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hline(int(xs[k]), int(xs[k + 1]), y, c)


def disc(cx, cy, r, c, blend=1.0):
    ellipse(cx, cy, r, r, c, blend)


def thick_line(x0, y0, x1, y1, r, c):
    """Line drawn as a chain of discs."""
    import math
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist / max(1, r // 2)))
    for s in range(steps + 1):
        t = s / steps
        disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), r, c)


def arc_points(cx, cy, rx, ry, a0, a1, steps=24):
    import math
    pts = []
    for s in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * s / steps)
        pts.append((int(cx + rx * math.cos(a)), int(cy + ry * math.sin(a))))
    return pts


def paw_print(cx, cy, s, c, a):
    """A small faint paw print: one pad + three toes."""
    ellipse(cx, cy + int(0.35 * s), int(0.55 * s), int(0.42 * s), c, blend=a)
    for dx, dy in ((-0.55, -0.35), (0.0, -0.55), (0.55, -0.35)):
        disc(cx + int(dx * s), cy + int(dy * s), int(0.20 * s), c, blend=a)


# ---------------------------------------------------------------- background
def draw_background():
    for y in range(H):
        t = y / float(H - 1)
        c = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t)
                  for i in range(3))
        hline(0, W - 1, y, c)
    # soft glow behind the puppy: a few pre-blended concentric discs
    # (pre-blended against the mid background tone — no per-pixel alpha)
    for step in range(14, 0, -1):
        r = int(430 * step / 14.0)
        a = 0.10 * (1 - r / 430.0)
        base = (255, 229, 201)  # mid background tone
        c = tuple(int(base[i] * (1 - a) + GLOW[i] * a) for i in range(3))
        ellipse(512, 500, r, r, c)
    # faint paw prints in the corners
    paw_print(120, 150, 46, (235, 190, 150), 0.45)
    paw_print(905, 130, 40, (235, 190, 150), 0.45)
    paw_print(95, 880, 42, (235, 190, 150), 0.40)
    paw_print(920, 890, 48, (235, 190, 150), 0.40)
    paw_print(880, 480, 30, (238, 198, 160), 0.35)
    paw_print(130, 520, 30, (238, 198, 160), 0.35)


# ---------------------------------------------------------------- the puppy
def draw_puppy():
    # soft ground shadow
    ellipse(512, 985, 330, 46, (214, 164, 120), blend=0.45)

    # floppy ears (behind the head)
    ellipse_rot(252, 430, 108, 215, 26, FUR_DARK)
    ellipse_rot(772, 430, 108, 215, -26, FUR_DARK)
    ellipse_rot(268, 445, 62, 150, 26, EAR_INNER)
    ellipse_rot(756, 445, 62, 150, -26, EAR_INNER)

    # chest / body
    ellipse(512, 940, 345, 215, FUR_LIGHT)
    ellipse(512, 900, 300, 170, FUR)

    # head
    ellipse(512, 470, 312, 292, FUR)
    # forehead tuft — one small tuft of fur, low on the head so it
    # reads as hair, not horns
    polygon([(468, 212), (492, 176), (512, 210)], FUR_DARK)
    polygon([(512, 210), (532, 176), (556, 212)], FUR_DARK)

    # little pink bow on the left ear
    polygon([(330, 215), (392, 186), (392, 244)], BOW)
    polygon([(330, 215), (268, 186), (268, 244)], BOW)
    disc(330, 215, 17, (226, 100, 132))

    # muzzle — two soft light patches
    ellipse(438, 568, 118, 92, FUR_LIGHT)
    ellipse(586, 568, 118, 92, FUR_LIGHT)

    # blush cheeks
    disc(322, 566, 46, BLUSH, blend=0.45)
    disc(702, 566, 46, BLUSH, blend=0.45)

    # big round eyes
    for ex in (398, 626):
        disc(ex, 428, 54, EYE)
        disc(ex - 17, 410, 17, (255, 255, 255))
        disc(ex + 16, 446, 8, (255, 255, 255))
    # lashes
    thick_line(352, 388, 330, 366, 5, EYE)
    thick_line(372, 380, 356, 354, 5, EYE)
    thick_line(672, 388, 694, 366, 5, EYE)
    thick_line(652, 380, 668, 354, 5, EYE)

    # nose — soft rounded triangle
    polygon([(512, 528), (462, 566), (470, 592), (512, 606),
             (554, 592), (562, 566)], NOSE)
    ellipse(512, 566, 50, 36, NOSE)
    ellipse(498, 552, 15, 9, (255, 255, 255), blend=0.85)

    # mouth: philtrum + two curves
    thick_line(512, 606, 512, 632, 5, NOSE)
    for pts in (arc_points(478, 632, 40, 26, 10, 170),
                arc_points(546, 632, 40, 26, 10, 170)):
        for i in range(len(pts) - 1):
            thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                       5, NOSE)

    # tongue peeking out
    ellipse(512, 668, 46, 52, TONGUE)
    polygon([(470, 640), (554, 640), (546, 700), (478, 700)], TONGUE)
    ellipse(512, 690, 40, 26, TONGUE)
    thick_line(512, 648, 512, 706, 4, TONGUE_DARK)

    # red collar with a gold tag — one curved band, no wider than the chest
    ellipse(512, 800, 282, 30, COLLAR)
    disc(512, 838, 30, GOLD)
    disc(512, 838, 20, (247, 213, 120))
    disc(512, 838, 7, (176, 120, 58))

    # tiny paws at the bottom
    for px in (392, 632):
        ellipse(px, 972, 96, 68, FUR_LIGHT)
        ellipse(px, 962, 88, 56, FUR)
        for tx in (-38, 0, 38):
            thick_line(px + tx, 946, px + tx, 986, 4, INK)


# ---------------------------------------------------------------- PNG writer
def write_png(path):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as e:
        print("error: cannot create output dir %s: %s" % (out_dir, e),
              file=sys.stderr)
        return 1
    draw_background()
    draw_puppy()
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print("wrote %s (%dx%d, %d bytes)" % (path, W, H, size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
