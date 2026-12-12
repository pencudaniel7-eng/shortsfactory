#!/usr/bin/env python
"""
tag_clips.py - work out what each clip in the pool actually shows.

    python tag_clips.py           eticheteaza ce nu are eticheta
    python tag_clips.py --all     rebuilds the tags for everything

Pexels returns an empty `tags` list and no `alt` text, but the page URL carries
a written description - /video/a-programmer-working-on-a-laptop-computer-13522186/
- and that is the only honest label the clip has. Those words, plus the search
term that found it and anything readable in the file name, go into

    Clips\\temp_pexels\\_tags.json

which is what the builder matches captions against. Without it the shot list is
a shuffle: nine clips drawn at random, whatever the voice happens to be saying.
"""

import json
import net
import os
import re
import subprocess
import sys

import paths

ROOT = paths.ROOT
CLIPS = os.path.join(ROOT, "Clips", "temp_pexels")
SCREENS = os.path.join(ROOT, "Clips", "screen_recordings")
KEY_FILE = os.path.join(ROOT, "_library", "pexels_key.txt")
TAGS = os.path.join(CLIPS, "_tags.json")
LEDGER = os.path.join(CLIPS, "_downloaded.json")

VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")

# words that describe nothing about what is on screen
STOPWORDS = {
    "a", "an", "the", "of", "on", "in", "at", "to", "and", "or", "with", "for",
    "from", "by", "is", "are", "his", "her", "its", "their", "this", "that",
    "free", "stock", "video", "footage", "royalty", "clip", "hd", "uhd", "4k",
    "fps", "person", "people", "man", "woman", "guy", "shot", "view", "close",
    "up", "background", "using", "while", "over", "into", "out",
}


def say(message=""):
    print(message)
    sys.stdout.flush()


def read_key():
    if not os.path.isfile(KEY_FILE):
        return None
    with open(KEY_FILE, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    return None


def words_from(text):
    parts = re.split(r"[^A-Za-z]+", (text or "").lower())
    return [p for p in parts if len(p) > 2 and p not in STOPWORDS]


def pexels_id(name):
    """Pexels puts the id at the end of the file name, before the extension."""
    found = re.search(r"(\d{5,})[^\d]*\.[a-zA-Z0-9]+$", name)
    if found:
        return found.group(1)
    found = re.search(r"^(\d{5,})_", name)
    return found.group(1) if found else None


def fetch_slug(video_id, key):
    try:
        # the key goes through stdin, not the command line - see net.py
        done = net.request(
            ["-sL", "--fail", "--max-time", "40",
             "https://api.pexels.com/videos/videos/" + video_id],
            headers=["Authorization: " + key], timeout=60, text=True)
        if done.returncode != 0:
            return None
        data = json.loads(done.stdout)
    except Exception:
        return None
    url = data.get("url") or ""
    # .../video/a-programmer-working-on-a-laptop-computer-13522186/
    slug = re.sub(r"^https?://[^/]+/video/", "", url).strip("/")
    slug = re.sub(r"-\d+$", "", slug)
    return slug.replace("-", " ") if slug else None


def load(path):
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        except (ValueError, OSError):
            pass
    return {}


ASIDE = os.path.join(ROOT, "Clips", "_aside")


def prune(dry):
    """
    Which clips have no business in your videos. The pool fills up through
    search words, and a search can bring back something that only shares a word
    with what you meant - so the tags get read again here, against the
    off_topic words in _library\footage_vocab.json. With that list empty,
    nothing is ever moved.
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from footage_match import load_vocab

    vocab = load_vocab()
    wanted = set(vocab.get("on_topic") or [])
    for concept in (vocab.get("concepts") or {}).values():
        wanted.update(concept.get("see") or [])
    junk = set(vocab.get("off_topic") or [])

    tags = load(TAGS)
    if not tags:
        say("There is no _tags.json - run without --clean first.")
        return

    flagged = []
    for name, entry in sorted(tags.items()):
        if entry.get("folder") == "screen":
            continue
        words = set(entry.get("words") or [])
        if not words:
            continue                      # unlabelled: leave it, might be fine
        bad = words & junk
        if not bad:
            continue     # nothing wrong with it; an unfamiliar slug is not a crime
        good = len(words & wanted) + 0.5 * len(set(entry.get("query") or []) & wanted)
        score = good - 2 * len(bad)
        if score < 0:
            flagged.append((score, name, sorted(bad), good))

    if not flagged:
        say("Nothing to remove, the pool is clean.")
        return

    say("Clips that look like they do not belong here (%d):" % len(flagged))
    for score, name, bad, good in sorted(flagged):
        say("  [%+.1f] %-44s  off-topic: %s" % (score, name[:44], ", ".join(bad)))
    if dry:
        say("\n--dry: nothing moved. Drop --dry to send them to Clips\\_aside.")
        return

    os.makedirs(ASIDE, exist_ok=True)
    moved = 0
    for _score, name, _bad, _good in flagged:
        source = os.path.join(CLIPS, name)
        target = os.path.join(ASIDE, name)
        if not os.path.isfile(source) or os.path.exists(target):
            continue
        try:
            os.replace(source, target)
            tags.pop(name, None)
            moved += 1
        except OSError as error:
            say("  could not move %s: %s" % (name, error))
    with open(TAGS, "w", encoding="utf-8") as handle:
        json.dump(tags, handle, indent=1, ensure_ascii=False)
    say("\nMoved %d clips to %s. Nothing deleted - you can put them back." % (moved, ASIDE))


def main():
    redo = "--all" in sys.argv
    if "--clean" in sys.argv:
        prune("--dry" in sys.argv)
        return
    key = read_key()
    tags = {} if redo else load(TAGS)
    ledger = load(LEDGER)
    by_id = {str(k): v for k, v in ledger.items()}

    folders = [CLIPS] + ([SCREENS] if os.path.isdir(SCREENS) else [])
    names = []
    for folder in folders:
        for name in sorted(os.listdir(folder)):
            if name.lower().endswith(VIDEO_EXT):
                names.append((folder, name))

    say("%d clips, %d already tagged" % (len(names), len(tags)))
    fetched, local = 0, 0
    for folder, name in names:
        if name in tags and not redo:
            continue
        video_id = pexels_id(name)
        # The search term is NOT a description. A clip found by "network
        # cables" carries those words whether it shows a patch panel or a cable
        # car, so the term is kept apart from what the clip actually shows and
        # counts for much less when matching.
        query = words_from(by_id.get(video_id, {}).get("query") or "")

        slug = fetch_slug(video_id, key) if (video_id and key) else None
        if slug:
            fetched += 1
        else:
            # nothing from Pexels: fall back to whatever the name spells out
            readable = re.sub(r"\d+", " ", os.path.splitext(name)[0])
            slug = re.sub(r"[_\-]+", " ", readable)
            if len(re.sub(r"[^A-Za-z]", "", slug)) > 6:
                local += 1
            else:
                slug = ""

        words = []
        for word in words_from(slug):
            if word not in words:
                words.append(word)
        tags[name] = {
            "id": video_id or "",
            "words": words,
            "query": [w for w in query if w not in words],
            "folder": "screen" if folder == SCREENS else "pool",
        }
        if len(tags) % 25 == 0:
            with open(TAGS, "w", encoding="utf-8") as handle:
                json.dump(tags, handle, indent=1, ensure_ascii=False)

    with open(TAGS, "w", encoding="utf-8") as handle:
        json.dump(tags, handle, indent=1, ensure_ascii=False)

    empty = [n for n, v in tags.items() if not v.get("words")]
    say("Tagged %d clips (%d asked of Pexels, %d from the file name)."
        % (len(tags), fetched, local))
    if empty:
        say("With no tags at all: %d. You can name them yourself in _tags.json." % len(empty))
        for name in empty[:8]:
            say("   " + name)
    say("Wrote " + TAGS)


if __name__ == "__main__":
    main()
