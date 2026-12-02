# -*- coding: utf-8 -*-
"""A nursery rhyme as a two-minute cartoon, moving on the notes.

    python babytoons/song.py --rhyme twinkle --verses 6 --out twinkle.mp4

Three things were wrong with the first attempt and all three are what decide
whether a two-year-old stays:

  - it was 21 seconds. A toddler video is one to three minutes, because the
    song is sung four, five, six times - repetition is not padding for this
    audience, it is the thing they came for. Each verse here changes the
    character, the place and the colours while the tune stays identical, so
    it is familiar and never the same screen twice.
  - the character was small and the sky filled up with clutter until you
    could not find it. It is big now, it owns the middle of the frame, and
    the background never competes with it.
  - nothing happened. It travels across the scene, it reaches the thing it
    was going towards at the end of the verse, and it reacts.

The song comes from music.py - public-domain melodies, synthesised, free -
and hands back the time of every note, so the picture lands on the beat
rather than near it.
"""
import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import ImageFont  # noqa: E402
import draw as D  # noqa: E402
import music as M  # noqa: E402
import sing as S  # noqa: E402

FPS = 20          # plenty for flat animation, and a fifth cheaper than 24

FONTS = [os.path.join(HERE, "assets", "Baloo2-ExtraBold.ttf"),
         r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\comicbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

# Each verse is a different world. Same tune, new everything else - which is
# how a toddler gets the repetition they want without the same screen twice.
VERSES = [
    {"who": "star", "sky": (36, 42, 96), "sky2": (84, 74, 160),
     "ground": (58, 92, 96), "night": True, "prop": "stars"},
    {"who": "chick", "sky": (122, 206, 255), "sky2": (176, 230, 255),
     "ground": (124, 214, 122), "night": False, "prop": "flowers"},
    {"who": "cat", "sky": (255, 196, 150), "sky2": (255, 228, 176),
     "ground": (150, 200, 130), "night": False, "prop": "balloons"},
    {"who": "bunny", "sky": (160, 220, 210), "sky2": (208, 242, 236),
     "ground": (118, 196, 158), "night": False, "prop": "bubbles"},
    {"who": "star", "sky": (92, 76, 150), "sky2": (150, 120, 200),
     "ground": (70, 78, 120), "night": True, "prop": "stars"},
    {"who": "bunny", "sky": (255, 170, 190), "sky2": (255, 214, 226),
     "ground": (236, 160, 186), "night": False, "prop": "balloons"},
]


def font(size):
    for p in FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def lyric_band(s, text, grow=0.0):
    """The words in a solid band across the bottom. A caption floating over a
    busy background is unreadable at phone size, and these are the words a
    parent sings along to."""
    h = 230
    y = s.h - h
    s.d.rectangle([0, y, s.w, s.h], fill=(255, 255, 255))
    s.d.rectangle([0, y, s.w, y + 12], fill=(255, 214, 64))
    # Shrink until it actually fits. Picking a size from the character count
    # put "TWINKLE TWINKLE LITTLE STAR" off both edges of the frame.
    room = s.w - 90
    size = int(118 + 10 * grow)
    f = font(size)
    w = s.d.textlength(text, font=f)
    while w > room and size > 34:
        size -= 4
        f = font(size)
        w = s.d.textlength(text, font=f)
    s.d.text(((s.w - w) / 2, y + (h - size) / 2 - 14), text, font=f,
             fill=(54, 46, 62))


def gradient(s, top, bottom):
    for i in range(0, s.h, 6):
        k = i / float(s.h)
        s.d.rectangle([0, i, s.w, i + 6],
                      fill=(int(top[0] + (bottom[0] - top[0]) * k),
                            int(top[1] + (bottom[1] - top[1]) * k),
                            int(top[2] + (bottom[2] - top[2]) * k)))


def backdrop(s, v, t, props):
    gradient(s, v["sky"], v["sky2"])
    if v["night"]:
        mx, my, mr = s.w - 250, 330, 120
        s.d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 246, 206))
        s.d.ellipse([mx - mr * 0.5, my - mr * 0.6, mx + mr * 0.2, my + mr * 0.1],
                    fill=(246, 236, 190))
    else:
        cx, cy, r = s.w - 230, 300, 118
        for i in range(12):
            a = 2 * math.pi * i / 12 + t * 0.7
            s.d.line([cx + math.cos(a) * (r + 26), cy + math.sin(a) * (r + 26),
                      cx + math.cos(a) * (r + 88), cy + math.sin(a) * (r + 88)],
                     fill=(255, 214, 64), width=18)
        s.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 214, 64))
        for k, (bx, by, sc) in enumerate(((140, 420, 1.0), (680, 250, 0.7))):
            s.cloud((bx + t * (26 + 12 * k)) % (s.w + 420) - 210, by, sc)

    # the things that appear one per note, in a single tidy row, never on top
    # of the character
    for p in props:
        px, py, pr, born, kind = p["x"], p["y"], p["r"], p["t"], p["kind"]
        age = t - born
        if age < 0:
            continue
        pop = D.ease(min(1.0, age * 3.0))
        r = pr * pop * (1.0 + 0.09 * math.sin(t * 4 + px))
        if r < 2:
            continue
        if kind == "stars":
            pts = []
            for i in range(10):
                a = -math.pi / 2 + i * math.pi / 5
                rr = r if i % 2 == 0 else r * 0.44
                pts.append((px + math.cos(a) * rr, py + math.sin(a) * rr))
            s.d.polygon(pts, fill=(255, 231, 128))
        elif kind == "flowers":
            for i in range(6):
                a = 2 * math.pi * i / 6
                s.d.ellipse([px + math.cos(a) * r * 0.6 - r * 0.42,
                             py + math.sin(a) * r * 0.6 - r * 0.42,
                             px + math.cos(a) * r * 0.6 + r * 0.42,
                             py + math.sin(a) * r * 0.6 + r * 0.42],
                            fill=(255, 255, 255), outline=D.INK, width=4)
            s.d.ellipse([px - r * 0.4, py - r * 0.4, px + r * 0.4, py + r * 0.4],
                        fill=(255, 214, 64), outline=D.INK, width=4)
        elif kind == "balloons":
            col = [(240, 90, 92), (86, 158, 240), (96, 196, 110),
                   (173, 136, 255)][int(px) % 4]
            fly = math.sin(t * 2 + px) * 14
            s.d.line([px, py + fly + r, px, py + fly + r + 70],
                     fill=D.INK, width=5)
            s.d.ellipse([px - r * 0.82, py + fly - r, px + r * 0.82, py + fly + r],
                        fill=col, outline=D.INK, width=6)
        else:  # bubbles
            s.d.ellipse([px - r, py - r, px + r, py + r],
                        fill=None, outline=(255, 255, 255), width=9)
            s.d.ellipse([px - r * 0.45, py - r * 0.6, px - r * 0.1, py - r * 0.25],
                        fill=(255, 255, 255))

    # ground
    s.d.ellipse([-300, s.h * 0.70, s.w * 0.8, s.h * 0.70 + 700], fill=v["ground"])
    s.d.ellipse([s.w * 0.34, s.h * 0.74, s.w + 300, s.h * 0.74 + 700],
                fill=tuple(max(0, c - 18) for c in v["ground"]))


def build(rhyme, out, bpm=96, verses=6, engine="edge"):
    tmp = tempfile.mkdtemp(prefix="song")
    try:
        bed = os.path.join(tmp, "bed.wav")
        beats, total = M.render_song(rhyme, bed, bpm=bpm, repeats=verses)

        # The voice sings the words onto the notes. Without it this is a
        # music box with pictures; a toddler is listening for a voice.
        wav = bed
        vocal = os.path.join(tmp, "vocal.wav")
        if S.speak_lines(rhyme, beats, vocal, engine=engine):
            mixed = os.path.join(tmp, "mix.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", bed, "-i", vocal,
                            "-filter_complex",
                            # the bed sits under the voice, not beside it
                            "[0:a]volume=0.42[b];[1:a]volume=1.0[v];"
                            "[b][v]amix=inputs=2:normalize=0,alimiter=limit=0.94",
                            "-ar", "44100", "-ac", "1", mixed], check=True)
            wav = mixed
        else:
            print("  no voice this run - the music plays alone", flush=True)
        notes_per_verse = len(M.MELODIES[rhyme]["notes"])

        # one prop per note, in a neat arc above the character
        # One prop per note, in a single row of seven, big. The first attempt
        # put one per note with no limit and the sky filled with a hundred
        # tiny shapes you could not find the character in - which is the
        # opposite of what this audience needs.
        props = []
        for b in beats:
            i = b["i"] % 7
            v = VERSES[b["repeat"] % len(VERSES)]
            props.append({"x": 1080 * 0.12 + i * (1080 * 0.76 / 6.0),
                          "y": 620, "r": 84, "t": b["t"],
                          "kind": v["prop"], "verse": b["repeat"]})

        nframes = int((total + 0.7) * FPS)
        title = M.MELODIES[rhyme]["title"].upper()
        for fi in range(nframes):
            t = fi / float(FPS)
            cur, u = None, 0.0
            for b in beats:
                if b["t"] <= t < b["t"] + b["secs"]:
                    cur, u = b, (t - b["t"]) / b["secs"]
                    break
            vi = (cur["repeat"] if cur else 0) % len(VERSES)
            v = VERSES[vi]
            s = D.Scene(bg=v["sky"])
            # only this verse's props, so the screen never fills with clutter
            # only this verse's props - the screen starts clean every verse
            vnow = cur["repeat"] if cur else 0
            live = [p for p in props if p["verse"] == vnow and p["t"] <= t]
            backdrop(s, v, t, live)

            # The character crosses the scene over the verse and lands on
            # every note. Low notes sit lower than high ones, so the tune can
            # be seen as well as heard.
            prog = (cur["i"] / float(max(1, notes_per_verse - 1))) if cur else 0.0
            x = s.w * (0.22 + 0.56 * prog)
            pitch = M.freq(cur["note"]) if cur else M.freq("E4")
            lift = (pitch - 250.0) / 190.0 * 110.0
            hop = D.bounce(u, 170) if cur else 0.0
            y = s.h * 0.56 - lift - hop
            D.CHARACTERS[v["who"]](s, x, y, 250, t,
                                   talking=(0.9 if cur and u < 0.5 else 0.0))

            D.brand(s)
            # The band carries the LINE, not one syllable. A toddler is not
            # reading it; the parent is, and they are singing along.
            line = ""
            if cur:
                for a2, z2, txt in M.LINES.get(rhyme, []):
                    if a2 <= cur["i"] <= z2:
                        line = txt
                        break
            lyric_band(s, (line or title).upper() if (line or t < 2.0) else "",
                       D.ease(min(1.0, u * 3)) if cur else 0.0)
            s.img.save(os.path.join(tmp, "f%05d.png" % fi))

        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(tmp, "f%05d.png"), "-i", wav,
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                        "-c:a", "aac", "-b:a", "160k", "-shortest", out],
                       check=True)
        return out, total
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rhyme", default="twinkle", choices=sorted(M.MELODIES))
    ap.add_argument("--out", default=os.path.join(HERE, "song.mp4"))
    ap.add_argument("--bpm", type=int, default=96)
    ap.add_argument("--verses", type=int, default=6)
    ap.add_argument("--engine", default="edge", choices=["edge", "sapi"])
    a = ap.parse_args()
    out, total = build(a.rhyme, a.out, a.bpm, a.verses, a.engine)
    print("%s  %.0f seconds" % (out, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
