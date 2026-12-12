#!/usr/bin/env python
"""
Download the tracks listed in _library\\music\\sources.txt into the shared
library, so every project can reach them.

    python get_music.py

One URL per line. Lines starting with # are ignored. Files already present are
skipped, so running it twice costs nothing.
"""

import os
import subprocess
import sys
import urllib.parse

import paths

ROOT = paths.ROOT
LIBRARY = os.path.join(ROOT, "_library")

TEMPLATE = """# Sounds for ShortsFactory  ({KIND})
# =====================================
#
# One link per line, save, then press "7 - Download music.bat".
# The files land in _library\\{KIND} and every project uses them automatically.
#
# The link has to point DIRECTLY at the audio file (ending in .mp3 or
# .wav). A link to a web page does not work.
#
# Where to find free music:
#
#   pixabay.com/music          no attribution, direct download after signup
#   incompetech.com            free, but REQUIRES credit in the description
#   freemusicarchive.org       licence differs track by track - check it
#   uppbeat.io                 free with an account, some tracks need credit
#
# Check the licence before you publish. On TikTok and Reels, music with the
# wrong licence can get your audio muted or the clip blocked.
#
# Example (delete the # to switch it on):
# https://example.com/music/track.mp3
"""


def fetch(kind):
    folder = os.path.join(LIBRARY, kind)
    sources = os.path.join(folder, "sources.txt")
    os.makedirs(folder, exist_ok=True)
    if not os.path.isfile(sources):
        with open(sources, "w", encoding="utf-8") as handle:
            handle.write(TEMPLATE.replace("{KIND}", kind))
        print("Created the source list for %s:" % kind)
        print("  " + sources)
        return

    print("[%s]" % kind)
    with open(sources, encoding="utf-8") as handle:
        urls = [line.strip() for line in handle
                if line.strip() and not line.strip().startswith("#")]

    if not urls:
        print("  no links yet - add some in %s" % sources)
        return

    got, skipped, failed = 0, 0, 0
    for url in urls:
        name = os.path.basename(urllib.parse.urlparse(url).path) or "track.mp3"
        name = urllib.parse.unquote(name)
        if not name.lower().endswith((".mp3", ".wav", ".m4a", ".aac", ".flac")):
            name += ".mp3"
        target = os.path.join(folder, name)
        if os.path.isfile(target):
            print("  already there: " + name)
            skipped += 1
            continue
        print("  descarc: " + name)
        try:
            done = subprocess.run(
                ["curl", "-L", "--fail", "--silent", "--show-error",
                 "--max-time", "300", "-o", target, url],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=360)
        except Exception as error:
            print("     failed: %s" % error)
            failed += 1
            continue
        if done.returncode != 0 or not os.path.isfile(target) or os.path.getsize(target) < 10000:
            if os.path.isfile(target):
                os.remove(target)
            print("     failed: %s" % (done.stderr.strip() or "dead link, or a web page"))
            failed += 1
            continue
        got += 1

    print("  downloaded %d, skipped %d, failed %d" % (got, skipped, failed))


def main():
    for kind in ("music", "sfx"):
        fetch(kind)
        print()
    print("Biblioteca: " + LIBRARY)


if __name__ == "__main__":
    main()
