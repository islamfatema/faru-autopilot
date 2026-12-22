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
    # Normalised, because a mirrored drawing builds its left-hand box from a
    # negative offset and hands over x1 < x0. Pillow raises on that, and the
    # whole lesson render dies on one wing.
    x0, y0, x1, y1 = box
    d.ellipse([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)],
              fill=fill, outline=INK, width=w)


def _blob(d, parts, fill, w=10):
    """Several shapes drawn as ONE silhouette, with no seam down the middle.

    Each part is outlined first, then every part is drawn again filled only
    and pulled in by the line width. The inset copies cover the outlines that
    fell INSIDE the union; the outer edge survives because nothing inset
    reaches it. Two overlapping outlined blobs of the same colour is what made
    the first duck wear a ring round its neck and the first cloud look like a
    bun.
    """
    for kind, g in parts:
        if kind == "e":
            d.ellipse([min(g[0], g[2]), min(g[1], g[3]),
                       max(g[0], g[2]), max(g[1], g[3])],
                      fill=fill, outline=INK, width=w)
        else:
            d.polygon(g, fill=fill, outline=INK)
    for kind, g in parts:
        if kind == "e":
            x0, y0, x1, y1 = (min(g[0], g[2]), min(g[1], g[3]),
                              max(g[0], g[2]), max(g[1], g[3]))
            # The lesson pops each thing up from nothing, so it is drawn at
            # every radius down to a few pixels. Pulled in by a fixed line
            # width, a small box turns inside out and Pillow raises - which
            # the contact sheet never showed, because it draws one size.
            inset = min(w, (x1 - x0) * 0.4, (y1 - y0) * 0.4)
            if inset > 0:
                d.ellipse([x0 + inset, y0 + inset, x1 - inset, y1 - inset],
                          fill=fill)
        else:
            mx = sum(q[0] for q in g) / float(len(g))
            my = sum(q[1] for q in g) / float(len(g))
            d.polygon([(mx + (q[0] - mx) * 0.86, my + (q[1] - my) * 0.86)
                       for q in g], fill=fill)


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
# ---------------------------------------------------------------------------
# Added 2026-12-21. LuluLand is the only one of the four channels gaining
# subscribers - 4.4 per thousand views against 0.6 to 1.4 - and it had ten
# days of material left. These twelve carry three new lessons: vehicles,
# small creatures and weather. Each is drawn whole, in the fewest shapes that
# still read at a glance, because five of the first twenty-six did not
# survive being looked at beside each other.


def car(d, cx, cy, r, t):
    roll = math.sin(t * 4.0) * r * 0.03
    body = (255, 76, 92)
    _blob(d, [("e", [cx - r * 0.95, cy - r * 0.20, cx + r * 0.95, cy + r * 0.50]),
              ("p", [(cx - r * 0.52, cy - r * 0.10), (cx - r * 0.34, cy - r * 0.78),
                     (cx + r * 0.26, cy - r * 0.78), (cx + r * 0.46, cy - r * 0.10)])],
          body, 10)
    d.rounded_rectangle([int(cx - r * 0.36), int(cy - r * 0.66),
                         int(cx - r * 0.04), int(cy - r * 0.24)],
                        radius=int(r * 0.10), fill=(190, 236, 255), outline=INK,
                        width=6)
    d.rounded_rectangle([int(cx + r * 0.04), int(cy - r * 0.66),
                         int(cx + r * 0.30), int(cy - r * 0.24)],
                        radius=int(r * 0.10), fill=(190, 236, 255), outline=INK,
                        width=6)
    _o(d, [cx + r * 0.70, cy + r * 0.02, cx + r * 0.92, cy + r * 0.22],
       (255, 232, 32), 5)
    for sx in (-0.52, 0.52):
        _o(d, [cx + sx * r - r * 0.26, cy + r * 0.30 + roll,
               cx + sx * r + r * 0.26, cy + r * 0.82 + roll], INK, 4)
        _o(d, [cx + sx * r - r * 0.11, cy + r * 0.45 + roll,
               cx + sx * r + r * 0.11, cy + r * 0.67 + roll], WHITE, 4)

def bus(d, cx, cy, r, t):
    roll = math.sin(t * 4.0) * r * 0.03
    d.rounded_rectangle([int(cx - r * 0.92), int(cy - r * 0.76),
                         int(cx + r * 0.92), int(cy + r * 0.46)],
                        radius=int(r * 0.20), fill=(255, 196, 32), outline=INK,
                        width=11)
    for i in range(3):
        x0 = cx - r * 0.74 + i * r * 0.52
        d.rounded_rectangle([int(x0), int(cy - r * 0.58),
                             int(x0 + r * 0.38), int(cy - r * 0.08)],
                            radius=int(r * 0.09), fill=(190, 236, 255),
                            outline=INK, width=7)
    for sx in (-0.54, 0.54):
        _o(d, [cx + sx * r - r * 0.24, cy + r * 0.28 + roll,
               cx + sx * r + r * 0.24, cy + r * 0.76 + roll], INK, 4)
        _o(d, [cx + sx * r - r * 0.10, cy + r * 0.42 + roll,
               cx + sx * r + r * 0.10, cy + r * 0.62 + roll], WHITE, 4)


def train(d, cx, cy, r, t):
    puff = math.sin(t * 2.5) * r * 0.05
    for i, rad in enumerate((0.13, 0.10, 0.07)):
        _o(d, [cx - r * 0.60 - r * rad, cy - r * 0.92 - i * r * 0.20 + puff,
               cx - r * 0.60 + r * rad, cy - r * 0.92 - i * r * 0.20 + puff
               + r * rad * 2], WHITE, 5)
    d.rounded_rectangle([int(cx - r * 0.72), int(cy - r * 0.78),
                         int(cx - r * 0.48), int(cy - r * 0.52)],
                        radius=int(r * 0.05), fill=INK)
    d.rounded_rectangle([int(cx - r * 0.96), int(cy - r * 0.60),
                         int(cx - r * 0.10), int(cy + r * 0.38)],
                        radius=int(r * 0.16), fill=(72, 148, 255), outline=INK,
                        width=10)
    d.rounded_rectangle([int(cx + r * 0.04), int(cy - r * 0.22),
                         int(cx + r * 0.96), int(cy + r * 0.38)],
                        radius=int(r * 0.14), fill=(255, 92, 120), outline=INK,
                        width=10)
    d.rounded_rectangle([int(cx - r * 0.80), int(cy - r * 0.44),
                         int(cx - r * 0.34), int(cy - r * 0.02)],
                        radius=int(r * 0.10), fill=(190, 236, 255), outline=INK,
                        width=6)
    for sx in (-0.74, -0.30, 0.30, 0.76):
        _o(d, [cx + sx * r - r * 0.17, cy + r * 0.24,
               cx + sx * r + r * 0.17, cy + r * 0.58], INK, 4)
        _o(d, [cx + sx * r - r * 0.07, cy + r * 0.34,
               cx + sx * r + r * 0.07, cy + r * 0.48], WHITE, 3)

def boat(d, cx, cy, r, t):
    bob = math.sin(t * 2.0) * r * 0.05
    d.polygon([(cx + r * 0.04, cy - r * 0.96 + bob),
               (cx + r * 0.04, cy - r * 0.06 + bob),
               (cx + r * 0.72, cy - r * 0.06 + bob)],
              fill=(255, 232, 32), outline=INK)
    d.polygon([(cx - r * 0.06, cy - r * 0.96 + bob),
               (cx - r * 0.06, cy - r * 0.06 + bob),
               (cx - r * 0.64, cy - r * 0.06 + bob)],
              fill=(255, 92, 120), outline=INK)
    d.polygon([(cx - r * 0.94, cy - r * 0.02 + bob),
               (cx + r * 0.94, cy - r * 0.02 + bob),
               (cx + r * 0.62, cy + r * 0.54 + bob),
               (cx - r * 0.62, cy + r * 0.54 + bob)],
              fill=(188, 108, 62), outline=INK)
    for i in range(3):
        y = cy + r * 0.70 + i * r * 0.16
        d.arc([int(cx - r * 0.96), int(y - r * 0.12),
               int(cx + r * 0.96), int(y + r * 0.12)], 200, 340,
              fill=(32, 190, 235), width=int(r * 0.09))


def bird(d, cx, cy, r, t):
    flap = math.sin(t * 6.0) * r * 0.14
    # One body, head included, so no seam crosses the bird's throat.
    _blob(d, [("e", [cx - r * 0.52, cy - r * 0.30, cx + r * 0.52, cy + r * 0.72]),
              ("e", [cx - r * 0.40, cy - r * 0.92, cx + r * 0.40, cy - r * 0.08])],
          (72, 158, 255), 11)
    for sx in (-1, 1):
        d.polygon([(cx + sx * r * 0.22, cy + r * 0.04),
                   (cx + sx * r * 0.98, cy - r * 0.08 - flap * sx),
                   (cx + sx * r * 0.40, cy + r * 0.52)],
                  fill=(150, 220, 255), outline=INK)
    d.polygon([(cx + r * 0.30, cy - r * 0.62), (cx + r * 0.76, cy - r * 0.48),
               (cx + r * 0.30, cy - r * 0.34)],
              fill=(255, 170, 20), outline=INK)
    _o(d, [cx - r * 0.02, cy - r * 0.78, cx + r * 0.24, cy - r * 0.52],
       WHITE, 5)
    d.ellipse([cx + r * 0.06, cy - r * 0.72, cx + r * 0.18, cy - r * 0.60],
              fill=INK)
    for sx in (-1, 1):
        d.line([cx + sx * r * 0.16, cy + r * 0.70,
                cx + sx * r * 0.16, cy + r * 0.96], fill=(255, 170, 20),
               width=int(r * 0.09))

def butterfly(d, cx, cy, r, t):
    flap = abs(math.sin(t * 4.0)) * r * 0.12
    for sx in (-1, 1):
        _o(d, [cx + sx * (r * 0.12 + flap), cy - r * 0.92,
               cx + sx * (r * 0.98 + flap), cy - r * 0.04],
           (255, 120, 190), 10)
        _o(d, [cx + sx * (r * 0.14 + flap), cy + r * 0.02,
               cx + sx * (r * 0.80 + flap), cy + r * 0.76],
           (255, 196, 32), 10)
        d.ellipse([cx + sx * (r * 0.40 + flap) - r * 0.10, cy - r * 0.62,
                   cx + sx * (r * 0.40 + flap) + r * 0.10, cy - r * 0.42],
                  fill=WHITE, outline=INK, width=4)
    d.rounded_rectangle([int(cx - r * 0.12), int(cy - r * 0.72),
                         int(cx + r * 0.12), int(cy + r * 0.74)],
                        radius=int(r * 0.12), fill=INK)
    for sx in (-1, 1):
        d.line([cx + sx * r * 0.06, cy - r * 0.70,
                cx + sx * r * 0.40, cy - r * 1.04], fill=INK,
               width=int(r * 0.06))
        _o(d, [cx + sx * r * 0.40 - r * 0.09, cy - r * 1.13,
               cx + sx * r * 0.40 + r * 0.09, cy - r * 0.95], INK, 3)


def bee(d, cx, cy, r, t):
    flap = abs(math.sin(t * 9.0)) * r * 0.14
    for sx in (-1, 1):
        _o(d, [cx + sx * r * 0.10, cy - r * 0.92 - flap,
               cx + sx * r * 0.78, cy - r * 0.20 - flap],
           (225, 244, 255), 7)
    _o(d, [cx - r * 0.74, cy - r * 0.48, cx + r * 0.74, cy + r * 0.58],
       (255, 206, 36), 11)
    for off in (-0.26, 0.06, 0.38):
        d.rounded_rectangle([int(cx + r * off), int(cy - r * 0.42),
                             int(cx + r * off + r * 0.17), int(cy + r * 0.52)],
                            radius=int(r * 0.07), fill=INK)
    _o(d, [cx - r * 0.56, cy - r * 0.30, cx - r * 0.26, cy], WHITE, 5)
    d.ellipse([cx - r * 0.48, cy - r * 0.22, cx - r * 0.34, cy - r * 0.08],
              fill=INK)
    for sx in (-1, 1):
        d.line([cx - r * 0.40, cy - r * 0.42,
                cx - r * 0.52 + sx * r * 0.14, cy - r * 0.84], fill=INK,
               width=int(r * 0.05))


def ladybug(d, cx, cy, r, t):
    _o(d, [cx - r * 0.92, cy - r * 0.72, cx + r * 0.92, cy + r * 0.82],
       (255, 62, 74), 12)
    d.rounded_rectangle([int(cx - r * 0.07), int(cy - r * 0.70),
                         int(cx + r * 0.07), int(cy + r * 0.80)],
                        radius=int(r * 0.06), fill=INK)
    for dx, dy, rad in ((-0.50, -0.26, 0.15), (0.50, -0.26, 0.15),
                        (-0.40, 0.30, 0.13), (0.40, 0.30, 0.13),
                        (-0.56, 0.02, 0.10), (0.56, 0.02, 0.10)):
        d.ellipse([cx + dx * r - rad * r, cy + dy * r - rad * r,
                   cx + dx * r + rad * r, cy + dy * r + rad * r], fill=INK)
    _o(d, [cx - r * 0.42, cy - r * 1.06, cx + r * 0.42, cy - r * 0.40],
       INK, 4)
    for sx in (-1, 1):
        _o(d, [cx + sx * r * 0.20 - r * 0.11, cy - r * 0.92,
               cx + sx * r * 0.20 + r * 0.11, cy - r * 0.70], WHITE, 4)
        d.ellipse([cx + sx * r * 0.20 - r * 0.05, cy - r * 0.86,
                   cx + sx * r * 0.20 + r * 0.05, cy - r * 0.76], fill=INK)
        d.line([cx + sx * r * 0.22, cy - r * 1.00,
                cx + sx * r * 0.44, cy - r * 1.26], fill=INK,
               width=int(r * 0.05))


def cloud(d, cx, cy, r, t):
    drift = math.sin(t * 1.6) * r * 0.05
    x = cx + drift
    _blob(d, [("e", [x - r * 0.96, cy - r * 0.10, x - r * 0.22, cy + r * 0.56]),
              ("e", [x + r * 0.18, cy - r * 0.14, x + r * 0.96, cy + r * 0.56]),
              ("e", [x - r * 0.56, cy - r * 0.66, x + r * 0.16, cy + r * 0.40]),
              ("e", [x - r * 0.10, cy - r * 0.48, x + r * 0.58, cy + r * 0.46]),
              ("p", [(x - r * 0.72, cy + r * 0.04), (x + r * 0.72, cy + r * 0.04),
                     (x + r * 0.72, cy + r * 0.50), (x - r * 0.72, cy + r * 0.50)])],
          WHITE, 10)

def star(d, cx, cy, r, t):
    spin = t * 0.6
    pts = []
    for i in range(10):
        a = spin + i * math.pi / 5.0 - math.pi / 2.0
        rad = r if i % 2 == 0 else r * 0.44
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    d.polygon(pts, fill=(255, 224, 56), outline=INK)
    for sx in (-1, 1):
        _o(d, [cx + sx * r * 0.22 - r * 0.11, cy - r * 0.18,
               cx + sx * r * 0.22 + r * 0.11, cy + r * 0.06], WHITE, 5)
        d.ellipse([cx + sx * r * 0.22 - r * 0.05, cy - r * 0.11,
                   cx + sx * r * 0.22 + r * 0.05, cy - r * 0.01], fill=INK)
    d.arc([int(cx - r * 0.26), int(cy + r * 0.06),
           int(cx + r * 0.26), int(cy + r * 0.44)], 20, 160, fill=INK,
          width=int(r * 0.07))


def snowflake(d, cx, cy, r, t):
    spin = t * 0.5
    for i in range(6):
        a = spin + i * math.pi / 3.0
        ex, ey = cx + math.cos(a) * r * 0.94, cy + math.sin(a) * r * 0.94
        # A dark edge under every arm. Drawn in pale blue alone it vanished
        # on the pale blue ground the lesson sometimes picks, and the whole
        # point of the picture is that a baby can see what is being named.
        d.line([cx, cy, ex, ey], fill=INK, width=int(r * 0.20))
        d.line([cx, cy, ex, ey], fill=(146, 220, 255), width=int(r * 0.13))
        d.line([cx, cy, ex, ey], fill=WHITE, width=int(r * 0.055))
        for f in (0.46, 0.70):
            bx, by = cx + math.cos(a) * r * f, cy + math.sin(a) * r * f
            for s in (-1, 1):
                b = a + s * 0.85
                ex2, ey2 = (bx + math.cos(b) * r * 0.26,
                            by + math.sin(b) * r * 0.26)
                d.line([bx, by, ex2, ey2], fill=INK, width=int(r * 0.16))
                d.line([bx, by, ex2, ey2], fill=(146, 220, 255),
                       width=int(r * 0.09))
    _o(d, [cx - r * 0.24, cy - r * 0.24, cx + r * 0.24, cy + r * 0.24],
       WHITE, 7)


def raindrop(d, cx, cy, r, t):
    fall = math.sin(t * 3.0) * r * 0.05
    y = cy + fall
    blue = (72, 180, 255)
    # Point and body as one silhouette. Drawn as a triangle sitting on an
    # outlined circle it read as a ball in a party hat.
    _blob(d, [("e", [cx - r * 0.60, y - r * 0.24, cx + r * 0.60, y + r * 0.80]),
              ("p", [(cx, y - r * 1.00), (cx + r * 0.50, y + r * 0.26),
                     (cx - r * 0.50, y + r * 0.26)])],
          blue, 11)
    _o(d, [cx - r * 0.36, y + r * 0.02, cx - r * 0.14, y + r * 0.34], WHITE, 4)
    for i in range(3):
        a = -2.3 + i * 0.5
        d.line([cx + math.cos(a) * r * 1.10, y + math.sin(a) * r * 1.10,
                cx + math.cos(a) * r * 1.34, y + math.sin(a) * r * 1.34],
               fill=blue, width=int(r * 0.08))

def _drawings():
    """Every object drawing in this module, by name.

    Built from the module itself rather than from OBJECTS, which maps only the
    26 letters. The vehicles, creatures and weather added for the lessons
    belong to no letter, and reading them off OBJECTS left all twelve
    missing - sensory.shape() then silently fell back to an abstract blob,
    the exact failure the real drawings were added to end.
    """
    out = {}
    for name, fn in list(globals().items()):
        if name.startswith("_") or not callable(fn):
            continue
        if getattr(fn, "__module__", None) != __name__:
            continue
        code = getattr(fn, "__code__", None)
        if code is not None and code.co_varnames[:5] == ("d", "cx", "cy", "r",
                                                        "t"):
            out[name] = fn
    return out


BY_NAME = _drawings()
