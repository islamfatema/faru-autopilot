# -*- coding: utf-8 -*-
"""Turn one topic from a channel's topic bank into a full documentary storyboard.

Before this existed the documentary workflow alternated between two hand written
files, so it re-uploaded the same two videos every week forever. That is
duplicate content, and YouTube treats it accordingly.

Now: each channel keeps a bank of topics (`topics_<key>.json`). A topic carries a
title, an angle, and the beats the episode should hit. This script picks the next
topic in rotation and expands it into the storyboard/meta/thumb trio that
docgen2.py, thumb.py and publish.py already consume.

Expansion uses Gemini when a key is available, because it writes far better
narration than a template can. If Gemini is unavailable or returns something that
fails validation, the beats are expanded deterministically instead - a shorter
episode, but a real and unique one. The run never publishes filler.

    python makeboard.py <channel_key> [out_dir]

Writes out_dir/storyboard.json, meta.json, thumb.json and prints the paths.
"""
import datetime
import json
import io
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))

# About six minutes, not thirteen.
#
# The old figure cleared 8 minutes so YouTube would allow mid-roll ads. No
# channel here is in the Partner Programme, so there are no mid-roll ads to
# place, and the length was costing real distribution. All 64 documentaries,
# measured 2026-10-14:
#
#     10-13 min   n=34   median 4 views   9% watched   1.0 minute
#     13+ min     n=29   median 5 views   6% watched   0.8 minute
#
# A viewer watches about a minute. On a thirteen-minute film that is 8%, and
# YouTube does not recommend a video people leave at 8%. The same minute out of
# a six-minute film is 17% - twice the signal for the same watch time, because
# someone who leaves at a minute leaves at a minute whatever the runtime.
#
# 117 words a minute is what these narrate at, measured against the durations
# YouTube reports - not the 150 the old figure assumed, which is why 1,500
# words was producing 12.8 minutes. Revisit this if a channel is ever accepted
# into the Partner Programme and mid-roll becomes real money.
MIN_WORDS = 620
TARGET_WORDS = 740
MIN_SHOTS = 34
MAX_SHOTS = 64

MOVES = ["push", "pull", "pan_l", "pan_r", "tilt_u", "tilt_d", "diag"]


# ---------------------------------------------------------------- topic bank
def load_topics(key):
    """Every topic file for this channel, highest-earning band first.

    A channel can carry more than one bank. `topics_money.json` holds economic
    and business history - how currencies die, why companies collapse, who
    prints the world's money. That band pays roughly $9-15 per thousand views
    against $2-7 for general interest, and mid-roll ads on an 8+ minute video
    multiply it again, so those episodes lead the rotation.
    """
    banks = []
    for name in ("topics_money_%s.json" % key, "topics_money.json",
                 "topics_%s.json" % key):
        p = os.path.join(HERE, name)
        if os.path.exists(p):
            got = json.load(io.open(p, encoding="utf-8"))
            print("  topics: %d from %s" % (len(got), name), flush=True)
            banks += got
    if not banks:
        raise SystemExit("no topic bank found for " + key)
    return banks


LEDGER = os.path.join(HERE, "published_docs.json")


def _norm(t):
    """Lower case, letters and digits only, so a changed emoji or a trailing
    hashtag does not make an episode look new."""
    import re as _re
    t = _re.sub(r"#\w+", " ", t or "").lower()
    return " ".join(_re.sub(r"[^a-z0-9 ]+", " ", t).split())


def read_doc_ledger():
    try:
        return set(_norm(t) for t in json.load(io.open(LEDGER, encoding="utf-8")))
    except Exception:
        return set()


def pick_topic(topics, offset=0):
    """The first episode, in bank order, that has never been published.

    This used to rotate by date - week * 2, plus one from Friday - which is
    right for two episodes a week and wrong for four: Monday and Wednesday got
    the same index, and so did Friday and Sunday. Adding episodes to the bank
    changed len(topics) and remapped every index besides. Three documentaries
    went out twice before it was noticed.

    A ledger cannot drift: it records what actually uploaded. If every episode
    has been used, stop - a missed slot costs a day, a repeat costs the channel.
    """
    done = read_doc_ledger()
    # An episode may be marked "lead": something written for a particular
    # reason - a measured search query, a set of photographs already checked -
    # that should go out next whichever bank it sits in. The money bank leads
    # the rotation by default because it pays more per view, and that is right
    # for the ordinary case, but it should not outrank a deliberate choice.
    for idx, t in enumerate(topics):
        if t.get("lead") and _norm(t.get("title")) not in done:
            print("lead episode: %s" % t.get("title"), flush=True)
            return t, idx
    for idx, t in enumerate(topics):
        if _norm(t.get("title")) not in done:
            print("ledger: %d episodes already published, choosing the first "
                  "that is not" % len(done), flush=True)
            return t, idx
    raise SystemExit("every episode in the bank has been published - "
                     "run grow_topics.py before publishing another")



# One request for a whole episode comes back about half the length asked for, no
# matter how the prompt is worded. Three requests of ordinary size do not.
# Two parts of 360 words is about 6.2 minutes at the 117 words a minute these
# actually narrate at. It was 3 x 520 - a 13-minute film with 9% retention and
# a median of four views - and that length existed only to clear the 8 minutes
# YouTube wants before it allows mid-roll ads, which an unmonetised channel
# cannot run. See the note on MIN_WORDS above.
# Three, not two. Two parts asked for 24 shots each and came back with about
# twenty, which is 520-680 narration words - under the publish floor every
# time. Between 6 and 15 December that refused 17 of 19 documentary runs
# across the three channels: nine days with no long-form at all, on the only
# format whose watch time counts toward the 4,000 hours.
PARTS = 3
SHOTS_PER_PART = 24
WORDS_PER_PART = 360


def chunk_beats(beats, parts):
    """Split the beats into roughly equal consecutive groups."""
    if len(beats) <= parts:
        return [[b] for b in beats]
    size = (len(beats) + parts - 1) // parts
    return [beats[i:i + size] for i in range(0, len(beats), size)]


# ---------------------------------------------------------------- gemini
# Preference order only. Hardcoded ids get retired without warning - the run on
# 2026-08-30 lost a whole documentary to a 404 on gemini-2.5-flash-lite - so the
# real list is discovered from the API.
# Measured against this key on 13 November, from two different networks:
# gemini-flash-latest answered 503 on every call and once simply timed out, so
# asking it first cost a retry slot on every part. gemini-2.5-flash answers.
# gemini-flash-lite-latest answers too - the note that used to sit here said it
# 404s, which was true of the id it pointed at then and is not true now; it is
# gemini-2.5-flash-lite that is retired ("no longer available to new users").
PREFER_MODELS = ["gemini-2.5-flash", "gemini-flash-lite-latest",
                 "gemini-3.5-flash", "gemini-flash-latest"]
_models = []


def discover_models(key):
    global _models
    if _models:
        return _models
    try:
        u = ("https://generativelanguage.googleapis.com/v1beta/models"
             "?pageSize=200&key=" + key)
        with urllib.request.urlopen(u, timeout=60) as r:
            d = json.loads(r.read())
        live = set()
        for m in d.get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                live.add(m["name"].split("/")[-1])
        _models = [m for m in PREFER_MODELS if m in live]
        if not _models:
            _models = sorted(m for m in live if "flash" in m and not any(
                x in m for x in ("image", "tts", "thinking", "omni")))
        print("  models: %s" % ", ".join(_models[:4]), flush=True)
    except Exception as e:
        print("  model discovery failed (%s), using preferences" % str(e)[:80], flush=True)
        _models = list(PREFER_MODELS)
    return _models


def gemini(prompt, key, timeout=180):
    """One part of the storyboard.

    A 429 means "wait", not "give up". Treating it as a failure is what made a
    rate-limited moment throw away a part that had already been written and drop
    the whole run back to the hand-written beats - a one minute video the length
    guard then correctly refused to publish.
    """
    # Every model's error, not just the last one. The last one used to be the
    # whole message, which reported a 404 on a model the run had not even
    # discovered while hiding the 429s that actually sank it.
    errors = []
    last = ""
    for m in discover_models(key):
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 1.0, "maxOutputTokens": 32768},
        }).encode()
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               + m + ":generateContent?key=" + key)
        for wait in (0, 25, 60, 90):
            if wait:
                print("  rate limited, waiting %ds" % wait, flush=True)
                time.sleep(wait)
            try:
                req = urllib.request.Request(url, data=body,
                                             headers={"content-type": "application/json"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    j = json.loads(r.read())
                parts = j["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in parts)
            except urllib.error.HTTPError as e:
                last = "%s: HTTP %s" % (m, e.code)
                if e.code != 429:
                    break
            except Exception as e:
                last = "%s: %s" % (m, str(e)[:120])
                break
        print("  gemini %s" % last, flush=True)
        errors.append(last)
    raise RuntimeError("all gemini models failed: " + "; ".join(errors))


def build_prompt(topic, beat_slice=None, part=None, parts=None):
    src = topic["beats"] if beat_slice is None else beat_slice
    beats = "\n".join("  %d. %s" % (i + 1, b) for i, b in enumerate(src))
    part_note = ""
    if parts:
        part_note = ("\nThis is part %d of %d of one continuous episode. Do not "
                     "introduce or conclude the whole episode - just cover the "
                     "beats below as part of the flow.\n" % (part, parts))
    return """You are writing a YouTube documentary script for a channel that explains history
and the world to a general audience. Write in clear, plain English. No filler, no
"welcome back to the channel", no asking for likes.

EPISODE TITLE: %s
ANGLE: %s
%s
BEATS THIS PART MUST COVER, in order:
%s

Return ONLY a JSON array of shot objects. No markdown fence, no commentary.

Each shot object:
  "type": one of "cinematic" (most shots), "textcard" (a single big statement),
          "map" (geography), "document" (a quote, letter, ledger or inscription),
          "compare" (two things set against each other)
  "say":  one or two sentences of narration for this shot. Plain spoken English.
  "real": ONLY when this shot shows a real object, place, building, artwork,
          document or animal that has been photographed - the name a museum or
          an encyclopaedia would use, 2-6 words, no adjectives: "Antikythera
          mechanism", "Pompeii thermopolium", "Trajan's Column relief",
          "carbonised bread Herculaneum". A photograph of the real thing beats
          any generated picture and is what separates this from a slideshow, so
          fill it whenever it honestly applies. Leave it out for an imagined
          scene (a battle, a crowd, a reconstruction of a lost building).
  "img":  a detailed image prompt for this shot, ending in ", 16:9". Describe a
          real scene with light, texture and mood. Never describe text or words
          inside the image.
  "move": one of push, pull, pan_l, pan_r, tilt_u, tilt_d, diag. Vary it - never
          use the same move more than twice in a row.

For "textcard" shots also add "big": a short punchy line of 2 to 5 words.
For "map" shots also add "route": a short description of what the map shows.
For "compare" shots also add "left_label" and "right_label".

HARD REQUIREMENTS:
- Between %d and %d shots for THIS part.
- The narration in this part must total at least %d words.
- Open with a concrete, specific moment - a person, a date, a scene. Never open
  with a general statement about history.
- At most 50%% of shots may be "cinematic". The rest must be spread across
  textcard, map, document and compare, mixed all the way through - a run of
  cinematic stills reads as a slideshow and is automatically rejected.
- Keep every "say" to 22 words or fewer. One shot that talks for too long
  leaves a still image on screen and fails the same check. Use more, shorter
  shots instead of fewer, longer ones.
- Every "img" must be visually different from the shots around it.
- End with a sentence that lands the point, not a call to subscribe.
""" % (topic["title"], topic["angle"], part_note, beats,
       SHOTS_PER_PART, SHOTS_PER_PART + 15, WORDS_PER_PART)


# ---------------------------------------------------------------- validation
def parse_shots(text):
    t = text.strip()
    t = re.sub(r"^```(?:json)?", "", t).strip()
    t = re.sub(r"```$", "", t).strip()
    i, j = t.find("["), t.rfind("]")
    if i < 0 or j < 0:
        raise ValueError("no JSON array in model output")
    return json.loads(t[i:j + 1])


def clean(shots):
    """Drop malformed shots and repair what is cheaply repairable."""
    out, last_move = [], None
    for s in shots:
        if not isinstance(s, dict):
            continue
        say = str(s.get("say") or "").strip()
        img = str(s.get("img") or "").strip()
        if not say or not img:
            continue
        typ = s.get("type") if s.get("type") in (
            "cinematic", "textcard", "map", "document", "compare") else "cinematic"
        mv = s.get("move") if s.get("move") in MOVES else None
        if mv is None or mv == last_move:
            mv = random.choice([m for m in MOVES if m != last_move])
        last_move = mv
        if not img.rstrip().endswith("16:9"):
            img = img.rstrip(" .,") + ", 16:9"
        shot = {"type": typ, "move": mv, "say": say, "img": img}
        real = str(s.get("real") or "").strip()
        if 3 <= len(real) <= 60:
            shot["real"] = real
        if typ == "textcard":
            shot["big"] = str(s.get("big") or " ".join(say.split()[:4])).upper()
        if typ == "map":
            shot["route"] = _route(s.get("route"))
        if typ == "compare":
            # render_compare needs two image prompts, not just two labels. Derive
            # them from the shot's own image so the pair still belongs together.
            shot["left_label"] = str(s.get("left_label") or "BEFORE")
            shot["right_label"] = str(s.get("right_label") or "AFTER")
            base = img.replace(", 16:9", "")
            shot["left"] = str(s.get("left") or (base + ", " + shot["left_label"].lower()
                                                 + " state, 16:9"))
            shot["right"] = str(s.get("right") or (base + ", " + shot["right_label"].lower()
                                                   + " state, 16:9"))
        out.extend(_split_long(shot))
    return out[:MAX_SHOTS]


# A shot's screen time is set by how long its narration takes to speak. Anything
# past ~22 words leaves one still image up for more than 11 seconds, which the
# anti-slideshow analyzer rejects outright. Split those into consecutive shots so
# the picture keeps changing.
MAX_SAY_WORDS = 22


def _split_long(shot):
    words = shot["say"].split()
    if len(words) <= MAX_SAY_WORDS:
        return [shot]
    parts, step = [], MAX_SAY_WORDS
    chunks = [words[i:i + step] for i in range(0, len(words), step)]
    if len(chunks[-1]) < 6 and len(chunks) > 1:      # avoid a stranded fragment
        chunks[-2].extend(chunks.pop())
    for n, ch in enumerate(chunks):
        s = dict(shot)
        s["say"] = " ".join(ch)
        if n:                                         # keep type/extras on the first
            s["type"] = "cinematic"
            for k in ("big", "route", "left_label", "right_label"):
                s.pop(k, None)
            s["move"] = random.choice([m for m in MOVES if m != shot.get("move")])
            s["img"] = shot["img"].replace(", 16:9", "") + ", different angle, 16:9"
        parts.append(s)
    return parts


def _route(raw):
    """The map renderer draws an animated line along [[x, y], ...] in 0-1 fractions.

    Models describe the route in words instead, so build a plausible path: a few
    points drifting across the frame. Purely decorative - it illustrates movement,
    it is not claiming a real geography.
    """
    if isinstance(raw, list) and len(raw) >= 2:
        ok = []
        for p in raw:
            if (isinstance(p, (list, tuple)) and len(p) == 2
                    and all(isinstance(v, (int, float)) for v in p)):
                ok.append([min(0.92, max(0.08, float(p[0]))),
                           min(0.92, max(0.08, float(p[1])))])
        if len(ok) >= 2:
            return ok
    x0, y0 = random.uniform(0.18, 0.34), random.uniform(0.30, 0.62)
    x1, y1 = random.uniform(0.62, 0.84), random.uniform(0.30, 0.62)
    n = random.choice([3, 4])
    pts = []
    for i in range(n):
        t = i / float(n - 1)
        pts.append([round(x0 + (x1 - x0) * t, 3),
                    round(y0 + (y1 - y0) * t + random.uniform(-0.06, 0.06), 3)])
    return pts


def words_of(shots):
    return sum(len(s["say"].split()) for s in shots)


def validate(shots):
    problems = []
    if len(shots) < MIN_SHOTS:
        problems.append("only %d shots (need %d)" % (len(shots), MIN_SHOTS))
    w = words_of(shots)
    if w < MIN_WORDS:
        problems.append("only %d narration words (need %d for about 6 minutes)"
                        % (w, MIN_WORDS))
    kinds = set(s["type"] for s in shots)
    if len(kinds) < 3:
        problems.append("only %d shot types, the result would look like a slideshow" % len(kinds))
    return problems


# ---------------------------------------------------------------- fallback
def from_beats(topic):
    """No AI: expand the hand written beats into a real, unique episode.

    Shorter than the AI version, but it is genuine content for this topic rather
    than a repeat of last week's video.
    """
    shots = []
    last = None
    for n, beat in enumerate(topic["beats"]):
        sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", beat) if x.strip()]
        for k, sent in enumerate(sentences):
            mv = random.choice([m for m in MOVES if m != last])
            last = mv
            typ = "textcard" if (k == 0 and n % 3 == 0) else "cinematic"
            shot = {
                "type": typ, "move": mv, "say": sent,
                "img": "%s, %s, cinematic documentary lighting, 16:9" % (
                    topic.get("look", "a historical scene"), sent[:90]),
            }
            if typ == "textcard":
                shot["big"] = " ".join(sent.split()[:4]).upper()
            shots.append(shot)
    return shots


# ---------------------------------------------------------------- outputs
def chapters(shots, total_words):
    """Rough chapter marks so the description carries a timeline."""
    out, running, mark = [], 0, 0
    step = max(1, len(shots) // 6)
    for i in range(0, len(shots), step):
        secs = int(running / 150.0 * 60)
        out.append("%d:%02d %s" % (secs // 60, secs % 60,
                                   " ".join(shots[i]["say"].split()[:6])))
        running += sum(len(s["say"].split()) for s in shots[i:i + step])
        mark += 1
        if mark >= 7:
            break
    return "\n".join(out)


def write_all(topic, shots, out_dir):
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    sb = {"title": topic["title"], "subtitle": topic.get("angle", ""), "shots": shots}
    total = words_of(shots)
    promo = ("\n\n---\nMade with Faru AI OS: type an idea, "
             "get a finished video with voice, captions and music, and post it "
             "to YouTube automatically.\n"
             "Try it free for 2 days: https://faru-pwa.vercel.app\n")
    # Ad revenue is only 30-50% of what a channel this shape actually earns; the
    # rest is affiliate, sponsorship and owned product, and education channels
    # routinely take more from links than from AdSense. So they go in from the
    # first episode rather than once it is "big enough" - a video published
    # today is still earning in three years.
    links = ("\n\nMENTIONED / RECOMMENDED\n"
             "The tool that makes these documentaries, free for 2 days:\n"
             "  https://faru-pwa.vercel.app\n"
             "Or have the videos made for you:\n"
             "  https://faru-pwa.vercel.app/service.html\n"
             + os.environ.get("AFFILIATE_BLOCK", ""))
    # The previous episode, named in the first lines where a viewer sees it
    # without expanding the description. There is no public API for end
    # screens, so on a channel chasing watch hours this is the only way to
    # give someone who reaches the end another film to go to.
    nxt = ""
    try:
        prev = json.load(io.open(os.path.join(HERE, "..", "featured_long.json"),
                                 encoding="utf-8"))
        if prev.get("title") and prev.get("url"):
            nxt = ("WATCH NEXT: %s\n%s\n\n" % (prev["title"], prev["url"]))
    except Exception:
        pass
    desc = (nxt
            + (topic.get("blurb") or topic["angle"]) + "\n\n"
            + chapters(shots, total)
            + "\n\nNew documentaries every day."
            + links
            + "\n\nSome links above may earn this channel a commission at no "
              "extra cost to you."
            + "\n\n#history #documentary #economics #finance #money #business")
    meta = {
        "title": topic["title"],
        "description": desc,
        "tags": topic.get("tags", ["history", "documentary", "education", "explained"]),
    }
    # The episode's first real subject, so the thumbnail can be a photograph
    # of the thing the film is about.
    _reals = [r for r in (topic.get("reals") or []) if str(r).strip()]
    thumb = {
        "real": topic.get("thumb_real") or (_reals[0] if _reals else None),
        "img": topic.get("thumb_img", topic.get("look", "a dramatic historical scene")
               + ", epic cinematic, 16:9"),
        "line1": topic.get("line1", topic["title"].split()[0]),
        "line2": topic.get("line2", " ".join(topic["title"].split()[1:3])),
        "badge": topic.get("badge", "TRUE"),
    }
    paths = {}
    for name, obj in (("storyboard.json", sb), ("meta.json", meta), ("thumb.json", thumb)):
        p = os.path.join(out_dir, name)
        io.open(p, "w", encoding="utf-8", newline="\n").write(
            json.dumps(obj, ensure_ascii=False, indent=1))
        paths[name] = p
    return paths, total


def apply_real_pool(shots, topic):
    """Put the episode's real subjects into shots that did not ask for one.

    Written because the storyboard writer only fills "real" when the model
    answers; on the free tier it often does not, and the fallback path never
    fills it at all. Every other eligible shot takes the next subject from the
    pool, so the film alternates a photograph of the real thing with a
    generated scene instead of being a hundred generated scenes.
    """
    pool = [str(r).strip() for r in (topic.get("reals") or []) if str(r).strip()]
    if not pool:
        return 0
    used, n = 0, 0
    for s in shots:
        if s.get("real") or s.get("type") not in ("cinematic", "document"):
            continue
        n += 1
        if n % 2:                      # every other eligible shot
            s["real"] = pool[used % len(pool)]
            used += 1
    print("  real subjects: %d shots assigned from a pool of %d"
          % (used, len(pool)), flush=True)
    return used


def next_episode(topics, current):
    """The episode that will actually publish after this one: the first in bank
    order that the ledger has not recorded and that is not this episode."""
    done = read_doc_ledger()
    cur = _norm(current.get("title"))
    for t in topics:
        n = _norm(t.get("title"))
        if n != cur and n not in done:
            return t
    return None


def outro_shot(nxt, current):
    """One short card naming the next episode - the reason to subscribe.

    The viewer who has just watched twelve minutes is the one most likely to
    subscribe, and the episode used to end without asking them anything.
    """
    if nxt:
        title = re.sub(r"#\w+", " ", nxt["title"]).strip()
        # Short on purpose: it has to fit one card under the eleven-second
        # slideshow limit even when the next title is long.
        say = "Next up: %s. Subscribe so it finds you." % title
        big = "NEXT: " + " ".join(title.split()[:5])
    else:
        say = "There is more like this on the channel. Subscribe so you do not miss it."
        big = "MORE SOON"
    return {"type": "textcard", "move": "push", "say": say, "big": big.upper(),
            "img": "%s, cinematic documentary lighting, 16:9"
                   % current.get("look", "a documentary scene")}


def publish_floor():
    """Minutes an episode must reach to be worth publishing.

    It was five. The comment under it is right that a two-minute clip titled
    like a documentary is worse than nothing - but five was guarding against
    something that cannot happen here. These render at 1920x1080, and YouTube
    classifies a video as a Short only when it is vertical or square AND under
    three minutes, so a horizontal four-minute episode is long-form whatever
    its length, and every minute of it counts toward the 4,000 hours.

    So the floor now sits just clear of that three-minute line. Under it the
    run still stops; above it a four-minute episode goes out instead of
    nothing, which is what nine days of refusals cost.
    """
    return float(os.environ.get("MIN_MINUTES", "3.5"))


def floor_words():
    """The same floor, in narration words, at the 150 wpm this reads at."""
    return publish_floor() * 150.0


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "history"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "_board")

    topics = load_topics(key)
    topic, idx = pick_topic(topics)
    print("episode %d/%d: %s" % (idx + 1, len(topics), topic["title"]), flush=True)

    gkey = (os.environ.get("OWNER_GEMINI_KEY") or "").strip()
    shots = []
    if gkey:
        # Three smaller passes rather than one huge one. A single request for the
        # whole episode consistently came back at about half the required length.
        groups = chunk_beats(topic["beats"], PARTS)
        collected, ok = [], True
        for n, grp in enumerate(groups, 1):
            got = []
            # Four, not two. An episode is an hour of compute and a
            # rate-limited minute used to turn it into a two-minute offcut the
            # length guard then threw away.
            for attempt in range(4):
                if attempt:
                    # gemini() has already backed off 25, 60 and 90 seconds
                    # inside the call. Retrying straight away just walks back
                    # into the same quota window, which is how four attempts
                    # became one attempt with extra steps.
                    pause = 120 * (2 ** (attempt - 1))
                    print("  part %d: waiting %ds before attempt %d"
                          % (n, pause, attempt + 1), flush=True)
                    time.sleep(pause)
                try:
                    raw = gemini(build_prompt(topic, grp, n, len(groups)), gkey)
                    got = clean(parse_shots(raw))
                    if len(got) >= SHOTS_PER_PART * 0.6:
                        break
                    print("  part %d attempt %d thin: %d shots" % (n, attempt + 1, len(got)),
                          flush=True)
                except Exception as e:
                    print("  part %d attempt %d failed: %s" % (n, attempt + 1, str(e)[:140]),
                          flush=True)
                    got = []
            if not got:
                ok = False
                break
            print("  part %d: %d shots, %d words" % (n, len(got), words_of(got)), flush=True)
            collected.extend(got)
        if ok and collected:
            cand = collected[:MAX_SHOTS]
            bad = validate(cand)
            if bad:
                print("  combined still short: %s" % "; ".join(bad), flush=True)
            # This said MIN_WORDS * 0.62 - 384 words, about two and a half
            # minutes - while the publish floor below refused anything under
            # five. So the generator kept accepting scripts the publisher then
            # threw away, and the run failed after an hour of compute. The two
            # numbers have to be the same number.
            if not bad or words_of(cand) >= floor_words():
                shots = cand
    else:
        print("  no OWNER_GEMINI_KEY, using the hand written beats", flush=True)

    if not shots:
        shots = clean(from_beats(topic))
        print("  fell back to beats: %d shots, %d words" % (len(shots), words_of(shots)), flush=True)

    # Photographs of the real thing, for the shots that did not ask for one.
    apply_real_pool(shots, topic)

    # The reason to subscribe, after the episode's own last line has landed.
    shots.append(outro_shot(next_episode(topics, topic), topic))

    paths, total = write_all(topic, shots, out_dir)
    mins = total / 150.0
    print("shots %d | words %d | about %.1f minutes" % (len(shots), total, mins), flush=True)
    for k, v in paths.items():
        print("  %s -> %s" % (k, v), flush=True)

    # Publishing a two minute clip titled like a documentary is worse for the
    # channel than publishing nothing, so stop the run instead. A visible failure
    # can be retried; a bad upload cannot be taken back.
    floor = publish_floor()
    if mins < floor:
        print("REFUSING to publish: %.1f min is below the %.1f min floor. "
              "Fix the generator or the topic, then re-run." % (mins, floor), flush=True)
        sys.exit(3)
    if mins < 8:
        print("NOTE: under 8 minutes, so no mid-roll ads on this one", flush=True)


if __name__ == "__main__":
    main()
