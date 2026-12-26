#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A focused octopus chef runs a busy ramen counter with all eight arms at
once: ladling broth, lifting noodles, chopping scallions, sliding a bowl
out, flipping a wok, seasoning, chopsticking an egg and ringing the bell.

Pure Python standard library, fully deterministic. Draws at 2x on its own
raster canvas, box-downsamples, and writes a 1024x1024 PNG to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024 * SS
px = bytearray(W * H * 3)

# --- palette: warm lamplit kitchen, coral chef, teal shadows -------------
INK = (46, 30, 38)
WALL = (58, 74, 82)
WALL_D = (44, 58, 68)
GLOW = (255, 196, 110)
LANTERN = (255, 170, 84)
LANTERN_L = (255, 214, 140)
WOOD = (146, 92, 54)
WOOD_D = (112, 66, 38)
WOOD_L = (182, 122, 72)
COUNTER = (120, 72, 42)
COUNTER_L = (166, 106, 60)
OCTO = (240, 110, 92)
OCTO_D = (205, 76, 70)
OCTO_L = (255, 150, 124)
SUCKER = (255, 205, 180)
CREAM = (255, 244, 220)
WHITE = (255, 252, 246)
RED = (206, 52, 52)
RED_D = (168, 36, 44)
BROTH = (248, 178, 84)
BROTH_L = (255, 208, 120)
NOODLE = (255, 224, 150)
NOODLE_D = (238, 196, 110)
STEEL = (150, 162, 176)
STEEL_D = (96, 108, 126)
STEEL_L = (196, 208, 220)
GREEN = (96, 186, 104)
GREEN_D = (58, 140, 76)
TEAL = (44, 138, 140)
TEAL_D = (30, 104, 110)
PINK = (250, 160, 150)
FLAME = (255, 140, 52)
FLAME_L = (255, 206, 92)
STEAM = (255, 250, 238)


def span(y, x0, x1, c, a=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if a >= 255:
        px[i:i + n * 3] = bytes(c) * n
    else:
        inv = 255 - a
        for k in range(n):
            j = i + k * 3
            px[j] = (c[0] * a + px[j] * inv) // 255
            px[j + 1] = (c[1] * a + px[j + 1] * inv) // 255
            px[j + 2] = (c[2] * a + px[j + 2] * inv) // 255


def rect(x, y, w, h, c, a=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, int(x * SS), int((x + w) * SS) - 1, c, a)


def ellipse(cx, cy, rx, ry, c, rot=0.0, a=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2) + 2
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2) + 2
    qa = (cr / rx) ** 2 + (sr / ry) ** 2
    for yy in range(int(cy - exty), int(cy + exty) + 1):
        dy = yy - cy
        qb = 2 * dy * cr * sr * (1 / rx ** 2 - 1 / ry ** 2)
        qc = (sr * dy / rx) ** 2 + (cr * dy / ry) ** 2 - 1
        disc = qb * qb - 4 * qa * qc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        span(yy, int(cx + (-qb - sq) / (2 * qa)),
             int(cx + (-qb + sq) / (2 * qa)), c, a)


def circle(cx, cy, r, c, a=255):
    ellipse(cx, cy, r, r, c, 0.0, a)


def poly(pts, c, a=255):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, int(nodes[i]), int(nodes[i + 1]), c, a)


def bez(p0, p1, p2, t):
    return ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
            (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])


def stroke(pts, w0, w1, c, a=255):
    """Tapered stroke along a quadratic bezier (3 pts) or a segment."""
    if len(pts) == 2:
        pts = [pts[0], ((pts[0][0] + pts[1][0]) / 2,
                        (pts[0][1] + pts[1][1]) / 2), pts[1]]
    steps = 90
    for i in range(steps + 1):
        t = i / steps
        x, y = bez(pts[0], pts[1], pts[2], t)
        circle(x, y, (w0 + (w1 - w0) * t) / 2, c, a)


def line(x0, y0, x1, y1, w, c, a=255):
    stroke([(x0, y0), (x1, y1)], w, w, c, a)


def rrect(x, y, w, h, r, c, a=255):
    rect(x + r, y, w - 2 * r, h, c, a)
    rect(x, y + r, w, h - 2 * r, c, a)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        circle(cx, cy, r, c, a)


def arm(pts, w0=64, w1=30):
    """One octopus arm: dark underlay, coral body, pale suckers, curled tip."""
    stroke(pts, w0 + 12, w1 + 12, OCTO_D)
    stroke(pts, w0, w1, OCTO)
    stroke([(pts[0][0], pts[0][1] - w0 * 0.18),
            (pts[1][0], pts[1][1] - w0 * 0.18),
            (pts[2][0], pts[2][1] - w1 * 0.2)], w0 * 0.42, w1 * 0.42, OCTO_L)
    for t in (0.34, 0.52, 0.7, 0.86):
        x, y = bez(pts[0], pts[1], pts[2], t)
        r = (w0 + (w1 - w0) * t) * 0.16
        circle(x, y + (w0 + (w1 - w0) * t) * 0.22, r, SUCKER)
    tip = pts[2]
    circle(tip[0], tip[1], w1 / 2 + 2, OCTO)


def steam(cx, cy, s=1.0, n=3):
    for i in range(n):
        x = cx + (i - (n - 1) / 2) * 44 * s
        pts = [(x, cy), (x - 26 * s, cy - 52 * s), (x + 8 * s, cy - 104 * s)]
        stroke(pts, 13 * s, 19 * s, STEAM, a=105)
        stroke([(x + 8 * s, cy - 96 * s), (x + 34 * s, cy - 138 * s),
                (x + 6 * s, cy - 176 * s)], 18 * s, 12 * s, STEAM, a=80)


def bowl(cx, cy, r, body=TEAL, body_d=TEAL_D):
    """A steaming ramen bowl seen slightly from above."""
    ellipse(cx, cy + r * 0.52, r * 0.42, r * 0.16, body_d)          # foot
    poly([(cx - r, cy), (cx + r, cy), (cx + r * 0.62, cy + r * 0.62),
          (cx - r * 0.62, cy + r * 0.62)], body)
    ellipse(cx, cy + r * 0.30, r * 0.80, r * 0.34, body)
    ellipse(cx, cy, r, r * 0.34, body_d)                            # rim
    ellipse(cx, cy, r * 0.90, r * 0.28, BROTH)                      # soup
    ellipse(cx - r * 0.25, cy - r * 0.04, r * 0.45, r * 0.14, BROTH_L)
    for dx, dy, rr in [(-0.45, 0.02, 0.16), (0.1, 0.08, 0.19),
                       (0.5, -0.02, 0.14), (-0.05, -0.10, 0.15)]:
        ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.42, NOODLE)
    # narutomaki swirl + scallion + egg half
    circle(cx + r * 0.42, cy - r * 0.05, r * 0.17, WHITE)
    circle(cx + r * 0.42, cy - r * 0.05, r * 0.10, PINK)
    circle(cx + r * 0.42, cy - r * 0.05, r * 0.045, WHITE)
    ellipse(cx - r * 0.48, cy - r * 0.06, r * 0.20, r * 0.13, WHITE)
    circle(cx - r * 0.48, cy - r * 0.08, r * 0.09, FLAME_L)
    for dx, dy in [(-0.15, 0.10), (0.22, 0.12), (-0.62, 0.06), (0.68, 0.05)]:
        circle(cx + dx * r, cy + dy * r, r * 0.055, GREEN)
        circle(cx + dx * r, cy + dy * r, r * 0.028, GREEN_D)
    # red stripe on the bowl wall
    stroke([(cx - r * 0.86, cy + r * 0.22), (cx, cy + r * 0.42),
            (cx + r * 0.86, cy + r * 0.22)], r * 0.09, r * 0.09, RED)


def lantern(cx, cy, r):
    for k in range(5, 0, -1):                                       # glow
        circle(cx, cy, r * (1 + k * 0.55), GLOW, a=16)
    line(cx, 0, cx, cy - r, 5, INK)
    ellipse(cx, cy, r * 0.82, r, LANTERN)
    ellipse(cx, cy, r * 0.55, r * 0.92, LANTERN_L)
    for t in (-0.62, -0.3, 0.0, 0.3, 0.62):                         # ribs
        stroke([(cx - r * 0.82, cy + t * r), (cx, cy + t * r * 1.18),
                (cx + r * 0.82, cy + t * r)], 4, 4, (214, 118, 58))
    rrect(cx - r * 0.3, cy - r - 12, r * 0.6, 16, 6, RED_D)
    rrect(cx - r * 0.3, cy + r - 4, r * 0.6, 16, 6, RED_D)
    line(cx, cy + r + 10, cx, cy + r + 44, 5, RED)
    circle(cx, cy + r + 50, 8, RED)


def scene():
    # ---- room: deep teal wall, warm halo behind the chef ------------------
    rect(0, 0, 1024, 1024, WALL)
    for i in range(8):
        if i % 2 == 0:
            rect(i * 128, 0, 64, 1024, WALL_D)
    for k in range(9, 0, -1):
        ellipse(512, 470, 120 + k * 62, 110 + k * 56, GLOW, a=8)
    # noren curtain across the top
    rect(0, 0, 1024, 34, WOOD_D)
    for i in range(5):
        x = 24 + i * 202
        rrect(x, 30, 178, 118, 10, TEAL_D)
        rrect(x, 30, 178, 104, 10, TEAL)
        poly([(x + 55, 78), (x + 123, 78), (x + 108, 108), (x + 70, 108)], CREAM)
        ellipse(x + 89, 78, 34, 9, CREAM)
        stroke([(x + 76, 62), (x + 68, 48), (x + 78, 36)], 6, 6, CREAM)
        stroke([(x + 102, 62), (x + 94, 48), (x + 104, 36)], 6, 6, CREAM)
    lantern(118, 238, 52)
    lantern(906, 238, 52)
    lantern(512, 196, 40)

    # back shelves with stacked bowls and jars
    for sx in (36, 788):
        rect(sx, 430, 200, 16, WOOD_D)
        rect(sx, 446, 200, 8, WOOD)
        for i in range(3):
            jx = sx + 36 + i * 62
            rrect(jx - 20, 356, 40, 58, 9, (222, 196, 160))
            rect(jx - 20, 356, 40, 14, RED_D if i % 2 else TEAL_D)
            circle(jx, 390, 10, [GREEN, FLAME, RED][i])

    # ---- the eight arms (behind the body, tips reaching their jobs) -------
    # 1 top-left: ladle over the big pot
    arm([(420, 430), (300, 300), (196, 330)], 62, 28)
    # 2 left: noodle strainer lifted high, noodles draping
    arm([(400, 500), (238, 452), (150, 540)], 64, 30)
    # 3 lower-left: knife over the chopping board
    arm([(410, 590), (286, 640), (232, 726)], 62, 28)
    # 5 top-right: flipping the wok
    arm([(604, 430), (724, 300), (828, 332)], 62, 28)
    # 6 right: seasoning shaker over a bowl
    arm([(624, 500), (786, 452), (874, 540)], 64, 30)
    # 7 lower-right: chopsticks lifting noodles + egg
    arm([(614, 590), (738, 640), (792, 726)], 62, 28)

    # ---- body -------------------------------------------------------------
    ellipse(512, 560, 196, 190, OCTO_D)
    ellipse(512, 548, 188, 184, OCTO)
    ellipse(512, 470, 160, 140, OCTO_L)
    ellipse(512, 520, 150, 132, OCTO)
    for cx, cy, r in [(420, 640, 16), (604, 640, 16), (512, 676, 18),
                      (452, 690, 13), (572, 690, 13)]:              # spots
        circle(cx, cy, r, OCTO_D, a=110)
    # little apron
    poly([(420, 612), (604, 612), (632, 760), (392, 760)], CREAM)
    poly([(420, 612), (604, 612), (612, 660), (412, 660)], WHITE)
    line(420, 612, 392, 760, 7, (226, 206, 176))
    line(604, 612, 632, 760, 7, (226, 206, 176))
    poly([(392, 716), (338, 692), (344, 742)], RED)                 # waist tie
    poly([(632, 716), (686, 692), (680, 742)], RED)
    rrect(462, 688, 100, 56, 12, (240, 226, 198))                   # pocket
    circle(512, 716, 17, RED)                                       # pocket swirl
    circle(512, 716, 10, CREAM)
    circle(512, 716, 5, RED)

    # hachimaki headband with flying knot tails
    stroke([(646, 348), (714, 356), (750, 408)], 32, 24, WHITE)
    stroke([(646, 376), (702, 402), (726, 452)], 28, 20, CREAM)
    circle(750, 408, 12, RED)
    circle(726, 452, 10, RED)
    stroke([(380, 372), (512, 316), (644, 372)], 58, 58, WHITE)
    stroke([(380, 380), (512, 326), (644, 380)], 58, 58, WHITE)
    stroke([(392, 362), (512, 308), (632, 362)], 16, 16, RED)
    circle(512, 330, 27, RED)                                       # rising disc
    circle(512, 330, 27, RED)
    ellipse(512, 322, 20, 12, (232, 96, 88))

    # face: focused, eyes locked on the pot, determined brows
    for cx in (448, 576):
        ellipse(cx, 470, 42, 48, WHITE)
        circle(cx - 12, 486, 21, INK)
        circle(cx - 19, 478, 7, WHITE)
        circle(cx - 4, 496, 4, WHITE)
    stroke([(402, 412), (448, 428), (494, 420)], 15, 15, INK)       # brow L
    stroke([(530, 420), (576, 428), (622, 412)], 15, 15, INK)       # brow R
    ellipse(398, 548, 34, 20, PINK, 0.25)                           # blush
    ellipse(626, 548, 34, 20, PINK, -0.25)
    ellipse(512, 558, 27, 18, INK)                                  # effort mouth
    ellipse(512, 562, 18, 10, (150, 64, 70))
    rect(490, 542, 44, 10, WHITE)                                   # gritted teeth
    # sweat drops flying off: this chef is WORKING
    for cx, cy, s in [(352, 420, 1.0), (676, 404, 1.15), (330, 500, 0.8)]:
        poly([(cx, cy - 26 * s), (cx + 15 * s, cy + 8 * s),
              (cx - 15 * s, cy + 8 * s)], (140, 210, 240))
        circle(cx, cy + 8 * s, 15 * s, (140, 210, 240))
        circle(cx - 5 * s, cy + 4 * s, 5 * s, WHITE)

    # ---- counter ----------------------------------------------------------
    rect(0, 776, 1024, 248, COUNTER)
    rect(0, 776, 1024, 26, COUNTER_L)
    rect(0, 802, 1024, 8, WOOD_D)
    for i in range(6):
        rect(0, 838 + i * 34, 1024, 5, WOOD_D)
    for x in (128, 384, 640, 896):
        rect(x, 810, 7, 214, WOOD_D)

    # big ramen pot, left, broth bubbling (arm 1 ladles it)
    ellipse(196, 806, 132, 30, STEEL_D)
    poly([(70, 690), (322, 690), (306, 800), (86, 800)], STEEL)
    poly([(70, 690), (150, 690), (140, 800), (86, 800)], STEEL_L)
    ellipse(196, 690, 126, 34, STEEL_D)
    ellipse(196, 688, 114, 29, BROTH)
    ellipse(160, 682, 62, 15, BROTH_L)
    for cx, cy, r in [(140, 690, 13), (220, 696, 16), (262, 684, 11),
                      (182, 700, 10)]:
        circle(cx, cy, r, BROTH_L)
        circle(cx - 4, cy - 4, r * 0.4, CREAM)
    line(66, 724, 40, 724, 14, STEEL_D)                             # handles
    line(326, 724, 352, 724, 14, STEEL_D)
    # ladle in arm 1's grip, broth dripping back
    line(196, 330, 238, 548, 13, WOOD_D)
    circle(196, 330, 17, OCTO)
    ellipse(246, 576, 52, 40, STEEL_D)
    ellipse(246, 568, 46, 33, STEEL)
    ellipse(246, 562, 38, 24, BROTH)
    ellipse(234, 556, 20, 10, BROTH_L)
    for cx, cy in [(226, 622), (252, 640), (272, 618)]:
        poly([(cx, cy - 14), (cx + 7, cy + 6), (cx - 7, cy + 6)], BROTH)
        circle(cx, cy + 6, 7, BROTH)
    steam(150, 664, 0.95, n=2)

    # noodle strainer in arm 2, noodles draping into the pot steam
    line(150, 540, 138, 586, 12, WOOD_D)
    circle(150, 540, 17, OCTO)
    ellipse(136, 612, 62, 30, STEEL_D)
    ellipse(136, 606, 56, 25, STEEL_L)
    ellipse(136, 602, 48, 20, NOODLE)
    for i in range(7):
        x = 98 + i * 13
        stroke([(x, 612), (x - 8, 660), (x + 4, 700)], 7, 6,
               NOODLE if i % 2 else NOODLE_D)

    # chopping board + knife (arm 3), scallion bits flying
    rrect(120, 752, 230, 30, 12, WOOD_L)
    rrect(120, 752, 230, 14, 7, (206, 152, 96))
    for i in range(9):
        cx, cy = 152 + i * 22, 744 - (i % 3) * 6
        circle(cx, cy, 10, GREEN)
        circle(cx, cy, 5, CREAM)
    poly([(232, 726), (330, 690), (344, 706), (262, 752)], STEEL_L)  # blade
    poly([(232, 726), (330, 690), (336, 700), (256, 740)], WHITE)
    line(232, 726, 206, 744, 17, WOOD_D)                            # handle
    for cx, cy in [(300, 668), (340, 640), (268, 636), (372, 676)]:
        circle(cx, cy, 9, GREEN)
        circle(cx, cy, 4, CREAM)
    stroke([(286, 700), (322, 672), (360, 664)], 6, 6, CREAM, a=170)

    # wok on flame, right (arm 5 flipping), veg mid-air
    for cx, cy, r, c in [(828, 742, 46, FLAME), (800, 756, 34, FLAME_L),
                         (858, 756, 34, FLAME), (828, 728, 26, FLAME_L)]:
        poly([(cx, cy - r * 1.5), (cx + r * 0.7, cy + r * 0.5),
              (cx - r * 0.7, cy + r * 0.5)], c)
        circle(cx, cy + r * 0.3, r * 0.62, c)
    ellipse(828, 806, 104, 24, INK)                                 # burner
    poly([(724, 676), (932, 676), (884, 748), (772, 748)], INK)
    ellipse(828, 676, 104, 28, (70, 58, 66))
    ellipse(828, 672, 92, 23, (96, 74, 62))
    for cx, cy, c in [(782, 664, GREEN), (828, 656, FLAME_L),
                      (872, 664, RED), (806, 646, NOODLE), (852, 644, GREEN)]:
        circle(cx, cy, 15, c)
    line(828, 332, 916, 648, 14, WOOD_D)                            # wok handle
    circle(828, 332, 17, OCTO)
    # tossed veg + noodles arcing out of the wok
    for cx, cy, c in [(760, 596, GREEN), (806, 562, RED), (858, 566, FLAME_L),
                      (896, 606, GREEN), (828, 534, NOODLE)]:
        circle(cx, cy, 14, c)
        circle(cx - 4, cy - 4, 5, WHITE, a=160)
    stroke([(756, 640), (828, 540), (902, 640)], 6, 6, CREAM, a=150)
    steam(828, 620, 0.8, n=2)

    # seasoning shaker (arm 6) raining spice over the right bowl
    rrect(846, 540, 56, 84, 14, RED)
    rrect(846, 540, 56, 30, 14, RED_D)
    rect(858, 522, 32, 22, STEEL_D)
    for dx in (-10, 0, 10):
        circle(874 + dx, 530, 4, INK)
    rrect(858, 572, 32, 36, 6, CREAM)
    circle(874, 590, 9, FLAME)
    circle(874, 540, 16, OCTO)
    for cx, cy in [(838, 660), (862, 692), (890, 664), (912, 696),
                   (850, 724), (898, 728), (874, 706)]:
        circle(cx, cy, 5, FLAME)
    bowl(874, 838, 92)
    steam(874, 796, 0.7, n=2)

    # chopsticks (arm 7) lifting noodles from a bowl, egg riding along
    bowl(660, 820, 104, body=RED, body_d=RED_D)
    for i in range(6):
        x = 628 + i * 13
        stroke([(x, 812), (x - 6, 760), (x + 10, 726)], 7, 6,
               NOODLE if i % 2 else NOODLE_D)
    circle(792, 726, 16, OCTO)
    line(792, 726, 668, 724, 9, WOOD_D)
    line(798, 748, 676, 744, 9, WOOD)
    ellipse(700, 712, 30, 22, WHITE, -0.3)                          # egg on sticks
    circle(700, 708, 13, FLAME_L)
    steam(660, 776, 0.7, n=2)

    # arms 4 + 8 reach OVER the counter front so all eight stay countable
    arm([(408, 712), (278, 768), (214, 868)], 52, 28)
    arm([(616, 712), (702, 768), (724, 852)], 52, 28)

    # finished bowl sliding out (arm 4) + motion lines
    for i, yy in enumerate((856, 884, 912)):
        line(96 + i * 26, yy, 196 + i * 26, yy, 9, CREAM, a=190)
    bowl(300, 884, 112)
    steam(300, 838, 0.85)

    # service bell (arm 8) + ticket spike, order up!
    ellipse(724, 908, 62, 16, STEEL_D)
    poly([(676, 908), (772, 908), (748, 856), (700, 856)], STEEL_L)
    ellipse(724, 884, 48, 34, STEEL_L)
    ellipse(706, 868, 20, 13, WHITE)
    circle(724, 846, 13, RED)
    for a in (-0.7, -0.25, 0.25, 0.7):                              # ring waves
        x0 = 724 + math.sin(a) * 74
        y0 = 880 - math.cos(a) * 74
        x1 = 724 + math.sin(a) * 96
        y1 = 880 - math.cos(a) * 96
        line(x0, y0, x1, y1, 8, FLAME_L)
    line(958, 918, 958, 824, 7, STEEL_D)                            # ticket spike
    poly([(922, 824), (994, 818), (990, 874), (926, 880)], CREAM)
    for i in range(3):
        line(934, 838 + i * 13, 980, 834 + i * 13, 6, (190, 160, 130))

    # warm vignette corners
    for cx, cy in [(0, 0), (1024, 0), (0, 1024), (1024, 1024)]:
        for k in range(6, 0, -1):
            circle(cx, cy, k * 90, (30, 20, 26), a=10)


def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        for x in range(1024):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            o = (y * 1024 + x) * 3
            n = SS * SS
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return out


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def main():
    scene()
    rgb = downsample()
    raw = b"".join(b"\x00" + bytes(rgb[y * 3072:(y + 1) * 3072])
                   for y in range(1024))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    print("wrote", path, len(png), "bytes")


if __name__ == "__main__":
    main()
