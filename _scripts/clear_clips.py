#!/usr/bin/env python
"""
clear_clips.py - empty the downloaded clip pool.

    python clear_clips.py           shows what would go, deletes nothing
    python clear_clips.py d         deletes, after one confirmation
    python clear_clips.py --yes     deletes with no question (for scripts)

Made for switching subject. The pool fills up with whatever you searched
for last - malls, gyms, coffee shops - and once you move on, those clips
are only noise the matcher has to work around. Clearing it costs nothing:
Pexels is free, and button 9 fills it again in a minute.

WHAT GOES

  Clips\\temp_pexels\\        everything downloaded from Pexels
                            and the ledger of what was downloaded

WHAT STAYS, ALWAYS

  Clips\\screen_recordings\\  the screen b-roll that ships with the factory, plus any
                            recording of your own you put there
  your projects             every folder, every voice, every shot list
  02_video inside projects  footage you put in a project by hand

Deleting is final - there is no recycle bin here. Run without anything and
it only shows the list; `d` asks once, then deletes.
"""

import os
import shutil
import sys

import paths

ROOT = paths.ROOT
POOL = os.path.join(ROOT, "Clips", "temp_pexels")
SCREENS = os.path.join(ROOT, "Clips", "screen_recordings")


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def megabytes(paths_list):
    total = 0
    for path in paths_list:
        try:
            total += os.path.getsize(path)
        except OSError:
            pass
    return total / 1048576.0


def contents():
    """Every file in the pool, videos first."""
    if not os.path.isdir(POOL):
        return [], []
    videos, other = [], []
    for name in sorted(os.listdir(POOL)):
        full = os.path.join(POOL, name)
        if not os.path.isfile(full):
            continue
        if name.lower().endswith((".mp4", ".mov", ".webm", ".m4v")):
            videos.append(full)
        else:
            other.append(full)
    return videos, other


def main():
    args = [a.lower() for a in sys.argv[1:]]
    forced = "--yes" in args or "-y" in args
    # Nothing is deleted unless it is asked for by name. The button passes what
    # was typed: Enter (nothing) only looks, "d" deletes after one question.
    wants_delete = forced or any(a in ("d", "delete", "--delete") for a in args)
    dry = "--dry" in args or not wants_delete

    videos, other = contents()

    say()
    say("=" * 62)
    say("  CLEAR THE DOWNLOADED CLIP POOL")
    say("=" * 62)
    say("  folder : " + POOL)

    if not videos and not other:
        say()
        say("  Already empty. Nothing to do.")
        say()
        return 0

    say("  videos : %d  (%.1f MB)" % (len(videos), megabytes(videos)))
    if other:
        say("  other  : %d file(s) - tags, the download ledger" % len(other))

    screens = 0
    if os.path.isdir(SCREENS):
        screens = len([n for n in os.listdir(SCREENS) if n.lower().endswith(".mp4")])
    say()
    say("  STAYS UNTOUCHED: %d screen recordings, and every project." % screens)

    if dry:
        say()
        say("  Nothing was deleted. This is what would go:")
        for path in videos[:15]:
            say("    " + os.path.basename(path))
        if len(videos) > 15:
            say("    ... and %d more" % (len(videos) - 15))
        say()
        say("  To delete them: press the button again and type  d")
        say()
        return 0

    if not forced:
        say()
        say("  This cannot be undone. Type  yes  to delete, anything else to stop.")
        try:
            answer = input("  > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer not in ("yes", "y"):
            say()
            say("  Stopped. Nothing was deleted.")
            say()
            return 1

    gone, failed = 0, []
    for path in videos + other:
        try:
            os.remove(path)
            gone += 1
        except OSError as error:
            failed.append("%s: %s" % (os.path.basename(path), error))

    # the folder itself stays, so the next download has somewhere to land
    for name in os.listdir(POOL) if os.path.isdir(POOL) else []:
        full = os.path.join(POOL, name)
        if os.path.isdir(full):
            try:
                shutil.rmtree(full)
            except OSError as error:
                failed.append("%s: %s" % (name, error))

    say()
    say("  Deleted %d file(s)." % gone)
    if failed:
        say()
        say("  Could not delete these - something still has them open:")
        for row in failed[:10]:
            say("    " + row)
        say("  Close Resolve and run this again.")
    say()
    say("  Refill it whenever you like:")
    say("    9 - Download clips by keyword.bat")
    say()
    return 0


if __name__ == "__main__":
    sys.exit(main())
