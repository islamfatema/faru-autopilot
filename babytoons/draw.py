# -*- coding: utf-8 -*-
"""Draw a cartoon frame by frame, in code, for nothing.

There is no free API that generates real video - that was measured and written
down weeks ago, and it has not changed. So nothing here is generated: every
character is built out of shapes by this file, and the motion is arithmetic on
the frame number. It costs a CPU and runs on Fatema's laptop or a GitHub
runner, forever, at no cost.

That is also how a great deal of real kids animation is made. A squash-and-
stretch bounce, a blink, a wave and a scene change are four formulas, and a
two-year-old does not want anything more complicated than that - they want a
big friendly shape, a strong colour, one thing happening at a time, and the
same thing again tomorrow.

What this module gives the rest of the machine:

    Scene(w, h)        a frame being drawn
    chick/cat/star/..  characters, each a function of (scene, x, y, size, t)
    bounce/sway/pop    the motion curves they are moved by

Everything is drawn into one PIL image per frame; the writer turns the frames
into mp4 with ffmpeg.
"""
import math

from PIL import Image, ImageDraw

W, H = 1080, 1920          # vertical, like every other channel here

# A palette for a two-year-old: saturated, high contrast, no greys. These are
# deliberately not the muted brand colours of the other three channels - the
# audience is a toddler holding a phone, not an adult reading a caption.
SKY = (122, 206, 255)
GRASS = (124, 214, 122)
SUN = (255, 214, 64)
CREAM = (255, 249, 232)
WHITE = (255, 255, 255)
INK = (54, 46, 62)
PINK = (255, 138, 170)
ORANGE = (255, 158, 71)
PURPLE = (173, 136, 255)
RED = (240, 90, 92)
BLUE = (86, 158, 240)
GREEN = (96, 196, 110)


def ease(t):
    """0..1 -> 0..1, slow at both ends. Robot motion is linear; this is not."""
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, t)))


def bounce(t, height=1.0):
    """A ball's height over one bounce, t in 0..1. Squash comes from the same
    number, so the character flattens exactly when it lands."""
    return height * abs(math.sin(math.pi * t))


def sway(t, amount=1.0, cycles=1.0):
    return amount * math.sin(2 * math.pi * cycles * t)


class Scene(object):
    def __init__(self, w=W, h=H, bg=SKY):
        self.img = Image.new("RGB", (w, h), bg)
        self.d = ImageDraw.Draw(self.img)
        self.w, self.h = w, h

    # ----背景 ------------------------------------------------------------
    def meadow(self, t=0.0):
        """Sky, a sun that turns, hills, grass. One scene, all frames."""
        d = self.d
        # sun
        cx, cy, r = self.w - 210, 300, 120
        for i in range(12):
            a = 2 * math.pi * i / 12 + t * 0.6
            x1, y1 = cx + math.cos(a) * (r + 30), cy + math.sin(a) * (r + 30)
            x2, y2 = cx + math.cos(a) * (r + 95), cy + math.sin(a) * (r + 95)
            d.line([x1, y1, x2, y2], fill=SUN, width=18)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=SUN)
        # clouds, drifting
        for k, (bx, by, s) in enumerate(((180, 380, 1.0), (640, 250, 0.7))):
            x = (bx + t * (28 + 14 * k)) % (self.w + 420) - 210
            self.cloud(x, by, s)
        # hills
        d.ellipse([-320, self.h * 0.52, self.w * 0.72, self.h * 0.52 + 760],
                  fill=(150, 226, 140))
        d.ellipse([self.w * 0.38, self.h * 0.55, self.w + 320, self.h * 0.55 + 820],
                  fill=(136, 220, 126))
        d.rectangle([0, self.h * 0.70, self.w, self.h], fill=GRASS)

    def cloud(self, x, y, s=1.0):
        d = self.d
        for dx, dy, r in ((0, 0, 92), (86, -26, 72), (168, 6, 84), (74, 26, 76)):
            d.ellipse([x + dx * s - r * s, y + dy * s - r * s,
                       x + dx * s + r * s, y + dy * s + r * s], fill=WHITE)

    # ---- helpers --------------------------------------------------------
    def _blob(self, x, y, rx, ry, fill, outline=INK, width=10):
        self.d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=fill,
                       outline=outline, width=width)

    def _eyes(self, x, y, r, blink=False, look=0.0):
        d = self.d
        for sx in (-1, 1):
            ex = x + sx * r * 0.52
            if blink:
                d.line([ex - r * 0.26, y, ex + r * 0.26, y], fill=INK, width=9)
                continue
            d.ellipse([ex - r * 0.3, y - r * 0.34, ex + r * 0.3, y + r * 0.34],
                      fill=WHITE, outline=INK, width=7)
            px = ex + look * r * 0.12
            d.ellipse([px - r * 0.14, y - r * 0.14, px + r * 0.14, y + r * 0.14],
                      fill=INK)

    def _smile(self, x, y, r, open_mouth=0.0):
        d = self.d
        if open_mouth > 0.05:
            h = r * 0.22 * open_mouth
            d.ellipse([x - r * 0.3, y - h, x + r * 0.3, y + h],
                      fill=(214, 92, 108), outline=INK, width=7)
        else:
            d.arc([x - r * 0.34, y - r * 0.28, x + r * 0.34, y + r * 0.3],
                  start=15, end=165, fill=INK, width=9)

    def _cheeks(self, x, y, r, colour=PINK):
        for sx in (-1, 1):
            self.d.ellipse([x + sx * r * 0.74 - r * 0.17, y - r * 0.14,
                            x + sx * r * 0.74 + r * 0.17, y + r * 0.2],
                           fill=colour)


# ---------------------------------------------------------------- characters
def chick(s, x, y, r, t, talking=0.0):
    """A round yellow bird. The whole character is six ellipses and an arc,
    and that is the point: it reads at arm's length on a phone, and it can be
    drawn 1,800 times a minute without a GPU."""
    squash = 1.0 + 0.08 * math.sin(2 * math.pi * t * 2)
    rx, ry = r / squash, r * squash
    # feet
    for sx in (-1, 1):
        s.d.line([x + sx * r * 0.34, y + ry * 0.92, x + sx * r * 0.44, y + ry * 1.2],
                 fill=ORANGE, width=16)
    # wings
    wing = sway(t, 18, 3)
    for sx in (-1, 1):
        s._blob(x + sx * (rx + 10), y + wing * sx * 0.3, r * 0.3, r * 0.42, SUN)
    s._blob(x, y, rx, ry, SUN)
    s._eyes(x, y - r * 0.2, r, blink=(t % 1.0) > 0.94)
    # beak
    s.d.polygon([(x - r * 0.18, y + r * 0.12), (x + r * 0.18, y + r * 0.12),
                 (x, y + r * 0.36)], fill=ORANGE, outline=INK)
    s._cheeks(x, y + r * 0.12, r)
    # A beak that hangs open on every frame reads as vacant. It opens on the
    # note and closes between them, like something actually singing.
    if talking > 0.08:
        s._smile(x, y + r * 0.5, r * 0.8, open_mouth=talking * 0.7)


def cat(s, x, y, r, t, talking=0.0):
    squash = 1.0 + 0.06 * math.sin(2 * math.pi * t * 2 + 1.0)
    rx, ry = r / squash, r * squash
    for sx in (-1, 1):   # ears
        s.d.polygon([(x + sx * r * 0.62, y - ry * 0.62),
                     (x + sx * r * 0.36, y - ry * 1.18),
                     (x + sx * r * 0.14, y - ry * 0.74)],
                    fill=PURPLE, outline=INK)
    tail = sway(t, 0.5, 1.5)
    s.d.arc([x + rx * 0.5, y - ry * 0.1 + tail * 40, x + rx * 1.9, y + ry * 1.1],
            start=250, end=20, fill=PURPLE, width=22)
    s._blob(x, y, rx, ry, PURPLE)
    s._eyes(x, y - r * 0.18, r, blink=(t % 1.3) > 1.24)
    s.d.ellipse([x - r * 0.1, y + r * 0.1, x + r * 0.1, y + r * 0.26],
                fill=PINK, outline=INK, width=5)
    s._cheeks(x, y + r * 0.2, r, colour=(255, 170, 196))
    s._smile(x, y + r * 0.42, r, open_mouth=talking * 0.7)


def star(s, x, y, r, t, talking=0.0):
    pts = []
    spin = t * 0.5
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5 + spin
        rr = r if i % 2 == 0 else r * 0.46
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    s.d.polygon(pts, fill=SUN, outline=INK)
    s._eyes(x, y - r * 0.08, r * 0.62, blink=(t % 1.1) > 1.05)
    s._smile(x, y + r * 0.26, r * 0.62, open_mouth=talking * 0.7)


def bunny(s, x, y, r, t, talking=0.0):
    """A third face, because six verses with three characters is twice the
    same one and a toddler notices that before an adult does."""
    squash = 1.0 + 0.07 * math.sin(2 * math.pi * t * 2 + 0.6)
    rx, ry = r / squash, r * squash
    for sx in (-1, 1):            # long ears, flopping on the beat
        flop = sway(t, 10, 2) * sx
        ex = x + sx * r * 0.34
        s.d.ellipse([ex - r * 0.2 + flop, y - ry * 1.9,
                     ex + r * 0.2 + flop, y - ry * 0.55],
                    fill=CREAM, outline=INK, width=9)
        s.d.ellipse([ex - r * 0.1 + flop, y - ry * 1.75,
                     ex + r * 0.1 + flop, y - ry * 0.72], fill=PINK)
    s._blob(x, y, rx, ry, CREAM)
    s._eyes(x, y - r * 0.16, r, blink=(t % 1.5) > 1.44)
    s.d.ellipse([x - r * 0.11, y + r * 0.1, x + r * 0.11, y + r * 0.27],
                fill=PINK, outline=INK, width=5)
    s._cheeks(x, y + r * 0.2, r)
    s._smile(x, y + r * 0.44, r, open_mouth=talking * 0.7)


SKIN = (255, 222, 192)
HAIR = (92, 58, 48)
TEAL = (72, 201, 190)


def _sparkle_eyes(s, x, y, r, blink=False, look=0.0, wide=1.0):
    """Bigger than the animals' eyes, with a highlight in each.

    The animals get `_eyes`: a white oval and a dark pupil. That reads as a
    toy. A face a child looks AT needs the highlight - it is the single mark
    that makes a drawn eye look wet and alive, and it costs two ellipses.
    """
    d = s.d
    for sx in (-1, 1):
        ex = x + sx * r * 0.40
        if blink:
            d.arc([ex - r * 0.26, y - r * 0.18, ex + r * 0.26, y + r * 0.22],
                  start=200, end=340, fill=INK, width=9)
            continue
        ew, eh = r * 0.27 * wide, r * 0.33 * wide
        d.ellipse([ex - ew, y - eh, ex + ew, y + eh], fill=WHITE,
                  outline=INK, width=7)
        px = ex + look * r * 0.10
        ir = r * 0.19 * wide
        d.ellipse([px - ir, y - ir * 0.92, px + ir, y + ir * 0.92], fill=(70, 48, 92))
        d.ellipse([px - ir * 0.52, y - ir * 0.46, px + ir * 0.52, y + ir * 0.56],
                  fill=INK)
        # the highlight, up and to the same side on both eyes
        hr = ir * 0.42
        d.ellipse([px - hr * 1.6, y - ir * 0.72, px - hr * 1.6 + hr * 2,
                   y - ir * 0.72 + hr * 2], fill=WHITE)
        # lash line along the top
        d.arc([ex - ew, y - eh, ex + ew, y + eh], start=195, end=345,
              fill=INK, width=8)
    # brows
    for sx in (-1, 1):
        bx = x + sx * r * 0.40
        d.arc([bx - r * 0.24, y - r * 0.68, bx + r * 0.24, y - r * 0.30],
              start=200, end=340, fill=HAIR, width=8)


def girl(s, x, y, r, t, talking=0.0):
    """Lulu - the channel's own little girl, drawn the same way as the rest.

    Fatema asked for "disney cute girl type" for the learning videos. The look
    is the thing she means - big eyes with a highlight, a round face, a tiny
    body, bouncing - and none of it is anybody's character. A copied one would
    take the channel down, and a made-for-kids channel has no appeal from a
    copyright strike.

    Everything here is an ellipse, a polygon or an arc, so she renders at the
    same speed as the chick: no GPU, no model, no licence.
    """
    squash = 1.0 + 0.05 * math.sin(2 * math.pi * t * 2)
    hr = r * 0.74                      # head radius
    hx, hy = x, y - r * 0.26 * squash  # head centre
    by = y + r * 0.62                  # body top
    d = s.d

    # legs and shoes, behind the dress. They start under the hem, not at the
    # shoulders: the first version had them 0.3r long and the whole figure
    # read as a flying saucer with a face on it.
    hem = by + r * 0.52
    for sx in (-1, 1):
        lx = x + sx * r * 0.20
        d.line([lx, hem - r * 0.06, lx, hem + r * 0.40], fill=SKIN,
               width=int(r * 0.15))
        d.ellipse([lx - r * 0.17, hem + r * 0.32, lx + r * 0.17, hem + r * 0.56],
                  fill=RED, outline=INK, width=6)

    # dress: narrow at the shoulders, flaring to the hem
    d.polygon([(x - r * 0.28, by - r * 0.12), (x + r * 0.28, by - r * 0.12),
               (x + r * 0.46, hem), (x - r * 0.46, hem)],
              fill=TEAL, outline=INK)
    d.chord([x - r * 0.46, hem - r * 0.14, x + r * 0.46, hem + r * 0.14],
            start=0, end=180, fill=TEAL, outline=INK, width=7)
    # collar
    d.ellipse([x - r * 0.17, by - r * 0.20, x + r * 0.17, by - r * 0.02],
              fill=SKIN, outline=INK, width=6)

    # arms LAST, on top of the dress. Drawn before it, the dress covered all
    # but the hand and she had two circles floating at her sides.
    wave = sway(t, 1.0, 1.5)
    for sx in (-1, 1):
        ax = x + sx * r * 0.24
        ay = by + r * 0.02
        ex = ax + sx * r * 0.40
        ey = ay + r * 0.28 - abs(wave) * r * 0.40 * (1.0 if sx > 0 else 0.40)
        d.line([ax, ay, ex, ey], fill=INK, width=max(3, int(r * 0.13) + 10))
        d.line([ax, ay, ex, ey], fill=SKIN, width=max(1, int(r * 0.13)))
        d.ellipse([ex - r * 0.12, ey - r * 0.12, ex + r * 0.12, ey + r * 0.12],
                  fill=SKIN, outline=INK, width=6)
        # short sleeve where the arm leaves the dress
        d.ellipse([ax - r * 0.14, ay - r * 0.12, ax + r * 0.14, ay + r * 0.16],
                  fill=TEAL, outline=INK, width=6)

    # hair behind the head
    d.ellipse([hx - hr * 1.10, hy - hr * 1.14, hx + hr * 1.10, hy + hr * 1.02],
              fill=HAIR)
    # two buns, bouncing a touch after the head
    bun = math.sin(2 * math.pi * t * 2 - 0.6) * r * 0.035
    for sx in (-1, 1):
        bxx, byy = hx + sx * hr * 1.00, hy - hr * 0.72 + bun
        d.ellipse([bxx - hr * 0.40, byy - hr * 0.40, bxx + hr * 0.40,
                   byy + hr * 0.40], fill=HAIR, outline=INK, width=7)
        d.ellipse([bxx - hr * 0.17, byy + hr * 0.30, bxx + hr * 0.17,
                   byy + hr * 0.64], fill=PINK, outline=INK, width=5)

    # face
    d.ellipse([hx - hr, hy - hr * 0.98, hx + hr, hy + hr * 1.02],
              fill=SKIN, outline=INK, width=9)
    # fringe sitting on the forehead
    d.chord([hx - hr * 1.02, hy - hr * 1.10, hx + hr * 1.02, hy + hr * 0.30],
            start=180, end=360, fill=HAIR, outline=INK, width=7)
    d.ellipse([hx + hr * 0.18, hy - hr * 0.62, hx + hr * 0.92, hy - hr * 0.02],
              fill=HAIR)

    _sparkle_eyes(s, hx, hy + hr * 0.06, hr, blink=(t % 1.6) > 1.54)
    # nose: one dot, or the face reads as a doll
    d.ellipse([hx - hr * 0.05, hy + hr * 0.34, hx + hr * 0.05, hy + hr * 0.44],
              fill=(226, 168, 146))
    s._cheeks(hx, hy + hr * 0.40, hr)
    s._smile(hx, hy + hr * 0.60, hr * 0.92, open_mouth=talking * 0.8)


def brand(s, name="LuluLand Baby"):
    """The channel mark, small, top left, on every frame. A kids channel is
    recognised by a parent scrolling at arm's length, and the mark is what
    they recognise."""
    from PIL import ImageFont
    import os
    d = s.d
    cx, cy, r = 92, 92, 42
    for i in range(10):
        a = 2 * math.pi * i / 10
        d.line([cx + math.cos(a) * r, cy + math.sin(a) * r,
                cx + math.cos(a) * (r + 24), cy + math.sin(a) * (r + 24)],
               fill=SUN, width=11)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=SUN, outline=INK, width=6)
    d.ellipse([cx - 16, cy - 10, cx - 4, cy + 4], fill=INK)
    d.ellipse([cx + 4, cy - 10, cx + 16, cy + 4], fill=INK)
    d.arc([cx - 18, cy - 4, cx + 18, cy + 22], start=15, end=165, fill=INK, width=6)
    f = None
    for p in (r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\comicbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, 50)
                break
            except Exception:
                pass
    if f is None:
        return
    for dx in (-3, 0, 3):
        for dy in (-3, 0, 3):
            if dx or dy:
                d.text((cx + r + 42 + dx, cy - 30 + dy), name, font=f, fill=INK)
    d.text((cx + r + 42, cy - 30), name, font=f, fill=WHITE)


CHARACTERS = {"chick": chick, "cat": cat, "star": star, "bunny": bunny,
              "girl": girl}
