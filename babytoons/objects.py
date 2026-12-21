# -*- coding: utf-8 -*-
"""The thing each letter stands for, drawn the same way as the characters.

One function per object, each a handful of ellipses and polygons. A letter
video is only as good as the picture beside the letter: a baby who cannot
read still knows an apple, and that recognition is the whole lesson.

Every function takes (d, cx, cy, r, t) and draws centred on (cx, cy) inside
a circle of radius r. t is the scene's own clock in seconds, for anything
that moves.
"""
import math

INK = (54, 46, 62)
WHITE = (255, 255, 255)


def _o(d, box, fill, w=10):
    d.ellipse(box, fill=fill, outline=INK, width=w)


def apple(d, cx, cy, r, t):
    wob = math.sin(t * 3.0) * r * 0.03
    d.line([cx, cy - r * 0.62, cx + wob, cy - r * 1.02], fill=(104, 70, 46),
           width=int(r * 0.11))
    d.polygon([(cx + wob, cy - r * 0.88), (cx + r * 0.62, cy - r * 1.08),
               (cx + r * 0.30, cy - r * 0.60)], fill=(84, 196, 96), outline=INK)
    # One body, not two. Drawn as two outlined lobes it read on screen as a
    # pair of red eggs side by side - a baby who cannot read the word is
    # getting the picture wrong, which is the whole lesson gone.
    d.ellipse([cx - r * 0.95, cy - r * 0.72, cx + r * 0.95, cy + r * 0.88],
              fill=(240, 54, 66), outline=INK, width=12)
    # the dip where the stalk sits: an arc drawn ON the body, not a second
    # outlined shape stuck to it - that left a seam straight across the fruit
    d.arc([cx - r * 0.42, cy - r * 0.86, cx + r * 0.42, cy - r * 0.40],
          200, 340, fill=INK, width=11)
    # one soft shine, so it reads as round
    d.ellipse([cx - r * 0.58, cy - r * 0.40, cx - r * 0.20, cy + r * 0.06],
              fill=(255, 132, 140))


def ball(d, cx, cy, r, t):
    _o(d, [cx - r, cy - r, cx + r, cy + r], (255, 92, 120), 12)
    for i, col in enumerate(((255, 232, 32), (32, 190, 235))):
        a = r * (0.95 - i * 0.42)
        d.chord([cx - r, cy - a, cx + r, cy + a], 0, 180, fill=col, outline=INK,
                width=9)


def cat(d, cx, cy, r, t):
    for sx in (-1, 1):
        d.polygon([(cx + sx * r * 0.74, cy - r * 0.44),
                   (cx + sx * r * 0.44, cy - r * 1.14),
                   (cx + sx * r * 0.10, cy - r * 0.62)],
                  fill=(176, 142, 255), outline=INK)
    _o(d, [cx - r, cy - r * 0.76, cx + r, cy + r * 0.92], (176, 142, 255), 12)
    for sx in (-1, 1):
        _o(d, [cx + sx * r * 0.42 - r * 0.22, cy - r * 0.26,
               cx + sx * r * 0.42 + r * 0.22, cy + r * 0.18], WHITE, 7)
        d.ellipse([cx + sx * r * 0.42 - r * 0.10, cy - r * 0.16,
                   cx + sx * r * 0.42 + r * 0.10, cy + r * 0.10], fill=INK)
    d.polygon([(cx - r * 0.14, cy + r * 0.26), (cx + r * 0.14, cy + r * 0.26),
               (cx, cy + r * 0.46)], fill=(255, 138, 170), outline=INK)
    for sx in (-1, 1):
        for k in (-1, 0, 1):
            d.line([cx + sx * r * 0.30, cy + r * 0.36,
                    cx + sx * r * 1.08, cy + r * 0.36 + k * r * 0.22],
                   fill=INK, width=6)


def duck(d, cx, cy, r, t):
    """A duck in the shape a bath duck is: one body, head sunk into it.

    Head and body as two separate outlined ellipses left the head floating,
    and adding a neck between them drew a ring. Overlapping them and filling
    the join is what makes one animal out of two circles.
    """
    body = (255, 214, 64)
    d.polygon([(cx - r * 0.56, cy + r * 0.10), (cx - r * 1.16, cy - r * 0.34),
               (cx - r * 0.46, cy - r * 0.26)], fill=body, outline=INK)
    _o(d, [cx - r * 0.86, cy - r * 0.04, cx + r * 0.78, cy + r * 0.84],
       body, 12)
    _o(d, [cx + r * 0.04, cy - r * 0.92, cx + r * 0.84, cy - r * 0.12],
       body, 12)
    # the join: fill across both outlines so there is no seam between them
    d.ellipse([cx + r * 0.10, cy - r * 0.60, cx + r * 0.74, cy + r * 0.30],
              fill=body)
    d.ellipse([cx + r * 0.46, cy - r * 0.70, cx + r * 0.64, cy - r * 0.52],
              fill=INK)
    d.polygon([(cx + r * 0.74, cy - r * 0.62), (cx + r * 1.22, cy - r * 0.46),
               (cx + r * 0.74, cy - r * 0.30)], fill=(255, 150, 40),
              outline=INK)
    d.arc([cx - r * 0.56, cy + r * 0.10, cx + r * 0.20, cy + r * 0.66],
          20, 160, fill=INK, width=8)            # a wing, drawn on the body

def egg(d, cx, cy, r, t):
    _o(d, [cx - r * 0.78, cy - r * 1.0, cx + r * 0.78, cy + r * 0.96],
       (255, 250, 238), 12)
    d.ellipse([cx - r * 0.40, cy - r * 0.14, cx + r * 0.42, cy + r * 0.60],
              fill=(255, 206, 64))


def fish(d, cx, cy, r, t):
    sw = math.sin(t * 4.0) * r * 0.10
    d.polygon([(cx + r * 0.58, cy), (cx + r * 1.12, cy - r * 0.52 + sw),
               (cx + r * 1.12, cy + r * 0.52 + sw)],
              fill=(255, 150, 40), outline=INK)
    d.polygon([(cx - r * 0.30, cy - r * 0.54), (cx + r * 0.02, cy - r * 1.00),
               (cx + r * 0.26, cy - r * 0.46)], fill=(255, 150, 40),
              outline=INK)
    _o(d, [cx - r * 1.10, cy - r * 0.60, cx + r * 0.66, cy + r * 0.60],
       (255, 170, 40), 12)
    # a small eye. The first one was a 0.22r pupil inside a 0.42r white ring,
    # which on the contact sheet read as a hole in the fish.
    _o(d, [cx - r * 0.84, cy - r * 0.30, cx - r * 0.54, cy + r * 0.00],
       WHITE, 7)
    d.ellipse([cx - r * 0.76, cy - r * 0.22, cx - r * 0.62, cy - r * 0.08],
              fill=INK)
    # The gill. Drawn across the middle of the body it came out as a large
    # letter C sitting on the fish; it belongs just behind the head.
    d.arc([cx - r * 0.56, cy - r * 0.46, cx - r * 0.22, cy + r * 0.46],
          250, 110, fill=INK, width=7)

def grapes(d, cx, cy, r, t):
    d.line([cx, cy - r * 0.72, cx, cy - r * 1.06], fill=(104, 70, 46),
           width=int(r * 0.10))
    rows = ((-0.46, 3), (0.0, 2), (0.40, 1))
    for dy, n in rows:
        for i in range(n + 1):
            x = cx + (i - n / 2.0) * r * 0.46
            _o(d, [x - r * 0.26, cy + dy * r - r * 0.26,
                   x + r * 0.26, cy + dy * r + r * 0.26], (150, 104, 226), 8)


def heart(d, cx, cy, r, t):
    p = 1.0 + math.sin(t * 5.0) * 0.05
    rr = r * p
    _o(d, [cx - rr, cy - rr * 0.92, cx, cy + rr * 0.10], (255, 92, 150), 12)
    _o(d, [cx, cy - rr * 0.92, cx + rr, cy + rr * 0.10], (255, 92, 150), 12)
    d.polygon([(cx - rr * 0.95, cy - rr * 0.26), (cx + rr * 0.95, cy - rr * 0.26),
               (cx, cy + rr * 1.02)], fill=(255, 92, 150), outline=INK)


def icecream(d, cx, cy, r, t):
    d.polygon([(cx - r * 0.52, cy - r * 0.10), (cx + r * 0.52, cy - r * 0.10),
               (cx, cy + r * 1.06)], fill=(226, 170, 92), outline=INK)
    _o(d, [cx - r * 0.66, cy - r * 0.76, cx + r * 0.66, cy + r * 0.10],
       (255, 170, 210), 11)
    _o(d, [cx - r * 0.42, cy - r * 1.06, cx + r * 0.42, cy - r * 0.42],
       (255, 250, 238), 11)


def jar(d, cx, cy, r, t):
    d.rounded_rectangle([cx - r * 0.60, cy - r * 0.56, cx + r * 0.60,
                         cy + r * 0.94], radius=int(r * 0.22),
                        fill=(255, 196, 60), outline=INK, width=11)
    d.rounded_rectangle([cx - r * 0.70, cy - r * 0.92, cx + r * 0.70,
                         cy - r * 0.48], radius=int(r * 0.16),
                        fill=(255, 150, 40), outline=INK, width=11)


def kite(d, cx, cy, r, t):
    sw = math.sin(t * 2.0) * r * 0.08
    d.polygon([(cx, cy - r * 1.0), (cx + r * 0.70, cy),
               (cx, cy + r * 0.80), (cx - r * 0.70, cy)],
              fill=(255, 92, 120), outline=INK)
    d.line([cx, cy - r * 1.0, cx, cy + r * 0.80], fill=INK, width=6)
    d.line([cx - r * 0.70, cy, cx + r * 0.70, cy], fill=INK, width=6)
    for k in range(3):
        y = cy + r * (0.95 + k * 0.30)
        d.ellipse([cx + sw * (k + 1) - r * 0.12, y - r * 0.10,
                   cx + sw * (k + 1) + r * 0.12, y + r * 0.10],
                  fill=(255, 232, 32), outline=INK, width=6)


def leaf(d, cx, cy, r, t):
    """A leaf: two arcs meeting at a tip and a stalk.

    The first one was a four-point polygon, which came out as a green rhombus
    - on the contact sheet it read as a kite, and K is already a kite.
    """
    pts = []
    n = 26
    for i in range(n + 1):                       # right edge, tip to base
        u = i / float(n)
        y = -0.92 + 1.84 * u
        pts.append((cx + r * (0.74 * math.sin(math.pi * u)), cy + r * y))
    for i in range(n + 1):                       # left edge, base to tip
        u = 1.0 - i / float(n)
        y = -0.92 + 1.84 * u
        pts.append((cx - r * (0.74 * math.sin(math.pi * u)), cy + r * y))
    d.polygon(pts, fill=(84, 196, 96), outline=INK)
    d.line([cx, cy - r * 0.86, cx, cy + r * 0.86], fill=(44, 136, 62), width=9)
    for k in (-0.5, -0.15, 0.2, 0.55):           # veins
        d.line([cx, cy + r * k, cx + r * 0.46, cy + r * (k - 0.26)],
               fill=(44, 136, 62), width=6)
        d.line([cx, cy + r * k, cx - r * 0.46, cy + r * (k - 0.26)],
               fill=(44, 136, 62), width=6)

def moon(d, cx, cy, r, t):
    """A crescent drawn as one shape, so it needs no background to cut it out.

    The first one laid a circle of night colour (10, 14, 36) over a yellow
    disc. That works on the night backdrop it was written for and nowhere
    else: on the lesson's own background it was a black hole with a yellow
    rim, and on the contact sheet it read as an eclipse.
    """
    R, IR, off = r * 0.92, r * 0.86, r * 0.46
    pts, n = [], 40
    for i in range(n + 1):                       # outer rim, the long way
        a = math.pi * (0.5 + i / float(n))
        pts.append((cx + math.cos(a) * R, cy + math.sin(a) * R))
    for i in range(n + 1):                       # inner bite, back again
        a = math.pi * (1.5 - i / float(n))
        pts.append((cx + off + math.cos(a) * IR, cy + math.sin(a) * IR))
    d.polygon(pts, fill=(255, 226, 108), outline=INK)
    for sx, sy, rr in ((-0.46, -0.26, 0.15), (-0.30, 0.30, 0.10),
                       (-0.58, 0.14, 0.07)):
        d.ellipse([cx + sx * r - rr * r, cy + sy * r - rr * r,
                   cx + sx * r + rr * r, cy + sy * r + rr * r],
                  fill=(234, 198, 86))

def nest(d, cx, cy, r, t):
    _o(d, [cx - r * 1.0, cy - r * 0.20, cx + r * 1.0, cy + r * 0.88],
       (166, 118, 70), 12)
    for i in range(3):
        x = cx + (i - 1) * r * 0.42
        _o(d, [x - r * 0.24, cy - r * 0.40, x + r * 0.24, cy + r * 0.14],
           (255, 250, 238), 8)


def orange(d, cx, cy, r, t):
    _o(d, [cx - r * 0.94, cy - r * 0.86, cx + r * 0.94, cy + r * 0.94],
       (255, 150, 32), 12)
    d.line([cx, cy - r * 0.86, cx, cy - r * 1.10], fill=(104, 70, 46),
           width=int(r * 0.10))
    for k in range(6):
        a = math.pi * 2 * k / 6
        d.line([cx, cy + r * 0.04, cx + math.cos(a) * r * 0.82,
                cy + r * 0.04 + math.sin(a) * r * 0.82],
               fill=(234, 120, 20), width=6)


def pizza(d, cx, cy, r, t):
    d.polygon([(cx, cy - r * 0.96), (cx + r * 0.82, cy + r * 0.86),
               (cx - r * 0.82, cy + r * 0.86)], fill=(255, 206, 110),
              outline=INK)
    d.polygon([(cx, cy - r * 0.70), (cx + r * 0.64, cy + r * 0.78),
               (cx - r * 0.64, cy + r * 0.78)], fill=(255, 176, 60))
    for sx, sy in ((-0.24, 0.20), (0.26, 0.34), (0.0, 0.62), (-0.02, -0.12)):
        _o(d, [cx + sx * r - r * 0.15, cy + sy * r - r * 0.15,
               cx + sx * r + r * 0.15, cy + sy * r + r * 0.15],
           (226, 48, 62), 6)


def crown(d, cx, cy, r, t):
    d.polygon([(cx - r * 0.92, cy + r * 0.56), (cx - r * 0.92, cy - r * 0.46),
               (cx - r * 0.46, cy + r * 0.04), (cx, cy - r * 0.86),
               (cx + r * 0.46, cy + r * 0.04), (cx + r * 0.92, cy - r * 0.46),
               (cx + r * 0.92, cy + r * 0.56)],
              fill=(255, 214, 64), outline=INK)
    d.rectangle([cx - r * 0.92, cy + r * 0.52, cx + r * 0.92, cy + r * 0.86],
                fill=(255, 180, 40), outline=INK, width=10)
    for sx in (-0.52, 0.0, 0.52):
        _o(d, [cx + sx * r - r * 0.13, cy + r * 0.56,
               cx + sx * r + r * 0.13, cy + r * 0.82], (226, 48, 92), 6)


def rainbow(d, cx, cy, r, t):
    cols = ((226, 48, 62), (255, 150, 40), (255, 226, 64), (84, 196, 96),
            (32, 160, 232), (150, 104, 226))
    for i, c in enumerate(cols):
        a = r * (1.05 - i * 0.14)
        d.arc([cx - a, cy - a + r * 0.40, cx + a, cy + a + r * 0.40],
              180, 360, fill=c, width=int(r * 0.15))


def sun(d, cx, cy, r, t):
    for i in range(12):
        a = math.pi * 2 * i / 12 + t * 0.5
        d.line([cx + math.cos(a) * r * 0.78, cy + math.sin(a) * r * 0.78,
                cx + math.cos(a) * r * 1.14, cy + math.sin(a) * r * 1.14],
               fill=(255, 214, 64), width=int(r * 0.13))
    _o(d, [cx - r * 0.74, cy - r * 0.74, cx + r * 0.74, cy + r * 0.74],
       (255, 214, 64), 12)


def tree(d, cx, cy, r, t):
    d.rectangle([cx - r * 0.18, cy + r * 0.14, cx + r * 0.18, cy + r * 1.00],
                fill=(140, 94, 56), outline=INK, width=10)
    _o(d, [cx - r * 0.86, cy - r * 1.00, cx + r * 0.86, cy + r * 0.30],
       (84, 196, 96), 12)
    for sx, sy in ((-0.34, -0.40), (0.30, -0.18), (0.02, -0.72)):
        d.ellipse([cx + sx * r - r * 0.12, cy + sy * r - r * 0.12,
                   cx + sx * r + r * 0.12, cy + sy * r + r * 0.12],
                  fill=(226, 48, 62))


def umbrella(d, cx, cy, r, t):
    d.chord([cx - r * 1.02, cy - r * 0.92, cx + r * 1.02, cy + r * 0.44],
            180, 360, fill=(226, 48, 92), outline=INK, width=11)
    for sx in (-0.34, 0.34):
        d.chord([cx + sx * r - r * 0.34, cy - r * 0.92,
                 cx + sx * r + r * 0.34, cy + r * 0.44],
                180, 360, fill=(255, 232, 32), outline=INK, width=8)
    d.line([cx, cy - r * 0.14, cx, cy + r * 0.84], fill=INK,
           width=int(r * 0.10))
    d.arc([cx - r * 0.34, cy + r * 0.64, cx, cy + r * 1.04], 0, 180,
          fill=INK, width=int(r * 0.10))


def van(d, cx, cy, r, t):
    d.rounded_rectangle([cx - r * 1.04, cy - r * 0.46, cx + r * 0.30,
                         cy + r * 0.48], radius=int(r * 0.18),
                        fill=(32, 160, 232), outline=INK, width=11)
    d.polygon([(cx + r * 0.28, cy - r * 0.14), (cx + r * 0.76, cy - r * 0.14),
               (cx + r * 1.00, cy + r * 0.48), (cx + r * 0.28, cy + r * 0.48)],
              fill=(32, 160, 232), outline=INK)
    _o(d, [cx + r * 0.36, cy - r * 0.06, cx + r * 0.78, cy + r * 0.20],
       (190, 232, 255), 7)
    for sx in (-0.60, 0.56):
        _o(d, [cx + sx * r - r * 0.24, cy + r * 0.32,
               cx + sx * r + r * 0.24, cy + r * 0.80], (46, 44, 56), 9)


def watermelon(d, cx, cy, r, t):
    d.chord([cx - r * 1.02, cy - r * 0.86, cx + r * 1.02, cy + r * 1.02],
            0, 180, fill=(84, 196, 96), outline=INK, width=11)
    d.chord([cx - r * 0.86, cy - r * 0.70, cx + r * 0.86, cy + r * 0.86],
            0, 180, fill=(250, 250, 240), outline=None)
    d.chord([cx - r * 0.76, cy - r * 0.60, cx + r * 0.76, cy + r * 0.76],
            0, 180, fill=(244, 70, 92), outline=None)
    for sx, sy in ((-0.34, 0.16), (0.0, 0.32), (0.34, 0.16), (0.0, 0.02)):
        d.ellipse([cx + sx * r - r * 0.07, cy + sy * r - r * 0.10,
                   cx + sx * r + r * 0.07, cy + sy * r + r * 0.10], fill=INK)


def xylophone(d, cx, cy, r, t):
    cols = ((226, 48, 62), (255, 150, 40), (255, 226, 64), (84, 196, 96),
            (32, 160, 232))
    for i, c in enumerate(cols):
        y = cy - r * 0.72 + i * r * 0.36
        w = r * (0.98 - i * 0.09)
        d.rounded_rectangle([cx - w, y - r * 0.14, cx + w, y + r * 0.14],
                            radius=int(r * 0.08), fill=c, outline=INK, width=8)


def yoyo(d, cx, cy, r, t):
    drop = abs(math.sin(t * 2.2)) * r * 0.5
    d.line([cx, cy - r * 1.10, cx, cy + drop - r * 0.10], fill=INK, width=6)
    _o(d, [cx - r * 0.72, cy + drop - r * 0.72, cx + r * 0.72,
           cy + drop + r * 0.72], (255, 92, 150), 12)
    _o(d, [cx - r * 0.26, cy + drop - r * 0.26, cx + r * 0.26,
           cy + drop + r * 0.26], (255, 250, 238), 8)


def zebra(d, cx, cy, r, t):
    """A zebra's face, not a zebra's body.

    Two attempts at the whole animal failed the same way: a flat ellipse with
    a head floating off one corner and four long rectangles under it, which
    reads as a cage. The cat on this sheet is a face and is recognised at a
    glance, so the zebra is one too - a stripe pattern on a muzzle is the
    thing a child actually names.
    """
    white = (250, 250, 244)
    for sx in (-0.52, 0.52):                     # ears, behind the head
        d.polygon([(cx + r * sx - r * 0.22, cy - r * 0.58),
                   (cx + r * sx, cy - r * 1.18),
                   (cx + r * sx + r * 0.22, cy - r * 0.58)],
                  fill=white, outline=INK)
        d.polygon([(cx + r * sx - r * 0.10, cy - r * 0.62),
                   (cx + r * sx, cy - r * 0.98),
                   (cx + r * sx + r * 0.10, cy - r * 0.62)],
                  fill=(255, 180, 180))
    hx0, hy0, hx1, hy1 = (cx - r * 0.78, cy - r * 0.82,
                          cx + r * 0.78, cy + r * 0.96)
    d.ellipse([hx0, hy0, hx1, hy1], fill=white, outline=INK, width=12)
    # the mane, and three stripes down the forehead, cut to the head
    mx, my = cx, (hy0 + hy1) / 2.0
    ax, ay = (hx1 - hx0) / 2.0, (hy1 - hy0) / 2.0
    for sx in (-0.42, 0.0, 0.42):
        x = cx + r * sx
        u = (x - mx) / ax
        h = ay * math.sqrt(max(0.0, 1.0 - u * u))
        d.line([x, my - h + 6, x, my - h + r * 0.52], fill=INK,
               width=int(r * 0.14))
    d.ellipse([cx - r * 0.50, cy - r * 0.28, cx - r * 0.18, cy + r * 0.04],
              fill=INK)
    d.ellipse([cx + r * 0.18, cy - r * 0.28, cx + r * 0.50, cy + r * 0.04],
              fill=INK)
    _o(d, [cx - r * 0.46, cy + r * 0.24, cx + r * 0.46, cy + r * 0.92],
       (210, 206, 196), 10)                      # muzzle
    for sx in (-0.18, 0.18):
        d.ellipse([cx + r * sx - r * 0.09, cy + r * 0.44,
                   cx + r * sx + r * 0.09, cy + r * 0.64], fill=INK)

def doctor(d, cx, cy, r, t):
    """The joke in 'an apple a day'. He arrives, sees the apple, and goes."""
    _o(d, [cx - r * 0.46, cy - r * 0.10, cx + r * 0.46, cy + r * 0.92],
       (250, 250, 250), 9)
    d.line([cx - r * 0.18, cy + r * 0.06, cx - r * 0.18, cy + r * 0.70],
           fill=(90, 150, 220), width=6)
    _o(d, [cx - r * 0.26, cy + r * 0.62, cx - r * 0.10, cy + r * 0.80],
       (90, 150, 220), 5)
    _o(d, [cx - r * 0.50, cy - r * 0.92, cx + r * 0.50, cy + r * 0.04],
       (255, 222, 192), 9)
    d.chord([cx - r * 0.52, cy - r * 1.02, cx + r * 0.52, cy - r * 0.30],
            180, 360, fill=(60, 62, 80), outline=INK, width=7)
    for sx in (-1, 1):
        d.ellipse([cx + sx * r * 0.20 - r * 0.08, cy - r * 0.50,
                   cx + sx * r * 0.20 + r * 0.08, cy - r * 0.30], fill=INK)
    d.arc([cx - r * 0.20, cy - r * 0.26, cx + r * 0.20, cy + r * 0.02],
          15, 165, fill=INK, width=6)


OBJECTS = {
    "A": apple, "B": ball, "C": cat, "D": duck, "E": egg, "F": fish,
    "G": grapes, "H": heart, "I": icecream, "J": jar, "K": kite, "L": leaf,
    "M": moon, "N": nest, "O": orange, "P": pizza, "Q": crown, "R": rainbow,
    "S": sun, "T": tree, "U": umbrella, "V": van, "W": watermelon,
    "X": xylophone, "Y": yoyo, "Z": zebra,
}


# The same 26 drawings addressed by what they are rather than by the letter
# they start with, so a lesson can ask for a duck without going through "D".
BY_NAME = {f.__name__: f for f in OBJECTS.values()}
