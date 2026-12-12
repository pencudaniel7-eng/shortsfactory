#!/usr/bin/env python
"""
Turn a document full of scripts into ready ShortsFactory projects.

    python import_scripts.py "C:\\...\\my_scripts.pdf"

Reads .pdf, .md or .txt written in this shape:

    Script 1 - Some title
    Hook (on-screen text): ...
    Voiceover: ...
    Caption: ...

and creates one project folder per script, with 00_script.txt inside holding
the hook, the voice-over and the caption. From there the usual flow applies:
generate the voice, transcribe, build.
"""

import io
import os
import re
import sys

import paths

ROOT = paths.ROOT
SUBFOLDERS = ["01_voice", "02_video", "03_sfx", "04_srt", "05_images", "_out"]


def say(message=""):
    print(message)
    sys.stdout.flush()


def read_source(path):
    lowered = path.lower()
    if lowered.endswith(".pdf"):
        try:
            from pypdf import PdfReader
        except ImportError:
            say("For PDF I need pypdf:  pip install pypdf")
            return ""
        reader = PdfReader(path)
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    with io.open(path, encoding="utf-8", errors="ignore") as handle:
        return handle.read()


def parse(text):
    """PDF extraction scatters words across lines, so flatten first."""
    flat = re.sub(r"\s+", " ", text)
    flat = re.sub(r"\s+([,.!?;:])", r"\1", flat)
    chunks = re.split(r"Script\s+(\d+)\s*[-\u2013\u2014]\s*", flat)
    scripts = []
    for index in range(1, len(chunks), 2):
        number, body = int(chunks[index]), chunks[index + 1]
        title = re.split(r"Hook", body)[0].strip(" -\u2013\u2014")
        hook = re.search(r"Hook[^:]*:\s*(.*?)\s*Voiceover:", body)
        voice = re.search(r"Voiceover:\s*(.*?)\s*Caption:", body)
        caption = re.search(r"Caption:\s*(.*?)(?:\s*Script\s+\d|\s*$)", body)
        if not voice:
            continue
        scripts.append({
            "n": number,
            "title": title,
            "hook": hook.group(1).strip() if hook else "",
            "vo": voice.group(1).strip(),
            "caption": caption.group(1).strip() if caption else "",
        })
    return scripts


def slug(title):
    clean = re.sub(r"[^A-Za-z0-9 ]+", "", title).strip().lower()
    return re.sub(r"\s+", "_", clean)[:34] or "script"


def used_numbers():
    if not os.path.isdir(ROOT):
        return set()
    return {int(name[:2]) for name in os.listdir(ROOT)
            if re.match(r"^\d{2}_", name) and os.path.isdir(os.path.join(ROOT, name))}


def existing_titles():
    """So re-running does not create the same project twice."""
    seen = {}
    for name in os.listdir(ROOT):
        script = os.path.join(ROOT, name, "00_script.txt")
        if os.path.isfile(script):
            with io.open(script, encoding="utf-8", errors="ignore") as handle:
                first = handle.readline().strip()
            seen[first.lower()] = name
    return seen


def main():
    if len(sys.argv) < 2:
        say("Usage: import_scripts.py <file.pdf | .md | .txt>")
        return
    source = sys.argv[1]
    if not os.path.isfile(source):
        say("Cannot find " + source)
        return

    scripts = parse(read_source(source))
    if not scripts:
        say("No scripts found in that file.")
        say('Expected structure: "Script 1 - Title", then Hook:, Voiceover:, Caption:')
        return

    say("Found %d scripts." % len(scripts))
    taken, already = used_numbers(), existing_titles()
    created = 0

    for script in scripts:
        title = script["title"]
        if title.lower() in already:
            say("  skipped (already exists as %s): %s" % (already[title.lower()], title[:44]))
            continue
        number = 1
        while number in taken:
            number += 1
        taken.add(number)

        folder = "%02d_%s" % (number, slug(title))
        base = os.path.join(ROOT, folder)
        for sub in SUBFOLDERS:
            os.makedirs(os.path.join(base, sub), exist_ok=True)

        words = len(script["vo"].split())
        body = [
            title,
            "=" * len(title),
            "",
            "HOOK (on-screen text)",
            script["hook"],
            "",
            "VOICEOVER",
            script["vo"],
            "",
            "CAPTION",
            script["caption"],
            "",
            "-- %d words, roughly %.0f seconds of voice --" % (words, words / 4.2),
            "",
        ]
        with io.open(os.path.join(base, "00_script.txt"), "w",
                     encoding="utf-8", newline="\r\n") as handle:
            handle.write("\n".join(body))

        # the plain voice-over on its own, for the TTS step
        with io.open(os.path.join(base, "01_voice", "text.txt"), "w",
                     encoding="utf-8", newline="\r\n") as handle:
            handle.write(script["vo"])

        say("  %s  (%d words)" % (folder, words))
        created += 1

    say()
    say("Created %d projects." % created)
    if created:
        say("Next step: button 11 or 14 generates the voice and subtitles for each.")


if __name__ == "__main__":
    main()
