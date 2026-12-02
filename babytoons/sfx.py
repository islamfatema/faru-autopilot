# -*- coding: utf-8 -*-
"""Sound effects, synthesised. The cheapest attention there is.

A baby turns towards a sound before it turns towards anything on a screen.
A video with music and a voice and no *events* in the sound is a video a baby
looks away from between the words - and Fatema's note was exactly that: make
it so they do not look away.

Every effect here is a few lines of numpy, so a thousand of them cost
nothing, and each one is tied to something happening in the picture: the lid
flies off and there is a whoosh, the shape lands and there is a pop, the word
appears and there is a sparkle.

    from sfx import POP, WHOOSH, DING, SPARKLE, BOING, place
"""
import math
import os
import struct
import wave

try:
    import numpy as np
except ImportError:
    np = None

SR = 44100


def _env(n, attack=0.004, decay=None):
    t = np.linspace(0.0, n / float(SR), n, endpoint=False)
    d = decay if decay is not None else (n / float(SR)) * 0.9
    return ((1 - np.exp(-t / attack)) * np.exp(-t / d)).astype(np.float32)


def pop(dur=0.13):
    """A bubble popping - a pitch that drops fast. Toddlers love it."""
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False)
    f = 900 * np.exp(-t * 16) + 160
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * _env(n, 0.002, dur * 0.3) * 0.55).astype(np.float32)


def boing(dur=0.34):
    """A spring. The sound of something bouncing, which is what is on screen."""
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False)
    f = 330 + 220 * np.sin(2 * np.pi * 7 * t) * np.exp(-t * 5)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * _env(n, 0.003, dur * 0.42) * 0.48).astype(np.float32)


def whoosh(dur=0.3):
    """Air. Played when the lid flies off, so the eye follows it up."""
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False)
    noise = np.random.RandomState(7).normal(0, 1, n)
    # a moving band, faked by multiplying noise with a rising sine
    band = np.sin(2 * np.pi * (600 + 2400 * t / dur) * t)
    return (noise * band * _env(n, 0.02, dur * 0.5) * 0.28).astype(np.float32)


def ding(dur=0.8):
    """A bright bell on the answer, so the word has a moment of its own."""
    n = int(dur * SR)
    t = np.linspace(0.0, dur, n, endpoint=False)
    v = np.zeros(n, dtype=np.float32)
    for f, a in ((1046.5, 1.0), (1568.0, 0.5), (2093.0, 0.3)):
        v += (a * np.sin(2 * np.pi * f * t)).astype(np.float32)
    return (v * _env(n, 0.002, dur * 0.4) * 0.3).astype(np.float32)


def sparkle(dur=0.7):
    """Little rising chimes, for confetti."""
    n = int(dur * SR)
    out = np.zeros(n, dtype=np.float32)
    for k, f in enumerate((1318, 1760, 2093, 2637)):
        at = int(k * 0.06 * SR)
        m = min(n - at, int(0.3 * SR))
        if m <= 0:
            break
        t = np.linspace(0.0, m / float(SR), m, endpoint=False)
        out[at:at + m] += (np.sin(2 * np.pi * f * t)
                           * _env(m, 0.002, 0.1) * 0.22).astype(np.float32)
    return out


def giggle(dur=0.9):
    """A small laugh, faked: four quick rising blips. It is not a real child
    laughing and it is not pretending to be - it is a friendly noise where a
    laugh belongs, and a baby answers it."""
    n = int(dur * SR)
    out = np.zeros(n, dtype=np.float32)
    for k in range(4):
        at = int(k * 0.13 * SR)
        m = int(0.1 * SR)
        if at + m > n:
            break
        t = np.linspace(0.0, m / float(SR), m, endpoint=False)
        f = 520 + k * 60 + 180 * t / (m / float(SR))
        ph = 2 * np.pi * np.cumsum(f) / SR
        out[at:at + m] += (np.sin(ph) * _env(m, 0.004, 0.04) * 0.3).astype(np.float32)
    return out


EFFECTS = {"pop": pop, "boing": boing, "whoosh": whoosh,
           "ding": ding, "sparkle": sparkle, "giggle": giggle}


def render_track(events, seconds, out_path):
    """events: [(seconds, name), ...] -> one wav the length of the video."""
    if np is None:
        return False
    buf = np.zeros(int(seconds * SR) + SR, dtype=np.float32)
    cache = {}
    for at, name in events:
        fn = EFFECTS.get(name)
        if fn is None:
            continue
        if name not in cache:
            cache[name] = fn()
        part = cache[name]
        i = int(at * SR)
        if i >= len(buf):
            continue
        m = min(len(part), len(buf) - i)
        buf[i:i + m] += part[:m]
    peak = float(np.max(np.abs(buf))) or 1.0
    if peak > 0.95:
        buf = buf / peak * 0.95
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype("<i2").tobytes())
    return True
