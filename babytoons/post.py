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
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import learn as L
import alphabet as ABC  # noqa: E402
import thumb as TH  # noqa: E402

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
    # No cow and no farm: this lesson is a cat, a duck, a fish and a zebra.
    # Two of these titles promised an animal that is not in the video.
    "animals": ["Animal Sounds for Babies", "What Does the Duck Say?",
                "Learn Animal Sounds", "Cat Duck Fish and Zebra for Kids"],
    "shapes": ["Learn Shapes for Babies", "Shapes for Toddlers",
               "Baby Learns Shapes", "Fun Shapes for Kids"],
    # Added 2026-12-21 with the lessons that use the real drawings rather
    # than five abstract forms. Four titles each, one per variant, so no two
    # uploads of the same lesson sit on the channel page under one name.
    "fruit": ["Learn Fruit for Babies", "Fruit Names for Toddlers",
              "Baby Learns Fruit", "First Fruits for Kids"],
    "sky": ["What's in the Sky? for Babies", "Sun Moon and Rainbow for Toddlers",
            "Baby Looks at the Sky", "Sky Words for Kids"],
    "food": ["Yummy Food for Babies", "First Food Words for Toddlers",
             "Baby Learns Food", "Food Names for Kids"],
    "things": ["First Words for Babies", "Everyday Things for Toddlers",
               "Baby Learns First Words", "Things We Know for Kids"],
    "garden": ["In the Garden for Babies", "Garden Words for Toddlers",
               "Baby Learns the Garden", "Nature Words for Kids"],
    # Added 2026-12-21 with twelve new drawings.
    "vehicles": ["Things That Go for Babies", "Car Bus Train and Boat",
                 "Baby Learns Vehicles", "Transport Words for Toddlers"],
    "flying": ["Little Flyers for Babies", "Bird Butterfly Bee and Ladybug",
               "Baby Learns Bugs and Birds", "Flying Friends for Toddlers"],
    "weather": ["What Is the Weather? for Babies", "Cloud Rain Snow and Star",
                "Baby Learns the Weather", "Weather Words for Toddlers"],
}

# The alphabet, as lessons long enough to count. A single letter is about
# seventeen seconds, which YouTube serves as a Short and which counts nothing
# toward the 4,000 hours; thirteen letters is about three and three quarter
# minutes, and every minute of that counts. These are what fixed the
# duplicate problem: four topics times four variants was sixteen lessons for
# a machine that publishes five a day, so the bank emptied in three days.
ABC_GROUPS = {
    "abc_am": list("ABCDEFGHIJKLM"),
    "abc_nz": list("NOPQRSTUVWXYZ"),
    "abc_all": list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
}

TITLES.update({
    "abc_am": ["Learn ABC A to M", "ABC for Babies A to M",
               "Alphabet A to M with Lulu", "Baby Learns A to M"],
    "abc_nz": ["Learn ABC N to Z", "ABC for Babies N to Z",
               "Alphabet N to Z with Lulu", "Baby Learns N to Z"],
    "abc_all": ["ABC for Babies A to Z", "Learn the Whole Alphabet",
                "A to Z with Lulu", "Full Alphabet for Toddlers"],
})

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
    "colours": "In this one: red, yellow, blue, green, pink, orange, purple and white - each one on a real thing a baby already knows.",
    "numbers": "In this one: counting from one to six - balls, ducks, apples, stars, fish and bees, the right number on screen every time.",
    "animals": "In this one: the cat, the duck, the fish and the zebra - and the sound each one makes.",
    "shapes": "In this one: circle, square, star, heart and flower.",
    "fruit": "In this one: apple, orange, grapes and watermelon.",
    "sky": "In this one: the sun, the moon, a rainbow and a kite.",
    "food": "In this one: pizza, ice cream, an egg and a jar of honey.",
    "things": "In this one: a ball, a van, a yoyo and a crown.",
    "garden": "In this one: a tree, a leaf, a nest and an umbrella.",
    "vehicles": "In this one: a car, a bus, a train and a boat - with the sound each one makes.",
    "flying": "In this one: a bird, a butterfly, a bee and a ladybug.",
    "weather": "In this one: a cloud, the rain, the snow and a star.",
}

WHAT.update({
    "abc_am": "In this one: A for Apple through M for Moon - the letter, the "
              "word, the spelling, and something funny worth knowing.",
    "abc_nz": "In this one: N for Nest through Z for Zebra - the letter, the "
              "word, the spelling, and something funny worth knowing.",
    "abc_all": "In this one: the whole alphabet, A to Z - each letter, the "
               "word it starts, how it is spelled, and a line worth keeping.",
})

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


def done_from_channel(tok):
    """Which (topic, variant) pairs are already on the channel, read from
    the channel itself.

    The ledger is a JSON file committed back by the posting job, and of the
    first fifty runs only twenty-six managed to push it - the rest lost the
    race against the other channels' commits. A run that starts from a stale
    ledger thinks nothing has been made, so it makes the FIRST combo again:
    twenty-one copies of the same animals video, and twenty Shorts all
    called "What does it say?".

    So the ledger stops being the source of truth. Every video carries its
    combo in the last line of its description - [lululand:animals:0] - and
    this reads them back. A git push that fails now costs nothing.
    """
    out = set()
    try:
        ch = json.loads(_api("channels?part=contentDetails&mine=true", tok))
        up = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, page = [], None
        while True:
            u = "playlistItems?part=contentDetails&maxResults=50&playlistId=" + up
            if page:
                u += "&pageToken=" + page
            j = json.loads(_api(u, tok))
            ids += [i["contentDetails"]["videoId"] for i in j.get("items", [])]
            page = j.get("nextPageToken")
            if not page:
                break
        for i in range(0, len(ids), 50):
            j = json.loads(_api("videos?part=snippet&id=" + ",".join(ids[i:i + 50]), tok))
            for v in j.get("items", []):
                m = re.search(r"\[lululand:([a-z]+):(\d+)\]",
                              v["snippet"].get("description") or "")
                if m:
                    out.add((m.group(1), int(m.group(2))))
    except Exception as e:
        print("could not read the channel (%s) - falling back to the ledger"
              % str(e)[:90], flush=True)
        return None
    return out


def _api(path, tok):
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/" + path,
        headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read().decode("utf-8")


def next_job():
    """The next (topic, variant) nobody has published yet.

    Ordered VARIANT-first, so the four subjects take turns: colours,
    counting, animals, shapes, then colours again with a new host. Sorting
    by topic instead put four animal videos next to each other on the
    channel page and then four colour ones, which reads as a machine
    stuck in a loop rather than a channel with range.
    """
    d = ledger()
    done = set(tuple(x) for x in d.get("done", []))
    # The channel is authoritative; the ledger only fills in when it cannot
    # be read. The other way round is what produced twenty-one copies.
    try:
        live = done_from_channel(access_token())
    except Exception:
        live = None
    if live is not None:
        done |= live
        print("on the channel already: %d combos" % len(live), flush=True)
    topics = sorted(L.TOPICS) + sorted(ABC_GROUPS)
    combos = [(t, vi) for vi in range(len(VARIANTS)) for t in topics]
    for c in combos:
        if c not in done:
            return c, d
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


# One title per ITEM, not one per topic. Twenty Shorts went up all called
# "What does it say? #shorts" - identical titles on a channel page read as
# a broken upload loop, and nothing in them says what the video is about.
SHORT_TITLES = {
    "colours": "What colour is %s? | Learn Colors for Babies #shorts",
    "numbers": "Can you count to %s? | Counting for Toddlers #shorts",
    "animals": "What sound does the %s make? | Animal Sounds #shorts",
    "shapes": "What shape is a %s? | Learn Shapes for Babies #shorts",
}


def short_title(topic, item):
    """The title names the thing in the video."""
    word = (item[0] if item else "").title()
    tmpl = SHORT_TITLES.get(topic)
    if not tmpl or not word:
        return "Learn with LuluLand Baby #shorts"
    return (tmpl % word)[:95]


def one_short(topic, which, led, dry):
    """A vertical Short, which is where a two-day-old channel is
    actually seen. The long lessons are what the channel is for;
    these are how anybody finds out it exists."""
    print("short: %s item %d" % (topic, which), flush=True)
    out = os.path.join(HERE, "_short.mp4")
    path, item = L.build_short(topic, out, engine="edge", which=which)
    title = short_title(topic, item)
    desc = ("%s\n\n"
            "Full lesson on the channel - colours, counting, shapes and "
            "animal sounds for babies and toddlers.\n\n"
            "Subscribe: https://www.youtube.com/@LuluLandBaby-af"
            "?sub_confirmation=1\n\n"
            "#shorts #baby #toddler #learning\n" % item[3])
    if dry:
        print("DRY RUN - built only: %s" % path)
        return None
    vid = upload(path, title, desc, TAGS)
    print("UPLOADED SHORT https://youtu.be/%s" % vid, flush=True)
    led.setdefault("videos", []).append(
        {"id": vid, "topic": topic, "kind": "short", "which": which,
         "title": title,
         "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    led["short_n"] = led.get("short_n", 0) + 1
    save_ledger(led)
    try:
        os.remove(path)
    except OSError:
        pass
    return vid


def one(topic, vi, led, dry):
    """Make one and put it up. Returns the video id, or None on a dry run."""
    v = VARIANTS[vi]
    print("making %s, variant %d (%s hosts, %s order, %d minutes)"
          % (topic, vi, v["host"], v["order"], v["minutes"]), flush=True)

    if topic in ABC_GROUPS:
        out = os.path.join(HERE, "_out.mp4")
        order = list(ABC_GROUPS[topic])
        if v["order"] == "reverse":
            order = order[::-1]
        elif v["order"] == "shuffle":
            random.Random(hash((topic, vi)) & 0xffff).shuffle(order)
        ABC.build(order, out, engine="edge")
        return _publish(out, topic, vi, led, dry)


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

    return _publish(out, topic, vi, led, dry, items)


def _publish(out, topic, vi, led, dry, items=None):
    """Title it, put it up, give it a thumbnail, file it. Shared by the
    four original topics and by the alphabet lessons, so a change to how a
    video is published cannot apply to one and not the other."""
    n = len([x for x in led.get("done", []) if x and x[0] == topic])
    title = "%s | LuluLand Baby" % TITLES[topic][n % len(TITLES[topic])]
    desc = (DESC % {"title": title.split(" |")[0], "what": WHAT[topic]}
            + "\n[lululand:%s:%d]\n" % (topic, vi))

    if dry:
        print("DRY RUN - built only: %s" % out)
        print("  title: %s" % title)
        return None

    vid = upload(out, title, desc, TAGS)
    print("UPLOADED https://youtu.be/%s" % vid, flush=True)

    # The thumbnail is most of the click on a channel browsed by parents.
    # Left to itself YouTube grabs a frame, and on these videos the frame it
    # grabs is the wobbling question-mark box, which says nothing about what
    # the video teaches and looks identical for every topic.
    try:
        if items:
            first = items[0]
            tp = os.path.join(HERE, "_thumb.jpg")
            TH.draw(topic, first[0], tp, shape_i=first[2], colour=first[1])
            set_thumbnail(vid, tp)
            os.remove(tp)
    except Exception as e:
        print("  thumbnail step failed: %s" % str(e)[:140], flush=True)
    add_to_playlist(vid, topic, led)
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


PLAYLIST_TITLES = {
    "colours": "Learn Colours - LuluLand Baby",
    "numbers": "Learn to Count - LuluLand Baby",
    "animals": "Animal Sounds - LuluLand Baby",
    "shapes": "Learn Shapes - LuluLand Baby",
}


def playlist_for(topic, tok, led):
    """The topic's playlist, made once and remembered.

    A playlist is what turns one video into a session: when it ends, the
    next one in the list plays by itself. On a channel whose audience is a
    parent who has put a phone down, that is the difference between four
    minutes watched and forty.
    """
    pls = led.setdefault("playlists", {})
    if topic in pls:
        return pls[topic]
    body = json.dumps({
        "snippet": {"title": PLAYLIST_TITLES.get(topic, topic.title()),
                    "description": "Every %s lesson from LuluLand Baby, in "
                                   "order. Made for babies and toddlers."
                                   % topic},
        "status": {"privacyStatus": "public"},
    }).encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/playlists?part=snippet,status",
        data=body, headers={"Authorization": "Bearer " + tok,
                            "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=90) as r:
        pid = json.load(r)["id"]
    pls[topic] = pid
    save_ledger(led)
    print("  made the %s playlist" % topic, flush=True)
    return pid


def add_to_playlist(vid, topic, led, tok=None):
    """Put the video in its topic's playlist.

    A playlist created a second ago is not ready to take items yet - YouTube
    answers 409 Conflict, and three of the first twelve were lost that way.
    It is a wait, not a failure, so it waits.
    """
    try:
        tok = tok or access_token()
        pid = playlist_for(topic, tok, led)
    except Exception as e:
        print("  playlist step failed: %s" % str(e)[:140], flush=True)
        return False
    body = json.dumps({"snippet": {
        "playlistId": pid,
        "resourceId": {"kind": "youtube#video", "videoId": vid}}}).encode()
    for wait in (0, 4, 10, 20):
        if wait:
            time.sleep(wait)
        try:
            req = urllib.request.Request(
                "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet",
                data=body, headers={"Authorization": "Bearer " + tok,
                                    "Content-Type": "application/json; charset=UTF-8"})
            with urllib.request.urlopen(req, timeout=90) as r:
                r.read()
            print("  added to the %s playlist" % topic, flush=True)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 409:
                print("  playlist not ready yet, waiting", flush=True)
                continue
            print("  playlist step failed: %s %s"
                  % (e.code, e.read().decode("utf-8", "replace")[:120]), flush=True)
            return False
        except Exception as e:
            print("  playlist step failed: %s" % str(e)[:140], flush=True)
            return False
    print("  playlist still not ready after four tries", flush=True)
    return False


def set_thumbnail(vid, path, tok=None):
    """Attach the drawn thumbnail.

    Needs a phone-verified channel; without one YouTube answers 403 and says
    so. That is not a bug to work around, it is a two-minute thing Fatema
    does once at youtube.com/verify, so the failure is reported plainly and
    the upload is not treated as broken.
    """
    tok = tok or access_token()
    blob = open(path, "rb").read()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
        "?videoId=" + vid + "&uploadType=media",
        data=blob, method="POST",
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": "image/jpeg",
                 "Content-Length": str(len(blob))})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            r.read()
        print("  thumbnail set", flush=True)
        return True
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")[:200]
        if e.code == 403:
            print("  THUMBNAIL REFUSED (403). This channel is not phone "
                  "verified - youtube.com/verify, two minutes, once. Until "
                  "then YouTube picks a frame, and on these videos that frame "
                  "is the question-mark box.", flush=True)
        else:
            print("  thumbnail failed: %s %s" % (e.code, msg), flush=True)
        return False


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--topic")
    ap.add_argument("--variant", type=int)
    ap.add_argument("--target", type=int, default=5,
                    help="how many this channel owes for the day")
    # Shorts are off by default now; --shorts turns them back on. Measured
    # 2026-12-21 over the whole channel: 34 Shorts took 167 views between them,
    # best 27, while 48 lessons took 3,466, best 588. See one_short().
    ap.add_argument("--no-shorts", action="store_true",
                    default=True, help=argparse.SUPPRESS)
    ap.add_argument("--shorts", dest="no_shorts", action="store_false",
                    help="also post a Short after each lesson (measured worse)")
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
        # The Short was meant to be the door and the lesson the room: a new
        # channel's long video gets no impressions, a Short is handed a seed
        # audience because that costs YouTube nothing.
        #
        # Measured 2026-12-21, the whole channel, and the theory is wrong here:
        #
        #     Shorts  (<60s)   n=34   167 views in total, best  27
        #     lessons (>180s)  n=48  3,466 views in total, best 588
        #
        # The door brings 21 times fewer people than the room. The Shorts also
        # took half the upload slots, repeated one title eight times on the
        # channel page, and contributed 0.4 estimated watch hours against 182 -
        # and watch hours are the only thing this channel is for. Off by
        # default; --shorts brings them back if that ever changes.
        if not a.no_shorts:
            try:
                one_short(topic, led.get("short_n", 0), led, a.dry)
            except Exception as e:
                print("  short failed: %s" % str(e)[:160], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
