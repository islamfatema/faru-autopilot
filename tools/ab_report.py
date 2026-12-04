# -*- coding: utf-8 -*-
"""Read the subscribe-placement test.

Every video records which half of the test it was in - the follow line one
caption before the end, or last as it has always been - and this reads those
assignments against what the channels measured.

It reports subscribers per thousand views, because that is what the test is
about, and views and retention beside it so a result that is really a
difference in reach is visible as one.

It says nothing until an arm has 15 videos and 1,500 views behind it. The
whole reason this experiment exists is that four explanations for History's
conversion spread were accepted on too little evidence and all four turned out
to be nothing; calling this one early would be the same mistake again.

    python tools/ab_report.py
"""
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANNELS = (("history", "History That Explains the World"),
            ("us", "Rise With Fate"),
            ("fun", "FaRu Fact"))
MIN_VIDEOS = 15
MIN_VIEWS = 1500
# The thing being counted is SUBSCRIBER EVENTS, and the gate was on views.
# At half a subscriber per thousand, 1,500 views is under one event - so the
# report declared "ASKING WINS" on three against three, and "ASKING COSTS"
# on two against five. Those are coin flips with a verdict printed on them,
# and acting on one is how a 3.9x prediction came back 0.9x once before.
#
# Ten events in each half is still thin, but it is the point where a 2x
# difference stops being noise. At these rates that is roughly 20,000 views
# an arm, which is months away - and saying so is the honest output.
MIN_SUBS_PER_ARM = 10


def arms(key):
    try:
        return json.load(io.open(os.path.join(ROOT, "analytics",
                                              "ab_subscribe_%s.json" % key),
                                 encoding="utf-8"))
    except Exception:
        return {}


def measured(key):
    try:
        return json.load(io.open(os.path.join(ROOT, "analytics",
                                              "videos_%s.json" % key),
                                 encoding="utf-8"))["videos"]
    except Exception:
        return {}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = ["# The subscribe test", "",
           "Half the videos end with a four-word ask - \"Follow to catch it.\" "
           "- and half end on the card that names the next video and nothing "
           "else. Which half is decided by the rotation index, so the arms "
           "stay the same size and cannot drift.", "",
           "The question changed on 2026-11-24. Placement was the old one and "
           "it is answered: History came back 0.57 against 0.59 per thousand "
           "and FaRu Fact 1.77 against 1.07 for asking last. What was never "
           "tested is whether asking at all does anything - and it matters, "
           "because 142,495 views across the three channels have produced 49 "
           "subscriber events, 0.34 per thousand against 2 to 10 on a channel "
           "that works. Videos assigned under the old test are left out of "
           "this one: their arms meant something else.", ""]
    for key, name in CHANNELS:
        assigned = arms(key)
        vids = measured(key)
        out += ["## %s" % name, ""]
        if not assigned:
            out += ["    Nothing assigned yet - the test starts with the next "
                    "video this channel publishes.", ""]
            continue
        buckets = {"ask": [0, 0, 0, 0], "quiet": [0, 0, 0, 0]}  # n, views, subs, pct
        for vid, row in assigned.items():
            # "early"/"end" were the placement test's arms; counting them here
            # would mix two different questions in one number.
            if row.get("arm") not in ("ask", "quiet"):
                continue
            v = vids.get(vid)
            if not v:
                continue
            snaps = v.get("snapshots") or []
            if not snaps:
                continue
            s = snaps[-1]
            b = buckets.get(row.get("arm"))
            if b is None:
                continue
            b[0] += 1
            b[1] += s.get("views") or 0
            b[2] += s.get("subs_gained") or 0
            b[3] += s.get("avg_pct") or 0
        for arm, label in (("ask", "ends with the four-word ask"),
                           ("quiet", "no ask, next-video card only")):
            n, views, subs, pct = buckets[arm]
            if not n:
                out.append("    %-28s nothing measured yet" % label)
                continue
            out.append("    %-28s n=%3d  %6d views  %2d subs  %5.2f per 1k  "
                       "%4.0f%% watched"
                       % (label, n, views, subs,
                          1000.0 * subs / max(1, views), pct / n))
        a, b = buckets["ask"], buckets["quiet"]
        ready = (min(a[0], b[0]) >= MIN_VIDEOS
                 and min(a[1], b[1]) >= MIN_VIEWS
                 and min(a[2], b[2]) >= MIN_SUBS_PER_ARM)
        out.append("")
        if not ready:
            out.append("    Too early to read. Needs %d videos, %d views and "
                       "%d subscribers in each half; has %d/%d videos, "
                       "%d/%d views and %d/%d subscribers."
                       % (MIN_VIDEOS, MIN_VIEWS, MIN_SUBS_PER_ARM,
                          a[0], b[0], a[1], b[1], a[2], b[2]))
            if min(a[2], b[2]) < MIN_SUBS_PER_ARM:
                out.append("    The subscribers are what is short. At this "
                           "channel's rate that is about %s more views an arm."
                           % "{:,}".format(int(
                               (MIN_SUBS_PER_ARM - min(a[2], b[2]))
                               / max(0.0001, (a[2] + b[2])
                                     / max(1.0, a[1] + b[1])))))
        else:
            ra = 1000.0 * a[2] / max(1, a[1])
            rb = 1000.0 * b[2] / max(1, b[1])
            if rb and ra > rb * 1.25:
                out.append("    ASKING WINS - %.2f against %.2f subscribers "
                           "per thousand. Put the ask on every video here."
                           % (ra, rb))
            elif ra and rb > ra * 1.25:
                out.append("    ASKING COSTS - %.2f against %.2f. The seconds "
                           "it spends are worth more as content; drop it."
                           % (rb, ra))
            else:
                out.append("    NO DIFFERENCE - %.2f against %.2f. Asking is "
                           "not the constraint either. Both halves of the ask "
                           "question are now answered, and what is left is "
                           "what the channel offers someone who subscribes."
                           % (ra, rb))
        out.append("")

    text = "\n".join(out) + "\n"
    io.open(os.path.join(ROOT, "analytics", "ab_subscribe.md"), "w",
            encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
