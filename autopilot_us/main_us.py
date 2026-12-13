# -*- coding: utf-8 -*-
"""
Rise Daily - headless US motivation Short generator + YouTube uploader.
Runs in GitHub Actions on a cron (5x/day): builds a fresh cinematic motivation
Short (AI image + Ken Burns zoom + deep US narrator voice + animated quote text
+ channel watermark) and uploads it to the USA YouTube channel. No device needed.

Env: YT_REFRESH_TOKEN_US (required)  YT_PRIVACY (default 'public')
"""
import io, os, re, sys, json, subprocess, asyncio, time, random, shutil, urllib.request, threading

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "_work"); os.makedirs(WORK, exist_ok=True)
ASSETS = os.path.join(HERE, "assets")
FONT = os.path.join(ASSETS, "Anton-Regular.ttf")
LOGO = os.path.join(ASSETS, "logo.png")
W, H = 1080, 1920   # full HD vertical
VOICE = "en-US-AndrewMultilingualNeural"   # warm, natural US narrator (v2 neural - reads, not recites)
# Fallbacks for the 403s: the same v2 neural tier, so a line spoken by
# the second voice does not sound like a different channel.
VOICES = [VOICE, "en-US-BrianMultilingualNeural",
          "en-US-AndrewMultilingualNeural", "en-US-EmmaMultilingualNeural"]

BANK = json.load(open(os.path.join(HERE, "scripts_us.json"), encoding="utf-8"))

CHANNEL_KEY = "us"

# ---------------- winner-loop: bias topic selection toward what is working ----------------
# One line at the end of every description. These videos reach exactly the
# people this app is for, and telling them costs nothing.
PROMO = ("\n---\n"
         "Made with Faru AI OS: type an idea, get a finished video with "
         "voice, captions and music, and post it to YouTube automatically.\n"
         "Try it free for 2 days: https://faru-pwa.vercel.app\n")


# Titles that tell the viewer something they believe is wrong. Measured on her
# own channels: the videos whose titles carry one of these outperform the rest
# by a wide margin - "Sharks Existed Before Trees" took 732 views while
# "Penguins Can Drink Saltwater", published the same way, took none.
COLLISION = (
    " older than", " younger than", " before ", " until ", " longer than",
    " bigger than", " smaller than", " closer than", " faster than",
    " more than", " outlived", " survived ", " still ",
    " originally ", " actually ", " really ", " never ",
    " isn't", " is not", " wasn't", " was not", " didn't", " did not",
    " can't", " cannot", " won't", " no one ", " nobody ",
    # The contractions below were missing, so titles that plainly overturn an
    # assumption - "Fortune Cookies Aren't Chinese", "Carrots Weren't Always
    # Orange" - were being sorted as ordinary. Adding them keeps the rule at
    # 9/9 against the channel's real winners and losers.
    " aren't", " are not", " weren't", " were not", " don't", " do not",
    " doesn't", " does not", " hasn't", " haven't", " couldn't", " wouldn't",
)
# Deliberately NOT included: "was once", "always", "only". They would catch more
# titles, but they also mark "Napoleon Was Once Attacked by Rabbits" - a real 0
# view video - as a winner, dropping the rule to 8/9. A looser rule that is wrong
# more often is worse than a tighter one that is right.


def overturns_assumption(d):
    """Does the title contradict something the viewer already believes?

    This is the single strongest signal in the channel's own history - stronger
    than topic, length or tags - so it decides the order.
    """
    t = " " + (d.get("title") or "").lower() + " "
    return any(k in t for k in COLLISION)


# The measured formula for this channel - see tools/formula.py. Optional on
# purpose: a posting run must never fail because a ranking helper moved.
try:
    sys.path.insert(0, os.path.join(HERE, "..", "tools"))
    import formula as _formula
except Exception as _e:
    _formula = None
    print("formula ranking unavailable (%s) - falling back to length only"
          % str(_e)[:60], flush=True)


try:
    sys.path.insert(0, os.path.join(HERE, "..", "growth"))
    import hooks as _hooks
except Exception:
    _hooks = None


def learned_weights():
    """What the growth loop measured: subjects to play first, and to hold back.

    Written daily by growth/apply.py from the diagnosis of every video on this
    channel. Missing file means the loop has not run yet, and the rotation
    falls back to the hand-written formula alone.
    """
    p = os.path.join(HERE, "..", "analytics", "weights_%s.json" % CHANNEL_KEY)
    try:
        w = json.load(open(p, encoding="utf-8"))
    except Exception:
        return {"prefer": set(), "avoid": set(), "length": [], "shapes": [],
                "recovery": False}
    return {"prefer": set(t.lower() for t in w.get("prefer_tags") or []),
            "avoid": set(t.lower() for t in w.get("avoid_tags") or []),
            "length": list(w.get("prefer_length") or []),
            # playbook.py has classified title shapes for weeks and apply.py
            # has written them here; until now nothing read them.
            "shapes": [s for s in (w.get("prefer_title_shapes") or [])
                       if s != "plain"],
            "recovery": bool(w.get("recovery_mode"))}


def biased_bank():
    """Order the rotation by what actually performs.

    Shape first - does the title overturn an assumption - then the winning tags
    analytics found. Everything still cycles exactly once before anything
    repeats; this only changes what comes first.
    """
    try:
        wf = os.path.join(HERE, "..", "analytics", "winners_%s.json" % CHANNEL_KEY)
        wt = set(t.lower() for t in json.load(open(wf, encoding="utf-8"))["tags"])
    except Exception:
        wt = set()

    def spoken_words(d):
        return sum(len(p.replace(chr(10), " ").split()) for p in d.get("phrases", []))

    # Words too common to mean anything when a title and a search query share
    # them. Without this "your" alone matches most of FaRu Fact's bank.
    _DEMAND_STOP = set((
        "the a an is are was were do does did of in on to for your you my it "
        "that this what why how much and or as at be been can could not no").split())

    def _demand_queries():
        """What people actually typed, from tools/demand.py.

        Only where it measured positive. On Rise it measured backwards - nobody
        searches YouTube for motivation - and ordering by it there would cost
        views rather than find them.
        """
        if CHANNEL_KEY == "us":
            return []
        p = os.path.join(HERE, "..", "analytics", "demand_%s.json" % CHANNEL_KEY)
        try:
            qs = json.load(open(p, encoding="utf-8"))["queries"]
        except Exception:
            return []
        out = []
        for q in qs:
            w = set(x for x in re.sub(r"[^a-z0-9 ]", " ", q["query"].lower()).split()
                    if x not in _DEMAND_STOP and len(x) > 2)
            if w:
                out.append(w)
        return out

    _DEMAND = _demand_queries()
    if _DEMAND:
        print("demand: %d measured searches ordering the rotation" % len(_DEMAND),
              flush=True)

    def demand_fit(d):
        """0 when somebody is already searching for this, 1 when nobody is.

        Published since 1 September: on FaRu Fact a title that matches a
        measured query takes a median of 7 views against 3, on History 109
        against 49. All three of FaRu Fact's breakouts - the only three of 160
        videos the feed ever pushed - were answers to a real search.
        """
        if not _DEMAND:
            return 0
        tw = set(x for x in re.sub(r"[^a-z0-9 ]", " ",
                                   re.sub(r"#\w+", "", d.get("title", "")).lower()).split()
                 if x not in _DEMAND_STOP and len(x) > 2)
        if not tw:
            return 1
        for q in _DEMAND:
            if len(tw & q) * 2 >= len(q):
                return 0
        return 1

    _QUESTION = re.compile(
        r"^(why|how|what|do|does|did|can|is|are|when|where|which|should|will)\b",
        re.I)

    def _shapes(title):
        """The shapes of one title, the same vocabulary growth/playbook.py uses."""
        t = (title or "").lower()
        out = []
        if re.search(r"\d", t):
            out.append("has_number")
        if re.search(r"\byou(r|rs)?\b", t):
            out.append("about_you")
        if " older than" in t or " before " in t or " than " in t:
            out.append("comparison")
        if ("actually" in t or "really" in t or " not " in t or "isn't" in t
                or "doesn't" in t):
            out.append("correction")
        if t.strip().endswith("?") or _QUESTION.match(t.strip()):
            out.append("question")
        if "this " in t:
            out.append("this_thing")
        return out or ["plain"]

    _WANT_SHAPES = set(_WEIGHTS["shapes"])
    if _WANT_SHAPES:
        print("measured: title shapes played first - %s"
              % ", ".join(sorted(_WANT_SHAPES)), flush=True)

    def shape_fit(d):
        """0 when the title is a shape this channel measures well on."""
        if not _WANT_SHAPES:
            return 0
        return 0 if _WANT_SHAPES & set(_shapes(d.get("title", ""))) else 1

    def question_fit(d):
        """0 when the title is the question somebody types, 1 when it is not.

        FaRu Fact only. Published since 1 September: a question-shaped title
        takes a median of 22 views against 4, and 9.9 search views a video
        against 3.5. The playbook cannot see this - it judges 45 videos at a
        time and only 15 of 160 titles were questions, under the three it needs
        before an attribute may decide anything. On Rise the same measurement
        is backwards, so this is not applied there.
        """
        if CHANNEL_KEY != "fun":
            return 0
        t = re.sub(r"#\w+", "", d.get("title", "")).strip()
        return 0 if (t.endswith("?") or _QUESTION.match(t)) else 1

    def length_fit(w):
        """0 inside the length this channel measures, 1 over it, 2 under it.

        Rise With Fate holds a viewer 15 seconds on a 23-30 second Short and 6
        seconds on one over 40, so on that channel the longest scripts were the
        worst ones and they were sorting first. Where nothing has been
        measured the band is 78 words and up, which is the September rule
        unchanged.
        """
        pref = _WEIGHTS["length"]
        # At the measured 2.0 words a second: 46-62 words is 23-31 seconds,
        # 62-80 is 31-40. Not the 2.6 the floor was written against.
        if "<=20s" in pref:
            lo, hi = 26, 40
        elif "21-35s" in pref:
            lo, hi = 28, 48
        else:
            # A floor with no ceiling is why 53% of everything published runs
            # 41-50 seconds, the worst band on every channel. Measured at a
            # matched age over 579 Shorts: 21-30s takes 36 views, 31-40s 32,
            # 41-50s 21, over 50s 19 - and on the 49 days when a channel put
            # out both lengths, the short one won on 35 of them. 60 words is
            # Fatema's 30-second floor at the measured 2.0 words a second,
            # not the 2.6 it was first written against.
            lo, hi = 46, 62
        if w < lo:
            return 2
        return 0 if w <= hi else 1

    def rank(d):
        # Lower sorts earlier. Shape first - it is what separates 1,043 views
        # from 0 - then length, because every video published so far runs about
        # 12 seconds and the bank still holds hundreds of scripts that short.
        # Without this the newer, longer ones would wait months behind them.
        # What the channel actually converts on comes first. Rise gains 11.1
        # subscribers per thousand on a statement about the viewer; FaRu gains
        # 6.2 on the viewer's own body and nothing at all on zoo trivia;
        # History gains most on Rome doing something we assume is modern.
        # Negative so higher scores sort earlier.
        fit = -_formula.score(CHANNEL_KEY, d) if _formula else 0
        # What the numbers said yesterday, ahead of what the formula said in
        # September: a subject family this channel has already lost with sorts
        # last, one it wins with sorts first.
        tags = set(t.lower() for t in d.get("tags", []))
        # The first diagnosis of all three channels named the same failure more
        # than any other: WEAK_HOOK. A script whose opening line is a run-up
        # waits behind one whose opening line is the fact.
        hook = -_hooks.score(d)[0] if _hooks else 0
        measured = 0
        if tags & _WEIGHTS["avoid"]:
            measured = 1
        elif tags & _WEIGHTS["prefer"]:
            measured = -1
        # The hand-written, sourced series runs first and in its own order:
        # each episode ends by naming the next one, so they cannot be shuffled.
        # Where the channel has measured a length preference, length decides
        # before hook or formula fit do: on Rise it is worth 3.3x the median
        # views, which is more than either of them has ever been worth. Where
        # nothing was measured it stays the last tie-break, as before.
        fitted = length_fit(spoken_words(d))
        # Length orders the bank on every channel now, not only where the
        # learner has named a band. On FaRu it had named none, so length was
        # dropped from the ordering entirely while that channel's own numbers
        # said <=30s takes 55 views and >40s takes 19.
        early = fitted
        # Words per caption, which is the strongest thing measured on these
        # channels so far. 667 published videos joined to the script behind
        # them, with the video's own duration held constant: under 6 words a
        # caption took 112 median views and 74% viewed, against 38 and 49%
        # for 7.5 and over. It holds inside a single month, so it is not the
        # date, and it is the same on all three channels. Captions are spoken
        # AND burned on screen, so this is the cut rate - five words is a new
        # picture every two and a half seconds.
        caps = d.get("phrases") or []
        wpc = (sum(len(str(p).split()) for p in caps) / len(caps)) if caps else 99
        pace = 0 if wpc < 6 else (1 if wpc < 7.5 else 2)
        # When the click rule is advisory it still decides the order, and it
        # decides first. Demoting it on History stopped the channel going dry
        # and halved its views: the 44 Shorts it let through take 2.8 views a
        # day against 5.8 for the 10 that would have passed. A rule that
        # ranks nothing is a rule that was deleted.
        clicks = 0
        if _VIEW_IS_ADVISORY and _triggers is not None:
            try:
                clicks = 1 if _triggers.blocked(d) else 0
            except Exception:
                clicks = 0
        return (clicks,
                0 if d.get("series") else 1,
                d.get("series_n", 0),
                question_fit(d),
                pace,
                early,
                measured,
                hook,
                fit,
                0 if overturns_assumption(d) else 1,
                fitted,
                shape_fit(d),
                demand_fit(d),
                0 if wt & set(t.lower() for t in d.get("tags", [])) else 1)

    out = sorted(BANK, key=rank)
    shaped = sum(1 for d in BANK if overturns_assumption(d))
    print("rotation: %d/%d scripts overturn an assumption, played first"
          % (shaped, len(BANK)), flush=True)
    if wt:
        print("winner-loop: %d winning tags applied as the tie-break" % len(wt), flush=True)
    return out

_WEIGHTS = learned_weights()
if _WEIGHTS["prefer"] or _WEIGHTS["avoid"]:
    print("measured: playing %d preferred subjects first, holding back %d"
          % (len(_WEIGHTS["prefer"]), len(_WEIGHTS["avoid"])), flush=True)
if _WEIGHTS["recovery"]:
    print("measured: this channel is in RECOVERY - the generators have been told "
          "to change the failing variable", flush=True)
# --- the click rule, measured before the rotation needs it ---
# These lived beside worth_publishing, a thousand lines below the
# rotation. The rotation now sorts on the rule, so it has to know
# the answer before it sorts.
try:
    sys.path.insert(0, os.path.join(HERE, "..", "growth"))
    import triggers as _triggers
except Exception:
    _triggers = None

# A gate that blocks most of the bank has stopped separating good from bad and
# started disagreeing with the channel. Measured here rather than assumed,
# because on 1 October a gate left 573 scripts unpublished, cleared none of
# them, and the channels put out six Shorts in ten days.
#
# History is the case this was written for: 94% of its bank fails the VIEW
# rule, which wants a number, a comparison, a correction or "you" in the
# title. "Ancient Romans Used Lead Pipes for Drinking Water" has none of those
# and took 1,043 views. Where the disagreement is that wide the rule becomes
# advisory - biased_bank() still ranks by it through hooks and fit, so the
# titles that do earn a click still go first.
GATE_BLOCK_LIMIT = 0.60
_VIEW_IS_ADVISORY = False


def _measure_gate():
    global _VIEW_IS_ADVISORY
    if _triggers is None or not BANK:
        return
    try:
        blocked = sum(1 for d in BANK if _triggers.blocked(d))
    except Exception as e:
        print("gate self-check failed (%s) - leaving it enforcing" % str(e)[:70],
              flush=True)
        return
    share = blocked / float(len(BANK))
    if share > GATE_BLOCK_LIMIT:
        _VIEW_IS_ADVISORY = True
        print("gate: the click rule blocks %.0f%% of this bank (%d of %d) - too "
              "much to be separating good from bad here, so it ranks instead of "
              "blocking" % (share * 100, blocked, len(BANK)), flush=True)
    else:
        print("gate: the click rule blocks %.0f%% of this bank - enforcing"
              % (share * 100), flush=True)


_measure_gate()


def _on_niche(bank):
    """Last gate before anything is published.

    grow.py now refuses to WRITE a script that belongs on another channel, and
    377 that predated it were purged from the three banks. But a bank is a
    file: it can be hand-edited, or restored from a commit older than the gate.
    Twenty Rise uploads were anatomy trivia before any of this existed, so the
    check is worth repeating where it actually costs something - at upload.

    It only ever removes, and never to nothing: if it would empty the bank it
    returns the bank untouched rather than leave a channel silent.
    """
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "tools"))
        from grow import off_niche, other_channel_subjects, taken_elsewhere
        others = other_channel_subjects(CHANNEL_KEY)
    except Exception as e:
        print("niche gate unavailable (%s) - publishing unfiltered"
              % str(e)[:90], flush=True)
        return bank
    keep = [d for d in bank
            if not (off_niche(CHANNEL_KEY, d) or "").startswith("off-niche")
            and not taken_elsewhere(d.get("title", ""), others)]
    if len(keep) != len(bank):
        print("niche gate: %d of %d scripts belong on another channel - skipped"
              % (len(bank) - len(keep), len(bank)), flush=True)
    return keep or bank


BANK_ORDERED = _on_niche(biased_bank())

# Rotation origin: the day the non-repeating rotation was introduced.
# Do not change this - moving it re-runs scripts the channel has already posted.
ROTATION_ORIGIN = 1787961600   # 2026-08-29 00:00 UTC


def next_index(i):
    """Index of the i-th video in this run, advancing once per video published.

    This used to be int(time.time() // 3600) + i, which moved 24 places a day
    while the channel published 10 videos. The bank was consumed two and a half
    times faster than it was read, so a 64 script bank wrapped in under three
    days and the same videos went up again - which is what YouTube penalised.

    Deriving the slot from the posting interval instead means the index advances
    by exactly RUNS_PER_DAY * COUNT each day: one step per video, no skipping,
    and a full pass takes len(bank) / videos-per-day days.
    """
    runs = max(1, int(os.environ.get("RUNS_PER_DAY", "5")))
    count = max(1, int(os.environ.get("COUNT", "1")))
    step = 86400 // runs
    # Counted from a fixed origin, not from the epoch: an epoch-based slot is a
    # six figure number, so idx % len(bank) lands arbitrarily and wraps however
    # large the bank gets. From a fixed origin the index starts at 0 and climbs
    # one per video, so a growing bank genuinely prevents repeats.
    slot = int((time.time() - ROTATION_ORIGIN) // step)
    return max(0, slot) * count + i

def run(args, cwd=None):
    p = subprocess.run(args, capture_output=True, text=True, cwd=cwd)
    if p.returncode != 0:
        print("CMD FAIL:", " ".join(str(a) for a in args[:8]))
        print((p.stderr or "")[-2000:]); sys.exit(1)
    return p

def dur(path):
    p = subprocess.run(["ffprobe","-v","quiet","-show_entries","format=duration","-of","json",path],
                       capture_output=True, text=True)
    return float(json.loads(p.stdout)["format"]["duration"])

# ---------------- 1. narration (edge-tts) ----------------
async def _tts(text, out, voice=None):
    import edge_tts
    await edge_tts.Communicate(text, voice or VOICE, rate="-6%").save(out)

try:
    sys.path.insert(0, os.path.join(HERE, "..", "tools"))
    import localvoice as _localvoice
except Exception:
    _localvoice = None


def make_voices(phrases):
    # Voice EACH on-screen line separately so spoken words exactly match the caption
    # shown at that moment (perfect sync).
    durs = []
    for i, p in enumerate(phrases):
        spoken = p.replace("\n", " ").replace("—", ", ").strip()
        mp3 = os.path.join(WORK, "raw%d.mp3" % i); last = None
        # The free voice service started answering 403 on about half of all
        # requests in October. It is the service refusing a token, not us, so
        # the cure is patience and a second voice rather than failing the video.
        refused = 0
        for attempt in range(6):
            try:
                asyncio.run(_tts(spoken, mp3, VOICES[attempt % len(VOICES)]))
                if os.path.getsize(mp3) > 1200: break
            except Exception as e:
                last = e
                msg = str(e)[:70]
                # 403 is a refusal, not a queue: waiting does not help, and
                # waiting 45 seconds a caption turned a four-minute render into
                # forty. Two refusals and we speak it ourselves.
                if "403" in msg:
                    refused += 1
                    print("tts line %d: service refused (%s)" % (i + 1, msg), flush=True)
                    if refused >= 2:
                        break
                    continue
                wait = min(20, 4 * (attempt + 1))
                print("tts line %d try %d failed (%s) - waiting %ds"
                      % (i + 1, attempt + 1, msg, wait), flush=True)
                time.sleep(wait)
        if not (os.path.exists(mp3) and os.path.getsize(mp3) > 1200):
            # The service refused. Speak it on this machine instead: a smaller
            # voice is a video, and no voice is nothing.
            spoken_wav = os.path.join(WORK, "raw%d.wav" % i)
            if not (_localvoice and _localvoice.speak(spoken, spoken_wav)):
                raise RuntimeError("no voice available for line %d: %s" % (i + 1, last))
            mp3 = spoken_wav
        wav = os.path.join(WORK, "p%d.wav" % i)
        run(["ffmpeg","-y","-i",mp3,"-af","loudnorm=I=-16:TP=-1.5:LRA=11","-ar","48000","-ac","2",wav])
        durs.append(dur(wav))
    return durs

# ---------------- soft background music (procedural = copyright-safe, monetization-safe) ----------------
def make_music(dur_s, out):
    # A warm C-major pad (organ-like: fundamentals + 2nd harmonic), with a slow
    # ~16s "breathing" swell. Fully synthesized -> zero Content ID / copyright risk.
    notes = [130.81, 164.81, 196.00, 261.63, 329.63]  # C3 E3 G3 C4 E4
    body = "+".join("(sin(2*PI*%.2f*t)+0.3*sin(2*PI*%.2f*t))" % (f, 2*f) for f in notes)
    expr = "(0.55+0.45*sin(2*PI*t/16))*0.12*(%s)" % body
    fo = max(0.0, dur_s - 2.0)
    run(["ffmpeg","-y","-f","lavfi","-i","aevalsrc=%s:s=48000:d=%.2f" % (expr, dur_s),
         "-af","tremolo=f=0.1:d=0.4,aecho=0.85:0.9:900|1600:0.3|0.2,lowpass=f=2200,highpass=f=70,"
               "afade=t=in:st=0:d=2,afade=t=out:st=%.2f:d=2" % fo,
         "-ac","2","-ar","48000", out])

# ---------------- 2. background image (Pollinations, with bundled fallback) ----------------
STYLE_SUFFIX = ", photorealistic, cinematic photography, sharp focus, highly detailed, professional lighting, 8k"

def get_image(prompt, slot):
    prompt = prompt + STYLE_SUFFIX
    dst = os.path.join(WORK, "bg.jpg")
    enc = urllib.parse.quote(prompt)
    seed = random.randint(1, 999999)
    url = ("https://image.pollinations.ai/prompt/%s?width=1080&height=1920&nologo=true&seed=%d&model=flux"
           % (enc, seed))
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
            if len(data) > 8000:
                open(dst, "wb").write(data)
                print("image: Pollinations ok (%d bytes)" % len(data))
                return dst
        except Exception as e:
            print("Pollinations try failed:", str(e)[:120]); time.sleep(3)
    # fallback: one of the bundled cinematic backgrounds
    k = (slot % 6) + 1
    shutil.copy(os.path.join(ASSETS, "bg%d.jpg" % k), dst)
    print("image: fallback bg%d.jpg" % k)
    return dst



SHOT_ANGLES = ["cinematic wide establishing shot", "dramatic close up detail shot",
               "epic aerial view", "macro detail shot, shallow depth of field",
               "dynamic low angle shot", "atmospheric medium shot"]

MAX_IMAGES = 6   # more than this just slows the run down; images are reused instead

IMG_TIMEOUT = 90    # a 1080x1920 generation measured ~45s; 25 was not enough and
                    # almost every image was quietly falling back to a stock one
IMG_TRIES = 2
GIVE_UP_AFTER = 2   # consecutive refusals before we stop asking and use photos
VISUALS_URL = "https://faru-pwa.vercel.app/api/visuals"
OWNER_EMAIL = "lovetocode2010@gmail.com"


def _download(url, dst, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    if len(data) < 8000:
        raise ValueError("response too small")
    open(dst, "wb").write(data)
    return dst


def _generated(i, base_prompt, angle=True):
    """One AI image. Sequential by design - asking for several at once gets 429.

    angle=False for a prompt that already describes its own framing: a written
    shot list says "macro, eye-level" and appending "epic aerial view" to that
    gives an image of neither.
    """
    if angle:
        prompt = "%s, %s%s" % (base_prompt, SHOT_ANGLES[i % len(SHOT_ANGLES)], STYLE_SUFFIX)
    else:
        prompt = base_prompt + STYLE_SUFFIX
    url = ("https://image.pollinations.ai/prompt/%s?width=1080&height=1920"
           "&nologo=true&seed=%d&model=flux"
           % (urllib.parse.quote(prompt), random.randint(1, 999999)))
    for attempt in range(IMG_TRIES):
        try:
            return _download(url, os.path.join(WORK, "img%d.jpg" % i), IMG_TIMEOUT)
        except Exception as e:
            print("  img%d attempt %d: %s" % (i, attempt + 1, str(e)[:56]), flush=True)
            time.sleep(3 * (attempt + 1))
    return None


def _photos(query, count):
    """Real photographs of the subject, via the app's own Pexels key."""
    try:
        body = json.dumps({"email": OWNER_EMAIL, "query": query[:80], "count": count}).encode()
        req = urllib.request.Request(VISUALS_URL, data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read()).get("urls", []) or []
    except Exception as e:
        print("  photos unavailable: %s" % str(e)[:70], flush=True)
        return []


# Words that carry no picture. A stock library answers "phone battery winter"
# well and "Close-up of a modern smartphone resting on frosty" badly, because
# the second is prose and it matches on whatever noun it finds - which is how a
# video about a cold phone opened on a glass of water.
_NOPIC = set((
    "why does do did is are was were the a an of in on at to for and or but "
    "your you our their his her its it this that these those what which who "
    "how when where actually really just even still more most very much many "
    "close up shot photo image vertical with without from into over under "
    "modern beautiful cinematic dramatic realistic detailed high quality "
    "resting lying sitting standing background foreground view angle "
    "not never always every all some any one two three than then "
    "had has have having been being am be was were make makes made making "
    "built build builds take takes took get gets got go goes went put puts "
    "use uses used reach reaches reached say says said see sees saw know "
    "knows knew think thinks thought come comes came give gives gave "
    "before after during while until since about here there back again "
    "right now first second third last next other another same different "
    "can could would should will shall may might must wouldn couldn "
    "shouldn doesn don isn aren wasn weren hasn haven didn won lot kind "
    "sort thing things way ways time times year years day days "
    # words that describe a picture rather than name a thing: they come
    # out of the generator prompt and mean nothing to a stock library
    "photorealistic photograph photographic macro closeup wide portrait "
    "studio lighting lit sharp vivid soft warm cool golden bokeh depth "
    "field texture mood scene composition frame crop aspect ratio").split())


# Words that name no object a camera can point at. "reflection spoon upside
# down polished" returned six photographs of wine glasses for a video about a
# spoon, because a stock library ranks on the whole phrase and "reflection"
# and "polished" are what glassware is tagged with. The subject was the one
# word that mattered and it was outvoted by the four around it.
_ABSTRACT = set((
    "reflection illusion effect reason cause result process system energy "
    "power growth speed heat light sound time space amount level rate "
    "change difference pattern shape surface angle direction motion force "
    "pressure balance value number percent part side point view idea fact "
    "truth secret science nature history world life body health mind brain "
    "feeling memory moment second minute hour day year").split())


# What to photograph, by the feeling the script names. First match wins, so
# the specific ones come first. Every one names a PERSON: a stock library
# answers "sad person looking out rainy window" with a photograph of someone,
# and answers "stop" with a road sign.
_FEELING_SHOTS = [
    ("sad", "sad person looking out rainy window"),
    ("grief", "person sitting alone quiet room"),
    ("lonel", "lonely person empty room window"),
    ("anxi", "anxious person hands on face"),
    ("fear", "worried person alone dark room"),
    ("afraid", "worried person alone dark room"),
    ("angry", "frustrated person head in hands"),
    ("anger", "frustrated person head in hands"),
    ("tired", "exhausted person resting head"),
    ("exhaust", "exhausted person resting head"),
    ("sleep", "person asleep bed morning light"),
    ("stress", "stressed person at desk late"),
    ("overwhelm", "overwhelmed person at cluttered desk"),
    ("doubt", "uncertain person looking down"),
    ("shame", "person covering face quiet"),
    ("fail", "person sitting on floor head down"),
    ("procrastin", "person staring at laptop distracted"),
    ("focus", "person concentrating at desk calm"),
    ("habit", "person tying running shoes morning"),
    ("discipl", "person running early morning street"),
    ("start", "person stepping out of door morning"),
    ("begin", "person stepping out of door morning"),
    ("confiden", "person standing tall sunlight portrait"),
    ("calm", "person breathing calm by window"),
    ("breath", "person breathing calm by window"),
    ("compar", "person looking at phone in bed"),
    ("phone", "person looking at phone in bed"),
    ("alone", "person walking alone quiet street"),
    ("growth", "person walking uphill sunrise"),
    ("hope", "person watching sunrise from hill"),
    ("", "person alone looking out window"),   # the default, still a person
]


def photo_queries(title, prompt, want=5):
    """Queries to try in order, narrowest first.

    A stock library answers one concrete noun well and a phrase badly: it
    matches the phrase loosely and ranks on whatever is most photographed,
    which is how "reflection spoon upside down polished" came back as
    glassware. So the first query is the single most concrete word in the
    title - the one that is not abstract and not filler - and only if that
    finds too little does it widen.
    """
    def words(t):
        t = re.sub(r"#\w+", " ", t or "")
        t = re.sub(r"[^A-Za-z0-9 ]", " ", t)
        return [w for w in t.lower().split()
                if w not in _NOPIC and len(w) > 2]

    tw = words(title)
    pw = [w for w in words(prompt) if w not in tw]
    solid = [w for w in tw if w not in _ABSTRACT]

    # This channel has no photographable subject, and taking the most concrete
    # word in the title gets the literal object behind a verb. A dry build on
    # 2026-11-24 of a script about sadness being a signal searched for "stop"
    # and came back with a STOP sign, a traffic light, a tow-away notice and
    # NO PARKING - eight shots of road signs over a script about grief. The
    # earlier image fixes were aimed at the other two channels, where the
    # subject is a horseshoe crab or a Roman aqueduct and the literal noun is
    # right.
    #
    # What every script here is about is the person watching, so that is what
    # the picture should be. The feeling the script names picks the person.
    feel = None
    low = " ".join(tw + pw) + " " + (title or "").lower()
    for word, shot in _FEELING_SHOTS:
        if word and word in low:
            feel = shot
            break
    return [feel or _FEELING_SHOTS[-1][1], _FEELING_SHOTS[-1][1],
            "person alone thoughtful portrait"]

    tries = []
    if solid:
        tries.append(solid[0])                       # the object itself
        if len(solid) > 1:
            tries.append(" ".join(solid[:2]))
    out = []
    for w in tw + pw:
        if w not in out:
            out.append(w)
        if len(out) >= want:
            break
    if out:
        tries.append(" ".join(out))                  # what it used to do
    fallback = " ".join((prompt or "").split()[:6])
    if fallback:
        tries.append(fallback)
    seen, uniq = set(), []
    for t in tries:
        if t and t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def photo_query(title, prompt, want=5):
    """The first query photo_queries would try. Kept for callers that want one."""
    q = photo_queries(title, prompt, want)
    return q[0] if q else ""


def get_images(base_prompt, n, slot, title=""):
    """Distinct on-topic visuals so the picture changes every few seconds.

    Three sources in order of how well they match the script: a generated image,
    then a photograph of the subject, then a packaged background. For weeks the
    first was silently failing and everything landed on the third, which is why
    video after video shared the same four pictures.
    """
    want = min(n, MAX_IMAGES)
    # one request, ~1s, so the fallbacks are ready before they are needed
    # Narrowest query first, widening only if it finds too little. One
    # concrete noun beats a phrase: "reflection spoon upside down polished"
    # came back as six wine glasses for a video about a spoon.
    pool = []
    for q in photo_queries(title, base_prompt):
        pool = _photos(q, want)
        print("  photo search: %r -> %d" % (q, len(pool)), flush=True)
        if len(pool) >= max(2, want // 2):
            break

    paths, made, photo, stock, refused = [], 0, 0, 0, 0
    for i in range(want):
        dst = os.path.join(WORK, "img%d.jpg" % i)
        got = None

        # The first picture is the thumbnail: on a Short it is the frame the
        # decision to watch is made on, inside about two seconds. It now comes
        # from the photo pool, which is searched on the subject by name, and
        # not from the image generator - which on this run produced a dark
        # chandelier for a video about a spoon and then returned
        # "HTTP Error 402: Payment Required" for every call after it. One
        # off-subject image is tolerable in the middle; it is not tolerable
        # first.
        if i == 0 and pool:
            try:
                got = _download(pool.pop(0), dst)
                photo += 1
            except Exception as e:
                print("  thumbnail photo failed: %s" % str(e)[:50], flush=True)
                got = None

        if got is None and refused < GIVE_UP_AFTER:
            got = _generated(i, base_prompt)
            if got:
                made += 1
                refused = 0
            else:
                refused += 1
                if refused >= GIVE_UP_AFTER:
                    print("  generator is refusing - using photographs for the rest",
                          flush=True)

        if not got and pool:
            try:
                got = _download(pool.pop(0), dst)
                photo += 1
            except Exception as e:
                print("  photo %d failed: %s" % (i, str(e)[:50]), flush=True)

        if not got:
            shutil.copy(os.path.join(ASSETS, "bg%d.jpg" % ((slot + i) % 4 + 1)), dst)
            got, stock = dst, stock + 1
        paths.append(got)

    print("images: %d generated, %d photos, %d stock  (for %d lines)"
          % (made, photo, stock, n), flush=True)
    if stock:
        # Loud on purpose: this failed silently for weeks.
        print("  !! %d/%d visuals are NOT unique to this video" % (stock, want), flush=True)

    while len(paths) < n:          # cycle back through them for the remaining lines
        paths.append(paths[len(paths) % want])
    return paths

# ---------------- caption fitting (prevents text overflowing off screen edges) ----------------
def fit_lines(text, maxw, base, minsz=44, maxlines=3):
    """Wrap+shrink a caption so every line fits inside maxw pixels.
    Fixes first/last words being cut off on mobile when a line was wider than the frame."""
    from PIL import ImageFont
    words = text.replace(chr(10), " ").split()
    best = ([text], minsz)
    for size in range(base, minsz - 1, -4):
        f = ImageFont.truetype(FONT, size)
        lines, cur, ok = [], "", True
        for w in words:
            t = (cur + " " + w).strip()
            if f.getlength(t) <= maxw:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
                if f.getlength(w) > maxw:
                    ok = False
                    break
        if cur:
            lines.append(cur)
        if ok and len(lines) <= maxlines:
            return lines, size
        best = (lines, size)
    return best

# ---------------- 3. compose (ffmpeg) ----------------

# Silence after a caption. 0.55s on every line meant almost four seconds of dead
# air in a thirty second video, which is where a Short loses people. Interior
# lines get just enough to breathe; the last one keeps a real tail so the ending
# does not feel cut off.
def tail(i, n):
    return 0.50 if i == n - 1 else 0.14


def caption_filters(i, lines, sz):
    """One drawtext per line, stacked - no newline anywhere for a build to draw.

    drawtext with a multi-line textfile put a .notdef box at the end of every
    line on the runner, and did not on the machine this was written on. Lines
    drawn one at a time cannot do that. The geometry is what drawtext would
    have produced: n lines of sz with 18 between them, the block centred.
    """
    gap = 18
    block = len(lines) * sz + (len(lines) - 1) * gap
    out = []
    for j in range(len(lines)):
        y = "(h-%d)/2+%d" % (block, j * (sz + gap))
        out.append(
            "drawtext=fontfile=Anton-Regular.ttf:textfile=p%d_%d.txt:"
            "fontcolor=white:fontsize=%d:x=max(0\\,(w-text_w)/2):y=%s:"
            "borderw=9:bordercolor=black@0.9:shadowcolor=black@0.6:"
            "shadowx=3:shadowy=3" % (i, j, sz, y))
    return ",".join(out)


def compose(imgs, phrases, durs):
    """One clip per line - its own image, camera move, handheld wobble, atmosphere
    and grain - crossfaded together. Replaces the single static background."""
    for f in (FONT, LOGO, os.path.join(ASSETS, "fog.jpg")):
        shutil.copy(f, os.path.join(WORK, os.path.basename(f)))
    N = len(phrases)
    moves = ["push", "pan_r", "pull", "tilt_d", "diag", "pan_l", "tilt_u"]
    # The crossfade has to be a fraction of the shortest shot, not a constant.
    # Captions are burned into each shot, so for the whole length of a
    # crossfade TWO captions are on screen at once, one on top of the other.
    # At the old 8-word captions a shot ran about 4 seconds and 0.32s of that
    # was 8% - unnoticeable. At 3-word captions a shot runs 1.2 seconds and
    # the same 0.32s is 27%: a quarter of the video is unreadable doubled
    # text. Seen on a dry build of "Does Greasy Food Actually Cure
    # Hangovers?" on 2026-11-17, where the closing card and the follow line
    # were printed across each other.
    _segs = [durs[i] + tail(i, N) for i in range(N)] or [1.0]
    XF = max(0.10, min(0.32, 0.12 * min(_segs)))
    clips = []
    for i, p in enumerate(phrases):
        d = durs[i] + tail(i, N)
        frames = int(d * 30)
        # 72% of the frame, not 86%. The same video is posted to Instagram
        # and TikTok, where a profile grid crops it square: at 86% the first
        # and last letter of every line were cut off - the shrimp Short read
        # "his shrimp makes heat / lose to the surface of th / un". Inside 72%
        # a centre square keeps the whole sentence.
        lines, sz = fit_lines(p, int(W * 0.72), 86)
        # One file per line, and one drawtext per line below. A single file
        # with real line breaks is what put a .notdef box at the end of every
        # caption on every video: the runner's ffmpeg draws the newline as a
        # glyph as well as breaking on it, while this laptop's 8.1.1 does not,
        # so it rendered clean here and shipped broken for 835 videos.
        for j, line in enumerate(lines):
            open(os.path.join(WORK, "p%d_%d.txt" % (i, j)), "w",
                 encoding="utf-8", newline=chr(10)).write(line)
        mv = moves[i % len(moves)]
        ph = (i % 5) * 1.1
        OW, OH = int(W * 1.14), int(H * 1.14)
        zi, zo = "min(1.0+0.00055*on,1.30)", "max(1.30-0.00055*on,1.0)"
        cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
        if mv == "push":
            z, x, y = zi, cx, cy
        elif mv == "pull":
            z, x, y = zo, cx, cy
        elif mv == "pan_r":
            z, x, y = "1.26", "min(on/%d*(iw-iw/zoom),iw-iw/zoom)" % frames, cy
        elif mv == "pan_l":
            z, x, y = "1.26", "max((1-on/%d)*(iw-iw/zoom),0)" % frames, cy
        elif mv == "tilt_d":
            z, x, y = "1.26", cx, "min(on/%d*(ih-ih/zoom),ih-ih/zoom)" % frames
        elif mv == "tilt_u":
            z, x, y = "1.26", cx, "max((1-on/%d)*(ih-ih/zoom),0)" % frames
        else:
            z = zi
            x = "min(on/%d*(iw-iw/zoom),iw-iw/zoom)" % frames
            y = "min(on/%d*(ih-ih/zoom),ih-ih/zoom)" % frames
        jx = "(iw-ow)/2 + 9*sin(2*PI*t*0.63+%.2f) + 5*sin(2*PI*t*1.27+%.2f)" % (ph, ph * 1.7)
        jy = "(ih-oh)/2 + 7*sin(2*PI*t*0.48+%.2f) + 4*sin(2*PI*t*1.09+%.2f)" % (ph * 1.3, ph)
        fc = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
              "zoompan=z='%s':x='%s':y='%s':d=%d:s=%dx%d:fps=30,"
              "crop=%d:%d:x='%s':y='%s'[mv];"
              "[1:v]scale=%d:%d,crop=%d:%d:x='120+90*sin(2*PI*t*0.05)':"
              "y='80+50*cos(2*PI*t*0.04)',format=gbrp,"
              "colorchannelmixer=rr=0.15:gg=0.15:bb=0.16[fog];"
              "[mv][fog]blend=all_mode=screen,"
              "drawbox=x=0:y=0:w=%d:h=%d:color=black@0.26:t=fill,"
              "eq=contrast=1.05:saturation=1.06,noise=alls=6:allf=t+u,vignette=PI/5,"
              "%s[tx];"
              "movie=logo.png[lg];[tx][lg]overlay=x=(W-w)/2:y=56[v]"
              % (int(OW * 1.18), int(OH * 1.18), int(OW * 1.18), int(OH * 1.18),
                 z, x, y, frames, OW, OH, W, H, jx, jy,
                 int(W * 2.2), int(H * 1.35), W, H, W, H,
                 caption_filters(i, lines, sz)))
        out = "clip%d.mp4" % i
        run(["ffmpeg", "-y", "-loop", "1", "-i", os.path.basename(imgs[i]),
             "-loop", "1", "-i", "fog.jpg", "-f", "lavfi",
             "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", fc,
             "-map", "[v]", "-map", "2:a", "-t", "%.2f" % d,
             "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium",
             "-crf", "18", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
             out], cwd=WORK)
        clips.append(out)

    # One filtergraph for the whole chain. Folding clips in one at a time
    # re-encodes everything built so far on every step, so the work grows with
    # the square of the clip count - the same bug that made the long-form
    # documentary run for four hours without finishing.
    args, steps = ["ffmpeg", "-y"], []
    for c in clips:
        args += ["-i", c]
    vprev, cur_d = "0:v", durs[0] + tail(0, N)
    for i in range(1, len(clips)):
        off = max(0.1, cur_d - XF)
        vout = "vx%d" % i
        steps.append("[%s][%d:v]xfade=transition=fade:duration=%.2f:offset=%.2f[%s]"
                     % (vprev, i, XF, off, vout))
        vprev = vout
        cur_d = off + durs[i] + tail(i, N)
    cur = "vmix.mp4"
    if steps:
        args += ["-filter_complex", ";".join(steps), "-map", "[%s]" % vprev, "-an",
                 "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-preset", "veryfast", "-crf", "18", cur]
        run(args, cwd=WORK)
    else:
        cur = clips[0]
    TOTAL = cur_d

    starts, t = [], 0.0
    for i in range(N):
        starts.append(t)
        t += durs[i] + tail(i, N) - (XF if i else 0)
    make_music(TOTAL, os.path.join(WORK, "music.wav"))
    ain, parts, labels = [], [], []
    for i in range(N):
        ain += ["-i", os.path.join(WORK, "p%d.wav" % i)]
        ms = int(max(0.0, starts[i] + 0.22) * 1000)
        parts.append("[%d:a]adelay=%d|%d,volume=1.0[v%d]" % (i, ms, ms, i))
        labels.append("[v%d]" % i)
    ain += ["-i", os.path.join(WORK, "music.wav")]
    parts.append("[%d:a]volume=1.0[mus]" % N)
    labels.append("[mus]")
    fa = (";".join(parts) + ";" + "".join(labels) +
          "amix=inputs=%d:normalize=0:dropout_transition=0,alimiter=limit=0.95,"
          "loudnorm=I=-15:TP=-1.5:LRA=11[a]" % len(labels))
    run(["ffmpeg", "-y", *ain, "-filter_complex", fa, "-map", "[a]",
         "-t", "%.2f" % TOTAL, "-ar", "48000", "-ac", "2",
         os.path.join(WORK, "mixed.wav")])

    out_mp4 = os.path.join(WORK, "final.mp4")
    run(["ffmpeg", "-y", "-i", cur, "-i", "mixed.wav", "-map", "0:v", "-map", "1:a",
         "-t", "%.2f" % TOTAL, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", os.path.basename(out_mp4)], cwd=WORK)
    return out_mp4


# ---------------- 4. upload to YouTube ----------------
def _open(req, timeout=60):
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        body = ""
        try: body = e.read().decode("utf-8", "replace")[:500]
        except Exception: pass
        print("HTTP %s on %s -> %s" % (e.code, req.full_url, body)); raise

def yt_access_token(refresh=None):
    data = json.dumps({"refresh_token": (refresh or os.environ["YT_REFRESH_TOKEN_US"]).strip()}).encode()
    req = urllib.request.Request("https://faru-pwa.vercel.app/api/yt-token", data=data,
                                 headers={"Content-Type": "application/json"})
    with _open(req) as r:
        j = json.loads(r.read())
    if not j.get("access_token"):
        raise RuntimeError("no access_token in response: " + str(j)[:200])
    return j["access_token"]

LAST_CAPTIONS = ([], [])     # the words and measured lengths of the last render


def _srt_time(t):
    """00:00:03,140 - the format SRT insists on."""
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def build_srt(phrases, durs):
    """A subtitle file with the timing the renderer actually used."""
    out, t = [], 0.0
    n = len(phrases)
    for i, (p, d) in enumerate(zip(phrases, durs)):
        end = t + d + tail(i, n)
        out.append("%d\n%s --> %s\n%s\n" % (i + 1, _srt_time(t), _srt_time(end),
                                             p.replace(chr(10), " ")))
        t = end
    return "\n".join(out)


# The site built from these videos - one page per video, with the transcript
# and the sources. It is the only audience Fatema owns, and website AdSense
# has no subscriber threshold, unlike anything on YouTube.
SITE = "https://islamfatema.github.io/faru-autopilot"


def ask_on_upload(vid, phrases):
    """Post the video's own closing question under it, straight away.

    seed_comments.py only asks on videos that already have 25 views, which on
    FaRu Fact is days later - and this week it took 2,110 views without one
    comment on anything published in it. Comments are what make YouTube widen
    a Short's audience and that is decided in the first hours, so the question
    has to be there from the first hour.

    No model call: the script already ends on a question, and it is already in
    `phrases`. One commentThreads.insert, 50 quota units.
    """
    refresh = (os.environ.get("YT_REFRESH_TOKEN_CAPTIONS") or "").strip()
    if not refresh or not phrases:
        return False
    ask = ""
    for p in reversed(phrases):
        line = " ".join((p or "").replace(chr(10), " ").split())
        if line.endswith("?") and len(line.split()) >= 4:
            ask = line
            break
    if not ask:
        return False
    try:
        tok = yt_access_token(refresh)
        body = json.dumps({"snippet": {
            "videoId": vid,
            "topLevelComment": {"snippet": {"textOriginal": ask}}}}).encode()
        req = urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
            data=body, headers={"Authorization": "Bearer " + tok,
                                "Content-Type": "application/json"})
        with _open(req) as r:
            r.read()
        print("  asked under it: %s" % ask[:60], flush=True)
        return True
    except Exception as e:
        print("  could not ask under it: %s" % str(e)[:110], flush=True)
        return False


# Which videos this run attached subtitles to, so a run that publishes three
# does not spend the whole day's caption budget on its own first video.
_CAPTIONED = []



# The name on a Short's cover, and the token the cover upload uses.
SHORT_BRAND = "RISE WITH FATE"
TOKEN_ENV = "YT_REFRESH_TOKEN_US"
def set_short_cover(vid, title, first_frame=None):
    """Give the Short a cover for the channel grid.

    The feed shows a Short's first frame, which is fine. The GRID - what
    somebody sees when they arrive at the channel - shows a frame YouTube
    picks, and on these videos it picks the middle: covers reading "in the
    nineteenth century." in lower case, and one with two captions ghosted
    over each other from a crossfade. Thirty of those in a grid reads as a
    fault, not a library.

    A failure here is never allowed to fail the upload: the video is up and
    a plain cover is a smaller problem than a crashed run.
    """
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "tools"))
        import short_cover
        cov = os.path.join(WORK, "cover.jpg")
        short_cover.build(title, cov, brand=SHORT_BRAND, image=first_frame)
        tok = yt_access_token(os.environ.get("YT_REFRESH_TOKEN_CAPTIONS")
                              or os.environ.get(TOKEN_ENV) or "")
        blob = open(cov, "rb").read()
        req = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
            "?videoId=" + vid + "&uploadType=media",
            data=blob, method="POST",
            headers={"Authorization": "Bearer " + tok,
                     "Content-Type": "image/jpeg",
                     "Content-Length": str(len(blob))})
        with _open(req, 180) as r:
            r.read()
        print("  cover set", flush=True)
        return True
    except Exception as e:
        print("  cover not set (%s)" % str(e)[:110], flush=True)
        return False


def upload_captions(vid):
    """Attach the real subtitles. Needs a token carrying force-ssl.

    Subtitles are the second call on a quota three channels share. An upload
    costs 1,600 units and a subtitle track 400, so at ten Shorts a channel the
    pool runs out - on 25 November every captions.insert of the day came back
    403 quotaExceeded while every upload went through. That is the right order
    to run out in, and it was luck rather than a decision.

    So it is a decision now: the first few videos of each channel's day get
    subtitles and the rest do not. A video that was never uploaded is worth
    less than a subtitle track that nobody reads.
    """
    refresh = (os.environ.get("YT_REFRESH_TOKEN_CAPTIONS") or "").strip()
    phrases, durs = LAST_CAPTIONS
    if not refresh or not phrases or len(phrases) != len(durs):
        return False
    try:
        budget = int(os.environ.get("CAPTION_BUDGET", "3"))
        already = int(os.environ.get("PUBLISHED_TODAY", "0")) + len(_CAPTIONED)
    except ValueError:
        budget, already = 3, 0
    if already >= budget:
        print("  subtitles skipped: %d of the day's %d already carry them, and "
              "the quota is better spent on the next upload" % (already, budget),
              flush=True)
        return False
    _CAPTIONED.append(vid)
    try:
        tok = yt_access_token(refresh)
        srt = build_srt(phrases, durs).encode("utf-8")
        meta = json.dumps({"snippet": {"videoId": vid, "language": "en",
                                       "name": "English", "isDraft": False}}).encode()
        b = "faru" + str(random.randint(10 ** 9, 10 ** 10))
        body = (("--%s\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n" % b).encode()
                + meta
                + ("\r\n--%s\r\nContent-Type: application/octet-stream\r\n\r\n" % b).encode()
                + srt
                + ("\r\n--%s--\r\n" % b).encode())
        req = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart",
            data=body, headers={"Authorization": "Bearer " + tok,
                                "Content-Type": "multipart/related; boundary=" + b})
        with _open(req) as r:
            r.read()
        print("  captions uploaded (%d lines)" % len(phrases), flush=True)
        return True
    except Exception as e:
        # Never let a subtitle failure touch the video that already published.
        print("  captions failed: %s" % str(e)[:120], flush=True)
        return False


def yt_upload(path, meta):
    tok = yt_access_token()
    body = json.dumps({"snippet": {"title": meta["title"], "description": meta["description"],
                                   "tags": meta.get("tags", []), "categoryId": "22"},
                       "status": {"privacyStatus": os.environ.get("YT_PRIVACY", "public"),
                                  "selfDeclaredMadeForKids": False}}).encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=body, headers={"Authorization": "Bearer " + tok,
                            "Content-Type": "application/json; charset=UTF-8",
                            "X-Upload-Content-Type": "video/mp4"})
    with _open(req) as r:
        loc = r.headers.get("Location")
    blob = open(path, "rb").read()
    put = urllib.request.Request(loc, data=blob, method="PUT",
                                 headers={"Content-Type": "video/mp4", "Content-Length": str(len(blob))})
    with _open(put, 300) as r:
        res = json.loads(r.read())
    return res.get("id")

import urllib.parse  # noqa (used in get_image)

CTAS = ["Save this and share it with someone who needs it today.",
        "Tag someone who needs to hear this. 💪",
        "Follow for your daily dose of motivation.",
        "Subscribe — your future self will thank you.",
        "Which line hit hardest? Comment below. 🔥"]
MOTIV_TAGS = ["motivation", "motivational", "mindset", "discipline", "success",
              "selfimprovement", "inspiration", "quotes", "shorts", "viral", "hardwork", "grind"]

HOOKS = ["Watch till the end. \U0001f525", "Save this. You'll need it.", "This is your sign.",
         "Stop scrolling. Read this.", "You needed to hear this today."]


# One closing line, spoken and on screen, rotated so a returning viewer does not
# hear the same words every time.
ENDERS = [
    "Which one hit hardest?",
    "Comment the one you needed today.",
    "Say it back to yourself once.",
    "Send this to the friend who quit.",
    "Tell me what you are working on.",
    "Who told you this was too late?",
    "Send this to someone starting over.",
    "What did you stop for no reason?",
    "Name the thing you keep putting off.",
    "Send this to the one who needs it.",
    "Agree, or is that too simple?",
    "What would you do with one free hour?",
]

def featured_long():
    """The newest documentary on this channel, or None.

    Every Short carries a link to it. This is the whole funnel: Shorts bring
    the traffic and pay about two cents a thousand, the documentaries pay
    several dollars a thousand and build the watch hours that open the Partner
    Programme. Written by longform/publish.py on each upload.
    """
    try:
        d = json.load(io.open(os.path.join(HERE, "featured_long.json"),
                              encoding="utf-8"))
        if d.get("url") and d.get("title"):
            return d
    except Exception:
        pass
    return None


def featured_line():
    f = featured_long()
    if not f:
        return ""
    return "\u25b6 FULL DOCUMENTARY: %s\n   %s\n\n" % (f["title"][:70], f["url"])


LINE_MAX = 34      # the caption renderer's width per line


def _clean_title(t):
    """The title as a person would say it: no hashtags, no emoji."""
    t = re.sub(r"#\w+", " ", t or "")
    t = "".join(ch for ch in t if ord(ch) < 0x2190 or ch in "'")
    return " ".join(t.replace("!", "").split())


def _wrap(text, width=LINE_MAX, lines=2):
    """Wrap at word boundaries into at most `lines` lines, or None if it will
    not fit. A title cut mid-thought reads strangely when it is spoken."""
    out, cur = [], ""
    for w in text.split():
        nxt = (cur + " " + w).strip()
        if len(nxt) <= width:
            cur = nxt
        else:
            out.append(cur)
            cur = w
            if len(out) >= lines:
                return None
    if cur:
        out.append(cur)
    return out if len(out) <= lines else None


def ask_arm(idx):
    """Which half of the subscribe test this video is in.

    The question changed on 2026-11-24. Placement has been answered: on
    History the two halves came back 0.57 and 0.59 subscribers per thousand -
    no difference - and on FaRu Fact asking last won, 1.77 against 1.07. So
    where the ask sits is not the constraint.

    What has never been tested is whether asking at all does anything. Across
    all three channels, 142,495 views have produced 49 subscriber events:
    0.34 per thousand, against 2 to 10 on a channel that works. At that rate
    100 subscribers on one channel needs 290,000 views, which is not reachable
    - so the rate has to move, not only the views.

    On 17 November the one explicit ask was removed from the captions, for
    retention: the closing cards were a third of a short video. This puts a
    four-word ask back in half of them and leaves the other half as they are
    now, so the next three weeks answer it.

    Strictly alternating on the rotation index, so the two arms stay the same
    size however many videos go out in a day, and no randomness can drift.
    """
    return "ask" if idx % 2 == 0 else "quiet"


def record_arm(vid, idx, title):
    """Write down which arm this video was in, so the test can be read later.

    A test whose assignment is not recorded is not a test - the rotation index
    is not recoverable from the video afterwards.
    """
    p = os.path.join(HERE, "..", "analytics", "ab_subscribe_%s.json" % CHANNEL_KEY)
    try:
        rows = json.load(open(p, encoding="utf-8"))
    except Exception:
        rows = {}
    rows[vid] = {"arm": ask_arm(idx), "title": title,
                 "published": time.strftime("%Y-%m-%d")}
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
        print("  subscribe test: %s arm" % ask_arm(idx), flush=True)
    except Exception as e:
        print("  could not record the test arm: %s" % str(e)[:90], flush=True)


def next_up_captions(next_title, ask=True):
    """One closing caption naming the next video, the reason to subscribe.
    One closing caption, not two. The appended tail - the comment prompt,
    the "Next:" card and a generic follow line - ran 8 seconds on a video
    whose script is 17: a third of the runtime with nothing in it. Under
    the old 40-second shape that tail was a fifth and it did not matter.
    Under the caption rule measured on 2026-11-16 the whole advantage is
    percent viewed, and in the Shorts feed people swipe the moment the
    content stops, so dead tail is the most expensive thing in the file.
    "Next: <title>" stays - it names a specific next video, which is a
    reason to stay. The generic follow line promised nothing and goes.
    """
    t = _clean_title(next_title) if next_title else ""
    wrapped = _wrap("Next: " + t) if t else None
    if wrapped:
        out = ["\n".join(wrapped)]
        if ask:
            out.append("Follow to catch it.")
        return out
    return ["Follow for tomorrow's."]


FIRST_FRAME = (", bright high contrast lighting, the subject unmistakable at a "
               "glance, vivid, sharp")

# ---------------- real photographs (Wikimedia Commons) ----------------
COMMONS = "https://commons.wikimedia.org/w/api.php"
FREE_LICENCE = ("public domain", "pd-", "cc0", "no restrictions")
CREDIT_LICENCE = ("cc by", "cc-by")
PHOTO_CREDITS = []       # [(file, licence, photographer)] for the description
_PHOTO_CACHE = {}


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def real_photo(query, dst, bright=False):
    """A freely licensed photograph of the real subject, filled to 9:16.

    The photograph is fitted whole over a blurred copy of itself rather than
    cropped to the middle: a museum object photographed in landscape loses its
    subject entirely to a centre crop.
    """
    if query in _PHOTO_CACHE:
        found = _PHOTO_CACHE[query]
    else:
        try:
            url = ("%s?action=query&generator=search&gsrnamespace=6&gsrsearch=%s"
                   "&gsrlimit=10&prop=imageinfo&iiprop=url|extmetadata|size"
                   "&iiurlwidth=1600&format=json"
                   % (COMMONS, urllib.parse.quote(query)))
            req = urllib.request.Request(url, headers={
                "User-Agent": "faru-autopilot/1.0 (shorts; +https://github.com/islamfatema/faru-autopilot)"})
            pages = None
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=40) as r:
                        pages = (json.loads(r.read()).get("query") or {}).get("pages") or {}
                    break
                except Exception as e:
                    if "429" not in str(e) or attempt == 2:
                        raise
                    time.sleep(6 * (attempt + 1))
            pages = pages or {}
        except Exception as e:
            print("  commons: %s" % str(e)[:60], flush=True)
            return None
        found = []
        for p in pages.values():
            info = (p.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName", {}).get("value") or "").strip()
            low = lic.lower()
            if any(m in low for m in FREE_LICENCE):
                credit = ""
            elif any(m in low for m in CREDIT_LICENCE):
                credit = _clean(meta.get("Artist", {}).get("value"))[:60]
            else:
                continue
            title = p["title"][5:]
            low = title.lower()
            # Book scans are not shots, and neither is a dead animal on black
            # in a museum drawer: the first Short built this way opened on
            # specimen MNHN-IU-2010-5211 and looked like nothing at all.
            if ("(ia " in low or "catalogue" in low or "specimen" in low
                    or "holotype" in low or "mnhn" in low or "nhmuk" in low
                    or "zookeys" in low or "plate " in low):
                continue
            # A drawing is not a photograph. The aeolipile Short came back with
            # a cartoon diagram, the word "Aeolipile" printed across it - and a
            # picture with text in it is the one thing these videos must not
            # have, because the caption is already there.
            if (low.endswith((".png", ".svg", ".gif"))
                    or any(w in low for w in ("diagram", "illustration", "drawing",
                                              "scheme", "schematic", "logo", "icon",
                                              "map of", "chart", "poster"))):
                continue
            px = (info.get("width") or 0) * (info.get("height") or 0)
            if px < 400000:
                continue
            found.append((px, title, lic, credit, info.get("thumburl") or info.get("url")))
        found.sort(key=lambda c: -c[0])
        _PHOTO_CACHE[query] = found
    if not found:
        return None

    # For the opening shot, walk the candidates until one is bright enough to
    # read in a feed. Everything after it can be moody.
    for _px, title, lic, credit, src in found[:4]:
        if _fetch_photo(src, dst):
            if bright and _too_dark(dst):
                print("  skipped a dark photo: %s" % title[:44], flush=True)
                continue
            PHOTO_CREDITS.append((title, lic, credit))
            print("  real photo: %s (%s)" % (title[:52], lic), flush=True)
            return dst
    return None


def _too_dark(path):
    """Mean luminance below what reads as an image in a feed."""
    try:
        from PIL import Image, ImageStat
        with Image.open(path) as im:
            return ImageStat.Stat(im.convert("L")).mean[0] < 62
    except Exception:
        return False


def _fetch_photo(src, dst):
    tmp = dst + ".src"
    try:
        req = urllib.request.Request(src, headers={"User-Agent": "faru-autopilot/1.0"})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
        if len(data) < 20000:
            return None
        open(tmp, "wb").write(data)
        # whole photograph over a blurred fill, so nothing is cropped away
        run(["ffmpeg", "-y", "-i", tmp, "-filter_complex",
             "[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
             "gblur=sigma=28,eq=brightness=-0.06[bg];"
             "[0:v]scale=%d:%d:force_original_aspect_ratio=decrease[fg];"
             "[bg][fg]overlay=(W-w)/2:(H-h)/2" % (W, H, W, H, W, H), dst])
        os.remove(tmp)
        from PIL import Image
        with Image.open(dst) as im:
            im.verify()
    except Exception as e:
        print("  commons photo failed: %s" % str(e)[:60], flush=True)
        return False
    return True


def photo_credit_lines():
    """Credit for the photographs used, required by CC BY and CC BY-SA."""
    named = ["%s - %s%s" % (t, l, (", " + c) if c else "")
             for t, l, c in PHOTO_CREDITS]
    if not named:
        return ""
    return ("\n\nPhotographs: Wikimedia Commons\n"
            + "\n".join("  " + n for n in named[:8]))


def get_shot_images(prompts, n, slot, reals=None):
    """One image per written shot, cycled if there are more captions than shots.

    get_images() varies one prompt by camera angle, which is right for a script
    that only names its subject. A series episode names four shots - what is in
    frame, how it is lit, how it cuts - so each one is generated from its own
    prompt and held for its share of the captions.
    """
    paths = []
    for i, p in enumerate(prompts[:MAX_IMAGES]):
        # A photograph of the real subject where the script names one. This is
        # what changed the documentaries: an image anyone can generate gives a
        # viewer no reason to stay, and the first second is the whole decision.
        want = (reals[i] if reals and i < len(reals) else None)
        if want:
            got = real_photo(want, os.path.join(WORK, "img%d.jpg" % i), bright=(i == 0))
            if got:
                paths.append(got)
                continue
        # The opening frame is the whole decision - 76% of viewers leave inside
        # the first second - and a moody, dark generation loses them before the
        # voice starts.
        got = _generated(i, p + (FIRST_FRAME if i == 0 else ""), angle=False)
        if not got:
            urls = _photos(" ".join(p.split()[:8]), 1)
            if urls:
                try:
                    got = _download(urls[0], os.path.join(WORK, "img%d.jpg" % i))
                except Exception:
                    got = None
        if got:
            paths.append(got)
    if not paths:
        return get_images(prompts[0], n, slot)
    # Hold each shot across its share of the captions, in the written order.
    base = list(paths)
    return [base[i * len(base) // n] for i in range(n)]


def keep_for_other_platforms(mp4, meta, idx):
    """A copy of the finished Short plus its caption, for TikTok and Reels.

    The caption is not the YouTube description: no funnel paragraph, no source
    list, just the line a person reads under a vertical video, and hashtags
    that work on those platforms.
    """
    try:
        pack = os.path.join(WORK, "pack")
        os.makedirs(pack, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-",
                      re.sub(r"#\w+", " ", meta["title"]).lower()).strip("-")[:60]
        base = os.path.join(pack, "%02d-%s" % (idx % 100, slug or "short"))
        shutil.copy(mp4, base + ".mp4")
        tags = ["#" + t for t in meta.get("tags", [])][:6]
        caption = re.sub(r"#\w+", "", meta["title"]).strip()
        io.open(base + ".txt", "w", encoding="utf-8", newline="\n").write(
            caption + "\n\n" + " ".join(tags) + "\n")
        print("  packed for other platforms: %s.mp4" % os.path.basename(base),
              flush=True)
    except Exception as e:
        # Never let packaging break a publish.
        print("  pack failed: %s" % str(e)[:70], flush=True)


def build_one(idx, next_title=None):
    d = json.loads(json.dumps(BANK_ORDERED[idx % len(BANK_ORDERED)]))
    print("--- [%d] %s" % (idx, d["title"]), flush=True)
    # The fact is the hook. Prepending a canned line ("This sounds fake, but
    # it's real.") pushed the only interesting thing in the video two seconds
    # back, and every upload opened identically - so a returning viewer heard
    # the same words and scrolled. A script may carry its own bespoke hook; if
    # it does not, the first caption leads.
    phrases = ([d["hook"]] if d.get("hook") else []) + d["phrases"]
    # Ask inside the video. The call to action used to sit in the description
    # only, and nobody watching a Short opens the description - so the videos
    # asked for nothing at all. A question gets answered where "like and
    # subscribe" gets ignored, and comments are what make YouTube show a Short
    # to more people.
    # Only add a closing line if the script did not write its own. The
    # generator is required to end on a question worth arguing with, and
    # appending a canned one on top of it made every video on the channel
    # finish the same way - which is a large part of why they felt repetitive
    # even when the facts were different.
    if not d.get("series") and not phrases[-1].rstrip().endswith("?"):
        phrases = phrases + [ENDERS[idx % len(ENDERS)]]
    # The reason to subscribe. 11,321 of FaRu's views in a month came from
    # people not subscribed and 65 from people who were - nobody comes back,
    # because nothing tells them there is a next thing to come back for.
    # Half of them are asked one caption earlier - see ask_arm(). The ask has
    # always been last, where two in five viewers have already gone, and its
    # placement has never been tested while four other explanations for the
    # conversion spread have been tested and failed.
    if not d.get("series"):
        phrases = phrases + next_up_captions(next_title, ask_arm(idx) == "ask")
    durs = make_voices(phrases)
    # Keep them for the subtitle file: these are measured lengths, so the
    # timing is exact rather than estimated from word counts.
    global LAST_CAPTIONS
    LAST_CAPTIONS = (list(phrases), list(durs))
    if d.get("imgs"):
        imgs = get_shot_images(d["imgs"], len(phrases), idx, d.get("reals"))
    else:
        imgs = get_images(d.get("img", "cinematic motivational landscape, dramatic, vertical 9:16"), len(phrases), idx, d.get("title", ""))
    mp4 = compose(imgs, phrases, durs)
    tags = list(dict.fromkeys(d.get("tags", []) + MOTIV_TAGS))[:15]
    hashtags = " ".join("#" + t for t in tags)
    # The link goes on line two, inside the ~100 characters YouTube shows before
    # "...more". At the bottom, where it used to be, it was never seen.
    # One tap: ?sub_confirmation=1 opens YouTube's subscribe dialog itself
    # rather than sending anyone to the channel page to find the button.
    sub = ("👉 Subscribe in one tap: "
           "https://www.youtube.com/@risewithfate?sub_confirmation=1\n"
           # Somewhere Fatema owns: every video here has a page with
           # its transcript and sources, and the site has had no
           # traffic while 29,487 views a month went past it.
           "📖 Every episode written out, with sources: "
           + SITE + "/us/\n")
    desc = (sub + featured_line() + "🔥 " + CTAS[idx % len(CTAS)] + "\n"
            + "▶ https://faru-pwa.vercel.app - free 2 days\n\n"
            + (d.get("desc") or d["narration"]) + photo_credit_lines()
            + "\n\nFollow Rise With Fate for daily motivation 🌟\n\n" + PROMO + "\n" + hashtags)
    return mp4, {"title": d["title"][:95], "description": desc, "tags": tags}


def published_titles():
    """Every title already on the channel, straight from YouTube.

    Authoritative, unlike a counter: the bank is re-sorted and appended to
    between runs, so a position means nothing across days.
    """
    try:
        tok = yt_access_token()

        def api(url):
            req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
            with _open(req) as r:
                return json.loads(r.read())

        ch = api("https://www.googleapis.com/youtube/v3/channels"
                 "?part=contentDetails&mine=true")
        if not ch.get("items"):
            return None
        uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]

        ids, page = [], None
        while True:
            u = ("https://www.googleapis.com/youtube/v3/playlistItems"
                 "?part=contentDetails&maxResults=50&playlistId=" + uploads)
            if page:
                u += "&pageToken=" + page
            j = api(u)
            ids += [it["contentDetails"]["videoId"] for it in j.get("items", [])]
            page = j.get("nextPageToken")
            if not page:
                break

        seen = set()
        for k in range(0, len(ids), 50):
            j = api("https://www.googleapis.com/youtube/v3/videos?part=snippet&id="
                    + ",".join(ids[k:k + 50]))
            for v in j.get("items", []):
                seen.add(norm_title(v["snippet"]["title"]))
        return seen
    except Exception as e:
        print("could not read published titles (%s)" % str(e)[:90], flush=True)
        return None


def norm_title(t):
    return " ".join((t or "").lower().split())


LEDGER = os.path.join(HERE, "published_%s.json" % CHANNEL_KEY)


def read_ledger():
    """Titles this channel has published, recorded locally.

    Costs no quota and works when the API does not - which matters, because the
    daily allowance is shared by all three channels and the repair jobs. The one
    time it ran out, the picker fell back to a counter and published "Mount
    Everest Isn't Earth's Highest Point!" for the second time.
    """
    try:
        with io.open(LEDGER, encoding="utf-8") as f:
            # Normalise on read. A hand-seeded ledger written with the original
            # casing matched nothing and reported "668 of 668 never published",
            # which would have let a repeat through.
            return set(norm_title(t) for t in json.load(f))
    except Exception:
        return set()


def append_ledger(titles):
    if not titles:
        return
    try:
        cur = sorted(read_ledger() | set(titles))
        tmp = LEDGER + ".tmp"
        with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(cur, f, ensure_ascii=False, indent=0)
        os.replace(tmp, LEDGER)
        print("ledger: %d titles recorded" % len(cur), flush=True)
    except Exception as e:
        print("could not write the ledger: %s" % str(e)[:100], flush=True)



# A script only goes out if it could actually hold someone. Measured on the
# banks as they stood: all 1,916 scripts ran about ten seconds and recited a
# definition - "Taste buds get basic tastes. Complex flavors are from smell." -
# which is exactly the video Fatema pointed at and said nobody would share.
# Publishing more of those costs the channel twice: no one watches, and it is
# the shape YouTube's inauthentic-content policy targets.
# 30 seconds is the floor Fatema set, and at the narration rate of about 2.6
# words a second that is 78 spoken words. Nothing shorter goes out, whatever
# else is true about it.
# Measured at 2.0 words a second across 341 published Shorts, so this is
# really a 39-second floor. It stays where it is on the two channels that are
# not hurt by it; Rise's band above overrides it from the measured side.
# Corrected 2026-11-12. 78 words came from 30 seconds at an assumed 2.6 words
# a second; the measured rate is 2.0, so 78 words is 39 seconds and the floor
# had been silently moved nine seconds past the rule it was meant to encode.
# 41-50s is the worst band on all three channels - 21 views against 36 for
# 21-30s at a matched age, and 14 against 32 on the days a channel published
# both.
#
# Lowered to 46 on 2026-11-16, which crosses the 30-second floor on purpose.
# Re-measured that day on every Short 7 to 45 days old, the 21-30s band is the
# best one on all three channels: History 116 median views against 75 for
# 31-40s and 36 for 41-50s, FaRu 104 against 32 and 25, Rise 28 against 30 and
# 7. Controlled against the date - only days where a channel published both a
# short one and a long one - short won 20 of 32 days, by 1.2x on History, 2.1x
# on Rise, 2.5x on FaRu. The floor was sitting one band above the best one,
# and Shorts watch time counts towards no monetisation threshold, so the
# seconds it was buying bought nothing.
MIN_SPOKEN_WORDS = 24      # 12 seconds at the measured 2.0 words/second.
                           # 24 rather than 28 because the 6-caption,
                           # 4-words-a-caption shape IS the best measured
                           # cell (95% viewed, 152 median views) and a 28
                           # floor was gating 189 scripts already written
                           # in it. Under 24 stays blocked: that is a
                           # recitation, not a video.
MIN_CAPTIONS = 6           # six is the real gate: it stops a five-line recital


def measured_floor():
    """The length this channel's own numbers prefer, if they say anything.

    The 30-second floor exists because ten-second recitations were killing the
    channels, and it stays the default. But Rise With Fate measures 196 median
    views on Shorts of 20 seconds or less against 90 overall, and 36 on 36-60s
    - so on a channel whose data prefers short, holding every script to 78
    spoken words is publishing the losing length on purpose.
    """
    # The per-channel length labels are gone from this floor. What the data
    # actually separates is words per caption, not seconds: at a fixed
    # duration, under 6 words a caption takes 112 median views against 38,
    # and it is the same answer on all three channels. So every channel gets
    # the same floor and `pace` in rank() does the ordering.
    return MIN_SPOKEN_WORDS, MIN_CAPTIONS






def worth_publishing(d, tier=0):
    """Is this script publishable at this tier?

    tier 0 is everything. Higher tiers drop one gate each, and exist because a
    gate that empties the schedule costs more than the video it blocked: on
    1 October, with 573 unpublished scripts in the bank, not one cleared tier 0
    and the channel published six Shorts in ten days.
    """
    caps = d.get("phrases") or []
    if tier >= 2:
        # last resort: a real video, shorter than the floor, still a whole thought
        spoken = sum(len(p.replace(chr(10), " ").split()) for p in caps)
        return len(caps) >= 6 and spoken >= 50
    # Five reasons a video has to earn before it is allowed out: a reason to
    # click, a reason to stay, a reason to answer, a reason to send it on, a
    # reason to come back. The three that cannot be added afterwards by the
    # machine block the publish; the other two are appended below and are
    # reported by growth/triggers.py rather than enforced here.
    if _triggers is not None and tier == 0 and not _VIEW_IS_ADVISORY:
        bad = _triggers.blocked(d)
        if bad:
            print("  skipped (%s): %s" % (", ".join(n for n, _ in bad), bad[0][1]),
                  flush=True)
            return False
    if d.get("series"):
        # Written to the 15-22 second brief on purpose, with a checked source
        # behind every line. The 30-second floor exists to keep ten-second
        # recitations off the channel; it should not throw these out.
        #
        # 50 was that brief's floor in October, when a caption was eight words.
        # Under the caption rule measured on 2026-11-16 an episode is eight
        # captions of four words - about 30 - so this exemption, written to let
        # series episodes through a stricter gate, had quietly become the
        # strictest gate on the machine and was blocking every new one. It is
        # the ordinary floor now; the six-caption minimum is what actually
        # stops a recitation.
        spoken = sum(len(p.replace(chr(10), " ").split()) for p in caps)
        return len(caps) >= MIN_CAPTIONS and spoken >= MIN_SPOKEN_WORDS
    min_words, min_caps = measured_floor()
    if len(caps) < min_caps:
        return False
    spoken = sum(len(p.replace(chr(10), " ").split()) for p in caps)
    return spoken >= min_words


_DUP_STOP = set(("the a an is are was were of in on to for and or not it its this that "
                 "with you your has have had can could than then more most actually "
                 "really just ago years year").split())
NEAR_DUP = 0.60


def _subject(title):
    """The content words of a title, roughly stemmed, for comparing subjects."""
    t = re.sub(r"#\w+", " ", title or "").lower()
    out = set()
    for w in re.findall(r"[a-z]+|\d[\d,]*", t):
        if w in _DUP_STOP or (len(w) < 3 and not w[0].isdigit()):
            continue
        w = re.sub(r"ies$", "y", w)
        if len(w) > 4:
            w = re.sub(r"(ing|ed|es|s)$", "", w)
        out.add(w)
    return out


def near_duplicate(title, others):
    """True if this title says the same thing as one already out.

    Overlap is measured against the shorter title, so a short title wholly
    contained in a longer one counts - "Ketchup Was Sold as Medicine" against
    "Ketchup Was Once Sold as Medicine".
    """
    a = _subject(title)
    if not a:
        return False
    for o in others:
        b = o if isinstance(o, set) else _subject(o)
        if not b:
            continue
        # A title that reduces to one or two content words ("You Were Built for
        # More Than This" -> {built}) is too thin to stand for a subject: scored
        # against the shorter set it matches everything sharing that one word.
        # Judge those against the longer set instead.
        n = min(len(a), len(b))
        if n < 3:
            n = max(len(a), len(b))
        if len(a & b) / float(n) >= NEAR_DUP:
            return True
    return False


class Picker:
    """Hands out the next script that has not been published yet."""

    def __init__(self):
        remote = published_titles()
        local = read_ledger()
        self.taken = set()
        self.tier = 0                # 0 = every gate; raised only when nothing passes
        self.published = []          # handed out this run, for the ledger
        self._taken_subjects = []    # subjects chosen this run
        self._seen_subjects = None   # built lazily from self.seen

        if remote is None and not local:
            # No way to know what has gone out. Skipping a slot is recoverable;
            # a duplicate is the thing YouTube penalised these channels for.
            self.seen = None
            print("cannot determine what has been published and there is no "
                  "ledger yet - skipping rather than risking a repeat", flush=True)
            return

        # YouTube is authoritative when reachable. The ledger fills the gap, and
        # also remembers scripts used on videos that have since been deleted.
        self.seen = (remote or set()) | local

        # Heal the ledger whenever the API answers. It only ever recorded what
        # this machine published since the ledger was added, so on 11 September
        # it was missing 57 of Rise's published titles and 65 of History's -
        # and runs that same week logged "ledger only (API unavailable)". On
        # such a run every one of those would have looked new and gone out
        # again, which is precisely how Everest was published twice. Writing
        # YouTube's full list back each time it is readable closes the gap.
        if remote is not None and (remote - local):
            append_ledger(remote - local)
        src = "youtube + ledger" if remote is not None else "ledger only (API unavailable)"
        left = sum(1 for d in BANK_ORDERED if norm_title(d["title"]) not in self.seen)
        print("%d of %d scripts never published  [%s]"
              % (left, len(BANK_ORDERED), src), flush=True)

    def _subjects(self):
        """Subjects already out, plus those chosen this run."""
        if self._seen_subjects is None:
            self._seen_subjects = [_subject(t) for t in (self.seen or ())]
        return self._seen_subjects + self._taken_subjects

    def take(self, i):
        if self.seen is None:
            raise RuntimeError("cannot verify what has already been published")
        for pos, d in enumerate(BANK_ORDERED):
            key = norm_title(d["title"])
            if key in self.seen or key in self.taken:
                continue
            if not worth_publishing(d, self.tier):
                continue
            # The same fact under another title - "Ancient Romans Used Concrete
            # That Heals Itself" after "Ancient Roman Concrete Can Heal Itself"
            # had already gone out. Checked against this run's picks too. This
            # one is never relaxed: a duplicate is the only failure the next
            # upload cannot make up for.
            if near_duplicate(d["title"], self._subjects()):
                continue
            self.taken.add(key)
            self.published.append(key)
            self._taken_subjects.append(_subject(d["title"]))
            return pos
        # Nothing left that is worth publishing. Posting a ten second recital of
        # a textbook definition is what the channels have been doing, and it is
        # both unshareable and the exact shape YouTube's inauthentic-content
        # policy penalises. Publishing nothing today is the better outcome.
        # Nothing at this tier. Relax one gate and look again rather than
        # publishing nothing: an empty schedule is what actually cost the
        # channels their reach in late September.
        if self.tier < 2:
            self.tier += 1
            print("  nothing clears tier %d - falling back to tier %d (%s)"
                  % (self.tier - 1, self.tier,
                     "without the trigger gate" if self.tier == 1
                     else "without the length floor"), flush=True)
            return self.take(i)
        raise RuntimeError("no unpublished script left at all - the generator "
                           "needs to catch up before posting again")

    def peek(self):
        """The title that will publish after the one just taken - without
        taking it. Used to tell the viewer what is coming next."""
        if self.seen is None:
            return None
        for d in BANK_ORDERED:
            key = norm_title(d["title"])
            if key in self.seen or key in self.taken:
                continue
            if not worth_publishing(d, self.tier):
                continue
            if near_duplicate(d["title"], self._subjects()):
                continue
            return d["title"]
        return None


def main():
    count = max(1, int(os.environ.get("COUNT", "1")))
    dry = bool(os.environ.get("DRY_RUN"))
    urls = []
    print("bank: %d scripts, %s days of runway at this rate"
          % (len(BANK_ORDERED),
             len(BANK_ORDERED) // max(1, count * int(os.environ.get("RUNS_PER_DAY", "5")))),
          flush=True)
    picker = Picker()
    for i in range(count):
        try:
            pos = picker.take(i)
            mp4, meta = build_one(pos, next_title=picker.peek())
            keep_for_other_platforms(mp4, meta, i + 1)
            if dry:
                print("DRY_RUN - built only:", mp4, flush=True); continue
            vid = yt_upload(mp4, meta)
            upload_captions(vid)
            set_short_cover(vid, meta.get("title", ""))
            # Which half of the subscribe-placement test this one was in. The
            # rotation index is not recoverable from the video afterwards, so
            # if it is not written down here the test cannot be read at all.
            record_arm(vid, pos, meta.get("title", ""))
            # The question goes up with the video, not a week later when
            # seed_comments.py finds it has 25 views and the feed has already
            # decided.
            ask_on_upload(vid, LAST_CAPTIONS[0])
            u = "https://youtu.be/%s" % vid
            urls.append(u); print("UPLOADED %d/%d %s" % (i + 1, count, u), flush=True)
            if i < count - 1:
                time.sleep(6)  # be gentle between uploads
        except Exception as e:
            print("FAILED item %d: %s" % (i + 1, str(e)[:200]), flush=True)
    if urls and not dry:
        append_ledger(picker.published[:len(urls)])
    print("ALL_URLS " + " ".join(urls), flush=True)

if __name__ == "__main__":
    main()
