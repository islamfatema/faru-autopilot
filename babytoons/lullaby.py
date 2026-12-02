# -*- coding: utf-8 -*-
"""An hour of lullaby, rendered in about four minutes, for nothing.

    python babytoons/lullaby.py --tune brahms --minutes 60 --out sleep.mp4

Fatema's goal is views, and this is the honest answer to it within the one
hard rule that nothing may be bought. Nursery-rhyme videos are judged against
Cocomelon and Pinkfong - 3D studios with real singers - and a free, flat,
code-drawn cartoon with a text-to-speech voice loses that comparison before
anybody watches it. The singing voice is the weakest part of this machine and
it is the most important part of that format.

A sleep video removes exactly that weakness:

  - nobody sings. The music is the whole soundtrack, and gentle synthesised
    music-box bells are genuinely competitive with what is already there.
  - nobody is looking closely. The screen is meant to be almost still; that
    is the product, not a compromise.
  - it is an hour long. YouTube pays attention to watch time more than to
    anything else, and long-form minutes are also the only ones that count
    towards the 4,000-hour monetisation gate - Shorts minutes never have.

And the economics of making it are the reason it is possible at all: an hour
of video is not an hour of work. A seamless ninety-second loop is drawn once
and repeated by ffmpeg, and a four-minute piece of music is looped under it.
The render is a few minutes whatever length is asked for.

What is NOT claimed: that this will reach a million views. Nothing here can
promise that. It is the format where free production competes rather than the
one where it cannot.
"""
import argparse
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

import draw as D  # noqa: E402

try:
    import numpy as np
except ImportError:
    np = None

SR = 44100
FPS = 15          # a sleep video is almost still; 15 is plenty and 25% cheaper
LOOP_SECS = 90    # the length of the seamless picture loop

# Melodies old enough to belong to nobody, written slow. Each entry is
# (note, beats) and the tempo below is deliberately funereal - a lullaby at
# the speed of a nursery rhyme is a nursery rhyme.
TUNES = {
    "brahms": {   # Brahms' Wiegenlied, 1868
        "title": "Brahms Lullaby",
        "bpm": 52,
        "notes": [("E4", 1), ("E4", 1), ("G4", 2), ("E4", 1), ("E4", 1), ("G4", 2),
                  ("E4", 1), ("G4", 1), ("C5", 2), ("B4", 2), ("A4", 2), ("A4", 2),
                  ("G4", 4),
                  ("D4", 1), ("E4", 1), ("F4", 2), ("D4", 1), ("E4", 1), ("F4", 2),
                  ("D4", 1), ("F4", 1), ("B4", 2), ("A4", 2), ("G4", 2), ("B4", 2),
                  ("C5", 4)],
    },
    "rockabye": {
        "title": "Rock-a-bye Baby",
        "bpm": 54,
        "notes": [("G4", 2), ("E4", 1), ("G4", 2), ("E4", 1), ("G4", 2), ("E4", 1),
                  ("C5", 3), ("A4", 3),
                  ("F4", 2), ("D4", 1), ("F4", 2), ("D4", 1), ("F4", 2), ("D4", 1),
                  ("B4", 3), ("G4", 3)],
    },
    "twinkle_slow": {
        "title": "Twinkle Twinkle",
        "bpm": 50,
        "notes": [("C4", 2), ("C4", 2), ("G4", 2), ("G4", 2), ("A4", 2), ("A4", 2),
                  ("G4", 4), ("F4", 2), ("F4", 2), ("E4", 2), ("E4", 2),
                  ("D4", 2), ("D4", 2), ("C4", 4)],
    },
    "allthrough": {
        "title": "All Through the Night",
        "bpm": 52,
        "notes": [("C5", 2), ("B4", 1), ("A4", 1), ("G4", 2), ("A4", 2),
                  ("B4", 2), ("C5", 2), ("D5", 4),
                  ("C5", 2), ("B4", 1), ("A4", 1), ("G4", 2), ("A4", 2),
                  ("B4", 2), ("A4", 2), ("G4", 4)],
    },
}

_STEP = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6,
         "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def freq(note):
    if not note or note == "R":
        return 0.0
    return 440.0 * (2.0 ** ((_STEP[note[:-1]] + (int(note[-1]) - 4) * 12 - 9) / 12.0))


def music_box(f, secs, amp=0.5):
    """A music-box note: a bell with a long tail and nothing harsh in it.

    numpy because an hour of audio in Python loops takes longer than the
    video does, and the point of the whole design is that length is free.
    """
    n = int(secs * SR)
    t = np.linspace(0.0, secs, n, endpoint=False)
    env = np.exp(-2.1 * t) * (1.0 - np.exp(-t * 180.0))
    wave_ = (np.sin(2 * np.pi * f * t)
             + 0.30 * np.sin(4 * np.pi * f * t)
             + 0.12 * np.sin(6 * np.pi * f * t)
             + 0.05 * np.sin(8.02 * np.pi * f * t))   # a touch inharmonic, like metal
    return (env * wave_ * amp).astype(np.float32)


def pad(f, secs, amp=0.11):
    """A soft held chord under the melody, so there is never silence."""
    n = int(secs * SR)
    t = np.linspace(0.0, secs, n, endpoint=False)
    swell = 0.5 - 0.5 * np.cos(2 * np.pi * t / max(0.01, secs))
    v = np.zeros(n, dtype=np.float32)
    for mult, a in ((1.0, 1.0), (1.5, 0.55), (2.0, 0.35)):
        v += (a * np.sin(2 * np.pi * f * mult * t
                         + 0.6 * np.sin(2 * np.pi * 0.12 * t))).astype(np.float32)
    return (v * swell * amp).astype(np.float32)


def render_music(tune, out_path, minutes_hint=4.0):
    """One pass of the tune, repeated until it is a few minutes long, written
    so that its end runs into its beginning without a seam."""
    if np is None:
        raise RuntimeError("numpy is needed for the music")
    T = TUNES[tune]
    spb = 60.0 / T["bpm"]
    one_pass = sum(b for _, b in T["notes"]) * spb
    repeats = max(1, int(round((minutes_hint * 60.0) / one_pass)))
    total = one_pass * repeats + 2.0
    buf = np.zeros(int(total * SR) + SR, dtype=np.float32)

    t = 1.0
    for _ in range(repeats):
        bar = 0.0
        for note, beats in T["notes"]:
            secs = beats * spb
            f = freq(note)
            n = music_box(f, min(secs * 2.4, 6.0))
            i = int(t * SR)
            buf[i:i + len(n)] += n[:len(buf) - i]
            if bar % 4 < 0.001:                      # a pad under each bar
                p = pad(freq(note[0] + "3"), secs * 4.2)
                buf[i:i + len(p)] += p[:len(buf) - i]
            bar = (bar + beats) % 8
            t += secs
    peak = float(np.max(np.abs(buf))) or 1.0
    buf = (buf / peak * 0.68)
    # fade the very start and end so a loop join cannot click
    f_in = int(1.2 * SR)
    buf[:f_in] *= np.linspace(0.0, 1.0, f_in)
    buf[-f_in:] *= np.linspace(1.0, 0.0, f_in)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype("<i2").tobytes())
    return total


def sleep_frame(s, u, who="bunny"):
    """One frame of the loop. u runs 0..1 and everything must return to where
    it started, or the loop will jump every ninety seconds all night."""
    a = 2 * math.pi * u
    # deep night sky, breathing very slightly
    top = (18, 22, 58)
    bot = (46, 40, 92)
    k = 0.5 + 0.5 * math.sin(a)
    for i in range(0, s.h, 8):
        y = i / float(s.h)
        s.d.rectangle([0, i, s.w, i + 8], fill=(
            int(top[0] + (bot[0] - top[0]) * y + 6 * k),
            int(top[1] + (bot[1] - top[1]) * y + 5 * k),
            int(top[2] + (bot[2] - top[2]) * y + 8 * k)))
    # stars, each twinkling on its own cycle, all whole cycles so they loop
    for i in range(46):
        sx = (i * 173) % s.w
        sy = 120 + (i * 97) % int(s.h * 0.56)
        cyc = 1 + (i % 4)
        tw = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(a * cyc + i))
        r = (3 + (i % 4)) * tw
        s.d.ellipse([sx - r, sy - r, sx + r, sy + r],
                    fill=(255, 250, 220))
    # the moon drifts a whole circle, so it is where it began at the end
    mx = s.w * 0.72 + math.cos(a) * 70
    my = 360 + math.sin(a) * 40
    mr = 128
    s.d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 248, 214))
    s.d.ellipse([mx - mr * 0.5, my - mr * 0.6, mx + mr * 0.22, my + mr * 0.12],
                fill=(246, 238, 198))
    # clouds, crossing the frame exactly once
    for j, (base_y, sc, speed) in enumerate(((520, 1.1, 1.0), (780, 0.8, 1.0))):
        x = ((u * speed + j * 0.5) % 1.0) * (s.w + 700) - 350
        s.cloud(x, base_y, sc)
    # hills
    s.d.ellipse([-340, s.h * 0.72, s.w * 0.82, s.h * 0.72 + 760], fill=(40, 58, 78))
    s.d.ellipse([s.w * 0.36, s.h * 0.76, s.w + 340, s.h * 0.76 + 760], fill=(30, 46, 66))
    # the sleeper, breathing once every few seconds - whole cycles again
    breathe = math.sin(a * 6)
    cy = s.h * 0.80 + breathe * 10
    D.CHARACTERS[who](s, s.w * 0.5, cy, int(190 + breathe * 6), u * 0.0)
    # closed eyes over the open ones - a sleeping face, not a staring one
    for sx in (-1, 1):
        ex = s.w * 0.5 + sx * 190 * 0.52
        s.d.ellipse([ex - 62, cy - 190 * 0.16 - 46, ex + 62, cy - 190 * 0.16 + 46],
                    fill=(255, 249, 232) if who == "bunny" else None)
        s.d.arc([ex - 34, cy - 190 * 0.16 - 26, ex + 34, cy - 190 * 0.16 + 24],
                start=200, end=340, fill=D.INK, width=8)
    # three Zs, rising and fading, looping
    for zi in range(3):
        p = ((u * 2 + zi / 3.0) % 1.0)
        if p > 0.85:
            continue
        zx = s.w * 0.5 + 150 + p * 120
        zy = cy - 240 - p * 260
        sz = int(44 + zi * 10)
        s.d.text((zx, zy), "z", fill=(235, 235, 255))
    D.brand(s)


def build(tune, out, minutes=60, who="bunny"):
    tmp = tempfile.mkdtemp(prefix="lullaby")
    try:
        music = os.path.join(tmp, "music.wav")
        mus_secs = render_music(tune, music, minutes_hint=4.0)

        nframes = int(LOOP_SECS * FPS)
        for i in range(nframes):
            s = D.Scene(bg=(18, 22, 58))
            sleep_frame(s, i / float(nframes), who)
            s.img.save(os.path.join(tmp, "f%05d.png" % i))

        loop_mp4 = os.path.join(tmp, "loop.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(tmp, "f%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
                        "-g", str(FPS * 4), loop_mp4], check=True)

        want = minutes * 60
        vloops = int(math.ceil(want / float(LOOP_SECS)))
        aloops = int(math.ceil(want / float(mus_secs)))
        subprocess.run(["ffmpeg", "-v", "error", "-y",
                        "-stream_loop", str(vloops - 1), "-i", loop_mp4,
                        "-stream_loop", str(aloops - 1), "-i", music,
                        "-t", str(want),
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                        "-af", "afade=t=in:st=0:d=4,afade=t=out:st=%d:d=8"
                        % max(0, want - 8),
                        out], check=True)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tune", default="brahms", choices=sorted(TUNES))
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--who", default="bunny", choices=sorted(D.CHARACTERS))
    ap.add_argument("--out", default=os.path.join(HERE, "sleep.mp4"))
    a = ap.parse_args()
    print(build(a.tune, a.out, a.minutes, a.who))
    return 0


if __name__ == "__main__":
    sys.exit(main())
