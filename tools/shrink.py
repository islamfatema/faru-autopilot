"""Cut a channel's queued Shorts down to the length that measurably gets watched.

Measured 2026-12-21 over 1,672 published Shorts joined to the bank script each
was built from. What the feed rewards is short, and the cliff is sharp:

    median views, December, by finished duration
                    0-25s      25-39s     39-180s
    Rise              23          15          -
    FaRu              46          35         8.5
    History          107          50         9

It is not a time trend. It holds inside every month separately, and in the
same month it is 5x on FaRu and 12x on History. What a long Short loses is
retention: median absolute watch time is about 15 seconds whatever the length,
so everything past that is unwatched and the feed sees a worse signal.

`phrases` is what decides the duration - it is both spoken and burned on
screen (r = 0.90 to 0.96 against the finished video; `narration` only 0.37 to
0.58, because it is source text the renderer does not read). The rate is
~0.55 seconds a bank word, so **40 words is about 22 seconds**.

Rise already publishes at 38 words / 24s. FaRu sits at 82 words / 42s and
History at 72 / 36 - between a half and two thirds of each of those videos is
in the band that takes a tenth of the views.

Nothing is thrown away. `narration` keeps the full text, so a detail cut from
the video still reaches the pinned comment that answers it.
"""

import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# The budget, in bank words. 0.55 s a word puts this at about 22 seconds
# finished, which is inside the winning band on all three channels with room
# for the closing captions the publisher appends.
BUDGET = 36
MAX_WORDS_PER_CAPTION = 5
MIN_CAPTIONS, MAX_CAPTIONS = 6, 9
# 36 words at 0.55 s is about 20 seconds, which is the best-measured cell on
# this machine: 95% of it viewed, 152 median views. At 5 words a caption that
# is 7 to 9 captions.

# Leftovers from the series generator: a trailer for the NEXT video, split
# mid-sentence across captions ("...before the" / "Great Pyramid -"). They read
# as broken even at full length, and they are pure cost at short length.
TEASER = re.compile(r"""^\s*(
    (fact\s+)?number\s+\d+ |
    fact\s+number |
    next\s+(episode|up|video|time)\b |
    next\s*: |
    coming\s+up |
    up\s+next |
    tomorrow\s*: |
    episode\s+\d+
)""", re.I | re.X)

SENT = re.compile(r"(?<=[.!?])\s+")
# A number is the fact. "445 million years", "15 centimeters", "2560 BC".
HAS_NUMBER = re.compile(r"\d")
# The payoff line on this machine is almost always a "and it is still here".
PAYOFF = re.compile(r"\b(still|today|right now|even now|to this day)\b", re.I)

# Setup, not substance. This machine opens almost every script on two or three
# of these before it says anything, and a budget filled from the top kept only
# those: one preview asked why onions make you cry and answered with "You
# assume the scent irritates your nose first." Four sentences, all questions,
# no fact. These go in last, after everything that actually explains.
SETUP = re.compile(r"""^\s*(
    (you|most\ people|everyone|we)\s+
        (think|assume|believe|might|probably|were\ taught|have\ heard) |
    think\s |
    that\ (idea|is|was)\s+(wrong|not|never) |
    but\ that\ is\ (wrong|not)
)""", re.I | re.X)


def sentences(phrases):
    """The script as sentences, with the next-video trailer removed.

    Captions are split at a word count, not at meaning, so a sentence routinely
    straddles two or three of them. Rejoining first is what makes it possible
    to drop a whole thought instead of half of one.
    """
    text = " ".join(str(p).replace("\n", " ") for p in phrases)
    text = re.sub(r"\s+", " ", text).strip()
    out = []
    for s in SENT.split(text):
        s = s.strip()
        if not s or TEASER.match(s):
            continue
        out.append(s)
    return out


def words(s):
    return len(s.split())


# A sentence that opens on one of these is answering the sentence before it.
# Cut on its own, "Actually: about a quarter." lands with no idea what the
# quarter is of - the line it corrects ("They guessed half the room noticed.")
# had been dropped for being longer. They stand or fall together.
LEANS_BACK = re.compile(r"""^\s*(
    actually | but | so | then | instead | however | yet | and\s+yet |
    in\s+fact | that's | thats | which | because | meanwhile | still ,
)\b""", re.I | re.X)


def chunked(sents):
    """Sentences, with each back-referring one glued to the one it answers."""
    out = []
    for s in sents:
        if out and LEANS_BACK.match(s):
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


# Verbs that carry a mechanism. "Slicing cell walls RELEASES a defensive gas"
# is the answer; "You assume the scent irritates your nose first" is throat
# clearing. The second one is what a budget filled from the top keeps.
MECHANISM = re.compile(r"""\b(
    releases?|forms?|hits?|flush(es)?|travels?|expands?|shrinks?|contains?|
    causes?|turns?|became|becomes|built|invented|discovered|means|made|makes|
    produced?|carries|carried|holds?|stretch(es)?|leans?|soaked?|lifted?|
    stamped?|taxed?|measured?|weighs?|rises?|reaches?|survives?|feeds?
)\b""", re.I | re.X)
PROPER = re.compile(r"(?<!^)(?<![.!?]\s)\b[A-Z][a-z]{2,}")


def informative(s):
    """How much this sentence actually tells the viewer.

    Sentence order is not information order on this machine. The explanation
    sits in the middle, between the setup at the top and a "try it yourself"
    line at the bottom, so neither "keep the first N" nor "keep the last one"
    finds it. One preview of a script about why onions make you cry kept four
    sentences, all of them questions, and never mentioned the gas.
    """
    v = 0
    if HAS_NUMBER.search(s):
        v += 3
    if MECHANISM.search(s):
        v += 2
    if PROPER.search(s):
        v += 1
    if PAYOFF.search(s) and not s.rstrip().endswith("?"):
        v += 2
    if SETUP.match(s):
        v -= 3
    if s.rstrip().endswith("?"):
        v -= 2          # a rhetorical question mid-script explains nothing
    if words(s) < 5:
        v -= 1
    return v


def choose(sents, budget=BUDGET):
    """Which sentences survive, in their original order.

    Two are protected outright and reserved out of the budget first: the
    opening, which is the hook and usually the claim itself, and the closing
    question, because a question gets answered where "like and subscribe" gets
    ignored, and comments are what spread a Short.

    The rest of the budget goes to whatever explains the most per word. Ties
    go to the shorter sentence, so the budget buys more of them.
    """
    if not sents:
        return []
    n = len(sents)
    must = {0}
    if n > 1 and sents[-1].rstrip().endswith("?"):
        must.add(n - 1)
    used = sum(words(sents[i]) for i in must)

    rest = [i for i in range(n) if i not in must]
    rest.sort(key=lambda i: (-informative(sents[i]), words(sents[i]), i))
    for i in rest:
        if used + words(sents[i]) <= budget:
            must.add(i)
            used += words(sents[i])
    return [sents[i] for i in sorted(must)]


BREAK = re.compile(r"[,;:]\s*$")


def recaption(sents, limit=MAX_WORDS_PER_CAPTION):
    """Lay the kept text out in captions of at most `limit` words.

    A caption is the cut: it is spoken and burned on screen together, so five
    words is a new picture every two and a half seconds. Breaking at a comma or
    before a conjunction keeps the line a phrase rather than a slice.
    """
    caps = []
    for s in sents:
        ws = s.split()
        while ws:
            take = min(limit, len(ws))
            if len(ws) > limit:
                # Prefer a break just after a comma, else just before a joining
                # word, else the hard limit.
                cut = 0
                for j in range(take, 1, -1):
                    if BREAK.search(" ".join(ws[:j])):
                        cut = j
                        break
                if not cut:
                    for j in range(take, 1, -1):
                        if j < len(ws) and ws[j].lower() in (
                                "and", "but", "so", "because", "then", "which",
                                "that", "when", "while", "after", "before"):
                            cut = j
                            break
                take = cut or take
            caps.append(" ".join(ws[:take]))
            ws = ws[take:]
    return caps


def shrink(script, budget=BUDGET):
    """The new phrases for one script, or None to leave it alone."""
    phrases = script.get("phrases") or []
    if not phrases:
        return None
    sents = chunked(sentences(phrases))
    if not sents:
        return None
    kept = choose(sents, budget)
    caps = recaption(kept)
    # Too many captions is fixed by dropping a whole SENTENCE and laying the
    # rest out again - never by slicing the caption list. Slicing cut sentences
    # off mid-phrase: one preview ended "And they're still on our", with the
    # word "beaches" simply gone, and another opened on "was around before
    # trees?" - the tail of a question whose head had been removed.
    while len(caps) > MAX_CAPTIONS and len(kept) > 2:
        droppable = [i for i in range(1, len(kept) - 1)]
        if not droppable:
            break
        # A sentence carrying a number IS the fact. Dropping by length alone
        # threw away "Its rings put it at about 4,850 years old." and kept
        # "People call it Methuselah." - the name of the tree without the
        # reason anyone would stop scrolling for it. Numbers go last.
        plain = [i for i in droppable if not HAS_NUMBER.search(kept[i])]
        pool = plain or droppable
        i = max(pool, key=lambda i: words(kept[i]))
        kept.pop(i)
        caps = recaption(kept)
    if len(caps) < MIN_CAPTIONS and len(phrases) >= MIN_CAPTIONS:
        return None  # too little left to be a video; leave the original
    if sum(words(c) for c in caps) >= sum(words(str(p)) for p in phrases):
        return None  # already at or under budget
    return caps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True, choices=["us", "fun", "history"])
    ap.add_argument("--budget", type=int, default=BUDGET)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--show", type=int, default=0, help="print N before/after")
    a = ap.parse_args()

    path = os.path.join(ROOT, "autopilot_%s" % a.key, "scripts_%s.json" % a.key)
    pub_path = os.path.join(ROOT, "autopilot_%s" % a.key, "published_%s.json" % a.key)
    bank = json.load(io.open(path, encoding="utf-8"))
    items = bank if isinstance(bank, list) else bank.get("items")
    published = set(json.load(io.open(pub_path, encoding="utf-8")))

    changed = shown = 0
    before_w = after_w = 0
    for s in items:
        if s.get("title") in published:
            continue  # never rewrite what is already on the channel
        caps = shrink(s, a.budget)
        if not caps:
            continue
        old = s["phrases"]
        if shown < a.show:
            shown += 1
            print("=" * 72)
            print(s.get("title"))
            print("  BEFORE  %d words, %d captions" %
                  (sum(words(str(p)) for p in old), len(old)))
            for p in old:
                print("    | %s" % str(p).replace("\n", " "))
            print("  AFTER   %d words, %d captions  (~%.0f s)" %
                  (sum(words(c) for c in caps), len(caps),
                   sum(words(c) for c in caps) * 0.55))
            for p in caps:
                print("    | %s" % p)
            print()
        before_w += sum(words(str(p)) for p in old)
        after_w += sum(words(c) for c in caps)
        changed += 1
        if a.apply:
            s["phrases"] = caps

    print("%s: %d queued scripts rewritten, median length %.0f -> %.0f words "
          "(about %.0f s -> %.0f s)" %
          (a.key, changed,
           before_w / max(1, changed), after_w / max(1, changed),
           before_w / max(1, changed) * 0.55, after_w / max(1, changed) * 0.55))
    if a.apply:
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            json.dumps(bank, ensure_ascii=False, indent=1))
        print("written: %s" % path)
    else:
        print("(dry run - nothing written; pass --apply)")


if __name__ == "__main__":
    main()
