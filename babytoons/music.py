# -*- coding: utf-8 -*-
"""Make the song. Synthesised here, from public-domain melodies, for nothing.

The first cartoon this machine built had a character, a scene and no music,
and that is the whole difference between something a two-year-old sits
through and something they swipe past. Toddler attention is carried by the
tune and the beat, not by the picture - the picture is what they look at
while the song holds them.

There is no free music API, so the song is arithmetic: a melody line in a
soft bell timbre, a bass note under each bar, and a light pulse on the beat.
The melodies are nursery rhymes old enough to be public domain everywhere -
Twinkle Twinkle (1761), Mary Had a Little Lamb (1830), London Bridge, Old
MacDonald, BINGO - so nothing here can be claimed by anyone.

    from music import render_song, MELODIES
    beats = render_song("twinkle", "out.wav", bpm=96)

`beats` is what the animation needs: the start time and pitch of every note,
so a character can bounce ON the beat instead of near it.
"""
import math
import struct
import wave

SR = 44100

# Note names to semitones from C. Nursery melodies live in one octave, so
# nothing here needs to be cleverer than this.
_STEP = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6,
         "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def freq(note):
    """'C4' -> 261.63 Hz. 'R' is a rest."""
    if not note or note == "R":
        return 0.0
    name, octave = note[:-1], int(note[-1])
    return 440.0 * (2.0 ** ((_STEP[name] + (octave - 4) * 12 - 9) / 12.0))


# (note, beats). Written out rather than parsed from anything, so a melody is
# readable and a wrong note is obvious.
MELODIES = {
    "twinkle": {
        "title": "Twinkle Twinkle Little Star",
        # Whole words where a word spans two notes - a syllable spoken on
        # its own ("kle", "tle") is a noise, not a word, and that is what the
        # first version sang.
        "words": ["Twinkle", "", "twinkle", "", "little", "", "star",
                  "how", "I", "wonder", "", "what you", "", "are"],
        "notes": [("C4", 1), ("C4", 1), ("G4", 1), ("G4", 1),
                  ("A4", 1), ("A4", 1), ("G4", 2),
                  ("F4", 1), ("F4", 1), ("E4", 1), ("E4", 1),
                  ("D4", 1), ("D4", 1), ("C4", 2)],
    },
    "mary": {
        "title": "Mary Had a Little Lamb",
        "words": ["Mary", "", "had a", "", "little", "", "lamb",
                  "little", "", "lamb", "little", "", "lamb"],
        "notes": [("E4", 1), ("D4", 1), ("C4", 1), ("D4", 1),
                  ("E4", 1), ("E4", 1), ("E4", 2),
                  ("D4", 1), ("D4", 1), ("D4", 2),
                  ("E4", 1), ("G4", 1), ("G4", 2)],
    },
    "bridge": {
        "title": "London Bridge Is Falling Down",
        "words": ["London", "", "Bridge", "is", "falling", "", "down",
                  "falling", "", "down", "falling", "", "down"],
        "notes": [("G4", 1.5), ("A4", 0.5), ("G4", 1), ("F4", 1),
                  ("E4", 1), ("F4", 1), ("G4", 2),
                  ("D4", 1), ("E4", 1), ("F4", 2),
                  ("E4", 1), ("F4", 1), ("G4", 2)],
    },
    "macdonald": {
        "title": "Old MacDonald Had a Farm",
        "words": ["Old", "Mac", "Donald", "", "had a", "", "farm",
                  "E", "I", "E", "I", "O"],
        "notes": [("G4", 1), ("G4", 1), ("G4", 1), ("D4", 1),
                  ("E4", 1), ("E4", 1), ("D4", 2),
                  ("B4", 1), ("B4", 1), ("A4", 1), ("A4", 1), ("G4", 2)],
    },
}


# The words as a person actually says them, and the notes each line runs
# across. Bending a speaking voice onto single notes was tried twice and the
# verdict both times was that no word was recognisable - a syllable resampled
# and cut to half a second is a noise. A line spoken whole, laid over the bar
# it belongs to, is a person saying the rhyme in time with the tune, which is
# what most of this audience's favourite videos actually are.
LINES = {
    "twinkle": [(0, 6, "Twinkle twinkle little star"),
                (7, 13, "How I wonder what you are")],
    "mary": [(0, 6, "Mary had a little lamb"),
             (7, 9, "little lamb"),
             (10, 12, "little lamb")],
    "bridge": [(0, 6, "London Bridge is falling down"),
               (7, 9, "falling down"),
               (10, 12, "falling down")],
    "macdonald": [(0, 6, "Old MacDonald had a farm"),
                  (7, 11, "E I E I O")],
}


def _bell(f, secs, amp=0.33):
    """A soft marimba-ish note: a sine with two quiet harmonics and a fast
    decay. Square waves and sawtooths are harsh, and this audience is an
    infant with a speaker held close to their face."""
    n = int(secs * SR)
    out = [0.0] * n
    if f <= 0:
        return out
    for i in range(n):
        t = i / float(SR)
        env = math.exp(-3.4 * t / max(0.18, secs)) * (1 - math.exp(-t * 260))
        out[i] = env * amp * (math.sin(2 * math.pi * f * t)
                              + 0.26 * math.sin(4 * math.pi * f * t)
                              + 0.10 * math.sin(6 * math.pi * f * t))
    return out


def _bass(f, secs, amp=0.22):
    n = int(secs * SR)
    out = [0.0] * n
    if f <= 0:
        return out
    for i in range(n):
        t = i / float(SR)
        env = math.exp(-2.2 * t / max(0.2, secs)) * (1 - math.exp(-t * 120))
        out[i] = env * amp * math.sin(2 * math.pi * f * t)
    return out


def _click(secs=0.06, amp=0.10):
    """A woodblock tick, so the beat is felt and a toddler can clap to it."""
    n = int(secs * SR)
    out = [0.0] * n
    for i in range(n):
        t = i / float(SR)
        env = math.exp(-60 * t)
        out[i] = env * amp * math.sin(2 * math.pi * 1500 * t)
    return out


def _mix(buf, part, at):
    i = int(at * SR)
    need = i + len(part)
    if need > len(buf):
        buf.extend([0.0] * (need - len(buf)))
    for k, v in enumerate(part):
        buf[i + k] += v


def render_song(key, out_path, bpm=96, repeats=2, lead_in=0.6):
    """Write the wav, and hand back every note's time and pitch.

    The animation is driven from the same list, so the character lands on the
    beat exactly rather than approximately - which is the difference between
    a cartoon that feels made and one that feels thrown together.
    """
    m = MELODIES[key]
    spb = 60.0 / bpm
    buf = []
    beats = []
    t = lead_in
    for r in range(repeats):
        bar_pos = 0.0
        for idx, (note, length) in enumerate(m["notes"]):
            secs = length * spb
            _mix(buf, _bell(freq(note), secs * 1.05), t)
            word = m["words"][idx] if idx < len(m["words"]) else ""
            beats.append({"t": t, "secs": secs, "note": note, "word": word,
                          "i": idx, "repeat": r})
            # a bass note at the top of every second beat, and a tick on each
            if bar_pos % 2 < 0.001:
                _mix(buf, _bass(freq(note[0] + "2"), spb * 1.8), t)
            steps = max(1, int(round(length)))
            for b in range(steps):
                _mix(buf, _click(), t + b * spb)
            bar_pos = (bar_pos + length) % 4
            t += secs
        t += spb  # a breath between repeats
    peak = max((abs(v) for v in buf), default=1.0) or 1.0
    scale = 0.82 / peak
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, v * scale)) * 32767))
            for v in buf))
    return beats, t


if __name__ == "__main__":
    import sys
    key = sys.argv[1] if len(sys.argv) > 1 else "twinkle"
    beats, total = render_song(key, key + ".wav")
    print("%s: %d notes, %.1f seconds" % (MELODIES[key]["title"], len(beats), total))
