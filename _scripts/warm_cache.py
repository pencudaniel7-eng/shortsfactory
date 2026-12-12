#!/usr/bin/env python
"""
warm_cache.py - measure every shared file once, so no build ever waits for it.

Starting ffprobe.exe costs about a second on this machine, so the first build
after a batch of new sounds or clips pays for all of them. Running this once
after buttons 7, 8 and 9 moves that wait out of the build.

    python warm_cache.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from media_cache import media_seconds, flush, stats

import paths

ROOT = paths.ROOT
AUDIO_EXT = (".wav", ".mp3", ".aac", ".m4a", ".flac")
VIDEO_EXT = (".mp4", ".mov", ".mxf", ".webm", ".m4v", ".avi")

FOLDERS = [
    (os.path.join(ROOT, "_library", "sfx"), AUDIO_EXT),
    (os.path.join(ROOT, "_library", "music"), AUDIO_EXT),
    (os.path.join(ROOT, "Clips", "temp_pexels"), VIDEO_EXT),
    (os.path.join(ROOT, "Clips", "screen_recordings"), VIDEO_EXT),
]


def main():
    started = time.time()
    before = stats()[0]
    for folder, extensions in FOLDERS:
        if not os.path.isdir(folder):
            continue
        paths = [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                 if n.lower().endswith(extensions)]
        print("%s: %d files" % (os.path.basename(folder), len(paths)))
        sys.stdout.flush()
        for path in paths:
            media_seconds(path)
        flush()
    known, probed = stats()
    print("\nMeasured now: %d. Cached: %d. Total: %.0fs."
          % (probed, known, time.time() - started))
    print("Builds no longer wait on ffprobe for these files.")


if __name__ == "__main__":
    main()
