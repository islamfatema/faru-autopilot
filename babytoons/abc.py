# -*- coding: utf-8 -*-
"""A for Apple: the letter, the word, the spelling, then a line worth hearing.

Fatema asked for this one by name - "A for apple, then spelling dekhao apple,
tarpor english bolo apple is good for health it keeps you away from doctor" -
funny, interesting, but learning.

It is also the answer to her standing order that no channel upload a
duplicate. The learning machine had four topics and four variants: sixteen
distinct lessons, published five a day, so the whole bank emptied in three
days and from the fourth every upload repeated one by design. No gate can fix
that - a gate would only stop the channel. More lessons can. Twenty-six
letters against four topics is 104 combinations with the same four hosts, so
nothing repeats for three weeks instead of three days.

    python babytoons/abc.py --letter A --engine sapi --out _a.mp4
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

import draw as D            # noqa: E402
import learn as L           # noqa: E402
import objects as OBJ       # noqa: E402
import sensory as SEN       # noqa: E402
import sfx as FX            # noqa: E402

FPS = L.FPS
INK = (54, 46, 62)
CREAM = (255, 250, 238)

# letter -> (word, the line that makes it worth watching twice)
# Every line is something true a toddler's grown-up would not mind hearing on
# the fortieth play, because on a baby channel the fortieth play is the point.
LETTERS = {
    "A": ("APPLE", "An apple a day keeps the doctor away!"),
    "B": ("BALL", "A ball always comes back when you bounce it!"),
    "C": ("CAT", "A cat says meow and lands on its feet!"),
    "D": ("DUCK", "A duck never gets wet, even in the rain!"),
    "E": ("EGG", "An egg is a little house for a baby bird!"),
    "F": ("FISH", "A fish breathes water the way you breathe air!"),
    "G": ("GRAPES", "Grapes grow in bunches so you never get just one!"),
    "H": ("HEART", "Your heart beats all day and never gets tired!"),
    "I": ("ICE CREAM", "Ice cream is cold, so eat it slowly and smile!"),
    "J": ("JAR", "A jar keeps the jam safe until you want it!"),
    "K": ("KITE", "A kite needs wind, and wind is free!"),
    "L": ("LEAF", "A leaf drinks sunshine and makes the air clean!"),
    "M": ("MOON", "The moon follows you home every single night!"),
    "N": ("NEST", "A nest is a bed that a bird built all by itself!"),
    "O": ("ORANGE", "An orange is full of juice and good for your health!"),
    "P": ("PIZZA", "Pizza is round, the box is square, and that is funny!"),
    "Q": ("QUEEN", "A queen wears a crown, and so can you!"),
    "R": ("RAINBOW", "A rainbow needs rain AND sun to come out!"),
    "S": ("SUN", "The sun gets up early so you can play!"),
    "T": ("TREE", "A tree gives you shade and asks for nothing!"),
    "U": ("UMBRELLA", "An umbrella turns rain into a game!"),
    "V": ("VAN", "A van carries everything, even your bicycle!"),
    "W": ("WATERMELON", "Watermelon is mostly water, so it keeps you cool!"),
    "X": ("XYLOPHONE", "A xylophone lets you play a rainbow of sounds!"),
    "Y": ("YOYO", "A yoyo always comes back up to your hand!"),
    "Z": ("ZEBRA", "No two zebras have the same stripes. Not one!"),
}

ORDER = [c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]


# ------------------------------------------------------------------ drawing

def _ground(s, u, warm=0.0):
    """A bright meadow, not the dark sensory ground the night videos use."""
    sky = (int(150 + warm * 40), int(206 + warm * 20), 240)
    s.d.rectangle([0, 0, s.w, s.h], fill=sky)
    for i in range(3):
        cx = (s.w * (0.2 + 0.35 * i) + u * 40) % (s.w * 1.3) - s.w * 0.15
        cy = s.h * (0.10 + 0.05 * i)
        for dx, dy, rr in ((-70, 0, 70), (0, -26, 86), (76, 6, 62)):
            s.d.ellipse([cx + dx - rr, cy + dy - rr * 0.7,
                         cx + dx + rr, cy + dy + rr * 0.7], fill=(255, 255, 255))
    s.d.ellipse([-s.w * 0.3, s.h * 0.74, s.w * 1.3, s.h * 1.5],
                fill=(126, 206, 110), outline=INK, width=12)


def _letter_card(s, ch, cx, cy, size, fill=(255, 214, 64)):
    """One alphabet block with the letter on it."""
    size = int(size)
    f = L.font(size)
    s.d.rounded_rectangle([int(cx - size * 0.62), int(cy - size * 0.62),
                           int(cx + size * 0.62), int(cy + size * 0.62)],
                          radius=int(size * 0.18), fill=fill,
                          outline=INK, width=max(6, size // 16))
    w = s.d.textbbox((0, 0), ch, font=f)
    s.d.text((cx - (w[2] - w[0]) / 2.0 - w[0],
              cy - (w[3] - w[1]) / 2.0 - w[1]), ch, font=f, fill=INK)


def _caption(s, text, y, size=96, fill=CREAM):
    """Short lines only. Under six words takes three times the views of a long
    one on these channels, and a toddler's grown-up reads it aloud.

    The size shrinks until the line fits. The first cut of this ran "A for
    Apple" straight through Lulu's face: unreadable, and exactly the fault
    that a frame nobody looked at hid once before.
    """
    limit = s.w * 0.88
    f = L.font(size)
    while size > 44:
        bb = s.d.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= limit:
            break
        size = int(size * 0.92)
        f = L.font(size)
    bb = s.d.textbbox((0, 0), text, font=f)
    x = (s.w - (bb[2] - bb[0])) / 2.0 - bb[0]
    for ox, oy in ((-4, 0), (4, 0), (0, -4), (0, 4)):
        s.d.text((x + ox, y + oy), text, font=f, fill=INK)
    s.d.text((x, y), text, font=f, fill=fill)


def _lulu(s, u, mood="watch"):
    # On the grass, bottom right. She was at 0.60h with her feet in mid-air
    # and her head in the caption. The hill starts at 0.74h, so her shoes have
    # to land just inside it.
    x, y, r = s.w * 0.82, s.h * 0.795, 124
    bob = (abs(math.sin(u * math.pi * 8)) * 26 if mood == "clap"
           else math.sin(u * math.pi * 3) * 12)
    D.CHARACTERS["girl"](s, x, y - bob, r, u,
                         talking=0.8 if mood == "talk" else 0.0)


def _frames(dirpath, idx, secs, paint):
    n = int(secs * FPS)
    for i in range(n):
        u = i / float(max(1, n - 1))
        s = D.Scene(bg=(150, 206, 240))
        paint(s, u)
        s.img.save(os.path.join(dirpath, "f%05d.png" % (idx + i)))
    return n


def letter_frames(dirpath, ch, times):
    """Draw the whole lesson for one letter. Returns the frame count."""
    word, line = LETTERS[ch]
    obj = OBJ.OBJECTS[ch]
    spell = [c for c in word if c != " "]
    idx = 0

    # 1. the letter alone, dropping in
    def scene_letter(s, u):
        _ground(s, u)
        drop = (1.0 - min(1.0, u * 2.2)) ** 2 * s.h * 0.5
        size = 420 * (1.0 + 0.06 * math.sin(u * math.pi * 4))
        _letter_card(s, ch, s.w * 0.44, s.h * 0.42 - drop, size)
        _lulu(s, u, "talk" if u > 0.3 else "watch")
    idx += _frames(dirpath, idx, times["letter"], scene_letter)

    # 2. "A for Apple" - the letter and the thing, side by side
    def scene_word(s, u):
        _ground(s, u, warm=0.2)
        _letter_card(s, ch, s.w * 0.26, s.h * 0.40, 300)
        pop = min(1.0, u * 3.0)
        r = 190 * (0.2 + 0.8 * pop) * (1.0 + 0.08 * math.sin(u * math.pi * 6))
        obj(s.d, s.w * 0.66, s.h * 0.40, r, u * times["word"])
        _caption(s, "%s for %s" % (ch, word.title()), s.h * 0.60, 104)
        _lulu(s, u, "talk")
    idx += _frames(dirpath, idx, times["word"], scene_word)

    # 3. the spelling, one letter at a time
    per = times["spell"] / float(len(spell))
    for k in range(len(spell)):
        def scene_spell(s, u, k=k):
            _ground(s, u)
            obj(s.d, s.w * 0.5, s.h * 0.20, 120, u)
            span = min(len(spell), 7)
            size = int(min(190, (s.w * 0.86) / span))
            gap = size * 1.25
            x0 = s.w * 0.5 - gap * (len(spell) - 1) / 2.0
            for j, c in enumerate(spell):
                if j > k:
                    continue
                grow = 1.0 + (0.5 * (1.0 - min(1.0, u * 3.0)) if j == k else 0)
                _letter_card(s, c, x0 + gap * j, s.h * 0.46,
                             int(size * grow),
                             (255, 214, 64) if j != k else (255, 150, 40))
            _caption(s, spell[k], s.h * 0.62, 120)
            _lulu(s, u, "talk")
        idx += _frames(dirpath, idx, per, scene_spell)

    # 4. the whole word
    def scene_full(s, u):
        _ground(s, u, warm=0.3)
        obj(s.d, s.w * 0.5, s.h * 0.22, 150 * (1 + 0.05 * math.sin(u * 8)), u)
        span = min(len(spell), 7)
        size = int(min(190, (s.w * 0.86) / span))
        gap = size * 1.25
        x0 = s.w * 0.5 - gap * (len(spell) - 1) / 2.0
        for j, c in enumerate(spell):
            hop = math.sin(u * math.pi * 3 - j * 0.5) * size * 0.08
            _letter_card(s, c, x0 + gap * j, s.h * 0.48 - hop, size)
        _caption(s, word.title() + "!", s.h * 0.62, 120)
        _lulu(s, u, "clap")
    idx += _frames(dirpath, idx, times["full"], scene_full)

    # 5. the line, with a gag where the letter has one
    def scene_fun(s, u):
        _ground(s, u, warm=0.15)
        obj(s.d, s.w * 0.62, s.h * 0.33, 200, u * times["fun"])
        if ch == "A":
            # her line, made literal: the doctor arrives, sees the apple, and
            # leaves. A toddler cannot read "keeps the doctor away"; they can
            # watch it happen.
            # He walks in from the left, stops, sees the apple, and goes back
            # the way he came. The first version sent him to 0.73w - behind
            # Lulu - so the gag never appeared on screen at all.
            # Up beside the apple, not down in the caption band: at 0.60h the
            # text ran straight through him and the joke was invisible. He
            # also arrived with a second to spare, so he now comes in early
            # and stands long enough to be noticed.
            if u < 0.22:
                walk = -s.w * 0.28 + (u / 0.22) * s.w * 0.56
            elif u < 0.60:
                walk = s.w * 0.28
            else:
                walk = s.w * 0.28 - (u - 0.60) / 0.40 * s.w * 0.80
            moving = u < 0.22 or u > 0.60
            step = abs(math.sin(u * math.pi * 11)) * 18 if moving else 0
            OBJ.doctor(s.d, walk, s.h * 0.345 - step, 185, u)
        words = line.split()
        half = (len(words) + 1) // 2
        _caption(s, " ".join(words[:half]), s.h * 0.565, 80)
        _caption(s, " ".join(words[half:]), s.h * 0.645, 80)
        _lulu(s, u, "talk")
    idx += _frames(dirpath, idx, times["fun"], scene_fun)

    # 6. the cheer
    def scene_cheer(s, u):
        _ground(s, u, warm=0.4)
        obj(s.d, s.w * 0.44, s.h * 0.38, 210, u)
        _letter_card(s, ch, s.w * 0.18, s.h * 0.20, 190)
        L.confetti(s, u)
        _caption(s, "%s for %s!" % (ch, word.title()), s.h * 0.61, 100)
        _lulu(s, u, "clap")
    idx += _frames(dirpath, idx, times["cheer"], scene_cheer)
    return idx


# ------------------------------------------------------------------ building

def build(ch, out, engine="edge"):
    """One letter, as a vertical video with voice, music and sound effects."""
    ch = ch.upper()
    if ch not in LETTERS:
        raise SystemExit("no letter %r - A to Z" % ch)
    word, line = LETTERS[ch]
    spell = [c for c in word if c != " "]

    times = {"letter": 2.0, "word": 2.8, "spell": 0.78 * len(spell),
             "full": 1.9, "fun": 4.4, "cheer": 1.7}
    total = sum(times.values())

    saved = (D.W, D.H)
    D.W, D.H = 1080, 1920
    tmp = tempfile.mkdtemp(prefix="abc")
    try:
        # the voice, laid on the same clock the frames use
        t = 0.0
        vo = [(t + 0.35, ch)]
        t += times["letter"]
        vo.append((t + 0.25, "%s for %s" % (ch, word.title())))
        t += times["word"]
        per = times["spell"] / float(len(spell))
        for k, c in enumerate(spell):
            vo.append((t + per * k + 0.12, c))
        t += times["spell"]
        vo.append((t + 0.2, word.title() + "!"))
        t += times["full"]
        vo.append((t + 0.25, line))
        t += times["fun"]
        vo.append((t + 0.2, "%s for %s!" % (ch, word.title())))

        voice = os.path.join(tmp, "voice.wav")
        got_voice = L._voice_track(vo, voice, engine)

        ev = [(0.5, "boing"), (times["letter"] + 0.1, "pop")]
        t2 = times["letter"] + times["word"]
        for k in range(len(spell)):
            ev.append((t2 + per * k, "pop"))
        t2 += times["spell"]
        ev.append((t2 + 0.1, "ding"))
        t2 += times["full"]
        ev.append((t2 + 0.2, "giggle"))
        t2 += times["fun"]
        ev.append((t2 + 0.1, "sparkle"))
        fx = os.path.join(tmp, "fx.wav")
        got_fx = FX.render_track(ev, total + 2, fx)

        music = os.path.join(tmp, "m.wav")
        SEN.tune(music, max(40.0, total + 4))

        letter_frames(tmp, ch, times)
        silent = os.path.join(tmp, "v.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(tmp, "f%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
                        silent], check=True)

        args = ["ffmpeg", "-v", "error", "-y", "-i", silent,
                "-stream_loop", "1", "-i", music]
        if got_voice:
            args += ["-i", voice]
            chains = ["[1:a]volume=0.34[m]"]
            if got_fx:
                args += ["-i", fx]
                chains.append("[3:a]volume=0.40[x]")
                chains.append("[m][x]amix=inputs=2:normalize=0[bed]")
            else:
                chains.append("[m]anull[bed]")
            chains.append("[2:a]volume=1.0,asplit=2[v1][v2]")
            chains.append("[bed][v1]sidechaincompress=threshold=0.04:ratio=9:"
                          "attack=12:release=320[duck]")
            chains.append("[duck][v2]amix=inputs=2:normalize=0,"
                          "alimiter=limit=0.95[a]")
            args += ["-filter_complex", ";".join(chains),
                     "-map", "0:v", "-map", "[a]"]
        else:
            args += ["-map", "0:v", "-map", "1:a"]
        args += ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                 "-shortest", out]
        subprocess.run(args, check=True)
        return out, total
    finally:
        D.W, D.H = saved
        shutil.rmtree(tmp, ignore_errors=True)


def title_for(ch):
    word, _ = LETTERS[ch.upper()]
    return "%s for %s | Learn the Alphabet | LuluLand Baby" % (ch.upper(),
                                                               word.title())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--letter", default="A")
    ap.add_argument("--engine", default="edge", choices=["edge", "sapi"])
    ap.add_argument("--out", default=os.path.join(HERE, "abc.mp4"))
    a = ap.parse_args()
    out, total = build(a.letter, a.out, a.engine)
    print("%s  %.1f seconds  %s" % (out, total, title_for(a.letter)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
