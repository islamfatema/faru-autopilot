# -*- coding: utf-8 -*-
"""Make private the uploads that belong on a different channel.

Fatema sent a screenshot of Rise With Fate - a motivation channel - and asked
why it was full of "Claim YOUR breath", "Watch your energy return" and "It
searches constantly". They were not motivation. They were respiratory and
anatomy trivia, which is FaRu Fact's subject, published to Rise.

Measured before writing this: of Rise's 577 uploads, 18 have a world-fact
subject (Venus, nostrils, bones, Cleopatra) and 10 more run a subject FaRu Fact
or History already published. Eighteen Rise titles are near-identical to a FaRu
title; five to a History one; sixteen FaRu titles to a History one. Each copy
splits the reach of the other and teaches YouTube that the channels are
interchangeable - on the one channel whose whole premise is that it is not.

The gates in tools/grow.py stop any more being written. This hides the ones
already out. Private, never deleted: reversible, nothing destroyed.

    python tools/hide_off_niche.py --key us            # show the plan
    python tools/hide_off_niche.py --key us --apply    # do it

Needs youtube.force-ssl in YT_REFRESH_TOKEN_MANAGE, which only the runners
have.
"""
import argparse
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from hide_duplicates import access_token, from_channel, set_private  # noqa: E402
from grow import off_niche, other_channel_subjects, taken_elsewhere  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    token = access_token()
    live = from_channel(token)
    print("%s: %d public uploads" % (a.key, len(live)))
    others = other_channel_subjects(a.key)
    print("  %d subjects in use on the other channels" % len(others))

    ledger_path = os.path.join(ROOT, "analytics", "offniche_%s.json" % a.key)
    try:
        already = set(json.load(io.open(ledger_path, encoding="utf-8")))
    except Exception:
        already = set()

    hide = []
    for vid, m in sorted(live.items(), key=lambda kv: -kv[1]["views"]):
        if vid in already:
            continue
        t = m["title"]
        # off_niche also wants captions; the title alone is the subject, and a
        # published video's captions are not in this file. Pass a second-person
        # stand-in so only the world-fact half of the gate can fire.
        why = off_niche(a.key, {"title": t, "phrases": [t, "you"]})
        if why and why.startswith("off-niche"):
            reason = "wrong channel"
        elif taken_elsewhere(t, others):
            reason = "already on another channel"
        else:
            continue
        print("  hide  %5d views  %s  %-26s %s"
              % (m["views"], m["published"][:10], reason, t[:56]))
        hide.append(vid)

    if already:
        print("  %d already hidden by an earlier run" % len(already))
    lost = sum(live[v]["views"] for v in hide)
    print("\n%d videos to make private (%d views between them)" % (len(hide), lost))
    if not hide:
        return 0
    if not a.apply:
        print("(dry run - pass --apply to do it)")
        return 0

    done = failed = 0
    for vid in hide:
        try:
            got = set_private(vid, token)
            print("  %s -> %s" % (vid, got), flush=True)
            done += 1
        except Exception as e:
            print("  %s FAILED: %s" % (vid, str(e)[:160]), flush=True)
            failed += 1
        time.sleep(0.4)
    if done:
        io.open(ledger_path, "w", encoding="utf-8", newline="\n").write(
            json.dumps(sorted(already | set(hide)), indent=1))
    print("\nmade private: %d, failed: %d" % (done, failed))
    return 1 if failed and not done else 0


if __name__ == "__main__":
    raise SystemExit(main())
