#!/usr/bin/env python3
"""One image: a friendly robot proudly presenting a hilariously lopsided loaf.

Stdlib-only programmatic renderer (zlib + struct PNG encoder).
Draws at 2x and box-downsamples for anti-aliasing. Writes /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
px = bytearray(W * H * 3)


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


# palette
CREAM = C("FFF3DC"); WALL = C("F7DFB8"); TILE = C("F2CFA0")
FLOOR = C("B5713F"); FLOOR2 = C("9C5C30")
TEAL = C("2E8C8C"); TEAL_D = C("1F6666"); MINT = C("8FD8CB")
FACE = C("FFF8E8"); INK = C("2B2118"); WHITE = C("FFFFFF")
PINK = C("FF9D9D"); RED = C("D94F3D"); GOLD = C("E8A33D")
BREAD = C("D9822B"); BREAD_D = C("A85A16"); BREAD_L = C("F2B95C")
CRUST = C("8A4A12"); BROWN = C("5C3A21"); STEEL = C("9AA5AD")
STEEL_D = C("5E6A72"); FLOUR = C("FFFFFF"); SHADOW = C("E3C491")


def setp(x, y, col):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(col)


def rect(x, y, w, h, col):
    x, y, w, h = int(x * S), int(y * S), int(w * S), int(h * S)
    row = bytes(col) * max(0, min(w, W - x))
    for yy in range(max(0, y), min(H, y + h)):
        i = (yy * W + max(0, x)) * 3
        px[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, col):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for yy in range(max(0, int(cy - ry)), min(H, int(cy + ry) + 1)):
        t = (yy - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = max(0, int(cx - dx)), min(W, int(cx + dx))
        i = (yy * W + x0) * 3
        px[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def line(x0, y0, x1, y1, w, col):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * S))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(max(0, int(min(ys) * S)), min(H, int(max(ys) * S) + 1)):
        y = yy / S
        xs = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
        xs.sort()
        for a, b in zip(xs[::2], xs[1::2]):
            x0, x1 = max(0, int(a * S)), min(W, int(b * S))
            i = (yy * W + x0) * 3
            px[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)


def arc(cx, cy, r, a0, a1, w, col):
    steps = max(8, int(abs(a1 - a0) * r * S / 4))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), w / 2, col)


# 5x7 bitmap font (only glyphs we use)
FONT = {
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    " ": ["....."] * 7,
}


def text(s, cx, y, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        g = FONT[ch]
        for gy, row in enumerate(g):
            for gx, bit in enumerate(row):
                if bit == "#":
                    rect(x + gx * scale, y + gy * scale, scale, scale, col)
        x += 6 * scale
    return w


def flour_puff(cx, cy, r):
    for dx, dy, rr in ((-0.55, 0.15, 0.55), (0, -0.25, 0.75),
                       (0.55, 0.15, 0.55), (0, 0.25, 0.65)):
        circle(cx + dx * r, cy + dy * r, rr * r, FLOUR)


def splat(cx, cy, r, col=FLOUR):
    # irregular flour blob: clustered overlapping circles, not radial dots
    seed = int(cx * 7 + cy * 13)
    for i in range(7):
        a = (seed * (i + 3) * 47) % 360
        d = r * (0.35 + ((seed >> i) % 5) * 0.16)
        rad = math.radians(a)
        circle(cx + d * math.cos(rad), cy + d * 0.72 * math.sin(rad),
               r * (0.42 + ((seed >> (i + 2)) % 4) * 0.13), col)
    circle(cx, cy, r * 0.72, col)


def kitchen():
    rect(0, 0, 1024, 1024, WALL)
    # wall tiles
    for x in range(0, 1024, 128):
        rect(x, 120, 4, 640, TILE)
    for y in range(120, 780, 128):
        rect(0, y, 1024, 4, TILE)
    # floor
    rect(0, 800, 1024, 224, FLOOR)
    for x in range(-200, 1200, 170):
        line(x, 1024, x + 90, 800, 5, FLOOR2)
    rect(0, 792, 1024, 12, FLOOR2)
    # window left with sun
    rrect(36, 168, 196, 220, 18, BROWN)
    rrect(52, 184, 164, 188, 12, C("BFE6F2"))
    circle(96, 232, 30, GOLD)
    ellipse(168, 250, 42, 20, WHITE)
    ellipse(120, 322, 56, 24, C("8FCB7A"))
    rect(128, 184, 8, 188, BROWN)
    rect(52, 272, 164, 8, BROWN)
    # shelf right with jars (below the speech bubble)
    rect(748, 404, 244, 14, BROWN)
    for x, col, h in ((772, RED, 70), (840, TEAL, 88), (912, GOLD, 62)):
        rrect(x, 404 - h, 46, h, 10, col)
        rect(x + 6, 404 - h - 14, 34, 16, BROWN)
        rrect(x + 9, 404 - h + 20, 28, 26, 5, CREAM)
    # oven right, warm glow low in the window
    rrect(806, 470, 190, 322, 20, STEEL_D)
    rrect(826, 520, 150, 170, 14, INK)
    rrect(842, 540, 118, 130, 10, C("3A2A1A"))
    rrect(852, 622, 98, 38, 16, C("FF8C3A"))
    rrect(868, 634, 66, 20, 10, GOLD)
    rect(826, 496, 150, 10, STEEL)
    for i in range(4):
        circle(846 + i * 38, 492, 11, INK)


def counter_props():
    # mixing bowl bottom-left, flour spilling
    ellipse(150, 884, 118, 34, SHADOW)
    poly([(52, 806), (248, 806), (214, 892), (86, 892)], RED)
    ellipse(150, 806, 98, 26, C("B23A2A"))
    ellipse(150, 800, 82, 20, FLOUR)
    flour_puff(150, 782, 34)
    line(120, 796, 66, 720, 13, BROWN)           # spoon handle, away from mitt
    ellipse(60, 710, 20, 13, STEEL)
    splat(300, 916, 20)
    splat(92, 950, 15)
    # rolling pin bottom-right
    line(742, 946, 948, 906, 44, C("D9A05B"))
    line(742, 946, 700, 954, 18, BROWN)
    line(948, 906, 992, 898, 18, BROWN)
    splat(846, 968, 17)


def robot():
    ellipse(430, 946, 240, 34, SHADOW)
    # legs + feet (floury footprints lead away)
    rect(356, 812, 42, 92, TEAL_D)
    rect(466, 812, 42, 92, TEAL_D)
    ellipse(364, 918, 58, 24, RED)
    ellipse(512, 918, 58, 24, RED)
    ellipse(364, 908, 40, 13, FLOUR)
    for x, y, r in ((250, 962, 17), (330, 986, 15), (590, 972, 16), (668, 992, 13)):
        ellipse(x, y, r * 1.5, r * 0.62, FLOUR)
    # body
    rrect(272, 472, 320, 360, 92, TEAL)
    rrect(272, 472, 320, 360, 92, TEAL)
    ellipse(352, 560, 52, 110, MINT)            # belly sheen
    # apron
    poly([(338, 540), (526, 540), (556, 812), (308, 812)], WHITE)
    rect(338, 528, 188, 26, C("F1E4C8"))
    rrect(386, 700, 92, 76, 12, C("F1E4C8"))    # pocket
    splat(352, 640, 19)                          # flour on apron
    splat(512, 770, 15)
    splat(470, 606, 11)
    # little heart on apron
    circle(416, 638, 17, RED); circle(448, 638, 17, RED)
    poly([(401, 646), (463, 646), (432, 686)], RED)
    # neck + head
    rect(404, 440, 56, 44, STEEL_D)
    circle(268, 384, 34, RED)                    # ear caps
    circle(596, 384, 34, RED)
    circle(268, 384, 17, GOLD)
    circle(596, 384, 17, GOLD)
    rrect(272, 252, 320, 238, 96, TEAL)
    rrect(302, 282, 260, 178, 78, FACE)          # face screen
    # eyes: huge, glancing proudly down-right at the loaf
    for cx in (378, 486):
        ellipse(cx, 362, 42, 52, WHITE)
        ellipse(cx, 362, 42, 52, WHITE)
        circle(cx + 13, 378, 21, INK)
        circle(cx + 20, 370, 7, WHITE)
    arc(378, 330, 46, math.radians(200), math.radians(320), 9, INK)  # brows up
    arc(486, 330, 46, math.radians(220), math.radians(340), 9, INK)
    circle(340, 424, 24, PINK)                   # cheeks
    circle(524, 424, 24, PINK)
    arc(432, 408, 40, math.radians(25), math.radians(155), 10, INK)   # grin
    splat(522, 322, 13)                          # flour smudge on face
    splat(330, 300, 9)
    # chef hat, slightly askew, dusted with flour
    rrect(318, 196, 228, 66, 26, WHITE)
    flour_puff(356, 190, 62)
    flour_puff(432, 158, 76)
    flour_puff(510, 192, 58)
    rect(318, 240, 228, 12, C("E8DCC2"))
    splat(470, 140, 12)
    circle(418, 222, 13, RED); circle(446, 222, 13, RED)   # heart on hat band
    poly([(407, 228), (457, 228), (432, 256)], RED)
    # antenna poking through the hat, star tip
    line(432, 120, 432, 74, 9, STEEL_D)
    circle(432, 62, 17, GOLD)
    circle(432, 62, 8, C("FFF0B8"))
    # arms reaching forward to the tray (drawn before tray)
    line(300, 560, 252, 676, 52, TEAL)
    line(566, 560, 742, 640, 52, TEAL)
    splat(282, 616, 14)


def loaf_shape(dy, grow, col):
    poly([(330 - grow, 700 + dy), (352 - grow, 586 + dy), (452, 512 - grow + dy),
          (586, 540 - grow + dy), (726, 622 + dy), (806 + grow, 684 + dy),
          (812 + grow, 712 + dy), (340 - grow, 726 + dy)], col)
    ellipse(452, 606 + dy, 128 + grow, 104 + grow, col)   # the heroic bulge
    ellipse(648, 624 + dy, 104 + grow, 66 + grow, col)    # smaller second hump
    ellipse(660, 650 + dy, 118 + grow, 52 + grow, col)


def bread_and_tray():
    # THE LOAF: hilariously lopsided — giant bulge left, sad flat tail right
    ellipse(560, 726, 268, 30, SHADOW)
    loaf_shape(6, 9, CRUST)                      # dark crust outline
    loaf_shape(0, 0, BREAD)
    ellipse(452, 580, 104, 78, BREAD_L)
    ellipse(786, 692, 52, 26, BREAD_D)           # deflated tail tip
    poly([(340, 700), (812, 688), (812, 716), (340, 728)], BREAD_D)  # base crust
    # cut face at the tail: pale sourdough crumb with holes
    ellipse(792, 678, 34, 30, CREAM)
    for x, y, r in ((782, 668, 6), (800, 682, 8), (786, 690, 5)):
        circle(x, y, r, C("E3C491"))
    # scoring slashes on the bulge (wonky, uneven, cream-filled)
    for x, y, ln in ((384, 552, 66), (462, 530, 84), (546, 560, 54), (628, 610, 40)):
        line(x, y + 20, x + ln, y - 14, 19, CRUST)
        line(x, y + 20, x + ln, y - 14, 11, CREAM)
    splat(420, 502, 15)                          # flour dusting on top
    splat(566, 544, 11)
    splat(706, 630, 9)
    # wavy steam ribbons rising off the crust
    for x0, top in ((486, 448), (596, 452), (706, 512)):
        pts = [(x0 + 16 * math.sin((y - top) / 26), y)
               for y in range(top, top + 92, 8)]
        for a, b in zip(pts, pts[1:]):
            line(a[0], a[1], b[0], b[1], 11, WHITE)
    # tilted tray under it all
    poly([(268, 726), (884, 700), (856, 748), (300, 776)], STEEL_D)
    poly([(268, 726), (884, 700), (876, 720), (282, 748)], STEEL)
    # oven-mitt hands gripping the tray
    ellipse(262, 728, 44, 36, RED)
    ellipse(884, 706, 44, 36, RED)
    ellipse(262, 716, 30, 18, C("F0765F"))
    ellipse(884, 694, 30, 18, C("F0765F"))
    splat(262, 740, 10)
    # flour burst where the loaf landed
    flour_puff(318, 700, 30)
    flour_puff(838, 668, 26)


def speech():
    poly([(716, 252), (640, 330), (770, 282)], WHITE)   # tail toward robot
    rrect(688, 116, 322, 172, 42, BROWN)
    rrect(700, 128, 298, 148, 34, WHITE)
    text("I MADE", 849, 146, 8, INK)
    text("THIS!", 849, 214, 8, RED)


def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = r0 + W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * 3072:(y + 1) * 3072] for y in range(1024))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    kitchen()
    robot()
    bread_and_tray()
    counter_props()
    speech()
    # drifting flour motes
    for x, y, r in ((180, 520, 9), (660, 330, 8), (120, 660, 7),
                    (940, 420, 8), (620, 180, 7), (240, 300, 6)):
        circle(x, y, r, FLOUR)
    rgb = downsample()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        write_png(out, rgb)
    except OSError:
        write_png("entry.png", rgb)


if __name__ == "__main__":
    main()

