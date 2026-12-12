#!/usr/bin/env python
"""
Fill _library\\sfx with sound effects from Mixkit.

Mixkit's sound effects are free for commercial use and need no attribution,
and the site serves the files from a plain URL, so no account or key is needed.

    python get_mixkit_sfx.py            # the default categories
    python get_mixkit_sfx.py whoosh 8   # one category, 8 files

Files already in the library are skipped, so re-running is cheap.
"""

import os
import re
import subprocess
import sys
import time

import paths
import net

ROOT = paths.ROOT
SFX = os.path.join(ROOT, "_library", "sfx")

# category on Mixkit -> how many to keep, and the prefix for the file name
CATEGORIES = [
    ("whoosh", 10, "whoosh"),
    ("transition", 8, "transition"),
    ("click", 6, "click"),
    ("notification", 6, "notification"),
    ("error", 5, "error"),
    ("keyboard", 5, "keyboard"),
    ("impact", 8, "impact"),
    ("swoosh", 6, "swoosh"),
    ("beep", 5, "beep"),
    ("alarm", 4, "alarm"),
    ("bell", 4, "bell"),
    ("pop", 5, "pop"),
    ("glitch", 5, "glitch"),
    ("riser", 5, "riser"),
    ("technology", 6, "tech"),
]

# free-stock-music tags that suit a tech / security channel
MUSIC_TAGS = [
    ("technology", 6, "tech"),
    ("corporate", 5, "corporate"),
    ("electronic", 5, "electronic"),
    ("ambient", 5, "ambient"),
    ("upbeat", 5, "upbeat"),
    ("suspense", 4, "suspense"),
]

AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def say(message=""):
    print(message)
    sys.stdout.flush()


def fetch_page(category, kind="sfx"):
    if kind == "music":
        url = "https://mixkit.co/free-stock-music/tag/%s/" % category
    else:
        url = "https://mixkit.co/free-sound-effects/%s/" % category
    try:
        done = subprocess.run(["curl", "-sL", "-A", AGENT, "--max-time", "60", url],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    except Exception as error:
        say("  could not open %s: %s" % (url, error))
        return ""
    return done.stdout or ""


def entries(html):
    """Pair every preview mp3 with the closest human-readable title."""
    found, seen = [], set()
    for match in re.finditer(r'https://assets\.mixkit\.co/[^"\']+?\.(?:mp3|wav)', html):
        url = match.group(0)
        if url in seen:
            continue
        seen.add(url)
        window = html[max(0, match.start() - 1200):match.start()]
        titles = re.findall(r'title="([^"]{4,60})"', window) or \
            re.findall(r'alt="([^"]{4,60})"', window)
        title = titles[-1] if titles else ""
        found.append((title, url))
    return found


def safe_name(prefix, title, url, index):
    base = re.sub(r"[^a-zA-Z0-9]+", "-", (title or "").lower()).strip("-")
    base = re.sub(r"^(sound-effect|sfx)-", "", base)[:40].strip("-")
    if not base:
        base = re.sub(r"[^0-9]", "", url.split("/")[-1]) or str(index)
    return "mixkit-%s-%s.mp3" % (prefix, base)


def download(url, target):
    try:
        done = net.request(["-sL", "--fail", "-A", AGENT, "--max-time", "120",
                            "-o", target, url], timeout=150, text=True)
    except Exception:
        return False
    if done.returncode != 0 or not os.path.isfile(target) or os.path.getsize(target) < 5000:
        if os.path.isfile(target):
            os.remove(target)
        return False
    return True


MUSIC = os.path.join(ROOT, "_library", "music")


def main():
    music_mode = "--music" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    target = MUSIC if music_mode else SFX
    os.makedirs(target, exist_ok=True)

    if args:
        wanted = [(args[0], int(args[1]) if len(args) > 1 else 6, args[0])]
    else:
        wanted = MUSIC_TAGS if music_mode else CATEGORIES

    say("Downloading %s into %s" % ("muzica" if music_mode else "effects", target))
    say()
    total = 0
    for category, count, prefix in wanted:
        say("[%s]" % category)
        html = fetch_page(category, "music" if music_mode else "sfx")
        if not html:
            continue
        found = entries(html)
        if not found:
            say("  nothing found - the page may have changed")
            continue
        taken = 0
        for index, (title, url) in enumerate(found):
            if taken >= count:
                break
            name = safe_name(prefix, title, url, index)
            if music_mode:
                name = name.replace("mixkit-", "mixkit-music-", 1)
            destination = os.path.join(target, name)
            if os.path.isfile(destination):
                taken += 1
                continue
            if download(url, destination):
                say("  %s" % os.path.basename(destination))
                taken += 1
                total += 1
            time.sleep(0.2)
        say("  %d in the library" % taken)
    say()
    say("Downloaded now: %d. Library: %s" % (total, target))
    say("Mixkit licence: free, commercial use included, no attribution.")


if __name__ == "__main__":
    main()
