# -*- coding: utf-8 -*-
"""Go back over what is already on the channel and fix it.

    python babytoons/retrofit.py --check
    python babytoons/retrofit.py --apply

Twelve videos went up before the thumbnail and the playlists existed, so
every one of them is sitting there with whatever frame YouTube grabbed - and
on these videos that frame is the wobbling question-mark box. Twelve
near-identical yellow boxes is what a parent sees when they open the channel.

A title and a thumbnail are the two things about a published video that can
still be changed, so they get changed:

    a drawn thumbnail, matched to what the video actually teaches
    the right playlist, so the channel plays as a session
    a title written the way a parent searches, not the way a file is named

Thumbnails need a phone-verified channel. Without that this says so once and
does the rest, because the playlists and the titles are worth having either
way.
"""
import argparse
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import learn as L  # noqa: E402
import post as P  # noqa: E402
import thumb as TH  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"

# What a parent types. "Learn Colours for Babies" is what a file is called;
# "Learn Colors for Babies and Toddlers - Red Blue Yellow Green" is what
# somebody searches, and it still reads as a title rather than a keyword pile.
BETTER = {
    "colours": ["Learn Colors for Babies and Toddlers | Red Blue Yellow Green",
                "Colors for Toddlers to Learn | Baby Learning Video",
                "Learn Colors with Fun Shapes | Baby Sensory Learning",
                "Color Learning for Babies | Toddler Learning Video"],
    "numbers": ["Learn to Count 1 to 5 for Toddlers | Baby Counting Video",
                "Counting for Babies | Learn Numbers 1 2 3",
                "Numbers for Toddlers to Learn | Count With Me",
                "Learn Numbers for Babies | Fun Counting Video"],
    "animals": ["Animal Sounds for Babies and Toddlers | What Does the Cow Say",
                "Learn Animal Sounds | Baby Learning Video",
                "Farm Animal Sounds for Toddlers | Moo Baa Quack",
                "What Does the Animal Say? | Animal Sounds for Kids"],
    "shapes": ["Learn Shapes for Babies and Toddlers | Circle Square Star",
               "Shapes for Toddlers to Learn | Baby Learning Video",
               "Learn Shapes with Fun Faces | Toddler Learning",
               "Shape Learning for Babies | Fun Shapes Video"],
}


def get(url, tok):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def put(url, tok, body):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="PUT",
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="look only; the default anyway")
    a = ap.parse_args()

    led = P.ledger()
    vids = [v for v in led.get("videos", []) if v.get("kind") != "short"]
    if not vids:
        print("nothing published yet")
        return 0
    # Only needed to write. --check runs anywhere, including on
    # Fatema's machine, where the token deliberately does not live.
    tok = P.access_token() if a.apply else None

    counts = {}
    verified = True
    for v in vids:
        topic, vid = v.get("topic"), v.get("id")
        if not topic or not vid:
            continue
        n = counts.get(topic, 0)
        counts[topic] = n + 1
        titles = BETTER.get(topic) or [v.get("title", "")]
        new_title = titles[n % len(titles)]
        print("%s  %-8s" % (vid, topic))
        print("    title -> %s" % new_title)
        if not a.apply:
            continue

        # the title: snippet.update replaces the whole snippet, so read it
        # back first or the description and the tags are wiped
        try:
            cur = get(API + "/videos?part=snippet&id=" + vid, tok)
            if not cur.get("items"):
                print("    gone from the channel, skipped")
                continue
            sn = cur["items"][0]["snippet"]
            sn["title"] = new_title[:95]
            put(API + "/videos?part=snippet", tok, {"id": vid, "snippet": sn})
            print("    title set")
        except Exception as e:
            print("    title failed: %s" % str(e)[:120])

        if verified:
            try:
                items = L.TOPICS[topic]["items"]
                it = items[0]
                tp = os.path.join(HERE, "_rt.jpg")
                TH.draw(topic, it[0], tp, shape_i=it[2], colour=it[1])
                if not P.set_thumbnail(vid, tp, tok):
                    verified = False
                os.remove(tp)
            except Exception as e:
                print("    thumbnail failed: %s" % str(e)[:120])

        if vid not in led.setdefault("in_playlist", []):
            if P.add_to_playlist(vid, topic, led, tok):
                led["in_playlist"].append(vid)
                P.save_ledger(led)
        else:
            print("    already in the %s playlist" % topic)
        time.sleep(1.0)

    if not a.apply:
        print("\n--check only. Run with --apply to change them.")
    elif not verified:
        print("\nThumbnails were refused: the channel is not phone verified. "
              "youtube.com/verify, once, then run this again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
