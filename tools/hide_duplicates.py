# -*- coding: utf-8 -*-
"""Hide the duplicate uploads, keeping the best copy of each.

Between 4 and 11 October History published the same documentary twenty-four
times: the ledger commit that stops the picker repeating never reached the
repository, and the workflow was quiet about the failure (see the --autostash
fix in autopost_doc*.yml). The bug is closed; the twenty-four videos are not.

Twenty-four copies of one thirteen-minute film is the exact shape YouTube's
duplicate-content rules are written for, on the only channel of the three that
is growing, and monetisation review is the whole point of this project.

So: for every title that appears more than once, the copy with the most views
stays public and the rest go private. Private, not deleted - it is reversible,
and nothing is destroyed. Their contribution to public watch time is about five
hours of History's two hundred and fifty-seven.

    python tools/hide_duplicates.py --key history            # show the plan
    python tools/hide_duplicates.py --key history --apply    # do it

Needs a refresh token carrying youtube.force-ssl in YT_REFRESH_TOKEN_MANAGE,
which only the runners have.
"""
import argparse
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://www.googleapis.com/youtube/v3"


def _open(req, timeout=60):
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:400]
        except Exception:
            pass
        raise RuntimeError("HTTP %s on %s -> %s" % (e.code, req.full_url, body))


def access_token():
    refresh = (os.environ.get("YT_REFRESH_TOKEN_MANAGE") or "").strip()
    if not refresh:
        raise SystemExit("YT_REFRESH_TOKEN_MANAGE is not set - this needs a "
                         "token carrying youtube.force-ssl")
    req = urllib.request.Request("https://faru-pwa.vercel.app/api/yt-token",
                                 data=json.dumps({"refresh_token": refresh}).encode(),
                                 headers={"Content-Type": "application/json"})
    with _open(req) as r:
        j = json.loads(r.read())
    if not j.get("access_token"):
        raise RuntimeError("no access_token in response")
    return j["access_token"]


def norm(t):
    t = re.sub(r"#\w+", " ", t or "").lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", t).split())


def from_channel(token):
    """Every public upload, read from the channel itself.

    The analytics file only exists for the three channels the collector
    knows about, so a newer channel could not be deduplicated at all - and
    LuluLand Baby, four days old, had forty-two duplicate uploads sitting
    public because of it. Reading the channel works for any channel,
    including one added tomorrow.
    """
    def get(path):
        req = urllib.request.Request(
            "%s/%s" % (API, path), headers={"Authorization": "Bearer " + token})
        with _open(req) as r:
            return json.loads(r.read())
    ch = get("channels?part=contentDetails&mine=true")
    up = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while True:
        u = "playlistItems?part=contentDetails&maxResults=50&playlistId=" + up
        if page:
            u += "&pageToken=" + page
        j = get(u)
        ids += [i["contentDetails"]["videoId"] for i in j.get("items", [])]
        page = j.get("nextPageToken")
        if not page:
            break
    out = {}
    for i in range(0, len(ids), 50):
        j = get("videos?part=snippet,statistics,status&id=" + ",".join(ids[i:i + 50]))
        for v in j.get("items", []):
            if v.get("status", {}).get("privacyStatus") != "public":
                continue
            out[v["id"]] = {
                "title": v["snippet"]["title"],
                "published": v["snippet"]["publishedAt"],
                "views": int(v.get("statistics", {}).get("viewCount") or 0)}
    return out


def groups(key, token=None):
    """{normalised title: [(views, video_id, title, published)]} for every
    title this channel uploaded more than once, newest copy last."""
    p = os.path.join(ROOT, "analytics", "videos_%s.json" % key)
    if os.path.exists(p):
        vids = json.load(io.open(p, encoding="utf-8"))["videos"]
        rows = [((v.get("snapshots") or [{}])[-1].get("views") or 0, vid,
                 v["title"], v["published"][:10]) for vid, v in vids.items()]
    else:
        if not token:
            raise SystemExit("no analytics file for %r and no token to read "
                             "the channel with" % key)
        print("no analytics file for %r - reading the channel instead" % key,
              flush=True)
        rows = [(v["views"], vid, v["title"], v["published"][:10])
                for vid, v in from_channel(token).items()]
    by = {}
    for views, vid, title, pub in rows:
        by.setdefault(norm(title), []).append((views, vid, title, pub))
    return {k: sorted(g, reverse=True) for k, g in by.items() if len(g) > 1}


def set_private(vid, token):
    req = urllib.request.Request(
        "%s/videos?part=status" % API,
        data=json.dumps({"id": vid, "status": {"privacyStatus": "private"}}).encode(),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json"},
        method="PUT")
    with _open(req) as r:
        return json.loads(r.read()).get("status", {}).get("privacyStatus")


def set_public(vid, token):
    req = urllib.request.Request(
        "%s/videos?part=status" % API,
        data=json.dumps({"id": vid, "status": {"privacyStatus": "public"}}).encode(),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json"},
        method="PUT")
    with _open(req) as r:
        return json.loads(r.read()).get("status", {}).get("privacyStatus")


def restore(key, apply_it):
    """Put back everything an earlier run of this tool made private.

    On LuluLand this tool hid 48 videos carrying 935 views - 47% of the
    channel's entire lifetime traffic, including its 245, 213, 138, 112, 109
    and 85 view uploads. It groups by identical title and keeps only the
    best-performing copy, which is correct where a repeated fact is waste and
    wrong on a channel for babies, where the same series every day IS the
    format and a toddler rewatching is the point. The answer there is to vary
    the titles, not to delete the videos.
    """
    ledger_path = os.path.join(ROOT, "analytics", "hidden_%s.json" % key)
    try:
        ids = sorted(set(json.load(io.open(ledger_path, encoding="utf-8"))))
    except Exception:
        print("no ledger at %s - nothing was hidden by this tool" % ledger_path)
        return 0
    print("%d videos to put back public" % len(ids))
    if not apply_it:
        print("(dry run - pass --apply to do it)")
        return 0
    token = access_token()
    done, failed, back = 0, 0, []
    for vid in ids:
        try:
            got = set_public(vid, token)
            print("  %s -> %s" % (vid, got), flush=True)
            done += 1
            back.append(vid)
        except Exception as e:
            print("  %s FAILED: %s" % (vid, str(e)[:160]), flush=True)
            failed += 1
        time.sleep(0.4)
    # Only drop what actually went back. A ledger that claims more than it did
    # is how the off-niche sweep skipped videos it had never hidden.
    left = sorted(set(ids) - set(back))
    io.open(ledger_path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(left, indent=1))
    print("\nput back: %d, failed: %d, still hidden: %d" % (done, failed, len(left)))
    return 1 if failed and not done else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--restore", action="store_true",
                    help="put back everything this tool made private on --key")
    a = ap.parse_args()

    if a.restore:
        return restore(a.key, a.apply)

    # The token is needed before the grouping now: a channel with no
    # analytics file is read from YouTube directly.
    token = access_token()
    dup = groups(a.key, token)
    if not dup:
        print("%s: no duplicate titles" % a.key)
        return 0
    # What a previous run already hid. The analytics file does not record
    # privacy, so without this every run would re-send a PUT for all of them at
    # 50 quota units each, out of the pool the uploads share.
    ledger_path = os.path.join(ROOT, "analytics", "hidden_%s.json" % a.key)
    try:
        already = set(json.load(io.open(ledger_path, encoding="utf-8")))
    except Exception:
        already = set()
    hide = []
    for k, g in sorted(dup.items()):
        keep = g[0]
        rest = [r for r in g[1:] if r[1] not in already]
        if not rest:
            continue
        print("\n%r - %d copies" % (keep[2][:58], len(g)))
        print("    keep    %s  %5d views  %s" % (keep[1], keep[0], keep[3]))
        for views, vid, title, pub in rest:
            print("    hide    %s  %5d views  %s" % (vid, views, pub))
            hide.append(vid)
    if already:
        print("\n%d already hidden by an earlier run" % len(already))
    print("%d videos to make private" % len(hide))
    if not hide:
        return 0
    if not a.apply:
        print("(dry run - pass --apply to do it)")
        return 0

    token = access_token()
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
    sys.exit(main())
