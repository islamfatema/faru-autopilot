# -*- coding: utf-8 -*-
"""Echo Heart's channel picture and banner.

The picture is Fatema's own artwork, fitted whole inside the circle YouTube
crops it to - 16:9 in a circle leaves room for 696x392, so nothing of hers is
cut away.

The banner is drawn here in the colours sampled from that artwork: the gold of
its lettering, the pink of its neon heart, and the plum-black behind both.
Everything that has to be read sits inside 1235x338 at the centre, which is
all a phone ever shows of a 2048x1152 banner.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
SOURCE = os.path.join(ASSETS, "source_banner.jpg")
# Her square artwork with her face in it. The wide banner above is cropped at
# the shoulders and has no face anywhere in the frame, so nothing fitted from
# it could ever show one.
PORTRAIT = os.path.join(HERE, "photo", "echoheart_round.jpg")

# Sampled from her artwork, not chosen.
GOLD = (254, 218, 154)
GOLD_DEEP = (212, 162, 86)
PINK = (247, 203, 216)
NEON = (255, 108, 164)
PLUM = (51, 28, 46)
INK = (26, 16, 15)

SCRIPT = "C:/Windows/Fonts/Gabriola.ttf"
SANS = "C:/Windows/Fonts/segoeuib.ttf"
SANS_ALT = "C:/Windows/Fonts/arialbd.ttf"


def _font(path, size, fallback=SANS_ALT):
    for p in (path, fallback):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def picture(size=800):
    """Her artwork, whole, inside the circle. Nothing cropped."""
    if os.path.exists(PORTRAIT):
        return _portrait_picture(size)
    if not os.path.exists(SOURCE):
        raise SystemExit(
            "echoheart/assets/source_banner.jpg is missing. It is deliberately "
            "not in this public repository - it holds a photograph. Put her "
            "original artwork there to rebuild the channel picture; the banner "
            "needs nothing and builds on its own.")
    src = Image.open(SOURCE).convert("RGB")
    out = Image.new("RGB", (size, size), INK)
    # A soft, darkened blow-up of her own image behind it, so the corners are
    # hers too rather than a flat block of colour.
    back = src.resize((size, int(size * src.height / src.width)), Image.LANCZOS)
    back = back.filter(ImageFilter.GaussianBlur(size * 0.05))
    back = Image.blend(Image.new("RGB", back.size, INK), back, 0.45)
    out.paste(back, (0, (size - back.height) // 2))
    # The largest 16:9 rectangle that fits inside a circle of this diameter.
    w = int(size / math.sqrt(1.0 + (9.0 / 16.0) ** 2)) - 6
    h = int(w * 9.0 / 16.0)
    out.paste(src.resize((w, h), Image.LANCZOS), ((size - w) // 2,
                                                  (size - h) // 2))
    return out


def _portrait_picture(size):
    """Her round design, kept clear of YouTube's circular crop.

    Its glowing ring runs right to the edge of the square - measured at 0 to
    2.2% in on the four sides - so a circle inscribed in that square shaves
    it. The design is set at 94% and the margin filled from her own image,
    blurred, so the whole ring survives with air around it.
    """
    src = Image.open(PORTRAIT).convert("RGB")
    inner = int(size * 0.94)
    back = src.resize((size, size), Image.LANCZOS)
    back = back.filter(ImageFilter.GaussianBlur(size * 0.06))
    back = Image.blend(Image.new("RGB", back.size, INK), back, 0.55)
    back.paste(src.resize((inner, inner), Image.LANCZOS),
               ((size - inner) // 2, (size - inner) // 2))
    return back


def _bloom(img, draw_fn, blur, strength=1.0):
    """Add a glow to img. ADDED, not blended.

    Image.blend(base, glow, 0.85) keeps only 15% of the base, so the plum
    behind the banner was being erased by its own glow and the whole thing
    came out flat black.
    """
    layer = Image.new("RGB", img.size, (0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    if strength != 1.0:
        layer = layer.point(lambda v: int(min(255, v * strength)))
    return ImageChops.add(img, layer)


def _heart(d, cx, cy, r, fill):
    """Filled, always. Outlined, it drew a triangle with two loose arcs."""
    lobe = r * 0.54
    top = cy - r * 0.26
    d.polygon([(cx - r * 0.97, top - lobe * 0.10),
               (cx + r * 0.97, top - lobe * 0.10),
               (cx, cy + r * 0.86)], fill=fill)
    for sx in (-1, 1):
        d.ellipse([cx + sx * r * 0.44 - lobe, top - lobe,
                   cx + sx * r * 0.44 + lobe, top + lobe], fill=fill)


# What a phone shows of a 2048x1152 banner: 1235x338, dead centre. Every
# readable thing on this banner is inside it.
SAFE_W, SAFE_H = 1235, 338


def _her(size):
    """Her face from the square artwork, as a disc that fades into the field.

    A hard circle stamped on a gradient reads as a sticker; the alpha is run
    down over the outer eighth so the edge dissolves instead.
    """
    src = Image.open(PORTRAIT).convert("RGB")
    W = src.width
    # Head and shoulders, measured off her composition, not the whole square -
    # at banner scale the full square would put her face at about 90px.
    box = (int(W * 0.22), int(W * 0.05), int(W * 0.72), int(W * 0.55))
    face = src.crop(box).resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    steps = max(1, size // 8)
    for i in range(steps):
        v = int(255 * (i + 1) / steps)
        r = size / 2 - (steps - 1 - i) * 0.5
        md.ellipse([size / 2 - r, size / 2 - r, size / 2 + r, size / 2 + r],
                   fill=v)
    return face, mask


def banner(W=2048, H=1152, with_portrait=False):
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    # Plum light pooling at the centre, falling to black at the edges.
    for i in range(160):
        t = i / 159.0
        rw, rh = W * (0.96 - t * 0.70), H * (1.25 - t * 0.92)
        col = tuple(int(INK[k] + (PLUM[k] - INK[k]) * (t ** 0.8) * 2.1)
                    for k in range(3))
        d.ellipse([W / 2 - rw / 2, H / 2 - rh / 2,
                   W / 2 + rw / 2, H / 2 + rh / 2], fill=col)

    # The arc sits low enough that its ends run off the bottom corners
    # rather than cutting across the top ones.
    ARC = [int(-W * 0.14), int(-H * 0.16), int(W * 1.14), int(H * 1.95)]
    img = _bloom(img, lambda dd: dd.arc(ARC, 204, 336, fill=(236, 120, 162),
                                        width=int(H * 0.022)), H * 0.030, 1.1)
    d = ImageDraw.Draw(img)
    d.arc(ARC, 204, 336, fill=(255, 196, 214), width=int(H * 0.009))

    cx, cy = W // 2, H // 2
    top = cy - SAFE_H // 2          # 407
    bottom = cy + SAFE_H // 2       # 745

    # Clear of the final "t" of Heart, which it was sitting on top of.
    hx, hy, hr = cx + 528, top + 96, 78  # moved with the title below
    img = _bloom(img, lambda dd: _heart(dd, hx, hy, hr, (226, 74, 130)), 30, 1.3)
    d = ImageDraw.Draw(img)
    _heart(d, hx, hy, hr, NEON)
    _heart(d, hx, hy - hr * 0.06, hr * 0.74, (255, 222, 236))

    # Measured, not guessed. Gabriola carries a lot of empty leading above
    # its capitals, so a y chosen by eye put the tops of E and H outside the
    # safe box - cut off on every phone.
    text = "Echo Heart"
    shift = 0
    if with_portrait:
        d_ = 318
        px, py = cx - 430, top + SAFE_H // 2 - 6
        face, mask = _her(d_)
        img = _bloom(img, lambda dd: dd.ellipse(
            [px - d_ // 2 - 8, py - d_ // 2 - 8,
             px + d_ // 2 + 8, py + d_ // 2 + 8], fill=(150, 70, 100)), 22, 1.0)
        img.paste(face, (px - d_ // 2, py - d_ // 2), mask)
        d = ImageDraw.Draw(img)
        d.ellipse([px - d_ // 2, py - d_ // 2, px + d_ // 2, py + d_ // 2],
                  outline=GOLD, width=5)
        shift = 210

    f = _font(SCRIPT, 470)
    while f.size > 120:
        box = d.textbbox((0, 0), text, font=f)
        # 170, not 212. The band is 338 tall and has to hold three rows:
        # title, waveform, subtitle. At 212 the subtitle had nowhere to go.
        if box[2] - box[0] <= 920 - shift and box[3] - box[1] <= 170:
            break
        f = _font(SCRIPT, f.size - 10)
    box = d.textbbox((0, 0), text, font=f)
    tx = cx - (box[2] + box[0]) / 2 - 56 + shift * 0.62
    ty = top + 26 - box[1]

    img = _bloom(img, lambda dd: dd.text((tx, ty), text, font=f,
                                         fill=GOLD_DEEP), 24, 0.85)
    d = ImageDraw.Draw(img)
    d.text((tx + 5, ty + 6), text, font=f, fill=(74, 44, 20))
    d.text((tx, ty), text, font=f, fill=GOLD)

    # One unbroken waveform. The gap in the middle read as a missing piece.
    base = top + 223
    for i in range(54):
        fr = (i - 26.5) / 26.5
        hgt = (9 + 15 * abs(math.sin(i * 1.63)) * (1.0 - abs(fr) ** 2 * 0.80))
        # With her portrait in the frame the waveform cannot stay centred on
        # the title: it ran straight across her chin. It spans from clear of
        # her disc to the heart instead.
        left = (cx - 238) if shift else (cx - 540)
        right = cx + shift * 0.62 + (540 - shift * 0.42)
        x = left + (right - left) * (i / 53.0)
        d.rounded_rectangle([int(x - 5), int(base - hgt), int(x + 5),
                             int(base + hgt)], radius=5,
                            fill=GOLD if i % 3 else PINK)

    fs = _font(SANS, 54)
    sub = "M U S I C   C H A N N E L"
    sw = d.textlength(sub, font=fs)
    # PIL draws text from its TOP-LEFT. Taking sy as the baseline put a
    # 54px face 70px lower than intended and YouTube cut the letters in half
    # on the live channel page. Placed by its own box now.
    sbox = d.textbbox((0, 0), sub, font=fs)
    sy = (bottom - 21) - sbox[3]
    scx = cx + shift * 0.62
    d.text((scx - sw / 2, sy), sub, font=fs, fill=(246, 232, 238))
    rule = sy + (sbox[1] + sbox[3]) / 2
    for side in (-1, 1):
        d.line([scx + side * (sw / 2 + 34), rule,
                scx + side * (sw / 2 + 118), rule],
               fill=GOLD_DEEP, width=5)
    return img


def main():
    os.makedirs(ASSETS, exist_ok=True)
    banner().save(os.path.join(ASSETS, "channel_banner.png"))
    print("channel_banner.png 2048x1152")
    if os.path.exists(SOURCE):
        picture().save(os.path.join(ASSETS, "channel_picture.png"))
        print("channel_picture.png 800x800")
    else:
        print("channel_picture.png skipped: source_banner.jpg is not here")
    return 0


if __name__ == "__main__":
    sys.exit(main())
