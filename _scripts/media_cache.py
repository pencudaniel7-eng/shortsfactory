"""
media_cache.py - durations, remembered between builds.

ffprobe.exe from the full ffmpeg build is 242 MB, and Windows spends about a
second mapping and scanning it every time it starts - `ffprobe -version`, which
reads no media at all, costs the same second as probing a file. A build asked
for roughly 195 durations, so more than three minutes of every run was one
executable starting over and over.

A file's duration does not change unless the file does, so the answers are kept
on disk and checked against size and modification time. The first run after new
sounds are added pays for those; every run after that pays nothing.
"""

import atexit
import json
import os
import subprocess

import paths

ROOT = paths.ROOT
CACHE_FILE = os.path.join(ROOT, "_library", "_durations.json")

FFPROBE = paths.ffprobe()

_entries = None
_dirty = False
_probes = 0


def _load():
    global _entries
    if _entries is None:
        try:
            with open(CACHE_FILE, encoding="utf-8") as handle:
                loaded = json.load(handle)
            _entries = loaded if isinstance(loaded, dict) else {}
        except Exception:
            _entries = {}
    return _entries


def _probe(path):
    global _probes
    _probes += 1
    try:
        out = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout.strip()
        return float(out)
    except Exception:
        return 0.0


def media_seconds(path):
    """Length in seconds, from the cache when the file has not moved on."""
    try:
        stat = os.stat(path)
    except OSError:
        return 0.0
    entries = _load()
    key = os.path.normcase(os.path.abspath(path))
    hit = entries.get(key)
    if (isinstance(hit, list) and len(hit) == 3
            and hit[0] == stat.st_mtime_ns and hit[1] == stat.st_size):
        return hit[2]
    seconds = _probe(path)
    # a zero means ffprobe failed or the file is broken; leave it uncached so a
    # transient failure does not stick to the file forever
    if seconds > 0:
        global _dirty
        entries[key] = [stat.st_mtime_ns, stat.st_size, seconds]
        _dirty = True
    return seconds


def flush():
    """Write the cache back, replacing it in one move so a crash cannot eat it."""
    global _dirty
    if not _dirty or _entries is None:
        return
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        temporary = CACHE_FILE + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(_entries, handle)
        os.replace(temporary, CACHE_FILE)
        _dirty = False
    except Exception:
        pass


def stats():
    """(files known, durations probed this run) - for the build summary."""
    return len(_load()), _probes


atexit.register(flush)
