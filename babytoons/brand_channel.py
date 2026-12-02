# -*- coding: utf-8 -*-
"""Dress the LuluLand Baby channel page, and draw the pictures it needs.

    python babytoons/brand_channel.py --check
    python babytoons/brand_channel.py --apply

A parent arrives from a video with about two seconds of patience and one
question: is this for my child, and is it safe. The channel page answers that
or it does not, and an empty one answers it badly - it is also the text
YouTube reads to decide who to suggest the channel to.

What this sets through the API:

    the description, the keywords, and the banner

What it CANNOT set, because the Data API has never allowed it: the profile
picture. So it draws one and leaves it as a file - that one is two taps in
YouTube Studio and it is the only part of this that is Fatema's to do.

Everything drawn here uses the same shapes as the videos, so the page and the
channel look like the same place.
"""
import argparse
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import draw as D  # noqa: E402
import sensory as SEN  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
TOKEN_URL = "https://faru-pwa.vercel.app/api/yt-token"

DESCRIPTION = (
    "Bright, gentle videos for babies and toddlers.\n\n"
    "LuluLand Baby is colours, counting, shapes and animal sounds - one "
    "thing at a time, in big friendly shapes, with a little voice that says "
    "it slowly and a bunny who claps when your little one gets it right.\n\n"
    "Made for the age where everything is new: high contrast for small eyes, "
    "one idea per video, and the same friendly faces every time so it feels "
    "like somewhere they know.\n\n"
    "Everything here is made by us - our own characters, our own music. No "
    "copyrighted characters and no copyrighted songs, ever.\n\n"
    "New videos every day."
)

KEYWORDS = ("baby toddler kids learning preschool educational nursery "
            "\"baby songs\" \"learn colours\" \"learn colors\" counting "
            "\"animal sounds\" shapes \"toddler learning\" \"baby sensory\" "
            "\"videos for babies\" \"learning for toddlers\" lululand")


def _open(req, timeout=180):
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        raise RuntimeError("%s -> %s" % (req.full_url.split("?")[0],
                                         e.read().decode("utf-8", "replace")[:300]))


def access_token():
    rt = (os.environ.get("YT_REFRESH_TOKEN_BABY") or "").strip()
    if not rt:
        raise RuntimeError("YT_REFRESH_TOKEN_BABY is not set")
    body = urllib.parse.urlencode({"refresh_token": rt}).encode()
    with _open(urllib.request.Request(TOKEN_URL, data=body)) as r:
        return json.load(r)["access_token"]


def get(url, tok):
    with _open(urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})) as r:
        return json.load(r)


def send(url, tok, body, method="PUT"):
    with _open(urllib.request.Request(
            url, data=json.dumps(body).encode(), method=method,
            headers={"Authorization": "Bearer " + tok,
                     "Content-Type": "application/json; charset=UTF-8"})) as r:
        return json.load(r)


# ------------------------------------------------------------------ pictures
def font(size):
    for p in (r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\comicbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_avatar(path, size=800):
    """The profile picture: the sun face from every video, on its own."""
    img = Image.new("RGB", (size, size), (255, 214, 64))
    d = ImageDraw.Draw(img)
    cx = cy = size / 2.0
    d.ellipse([0, 0, size, size], fill=(255, 206, 54))
    r = size * 0.33
    import math
    for i in range(14):
        a = 2 * math.pi * i / 14
        d.line([cx + math.cos(a) * r * 1.12, cy + math.sin(a) * r * 1.12,
                cx + math.cos(a) * r * 1.52, cy + math.sin(a) * r * 1.52],
               fill=(255, 236, 150), width=int(size * 0.045))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 232, 110),
              outline=(54, 46, 62), width=int(size * 0.028))
    for sx in (-1, 1):
        ex = cx + sx * r * 0.42
        d.ellipse([ex - r * 0.17, cy - r * 0.30, ex + r * 0.17, cy + r * 0.04],
                  fill=(255, 255, 255))
        d.ellipse([ex - r * 0.10, cy - r * 0.22, ex + r * 0.10, cy - r * 0.02],
                  fill=(54, 46, 62))
    for sx in (-1, 1):
        d.ellipse([cx + sx * r * 0.74 - r * 0.15, cy + r * 0.04,
                   cx + sx * r * 0.74 + r * 0.15, cy + r * 0.26],
                  fill=(255, 150, 170))
    d.arc([cx - r * 0.36, cy + r * 0.02, cx + r * 0.36, cy + r * 0.46],
          start=15, end=165, fill=(54, 46, 62), width=int(size * 0.026))
    img.save(path)
    return path


def draw_banner(path, w=2048, h=1152):
    """The banner. Everything that matters lives in the middle 1235x338,
    because that is all a phone shows - the rest is only ever seen on a TV."""
    img = Image.new("RGB", (w, h), (12, 12, 22))
    d = ImageDraw.Draw(img)
    for i in range(0, h, 6):
        k = i / float(h)
        d.rectangle([0, i, w, i + 6],
                    fill=(int(18 + 30 * k), int(20 + 26 * k), int(46 + 60 * k)))
    cx = w / 2.0
    # Everything lives inside the strip every device shows: 1235x338 centred,
    # which on a 2048x1152 banner is y 407 to 745. The first version put the
    # title and the shapes at the same height and the words sat on top of the
    # faces.
    top = (h - 338) / 2.0
    f = font(100)
    t = "LuluLand Baby"
    tw = d.textlength(t, font=f)
    ty = top + 4
    for dx in (-6, 0, 6):
        for dy in (-6, 0, 6):
            if dx or dy:
                d.text((cx - tw / 2 + dx, ty + dy), t, font=f, fill=(12, 12, 22))
    d.text((cx - tw / 2, ty), t, font=f, fill=(255, 255, 255))

    # the dancing shapes, in their own band under the title
    sy = top + 205
    for i, col in enumerate(SEN.POP[:7]):
        x = cx - 450 + i * 150
        SEN.shape(d, i % 5, x, sy + (12 if i % 2 else -12), 46, col, 0.3 * i, 0.6)

    f2 = font(44)
    s2 = "colours  -  counting  -  shapes  -  animal sounds"
    sw = d.textlength(s2, font=f2)
    d.text((cx - sw / 2, top + 282), s2, font=f2, fill=(255, 226, 120))
    img.save(path)
    return path


def upload_banner(path, tok):
    blob = open(path, "rb").read()
    req = urllib.request.Request(
        UPLOAD + "/channelBanners/insert?uploadType=media",
        data=blob, method="POST",
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": "image/png",
                 "Content-Length": str(len(blob))})
    with _open(req, 300) as r:
        return json.load(r)["url"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--expect", default="LuluLand Baby")
    a = ap.parse_args()

    avatar = os.path.join(HERE, "channel_avatar.png")
    banner = os.path.join(HERE, "channel_banner.png")
    draw_avatar(avatar)
    draw_banner(banner)
    print("drew %s" % os.path.basename(avatar))
    print("drew %s" % os.path.basename(banner))

    tok = access_token()
    ch = get(API + "/channels?part=snippet,brandingSettings&mine=true", tok)
    if not ch.get("items"):
        print("no channel on this token")
        return 1
    c = ch["items"][0]
    name = c["snippet"]["title"]
    print("channel: %s" % name)
    if a.expect and a.expect.lower() not in name.lower():
        print("REFUSING: expected %r and this token is %r. A wrong token "
              "changes the wrong channel and nothing says so." % (a.expect, name))
        return 1

    branding = c.get("brandingSettings") or {}
    chan = branding.setdefault("channel", {})
    print("  description : %s"
          % ("set (%d chars)" % len(chan.get("description") or "")
             if chan.get("description") else "EMPTY"))
    print("  keywords    : %s" % ("set" if chan.get("keywords") else "EMPTY"))
    print("  banner      : %s"
          % ("set" if (branding.get("image") or {}).get("bannerExternalUrl") else "EMPTY"))
    if not a.apply:
        print("\n--check only. Run with --apply to write them.")
        return 0

    url = upload_banner(banner, tok)
    branding.setdefault("image", {})["bannerExternalUrl"] = url
    chan["description"] = DESCRIPTION
    chan["keywords"] = KEYWORDS
    # channels.update REPLACES the whole brandingSettings object, so this has
    # to send back everything it was given, not only the parts it changed.
    send(API + "/channels?part=brandingSettings", tok,
         {"id": c["id"], "brandingSettings": branding})
    print("\nDESCRIPTION, KEYWORDS and BANNER set on %s" % name)
    print("The profile picture cannot be set through the API - it never has "
          "been. It is drawn at:\n  %s" % avatar)
    return 0


if __name__ == "__main__":
    sys.exit(main())
