"""Turn half of Rise's queued titles into questions, and leave half alone.

Measured 2026-12-21, inside each month separately so a time trend cannot be
read as a lever:

    Rise With Fate, question titles against statement titles
        November  x2.3        December  x1.8        ahead in 2 of 2 months

Only 51 of 620 published Rise videos ask a question, and 135 of 1,546 queued
ones do. There is a lot of room.

**Half, not all, and the half is the whole point.** FaRu Fact is the warning:
445 of its 653 videos are questions, and there the effect is GONE - x1.0,
x1.0, x0.6, x0.7, ahead in 0 of 4 months. A question title is a scarce shape
that stands out in a feed of statements; when it becomes the house style it
stops being either. So this converts every other script and leaves the rest
as a running control, and the growth loop can keep reading the difference.

Named queue_questions.py, not retitle.py. tools/retitle.py already exists and
does the opposite job - it rewrites the titles of PUBLISHED documentaries -
and the daily packaging-repair workflow calls it. Writing this over that file
left thumbnails.yml calling a program with different arguments, which its
`|| true` would have swallowed silently.

Nothing published is touched. Each rewrite is checked before it is kept: it
has to be a question, it has to keep the number the old title carried, and it
has to fit YouTube's 100-character line.
"""

import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import grow  # noqa: E402  - for gemini() and its shared request budget

BATCH = 25
MAX_TITLE = 100          # YouTube's limit, hashtags included
TAGS = re.compile(r"(\s+#\S+)+\s*$")
NUMS = re.compile(r"\d[\d,.]*")

PROMPT = """Rewrite each of these YouTube Short titles as a question.

The channel is a motivation and psychology channel for a US audience. Every
title states a research finding. A question title has measured about twice the
views on this channel, because it makes a viewer want the answer instead of
handing it to them.

Rules, all of them required:
- Keep the exact fact. Keep every number, study name and percentage.
- The question must be the one the video answers, not a vague tease.
- No clickbait, no "you won't believe", no ALL CAPS, no emoji.
- 70 characters or fewer, before hashtags.
- End with a question mark.
- Plain US English. Say "you" where it is natural.

Return a JSON array of strings, the rewrites in the same order as the input,
and nothing else.

Titles:
%s
"""


def parts(title):
    """(text, hashtag suffix). The hashtags are kept exactly as they were."""
    m = TAGS.search(title)
    if not m:
        return title.strip(), ""
    return title[:m.start()].strip(), m.group(0).rstrip()


def acceptable(old_text, new_text):
    """Is this rewrite good enough to keep?"""
    if not new_text or len(new_text) > 70:
        return False
    if not new_text.rstrip().endswith("?"):
        return False
    if new_text.strip().lower() == old_text.strip().lower():
        return False
    # The number is the reason the video is watchable. A rewrite that drops
    # "about 60%" or "23 minutes" has thrown away the claim and kept the mood.
    had = set(NUMS.findall(old_text))
    if had and not had & set(NUMS.findall(new_text)):
        return False
    if re.search(r"\b(you won'?t believe|shocking|insane|this one weird)\b",
                 new_text, re.I):
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", default="us", choices=["us", "fun", "history"])
    ap.add_argument("--share", type=float, default=0.5,
                    help="fraction of statement titles to convert (the rest "
                         "stay as the control)")
    ap.add_argument("--requests", type=int, default=8,
                    help="Gemini requests this run; each carries %d titles"
                         % BATCH)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    gkey = (os.environ.get("OWNER_GEMINI_KEY") or "").strip()
    if not gkey:
        print("no OWNER_GEMINI_KEY - nothing to do")
        return 0
    grow._cap = min(grow._cap, a.requests)

    path = os.path.join(ROOT, "autopilot_%s" % a.key, "scripts_%s.json" % a.key)
    pub = os.path.join(ROOT, "autopilot_%s" % a.key, "published_%s.json" % a.key)
    bank = json.load(io.open(path, encoding="utf-8"))
    items = bank if isinstance(bank, list) else bank.get("items")
    published = set(json.load(io.open(pub, encoding="utf-8")))

    queued = [s for s in items if s.get("title") not in published]
    asked = sum(1 for s in queued if "?" in (s.get("title") or ""))
    plain = [s for s in queued if "?" not in (s.get("title") or "")]
    want = int(len(queued) * a.share) - asked
    if want <= 0:
        print("%s: %d of %d queued already ask a question (%.0f%%) - at or "
              "over the %.0f%% target, nothing to do"
              % (a.key, asked, len(queued), 100.0 * asked / max(1, len(queued)),
                 100.0 * a.share))
        return 0

    # Every other one, by position in the queue, so the converted and the
    # control halves publish interleaved and share their weather.
    pick = plain[::2][:want][:a.requests * BATCH]
    print("%s: %d queued, %d already questions. Converting %d this run, "
          "leaving %d as the control."
          % (a.key, len(queued), asked, len(pick), len(plain) - len(pick)))

    kept = rejected = 0
    for i in range(0, len(pick), BATCH):
        chunk = pick[i:i + BATCH]
        listing = "\n".join("%d. %s" % (n + 1, parts(s["title"])[0])
                            for n, s in enumerate(chunk))
        try:
            raw = grow.gemini(PROMPT % listing, gkey)
        except Exception as e:
            print("  stopping: %s" % str(e)[:120])
            break
        m = re.search(r"\[.*\]", raw or "", re.S)
        if not m:
            print("  batch %d: no JSON array came back" % (i // BATCH + 1))
            continue
        try:
            out = json.loads(m.group(0))
        except Exception:
            print("  batch %d: the array did not parse" % (i // BATCH + 1))
            continue
        for s, new_text in zip(chunk, out):
            old_text, tags = parts(s["title"])
            new_text = str(new_text).strip().strip('"')
            if not acceptable(old_text, new_text):
                rejected += 1
                continue
            title = (new_text + (" " + tags if tags else "")).strip()
            if len(title) > MAX_TITLE:
                rejected += 1
                continue
            if a.apply:
                s["title"] = title
            kept += 1
            if kept <= 6:
                print("    %s\n    -> %s" % (old_text, new_text))

    print("%s: %d rewritten, %d rejected by the checks, %d Gemini requests used"
          % (a.key, kept, rejected, grow._spent))
    if a.apply and kept:
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            json.dumps(bank, ensure_ascii=False, indent=1))
        print("written: %s" % path)
    elif not a.apply:
        print("(dry run - nothing written; pass --apply)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
