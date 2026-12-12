# -*- coding: utf-8 -*-
"""Draw the cover a Short shows on the channel grid.

Opening History That Explains the World's Shorts tab, the picture on each
one is a frame YouTube chose from the middle of the video, so the covers
read:

    "in the nineteenth century."
    "That design reduced daily workplace injuries."   (with a second caption
                                                       ghosted behind it, from
                                                       a crossfade)

A sentence fragment in lower case is not a cover. It tells a visitor nothing
and it makes a grid of thirty of them look like a fault rather than a
library. The feed shows the first frame, which is fine; the GRID is what a
person sees when they arrive at the channel and decide whether to stay, and
that is the picture this sets.

    python tools/short_cover.py "Why Scissors Have That Shape" out.jpg
        [--brand "HISTORY THAT EXPLAINS THE WORLD"] [--image frame.jpg]

The video's own first frame is used as the background when one is given, so
the cover belongs to the video rather than being a card bolted onto it.
"""
import argparse
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720          # YouTube wants 16:9 even for a Short's thumbnail
FONTS = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "autopilot_history", "assets", "Anton-Regular.ttf"),
         r"C:\Windows\Fonts\ARLRDBD.TTF",
         r"C:\Windows\Fonts\impact.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def font(size):
    for p in FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def wrap(d, text, f, room):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= room or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def build(title, out, brand="", image=None):
    if image and os.path.exists(image):
        base = Image.open(image).convert("RGB")
        # a Short's frame is 9:16; fill the 16:9 cover with a blurred copy and
        # sit the real frame in the middle, so nothing is cropped away
        bg = base.resize((W, int(W * base.size[1] / base.size[0])), Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(26))
        top = max(0, (bg.size[1] - H) // 2)
        im = bg.crop((0, top, W, top + H))
        fh = H
        fw = int(fh * base.size[0] / base.size[1])
        im.paste(base.resize((fw, fh), Image.LANCZOS), ((W - fw) // 2, 0))
    else:
        im = Image.new("RGB", (W, H), (14, 16, 26))
    d = ImageDraw.Draw(im)

    # a dark band so the words hold against any frame behind them
    band = Image.new("RGBA", (W, 300), (8, 9, 16, 205))
    im.paste(Image.alpha_composite(
        im.crop((0, H - 300, W, H)).convert("RGBA"), band).convert("RGB"),
        (0, H - 300))

    text = re.sub(r"#\w+", "", title or "").strip(" -|")
    # Fit inside the band rather than centring on a number that happened to
    # look right: the first version put a two-line title 75px past the
    # bottom edge of the frame.
    BAND_TOP, BAND_H = H - 300, 300
    size = 104
    f = font(size)
    lines = wrap(d, text.upper(), f, int(W * 0.90))
    while size > 46 and (len(lines) > 3
                         or len(lines) * size * 1.10 > BAND_H - 24):
        size -= 6
        f = font(size)
        lines = wrap(d, text.upper(), f, int(W * 0.90))
    block = int(len(lines) * size * 1.10)
    y = BAND_TOP + (BAND_H - block) // 2
    for line in lines[:3]:
        tw = d.textlength(line, font=f)
        x = (W - tw) / 2
        for dx in (-5, 0, 5):
            for dy in (-5, 0, 5):
                if dx or dy:
                    d.text((x + dx, y + dy), line, font=f, fill=(8, 9, 16))
        d.text((x, y), line, font=f, fill=(255, 238, 170))
        y += int(size * 1.10)

    if brand:
        fb = font(34)
        bw = d.textlength(brand, font=fb)
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                if dx or dy:
                    d.text(((W - bw) / 2 + dx, 28 + dy), brand, font=fb,
                           fill=(8, 9, 16))
        d.text(((W - bw) / 2, 28), brand, font=fb, fill=(240, 240, 250))
    im.save(out, quality=92)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("title")
    ap.add_argument("out")
    ap.add_argument("--brand", default="")
    ap.add_argument("--image", default="")
    a = ap.parse_args()
    print(build(a.title, a.out, a.brand, a.image or None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
