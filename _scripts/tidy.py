#!/usr/bin/env python
"""
tidy.py - gather the finished clips in one place and say what else is lying around.

    python tidy.py                 moves the renders into _render, clears safe rubbish
    python tidy.py --dry           shows what it would do, touches nothing
    python tidy.py --intermediate  deletes the working files in _out as well

The renders are scattered through twenty-odd _out folders under names like
Main.mp4, 21s.mp4 and 23.mp4, three of them called the same thing. They move to
_render prefixed by their project, so nothing collides and the list sorts.

The working files are a different matter. _voce.wav, _muzica.wav, _tint.mp4 and
_audio.fcpxml are LINKED INTO the timelines that were already built - delete
them and those projects open with the audio and the tint offline. That is why
--intermediate exists and is not the default.
"""

import os
import shutil
import sys

import paths

ROOT = paths.ROOT
RENDER_DIR = os.path.join(ROOT, "_render")

RENDER_EXT = (".mp4", ".mov", ".mxf", ".webm")
# what a build leaves behind, and what the finished timelines still point at
WORKING_FILES = ("_voce.wav", "_muzica.wav", "_tint.mp4", "_audio.fcpxml",
                 "_audio_bed.wav", "_voce_plus_muzica.wav")
WORKING_SUFFIX = (".recipe",)


def say(message=""):
    print(message)
    sys.stdout.flush()


def megabytes(size):
    return size / 1048576.0


def slots():
    return [name for name in sorted(os.listdir(ROOT))
            if os.path.isdir(os.path.join(ROOT, name)) and name[:2].isdigit()]


def collect_renders(dry):
    """Finished exports, moved under a name that says which clip they are."""
    moved, skipped, freed = 0, 0, 0
    for slot in slots():
        out = os.path.join(ROOT, slot, "_out")
        if not os.path.isdir(out):
            continue
        for name in sorted(os.listdir(out)):
            source = os.path.join(out, name)
            if not os.path.isfile(source) or not name.lower().endswith(RENDER_EXT):
                continue
            if name.startswith("_"):
                continue          # a working file, not an export
            target = os.path.join(RENDER_DIR, "%s__%s" % (slot, name))
            if os.path.exists(target):
                say("  ocupat, sar peste: %s" % os.path.basename(target))
                skipped += 1
                continue
            size = os.path.getsize(source)
            say("  %s\\%s  ->  %s  (%.0f MB)" % (slot, name,
                                                 os.path.basename(target),
                                                 megabytes(size)))
            if not dry:
                os.makedirs(RENDER_DIR, exist_ok=True)
                shutil.move(source, target)
            moved += 1
            freed += size
    return moved, skipped, freed


def find_working():
    found = []
    for slot in slots():
        out = os.path.join(ROOT, slot, "_out")
        if not os.path.isdir(out):
            continue
        for name in os.listdir(out):
            path = os.path.join(out, name)
            if not os.path.isfile(path):
                continue
            if name in WORKING_FILES or name.endswith(WORKING_SUFFIX):
                found.append(path)
    return found


def find_caches():
    """Things nothing points at: compiled python, leftover scratch files."""
    found = []
    for base, folders, names in os.walk(ROOT):
        if "__pycache__" in folders:
            found.append(os.path.join(base, "__pycache__"))
            folders.remove("__pycache__")
    for stray in (os.path.join(ROOT, "_library", "tts", "dl.py"),
                  os.path.join(ROOT, "_library", "_durations.json.tmp")):
        if os.path.exists(stray):
            found.append(stray)
    return found


def remove(paths, dry):
    freed = 0
    for path in paths:
        try:
            if os.path.isdir(path):
                size = sum(os.path.getsize(os.path.join(b, n))
                           for b, _, names in os.walk(path) for n in names)
                if not dry:
                    shutil.rmtree(path, ignore_errors=True)
            else:
                size = os.path.getsize(path)
                if not dry:
                    os.remove(path)
            freed += size
        except OSError as error:
            say("  could not delete %s: %s" % (path, error))
    return freed


def prune_indexes(dry):
    """
    The caches remember files. Files get deleted, renamed, moved aside - and
    the entry stays, so _durations.json and _tags.json slowly fill with clips
    that no longer exist. Nothing breaks, but nothing cleans it either.
    """
    import json
    freed, notes = 0, []
    pairs = [
        (os.path.join(ROOT, "_library", "_durations.json"), True),
        (os.path.join(ROOT, "Clips", "temp_pexels", "_tags.json"), False),
    ]
    screens = os.path.join(ROOT, "Clips", "screen_recordings")
    pool = os.path.join(ROOT, "Clips", "temp_pexels")
    for path, keyed_by_path in pairs:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                entries = json.load(handle)
        except (ValueError, OSError):
            continue
        before = len(entries)
        if keyed_by_path:
            entries = {k: v for k, v in entries.items() if os.path.isfile(k)}
        else:
            entries = {k: v for k, v in entries.items()
                       if os.path.isfile(os.path.join(pool, k))
                       or os.path.isfile(os.path.join(screens, k))}
        gone = before - len(entries)
        if gone and not dry:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(entries, handle, indent=1, ensure_ascii=False)
        if gone:
            notes.append("  %s: %d intrari moarte scoase" %
                         (os.path.basename(path), gone))

    # a .recipe with nothing next to it describes a file that is gone
    orphans = []
    for slot in slots():
        out = os.path.join(ROOT, slot, "_out")
        if not os.path.isdir(out):
            continue
        for name in os.listdir(out):
            if name.endswith(".recipe"):
                if not os.path.isfile(os.path.join(out, name[:-7])):
                    orphans.append(os.path.join(out, name))
    if orphans:
        freed += remove(orphans, dry)
        notes.append("  %d orphaned .recipe files" % len(orphans))

    # screens drawn from a scene that has since been renamed or dropped
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from screen_library import SCENES
        wanted = {"screen_%s.mp4" % s["name"] for s in SCENES}
        stale = [os.path.join(screens, n) for n in os.listdir(screens)
                 if n.startswith("screen_") and n.endswith(".mp4")
                 and n not in wanted] if os.path.isdir(screens) else []
        if stale:
            freed += remove(stale, dry)
            notes.append("  %d screens from deleted scenes" % len(stale))
    except Exception:
        pass

    say()
    say("CACHE-URI")
    if notes:
        for line in notes:
            say(line)
        if freed:
            say("  efreeat %.1f MB" % megabytes(freed))
    else:
        say("  clean, nothing to remove")


def outside_caches(deep, dry):
    """
    What the installs left on the machine, outside the project. Reported by
    size and only removed when asked twice - pip and Hugging Face rebuild
    these on their own, but re-downloading torch is three gigabytes.
    """
    home = os.path.expanduser("~")
    places = [
        ("pip", os.path.join(home, "AppData", "Local", "pip", "cache")),
        ("Hugging Face", os.path.join(home, ".cache", "huggingface")),
        ("torch", os.path.join(home, ".cache", "torch")),
    ]
    say()
    say("OUTSIDE THE PROJECT")
    found = []
    for label, path in places:
        if not os.path.isdir(path):
            continue
        size = 0
        for base, _folders, names in os.walk(path):
            for name in names:
                try:
                    size += os.path.getsize(os.path.join(base, name))
                except OSError:
                    pass
        if size > 50 * 1048576:
            found.append((label, path, size))
            say("  %-14s %6.0f MB   %s" % (label, megabytes(size), path))
    if not found:
        say("  nothing large")
        return
    if deep:
        say()
        say("  Deleting them. They rebuild on demand, but torch downloads again.")
        for _label, path, _size in found:
            remove([path], dry)
        say("  done")
    else:
        say()
        say("  Leaving them alone. Add --deep if you want them deleted.")
        say("  The TTS models in _library\\tts are NOT here - those stay.")


def main():
    dry = "--dry" in sys.argv
    wipe = "--intermediate" in sys.argv
    deep = ("--deep" in sys.argv or "--profund" in sys.argv)
    if dry:
        say("--dry: nothing is touched, this is only a preview.")
        say()

    say("RANDARI  ->  _render")
    moved, skipped, freed = collect_renders(dry)
    if moved:
        say("  %d files, %.0f MB%s" % (moved, megabytes(freed),
                                         ", %d sarite" % skipped if skipped else ""))
    else:
        say("  nothing to move")

    say()
    say("RUBBISH")
    caches = find_caches()
    if caches:
        for path in caches:
            say("  " + os.path.relpath(path, ROOT))
        say("  %.1f MB" % megabytes(remove(caches, dry)))
    else:
        say("  clean")

    working = find_working()
    total = sum(os.path.getsize(p) for p in working if os.path.isfile(p))
    say()
    say("WORKING FILES  (%d files, %.0f MB)" % (len(working), megabytes(total)))
    if not working:
        say("  none")
    elif wipe:
        say("  WARNING: Resolve projects already built point at these.")
        say("  After deleting, their audio and tint show as offline. Fixed by")
        say("  rebuilding with button 5.")
        say("  efreeat: %.0f MB" % megabytes(remove(working, dry)))
    else:
        say("  Keeping them. Existing timelines use them: _voce.wav and")
        say("  _muzica.wav is the track audio, _tint.mp4 is the dark layer.")
        say("  If you will not open those old Resolve projects again:")
        say("      python tidy.py --intermediate")

    prune_indexes(dry)
    outside_caches(deep, dry)

    say()
    say("Renders are in " + RENDER_DIR)


if __name__ == "__main__":
    main()
