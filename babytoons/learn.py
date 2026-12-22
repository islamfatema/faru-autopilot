# -*- coding: utf-8 -*-
"""Teach one thing at a time, loudly, and make it funny.

    python babytoons/learn.py --topic colours --out colours.mp4
    python babytoons/learn.py --topic animals --minutes 8

Three attempts were shown to Fatema and each got a true answer back:

    the rhyme video      the voice could not sing, and no word was clear
    the sleep video      a baby does not watch it, a parent puts it on
    the sensory video    babies do watch it, but it teaches nothing

What she asked for after that is the thing worth building: real content -
rhymes, colours, numbers, animals - in a way that is funny and that a baby
will sit through. So this takes the sensory film's reason for working, which
is high contrast and motion that never stops, and puts a lesson inside it.

Every segment is the same shape, because a baby learns from the shape being
the same and the answer being different:

    1. the question, and the thing hiding behind a wobbling box
    2. a beat of nothing, which is where a toddler shouts the answer
    3. the lid flies off and the thing bursts out, big, with a face
    4. the word, enormous, while the thing does something silly
    5. the whole screen celebrates

The voice is edge-tts AnaNeural, a child, speaking - not singing. Singing was
tried twice and failed twice; speaking clearly over a bouncy tune is what the
format actually needs.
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

from PIL import ImageFont  # noqa: E402
import draw as D  # noqa: E402
import sensory as SEN  # noqa: E402
import sing as S  # noqa: E402
import sfx as FX  # noqa: E402

FPS = 24
FONTS = [r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\comicbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

# Each lesson: (what is said as the question, the answer word, the colour,
# the shape index, and the silly line said while it dances).
TOPICS = {
    "colours": {
        "title": "Learn Colours",
        "ask": "What colour is this?",
        "items": [
            ("RED", (255, 59, 83), "apple", "Red like a big round apple!"),
            ("YELLOW", (255, 232, 32), "sun", "Yellow like the sunshine!"),
            ("BLUE", (32, 190, 235), "raindrop", "Blue like a raindrop falling down!"),
            ("GREEN", (54, 212, 110), "leaf", "Green like a leaf on the tree!"),
            ("PINK", (255, 92, 190), "butterfly", "Pink like a butterfly's wings!"),
            ("ORANGE", (255, 170, 20), "orange", "Orange like a juicy orange!"),
            ("PURPLE", (120, 110, 255), "grapes", "Purple like a sweet grape!"),
            ("WHITE", (255, 255, 255), "cloud", "White like a fluffy cloud!"),
        ],
    },
    "numbers": {
        "title": "Learn to Count",
        "ask": "How many can you see?",
        "items": [
            ("ONE", (255, 59, 83), "ball", "One little ball. Just one!"),
            ("TWO", (255, 170, 20), "duck", "Two ducks! One and one makes two!"),
            ("THREE", (255, 232, 32), "apple", "Three apples! Can you count them?"),
            ("FOUR", (54, 212, 110), "star", "Four stars! That is a lot!"),
            ("FIVE", (32, 190, 235), "fish", "Five fish! Like fingers on your hand!"),
            ("SIX", (120, 110, 255), "bee", "Six busy bees! Wow, so many!"),
        ],
    },
    # Until 2026-12-21 this taught "COW" over a plain red circle, "DOG" over a
    # yellow one and "SHEEP" over a white one, because the only pictures the
    # renderer had were five abstract forms. A baby cannot tell a cow from a
    # dog when both are a coloured ball, and there is nothing there to look
    # at either. These four are the animals that are actually drawn.
    "animals": {
        "title": "Animal Sounds",
        "ask": "Who is this?",
        "items": [
            ("CAT", (255, 170, 20), "cat", "Meow! Meow! The cat says meow!"),
            ("DUCK", (255, 232, 32), "duck", "Quack! Quack! The duck says quack!"),
            ("FISH", (255, 150, 40), "fish", "The fish goes blub, blub, blub!"),
            ("ZEBRA", (250, 250, 244), "zebra", "Stripy zebra! Black and white!"),
        ],
    },
    "fruit": {
        "title": "Learn Fruit",
        "ask": "What fruit is this?",
        "items": [
            ("APPLE", (240, 54, 66), "apple", "A shiny red apple. Crunch!"),
            ("ORANGE", (255, 150, 40), "orange", "A round orange. So juicy!"),
            ("GRAPES", (150, 120, 230), "grapes", "Little purple grapes. Pop, pop!"),
            ("MELON", (240, 54, 66), "watermelon", "Watermelon! Sweet and pink!"),
        ],
    },
    "sky": {
        "title": "Look at the Sky",
        "ask": "What is in the sky?",
        "items": [
            ("SUN", (255, 214, 64), "sun", "The sun! Warm and bright!"),
            ("MOON", (255, 226, 108), "moon", "The moon. Time to sleep!"),
            ("RAINBOW", (120, 110, 255), "rainbow", "A rainbow! So many colours!"),
            ("KITE", (255, 92, 190), "kite", "A kite, way up high!"),
        ],
    },
    "food": {
        "title": "Yummy Food",
        "ask": "What is this?",
        "items": [
            ("PIZZA", (255, 170, 20), "pizza", "Pizza! Yum, yum, yum!"),
            ("ICE CREAM", (255, 92, 190), "icecream", "Ice cream! Cold and sweet!"),
            ("EGG", (255, 255, 255), "egg", "An egg for breakfast!"),
            ("HONEY", (255, 170, 20), "jar", "A jar of sticky honey!"),
        ],
    },
    "things": {
        "title": "Things We Know",
        "ask": "What is this?",
        "items": [
            ("BALL", (255, 59, 83), "ball", "A bouncy ball. Boing, boing!"),
            ("VAN", (32, 190, 235), "van", "A little van. Beep, beep!"),
            ("YOYO", (255, 92, 190), "yoyo", "A yoyo, up and down!"),
            ("CROWN", (255, 214, 64), "crown", "A golden crown for you!"),
        ],
    },
    "garden": {
        "title": "In the Garden",
        "ask": "What is in the garden?",
        "items": [
            ("TREE", (54, 212, 110), "tree", "A big green tree!"),
            ("LEAF", (84, 196, 96), "leaf", "One little leaf. It fell down!"),
            ("NEST", (180, 130, 80), "nest", "A nest with three tiny eggs!"),
            ("UMBRELLA", (255, 59, 83), "umbrella", "An umbrella. Pitter, patter!"),
        ],
    },
    "shapes": {
        "title": "Learn Shapes",
        "ask": "What shape is this?",
        "items": [
            ("CIRCLE", (255, 59, 83), 0, "A circle! Round and round!"),
            ("SQUARE", (32, 190, 235), 1, "A square! Four straight sides!"),
            ("STAR", (255, 232, 32), "star", "A star! It shines up high!"),
            ("HEART", (255, 92, 190), "heart", "A heart! I love you too!"),
            ("FLOWER", (54, 212, 110), 3, "A flower! It smells so sweet!"),
        ],
    },
    # Added 2026-12-21 with twelve new drawings. LuluLand converts 4.4
    # subscribers per thousand views where the three Shorts channels manage
    # 0.6 to 1.4, and it had ten days of material left.
    "vehicles": {
        "title": "Things That Go",
        "ask": "What is this?",
        "items": [
            ("CAR", (255, 76, 92), "car", "Beep beep! The car goes beep!"),
            ("BUS", (255, 196, 32), "bus", "The big bus goes round and round!"),
            ("TRAIN", (72, 148, 255), "train", "Choo choo! Here comes the train!"),
            ("BOAT", (188, 108, 62), "boat", "The boat floats on the water!"),
        ],
    },
    "flying": {
        "title": "Little Flyers",
        "ask": "Who is flying?",
        "items": [
            ("BIRD", (72, 158, 255), "bird", "Tweet tweet! The bird can fly!"),
            ("BUTTERFLY", (255, 120, 190), "butterfly", "A butterfly! Flutter, flutter!"),
            ("BEE", (255, 206, 36), "bee", "Buzz buzz! The busy little bee!"),
            ("LADYBUG", (255, 62, 74), "ladybug", "A ladybug! Count the spots!"),
        ],
    },
    "weather": {
        "title": "What Is the Weather?",
        "ask": "What is the weather?",
        "items": [
            ("CLOUD", (255, 255, 255), "cloud", "A fluffy white cloud up high!"),
            ("RAIN", (72, 180, 255), "raindrop", "Drip drop! The rain comes down!"),
            ("SNOW", (146, 220, 255), "snowflake", "Snow! So cold and so soft!"),
            ("STAR", (255, 224, 56), "star", "A star! It comes out at night!"),
        ],
    },
}


# The ground the whole lesson sits on. It was near-black: a baby lesson drawn
# as a dim oval on a cinema backdrop. Every drawing carries its own dark
# outline, and the spoken word is set with a nine-pixel dark stroke, so both
# read better on a light ground than they did on the old one.
CREAM = (255, 250, 238)


def font(size):
    for p in FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def big_word(s, text, y, grow=1.0, fill=(255, 255, 255)):
    room = s.w - 70
    size = int(190 * grow)
    f = font(max(30, size))
    w = s.d.textlength(text, font=f)
    while w > room and size > 40:
        size -= 6
        f = font(size)
        w = s.d.textlength(text, font=f)
    x = (s.w - w) / 2
    for dx in (-9, 0, 9):
        for dy in (-9, 0, 9):
            if dx or dy:
                s.d.text((x + dx, y + dy), text, font=f, fill=(12, 12, 20))
    s.d.text((x, y), text, font=f, fill=fill)


def confetti(s, t, n=26):
    for i in range(n):
        p = ((t * (0.7 + (i % 4) * 0.25) + i / float(n)) % 1.0)
        cx = (i * 197) % s.w
        cy = p * s.h
        c = SEN.POP[i % len(SEN.POP)]
        r = 16 + (i % 3) * 9
        # Outlined, because a white or yellow dot is invisible
        # on the light ground the lesson now uses.
        s.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c,
                    outline=(54, 46, 62), width=3)


def host(s, u, mood="watch"):
    """A friendly face in the corner through the whole video.

    A baby holds on a face longer than on anything else, and the same face
    every time is what makes a channel a place rather than a pile of videos.
    It reacts: it waits with them, it is surprised with them, it claps.
    """
    x, y, r = s.w * 0.845, s.h * 0.165, 120
    # Lulu, the channel's own girl, rather than the bunny. Fatema asked for a
    # cute cartoon girl for the learning videos; she is drawn from scratch in
    # draw.py, so there is no character here that belongs to anybody else.
    # She has her own arms, so the clap no longer needs hands drawn beside
    # her - it bounces her faster and opens her mouth instead.
    bob = (abs(math.sin(u * math.pi * 8)) * 22 if mood == "clap"
           else math.sin(u * math.pi * 3) * 10)
    D.CHARACTERS["girl"](s, x, y - bob, r, u,
                         talking=0.8 if mood == "clap" else 0.0)


def peekaboo(s, u, col, shp):
    """Two hands over the thing, opening. The single most reliable way there
    is to keep a one-year-old looking at a screen."""
    open_amt = D.ease(min(1.0, max(0.0, (u - 0.45) * 2.4)))
    SEN.shape(s.d, shp, s.w * 0.5, s.h * 0.46, 290, col, u * 3,
              0.4 + 0.6 * open_amt)
    for sx in (-1, 1):
        hx = s.w * 0.5 + sx * (120 + open_amt * 520)
        s.d.ellipse([hx - 230, s.h * 0.46 - 260, hx + 230, s.h * 0.46 + 260],
                    fill=(255, 226, 190), outline=D.INK, width=14)


def segment_frames(s_dir, idx0, item, ask_secs, reveal_secs, fun_secs, kind):
    """Draw one lesson. Returns how many frames were written."""
    word, col, shp, _line = item
    n = 0
    total_ask = int(ask_secs * FPS)
    total_rev = int(reveal_secs * FPS)
    total_fun = int(fun_secs * FPS)

    # 1 + 2: the question, and the box wobbling with something inside it
    for i in range(total_ask):
        u = i / float(total_ask)
        s = D.Scene(bg=CREAM)
        s.d.rectangle([0, 0, s.w, s.h], fill=CREAM)
        hue = (u * 0.4) % 1.0
        r, g, b = colorsys.hsv_to_rgb(hue, 0.30, 0.99)
        s.d.ellipse([-s.w * 0.4, s.h * 0.1, s.w * 1.4, s.h * 0.9],
                    fill=(int(r * 255), int(g * 255), int(b * 255)))
        wob = math.sin(u * 2 * math.pi * 6) * 26 * (0.4 + u)
        bx, by, bw = s.w * 0.5 + wob, s.h * 0.48, 300
        s.d.rounded_rectangle([bx - bw, by - bw, bx + bw, by + bw], radius=70,
                              fill=(255, 196, 60), outline=(12, 12, 20), width=14)
        s.d.rounded_rectangle([bx - bw - 20, by - bw - 70, bx + bw + 20, by - bw + 50],
                              radius=34, fill=(255, 150, 40),
                              outline=(12, 12, 20), width=14)
        big_word(s, "?", s.h * 0.40, 1.5, (12, 12, 20))
        host(s, u, "watch")
        s.img.save(os.path.join(s_dir, "f%05d.png" % (idx0 + n)))
        n += 1

    # 3: the lid flies off and the thing bursts out
    for i in range(total_rev):
        u = i / float(total_rev)
        s = D.Scene(bg=CREAM)
        s.d.rectangle([0, 0, s.w, s.h], fill=CREAM)
        hue = (0.1 + u * 0.5) % 1.0
        r, g, b = colorsys.hsv_to_rgb(hue, 0.30, 0.99)
        s.d.ellipse([-s.w * 0.4, s.h * 0.1, s.w * 1.4, s.h * 0.9],
                    fill=(int(r * 255), int(g * 255), int(b * 255)))
        if u < 0.5:
            lid_y = s.h * 0.2 - u * 1400
            s.d.rounded_rectangle([s.w * 0.5 - 320, lid_y - 70,
                                   s.w * 0.5 + 320, lid_y + 50], radius=34,
                                  fill=(255, 150, 40), outline=(12, 12, 20), width=14)
        pop = D.ease(min(1.0, u * 1.8))
        overshoot = 1.0 + 0.35 * math.sin(min(1.0, u * 1.8) * math.pi)
        rr = 300 * pop * overshoot
        if rr > 4:
            # how many, for the counting topic
            count = 1
            if kind == "numbers":
                count = ["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX"].index(word) + 1
            for c in range(count):
                ang = 2 * math.pi * c / max(1, count)
                ox = 0 if count == 1 else math.cos(ang) * 230
                oy = 0 if count == 1 else math.sin(ang) * 230
                SEN.shape(s.d, shp, s.w * 0.5 + ox, s.h * 0.46 + oy,
                          rr / (1 if count == 1 else 2.1), col, u * 5,
                          0.4 + 0.6 * abs(math.sin(u * 12)))
        if u > 0.45:
            big_word(s, word, s.h * 0.78, min(1.0, (u - 0.45) * 4))
        host(s, u, "watch")
        s.img.save(os.path.join(s_dir, "f%05d.png" % (idx0 + n)))
        n += 1

    # 4 + 5: it dances while the silly line plays, and the screen celebrates
    for i in range(total_fun):
        u = i / float(total_fun)
        s = D.Scene(bg=CREAM)
        s.d.rectangle([0, 0, s.w, s.h], fill=CREAM)
        hue = (0.35 + u * 0.8) % 1.0
        r, g, b = colorsys.hsv_to_rgb(hue, 0.30, 0.99)
        s.d.ellipse([-s.w * 0.4, s.h * 0.1, s.w * 1.4, s.h * 0.9],
                    fill=(int(r * 255), int(g * 255), int(b * 255)))
        confetti(s, u * 2.0)
        bounce = abs(math.sin(u * math.pi * 6))
        squash = 1.0 + 0.2 * math.sin(u * math.pi * 12)
        count = 1
        if kind == "numbers":
            count = ["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX"].index(word) + 1
        for c in range(count):
            ang = 2 * math.pi * c / max(1, count) + u * 2.2
            ox = 0 if count == 1 else math.cos(ang) * 240
            oy = 0 if count == 1 else math.sin(ang) * 240
            SEN.shape(s.d, shp, s.w * 0.5 + ox,
                      s.h * 0.44 - bounce * 90 + oy,
                      (290 / (1 if count == 1 else 2.1)) * squash, col,
                      u * 7, 0.5 + 0.5 * bounce)
        big_word(s, word, s.h * 0.78, 1.0)
        host(s, u, "clap")
        D.brand(s)
        s.img.save(os.path.join(s_dir, "f%05d.png" % (idx0 + n)))
        n += 1
    return n


def build(topic, out, minutes=6, engine="edge"):
    T = TOPICS[topic]
    tmp = tempfile.mkdtemp(prefix="learn")
    try:
        ASK, REV, FUN = 2.6, 2.2, 4.2
        per = ASK + REV + FUN
        rounds = max(1, int(round((minutes * 60.0) / (per * len(T["items"])))))

        # voice first, so the picture can be cut to it
        lines, n_idx, vo = [], 0, []
        for rep in range(rounds):
            for item in T["items"]:
                base = (rep * len(T["items"]) + n_idx) * 0
                t0 = (rep * len(T["items"]) + T["items"].index(item)) * per
                vo.append((t0 + 0.25, T["ask"]))
                vo.append((t0 + ASK + 0.65, item[0]))
                vo.append((t0 + ASK + REV + 0.25, item[3]))
        total = rounds * len(T["items"]) * per

        voice = os.path.join(tmp, "voice.wav")
        got_voice = _voice_track(vo, voice, engine)

        # A baby turns towards a sound before it turns towards a picture, and
        # a soundtrack with no events in it is where they look away. Each one
        # is tied to the thing it belongs to.
        events = []
        for rep in range(rounds):
            for k, item in enumerate(T["items"]):
                t0 = (rep * len(T["items"]) + k) * per
                events.append((t0 + 0.9, "boing"))          # the box wobbles
                events.append((t0 + ASK + 0.25, "pop"))     # it bursts out
                events.append((t0 + ASK + 1.1, "ding"))     # the word lands
                events.append((t0 + ASK + REV + 0.1, "sparkle"))
                # the whoosh is gone: band-passed noise under a
                # small voice is hiss, and it was the loudest
                # thing in the band the consonants live in.
                events.append((t0 + ASK + REV + 2.4, "giggle"))
        fx = os.path.join(tmp, "fx.wav")
        got_fx = FX.render_track(events, total + 2, fx)

        music = os.path.join(tmp, "music.wav")
        SEN.tune(music, min(total, 40.0))

        idx = 0
        for rep in range(rounds):
            for item in T["items"]:
                idx += segment_frames(tmp, idx, item, ASK, REV, FUN, topic)

        silent = os.path.join(tmp, "v.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(tmp, "f%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
                        silent], check=True)

        mloops = int(math.ceil(total / 40.0))
        args = ["ffmpeg", "-v", "error", "-y", "-i", silent,
                "-stream_loop", str(mloops - 1), "-i", music]
        # The music and the effects are one bed, and the bed GETS OUT OF THE
        # WAY whenever the voice speaks. Mixing them at fixed levels is what
        # buried the words: a bell and a chime live in the same frequencies
        # as the consonants, so the louder the fun got, the less of the
        # lesson came through.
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
            # the voice keys the ducking, and is then laid back on top
            chains.append("[bed][v1]sidechaincompress=threshold=0.04:ratio=9:"
                          "attack=12:release=320[duck]")
            chains.append("[duck][v2]amix=inputs=2:normalize=0,"
                          "alimiter=limit=0.95[a]")
            args += ["-filter_complex", ";".join(chains),
                     "-map", "0:v", "-map", "[a]"]
        elif got_fx:
            args += ["-i", fx, "-filter_complex",
                     "[1:a]volume=0.5[m];[2:a]volume=0.6[x];"
                     "[m][x]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]",
                     "-map", "0:v", "-map", "[a]"]
        else:
            args += ["-map", "0:v", "-map", "1:a"]
        args += ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", out]
        subprocess.run(args, check=True)
        return out, total
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _voice_track(items, out_path, engine):
    """Every spoken line, placed at its second."""
    tmp = tempfile.mkdtemp(prefix="vo")
    try:
        said, parts, filters, n = {}, [], [], 0
        for at, text in items:
            if text not in said:
                raw = os.path.join(tmp, "s%d.wav" % abs(hash(text)))
                if not S.speak(text, raw, engine):
                    continue
                clean = os.path.join(tmp, "c%d.wav" % abs(hash(text)))
                # No echo. An echo on speech smears the consonants into
                # each other, and Fatema's report on the first published
                # videos was exactly that - "kotha gulo bujha jai na, shob
                # sa sa sis". A toddler needs the word, not the room.
                #
                # A gentle compressor instead, so every word is the same
                # loudness and none of them disappears under the music.
                S._run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB:"
                        "start_duration=0.02,"
                        "highpass=f=110,lowpass=f=8000,"
                        "acompressor=threshold=-20dB:ratio=3:attack=8:release=180,"
                        "volume=1.5",
                        "-ar", str(S.SR), "-ac", "1", clean])
                said[text] = clean
            ms = int(at * 1000)
            parts.append(said[text])
            filters.append("[%d:a]adelay=%d|%d[v%d]" % (n, ms, ms, n))
            n += 1
        if not parts:
            return False
        args = ["ffmpeg", "-v", "error", "-y"]
        for p in parts:
            args += ["-i", p]
        args += ["-filter_complex",
                 ";".join(filters) + ";" + "".join("[v%d]" % i for i in range(n))
                 + "amix=inputs=%d:normalize=0,alimiter=limit=0.95" % n,
                 "-ar", str(S.SR), "-ac", "1", out_path]
        S._run(args)
        return os.path.exists(out_path) and os.path.getsize(out_path) > 2000
    except Exception as e:
        print("voice track failed: %s" % str(e)[:120], flush=True)
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)



def build_short(topic, out, engine="edge", which=0):
    """One lesson item as a vertical Short.

    A channel two days old gets almost no impressions on a six-minute video -
    YouTube has nothing to go on yet. Shorts are where it tests a new channel,
    because the seed audience costs it nothing to hand out. So the long
    lessons are what the channel is FOR, and the Shorts are how anybody finds
    out it exists.

    One item, one question, one answer, under a minute, 1080x1920.
    """
    T = TOPICS[topic]
    item = T["items"][which % len(T["items"])]
    saved_w, saved_h = D.W, D.H
    tmp = tempfile.mkdtemp(prefix="short")
    try:
        ASK, REV, FUN = 2.2, 2.0, 3.6
        vo = [(0.25, T["ask"]), (ASK + 0.55, item[0]),
              (ASK + REV + 0.2, item[3])]
        voice = os.path.join(tmp, "voice.wav")
        got_voice = _voice_track(vo, voice, engine)
        events = [(0.8, "boing"), (ASK + 0.2, "pop"), (ASK + 1.0, "ding"),
                  (ASK + REV + 0.05, "sparkle"), (ASK + REV + 2.0, "giggle")]
        fx = os.path.join(tmp, "fx.wav")
        got_fx = FX.render_track(events, ASK + REV + FUN + 2, fx)
        music = os.path.join(tmp, "m.wav")
        SEN.tune(music, 40.0)

        segment_frames(tmp, 0, item, ASK, REV, FUN, topic)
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
        return out, item
    finally:
        D.W, D.H = saved_w, saved_h
        shutil.rmtree(tmp, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="colours", choices=sorted(TOPICS))
    ap.add_argument("--minutes", type=int, default=6)
    ap.add_argument("--engine", default="edge", choices=["edge", "sapi"])
    ap.add_argument("--out", default=os.path.join(HERE, "learn.mp4"))
    a = ap.parse_args()
    out, total = build(a.topic, a.out, a.minutes, a.engine)
    print("%s  %.0f seconds" % (out, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
