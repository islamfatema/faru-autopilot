# -*- coding: utf-8 -*-
"""Keep every channel's script bank ahead of what it publishes.

The channels were posting 10 videos a day from banks of 64-93 scripts, so the
rotation wrapped inside a week and the same video went up four times. YouTube
stops showing a channel that does that, which is what flattened the views.

Cutting the posting rate fixed the symptom. This fixes the cause: the bank grows
faster than it is consumed, so the rotation never comes back around. Each run
asks Gemini for new scripts, shows it every title already in the bank so it does
not repeat one, and refuses anything that comes back too similar to existing
material.

    python tools/grow.py us [--target 400] [--dry]

Posting never depends on this. It writes to the bank between runs; if Gemini is
down the bank simply does not grow that day and the channels keep publishing.
"""
import argparse
import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CHANNELS = {
    "us": {
        "dir": "autopilot_us",
        "bank": "scripts_us.json",
        "name": "Rise With Fate",
        "brief": (
            "Short-form motivation for a US audience. Direct, warm, spoken by a "
            "deep male narrator. Second person - talk to one person, not a crowd. "
            "No religion, no politics, no named people. Earned, not shouty.\n"
            "\n"
            "THIS IS NOT A FACTS CHANNEL. The assumption you overturn must be "
            "one the viewer holds ABOUT THEMSELVES, never a fact about the "
            "world. The channel drifted into trivia - 'Cold Does Not Actually "
            "Exist', 'The Colour Orange Is Younger Than The Fruit' - which is "
            "interesting and completely wrong here. Nobody comes to a "
            "motivation channel to learn about the electromagnetic spectrum.\n"
            "\n"
            "Its own best performers, and what they have in common:\n"
            "  'You Will Never Feel Ready'                 320 views\n"
            "  'Protect Your Energy Like Your Life'        599 views\n"
            "  'Your No Is As Powerful As Your Yes'        178 views\n"
            "Every one is second person and every one contradicts something the "
            "viewer believes about their own life. Its worst are proverbs that "
            "contradict nothing: 'Fall Seven Times, Stand Up Eight' took 1 view.\n"
            "\n"
            "So the collision is: they think they are lazy - they are exhausted. "
            "They think they lack discipline - they lack sleep. They think they "
            "are behind - they are comparing a Tuesday to somebody's highlight "
            "reel. Name the belief, contradict it, and give them one thing they "
            "can do today. The viewer should finish feeling something about "
            "their own life, not knowing a new fact.\n"
            "\n"
            "The 'something they can try right now' rule still applies, but it "
            "is an action, not an experiment: text the person you have been "
            "avoiding, put tomorrow's clothes out tonight, write down the thing "
            "you keep not saying."
            'WHAT EARNS A LIKE, A COMMENT OR A SHARE - measured on this channel, September 2026:\n'
            '\n'
            '    Discipline Is Self Respect            895 views   79 likes   5 comments\n'
            '    Water The Grass Where You Stand       214 views   21 likes   2 comments\n'
            '    Stop Explaining, Start Producing      163 views    9 likes   4 comments\n'
            '    Nobody Is Coming To Save You           51 views    7 likes\n'
            '\n'
            '  and the ones that reached people and earned nothing:\n'
            '\n'
            '    Burn The Boats, Commit Fully          761 views    8 likes   0 comments\n'
            '    They Laughed, Then They Copied        321 views    3 likes   0 comments\n'
            '    Sweep The Floor Before Sunset          47 views    0 likes   0 comments\n'
            '\n'
            'The pattern is the same on every channel here, and it is not about reach. The\n'
            'videos that earned nothing were not short of views; they were short of stakes.\n'
            'Every single one of them told the viewer something they already knew.\n'
            '\n'
            'So the test for a subject is not "is this obscure". It is:\n'
            '\n'
            '  1. Can the viewer DISPUTE it? Something they can push back on earns a comment.\n'
            '     Something indisputable earns silence.\n'
            '  2. Can the viewer ADD to it? If the subject invites "my grandfather did that"\n'
            '     or "same thing happened to me", the comments write themselves.\n'
            '  3. Is there a SPECIFIC PERSON the viewer would send this to? Not "people who\n'
            '     like history" - an actual person they can picture being wrong about this.\n'
            '\n'
            'If a subject fails all three, do not write it, however interesting it is. A\n'
            'famous fact is the worst possible choice: it will be served to feeds, it will\n'
            'collect views, and it will earn nothing at all.\n'
            'WHAT THIS CHANNEL SHOULD ACTUALLY BE ABOUT - from its own per-video numbers:\n'
            '\n'
            '    Discipline Is Self Respect              898 views   11.1 subscribers per 1,000\n'
            '    Become Obsessed With Your Growth        738 views    8.1\n'
            '    Protect Your Energy Like Your Life      609 views    6.6\n'
            '\n'
            '  Every one is a statement about the viewer, phrased as something they either\n'
            '  already believe about themselves or are about to. Not advice, not a tip - a\n'
            '  line they would repeat. This channel converts at 4.78 per thousand overall\n'
            '  and these do more than double that, so write more of exactly this.\n'
            '\n'
            'LENGTH. Do not write short. The longest videos on these channels are the ones\n'
            'people rewatch - 47 seconds held at 191% viewed, 33 seconds at 146%. Over 100%\n'
            'means they watched it a second time. Thirty seconds is the floor and forty is\n'
            'better, as long as every caption carries new information.\n'
            'THE REASON PEOPLE SAY THESE ARE BORING. Fatema asked viewers directly. Here is\n'
            'a whole video as they hear it, and it is typical:\n'
            '\n'
            '    Your nose distinguishes a HUGE range of smells. Smell wires directly to\n'
            "    memory and emotion. That's why one scent brings back a memory instantly.\n"
            '\n'
            'Twenty-four words. It states a fact, explains the fact, and stops. There is\n'
            'nothing to be surprised by twice, nothing to disagree with, nothing to tell\n'
            'anybody. Picking a better subject does not fix this - the good subjects were\n'
            'getting the same ten-second treatment.\n'
            '\n'
            'So every script needs a SECOND TURN. Structure it exactly like this:\n'
            '\n'
            '  1    The belief the viewer holds. Straight in - this is the hook.\n'
            '  2    The turn: that belief is wrong.\n'
            '  3-4  WHY it is wrong, with the checkable number or date.\n'
            '  5-6  THE SECOND TURN - what it MEANS for THEM. Say "you" or "your"\n'
            '       here; a last third that is more facts is the thing people called\n'
            '       boring, and it is refused.\n'
            '  7-8  Optional, and only if the fact needs it: the consequence, then a\n'
            '       question worth arguing with. Six captions is a finished script.\n'
            '\n'
            'Beats 6-8 are the whole difference between a fact and a video. "Your stomach\n'
            'rebuilds its lining every few days" is a fact. "Which is why the drugs that\n'
            'block acid also slow that repair" is a video.\n'
            '\n'
            'If the title contains a number, the captions MUST say that number out loud.\n'
        ),
    },
    "fun": {
        "dir": "autopilot_fun",
        "bank": "scripts_fun.json",
        "name": "FaRu Facts",
        "brief": (
            "Short-form surprising facts in English for a US audience. One fact "
            "per video, explained so the viewer understands WHY it is true, not "
            "just that it is. Verifiable, mainstream-sourced facts only - no "
            "urban legends, no 'scientists say', no health or medical claims.\n"
            "\n"
            "THE TITLE MUST BE A QUESTION SOMEBODY TYPES INTO YOUTUBE. Begin it "
            "with Why, How, What, Do, Does, Can or Is. This is not a style "
            "preference, it is the largest measured effect on this channel. Of "
            "the 160 Shorts published since 1 September, the 15 with a question "
            "title took a median of 22 views; the 145 with a statement title took "
            "4. Only three videos were ever pushed by the Shorts feed - 915, 809 "
            "and 235 views - and all three were questions people actually ask: "
            "why helium changes your voice, whether you already have a six-pack, "
            "why a house is never silent. This channel is found through search "
            "far more than the others are, and a question is what people type. "
            "Write the title as the search and answer it in the first caption.\n"
            'WHAT EARNS A LIKE, A COMMENT OR A SHARE - measured on this channel, September 2026:\n'
            '\n'
            '    The Great Pyramid Was Tallest Until Medieval Times  40 views  1 like  2 comments\n'
            "    Edison Didn't Invent the Lightbulb                  60 views  4 likes\n"
            '    Earth Has More Than One Moon (Sometimes)           251 views  9 likes  1 comment\n'
            "    Ants Don't Have Lungs                               50 views  3 likes\n"
            '\n'
            '  and the ones that reached people and earned nothing:\n'
            '\n'
            '    Pineapples Take Two Years to Grow                   56 views  0 likes  0 comments\n'
            '    There Are More Trees Than Stars in the Galaxy       79 views  0 likes  0 comments\n'
            '    Your Stomach Gets a New Lining Every Few Days       54 views  0 likes  0 comments\n'
            '\n'
            'The pattern is the same on every channel here, and it is not about reach. The\n'
            'videos that earned nothing were not short of views; they were short of stakes.\n'
            'Every single one of them told the viewer something they already knew.\n'
            '\n'
            'So the test for a subject is not "is this obscure". It is:\n'
            '\n'
            '  1. Can the viewer DISPUTE it? Something they can push back on earns a comment.\n'
            '     Something indisputable earns silence.\n'
            '  2. Can the viewer ADD to it? If the subject invites "my grandfather did that"\n'
            '     or "same thing happened to me", the comments write themselves.\n'
            '  3. Is there a SPECIFIC PERSON the viewer would send this to? Not "people who\n'
            '     like history" - an actual person they can picture being wrong about this.\n'
            '\n'
            'If a subject fails all three, do not write it, however interesting it is. A\n'
            'famous fact is the worst possible choice: it will be served to feeds, it will\n'
            'collect views, and it will earn nothing at all.\n'
            'WHAT THIS CHANNEL SHOULD ACTUALLY BE ABOUT - from its own per-video numbers:\n'
            '\n'
            '    Your Skeleton Replaces Itself Every Decade   321 views   6.2 subscribers per 1,000\n'
            '    Your Brain Sees, Not Your Eyes               172 views   5.8\n'
            '    Earth Has More Than One Moon (Sometimes)     350 views   5.7\n'
            '\n'
            '  and the ones that reached people and converted nobody:\n'
            '\n'
            "    Chameleons Don't Change Color To Camouflage  226 views   0 likes  0 comments\n"
            '    The Shortest War Lasted 38 Minutes           114 views   0        0\n'
            '    There Are More Trees Than Stars              85 views    0        0\n'
            '\n'
            '  The pattern is not obscurity - "chameleons don\'t change colour to camouflage"\n'
            '  is a perfectly surprising fact and it earned nothing at all. The pattern is\n'
            "  OWNERSHIP. The winners are about the viewer's own body: their skeleton, their\n"
            '  brain, their eyes. The losers are about animals in a zoo and wars they have\n'
            '  never heard of.\n'
            '\n'
            '  So write about what the viewer IS and what they TOUCH: their body, their\n'
            '  sleep, their food, their phone, their money, their house, their senses. If the\n'
            '  subject is not something they own, carry, eat or are made of, do not write it.\n'
            '  When it works this channel converts better than the history channel does, so\n'
            '  the format is not the problem - the subjects have been.\n'
            '\n'
            'LENGTH. Do not write short. The longest videos on these channels are the ones\n'
            'people rewatch - 47 seconds held at 191% viewed, 33 seconds at 146%. Over 100%\n'
            'means they watched it a second time. Thirty seconds is the floor and forty is\n'
            'better, as long as every caption carries new information.\n'
            'THE REASON PEOPLE SAY THESE ARE BORING. Fatema asked viewers directly. Here is\n'
            'a whole video as they hear it, and it is typical:\n'
            '\n'
            '    Your nose distinguishes a HUGE range of smells. Smell wires directly to\n'
            "    memory and emotion. That's why one scent brings back a memory instantly.\n"
            '\n'
            'Twenty-four words. It states a fact, explains the fact, and stops. There is\n'
            'nothing to be surprised by twice, nothing to disagree with, nothing to tell\n'
            'anybody. Picking a better subject does not fix this - the good subjects were\n'
            'getting the same ten-second treatment.\n'
            '\n'
            'So every script needs a SECOND TURN. Structure it exactly like this:\n'
            '\n'
            '  1    The belief the viewer holds. Straight in - this is the hook.\n'
            '  2    The turn: that belief is wrong.\n'
            '  3-4  WHY it is wrong, with the checkable number or date.\n'
            '  5-6  THE SECOND TURN - what it MEANS for THEM. Say "you" or "your"\n'
            '       here; a last third that is more facts is the thing people called\n'
            '       boring, and it is refused.\n'
            '  7-8  Optional, and only if the fact needs it: the consequence, then a\n'
            '       question worth arguing with. Six captions is a finished script.\n'
            '\n'
            'Beats 6-8 are the whole difference between a fact and a video. "Your stomach\n'
            'rebuilds its lining every few days" is a fact. "Which is why the drugs that\n'
            'block acid also slow that repair" is a video.\n'
            '\n'
            'If the title contains a number, the captions MUST say that number out loud.\n'
        ),
    },
    "history": {
        "dir": "autopilot_history",
        "bank": "scripts_history.json",
        "name": "History That Explains the World",
        "brief": (
            "Short-form history for a US audience: a past event that explains "
            "something the viewer sees today. Calm documentary voice. Accurate "
            "and specific - real dates, real places. No conspiracy framing, no "
            "moralising, no living political figures."
            'WHAT EARNS A LIKE, A COMMENT OR A SHARE - measured on this channel, September 2026:\n'
            '\n'
            '    Napoleon Was Once Attacked by Rabbits          110 views  4 likes  2 comments\n'
            '    The Last Mammoths Died While the Pyramids Stood 80 views  9 likes\n'
            '    There Are More Pyramids in Sudan Than in Egypt  82 views  8 likes\n'
            '    The Slinky Was Meant for Warships              127 views  9 likes  1 comment\n'
            '\n'
            '  and the ones that reached people and earned nothing:\n'
            '\n'
            '    Berlin Was Split by a Wall Until 1989          207 views  1 like   0 comments\n'
            "    The Wright Brothers' First Flight Was Shorter  294 views  2 likes  0 comments\n"
            '    We Reached the Moon 66 Years After First Flight 177 views 1 like   0 comments\n'
            '\n'
            'The pattern is the same on every channel here, and it is not about reach. The\n'
            'videos that earned nothing were not short of views; they were short of stakes.\n'
            'Every single one of them told the viewer something they already knew.\n'
            '\n'
            'So the test for a subject is not "is this obscure". It is:\n'
            '\n'
            '  1. Can the viewer DISPUTE it? Something they can push back on earns a comment.\n'
            '     Something indisputable earns silence.\n'
            '  2. Can the viewer ADD to it? If the subject invites "my grandfather did that"\n'
            '     or "same thing happened to me", the comments write themselves.\n'
            '  3. Is there a SPECIFIC PERSON the viewer would send this to? Not "people who\n'
            '     like history" - an actual person they can picture being wrong about this.\n'
            '\n'
            'If a subject fails all three, do not write it, however interesting it is. A\n'
            'famous fact is the worst possible choice: it will be served to feeds, it will\n'
            'collect views, and it will earn nothing at all.\n'
            'WHAT THIS CHANNEL SHOULD ACTUALLY BE ABOUT - from its own per-video numbers:\n'
            '\n'
            '    Rome Had Vending Machines 2,000 Years Ago    839 views   3.6 subscribers per 1,000\n'
            '    One Volcano Caused a Year Without Summer     848 views   3.5\n'
            '    Why Almost Everyone Lives in the Northern Half 863 views 3.5\n'
            '\n'
            '  and the two most rewatched videos on the channel:\n'
            '\n'
            '    Rome Had a Million People 2,000 Years Ago    756 views   191% viewed\n'
            '    Ancient Roman Concrete Can Heal Itself       950 views   146% viewed\n'
            '\n'
            '  Three of the five are Rome. Not "ancient history" - Rome specifically, and\n'
            '  specifically Rome doing something modern: plumbing, vending machines, concrete\n'
            "  that outlasts ours, a city of a million people. The viewer's assumption being\n"
            '  overturned is that the past was primitive.\n'
            '\n'
            '  Keep writing Rome, and treat any empire the same way: find the thing they had\n'
            '  that we assume is modern. The flops are the famous facts everyone already\n'
            '  knows - Berlin Wall, Wright brothers, the moon landing - which collect views\n'
            '  and earn nothing, because there is nothing left to say about them.\n'
            '\n'
            'LENGTH. Do not write short. The longest videos on these channels are the ones\n'
            'people rewatch - 47 seconds held at 191% viewed, 33 seconds at 146%. Over 100%\n'
            'means they watched it a second time. Thirty seconds is the floor and forty is\n'
            'better, as long as every caption carries new information.\n'
            'THE REASON PEOPLE SAY THESE ARE BORING. Fatema asked viewers directly. Here is\n'
            'a whole video as they hear it, and it is typical:\n'
            '\n'
            '    Your nose distinguishes a HUGE range of smells. Smell wires directly to\n'
            "    memory and emotion. That's why one scent brings back a memory instantly.\n"
            '\n'
            'Twenty-four words. It states a fact, explains the fact, and stops. There is\n'
            'nothing to be surprised by twice, nothing to disagree with, nothing to tell\n'
            'anybody. Picking a better subject does not fix this - the good subjects were\n'
            'getting the same ten-second treatment.\n'
            '\n'
            'So every script needs a SECOND TURN. Structure it exactly like this:\n'
            '\n'
            '  1    The belief the viewer holds. Straight in - this is the hook.\n'
            '  2    The turn: that belief is wrong.\n'
            '  3-4  WHY it is wrong, with the checkable number or date.\n'
            '  5-6  THE SECOND TURN - what it MEANS for THEM. Say "you" or "your"\n'
            '       here; a last third that is more facts is the thing people called\n'
            '       boring, and it is refused.\n'
            '  7-8  Optional, and only if the fact needs it: the consequence, then a\n'
            '       question worth arguing with. Six captions is a finished script.\n'
            '\n'
            'Beats 6-8 are the whole difference between a fact and a video. "Your stomach\n'
            'rebuilds its lining every few days" is a fact. "Which is why the drugs that\n'
            'block acid also slow that repair" is a video.\n'
            '\n'
            'If the title contains a number, the captions MUST say that number out loud.\n'
        ),
    },
}

BATCH = 5          # scripts per request; small batches keep quality up
GROW_PER_RUN = 15  # comfortably more than the 10 a day a channel publishes
HARD_CAP = 1200        # unused scripts, not scripts ever written
# The bank keeps published scripts forever so a repeat cannot happen, so the
# file itself has to stop somewhere. At 11 a day across the three channels
# this is years away; it exists so a bug cannot run the file to gigabytes.
ABSOLUTE_CAP = 6000

# The app and this generator share one free Gemini key, and a free key has a
# daily request quota. Running this without a ceiling drained it and left the
# live app unable to answer a customer - the generator starving the product is a
# far worse outcome than a bank that grows slowly. Spend a fixed slice and stop.
REQUEST_BUDGET = int(os.environ.get("GEMINI_REQUEST_BUDGET", "40"))
_spent = 0
_throttled = 0   # consecutive requests that only ever came back 429
_cap = REQUEST_BUDGET   # raised one channel's share at a time, so each gets a turn

# Preference order. Hardcoding names has bitten this project before - model ids
# are retired without warning and every call starts returning 404 - so this is
# only a preference and the real list is discovered from the API at startup.
# Lite first: the free tier's daily allowance is largest there, and writing
# a 70-word script is not work that needs the bigger model. Measured against
# this key on 13 November: lite-latest answers, 2.5-flash-lite is retired (404
# "no longer available to new users"), and the 3.x models answer but spend
# output tokens on thinking before any text.
PREFER = ["gemini-flash-lite-latest", "gemini-2.5-flash",
          "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"]
_models = []


# ---------------------------------------------------------------- gemini
def discover(key):
    """Ask the API which models this key can actually use."""
    global _models
    if _models:
        return _models
    try:
        u = ("https://generativelanguage.googleapis.com/v1beta/models"
             "?pageSize=200&key=" + key)
        with urllib.request.urlopen(u, timeout=60) as r:
            d = json.load(r)
        live = set()
        for m in d.get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                live.add(m["name"].split("/")[-1])
        _models = [m for m in PREFER if m in live]
        # anything flash-shaped is an acceptable fallback if none of the
        # preferred names survived
        if not _models:
            _models = sorted(m for m in live
                             if "flash" in m and not any(
                                 x in m for x in ("image", "tts", "thinking", "omni")))
        print("  models: %s" % ", ".join(_models[:4]), flush=True)
    except Exception as e:
        print("  model discovery failed (%s), using preferences" % str(e)[:90], flush=True)
        _models = list(PREFER)
    return _models


def _reason(e, key):
    """The message Google put in the body - the status code alone never said
    whether a 429 meant this minute, today, or no free tier for this model."""
    try:
        d = json.loads(e.read().decode("utf-8", "replace"))
        msg = (d.get("error") or {}).get("message") or ""
        for det in (d.get("error") or {}).get("details") or []:
            for v in det.get("violations") or []:
                q = v.get("quotaMetric") or v.get("quotaId") or ""
                if q:
                    msg += " [%s]" % q.split("/")[-1]
        return re.sub(r"\s+", " ", msg.replace(key, "[KEY]"))[:220]
    except Exception:
        return ""


def _text_of(d):
    """The answer, or "" when the model returned a candidate with no text."""
    for c in d.get("candidates") or []:
        for p in ((c.get("content") or {}).get("parts") or []):
            if p.get("text"):
                return p["text"]
    return ""


def _why_empty(d):
    c = (d.get("candidates") or [{}])[0]
    why = c.get("finishReason") or "no candidates"
    u = d.get("usageMetadata") or {}
    if u.get("thoughtsTokenCount"):
        why += ", %d tokens of thinking" % u["thoughtsTokenCount"]
    return why


class BudgetSpent(Exception):
    """The share of the daily Gemini quota this tool is allowed has run out."""


def gemini(prompt, key, timeout=180):
    global _spent, _throttled
    if _spent >= _cap:
        raise BudgetSpent("request budget reached (%d of %d used)" % (_spent, REQUEST_BUDGET))
    # A per-minute limit is worth waiting out. A spent daily quota is not, and
    # the two look identical from the status code - so after a few requests that
    # only ever come back rate limited, stop rather than sleep through the rest
    # of the job for nothing.
    if _throttled >= 3:
        raise BudgetSpent("rate limited on %d requests in a row - quota looks spent "
                          "for today" % _throttled)
    _spent += 1
    last = ""
    for model in discover(key):
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 1.0, "maxOutputTokens": 32768},
            # The 3.x models spend output tokens on thinking before any
            # text, so a batch of five scripts ran past 8192 and came
            # back as truncated JSON.
        }).encode("utf-8")
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               "%s:generateContent?key=%s" % (model, key))
        # The free tier limits requests per minute, and a 429 is a "wait", not a
        # failure - dropping to the next model on one just burns the quota faster.
        rate_limited = False
        for wait in (0, 20, 45):
            if wait:
                print("  rate limited, waiting %ds" % wait, flush=True)
                time.sleep(wait)
            req = urllib.request.Request(url, data=body,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    d = json.load(r)
                text = _text_of(d)
                if text:
                    _throttled = 0
                    return text
                # A thinking model that spent its whole output budget on
                # thoughts returns a candidate with no text part. That is not
                # a rate limit and not worth waiting out - take the next model.
                last = "%s: no text (%s)" % (model, _why_empty(d))
                break
            except urllib.error.HTTPError as e:
                last = "%s: HTTP %s %s" % (model, e.code, _reason(e, key))
                if e.code != 429:
                    break
                rate_limited = True
            except Exception as e:
                last = "%s: %s" % (model, str(e)[:120])
                break
        print("  gemini %s" % last, flush=True)
        if rate_limited:
            _throttled += 1
    raise RuntimeError("all gemini models failed: " + last)


# ---------------------------------------------------------------- dedup
def norm_title(t):
    t = re.sub(r"#\w+", " ", t or "")
    t = re.sub(r"[^a-z0-9 ]+", " ", t.lower())
    return " ".join(t.split())


def shingles(text, n=5):
    w = re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()).split()
    return set(tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1)))


def too_similar(cand, existing_shingles, thresh=0.18):
    """Reject a script that reuses a run of wording from one already in the bank.

    A shared five-word run is not a coincidence in writing this short, and near
    duplicates are what got the channels suppressed in the first place.
    """
    s = shingles(cand)
    if not s:
        return True
    for other in existing_shingles:
        if not other:
            continue
        overlap = len(s & other) / float(min(len(s), len(other)))
        if overlap >= thresh:
            return True
    return False


# ---------------------------------------------------------------- validation
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven",
         "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
         "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty",
         70: "seventy", 80: "eighty", 90: "ninety"}


def _spelled_out(token, body_lower):
    """Saying "fifty thousand" keeps a promise made as "50,000".

    Without this the rule failed a script that did deliver the number, just in
    words - which would have sent perfectly good rewrites back to be redone.
    """
    try:
        n = int(token.replace(",", "").rstrip(".%"))
    except ValueError:
        return False
    words = []
    for scale, name in ((1000000000, "billion"), (1000000, "million"), (1000, "thousand")):
        if n >= scale and n % scale == 0:
            head = n // scale
            if head == 1:
                words += ["a " + name, "one " + name]
            elif head < 20:
                words.append("%s %s" % (_ONES[head], name))
            elif head < 100 and head % 10 == 0:
                words.append("%s %s" % (_TENS[head], name))
            break
    else:
        if n < 20:
            words.append(_ONES[n])
        elif n < 100 and n % 10 == 0:
            words.append(_TENS[n])
    return any(w in body_lower for w in words)


SECOND_PERSON = re.compile(r"\b(you|your|yourself|we|us|our)\b", re.I)


def lands_on_viewer(d):
    """The last third has to be about the viewer, not more facts.

    This is the "second turn", and it is what people meant when they told
    Fatema the videos were not interesting. A script that states a fact,
    explains it, and then adds more facts has nothing for anyone to say. The
    ones that fail look like this, and they are all the same shape:

        Each plant produces just a single fruit. / Right in its center, taking
        1.5 to 2 years. / After harvest, the plant either dies or regrows. /
        It's a lot more work than picking from a tree. / What other fruits grow
        in surprising ways?

    Five captions of pineapple, then a question nobody has an answer to.
    Against the repaired version of another script, whose last third reads
    "Your phone keyboard uses this ancient layout... Ancient trade routes still
    dictate your typing today."

    Measured before it was enforced: 100% of Rise and History scripts that
    clear the floor already pass, and 87% of FaRu's - so this locks in what is
    already happening and catches the six that do not.
    """
    caps = d.get("phrases") or []
    if len(caps) < 6:
        return None                     # the caption-count rule covers this
    tail = " ".join(caps[int(len(caps) * 0.6):])
    if not SECOND_PERSON.search(tail):
        return ("the last third is more facts, not what it means for the "
                "viewer - no second turn")
    return None


def promises_kept(d):
    """A number in the title must be said in the video.

    "Your Nose Can Remember 50,000 Smells" never says fifty thousand. "Rome Had
    a Million People 2,000 Years Ago" never says two thousand. About a fifth of
    the numbered titles in the banks are like this, and a title that promises
    something the video does not deliver is the plainest way to make a viewer
    feel cheated.
    """
    title = re.sub(r"#\w+", " ", d.get("title") or "")
    want = set(re.findall(r"\d[\d,\.]*%?", title))
    if not want:
        return None
    body = " ".join(list(d.get("phrases") or []) + [d.get("narration") or ""])
    have = {n.replace(",", "").rstrip(".")
            for n in re.findall(r"\d[\d,\.]*%?", body)}
    low = body.lower()
    missing = [n for n in want
               if n.replace(",", "").rstrip(".") not in have
               and not _spelled_out(n, low)]
    if missing:
        return "title promises %s and the video never says it" % ", ".join(missing)
    return None


# --------------------------------------------------------------------------
# Rise is a motivation channel and it drifted into trivia. The brief has said
# "THIS IS NOT A FACTS CHANNEL" in capitals since September and the model went
# on writing "Venus Is Hotter Than Mercury", "Your Left Nostril Works Harder
# Than Your Right" and "Sloths Can Hold Their Breath Longer Than Dolphins" -
# seven of its last sixty uploads were tagged #biology or #physics, and
# eighteen of its titles are the same subject FaRu Fact already published.
# A rule written in prose is a suggestion. This one is a gate.

_WORLD = set("""
venus mercury mars jupiter saturn neptune uranus pluto planet planets galaxy
stars universe comet asteroid orbit solar eclipse nebula astronaut
lightning thunder atom atoms molecule electron proton gravity photon
laser magnet magnetic electricity voltage helium oxygen nitrogen hydrogen
boiling freezing evaporate kelvin celsius fahrenheit chemical acid alloy
shark sharks dolphin dolphins sloth sloths penguin penguins octopus whale
whales bee bees ant ants spider spiders elephant snake crab crabs dinosaur
dinosaurs mammoth pigeon jellyfish starfish
nostril nostrils lung lungs liver kidney kidneys spleen intestine intestines
stomach bones eardrum cornea retina tongue fingernail fingernails toenail
eyelash eyelashes saliva enamel cartilage tendon follicle cells dna neuron
neurons capillary artery arteries hemoglobin blood skeleton ribcage
viking vikings pharaoh pyramid pyramids cleopatra napoleon roman romans
medieval empire dynasty ancient
volcano volcanoes glacier glaciers desert continent antarctica everest
""".split())

_INNER = set("""
feel feels feeling felt believe belief think thought afraid fear scared
anxious anxiety tired exhausted exhaustion lazy guilty guilt shame ashamed
worth worthy deserve discipline habit habits choose choice chose avoid
avoiding procrastinate procrastinating motivation motivated confidence
confident lonely alone angry anger regret forgive forgiving boundary
boundaries enough trying quit quitting rest resting burnout overwhelmed
overwhelm compare comparing comparison jealous proud pride grief grieving
heal healing energy focus attention purpose stuck trust honest apologise
apologize worry worried stress stressed mind yourself self ready waiting
patience courage brave kindness resentment hurt lost failure failing
""".split())

_WORDS = re.compile(r"[a-z']+")


# The second-person test above is necessary and not sufficient: a fact dressed
# in "your" sails straight through it. "Why Your Shadow Moves Faster Than You
# Do", "Why Your Memory Rewrites Every Single Day" and "Why Your Right Eye Is
# Stronger Than Your Left" all say "your" and all went out on the motivation
# channel - 14 of its last 120 uploads.
#
# The line is not the word "why". "Why You Procrastinate When You Are
# Exhausted" is this channel's subject; "Why Your Right Eye Is Stronger" is the
# facts channel's. The difference is whether the title is about something the
# viewer DOES, or about a part of them treated as an object. So: an explainer
# opening that names a body part or a device, and names nothing the viewer
# does, belongs elsewhere.
#
# Body parts and devices only. The first version of this list also held water,
# glass, light, mirror, sky and bone, and it refused "Why Every Great Dive
# Began With Testing The Water" - a motivation metaphor, not a fact. Those
# nouns are how this channel talks; the drift was never in them.
_THING = set("""
shadow eye eyes eyelid eyelids eyebrow pupil iris retina cornea vision
memory brain neuron neurons nerve nerves skull spine
skin hair nail nails nose tongue teeth tooth throat lung lungs heartbeat
sweat yawn yawns sneeze hiccup hiccups blink goosebumps shiver itch
phone screen
stomach liver kidney blood muscle muscles cheek
""".split())

_DOING = set("""
procrastinate procrastination overthink overthinking quit quitting choose
choosing chose settle settling compare comparing complain blame excuse
excuses doubt doubting fear afraid worry worrying avoid avoiding hesitate
give giving start starting stop stopping wait waiting try trying fail
failing persist discipline habit habits focus distracted lazy laziness
motivated motivation confidence confident behind stuck tired exhausted
burnout lonely angry jealous regret ashamed proud grateful forgive
scroll scrolling rush rushing hide hiding pretend pretending crave craving
""".split())

_EXPLAINER = re.compile(r"^\s*(why|how (does|do|did|is|are|can)|what happens)\b")


def mechanism_title(title):
    """A title that explains how a thing works, not one that speaks to a life."""
    t = re.sub(r"#\w+", " ", title or "").lower()
    if not _EXPLAINER.match(t):
        return None
    w = set(_WORDS.findall(t))
    thing = _THING & w
    if thing and not (_DOING & w):
        return ", ".join(sorted(thing))
    return None


def off_niche(key, d):
    """Refuse a script that belongs on a different channel."""
    if key != "us":
        return None
    title = re.sub(r"#\w+", " ", d.get("title") or "").lower()
    hit = _WORLD & set(_WORDS.findall(title))
    if hit:
        return "off-niche for a motivation channel (%s): %r" % (
            ", ".join(sorted(hit)), (d.get("title") or "")[:48])
    # Not an inner-life word list - that rejected "The Work Is The Reward" and
    # 242 other perfectly good scripts. The channel's own brief gives the real
    # test: "Second person - talk to one person, not a crowd." Every one of its
    # measured winners obeys it; a script that never addresses the viewer is
    # describing the world, which is the other channels' job.
    body = " ".join([title] + [str(p) for p in (d.get("phrases") or [])]).lower()
    if not ({"you", "your", "yours", "yourself"} & set(_WORDS.findall(body))):
        return "never speaks to the viewer: %r" % ((d.get("title") or "")[:48])
    thing = mechanism_title(d.get("title"))
    if thing:
        # "queue-only", not "off-niche", and the prefix is load-bearing.
        # hide_off_niche.py hides any published video whose reason starts with
        # "off-niche", so the moment this test landed the scheduled sweep made
        # 17 of Rise's uploads private - 148, 123, 96, 92, 87 and 85 views
        # among them - while Fatema was still being asked whether to hide
        # them. A new rule may stop the next upload; it must not rewrite what
        # is already published without her saying so.
        return "queue-only: explains a thing (%s), not a life: %r" % (
            thing, (d.get("title") or "")[:48])
    return None


# --------------------------------------------------------------------------
# The same subject must not run on two channels. Eighteen Rise titles and
# sixteen FaRu titles were already published elsewhere in this account -
# "Napoleon Was Once Attacked by Rabbits" ran on both FaRu and History, the
# tongue one on both Rise and FaRu. Each copy splits the reach of the other
# and teaches YouTube that the two channels are the same channel.

_SUBJ_STOP = set("""
the a an is are was were be been being your you my of to in on for and or not
that this it its with as at by from how why what does do did when who whose
never isnt dont doesnt cant wont shorts video really actually just more than
most every all any their there here them they we us our one two
""".split())


def subject(t):
    t = re.sub(r"#\w+", " ", t or "").lower()
    return frozenset(w for w in re.findall(r"[a-z]+", t)
                     if w not in _SUBJ_STOP and len(w) > 2)


def other_channel_subjects(key):
    """Every subject already written or published on the OTHER channels.

    Each entry is (subject, published) - the date is "" for a script that is
    only written, and an ISO date for one that is live. The date decides who
    owns a subject: see taken_elsewhere.
    """
    out = []
    for k, cfg in CHANNELS.items():
        if k == key:
            continue
        bank = os.path.join(ROOT, cfg["dir"], cfg["bank"])
        try:
            for d in json.load(io.open(bank, encoding="utf-8")):
                s = subject(d.get("title", ""))
                if len(s) >= 3:
                    out.append((s, ""))
        except Exception:
            pass
        live = os.path.join(ROOT, "analytics", "videos_%s.json" % k)
        try:
            data = json.load(io.open(live, encoding="utf-8"))
            for m in (data.get("videos") or {}).values():
                s = subject(m.get("title", ""))
                if len(s) >= 3:
                    out.append((s, (m.get("published") or "")[:10]))
        except Exception:
            pass
    return out


def taken_elsewhere(title, others, thresh=0.75, before=None):
    """Is this subject already in use on another channel?

    With `before` - the date this copy went out - only an EARLIER upload
    counts. The first run of hide_off_niche.py did not have this and made
    History's five best videos private: FaRu copied "Woolly Mammoths Were
    Still Alive When the Great Pyramid Was Built" in December, so the
    September original on History looked like the duplicate. Whoever
    published first owns the subject; the later copy is the one that split
    the reach.
    """
    s = subject(title)
    if len(s) < 3:
        return False
    for o, when in others:
        if len(s & o) / min(len(s), len(o)) < thresh:
            continue
        if before is None:
            return True
        # A script that is only written, never published, cannot own a
        # subject against something already live.
        if when and when < before:
            return True
    return False


def valid(d):
    if not isinstance(d, dict):
        return "not an object"
    for k in ("title", "tags", "img", "narration", "phrases"):
        if k not in d:
            return "missing " + k
    if not isinstance(d["title"], str) or not (10 <= len(d["title"]) <= 95):
        return "title length"
    if not isinstance(d["tags"], list) or not (3 <= len(d["tags"]) <= 15):
        return "tags count"
    if any(not isinstance(t, str) or not t or " " in t for t in d["tags"]):
        return "tag format"
    if not isinstance(d["img"], str) or len(d["img"]) < 20:
        return "img prompt"
    words = len((d.get("narration") or "").split())
    # The narration is not spoken - make_voices() reads "phrases". It only ever
    # lands in the description, so a long one costs nothing. The 110 ceiling was
    # rejecting perfectly good expanded scripts: five in a row came back as
    # "keep original (narration 122 words)" while their captions were exactly
    # what had been asked for.
    if not (35 <= words <= 170):
        return "narration %d words" % words
    # The caption count follows the measured length too: a 15-20 second Short
    # is 6-8 captions, and holding it to 10-14 rejected 55 of Rise's first
    # batch of them for being the length the data asked for.
    lo = 6 if _SPOKEN_FLOOR < 78 else 10
    if not isinstance(d["phrases"], list) or not (lo <= len(d["phrases"]) <= 14):
        return "phrases count %d" % len(d.get("phrases") or [])
    # A title is written English, not a pasted search box. Telling the model
    # to use the searcher's phrase "in the viewer's own words" put "who
    # invented eraser" and "why do i keep seeing 1111" on two channels - 17 of
    # Rise's last 40 and 26 of History's - and both fell while FaRu Fact,
    # which never obeyed that instruction, tripled.
    _t = re.sub(r"#\w+", " ", d.get("title") or "").strip()
    if _t[:1].islower():
        return "title is a raw search phrase: %r" % _t[:40]
    if _t and _t == _t.lower():
        return "title has no capitals: %r" % _t[:40]

    # The measured rule, enforced: a caption over 6 words is a caption the
    # viewer reads instead of watching. 112 median views against 38.
    for p in d["phrases"]:
        n = len(str(p).replace(chr(10), " ").split())
        if n > 6:
            return "caption of %d words: %r" % (n, str(p)[:34])
    # The finished video is these captions read aloud. At roughly 2.6 words a
    # second, under ~55 words lands below 22 seconds - which is where every
    # video published so far has been sitting.
    spoken = sum(len(p.replace("\n", " ").split()) for p in d["phrases"])
    if spoken < _SPOKEN_FLOOR:
        return "only %d spoken words - under this channel's measured floor of %d" % (
            spoken, _SPOKEN_FLOOR)
    broken = promises_kept(d)
    if broken:
        return broken
    flat = lands_on_viewer(d)
    if flat:
        return flat
    for p in d["phrases"]:
        if not isinstance(p, str) or not p.strip():
            return "empty phrase"
        for line in p.split("\n"):
            if len(line) > 34:
                return "caption line too long: %r" % line[:40]
    return None


PROMPT = """You write scripts for a YouTube Shorts channel called "{name}".

{brief}

Here are real scripts from the channel so you can match the format and voice
exactly. Copy the STRUCTURE, never the content:

{examples}

Write {n} NEW scripts.

THE MOST IMPORTANT RULE - what separates this channel's hits from its flops.

Every script must OVERTURN AN ASSUMPTION the viewer already holds, and the title
must contain the collision. This is not a style preference; it is what the
channel's own numbers say. Its best performing videos:

  "Sharks Existed Before Trees"                    732 views
  "The Ottoman Empire Existed Until 1922"        1,043 views
  "Oxford University Is Older Than the Aztec Empire" 991 views
  "You Will Never Feel Ready"                      320 views

Its worst, all published the same way on the same channel:

  "Penguins Can Drink Saltwater"                      0 views
  "Napoleon Was Once Attacked by Rabbits"             0 views
  "Fall Seven Times, Stand Up Eight"                  1 view

The losers are true and mildly interesting. The winners tell you that something
you were sure of is wrong. "Sharks are older than trees" works because everyone
assumes trees came first. "Penguins drink saltwater" contradicts nothing, so
nobody stops scrolling.

So for each script, before writing it, answer privately: what does the viewer
currently believe, and how does this fact collide with it? If there is no
collision, pick a different fact. Prefer comparisons - older than, longer than,
survived past, closer than - because a comparison makes the collision explicit
in the title itself.

THE TITLE MUST BE LITERALLY TRUE. The collision is a tool, and it has already
produced a published title that was false: "Your Wi-Fi Signal Isn't
Invisible!" Wi-Fi IS invisible. What the script actually argued - correctly -
was that it is physical and can be blocked by water, metal and your own body.
The title reached for a contradiction and landed on something any viewer can
disprove in one second, and on a facts channel that is the fastest way to lose
the audience's trust. "The Brain Can Power a Lightbulb" is the same trap: a
real figure (about 20 watts) bent into a claim that is not true.

So before settling on a title, read it cold, as a sceptic: is every word of
it true exactly as written? If a contradiction needs a word bent to work,
drop the contradiction and say the true, surprising thing plainly - "Your
Body Blocks Your Wi-Fi. So Does a Fish Tank." is just as surprising and has the
advantage of being true.

THE SHAPE OF THE CAPTIONS - this is what decides whether anyone reacts.

A fact stated plainly gets "oh, ok" and a scroll. What gets a comment is being
told you are wrong and then being shown it. So every script runs this order:

  1. THE COLLISION. Flat, no preamble. "Sharks are older than trees."
  2. NAME THE BELIEF IT BREAKS, in the viewer's own head. "You were taught the
     forests came first." Say the wrong thing out loud - that is the moment
     someone stops scrolling, because you just described their own head.
  3. HOLD THE ANSWER BACK. Do not explain yet. Make it stranger first: raise
     the stakes, say how long everyone believed it, point out why it seems
     impossible. Two or three captions of "and it gets worse" before any
     resolution. This is the single biggest lever on whether people watch to
     the end - an answer given on caption three ends the video at caption
     three, whatever comes after it.
  4. THE PROOF, arriving around the middle, with one checkable specific - a
     date, a number, a name. Vague is forgettable and unshareable.
     "Trees: 350 million years. Sharks: 400."
  5. SOMETHING THEY CAN DO RIGHT NOW. Not optional. Before writing the script,
     finish this sentence: "try it yourself - ___". If it cannot be finished,
     the fact is not shareable and you should pick a different one.

     A fact earns attention. A thing they can test earns the share, because
     testing it is what gives them a reason to show someone else - and because
     doing it takes another ten seconds of watch time.

       taste     pinch your nose and eat a raw onion; it tastes like apple
       vision    cover one eye, stare at your thumb, move it - it vanishes
       hearing   hum while you swallow; you cannot do both
       physics   put a full water bottle in the freezer and watch it split

     Give the instruction in the second person, in one caption, and say what
     will happen so they know whether it worked.
  6. THE OPENING. Close on something arguable or unresolved, never "subscribe"
     and never a yes/no question. "Did you know this?" gets no reply. "What
     else were we taught wrong?" gets a comment section.

WORKED EXAMPLE - the same fact, weak then strong:

  WEAK (answer on line 3, nothing left to wonder about):
    You think your heart is on the left side?
    Most people believe it sits there.
    But your heart is almost in the center.
    It's behind your breastbone...

  STRONG (the answer waits, and the ending is testable):
    Put your hand where you think your heart is.
    Almost everyone points to the left.
    Almost everyone is wrong - and has been
    since they were four years old.
    Your heart is not on the left side of your chest.
    It sits almost dead centre, behind the breastbone,
    between the two lungs.
    Only its lower tip leans left - which is where
    the beat is loudest, which is why everyone points there.
    You have been feeling the corner of it your whole life.
    And about one person in ten thousand has it
    mirrored on the right, and never finds out.
    So - what else did everyone teach you wrong?

Write it so a person could say it out loud to a friend and get a reaction. If
reading it back produces no feeling - surprise, disbelief, "wait, what" - the
fact is wrong for this channel, however true it is. "Penguins can drink
saltwater" is true and got zero views. "Sharks existed before trees" is true and
got 732, because it told someone they were wrong.

Hard rules:
- Every one must be about a completely different subject from the others and
  from everything in the list of existing titles below.
- narration: 60-110 words. This goes in the description, not into the video.
- {length_rule}
  Each LINE inside a caption must still be at most 30 characters - use \\n for a
  line break, and two lines per caption is normal. They are burned onto the
  video, so a line that runs long is cut off.
- img: one detailed image-generation prompt describing a scene, ending with
  "vertical 9:16". Describe a PLACE or OBJECT, never a specific real person.
- title: under 90 characters, ending with 2-3 relevant hashtags.
- tags: 6-10 single words, lowercase, no spaces, no # symbol.

These titles already exist. Do not write anything on these subjects:
{titles}

Return ONLY a JSON array of {n} objects with keys: title, tags, img, narration,
phrases. No markdown fence, no commentary.
"""


def parse_array(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n", "", raw)
        raw = re.sub(r"\n```$", "", raw.strip())
    i, j = raw.find("["), raw.rfind("]")
    if i < 0:
        raise ValueError("no JSON array in response")
    if j > i:
        try:
            return json.loads(raw[i:j + 1])
        except ValueError:
            pass
    # A model that runs out of output budget stops mid-array, and throwing the
    # whole response away loses the scripts it had already finished. Keep every
    # complete object in it: four good scripts beat a clean failure.
    out, depth, start, instr, esc = [], 0, -1, False, False
    for n, ch in enumerate(raw[i:], i):
        if instr:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
        elif ch == "{":
            if depth == 0:
                start = n
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                try:
                    out.append(json.loads(raw[start:n + 1]))
                except ValueError:
                    pass
                start = -1
    if not out:
        raise ValueError("no complete object in a %d character response" % len(raw))
    return out


def measured_brief(key):
    """What the growth loop learned about this channel, written this morning.

    analytics/brief_<key>.md is rewritten daily by growth/apply.py from the
    diagnosis of every video on the channel: the current baselines, the failure
    mode happening most often, the subject families and title shapes beating the
    median, the ones already tested and lost, and - in recovery - an instruction
    to change the failing variable instead of producing more of the same.
    Missing file means the loop has not run yet.
    """
    p = os.path.join(ROOT, "analytics", "brief_%s.md" % key)
    try:
        text = io.open(p, encoding="utf-8").read().strip()
    except Exception:
        return ""
    if not text:
        return ""
    return ("\n\nWHAT THIS CHANNEL'S OWN NUMBERS SAY RIGHT NOW. This is measured, "
            "not assumed, and it is more recent than anything else in this brief - "
            "where the two disagree, follow this.\n\n" + text)


def length_rule(key):
    """(minimum spoken words, the length instruction) this channel's data wants.

    Read from analytics/weights_<key>.json, written daily by growth/apply.py.
    With no measured preference the September rule stands: 30 seconds minimum.
    """
    try:
        w = json.load(io.open(os.path.join(ROOT, "analytics", "weights_%s.json" % key),
                              encoding="utf-8"))
        pref = list(w.get("prefer_length") or [])
    except Exception:
        pref = []
    # One rule for every channel now, because the thing that decides is not
    # the length - it is how many words sit on each caption. Measured
    # 2026-11-16 by joining 667 published videos to the script they were made
    # from, with the video's own duration held constant:
    #
    #     21-34s, under 6 words a caption   n= 96   74% viewed   112 views
    #     21-34s, 6 to 7.5                  n= 56   52%           42
    #     21-34s, 7.5 and over              n= 88   49%           38
    #
    # and inside September alone, so the date cannot explain it: 70 views
    # against 35. The best cell in the whole set is under 6 words a caption at
    # 20 seconds or less - 95% viewed, 152 median views, 0.91 subs/1k - against
    # a channel median of about 35 views. Six or seven captions beat eight or
    # nine (63 views against 29) at the same duration.
    #
    # Captions are read aloud AND burned on screen, so words per caption is
    # the cut rate: five words is a new picture every two and a half seconds.
    # That is the whole mechanism, and it is why this beats every length rule
    # tried before it.
    # Measured 2026-12-12 over 1,828 published videos and 578 comment
    # events: a title that names the viewer takes about twice the comments
    # on every one of the three channels - Rise 5.02 against 2.45 per
    # thousand, FaRu 5.90 against 3.12, History 2.42 against 1.79. History
    # has 33 such titles out of 737, which is where the room is.
    #
    # Shares are NOT part of this. There are forty share events across all
    # 1,828 videos; anything read off that is noise, and it is left alone
    # until there is something to read.
    viewer = ("\n\nTHE TITLE NAMES THE VIEWER wherever that is honest. Not "
              "'Romans Used Lead Pipes' but 'The Romans Drank From Pipes "
              "That Would Fail Your Water Test'. Not 'Sharks Are Older Than "
              "Trees' but 'Sharks Were Already Old When the First Tree Grew "
              "- And You Share an Ancestor'. Measured on these channels over "
              "1,828 videos: a title that says something about the person "
              "watching takes about twice the comments of one about a thing. "
              "Do not force it - a fact that genuinely has nothing to do with "
              "the viewer keeps its plain title, and a bent one reads as a "
              "trick.\n")
    rule = (viewer + "phrases: 6-8 on-screen captions. THESE ARE WHAT GETS SPOKEN AND "
            "SHOWN. **Each caption is AT MOST 5 WORDS** - four is better. Not "
            "a sentence per caption: a sentence broken across two or three of "
            "them. Together they take 14-22 seconds to say aloud, 28-44 words "
            "in total. This is measured on this channel: joined to the script "
            "they were made from, videos whose captions ran under 6 words took "
            "a median of 112 views against 38 for the same length at 7.5 words "
            "and over, and were watched to 74% against 49%. Short captions are "
            "not thin writing - every one still carries a new clause, the "
            "payoff lands by the third, and nothing is said twice.\n"
            "COUNT THE WORDS IN EVERY CAPTION BEFORE YOU ANSWER. Six words is "
            "already too many. One line each - no line break inside a caption. "
            "This is the shape:\n"
            '  \"phrases\": [\"Rome had a fire brigade.\", '
            '\"Seven thousand freed slaves.\", \"Paid by the emperor himself.\", '
            '\"Two thousand years ago.\", \"You pay for yours in tax.\", '
            '\"London waited until 1833.\"]\n'
            "Look at the fifth caption. THE LAST TWO CAPTIONS MUST CONTAIN "
            "\"you\" or \"your\" - what the fact means for the person watching. "
            "A last third that is only more facts is refused outright, every "
            "time, and it is the thing viewers called boring.")
    if "<=20s" in pref:
        return 24, rule
    return 24, rule


# 14 seconds at the measured 2.0 words a second. The floor was 60 words - 30
# seconds - set when length looked like the lever. It is not: at a fixed
# duration, words per caption moves views 2.9x and length moves them 1.2x.
# The gate that matters is the caption COUNT, which still refuses anything
# under six, so a five-line recitation cannot get through on this floor.
_SPOKEN_FLOOR = 24


_DEMAND_STOP = set((
    "the a an of in on at to for and or but is are was were do does did "
    "your you my we it its this that how why what when where which who "
    "can will would should could").split())


def _dtoks(t):
    """The content words of a title or a query."""
    t = re.sub(r"#\w+", " ", t or "")
    t = re.sub(r"[^A-Za-z0-9 ]", " ", t)
    return set(w for w in t.lower().split()
               if w not in _DEMAND_STOP and len(w) > 2)


def uncovered_queries(key, bank, n=150):
    """Real searches that no title on this channel answers yet.

    The old version took the first 25 rows of the file, which is sorted by
    nothing, so every run for weeks saw the same 25 and the other 1,032 were
    never shown to the model at all. Ten of FaRu Fact's 318 published titles
    cover a query.

    A query counts as covered when every one of its content words already
    appears in some title of this channel's, in the bank or published. What
    comes back is what is left over.
    """
    p = os.path.join(ROOT, "analytics", "demand_%s.json" % key)
    try:
        rows = json.load(io.open(p, encoding="utf-8"))["queries"]
    except Exception:
        return []
    have = [_dtoks(d.get("title", "")) for d in bank]
    try:
        vids = json.load(io.open(os.path.join(ROOT, "analytics",
                                              "videos_%s.json" % key),
                                 encoding="utf-8"))["videos"]
        have += [_dtoks(x.get("title", "")) for x in vids.values()]
    except Exception:
        pass
    out = []
    for r in rows:
        q = r.get("query") or ""
        t = _dtoks(q)
        if len(t) < 2:
            continue
        if any(not (t - h) for h in have):
            continue
        out.append(q)
        if len(out) >= n:
            break
    return out


def search_demand(key, bank=(), n=150):
    """What people typed into YouTube, from tools/demand.py.

    Optional by design: if the file is missing the generator carries on with
    the channel's own history, which is what it did before this existed.

    Measured at a matched video age: a title that fully contains one of these
    queries takes a median of 44 views on FaRu Fact against 19 for one that
    does not, and 73 against 40 on History. Search is 18% of FaRu's views and
    12% of History's, and it is the only traffic source that can be aimed at -
    the Shorts feed, which is the other 80%, decides for itself.
    """
    picks = uncovered_queries(key, list(bank), n)
    if not picks:
        return ""
    return (
        "\n\nWHAT PEOPLE ARE ACTUALLY SEARCHING FOR ON YOUTUBE RIGHT NOW.\n"
        "These are real phrases from YouTube's own autocomplete, and not one\n"
        "of them is answered by anything this channel has written yet.\n\n"
        "Take the SUBJECT of one of these. Do NOT paste the phrase in as the\n"
        "title. Told to use them 'in the viewer's own words', the generator\n"
        "published 'who invented eraser', 'how did romans workout' and 'why\n"
        "do i keep seeing 1111' - raw query strings, lower case, missing their\n"
        "articles. 17 of Rise's last 40 titles and 26 of History's were like\n"
        "that, and both channels fell while FaRu Fact, which ignored this\n"
        "block entirely, tripled.\n\n"
        "THE TITLE IS WRITTEN ENGLISH: Capital Letters On The Words, articles\n"
        "where English needs them, and a question mark if it asks something.\n"
        "'who invented eraser' becomes 'Who Actually Invented the Eraser?'.\n"
        "Keep the searcher's words where they are already good English and\n"
        "fix them where they are not - the match that matters is the subject,\n"
        "not the exact string.\n\n"
        "A different phrase for each script. If one genuinely does not suit\n"
        "the channel, skip it and take the next - do not bend the channel to\n"
        "fit a phrase, and keep every other rule above.\n\n"
        + "".join("    %s\n" % q for q in picks))

def published_count(key, bank):
    """How many of these scripts have already been made into a video.

    The bank keeps a script after it is published - that is what stops a
    repeat - so len(bank) is not the number of scripts left to publish. It
    was being compared against the target anyway, and with HARD_CAP at 1200
    and all three banks sitting on 1200, grow.py wrote **nothing**, on every
    run, for weeks: "fun: 1200 scripts, already at target 1200 / TOTAL ADDED
    0" three times a day. History's 1200 held 405 already published.

    The same mistake was found in the topic refiller in October. It is worth
    saying plainly: a refiller that counts what it has produced rather than
    what is left to use goes quiet exactly when it is needed, and says
    nothing while it does.
    """
    try:
        vids = json.load(io.open(os.path.join(ROOT, "analytics",
                                              "videos_%s.json" % key),
                                 encoding="utf-8"))["videos"]
    except Exception:
        return 0                      # no data: behave as before, never over-write
    pub = set(norm_title(x.get("title", "")) for x in vids.values())
    return sum(1 for d in bank if norm_title(d.get("title", "")) in pub)


def grow(key_name, target, dry, gkey):
    cfg = CHANNELS[key_name]
    path = os.path.join(ROOT, cfg["dir"], cfg["bank"])
    bank = json.load(io.open(path, encoding="utf-8"))
    # Count what is left to publish, not what has ever been written. See
    # published_count: with both numbers equal to HARD_CAP this file printed
    # "already at target" and added nothing, three times a day, for weeks.
    done = published_count(key_name, bank)
    start = len(bank) - done

    want = min(HARD_CAP, max(target, start + GROW_PER_RUN))
    if start >= want or len(bank) >= ABSOLUTE_CAP:
        print("%s: %d unused of %d written (%d published), target %d - nothing to add"
              % (key_name, start, len(bank), done, want))
        return 0
    print("%s: %d unused of %d written (%d published), growing to %d unused"
          % (key_name, start, len(bank), done, want))

    seen_titles = set(norm_title(d["title"]) for d in bank)
    seen_shingles = [shingles(d.get("narration", "")) for d in bank]
    others = other_channel_subjects(key_name)
    print("  %d subjects already used on the other channels" % len(others))

    added, attempts = 0, 0
    while len(bank) - done < want and attempts < 12:
        attempts += 1
        # How many are still MISSING from the usable pool. This used to
        # subtract the whole bank, published scripts included - and since
        # every channel has written exactly as many as the cap, it asked
        # for zero scripts, got an empty array, and reported a clean run
        # that added nothing. Four days of refills were spent that way.
        need = min(BATCH, want - (len(bank) - done))
        # Examples from the shape being ASKED FOR, not three random scripts.
        # The first run under the 5-words-a-caption rule rejected every script
        # it generated, for captions of 7 to 10 words - because the three
        # examples in the prompt were old-style scripts at 7.5 words a caption
        # and the model copied them over the instruction. An example outranks
        # a rule, so it has to agree with it.
        def _wpc(d):
            ps = d.get("phrases") or []
            return (sum(len(str(p).split()) for p in ps) / len(ps)) if ps else 99
        fast = [d for d in bank if _wpc(d) < 5.6 and len(d.get("phrases") or []) >= 6]
        pool = fast if len(fast) >= 3 else bank
        examples = json.dumps(random.sample(pool, min(3, len(pool))),
                              ensure_ascii=False, indent=1)
        # Every title the bank already holds that fits in the prompt, not
        # just the newest 160. The largest single waste in a refill run is
        # a script the model wrote well that the duplicate gate then threw
        # away - 40 of about 180 on 13 November - because the title it
        # chose was already in the part of the bank it was never shown.
        # Newest first, since those carry the rules written today, then a
        # spread across the rest.
        recent = [d["title"] for d in bank[-240:]]
        older = [d["title"] for d in bank[:-240]]
        if len(older) > 360:
            older = random.sample(older, 360)
        titles = "\n".join("- " + t for t in recent + older)
        floor, rule = length_rule(key_name)
        global _SPOKEN_FLOOR
        _SPOKEN_FLOOR = floor
        prompt = PROMPT.format(name=cfg["name"], length_rule=rule,
                               brief=cfg["brief"] + search_demand(key_name, bank) + measured_brief(key_name),
                               examples=examples, n=need, titles=titles)
        try:
            items = parse_array(gemini(prompt, gkey))
        except BudgetSpent as e:
            # Stop cleanly and keep what was written. The bank grows again
            # tomorrow; the live app keeps its share of the quota today.
            print("  stopping: %s" % e, flush=True)
            break
        except Exception as e:
            print("  batch failed: %s" % str(e)[:180], flush=True)
            time.sleep(4)
            continue

        for d in items:
            why = valid(d) or off_niche(key_name, d)
            if why:
                print("  reject (%s)" % why, flush=True)
                continue
            if taken_elsewhere(d["title"], others):
                print("  reject (this subject already runs on another channel): %r"
                      % d["title"][:48], flush=True)
                continue
            nt = norm_title(d["title"])
            if nt in seen_titles:
                print("  reject (duplicate title)", flush=True)
                continue
            if too_similar(d.get("narration", ""), seen_shingles):
                print("  reject (too similar to an existing script)", flush=True)
                continue
            d = {"title": d["title"], "tags": [t.lower().lstrip("#") for t in d["tags"]],
                 "img": d["img"], "narration": d["narration"], "phrases": d["phrases"]}
            bank.append(d)
            seen_titles.add(nt)
            seen_shingles.append(shingles(d["narration"]))
            others.append(subject(d["title"]))
            added += 1
        time.sleep(2)

    if added and not dry:
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            json.dumps(bank, ensure_ascii=False, indent=1))
    print("%s: %d -> %d (+%d)%s" % (key_name, start, len(bank), added,
                                    " [dry]" if dry else ""))
    return added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("channels", nargs="*", default=list(CHANNELS),
                    help="which channels to grow (default: all)")
    ap.add_argument("--target", type=int, default=0,
                    help="grow until the bank holds at least this many scripts")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    gkey = (os.environ.get("OWNER_GEMINI_KEY") or "").strip()
    if not gkey:
        print("no OWNER_GEMINI_KEY - nothing to do")
        return 0

    global _cap
    picked = [k for k in (a.channels or list(CHANNELS)) if k in CHANNELS]
    for k in (a.channels or []):
        if k not in CHANNELS:
            print("unknown channel:", k)

    # Share the budget evenly. Without this the first channel can spend the whole
    # allowance and the other two never grow at all.
    share = max(1, REQUEST_BUDGET // max(1, len(picked)))
    total = 0
    for n, k in enumerate(picked):
        _cap = share * (n + 1)
        try:
            total += grow(k, a.target, a.dry, gkey)
        except Exception as e:
            print("%s FAILED: %s" % (k, str(e)[:200]), flush=True)
    print("TOTAL ADDED %d (budget %d requests)" % (total, REQUEST_BUDGET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
