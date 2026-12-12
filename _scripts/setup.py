#!/usr/bin/env python
"""
setup.py - installs the Python packages, and remembers where things are.

Runs after `0 - SETUP.bat` has put Python and ffmpeg on the machine. By the
time this starts, a working interpreter exists - which is the only reason it
can be written in Python at all.

Two jobs:

  * pip install what the factory needs, into THIS interpreter
  * write the interpreter's own path into `_library\\python.txt`, so the
    buttons find it without depending on PATH

That second one matters more than it looks. A fresh `winget install` of Python
does not reach the PATH of a terminal that is already open, so the very next
button press would fail on a machine where everything was just installed
correctly. Writing the path down sidesteps the whole problem.
"""

import io
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import paths

PACKAGES = [
    ("PIL", "pillow", "drawing the screen recordings"),
    ("faster_whisper", "faster-whisper", "transcription and subtitles"),
    ("edge_tts", "edge-tts", "the free voice, button 14"),
]

OPTIONAL = [
    ("piper", "piper-tts", "an offline voice engine - optional, edge works without it"),
]


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def line():
    say("-" * 64)


def has(module):
    try:
        done = subprocess.run([sys.executable, "-c", "import " + module],
                              capture_output=True, timeout=120)
        return done.returncode == 0
    except Exception:
        return False


def install(package):
    say("  installing %s ..." % package)
    done = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
         "--quiet", package],
        capture_output=False)
    return done.returncode == 0


def remember_python():
    """
    Write this interpreter's path where the launcher looks first.

    This is only the BOOTSTRAP interpreter - the one `_run.bat` uses to start
    launch.py. Any working Python will do, because launch.py then picks a
    suitable one per job: one that loads Resolve's dll for the build, one that
    has Pillow for the drawing.

    So no version test here. An earlier version refused to write anything on
    3.14, on the theory that 3.14 cannot drive Resolve - which is true on
    Resolve 19 and false on Resolve 21, where 3.13 is the one that crashes.
    Version rules about this do not survive contact with a new Resolve.
    """
    target = os.path.join(paths.LIBRARY, "python.txt")
    os.makedirs(paths.LIBRARY, exist_ok=True)
    try:
        with io.open(target, "w", encoding="utf-8") as handle:
            handle.write(
                "# The Python the buttons should use. Written by SETUP.\n"
                "# Delete this file to let them search again.\n"
                "%s\n" % sys.executable)
        return target
    except OSError:
        return ""


def main():
    say()
    line()
    say("  SHORTSFACTORY - SETUP")
    line()
    say()
    say("  Python : %s" % sys.version.split()[0])
    say("  from   : %s" % sys.executable)

    major, minor = sys.version_info[:2]
    if (major, minor) < (3, 9):
        say()
        say("  WARNING: Python %d.%d is older than anything tested."
            % (major, minor))

    say()
    line()
    say("  PACKAGES")
    line()

    missing = []
    for module, package, why in PACKAGES:
        if has(module):
            say("  %-18s already there" % package)
        else:
            say("  %-18s missing - %s" % (package, why))
            missing.append(package)

    if missing:
        say()
        for package in missing:
            if not install(package):
                say("  FAILED to install %s" % package)
                say("  Try by hand:  pip install %s" % package)
        say()
        for module, package, _why in PACKAGES:
            say("  %-18s %s" % (package, "OK" if has(module) else "STILL MISSING"))
    else:
        say()
        say("  Nothing to install.")

    say()
    line()
    say("  TOOLS")
    line()
    ffmpeg = paths.ffmpeg()
    say("  ffmpeg : %s" % (ffmpeg or "NOT FOUND"))
    if not ffmpeg:
        say("           winget install Gyan.FFmpeg")
        say("           then close this window and run SETUP again")

    api, lib = paths.resolve_scripting()
    say("  Resolve: %s" % (api or "scripting folder not found"))
    if lib:
        say("  dll    : %s" % lib)

    written = remember_python()
    say()
    if written:
        say("  Wrote %s" % written)
        say("  so the buttons do not depend on PATH.")

    # Which Python can actually drive Resolve is not a version question - it
    # depends on the Resolve installed, so it gets measured instead of assumed.
    # This needs Resolve to be running, which it usually is not during setup;
    # saying so is more useful than guessing.
    say()
    line()
    say("  WHICH PYTHON CAN DRIVE RESOLVE")
    line()
    if not api:
        say("  Resolve's scripting folder was not found. Install Resolve,")
        say("  then run SETUP again.")
    else:
        driver = paths.python_for_resolve()
        if driver:
            say("  %s" % driver)
            say("  Tested by loading Resolve's dll for real, not guessed from")
            say("  the version number.")
        else:
            say("  None of the Python installs here could load it.")
            say()
            say("  Usually that just means Resolve is closed - open it and run")
            say("  SETUP again. If it is open, install the other Python:")
            say("     Resolve 19 / 20  ->  Python 3.11 - 3.13")
            say("     Resolve 21       ->  Python 3.14")
            say("  Alongside what you have; nothing needs removing.")

    say()
    line()
    say("  WHAT NOW")
    line()
    say()
    say("  1. Open DaVinci Resolve")
    say("  2. Press  6 - Doctor.bat")
    say()
    say("  If the Doctor is green, Guide\\2 - YOUR FIRST CLIP.md takes you")
    say("  to a finished clip in about fifteen minutes.")
    say()


if __name__ == "__main__":
    main()
