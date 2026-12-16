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

    python babytoons/alphabet.py --letter A --engine sapi --out _a.mp4

Named alphabet.py, not abc.py. Python ships its own abc module and loads it
at interpreter start, so with babytoons on sys.path[0] an "import abc" still
returns the one in the standard library, from sys.modules, and the caller
gets a module with no LETTERS in it. That fails at publish time, on her
channel, not here.
"""
import argparse
import colorsys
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

# Six backdrops, not one.
#
# The first attempt at pacing cut every 1.2 seconds on paper and changed
# nothing on screen: ffmpeg's own scene detector found ZERO cuts in the
# finished file at its normal threshold, 9 at a tenth of it, and only found
# all fourteen when the threshold was dropped to 0.04. Every shot had the
# same blue sky and the same green hill, so "a new shot" meant the same
# picture with the apple moved. Fatema saw the same video because it was
# the same video.
#
# A cut is a different picture. These change the whole frame.

def _meadow(s, u, warm=0.0):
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


def _sunset(s, u, warm=0.0):
    for i in range(14):
        a = i / 13.0
        col = (int(255 - a * 20), int(170 + a * 60), int(90 + a * 120))
        s.d.rectangle([0, s.h * a / 1.0 * 0.78 - 2, s.w, s.h * (a + 0.09) * 0.78],
                      fill=col)
    s.d.ellipse([s.w * 0.58, s.h * 0.10, s.w * 0.92, s.h * 0.29],
                fill=(255, 226, 120), outline=INK, width=10)
    s.d.ellipse([-s.w * 0.3, s.h * 0.74, s.w * 1.3, s.h * 1.5],
                fill=(214, 128, 86), outline=INK, width=12)


def _room(s, u, warm=0.0):
    s.d.rectangle([0, 0, s.w, s.h], fill=(255, 226, 196))
    for i in range(7):
        x = s.w * (i / 6.0)
        s.d.line([x, 0, x, s.h * 0.72], fill=(240, 202, 166), width=10)
    s.d.rectangle([0, s.h * 0.72, s.w, s.h], fill=(206, 154, 110),
                  outline=INK, width=12)
    s.d.rounded_rectangle([s.w * 0.06, s.h * 0.14, s.w * 0.34, s.h * 0.40],
                          radius=24, fill=(150, 214, 255), outline=INK, width=12)


def _night(s, u, warm=0.0):
    s.d.rectangle([0, 0, s.w, s.h], fill=(38, 44, 96))
    rnd = 1
    for i in range(34):
        rnd = (rnd * 1103515245 + 12345) & 0x7fffffff
        x = (rnd % 1000) / 1000.0 * s.w
        rnd = (rnd * 1103515245 + 12345) & 0x7fffffff
        y = (rnd % 1000) / 1000.0 * s.h * 0.72
        rr = 5 + (i % 3) * 4
        tw = 0.6 + 0.4 * math.sin(u * 7 + i)
        s.d.ellipse([x - rr * tw, y - rr * tw, x + rr * tw, y + rr * tw],
                    fill=(255, 250, 220))
    s.d.ellipse([-s.w * 0.3, s.h * 0.76, s.w * 1.3, s.h * 1.5],
                fill=(64, 92, 96), outline=INK, width=12)


def _water(s, u, warm=0.0):
    s.d.rectangle([0, 0, s.w, s.h], fill=(74, 182, 226))
    for i in range(9):
        y = s.h * (0.08 + i * 0.09) + math.sin(u * 5 + i) * 10
        s.d.arc([-s.w * 0.1, y - 40, s.w * 1.1, y + 40], 200, 340,
                fill=(126, 210, 240), width=12)
    s.d.ellipse([-s.w * 0.3, s.h * 0.80, s.w * 1.3, s.h * 1.5],
                fill=(238, 214, 150), outline=INK, width=12)


def _card(s, u, warm=0.0):
    """A flat colour card. The strongest cut of the six, because nothing of
    the previous frame survives it."""
    # Blue through purple, never yellow. The first version picked its hue
    # from warm and landed on yellow behind a yellow letter block, which made
    # the letter - the entire point of the shot - nearly invisible.
    hue = (0.52 + warm * 0.35) % 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.62, 0.92)
    s.d.rectangle([0, 0, s.w, s.h], fill=(int(r * 255), int(g * 255), int(b * 255)))
    for i in range(7):
        a = (u * 0.4 + i / 7.0) % 1.0
        x, y = s.w * a, s.h * (0.12 + 0.11 * i)
        s.d.ellipse([x - 34, y - 34, x + 34, y + 34], fill=(255, 255, 255, 60),
                    outline=None)


BACKDROPS = [_meadow, _card, _room, _sunset, _water, _night]


def _ground(s, u, warm=0.0, shot=0):
    """The backdrop for this shot. Consecutive shots never share one."""
    BACKDROPS[shot % len(BACKDROPS)](s, u, warm)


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


def _card_size(w, n):
    """Letter size that fits n cards across with their own width counted.

    Sizing on the gaps alone put APPLE's A and E off both edges: five cards
    at 185 with a 1.25 gap need 1153 pixels in a 1080 frame, because each end
    card also sticks out by 0.62 of its own size.
    """
    return int(min(190, (w * 0.92) / (1.25 * (n - 1) + 1.30)))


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


def letter_frames(dirpath, ch, times, start=0):
    """Draw the whole lesson for one letter. Returns the frame count."""
    word, line = LETTERS[ch]
    obj = OBJ.OBJECTS[ch]
    spell = [c for c in word if c != " "]
    idx = 0

    # 1. the letter alone - two shots, not one. The videos that hold a baby
    # cut every one to three seconds; this file was averaging 2.8 and its
    # longest shot ran 4.4, so the slow end sat outside that band entirely.
    # Nothing here is a camera move: each shot is the same elements placed
    # differently, which costs nothing and reads as a cut.
    def scene_letter(s, u):
        _ground(s, u, shot=0)
        drop = (1.0 - min(1.0, u * 3.2)) ** 2 * s.h * 0.5
        size = 400 * (1.0 + 0.06 * math.sin(u * math.pi * 4))
        _letter_card(s, ch, s.w * 0.44, s.h * 0.40 - drop, size)
        _lulu(s, u, "watch")

    def scene_letter_close(s, u):
        _ground(s, u, warm=0.1, shot=1)
        size = 620 * (1.0 + 0.05 * math.sin(u * math.pi * 5))
        _letter_card(s, ch, s.w * 0.5, s.h * 0.40, size)
        # no caption here: a 190pt letter under a 620pt one of the same
        # letter said nothing twice, and it sank into the hill
    half = times["letter"] / 2.0
    idx += _frames(dirpath, start + idx, half, scene_letter)
    idx += _frames(dirpath, start + idx, half, scene_letter_close)

    # 2. "A for Apple" - the letter and the thing, side by side
    def scene_word(s, u):
        _ground(s, u, warm=0.2, shot=2)
        _letter_card(s, ch, s.w * 0.26, s.h * 0.40, 300)
        pop = min(1.0, u * 3.0)
        r = 190 * (0.2 + 0.8 * pop) * (1.0 + 0.08 * math.sin(u * math.pi * 6))
        obj(s.d, s.w * 0.66, s.h * 0.40, r, u * times["word"])
        _caption(s, "%s for %s" % (ch, word.title()), s.h * 0.60, 104)
        _lulu(s, u, "talk")
    def scene_word_close(s, u):
        _ground(s, u, warm=0.25, shot=3)
        r = 330 * (1.0 + 0.05 * math.sin(u * math.pi * 5))
        obj(s.d, s.w * 0.5, s.h * 0.36, r, u * times["word"])
        _caption(s, word.title(), s.h * 0.64, 150)
        _lulu(s, u, "talk")
    half = times["word"] / 2.0
    idx += _frames(dirpath, start + idx, half, scene_word)
    idx += _frames(dirpath, start + idx, half, scene_word_close)

    # 3. the spelling, one letter at a time
    per = times["spell"] / float(len(spell))
    for k in range(len(spell)):
        def scene_spell(s, u, k=k):
            _ground(s, u, shot=4 + k)
            obj(s.d, s.w * 0.5, s.h * 0.20, 120, u)
            # Centre what is on screen, not where the finished word will
            # sit. Laying the letters out at their final positions left
            # "F I" of FISH drifting against the left edge with empty space
            # beside it, which on a baby's screen reads as a mistake.
            size = _card_size(s.w, len(spell))
            gap = size * 1.25
            shown = k + 1
            x0 = s.w * 0.5 - gap * (shown - 1) / 2.0
            for j in range(shown):
                grow = 1.0 + (0.5 * (1.0 - min(1.0, u * 3.0)) if j == k else 0)
                _letter_card(s, spell[j], x0 + gap * j, s.h * 0.46,
                             int(size * grow),
                             (255, 214, 64) if j != k else (255, 150, 40))
            # big, because this is the letter being said out loud; at
            # 120 it read as a stray mark under the word
            _caption(s, spell[k], s.h * 0.60, 190, (255, 232, 32))
            _lulu(s, u, "talk")
        idx += _frames(dirpath, start + idx, per, scene_spell)

    # 4. the whole word
    def scene_full(s, u):
        _ground(s, u, warm=0.3, shot=5)
        obj(s.d, s.w * 0.5, s.h * 0.22, 150 * (1 + 0.05 * math.sin(u * 8)), u)
        size = _card_size(s.w, len(spell))
        gap = size * 1.25
        x0 = s.w * 0.5 - gap * (len(spell) - 1) / 2.0
        for j, c in enumerate(spell):
            hop = math.sin(u * math.pi * 3 - j * 0.5) * size * 0.08
            _letter_card(s, c, x0 + gap * j, s.h * 0.48 - hop, size)
        _caption(s, word.title() + "!", s.h * 0.62, 120)
        _lulu(s, u, "clap")
    idx += _frames(dirpath, start + idx, times["full"], scene_full)

    # 5. the line, with a gag where the letter has one
    def scene_fun(s, u):
        _ground(s, u, warm=0.15, shot=6)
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
    # Three real shots, not three slices of one. Splitting the same framing
    # into thirds changes nothing a baby can see; a cut is a different
    # picture, so the middle one is a close-up and the outer two are wide.
    words = line.split()
    half_w = (len(words) + 1) // 2

    def fun_wide(s, u, leaving=False):
        _ground(s, u, warm=0.15, shot=6)
        obj(s.d, s.w * 0.62, s.h * 0.33, 200, u * times["fun"])
        if ch == "A":
            if leaving:
                walk = s.w * 0.28 + u * s.w * 0.80
            else:
                walk = -s.w * 0.28 + min(1.0, u * 1.35) * s.w * 0.56
            step = abs(math.sin(u * math.pi * 11)) * 18
            OBJ.doctor(s.d, walk, s.h * 0.345 - step, 185, u)
        _caption(s, " ".join(words[:half_w]), s.h * 0.565, 80)
        _caption(s, " ".join(words[half_w:]), s.h * 0.645, 80)
        _lulu(s, u, "talk")

    def fun_close(s, u):
        _ground(s, u, warm=0.2, shot=7)
        obj(s.d, s.w * 0.63, s.h * 0.40, 330 * (1 + 0.04 * math.sin(u * 7)),
            u * times["fun"])
        if ch == "A":
            OBJ.doctor(s.d, s.w * 0.19, s.h * 0.42,
                       265 * (1 + 0.03 * math.sin(u * 9)), u)
        _caption(s, " ".join(words[:half_w]), s.h * 0.565, 80)
        _caption(s, " ".join(words[half_w:]), s.h * 0.645, 80)

    third = times["fun"] / 3.0
    idx += _frames(dirpath, start + idx, third, fun_wide)
    idx += _frames(dirpath, start + idx, third, fun_close)
    idx += _frames(dirpath, start + idx, third,
                   lambda s, u: fun_wide(s, u, leaving=True))

    # 6. the cheer
    def scene_cheer(s, u):
        _ground(s, u, warm=0.4, shot=8)
        obj(s.d, s.w * 0.44, s.h * 0.38, 210, u)
        _letter_card(s, ch, s.w * 0.18, s.h * 0.20, 190)
        L.confetti(s, u)
        _caption(s, "%s for %s!" % (ch, word.title()), s.h * 0.61, 100)
        _lulu(s, u, "clap")
    idx += _frames(dirpath, start + idx, times["cheer"], scene_cheer)
    return idx


# ------------------------------------------------------------------ building

def _times(ch):
    spell = [c for c in LETTERS[ch][0] if c != " "]
    return {"letter": 2.0, "word": 2.8, "spell": 0.78 * len(spell),
            "full": 1.9, "fun": 4.4, "cheer": 1.7}


def build(letters, out, engine="edge"):
    """One letter or a run of them, as a vertical video with voice, music
    and sound effects.

    A single letter is about seventeen seconds, which is a Short. LuluLand's
    countable watch time - the only kind that counts toward the 4,000 hours -
    comes from its videos over three minutes, so a run of letters built as
    one video is what the channel is actually for. Twelve letters is about
    three and a half minutes; all twenty-six is about seven.
    """
    if isinstance(letters, str):
        letters = [letters] if len(letters) == 1 else list(letters)
    letters = [c.upper() for c in letters]
    for ch in letters:
        if ch not in LETTERS:
            raise SystemExit("no letter %r - A to Z" % ch)

    saved = (D.W, D.H)
    D.W, D.H = 1080, 1920
    tmp = tempfile.mkdtemp(prefix="abc")
    try:
        # Every letter laid end to end on one clock: the voice, the sound
        # effects and the frames all count from the same zero, so a run of
        # letters stays in sync without stitching separate files together.
        vo, ev, idx, t = [], [], 0, 0.0
        for ch in letters:
            word, line = LETTERS[ch]
            spell = [c for c in word if c != " "]
            times = _times(ch)
            per = times["spell"] / float(len(spell))

            vo.append((t + 0.35, ch))
            ev.append((t + 0.5, "boing"))
            t += times["letter"]

            vo.append((t + 0.25, "%s for %s" % (ch, word.title())))
            ev.append((t + 0.1, "pop"))
            t += times["word"]

            for k, c in enumerate(spell):
                vo.append((t + per * k + 0.12, c))
                ev.append((t + per * k, "pop"))
            t += times["spell"]

            vo.append((t + 0.2, word.title() + "!"))
            ev.append((t + 0.1, "ding"))
            t += times["full"]

            vo.append((t + 0.25, line))
            ev.append((t + 0.2, "giggle"))
            t += times["fun"]

            vo.append((t + 0.2, "%s for %s!" % (ch, word.title())))
            ev.append((t + 0.1, "sparkle"))
            t += times["cheer"]

            idx += letter_frames(tmp, ch, times, idx)
        total = t

        voice = os.path.join(tmp, "voice.wav")
        got_voice = L._voice_track(vo, voice, engine)
        fx = os.path.join(tmp, "fx.wav")
        got_fx = FX.render_track(ev, total + 2, fx)
        music = os.path.join(tmp, "m.wav")
        SEN.tune(music, max(40.0, total + 4))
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


def title_for(letters):
    """The title names what is in the video. Twenty Shorts once went up all
    called "What does it say?" - identical titles read as a machine."""
    if isinstance(letters, str):
        letters = [letters]
    letters = [c.upper() for c in letters]
    if len(letters) == 1:
        ch = letters[0]
        return "%s for %s | Learn the Alphabet | LuluLand Baby" % (
            ch, LETTERS[ch][0].title())
    if len(letters) >= 26:
        return "ABC for Babies | A to Z with Lulu | LuluLand Baby"
    return "Learn %s to %s | ABC for Babies | LuluLand Baby" % (
        letters[0], letters[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--letter", default="A",
                    help="one letter, several (ABCDEF), or 'all'")
    ap.add_argument("--engine", default="edge", choices=["edge", "sapi"])
    ap.add_argument("--out", default=os.path.join(HERE, "abc.mp4"))
    a = ap.parse_args()
    letters = ORDER if a.letter.lower() == "all" else list(a.letter.upper())
    out, total = build(letters, a.out, a.engine)
    print("%s  %.1f seconds  %s" % (out, total, title_for(letters)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
