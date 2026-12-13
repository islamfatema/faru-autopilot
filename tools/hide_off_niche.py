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

from hide_duplicates import (API, _open, access_token, from_channel,  # noqa: E402
                             set_private)
from grow import off_niche, other_channel_subjects, taken_elsewhere  # noqa: E402

import json as _json
import urllib.request as _url


def by_ids(ids, token):
    """Title, date and privacy for videos this tool hid - from_channel only
    lists public ones, so a hidden video is invisible to it."""
    out = {}
    for i in range(0, len(ids), 50):
        req = _url.Request(
            "%s/videos?part=snippet,status&id=%s" % (API, ",".join(ids[i:i + 50])),
            headers={"Authorization": "Bearer " + token})
        with _open(req) as r:
            for v in _json.loads(r.read()).get("items", []):
                out[v["id"]] = {"title": v["snippet"]["title"],
                                "published": v["snippet"]["publishedAt"],
                                "privacy": v.get("status", {}).get("privacyStatus")}
    return out


def set_public(vid, token):
    req = _url.Request(
        "%s/videos?part=status" % API,
        data=_json.dumps({"id": vid,
                          "status": {"privacyStatus": "public"}}).encode(),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json"},
        method="PUT")
    with _open(req) as r:
        return _json.loads(r.read()).get("status", {}).get("privacyStatus")


def should_hide(key, title, published, others):
    """None to keep it, otherwise why it goes private."""
    why = off_niche(key, {"title": title, "phrases": [title, "you"]})
    if why and why.startswith("off-niche"):
        return "wrong channel"
    if taken_elsewhere(title, others, before=published[:10]):
        return "another channel had it first"
    return None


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

    # Put back anything this tool hid that the rule no longer condemns. Its
    # first run had no date test and made five of History's best videos
    # private - including its 1,022-view mammoth Short - because FaRu copied
    # those subjects three months later. A tool that changes its mind has to
    # undo its own past decisions, not leave them standing.
    restored = []
    if already:
        was = by_ids(sorted(already), token)
        for vid, m in was.items():
            if should_hide(a.key, m["title"], m["published"], others):
                # The ledger says this one is hidden. If it is not, the ledger
                # is lying: the first run wrote all 35 ids while 28 of the PUTs
                # were failing on quota, so 19 FaRu videos that should be
                # private were being skipped every run as already done.
                if m["privacy"] == "public":
                    print("  ledger was wrong, still public: %s" % m["title"][:52])
                    already.discard(vid)
                continue
            print("  PUT BACK  %s  %s" % (m["published"][:10], m["title"][:60]))
            if a.apply and m["privacy"] != "public":
                try:
                    print("    -> %s" % set_public(vid, token), flush=True)
                except Exception as e:
                    print("    FAILED: %s" % str(e)[:140], flush=True)
                    continue
                time.sleep(0.4)
            restored.append(vid)
        if restored:
            already -= set(restored)

    hide = []
    for vid, m in sorted(live.items(), key=lambda kv: -kv[1]["views"]):
        if vid in already:
            continue
        t = m["title"]
        # off_niche also wants captions; the title alone is the subject, and a
        # published video's captions are not in this file. Pass a second-person
        # stand-in so only the world-fact half of the gate can fire.
        reason = should_hide(a.key, t, m["published"], others)
        if not reason:
            continue
        print("  hide  %5d views  %s  %-26s %s"
              % (m["views"], m["published"][:10], reason, t[:56]))
        hide.append(vid)

    if already:
        print("  %d already hidden by an earlier run" % len(already))
    lost = sum(live[v]["views"] for v in hide)
    print("\n%d videos to make private (%d views between them)" % (len(hide), lost))
    if not hide and not restored:
        return 0
    if not a.apply:
        print("(dry run - pass --apply to do it)")
        return 0

    done = failed = 0
    hidden_now = []
    for vid in hide:
        try:
            got = set_private(vid, token)
            print("  %s -> %s" % (vid, got), flush=True)
            hidden_now.append(vid)
            done += 1
        except Exception as e:
            print("  %s FAILED: %s" % (vid, str(e)[:160]), flush=True)
            failed += 1
        time.sleep(0.4)
    # Only what actually went private. The first run recorded all eleven ids
    # while six of the PUTs were failing on quota, which would have made the
    # next run skip six videos it had never touched.
    if hidden_now or restored:
        io.open(ledger_path, "w", encoding="utf-8", newline="\n").write(
            json.dumps(sorted(already | set(hidden_now)), indent=1))
    print("\nmade private: %d, failed: %d, put back: %d"
          % (done, failed, len(restored)))
    return 1 if failed and not done else 0


if __name__ == "__main__":
    raise SystemExit(main())
