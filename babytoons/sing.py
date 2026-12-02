# -*- coding: utf-8 -*-
"""Make the voice sing the melody, by bending speech onto the notes.

There is no free API that sings. What there is, is free speech - edge-tts on
the runner, the Windows voice on Fatema's laptop - and a note is just speech
at a chosen pitch for a chosen length. So each syllable is spoken once, then
resampled to the note's frequency and stretched to the note's duration, and
laid onto the melody's timeline.

It is not a studio vocalist. It is a small bright voice singing the words in
tune and in time, which is what a two-year-old is listening for, and it costs
nothing and runs for ever.

    from sing import sing_melody
    ok = sing_melody("twinkle", beats, "vocal.wav")

Two things make the difference between this sounding sung and sounding like a
machine, and both are here: every syllable is resampled rather than merely
sped up - so the pitch really moves - and each one is trimmed of its silence
first, so the word starts exactly on the beat instead of a tenth of a second
after it.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import music as M  # noqa: E402

SR = 44100

# What the speaking voice sits at, roughly, in Hz. Everything is shifted
# relative to this, so it only has to be in the right area - being out by a
# few Hz moves the whole song equally and nobody can hear it.
BASE_HZ = {"edge": 265.0, "sapi": 190.0}


def _run(args):
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or "")[:200])
    return p.stdout


def speak_edge(text, out, voice="en-US-AnaNeural"):
    """Ana is a child's voice, and it is the whole point.

    The Windows voice this was built against is an adult text reader, and
    Fatema's verdict on it was that it would frighten a baby - which it
    would. A toddler video is sung or spoken by something small and soft, and
    everything else here is in service of that. Slowed further, because every
    word has to land on its own.
    """
    import asyncio
    import edge_tts
    asyncio.run(edge_tts.Communicate(text, voice, rate="-25%",
                                     pitch="+0Hz", volume="+0%").save(out))
    return os.path.getsize(out) > 800


def speak_sapi(text, out):
    """The Windows voice, for building and judging this without a network."""
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "try { $s.SelectVoice('Microsoft Zira Desktop') } catch {};"
        "$s.Rate = -2;"
        "$s.SetOutputToWaveFile('%s');"
        "$s.Speak('%s');"
        "$s.Dispose()" % (out.replace("'", "''"), text.replace("'", "''"))
    )
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                   capture_output=True, text=True)
    return os.path.exists(out) and os.path.getsize(out) > 800


def speak(text, out, engine):
    try:
        if engine == "edge":
            return speak_edge(text, out)
        return speak_sapi(text, out)
    except Exception as e:
        print("  voice failed on %r (%s)" % (text, str(e)[:70]), flush=True)
        return False


def _tempo_chain(ratio):
    """ffmpeg's atempo only takes 0.5..2.0, so a big stretch is several."""
    out = []
    r = ratio
    while r < 0.5:
        out.append("atempo=0.5")
        r /= 0.5
    while r > 2.0:
        out.append("atempo=2.0")
        r /= 2.0
    out.append("atempo=%.5f" % r)
    return ",".join(out)


def note_from_speech(src, out, target_hz, secs, base_hz):
    """One spoken syllable -> one sung note.

    Resampling changes pitch AND speed together; atempo then puts the speed
    back where it belongs, so only the pitch has moved. Afterwards the whole
    thing is fitted to the note's length and the silence at the front is cut,
    which is what puts the word on the beat.

    **The shift has to stay small.** The first version sent a 190 Hz speaking
    voice up to 440 and Fatema's verdict was that it clucked - which it did:
    resampling that far makes a chipmunk, and chopping the result into
    half-second pieces makes a chipmunk saying "ko". A singer does not reach
    for the instrument's octave, they sing the same tune an octave below it,
    and every ratio here is kept inside 0.8 to 1.3 by doing the same - the
    bells play the melody high, the voice sings it low.
    """
    hz = target_hz
    while hz / base_hz > 1.30:
        hz /= 2.0
    while hz / base_hz < 0.80:
        hz *= 2.0
    shift = max(0.80, min(1.30, hz / base_hz))
    # trim leading silence, resample for pitch, restore speed, fit the length
    # The word is allowed to run a little past its note and fade out over the
    # next one, the way a sung word does. Cutting every syllable dead on the
    # beat is the other half of why it sounded like clucking.
    hold = secs * 1.45
    chain = ("silenceremove=start_periods=1:start_threshold=-45dB:start_duration=0.02,"
             "asetrate=%d,aresample=%d,%s,"
             "apad=whole_dur=%.3f,atrim=0:%.3f,"
             "afade=t=in:st=0:d=0.03,afade=t=out:st=%.3f:d=%.3f,"
             "volume=1.3"
             % (int(SR * shift), SR, _tempo_chain(shift),
                hold, hold, secs * 0.72, hold - secs * 0.72))
    _run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", chain,
          "-ar", str(SR), "-ac", "1", out])
    return out


def sing_melody(rhyme, beats, out_path, engine="edge"):
    """Lay a sung syllable on every note of every verse."""
    m = M.MELODIES[rhyme]
    base = BASE_HZ.get(engine, 240.0)
    tmp = tempfile.mkdtemp(prefix="sing")
    try:
        # speak each distinct syllable once, not once per verse
        spoken = {}
        for w in set(x for x in m["words"] if x):
            raw = os.path.join(tmp, "s_%s.wav" % abs(hash(w)))
            if speak(w, raw, engine):
                spoken[w] = raw
        if not spoken:
            return False

        parts, filters, n = [], [], 0
        for b in beats:
            w = b["word"]
            if not w or w not in spoken:
                continue
            note = os.path.join(tmp, "n%04d.wav" % n)
            try:
                note_from_speech(spoken[w], note, M.freq(b["note"]),
                                 b["secs"], base)
            except Exception as e:
                print("  could not sing %r (%s)" % (w, str(e)[:60]), flush=True)
                continue
            parts.append(note)
            filters.append("[%d:a]adelay=%d|%d[v%d]"
                           % (n, int(b["t"] * 1000), int(b["t"] * 1000), n))
            n += 1
        if not parts:
            return False

        args = ["ffmpeg", "-v", "error", "-y"]
        for p in parts:
            args += ["-i", p]
        # ffmpeg wants ';' between filter chains and nothing between the
        # labels feeding the next one. Running them together gave "Trailing
        # garbage after a filter".
        mix = (";".join(filters) + ";"
               + "".join("[v%d]" % i for i in range(n))
               + "amix=inputs=%d:normalize=0,alimiter=limit=0.92" % n)
        args += ["-filter_complex", mix, "-ar", str(SR), "-ac", "1", out_path]
        _run(args)
        return os.path.exists(out_path) and os.path.getsize(out_path) > 2000
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)



def speak_lines(rhyme, beats, out_path, engine="edge"):
    """Say each line of the rhyme, whole, over the bar it belongs to.

    No pitch is touched. Bending speech onto single notes was tried twice and
    the verdict both times was that no word came out recognisable - which was
    right: a syllable resampled and cut to half a second is a noise, not a
    word. Here the tune is carried by the bells and the voice simply recites
    the line in time with it, which is a great deal of this audience's
    favourite videos, and it is intelligible because nothing has been done to
    it except to place it.

    The only processing is a gentle stretch, never past 0.82-1.22, so a line
    fits its bar without the voice turning into a chipmunk or a drawl.
    """
    lines = M.LINES.get(rhyme)
    if not lines:
        return False
    tmp = tempfile.mkdtemp(prefix="lines")
    try:
        said = {}
        for _, _, text in lines:
            if text in said:
                continue
            raw = os.path.join(tmp, "l_%s.wav" % abs(hash(text)))
            if speak(text, raw, engine):
                said[text] = raw
        if not said:
            return False

        parts, filters, n = [], [], 0
        for b_idx, (a, z, text) in enumerate(lines):
            src = said.get(text)
            if not src:
                continue
            for b in beats:
                if b["i"] != a:
                    continue
                start = b["t"]
                end = next((x["t"] + x["secs"] for x in beats
                            if x["i"] == z and x["repeat"] == b["repeat"]),
                           start + 3.0)
                window = max(0.8, end - start)
                have = float(_run(["ffprobe", "-v", "error", "-show_entries",
                                   "format=duration", "-of", "csv=p=0", src]).strip()
                             or window)
                # stretch towards the bar, but never far enough to distort
                ratio = max(0.82, min(1.22, have / window))
                out = os.path.join(tmp, "p%04d.wav" % n)
                # Softened on purpose: the top taken off so nothing is
                # sharp, a little room around it so it is not in the
                # listener's ear, and a gentle fade at each end. A hard, dry,
                # close voice is what makes a toddler video frightening
                # rather than comforting.
                _run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                      "silenceremove=start_periods=1:start_threshold=-45dB:"
                      "start_duration=0.02,%s,"
                      "highpass=f=90,lowpass=f=7200,"
                      "aecho=0.8:0.85:55:0.22,"
                      "afade=t=in:st=0:d=0.06,"
                      "volume=1.15" % _tempo_chain(ratio),
                      "-ar", str(SR), "-ac", "1", out])
                parts.append(out)
                ms = int(start * 1000)
                filters.append("[%d:a]adelay=%d|%d[v%d]" % (n, ms, ms, n))
                n += 1
        if not parts:
            return False
        args = ["ffmpeg", "-v", "error", "-y"]
        for p in parts:
            args += ["-i", p]
        mix = (";".join(filters) + ";"
               + "".join("[v%d]" % i for i in range(n))
               + "amix=inputs=%d:normalize=0,alimiter=limit=0.94" % n)
        args += ["-filter_complex", mix, "-ar", str(SR), "-ac", "1", out_path]
        _run(args)
        return os.path.exists(out_path) and os.path.getsize(out_path) > 2000
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    rhyme = sys.argv[1] if len(sys.argv) > 1 else "twinkle"
    engine = sys.argv[2] if len(sys.argv) > 2 else "sapi"
    beats, total = M.render_song(rhyme, os.path.join(HERE, "_bed.wav"),
                                 bpm=96, repeats=2)
    ok = sing_melody(rhyme, beats, os.path.join(HERE, "_vocal.wav"), engine)
    print("sung: %s  (%s, %.1fs)" % (ok, engine, total))
