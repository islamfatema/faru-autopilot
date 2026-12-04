# -*- coding: utf-8 -*-
"""Draw the thumbnail. On a kids channel it is most of the click.

Nobody browsing this channel is two years old. A parent scrolls a wall of
nearly identical bright rectangles and picks one in under a second, and what
they pick on is the picture: one enormous face, three or four words they can
read at thumb size, and a colour that is not the colour of the one next to
it.

Until now these videos went up with whatever frame YouTube happened to grab -
usually the wobbling box with a question mark on it, which says nothing about
what the video teaches and looks the same for every topic.

    from thumb import draw
    draw("colours", "RED", path)

Rules this follows, all of them about being read at 120 pixels wide:
    one subject, filling the frame
    at most four words, in the largest type that fits
    a heavy outline on everything, because the background behind it is
      another video's thumbnail
    the channel mark small, bottom right, never over the face
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import sensory as SEN  # noqa: E402

W, H = 1280, 720
FONTS = [r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\comicbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

# A different wash per topic, so four videos in a row do not look like one.
WASH = {
    "colours": ((255, 92, 140), (255, 180, 80)),
    "numbers": ((70, 140, 255), (110, 220, 255)),
    "animals": ((80, 200, 120), (230, 240, 110)),
    "shapes": ((150, 110, 255), (255, 140, 210)),
}
HEADLINE = {
    "colours": "LEARN\nCOLORS",
    "numbers": "LEARN TO\nCOUNT",
    "animals": "ANIMAL\nSOUNDS",
    "shapes": "LEARN\nSHAPES",
}


def font(size):
    for p in FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def outlined(d, xy, text, f, fill, out=(20, 18, 34), w=9):
    x, y = xy
    for dx in range(-w, w + 1, 3):
        for dy in range(-w, w + 1, 3):
            if dx or dy:
                d.text((x + dx, y + dy), text, font=f, fill=out)
    d.text((x, y), text, font=f, fill=fill)


def fit(d, text, room, start=190, floor=48):
    size = start
    f = font(size)
    while d.textlength(text, font=f) > room and size > floor:
        size -= 6
        f = font(size)
    return f


def draw(topic, word, path, shape_i=0, colour=(255, 59, 83)):
    """One big character, the lesson's name, and the word being taught."""
    img = Image.new("RGB", (W, H), (16, 14, 30))
    d = ImageDraw.Draw(img)
    a, b = WASH.get(topic, ((255, 120, 120), (255, 200, 120)))
    for i in range(0, H, 5):
        k = i / float(H)
        d.rectangle([0, i, W, i + 5],
                    fill=(int(a[0] + (b[0] - a[0]) * k),
                          int(a[1] + (b[1] - a[1]) * k),
                          int(a[2] + (b[2] - a[2]) * k)))
    # a few small shapes scattered behind, never near the face
    for i in range(7):
        x = 60 + (i * 211) % (W - 120)
        y = 60 + (i * 97) % 140 + (0 if i % 2 else H - 220)
        SEN.shape(d, (i + 2) % 5, x, y, 36, SEN.POP[(i + 1) % len(SEN.POP)],
                  0.4 * i, 0.5)

    # THE face: one subject, enormous, left of centre
    SEN.shape(d, shape_i % 5, 352, H * 0.52, 236, colour, 0.25, 0.75)

    # the lesson's name, two short lines, right side
    head = HEADLINE.get(topic, topic.upper())
    y = 112
    for line in head.split("\n"):
        f = fit(d, line, W - 700, start=132)
        outlined(d, (690, y), line, f, (255, 255, 255))
        y += int(f.size * 1.02)

    # the word this one is about, in a slab under it
    if word:
        f2 = fit(d, word.upper(), W - 720, start=150)
        tw = d.textlength(word.upper(), font=f2)
        bx, by = 690, y + 24
        d.rounded_rectangle([bx - 22, by - 14, bx + tw + 22, by + f2.size + 26],
                            radius=26, fill=(255, 255, 255))
        d.text((bx, by), word.upper(), font=f2, fill=(32, 28, 50))

    # the channel mark, small, out of the way
    f3 = font(40)
    mark = "LuluLand Baby"
    mw = d.textlength(mark, font=f3)
    outlined(d, (W - mw - 34, H - 68), mark, f3, (255, 236, 150), w=6)
    img.save(path, quality=92)
    return path


if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "colours"
    w = sys.argv[2] if len(sys.argv) > 2 else "RED"
    print(draw(t, w, os.path.join(HERE, "thumb_%s.jpg" % t)))
