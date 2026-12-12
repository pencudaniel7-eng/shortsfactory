#!/usr/bin/env python
"""
get_clips_by_keyword.py - b-roll from Pexels, on the words you choose.

    python get_clips_by_keyword.py                      asks you
    python get_clips_by_keyword.py mall                 8 clips about malls
    python get_clips_by_keyword.py mall 20              20 of them
    python get_clips_by_keyword.py "mall, shopping" 20  20 for each word

One to five words per run. Each word is its own search, so "gym, running,
treadmill" brings back three different sets of clips. More than five in one
go and the pool fills with things only loosely related to any single video.

Clips land in the shared pool (Clips\\temp_pexels) and are tagged and measured
on the way in, so the next build can already match them to what the voice is
saying.

A free key from pexels.com/api goes in _library\\pexels_key.txt.

Nothing is filtered by topic: if you ask for "wedding", you get weddings.
"""

import json
import os
import re
import subprocess
import sys
import urllib.parse

import net
import paths

ROOT = paths.ROOT
CLIPS = os.path.join(ROOT, "Clips", "temp_pexels")
KEY_FILE = os.path.join(ROOT, "_library", "pexels_key.txt")
LEDGER = os.path.join(CLIPS, "_downloaded.json")

MIN_WORDS = 1
MAX_WORDS = 5

DEFAULT_PER_WORD = 8

# Pexels pages out at 80 per request, and asking for more than we can use
# just burns the rate limit
MAX_PER_WORD = 80

MIN_SECONDS = 3
MAX_SECONDS = 60


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def ask(prompt):
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def split_words(text):
    """'mall, shopping centre; retail' -> three searches."""
    parts = re.split(r"[,;/]+", text or "")
    return [p.strip() for p in parts if p.strip()]


def check_count(words):
    """An empty string when the list is usable, otherwise what is wrong."""
    if len(words) < MIN_WORDS:
        return "Type at least %d word." % MIN_WORDS
    if len(words) > MAX_WORDS:
        return ("That is %d words - the limit is %d per run. Pick the %d that "
                "matter most; you can run it again for the rest."
                % (len(words), MAX_WORDS, MAX_WORDS))
    return ""


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower())[:28].strip("-") or "clip"


# ------------------------------------------------------------------ Pexels


def read_key():
    if not os.path.isfile(KEY_FILE):
        os.makedirs(os.path.dirname(KEY_FILE), exist_ok=True)
        with open(KEY_FILE, "w", encoding="utf-8") as handle:
            handle.write("# Put the key from pexels.com/api here, on a single line.\n")
        say("Created " + KEY_FILE)
        say("Get a free key at pexels.com/api and put it there.")
        return None
    with open(KEY_FILE, encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    say("The key is missing from " + KEY_FILE)
    say("Get a free key at pexels.com/api and put it on a line of its own.")
    return None


def api(url, key):
    try:
        # the key goes through stdin, never the command line - see net.py
        done = net.request(["-sL", "--fail", "--max-time", "60", url],
                           headers=["Authorization: " + key],
                           timeout=90, text=True)
    except Exception as error:
        say("  request failed: %s" % error)
        return None
    if done.returncode != 0:
        say("  request failed: %s" % (done.stderr.strip() or "code %d" % done.returncode))
        return None
    try:
        return json.loads(done.stdout)
    except ValueError:
        return None


def best_file(video):
    """Prefer a vertical file, the biggest one that is not oversized."""
    files = video.get("video_files") or []
    vertical = [f for f in files if (f.get("height") or 0) > (f.get("width") or 0)]
    pool = vertical or files
    pool = [f for f in pool if (f.get("width") or 0) <= 4096]
    if not pool:
        return None
    return sorted(pool, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0))[-1]


def known_ids():
    """
    Every Pexels id already on disk. The same clip turns up under several
    search words, so matching on file name alone would download it twice.
    """
    ids = set()
    if os.path.isdir(CLIPS):
        for name in os.listdir(CLIPS):
            found = re.search(r"(\d{4,})\.[a-zA-Z0-9]+$", name)
            if found:
                ids.add(found.group(1))
    if os.path.isfile(LEDGER):
        try:
            with open(LEDGER, encoding="utf-8") as handle:
                ids.update(str(key) for key in json.load(handle))
        except (ValueError, OSError):
            pass
    return ids


def remember(video_id, query, name):
    entries = {}
    if os.path.isfile(LEDGER):
        try:
            with open(LEDGER, encoding="utf-8") as handle:
                entries = json.load(handle)
        except (ValueError, OSError):
            entries = {}
    entries[str(video_id)] = {"query": query, "file": name}
    try:
        with open(LEDGER, "w", encoding="utf-8") as handle:
            json.dump(entries, handle, indent=1, ensure_ascii=False)
    except OSError:
        pass


def download(url, target):
    try:
        done = net.request(["-sL", "--fail", "--max-time", "600",
                            "-o", target, url], timeout=660, text=True)
    except Exception:
        return False
    if done.returncode != 0 or not os.path.isfile(target) or os.path.getsize(target) < 100000:
        if os.path.isfile(target):
            os.remove(target)
        return False
    return True


# -------------------------------------------------------------------- work


def fetch(word, wanted, have, key):
    """Download up to `wanted` clips for one search word. Returns how many."""
    say()
    say("[%s]" % word)

    taken = 0
    page = 1

    while taken < wanted and page <= 4:
        url = ("https://api.pexels.com/videos/search?query=%s&orientation=portrait"
               "&per_page=%d&page=%d"
               % (urllib.parse.quote(word), min(MAX_PER_WORD, wanted * 2 + 10), page))
        payload = api(url, key)
        if not payload:
            break

        videos = payload.get("videos") or []
        if not videos:
            if page == 1:
                say("  nothing came back for that word")
            break

        for video in videos:
            if taken >= wanted:
                break
            video_id = str(video.get("id") or "")
            if not video_id or video_id in have:
                continue
            seconds = video.get("duration") or 0
            if not (MIN_SECONDS <= seconds <= MAX_SECONDS):
                continue
            chosen = best_file(video)
            if not chosen:
                continue
            name = "pexels-%s-%s.mp4" % (slug(word), video_id)
            if download(chosen.get("link"), os.path.join(CLIPS, name)):
                say("  %-52s %2ds  %dx%d" % (name, seconds,
                                             chosen.get("width") or 0,
                                             chosen.get("height") or 0))
                have.add(video_id)
                remember(video_id, word, name)
                taken += 1

        page += 1

    if taken < wanted:
        say("  got %d of the %d asked for - Pexels ran out of vertical clips"
            % (taken, wanted))
    else:
        say("  %d clips" % taken)
    return taken


def tag_and_measure():
    """
    A clip nobody has described cannot be matched to a sentence, and an
    unmeasured one makes the build wait on ffprobe mid-edit.
    """
    say()
    say("Tagging and measuring what is new...")
    here = os.path.dirname(os.path.abspath(__file__))
    for script in ("tag_clips.py", "warm_cache.py"):
        try:
            done = subprocess.run([sys.executable, os.path.join(here, script)],
                                  capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=3600)
            for line in (done.stdout or "").strip().splitlines()[-2:]:
                say("  " + line.strip())
        except Exception as error:
            say("  %s failed: %s" % (script, error))


def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    numbers = [a for a in args if a.strip().isdigit()]
    words_from_args = [a for a in args if not a.strip().isdigit()]

    if words_from_args:
        words = []
        for chunk in words_from_args:
            words.extend(split_words(chunk))
        problem = check_count(words)
        if problem:
            say(problem)
            return 1
    else:
        say()
        say("=" * 62)
        say("  B-ROLL ON YOUR OWN WORDS  -  %d to %d words" % (MIN_WORDS, MAX_WORDS))
        say("=" * 62)
        say("  What should the clips show? Separate them with commas.")
        say()
        say("  examples:  mall")
        say("             gym, running, treadmill")
        say("             coffee shop, barista, espresso, latte art, cafe")
        say()
        while True:
            words = split_words(ask("  words: "))
            if not words:
                say("  Nothing typed. Stopping.")
                return 1
            problem = check_count(words)
            if not problem:
                break
            say("  " + problem)

    if numbers:
        per_word = int(numbers[0])
    else:
        typed = ask("  how many per word (Enter = %d): " % DEFAULT_PER_WORD)
        per_word = int(typed) if typed.isdigit() else DEFAULT_PER_WORD
    per_word = max(1, min(MAX_PER_WORD, per_word))

    key = read_key()
    if not key:
        return 1

    os.makedirs(CLIPS, exist_ok=True)
    have = known_ids()

    say()
    say("%d search word(s), %d clips each, %d already in the pool"
        % (len(words), per_word, len(have)))

    got = 0
    for word in words:
        got += fetch(word, per_word, have, key)

    say()
    say("=" * 62)
    say("  %d new clips in %s" % (got, CLIPS))
    say("=" * 62)
    say("  Pexels licence: free, commercial use included, no attribution.")

    if got:
        tag_and_measure()
        say()
        say("  Now press 4 (plan the shots) then 5 (build), and the edit")
        say("  will pull from these.")
    say()
    return 0


if __name__ == "__main__":
    sys.exit(main())
