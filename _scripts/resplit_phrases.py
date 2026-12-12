#!/usr/bin/env python
"""
Rebuild the _PHRASES.srt files with shorter captions, using the word-level
timings that are already on disk. No transcription, no API, no credits.

    python resplit_phrases.py            # 2 words per caption, every project
    python resplit_phrases.py 3          # 3 words per caption
    python resplit_phrases.py 2 17       # only project 17
"""

import io
import os
import re
import sys

import paths

ROOT = paths.ROOT
MAX_GAP = 0.35          # a pause longer than this always breaks the caption


def say(message=""):
    print(message)
    sys.stdout.flush()


def read_words(path):
    raw = io.open(path, "rb").read()
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        return []
    entries = []
    for block in text.replace("\r\n", "\n").strip().split("\n\n"):
        lines = [line for line in block.split("\n") if line.strip()]
        if len(lines) < 3:
            continue
        stamps = re.match(
            r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lines[1])
        if not stamps:
            continue
        n = [int(v) for v in stamps.groups()]
        entries.append({
            "start": n[0] * 3600 + n[1] * 60 + n[2] + n[3] / 1000.0,
            "end": n[4] * 3600 + n[5] * 60 + n[6] + n[7] / 1000.0,
            "text": " ".join(lines[2:]).strip(),
        })
    return entries


def timecode(seconds):
    milliseconds = int(round(max(0.0, seconds) * 1000))
    hours, rest = divmod(milliseconds, 3600000)
    minutes, rest = divmod(rest, 60000)
    secs, millis = divmod(rest, 1000)
    return "%02d:%02d:%02d,%03d" % (hours, minutes, secs, millis)


def group(words, size):
    """Break on sentence ends and real pauses first, then on the word count."""
    groups, current = [], []
    for index, word in enumerate(words):
        current.append(word)
        ends_sentence = word["text"].endswith((".", "!", "?", ":"))
        gap_after = (words[index + 1]["start"] - word["end"]) if index + 1 < len(words) else 99
        if ends_sentence or len(current) >= size or gap_after > MAX_GAP:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def as_srt(groups):
    blocks = []
    for number, group_words in enumerate(groups, 1):
        start = group_words[0]["start"]
        end = group_words[-1]["end"]
        blocks.append("%d\n%s --> %s\n%s\n" % (
            number, timecode(start), timecode(end),
            " ".join(w["text"] for w in group_words)))
    return "\n".join(blocks)


def slots(only=""):
    names = [n for n in sorted(os.listdir(ROOT))
             if re.match(r"^\d{2}_", n) and os.path.isdir(os.path.join(ROOT, n))]
    if not only:
        return names
    if only.isdigit():
        prefix = "%02d_" % int(only)
        return [n for n in names if n.startswith(prefix)]
    return [n for n in names if n.lower().startswith(only.lower())]


def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    size = int(args[0]) if args and args[0].isdigit() else 2
    only = args[1] if len(args) > 1 else ""
    size = max(1, min(size, 8))

    say("Rebuilding the subtitles into phrases of %d words." % size)
    touched = 0
    for slot in slots(only):
        folder = os.path.join(ROOT, slot, "04_srt")
        if not os.path.isdir(folder):
            continue
        # prefer the file this system wrote, otherwise take any subtitle that
        # is already one word per caption - the ElevenLabs exports are too
        every = [n for n in sorted(os.listdir(folder)) if n.lower().endswith(".srt")]
        sources = [n for n in every if n.upper().endswith("_WORDS.SRT")]
        if not sources:
            for name in every:
                if name.upper().endswith(("_PHRASES.SRT", "_CAPS.SRT")):
                    continue
                sample = read_words(os.path.join(folder, name))
                if not sample:
                    continue
                per_caption = sum(len(e["text"].split()) for e in sample) / float(len(sample))
                if per_caption <= 1.4:
                    sources = [name]
                    break
        if not sources:
            continue
        source = os.path.join(folder, sources[0])
        words = read_words(source)
        if not words:
            say("  %s: could not read %s" % (slot, sources[0]))
            continue
        groups = group(words, size)
        stem = sources[0]
        stem = stem[:-len("_WORDS.srt")] if stem.upper().endswith("_WORDS.SRT")             else os.path.splitext(stem)[0]
        target = os.path.join(folder, stem + "_PHRASES.srt")
        with io.open(target, "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(as_srt(groups))
        say("  %-42s %3d words -> %3d captions" % (slot, len(words), len(groups)))
        touched += 1

    say()
    say("Updated %d projects." % touched)
    if touched:
        say("Run Build again to bring it into Resolve.")


if __name__ == "__main__":
    main()
