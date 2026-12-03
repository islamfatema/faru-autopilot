# -*- coding: utf-8 -*-
"""Render one LuluLand Baby video and put it on the channel.

    python babytoons/post.py                 # the next one that is due
    python babytoons/post.py --dry           # build it, upload nothing

Five a day, each one a different lesson, with a ledger so the machine never
repeats itself. The rotation is over (topic x variant): the topic decides what
is taught, the variant decides who hosts it, which shapes are used and the
order the items come in, so "Learn Colours" is a different video the second
time and the fifth.

**selfDeclaredMadeForKids is TRUE on every upload here and that is not
optional.** It is a legal declaration under COPPA, and it costs real things -
no comments, no notifications, no personalised ads and so a much lower rate -
but a children's channel that does not declare it is the kind of mistake that
ends a channel rather than slows one down. Fatema's own standing rule is
growth that survives review.
"""
import argparse
import io
import json
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import learn as L  # noqa: E402

TOKEN_URL = "https://faru-pwa.vercel.app/api/yt-token"
LEDGER = os.path.join(HERE, "published.json")

# Who hosts it and what the lesson is dressed in. A variant is what stops the
# fourth "Learn Colours" being the third one again.
VARIANTS = [
    {"host": "bunny", "order": "forward", "minutes": 6},
    {"host": "chick", "order": "reverse", "minutes": 5},
    {"host": "cat", "order": "shuffle", "minutes": 7},
    {"host": "star", "order": "forward", "minutes": 4},
]

TITLES = {
    "colours": ["Learn Colours for Babies", "Colours for Toddlers",
                "Baby Learns Colours", "Colour Song for Kids"],
    "numbers": ["Learn to Count 1 to 5", "Counting for Babies",
                "Numbers for Toddlers", "Count With Me"],
    "animals": ["Animal Sounds for Babies", "What Does the Cow Say?",
                "Learn Animal Sounds", "Farm Animal Sounds for Kids"],
    "shapes": ["Learn Shapes for Babies", "Shapes for Toddlers",
               "Baby Learns Shapes", "Fun Shapes for Kids"],
}

DESC = (
    "%(title)s from LuluLand Baby.\n\n"
    "Bright colours, friendly faces and one thing at a time - made for "
    "babies and toddlers who are just starting to name the world.\n\n"
    "%(what)s\n\n"
    "Everything you see and hear here is made by us. No copyrighted "
    "characters, no copyrighted songs.\n\n"
    "Subscribe in one tap: https://www.youtube.com/@LuluLandBaby-af"
    "?sub_confirmation=1\n\n"
    "#kidslearning #toddler #babyvideo #learning #nurseryrhymes\n"
)

WHAT = {
    "colours": "In this one: red, yellow, blue, green, pink, orange, purple and white.",
    "numbers": "In this one: counting from one, with the right number of things on screen every time.",
    "animals": "In this one: the cow, the cat, the dog, the duck, the sheep and the bee - and the sound each one makes.",
    "shapes": "In this one: circle, square, star, heart and flower.",
}

TAGS = ["baby", "toddler", "kids", "learning", "preschool", "educational",
        "nursery", "babysongs", "learnforkids", "colours", "numbers",
        "animalsounds", "shapes", "lululand"]


def ledger():
    try:
        return json.load(io.open(LEDGER, encoding="utf-8"))
    except Exception:
        return {"done": []}


def save_ledger(d):
    io.open(LEDGER, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))


def next_job():
    """The next (topic, variant) nobody has published yet."""
    d = ledger()
    done = set(tuple(x) for x in d.get("done", []))
    combos = [(t, vi) for t in sorted(L.TOPICS) for vi in range(len(VARIANTS))]
    for c in combos:
        if c not in done:
            return c, d
    # everything has been made once - go round again, oldest first
    return combos[len(done) % len(combos)], d


def access_token():
    rt = (os.environ.get("YT_REFRESH_TOKEN_BABY") or "").strip()
    if not rt:
        raise RuntimeError("YT_REFRESH_TOKEN_BABY is not set")
    body = urllib.parse.urlencode({"refresh_token": rt}).encode()
    with urllib.request.urlopen(
            urllib.request.Request(TOKEN_URL, data=body), timeout=60) as r:
        return json.load(r)["access_token"]


def upload(path, title, description, tags):
    tok = access_token()
    body = json.dumps({
        "snippet": {"title": title[:95], "description": description,
                    "tags": tags[:15], "categoryId": "27"},   # 27 = Education
        "status": {"privacyStatus": os.environ.get("YT_PRIVACY", "public"),
                   # Not a setting. A legal declaration, and this channel is
                   # for two-year-olds.
                   "selfDeclaredMadeForKids": True},
    }).encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos"
        "?uploadType=resumable&part=snippet,status",
        data=body, headers={"Authorization": "Bearer " + tok,
                            "Content-Type": "application/json; charset=UTF-8",
                            "X-Upload-Content-Type": "video/mp4"})
    with urllib.request.urlopen(req, timeout=120) as r:
        loc = r.headers.get("Location")
    blob = open(path, "rb").read()
    put = urllib.request.Request(loc, data=blob, method="PUT",
                                 headers={"Content-Type": "video/mp4",
                                          "Content-Length": str(len(blob))})
    with urllib.request.urlopen(put, timeout=900) as r:
        return json.loads(r.read()).get("id")


def published_today(led):
    """How many went up since midnight UTC, from this machine's own ledger.

    The day's target is a number of videos, not a list of cron times. A newly
    added schedule is skipped by GitHub for a day or more every single time
    one is added to this repository - it happened to this workflow on its
    first day, 07:00 and 11:00 both missed - and the miss is silent, because
    the workflow simply does not start.
    """
    today = time.strftime("%Y-%m-%d", time.gmtime())
    return sum(1 for v in led.get("videos", [])
               if str(v.get("at", "")).startswith(today))


def one(topic, vi, led, dry):
    """Make one and put it up. Returns the video id, or None on a dry run."""
    v = VARIANTS[vi]
    print("making %s, variant %d (%s hosts, %s order, %d minutes)"
          % (topic, vi, v["host"], v["order"], v["minutes"]), flush=True)

    items = list(L.TOPICS[topic]["items"])
    if v["order"] == "reverse":
        items = items[::-1]
    elif v["order"] == "shuffle":
        random.Random(hash((topic, vi)) & 0xffff).shuffle(items)
    saved = L.TOPICS[topic]["items"]
    L.TOPICS[topic]["items"] = items
    try:
        out = os.path.join(HERE, "_out.mp4")
        L.build(topic, out, v["minutes"], engine="edge")
    finally:
        L.TOPICS[topic]["items"] = saved

    n = len([x for x in led.get("done", []) if x and x[0] == topic])
    title = "%s | LuluLand Baby" % TITLES[topic][n % len(TITLES[topic])]
    desc = DESC % {"title": title.split(" |")[0], "what": WHAT[topic]}

    if dry:
        print("DRY RUN - built only: %s" % out)
        print("  title: %s" % title)
        return None

    vid = upload(out, title, desc, TAGS)
    print("UPLOADED https://youtu.be/%s" % vid, flush=True)
    led.setdefault("done", []).append([topic, vi])
    led.setdefault("videos", []).append(
        {"id": vid, "topic": topic, "variant": vi, "title": title,
         "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    save_ledger(led)
    try:
        os.remove(out)
    except OSError:
        pass
    return vid


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--topic")
    ap.add_argument("--variant", type=int)
    ap.add_argument("--target", type=int, default=5,
                    help="how many this channel owes for the day")
    ap.add_argument("--cap", type=int, default=2,
                    help="most this one run will make up")
    a = ap.parse_args()

    (topic, vi), led = next_job()
    if a.topic:
        topic = a.topic
    if a.variant is not None:
        vi = a.variant % len(VARIANTS)
    done = published_today(led)
    owed = max(0, a.target - done)
    # The cap is what stops a day of missed slots putting five videos out in
    # one hour, which is the worst possible shape for a channel this new.
    take = min(owed, a.cap) if not (a.topic or a.variant is not None) else 1
    print("%d of %d published today; this run makes %d"
          % (done, a.target, take), flush=True)
    if take < 1:
        print("the day is full - nothing to do")
        return 0

    for k in range(take):
        if k:
            (topic, vi), led = next_job()
        one(topic, vi, led, a.dry)
        if a.dry:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
