# -*- coding: utf-8 -*-
"""The one baby format where free production actually competes.

    python babytoons/sensory.py --minutes 15 --out sensory.mp4

Fatema's objection to the sleep video was exact: a baby does not watch it. A
parent puts it on. The views are real and the watch time is enormous, but
nothing happens on the screen, and she wants the baby looking.

A sensory video is the format where the baby really does look, and - unlike
nursery rhymes - it is one where this machine is not outclassed before it
starts. Channels built on simple bright shapes dancing to music have tens of
millions of views each. What that format needs is exactly what code is good
at and a studio is not required for:

    very high contrast - a newborn's vision resolves little else
    big, saturated, simple shapes with faces
    something moving in every frame, fast, and changing often
    things appearing and vanishing, so there is always a surprise
    a bright, bouncy, repetitive tune

What it does NOT need is the thing this machine cannot do: a singing voice.

Everything is drawn here and the music is synthesised, so a fifteen-minute
video and an hour cost the same - one seamless loop, repeated.
"""
import argparse
import colorsys
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import ImageDraw  # noqa: E402
import draw as D  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

SR = 44100
FPS = 24          # this one needs the frames; it is all motion
LOOP_SECS = 40    # short loop, because the motion is what carries it
BPM = 120

# Saturated and separated round the colour wheel: a baby sorts by colour long
# before it sorts by shape, so no two neighbours are close.
POP = [(255, 59, 83), (255, 170, 20), (255, 232, 32), (54, 212, 110),
       (32, 190, 235), (120, 110, 255), (255, 92, 190), (255, 255, 255)]


def tune(out_path, seconds):
    """A bouncy loop: a bright lead, a bass on the beat, a tick off it.

    Nothing clever. A baby wants a pulse it can feel and a shape it can
    predict, and predictability is the thing that keeps them watching rather
    than the thing that bores them.
    """
    if np is None:
        raise RuntimeError("numpy is needed")
    spb = 60.0 / BPM
    n = int(seconds * SR)
    buf = np.zeros(n + SR, dtype=np.float32)
    scale = [0, 2, 4, 7, 9, 12, 9, 7, 4, 2, 4, 7]    # pentatonic, always sweet
    base = 523.25                                    # C5, bright
    i = 0
    t = 0.0
    while t < seconds:
        semi = scale[i % len(scale)]
        f = base * (2.0 ** (semi / 12.0))
        secs = spb * (0.5 if i % 4 in (1, 3) else 1.0)
        k = int(t * SR)
        m = int(min(secs * 2.2, 1.1) * SR)
        tt = np.linspace(0.0, m / float(SR), m, endpoint=False)
        env = np.exp(-6.0 * tt) * (1 - np.exp(-tt * 400))
        note = env * (np.sin(2 * np.pi * f * tt)
                      + 0.4 * np.sin(4 * np.pi * f * tt)) * 0.42
        buf[k:k + m] += note.astype(np.float32)[:len(buf) - k]
        if i % 2 == 0:                               # bass
            mb = int(spb * 1.6 * SR)
            tb = np.linspace(0.0, mb / float(SR), mb, endpoint=False)
            eb = np.exp(-5.0 * tb) * (1 - np.exp(-tb * 200))
            buf[k:k + mb] += (eb * np.sin(2 * np.pi * (f / 4.0) * tb)
                              * 0.34).astype(np.float32)[:len(buf) - k]
        mt = int(0.05 * SR)                          # tick
        tt2 = np.linspace(0.0, mt / float(SR), mt, endpoint=False)
        buf[k:k + mt] += (np.exp(-70 * tt2) * np.sin(2 * np.pi * 2300 * tt2)
                          * 0.14).astype(np.float32)[:len(buf) - k]
        t += secs
        i += 1
    peak = float(np.max(np.abs(buf))) or 1.0
    buf = buf[:n] / peak * 0.80
    f_in = int(0.5 * SR)
    buf[:f_in] *= np.linspace(0.0, 1.0, f_in)
    buf[-f_in:] *= np.linspace(1.0, 0.0, f_in)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype("<i2").tobytes())
    return seconds


def face(d, x, y, r, open_mouth=0.5):
    """Two eyes and a smile on anything. A baby finds a face before it finds
    anything else in a picture, and will hold on one for far longer."""
    for sx in (-1, 1):
        ex = x + sx * r * 0.34
        d.ellipse([ex - r * 0.19, y - r * 0.26, ex + r * 0.19, y + r * 0.1],
                  fill=(255, 255, 255))
        d.ellipse([ex - r * 0.1, y - r * 0.17, ex + r * 0.1, y + r * 0.03],
                  fill=(20, 20, 30))
    mh = r * 0.2 * open_mouth
    d.ellipse([x - r * 0.26, y + r * 0.18 - mh, x + r * 0.26, y + r * 0.18 + mh],
              fill=(30, 25, 40))
    d.ellipse([x - r * 0.26, y + r * 0.18, x + r * 0.26, y + r * 0.18 + mh],
              fill=(255, 110, 140))


def shape(d, kind, x, y, r, col, spin, mouth):
    """Draw the thing being taught.

    `kind` is one of five abstract forms, or the NAME of one of the 26 real
    drawings in objects.py. The abstract ones came first and are still right
    for a shapes lesson, but they were being used for everything: the animal
    lesson taught "COW" over a plain red circle and "DUCK" over a green one.
    A baby has no way to tell those apart, and nothing to look at either.
    """
    if isinstance(kind, str):
        import objects as _OBJ
        fn = _OBJ.BY_NAME.get(kind)
        if fn is not None:
            fn(d, x, y, r, (spin / 3.0) % 1.0)
            return
        kind = 0
    if kind == 0:        # ball
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    elif kind == 1:      # square, tilted
        pts = []
        for i in range(4):
            a = spin + math.pi / 4 + i * math.pi / 2
            pts.append((x + math.cos(a) * r * 1.22, y + math.sin(a) * r * 1.22))
        d.polygon(pts, fill=col)
    elif kind == 2:      # star
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5 + spin
            rr = r * 1.25 if i % 2 == 0 else r * 0.56
            pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
        d.polygon(pts, fill=col)
    elif kind == 3:      # flower
        for i in range(7):
            a = 2 * math.pi * i / 7 + spin
            d.ellipse([x + math.cos(a) * r * 0.66 - r * 0.46,
                       y + math.sin(a) * r * 0.66 - r * 0.46,
                       x + math.cos(a) * r * 0.66 + r * 0.46,
                       y + math.sin(a) * r * 0.66 + r * 0.46], fill=col)
        d.ellipse([x - r * 0.52, y - r * 0.52, x + r * 0.52, y + r * 0.52],
                  fill=(255, 255, 255))
    else:                # heart
        d.ellipse([x - r, y - r * 0.9, x, y + r * 0.1], fill=col)
        d.ellipse([x, y - r * 0.9, x + r, y + r * 0.1], fill=col)
        d.polygon([(x - r * 0.95, y - r * 0.2), (x + r * 0.95, y - r * 0.2),
                   (x, y + r * 1.05)], fill=col)
    face(d, x, y, r, mouth)


def frame(s, u, beat_u, n_beats):
    """One frame of the loop. Everything loops in whole cycles."""
    a = 2 * math.pi * u
    # the ground is black - the strongest contrast there is, and what this
    # format is actually built on
    s.d.rectangle([0, 0, s.w, s.h], fill=(8, 8, 14))
    # a slow colour wash behind, so the screen is never truly static
    hue = (u * 1.0) % 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.55, 0.22)
    s.d.ellipse([-s.w * 0.4, s.h * 0.12, s.w * 1.4, s.h * 0.88],
                fill=(int(r * 255), int(g * 255), int(b * 255)))

    # five dancers crossing the screen on their own cycles
    for i in range(5):
        phase = (u * (1 + (i % 3)) + i / 5.0) % 1.0
        x = s.w * (0.5 + 0.40 * math.sin(2 * math.pi * phase + i))
        y = s.h * (0.30 + 0.34 * (0.5 + 0.5 * math.sin(a * (1 + i % 2) + i * 1.7)))
        pulse = 1.0 + 0.22 * math.sin(2 * math.pi * beat_u - i * 0.6)
        rr = (120 + 34 * ((i * 7) % 3)) * pulse
        shape(s.d, i % 5, x, y, rr, POP[i % len(POP)],
              a * (1 + i % 3), 0.4 + 0.6 * abs(math.sin(2 * math.pi * beat_u)))

    # bubbles rising, each a whole trip, so the loop is seamless
    for i in range(10):
        p = ((u * (1.5 + (i % 3) * 0.5) + i / 10.0) % 1.0)
        bx = (i * 211) % s.w
        by = s.h * (1.05 - p * 1.15)
        br = 26 + (i % 4) * 12
        s.d.ellipse([bx - br, by - br, bx + br, by + br],
                    outline=POP[(i + 3) % len(POP)], width=10)
    D.brand(s)


def build(out, minutes=15):
    tmp = tempfile.mkdtemp(prefix="sensory")
    try:
        music = os.path.join(tmp, "m.wav")
        tune(music, LOOP_SECS)

        spb = 60.0 / BPM
        nframes = int(LOOP_SECS * FPS)
        for i in range(nframes):
            t = i / float(FPS)
            s = D.Scene(bg=(8, 8, 14))
            frame(s, i / float(nframes), (t / spb) % 1.0, int(LOOP_SECS / spb))
            s.img.save(os.path.join(tmp, "f%05d.png" % i))

        loop_mp4 = os.path.join(tmp, "loop.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(tmp, "f%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
                        "-g", str(FPS * 4), loop_mp4], check=True)

        want = minutes * 60
        loops = int(math.ceil(want / float(LOOP_SECS)))
        subprocess.run(["ffmpeg", "-v", "error", "-y",
                        "-stream_loop", str(loops - 1), "-i", loop_mp4,
                        "-stream_loop", str(loops - 1), "-i", music,
                        "-t", str(want), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "128k",
                        "-af", "afade=t=out:st=%d:d=4" % max(0, want - 4),
                        out], check=True)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=15)
    ap.add_argument("--out", default=os.path.join(HERE, "sensory.mp4"))
    a = ap.parse_args()
    print(build(a.out, a.minutes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
