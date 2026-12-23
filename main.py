#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Renders one square 1024x1024 PNG using only the Python standard
library.  The scene is painted with analytic signed-distance shapes
(ellipses, rounded rectangles, polygons and thick polylines) whose
edges are anti-aliased with a smoothstep coverage term, so the result
has soft shading and clean silhouettes without any imaging library.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# Canvas: one bytearray of RGB triplets per scanline.
ROWS = [bytearray(W * 3) for _ in range(H)]


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def put(x, y, r, g, b, a):
    """Alpha-blend one pixel (used by the smaller primitives)."""
    if a <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    row = ROWS[y]
    i = x * 3
    if a >= 1.0:
        row[i] = int(r)
        row[i + 1] = int(g)
        row[i + 2] = int(b)
    else:
        ia = 1.0 - a
        row[i] = int(row[i] * ia + r * a)
        row[i + 1] = int(row[i + 1] * ia + g * a)
        row[i + 2] = int(row[i + 2] * ia + b * a)


def ellipse(cx, cy, rx, ry, base, light=None, dark=None,
            alpha=1.0, rot=0.0):
    """Filled ellipse with optional radial-style soft shading.

    Colour runs from ``dark`` at the lower-right rim through ``base``
    to ``light`` toward the upper-left, which gives fur, ceramic and
    coffee a gentle rounded volume.
    """
    if light is None:
        light = base
    if dark is None:
        dark = base
    reach = max(rx, ry) + 3
    x0 = max(0, int(cx - reach))
    x1 = min(W - 1, int(cx + reach) + 1)
    y0 = max(0, int(cy - reach))
    y1 = min(H - 1, int(cy + reach) + 1)
    cosr = math.cos(rot)
    sinr = math.sin(rot)
    edge = 1.6 / min(rx, ry)
    for y in range(y0, y1 + 1):
        dy = y - cy
        row = ROWS[y]
        for x in range(x0, x1 + 1):
            dx = x - cx
            lx = (dx * cosr + dy * sinr) / rx
            ly = (-dx * sinr + dy * cosr) / ry
            d = math.sqrt(lx * lx + ly * ly)
            if d > 1.0 + edge:
                continue
            cov = clamp((1.0 - d) / edge + 0.5) * alpha
            if cov <= 0.0:
                continue
            # Light falls from the upper left.
            t = clamp(0.52 - 0.38 * lx - 0.42 * ly)
            if t < 0.5:
                col = mix(dark, base, t * 2.0)
            else:
                col = mix(base, light, (t - 0.5) * 2.0)
            i = x * 3
            ia = 1.0 - cov
            row[i] = int(row[i] * ia + col[0] * cov)
            row[i + 1] = int(row[i + 1] * ia + col[1] * cov)
            row[i + 2] = int(row[i + 2] * ia + col[2] * cov)


def rrect(cx, cy, w, h, rad, base, light=None, dark=None,
          alpha=1.0, rot=0.0):
    """Filled rounded rectangle (signed-distance, anti-aliased)."""
    if light is None:
        light = base
    if dark is None:
        dark = base
    hw = w / 2.0
    hh = h / 2.0
    reach = math.hypot(hw, hh) + 3
    x0 = max(0, int(cx - reach))
    x1 = min(W - 1, int(cx + reach) + 1)
    y0 = max(0, int(cy - reach))
    y1 = min(H - 1, int(cy + reach) + 1)
    cosr = math.cos(rot)
    sinr = math.sin(rot)
    for y in range(y0, y1 + 1):
        dy = y - cy
        row = ROWS[y]
        for x in range(x0, x1 + 1):
            dx = x - cx
            lx = dx * cosr + dy * sinr
            ly = -dx * sinr + dy * cosr
            qx = abs(lx) - (hw - rad)
            qy = abs(ly) - (hh - rad)
            ax = qx if qx > 0.0 else 0.0
            ay = qy if qy > 0.0 else 0.0
            dist = math.hypot(ax, ay) + min(max(qx, qy), 0.0) - rad
            if dist > 1.6:
                continue
            cov = clamp(0.5 - dist / 1.6) * alpha
            if cov <= 0.0:
                continue
            t = clamp(0.55 - 0.45 * (ly / hh) - 0.15 * (lx / hw))
            if t < 0.5:
                col = mix(dark, base, t * 2.0)
            else:
                col = mix(base, light, (t - 0.5) * 2.0)
            i = x * 3
            ia = 1.0 - cov
            row[i] = int(row[i] * ia + col[0] * cov)
            row[i + 1] = int(row[i + 1] * ia + col[1] * cov)
            row[i + 2] = int(row[i + 2] * ia + col[2] * cov)


def _inside(px, py, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                inside = not inside
        j = i
    return inside


def polygon(pts, base, light=None, dark=None, alpha=1.0):
    """Filled polygon, 2x2 supersampled for clean edges."""
    if light is None:
        light = base
    if dark is None:
        dark = base
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = max(0, int(min(xs)) - 1)
    x1 = min(W - 1, int(max(xs)) + 1)
    y0 = max(0, int(min(ys)) - 1)
    y1 = min(H - 1, int(max(ys)) + 1)
    cy = (min(ys) + max(ys)) / 2.0
    span = max(1.0, (max(ys) - min(ys)) / 2.0)
    for y in range(y0, y1 + 1):
        t = clamp(0.55 - 0.5 * (y - cy) / span)
        col = mix(dark, light, t) if light != dark else base
        for x in range(x0, x1 + 1):
            hits = 0
            for oy in (-0.25, 0.25):
                for ox in (-0.25, 0.25):
                    if _inside(x + ox, y + oy, pts):
                        hits += 1
            if hits:
                put(x, y, col[0], col[1], col[2], alpha * hits / 4.0)


def polyline(pts, width, base, alpha=1.0):
    """Thick round-capped polyline: tails, whiskers, stripes, handles."""
    half = width / 2.0
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = max(0, int(min(xs) - half) - 2)
    x1 = min(W - 1, int(max(xs) + half) + 2)
    y0 = max(0, int(min(ys) - half) - 2)
    y1 = min(H - 1, int(max(ys) + half) + 2)
    segs = []
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        vx, vy = bx - ax, by - ay
        segs.append((ax, ay, vx, vy, vx * vx + vy * vy))
    r, g, b = base
    for y in range(y0, y1 + 1):
        row = ROWS[y]
        for x in range(x0, x1 + 1):
            best = 1e18
            for ax, ay, vx, vy, vv in segs:
                if vv > 0.0:
                    t = ((x - ax) * vx + (y - ay) * vy) / vv
                    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
                else:
                    t = 0.0
                ex = x - (ax + vx * t)
                ey = y - (ay + vy * t)
                d2 = ex * ex + ey * ey
                if d2 < best:
                    best = d2
            dist = math.sqrt(best)
            if dist > half + 1.4:
                continue
            cov = clamp(0.5 + (half - dist) / 1.4) * alpha
            if cov <= 0.0:
                continue
            i = x * 3
            ia = 1.0 - cov
            row[i] = int(row[i] * ia + r * cov)
            row[i + 1] = int(row[i + 1] * ia + g * cov)
            row[i + 2] = int(row[i + 2] * ia + b * cov)


def arc_pts(cx, cy, rx, ry, a0, a1, steps=28):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
             cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)]


# ---------------------------------------------------------------- palette
CREAM = (255, 243, 224)
FUR_LIGHT = (255, 186, 102)
FUR = (244, 141, 55)
FUR_DARK = (203, 98, 32)
STRIPE = (176, 76, 24)
INK = (74, 42, 28)
PINK = (244, 130, 148)
TEAL_LIGHT = (96, 196, 196)
TEAL = (38, 146, 152)
TEAL_DARK = (22, 102, 112)
COFFEE_LIGHT = (146, 88, 44)
COFFEE = (96, 52, 24)
COFFEE_DARK = (58, 30, 14)


def background():
    """Warm kitchen wall, a soft window glow, and a wooden table."""
    wall_top = (255, 226, 188)
    wall_bot = (248, 196, 150)
    table_top = (196, 130, 78)
    table_bot = (140, 84, 46)
    horizon = 688
    for y in range(H):
        row = ROWS[y]
        if y < horizon:
            base = mix(wall_top, wall_bot, y / horizon)
        else:
            base = mix(table_top, table_bot,
                       (y - horizon) / (H - horizon))
        for x in range(W):
            r, g, b = base
            if y < horizon:
                # Gentle pool of daylight behind the cat.
                dx = (x - 400) / 560.0
                dy = (y - 330) / 470.0
                glow = clamp(1.0 - dx * dx - dy * dy)
                glow = glow * glow * 26.0
                r += glow
                g += glow * 0.92
                b += glow * 0.7
            else:
                # Wood grain: long soft streaks plus plank seams.
                grain = math.sin(x * 0.012 + math.sin(y * 0.11) * 2.4)
                grain += 0.6 * math.sin(x * 0.045 - y * 0.02)
                shade = grain * 7.0
                if (y - horizon) % 112 < 3:
                    shade -= 26.0
                r += shade
                g += shade * 0.72
                b += shade * 0.45
            i = x * 3
            row[i] = int(clamp(r, 0, 255))
            row[i + 1] = int(clamp(g, 0, 255))
            row[i + 2] = int(clamp(b, 0, 255))

    # Window, upper right: frame, pale sky, sun and clouds.
    rrect(828, 252, 318, 392, 26, (150, 96, 58),
          light=(178, 120, 74), dark=(118, 70, 40))
    rrect(828, 252, 282, 356, 18, (196, 230, 238),
          light=(232, 248, 248), dark=(158, 204, 220))
    ellipse(902, 158, 44, 44, (255, 214, 110),
            light=(255, 238, 170), dark=(248, 188, 80))
    ellipse(762, 196, 62, 24, (255, 255, 252), alpha=0.9)
    ellipse(806, 182, 44, 20, (255, 255, 252), alpha=0.9)
    ellipse(884, 330, 70, 24, (255, 255, 252), alpha=0.75)
    rrect(828, 252, 16, 356, 6, (150, 96, 58))
    rrect(828, 252, 282, 16, 6, (150, 96, 58))
    # Table edge highlight where wall meets wood.
    rrect(512, horizon + 4, W, 10, 4, (222, 160, 104), alpha=0.8)


def cat():
    """A ginger tabby sitting up very straight, denying everything."""
    # Soft contact shadow.
    ellipse(392, 962, 300, 52, (90, 48, 24), alpha=0.34)
    ellipse(392, 950, 240, 40, (90, 48, 24), alpha=0.25)

    # Haunches and seated body.
    ellipse(212, 848, 118, 138, FUR, light=FUR_LIGHT, dark=FUR_DARK)
    ellipse(572, 848, 118, 138, FUR, light=FUR_LIGHT, dark=FUR_DARK)
    ellipse(392, 712, 238, 282, FUR, light=FUR_LIGHT, dark=FUR_DARK)
    # Side tabby stripes.
    for sx, flip in ((196, 1), (588, -1)):
        for k in range(3):
            yy = 640 + k * 74
            polyline(arc_pts(sx, yy, 52, 30,
                             -0.5 * flip, 0.9 * flip, 12),
                      15, STRIPE, alpha=0.45)
    # Cream chest and belly.
    ellipse(392, 768, 142, 196, CREAM,
            light=(255, 250, 238), dark=(240, 216, 182))

    # Front legs: straight, polite, side by side.
    for lx in (316, 468):
        rrect(lx, 812, 104, 308, 50, FUR_DARK)
        rrect(lx, 806, 94, 300, 46, FUR,
              light=FUR_LIGHT, dark=FUR_DARK)
        polyline([(lx - 26, 716), (lx - 30, 760)], 11,
                 STRIPE, alpha=0.4)
        polyline([(lx + 26, 716), (lx + 30, 760)], 11,
                 STRIPE, alpha=0.4)

    # Tail curled neatly around the front paws.
    tail = arc_pts(392, 884, 268, 104, math.pi * 0.96,
                   math.pi * 0.04, 40)
    polyline(tail, 64, FUR_DARK)
    polyline([(x, y - 6) for x, y in tail], 54, FUR)
    for k in range(1, 7):
        px, py = tail[k * 5]
        polyline([(px - 8, py - 26), (px + 6, py + 22)], 15,
                  STRIPE, alpha=0.55)
    tip = tail[-6:]
    polyline([(x, y - 6) for x, y in tip], 54, CREAM)

    # Paws resting on the tail, toes suggested with two short lines.
    for lx in (316, 468):
        ellipse(lx, 948, 64, 40, CREAM,
                light=(255, 250, 238), dark=(232, 204, 168))
        polyline([(lx - 20, 924), (lx - 20, 950)], 5, INK, alpha=0.45)
        polyline([(lx + 20, 924), (lx + 20, 950)], 5, INK, alpha=0.45)

    # Ears, upright and alert.
    polygon([(228, 292), (252, 92), (392, 196)], FUR,
            light=FUR_LIGHT, dark=FUR_DARK)
    polygon([(556, 292), (532, 92), (392, 196)], FUR,
            light=FUR_LIGHT, dark=FUR_DARK)
    polygon([(268, 252), (282, 142), (356, 202)], PINK,
            light=(255, 176, 188), dark=(226, 104, 128))
    polygon([(516, 252), (502, 142), (428, 202)], PINK,
            light=(255, 176, 188), dark=(226, 104, 128))

    # Head: big, round, impossible to ignore.
    ellipse(392, 348, 218, 192, FUR, light=FUR_LIGHT, dark=FUR_DARK)
    # Cheek fluff.
    polygon([(196, 392), (150, 452), (224, 470)], FUR,
            light=FUR_LIGHT, dark=FUR_DARK)
    polygon([(588, 392), (634, 452), (560, 470)], FUR,
            light=FUR_LIGHT, dark=FUR_DARK)
    # Forehead tabby stripes.
    for sx, lean in ((322, -8), (392, 0), (462, 8)):
        polyline([(sx, 176), (sx + lean, 216), (sx + lean, 248)],
                  16, STRIPE, alpha=0.55)
    for sx, flip in ((222, 1), (562, -1)):
        polyline([(sx, 360), (sx + 44 * flip, 374)], 13,
                  STRIPE, alpha=0.45)
        polyline([(sx + 6 * flip, 412), (sx + 48 * flip, 418)], 13,
                  STRIPE, alpha=0.4)

    # Cream muzzle.
    ellipse(392, 458, 112, 74, CREAM,
            light=(255, 250, 238), dark=(240, 216, 182))

    # Raised innocent brows.
    polyline(arc_pts(306, 292, 62, 34, math.pi * 1.12,
                     math.pi * 1.88, 16), 11, INK, alpha=0.75)
    polyline(arc_pts(478, 292, 62, 34, math.pi * 1.12,
                     math.pi * 1.88, 16), 11, INK, alpha=0.75)

    # Enormous round eyes, glancing away from the mug (to the left).
    for ex in (306, 478):
        ellipse(ex, 362, 66, 76, INK)
        ellipse(ex, 362, 59, 69, (255, 252, 244),
                light=(255, 255, 255), dark=(232, 222, 204))
        ellipse(ex - 13, 356, 40, 50, (96, 160, 92),
                light=(150, 204, 128), dark=(52, 110, 64))
        ellipse(ex - 15, 356, 27, 40, (26, 20, 18))
        ellipse(ex - 28, 332, 13, 17, (255, 255, 255))
        ellipse(ex - 2, 384, 7, 9, (255, 255, 255), alpha=0.9)

    # Pink nose and a tiny, flat, blameless mouth.
    ellipse(392, 440, 27, 17, PINK,
            light=(255, 176, 188), dark=(222, 100, 124))
    ellipse(382, 434, 9, 5, (255, 255, 255), alpha=0.75)
    polyline([(392, 457), (392, 472)], 6, INK, alpha=0.8)
    polyline(arc_pts(370, 470, 23, 15, math.pi * 0.08,
                     math.pi * 0.92, 12), 6, INK, alpha=0.8)
    polyline(arc_pts(414, 470, 23, 15, math.pi * 0.08,
                     math.pi * 0.92, 12), 6, INK, alpha=0.8)

    # Blush and whiskers.
    ellipse(252, 452, 44, 24, PINK, alpha=0.38)
    ellipse(532, 452, 44, 24, PINK, alpha=0.38)
    for flip in (-1, 1):
        for k, droop in enumerate((-16, 2, 20)):
            x0 = 392 + flip * 58
            y0 = 442 + k * 16
            polyline([(x0, y0),
                      (392 + flip * 150, y0 + droop * 0.4),
                      (392 + flip * 238, y0 + droop)],
                     4, (255, 252, 244), alpha=0.85)


def mug_and_spill():
    """The evidence: a toppled mug and a glossy coffee lake."""
    # Shadow, then the spill spreading across the table.
    ellipse(812, 940, 238, 46, (90, 48, 24), alpha=0.32)
    ellipse(768, 946, 268, 74, COFFEE,
            light=COFFEE_LIGHT, dark=COFFEE_DARK)
    ellipse(640, 918, 142, 50, COFFEE,
            light=COFFEE_LIGHT, dark=COFFEE_DARK)
    ellipse(884, 916, 150, 46, COFFEE,
            light=COFFEE_LIGHT, dark=COFFEE_DARK)
    ellipse(606, 962, 96, 30, COFFEE,
            light=COFFEE_LIGHT, dark=COFFEE_DARK)
    # Glossy reflections on the puddle.
    ellipse(700, 928, 150, 20, (232, 184, 128), alpha=0.5, rot=-0.05)
    ellipse(862, 958, 96, 14, (232, 184, 128), alpha=0.42, rot=0.04)
    ellipse(604, 902, 62, 11, (255, 226, 178), alpha=0.55, rot=-0.08)
    # Droplets flung clear of the main pool.
    for dx, dy, dr in ((512, 902, 12), (540, 872, 9), (972, 884, 12),
                       (946, 982, 15), (664, 856, 8), (498, 988, 10)):
        ellipse(dx, dy, dr, dr * 0.72, COFFEE,
                light=COFFEE_LIGHT, dark=COFFEE_DARK)
        ellipse(dx - dr * 0.3, dy - dr * 0.25, dr * 0.32,
                 dr * 0.2, (255, 226, 178), alpha=0.7)
    # Two small coffee paw prints wandering away from the scene.
    for px, py, rot in ((622, 848, -0.4), (652, 802, -0.25)):
        ellipse(px, py, 17, 13, COFFEE_DARK, alpha=0.72, rot=rot)
        for ox, oy in ((-16, -14), (0, -19), (16, -14)):
            ellipse(px + ox, py + oy, 6, 8, COFFEE_DARK, alpha=0.72)

    # Handle, sticking up now that the mug lies on its side.
    handle = arc_pts(888, 764, 64, 64, math.pi, math.pi * 2.0, 30)
    polyline(handle, 30, TEAL_DARK)
    polyline(handle, 20, TEAL)

    # Mug body on its side, mouth facing the viewer-left.
    rrect(836, 832, 268, 190, 42, TEAL,
          light=TEAL_LIGHT, dark=TEAL_DARK)
    rrect(912, 832, 40, 168, 16, CREAM,
          light=(255, 250, 238), dark=(232, 204, 168))
    ellipse(820, 786, 104, 26, (255, 255, 255), alpha=0.34, rot=-0.06)
    ellipse(806, 898, 92, 18, TEAL_DARK, alpha=0.35, rot=0.03)
    # Rim and the dark coffee still clinging inside the mouth.
    ellipse(708, 832, 52, 96, CREAM,
            light=(255, 250, 238), dark=(224, 196, 158))
    ellipse(706, 832, 40, 82, TEAL_DARK)
    ellipse(704, 838, 32, 70, COFFEE,
            light=COFFEE_LIGHT, dark=COFFEE_DARK)
    ellipse(694, 798, 10, 30, (255, 226, 178), alpha=0.55, rot=0.1)
    # A last drip escaping the rim into the puddle.
    polyline([(692, 896), (682, 934)], 15, COFFEE)
    ellipse(680, 946, 15, 11, COFFEE,
            light=COFFEE_LIGHT, dark=COFFEE_DARK)


def vignette():
    """Soft darkened corners to keep the eye on the culprit."""
    for y in range(H):
        row = ROWS[y]
        dy = (y - 512) / 760.0
        for x in range(W):
            dx = (x - 512) / 760.0
            d = dx * dx + dy * dy
            if d < 0.55:
                continue
            f = 1.0 - 0.20 * clamp((d - 0.55) / 0.75)
            i = x * 3
            row[i] = int(row[i] * f)
            row[i + 1] = int(row[i + 1] * f)
            row[i + 2] = int(row[i + 2] * f)


def write_png(path):
    raw = bytearray()
    for row in ROWS:
        raw.append(0)
        raw.extend(row)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR",
                 struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    background()
    cat()
    mug_and_spill()
    vignette()
    write_png(os.environ.get("ENTRY_OUTPUT", "/output/entry.png"))


if __name__ == "__main__":
    main()

