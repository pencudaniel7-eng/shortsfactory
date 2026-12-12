#!/usr/bin/env python
"""
launch.py - pick the right interpreter and start the requested script.

    python launch.py resolve _scripts\\factory.py build 5
    python launch.py tools   _scripts\\make_screens.py --all

The factory needs two Python worlds that do not overlap:

    resolve   has to load fusionscript.dll, so Python 3.11-3.13. It needs no
              extra packages at all. WHICH version works depends on
              your Resolve - 3.14 crashes on Resolve 19, and 3.13
              crashes on Resolve 21. The launcher tests them.
    tools     has to have Pillow, faster-whisper and (optionally) torch. The
              version does not matter; the packages do.

On a given computer those are usually two different installs. The buttons have
no way of knowing which is which, and you should not have to find out either -
that is what this file does: it looks once, remembers the answer in
`_library\\_cai.json`, and after that starts straight away.

This file runs on ANY Python. It imports nothing outside the standard library,
precisely so it can be launched by the wrong interpreter and still cope.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import paths


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def missing_tools_message(script):
    say()
    say("Cannot find a Python with the packages this script needs.")
    say("  " + os.path.basename(script))
    say()
    say("  Press  0 - SETUP.bat  and it installs them for you.")
    say()
    say("Or by hand:")
    say("    pip install pillow faster-whisper")
    say()
    say("For local voice, additionally:")
    say("    pip install piper-tts     (cel mai usor)")
    say()
    say("If you have several Python installs and want to pick one yourself,")
    say("put the full path in the SHORTSFACTORY_PYTHON variable.")
    say()


def missing_dll_message():
    say()
    say("=" * 62)
    say("  IS DAVINCI RESOLVE OPEN?")
    say("=" * 62)
    say("  The scripting library that lets this talk to Resolve was not")
    say("  found, and the usual reason is the simple one: Resolve is not")
    say("  running.")
    say()
    say("  Open DaVinci Resolve, wait until the window is actually up,")
    say("  and press this button again.")
    say()
    say("  Installed but in an unusual place - a second drive, a portable")
    say("  copy? Open it once with this closed, then press again; the")
    say("  factory finds it next to the running program and remembers.")
    say()
    say("  Not installed at all? blackmagicdesign.com, either edition.")
    say("  Then read Guide\\0 - FREE OR STUDIO - READ THIS FIRST.md")
    say("=" * 62)
    say()


def missing_resolve_message():
    say()
    say("Cannot find a Python that can talk to DaVinci Resolve.")
    say()
    say("  ============================================================")
    say("    If this is a fresh install, press this first:")
    say()
    say("        0 - SETUP.bat")
    say()
    say("    It installs Python and ffmpeg for you. Then come back here.")
    say("  ============================================================")
    say()
    say("Already ran SETUP? Then it is one of these:")
    say()
    say("  1. You are on the FREE edition of Resolve.")
    say("     From Resolve 19.1 onwards, Blackmagic restricted external")
    say("     scripting to Resolve STUDIO. No setting changes that.")
    say()
    say("     ---------------------------------------------------------")
    say("       USE BUTTON 21 INSTEAD.")
    say()
    say("       It writes the edit to a file you import with")
    say("       File > Import > Timeline. Works on any edition.")
    say("       You get the cut and the sound; you add the grade")
    say("       and the hook card yourself.")
    say("     ---------------------------------------------------------")
    say()
    say("  2. Scripting is switched off.")
    say("     Preferences > SYSTEM tab (not User) > General >")
    say("       External scripting using = Local")
    say("     Restart Resolve after changing it.")
    say()
    say("  3. No Python on this machine can load Resolve's dll.")
    say("     Which version works depends on your Resolve:")
    say("       Resolve 19 / 20  ->  Python 3.11 - 3.13")
    say("       Resolve 21       ->  Python 3.14")
    say("     Install the other one alongside what you have; you do")
    say("     not have to remove anything. Then run 0 - SETUP.bat.")
    say()
    say("  If you DO have Python 3.13 but put it somewhere unusual")
    say("  (a portable copy, a folder of your own), the factory has no way")
    say("  to know. Write its full path in the file:")
    say("      _library\\python_resolve.txt")
    say()


def main():
    if len(sys.argv) < 3:
        say(__doc__)
        return 1

    world = sys.argv[1].lower()
    script = sys.argv[2]
    rest = [a for a in sys.argv[3:] if a.strip()]

    if not os.path.isabs(script):
        script = os.path.join(paths.ROOT, script)
    if not os.path.isfile(script):
        say("Cannot find the script: " + script)
        return 1

    if world == "resolve":
        paths.resolve_environment()

        # Before blaming Python, check there is anything to talk TO. The
        # scripting library is found next to the running Resolve, so with
        # Resolve closed there is no dll to load and every interpreter fails
        # the probe - which used to come out as "cannot find a Python", a
        # sentence that sends people off reinstalling Python for an hour.
        api, lib = paths.resolve_scripting()
        if not lib:
            missing_dll_message()
            return 1

        python = paths.python_for_resolve()
        if not python:
            # Better to stop here with a message than to start on an
            # interpreter that dies loading the dll without saying why.
            missing_resolve_message()
            return 1
    elif world in ("tools", "unelte"):
        python = paths.python_with("PIL")
    elif world in ("voice", "voce"):
        python = paths.python_with("faster_whisper")
    else:
        python = sys.executable

    done = subprocess.run([python, script] + rest, cwd=paths.ROOT)
    return done.returncode


if __name__ == "__main__":
    sys.exit(main())
