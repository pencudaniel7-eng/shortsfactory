#!/usr/bin/env python
"""
make_srt.py - transcribe the voice-over of a ShortsFactory project and write
word-level subtitles next to it.

    python make_srt.py 02

Reads the single audio file in <slot>\\01_voice and writes into <slot>\\04_srt:

    <nume>_WORDS.srt     one word per caption   <- the one the builder uses
    <nume>_WORDS_CAPS.srt  same, uppercase
    <nume>_PHRASES.srt   3-4 words per caption, for Word Highlight styles

Everything runs locally with faster-whisper. Nothing is uploaded.
"""

import os
import re
import sys

import paths

ROOT = paths.ROOT
MODEL = "medium.en"          # small.en is faster, large-v3 slower and heavier
AUDIO_EXT = (".wav", ".mp3", ".aac", ".m4a", ".flac")
GAP_FILL = 0.20              # close gaps this short so captions do not flicker
TAIL = 0.30                  # how long the last word lingers

# Words the model reliably splits or mangles, and what they should be. Add
# your own brand, product and place names here - lower case on the left, the
# way you want them written on the right.
FIXUPS = {
    "1am.": "1AM.",
    "1am": "1AM",
    "api": "API",
    "github": "GitHub",
    "github.": "GitHub.",
}
GLUE_PREFIXES = ("-",)       # "AI" + "-built" -> "AI-built"


def say(message=""):
    print(message)
    sys.stdout.flush()


def find_slot(token):
    token = str(token).strip()
    if not os.path.isdir(ROOT):
        return None
    slots = [n for n in sorted(os.listdir(ROOT))
             if os.path.isdir(os.path.join(ROOT, n)) and re.match(r"^\d{2}_", n)]
    if token.isdigit():
        prefix = "%02d_" % int(token)
        return next((n for n in slots if n.startswith(prefix)), None)
    return next((n for n in slots if n.lower().startswith(token.lower())), None)


def timecode(seconds):
    milliseconds = int(round(float(seconds) * 1000))
    hours, rest = divmod(milliseconds, 3600000)
    minutes, rest = divmod(rest, 60000)
    secs, millis = divmod(rest, 1000)
    return "%02d:%02d:%02d,%03d" % (hours, minutes, secs, millis)


def transcribe(path):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        say("faster-whisper is not installed. Run:")
        say("    pip install faster-whisper")
        return None

    say("Transcribing with %s (the first run downloads the model)..." % MODEL)
    model = WhisperModel(MODEL, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        path, language="en", beam_size=5, word_timestamps=True,
        vad_filter=False, condition_on_previous_text=False)

    words = []
    for segment in segments:
        for word in segment.words or []:
            text = word.word.strip()
            if not text:
                continue
            if words and text[:1] in GLUE_PREFIXES:
                words[-1]["w"] += text
                words[-1]["e"] = round(word.end, 3)
                continue
            words.append({"w": FIXUPS.get(text.lower(), text),
                          "s": round(word.start, 3),
                          "e": round(word.end, 3),
                          "p": round(word.probability, 3)})
    say("  %d words, %.2f seconds" % (len(words), info.duration))
    return words


def space_out(words):
    """Close micro-gaps inside a phrase, keep the real pauses."""
    for index in range(len(words) - 1):
        gap = words[index + 1]["s"] - words[index]["e"]
        if gap <= GAP_FILL:
            words[index]["e"] = words[index + 1]["s"]
        else:
            words[index]["e"] = round(words[index]["e"] + 0.08, 3)
    if words:
        words[-1]["e"] = round(words[-1]["e"] + TAIL, 3)
    return words


def as_srt(rows, upper=False):
    blocks = []
    for number, row in enumerate(rows, 1):
        text = row["w"].upper() if upper else row["w"]
        blocks.append("%d\n%s --> %s\n%s\n" % (
            number, timecode(row["s"]), timecode(row["e"]), text))
    return "\n".join(blocks)


def into_phrases(words, max_words=2):
    sentences, current = [], []
    for word in words:
        current.append(word)
        if word["w"].endswith((".", "!", "?")):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)

    phrases = []
    for sentence in sentences:
        chunks = max(1, -(-len(sentence) // max_words))
        size = -(-len(sentence) // chunks)
        for start in range(0, len(sentence), size):
            group = sentence[start:start + size]
            phrases.append({
                "w": " ".join(x["w"] for x in group),
                "s": group[0]["s"],
                "e": round(group[-1]["e"] + 0.15, 3),
            })
    for index in range(len(phrases) - 1):
        phrases[index]["e"] = min(phrases[index]["e"], phrases[index + 1]["s"])
    return phrases


def main():
    token = sys.argv[1] if len(sys.argv) > 1 else ""
    if not token and os.path.isfile(os.path.join(ROOT, "active.txt")):
        with open(os.path.join(ROOT, "active.txt"), encoding="utf-8") as handle:
            token = handle.read().strip()
    slot = find_slot(token)
    if not slot:
        say("Cannot find project '%s'." % token)
        return

    base = os.path.join(ROOT, slot)
    voice_dir = os.path.join(base, "01_voice")
    srt_dir = os.path.join(base, "04_srt")
    os.makedirs(srt_dir, exist_ok=True)

    voices = [os.path.join(voice_dir, n) for n in sorted(os.listdir(voice_dir))
              if n.lower().endswith(AUDIO_EXT)] if os.path.isdir(voice_dir) else []
    if not voices:
        say("There is no audio file in %s" % voice_dir)
        return
    if len(voices) > 1:
        say("There are %d files in 01_voice, using the first: %s"
            % (len(voices), os.path.basename(voices[0])))

    voice = voices[0]
    say("Project: %s" % slot)
    say("Voice  : %s" % os.path.basename(voice))

    words = transcribe(voice)
    if not words:
        return

    shaky = [w for w in words if w["p"] < 0.75]
    words = space_out(words)
    stem = os.path.splitext(os.path.basename(voice))[0]

    outputs = [
        (stem + "_WORDS.srt", as_srt(words)),
        (stem + "_WORDS_CAPS.srt", as_srt(words, upper=True)),
        (stem + "_PHRASES.srt", as_srt(into_phrases(words))),
    ]
    for name, body in outputs:
        with open(os.path.join(srt_dir, name), "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(body)
        say("  wrote %s" % name)

    say()
    say("Transcript:")
    say("  " + " ".join(w["w"] for w in words))
    if shaky:
        say()
        say("Check these by ear, the model was not confident:")
        for word in shaky:
            say("  %6.2fs  %-14s confidence %.0f%%" % (word["s"], word["w"], word["p"] * 100))


if __name__ == "__main__":
    main()
