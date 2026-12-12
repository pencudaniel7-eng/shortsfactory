#!/usr/bin/env python
"""
paths.py - where everything is, worked out on its own.

The factory was written on one computer, with the paths nailed down: the
factory on E:, ffmpeg inside a WinGet folder whose name contains a GUID,
Python in one particular place. None of that is true on your machine, so none
of it is allowed to be written by hand any more.

Three things are found here, and all three find themselves:

  ROOT      the factory root, deduced from where this file sits. Move the
            folder anywhere, rename it, put it on another drive - it keeps
            working.
  ffmpeg    looked for on PATH, in WinGet and Chocolatey installs, in Program
            Files, and in `_tools\\ffmpeg` next to the factory.
  Resolve   the scripting folder and fusionscript.dll, which on installs moved
            off the default path are not where Resolve expects them.

What it finds is remembered in `_library\\_cai.json`, so it does not search on
every start. Delete that file if you moved something and want a fresh look.

You can force any path by writing it in the same file - what you write wins.
"""

import glob
import io
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "_scripts")
LIBRARY = os.path.join(ROOT, "_library")
CACHE = os.path.join(LIBRARY, "_cai.json")

_found = None


# -------------------------------------------------------------- the memory


def _remember():
    global _found
    if _found is None:
        try:
            with io.open(CACHE, encoding="utf-8") as handle:
                loaded = json.load(handle)
            _found = loaded if isinstance(loaded, dict) else {}
        except Exception:
            _found = {}
    return _found


def _save(key, value):
    memory = _remember()
    memory[key] = value
    try:
        os.makedirs(LIBRARY, exist_ok=True)
        with io.open(CACHE, "w", encoding="utf-8") as handle:
            json.dump(memory, handle, indent=1, ensure_ascii=False)
    except OSError:
        pass


def _first_existing(candidates):
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return ""


def _from_path(name):
    """What the shell would run if you typed this name in a terminal."""
    for folder in (os.environ.get("PATH") or "").split(os.pathsep):
        candidate = os.path.join(folder.strip('"'), name)
        if os.path.isfile(candidate):
            return candidate
    return ""


# ------------------------------------------------------------------ ffmpeg


def _hunt_ffmpeg(name):
    home = os.path.expanduser("~")
    patterns = [
        os.path.join(ROOT, "_tools", "ffmpeg", "bin", name),
        os.path.join(ROOT, "_tools", name),
        os.path.join(home, "AppData", "Local", "Microsoft", "WinGet",
                     "Packages", "*FFmpeg*", "*", "bin", name),
        os.path.join(home, "AppData", "Local", "Microsoft", "WinGet",
                     "Links", name),
        r"C:\ProgramData\chocolatey\bin\%s" % name,
        r"C:\ffmpeg\bin\%s" % name,
        r"C:\Program Files\ffmpeg\bin\%s" % name,
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                     "*ffmpeg*", "bin", name),
    ]
    for pattern in patterns:
        if "*" in pattern:
            hits = sorted(glob.glob(pattern))
            if hits:
                return hits[-1]
        elif os.path.isfile(pattern):
            return pattern
    return ""


def tool(name):
    """
    The path to ffmpeg.exe or ffprobe.exe. Empty string if it is not on the
    machine.

    It does not raise - every script can say for itself what it cannot do
    without ffmpeg, and a clear sentence beats a traceback.
    """
    key = os.path.splitext(name)[0]
    memory = _remember()
    if memory.get(key) and os.path.isfile(memory[key]):
        return memory[key]

    override = os.environ.get(key.upper())
    found = _first_existing([override]) or _from_path(name) or _hunt_ffmpeg(name)
    if found:
        _save(key, found)
    return found


def ffmpeg():
    return tool("ffmpeg.exe")


def ffprobe():
    return tool("ffprobe.exe")


# ----------------------------------------------------------------- Resolve


_RUNNING_DLL = None


def _running_dll():
    """_from_running_resolve(), asked once per process - it starts PowerShell."""
    global _RUNNING_DLL
    if _RUNNING_DLL is None:
        _RUNNING_DLL = _from_running_resolve() or ""
    return _RUNNING_DLL


def resolve_scripting():
    """Resolve's Developer\\Scripting folder, and fusionscript.dll."""
    memory = _remember()
    api = memory.get("resolve_api") or os.environ.get("RESOLVE_SCRIPT_API") or ""
    lib = memory.get("resolve_lib") or os.environ.get("RESOLVE_SCRIPT_LIB") or ""

    # The Resolve that is open right now outranks the cache. A remembered dll
    # that still exists proves nothing about which Resolve it belongs to:
    # install 21.1 next to 21.0 and the cache keeps pointing at 21.0's dll,
    # which loads fine and then talks across versions. When one is running,
    # its own dll is the only answer that is certainly right.
    running = _running_dll()
    if running and os.path.normcase(running) != os.path.normcase(lib):
        lib = running
        _save("resolve_lib", lib)

    if not api:
        for candidate in (
            r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting",
            os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                         "Blackmagic Design", "DaVinci Resolve", "Support",
                         "Developer", "Scripting"),
        ):
            if os.path.isdir(candidate):
                api = candidate
                _save("resolve_api", api)
                break

    if not lib or not os.path.isfile(lib):
        # Ask the running Resolve where it lives, first. The dll sits next to
        # Resolve.exe, and this is the only method that is guaranteed to match
        # the version actually running.
        #
        # It matters more than it sounds. Installing Resolve 21 next to an
        # existing 19 left the 19 folder WITHOUT a fusionscript.dll, so every
        # hard-coded path and every "newest folder wins" guess pointed at a
        # file that no longer existed - while the working dll sat beside the
        # process the whole time.
        found = _from_running_resolve()

        if not found:
            patterns = [
                r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll",
                os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                             "Blackmagic Design", "*", "fusionscript.dll"),
            ]
            for pattern in patterns:
                hits = sorted(glob.glob(pattern)) if "*" in pattern else (
                    [pattern] if os.path.isfile(pattern) else [])
                if hits:
                    found = hits[-1]
                    break

        if not found:
            found = _from_shortcut_dll()
        if found:
            lib = found
            _save("resolve_lib", lib)

    return api, lib


def _from_running_resolve():
    """
    The folder of the Resolve process that is open right now.

    Nothing else knows where a portable, moved or side-by-side install lives.
    Returns "" when Resolve is not running, which is fine - the caller falls
    back to searching, and the Doctor tells the user to open Resolve anyway.
    """
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Process -Name Resolve -ErrorAction SilentlyContinue"
             " | Select-Object -First 1).Path"],
            capture_output=True, encoding="utf-8", errors="replace", timeout=45)
    except Exception:
        return ""
    exe = (done.stdout or "").strip()
    if not exe:
        return ""
    candidate = os.path.join(os.path.dirname(exe), "fusionscript.dll")
    return candidate if os.path.isfile(candidate) else ""


def _from_shortcut_dll():
    """
    Last attempt: the desktop shortcut says where Resolve.exe really is, and
    the dll sits in the same folder. That is how an install moved away from
    the default path gets found.
    """
    home = os.path.expanduser("~")
    for desktop in (os.path.join(home, "Desktop"),
                    os.path.join(home, "OneDrive", "Desktop")):
        for name in ("DaVinci Resolve.lnk", "DaVinci Resolve Studio.lnk"):
            link = os.path.join(desktop, name)
            if not os.path.isfile(link):
                continue
            try:
                done = subprocess.run(
                    ["powershell", "-NoProfile", "-Command",
                     "(New-Object -ComObject WScript.Shell)"
                     ".CreateShortcut('%s').TargetPath" % link],
                    capture_output=True, encoding="utf-8", errors="replace",
                    timeout=30)
                target = (done.stdout or "").strip()
                candidate = os.path.join(os.path.dirname(target),
                                         "fusionscript.dll")
                if target and os.path.isfile(candidate):
                    return candidate
            except Exception:
                continue
    return ""


def resolve_environment():
    """Put into os.environ what DaVinciResolveScript needs in order to load."""
    api, lib = resolve_scripting()
    if api:
        os.environ["RESOLVE_SCRIPT_API"] = api
    if lib:
        os.environ["RESOLVE_SCRIPT_LIB"] = lib
    return api, lib


# ---------------------------------------------------------- the interpreter


def python_with(module):
    """
    A Python on this machine that actually has the module asked for.

    The factory uses two worlds that do not overlap: the interpreter that talks
    to Resolve, and the one that has Pillow, faster-whisper and torch. Whichever
    calls the other has to find it, not assume it.
    """
    key = "python_" + module
    memory = _remember()
    remembered = memory.get(key)
    if remembered and os.path.isfile(remembered) and _has(remembered, module):
        return remembered

    home = os.path.expanduser("~")
    candidates = [sys.executable]
    candidates += _from_file("python.txt")
    candidates += _py_launcher(None)
    candidates += [_from_path(name) for name in ("python.exe", "python3.exe")]
    for pattern in (r"C:\Python3*\python.exe",
                    os.path.join(home, "AppData", "Local", "Programs",
                                 "Python", "Python3*", "python.exe"),
                    # where a current install actually goes
                    os.path.join(home, "AppData", "Local", "Python",
                                 "pythoncore-3.*", "python.exe")):
        candidates += sorted(glob.glob(pattern))
    extra = os.environ.get("SHORTSFACTORY_PYTHON")
    if extra:
        candidates.insert(0, extra)

    seen = set()
    for python in candidates:
        if not python or python in seen or not os.path.isfile(python):
            continue
        seen.add(python)
        if _has(python, module):
            _save(key, python)
            return python
    return sys.executable


def _has(python, module):
    try:
        done = subprocess.run([python, "-c", "import " + module],
                              capture_output=True, timeout=120)
        return done.returncode == 0
    except Exception:
        return False


PROBE_RESOLVE = (
    "import os, sys\n"
    "sys.path.append(os.path.join(os.environ['RESOLVE_SCRIPT_API'], 'Modules'))\n"
    "import DaVinciResolveScript\n"
)


def python_for_resolve():
    """
    A Python that can actually load fusionscript.dll.

    It cannot be worked out by `import`, the way the other interpreters are:
    Resolve's module is not installed anywhere, it loads from a folder you
    have to put on sys.path yourself, and the dll is only found once the
    environment variables are set.

    And the version that works DEPENDS ON YOUR RESOLVE. Measured on one
    machine, same day, same dll folder:

        Resolve 19 + Python 3.14   ->  crash, no message
        Resolve 21 + Python 3.13   ->  access violation, 0xC0000005
        Resolve 21 + Python 3.14   ->  works

    So the received wisdom "use 3.13, never 3.14" is true for 19 and exactly
    wrong for 21. There is no version rule worth hard-coding. Every candidate
    is launched and asked to load the dll for real, and the first one that
    survives is the answer.
    """
    memory = _remember()
    remembered = memory.get("python_resolve")
    if remembered and os.path.isfile(remembered) and _loads_resolve(remembered):
        return remembered

    api, _ = resolve_environment()
    if not api:
        return ""

    candidates = [os.environ.get("SHORTSFACTORY_PYTHON")]
    candidates += _from_file("python_resolve.txt")
    # Every version, newest first. The order is only a preference - whichever
    # one survives the probe wins, and which that is depends on the Resolve
    # installed, not on anything that can be decided here.
    for version in ("3.14", "3.13", "3.12", "3.11", "3.10"):
        candidates += _py_launcher(version)
    home = os.path.expanduser("~")
    for version in ("314", "313", "312", "311", "310"):
        candidates += sorted(glob.glob(r"C:\Python%s\python.exe" % version))
        candidates += sorted(glob.glob(os.path.join(
            home, "AppData", "Local", "Programs", "Python",
            "Python%s" % version, "python.exe")))
    # Where a CURRENT install actually lands. Not the Programs\Python\PythonXYZ
    # path every guide still repeats - a machine where Python was installed
    # correctly, today, has it here and nowhere else.
    for version in ("3.14", "3.13", "3.12", "3.11", "3.10"):
        candidates += sorted(glob.glob(os.path.join(
            home, "AppData", "Local", "Python",
            "pythoncore-%s-*" % version, "python.exe")))
    candidates += _py_launcher(None)
    candidates += [sys.executable]
    candidates += [_from_path(name) for name in ("python.exe", "python3.exe")]
    candidates += sorted(glob.glob(r"C:\Python3*\python.exe"))
    # last net: portable installs, which are registered nowhere
    for drive in ("C:", "D:", "E:"):
        candidates += sorted(glob.glob(drive + r"\*\python\python.exe"))
        candidates += sorted(glob.glob(drive + r"\*\*\python\python.exe"))

    seen = set()
    for python in candidates:
        if not python or python in seen or not os.path.isfile(python):
            continue
        seen.add(python)
        if _loads_resolve(python):
            _save("python_resolve", python)
            return python
    return ""


def _from_file(name):
    """A path a human wrote in _library. What a human writes always wins."""
    path = os.path.join(LIBRARY, name)
    if not os.path.isfile(path):
        return []
    try:
        with io.open(path, encoding="utf-8", errors="replace") as handle:
            return [line.strip().strip('"') for line in handle
                    if line.strip() and not line.strip().startswith("#")]
    except OSError:
        return []


def _py_launcher(version):
    """
    What the `py` launcher knows about the installed Pythons.

    It is the only source that knows every registered one, wherever it was put.
    It does not know about portable copies - those are searched for separately.
    """
    try:
        done = subprocess.run(["py", "--list-paths"], capture_output=True,
                              encoding="utf-8", errors="replace", timeout=60)
    except Exception:
        return []
    found = []
    for line in (done.stdout or "").splitlines():
        parts = line.split()
        if not parts or not line.strip().startswith("-"):
            continue
        tag = parts[0].lstrip("-")
        path = line.split("\t")[-1].strip() if "\t" in line else parts[-1]
        if not path.lower().endswith("python.exe"):
            continue
        if version is None or tag.startswith(version):
            found.append(path)
    return found


def _loads_resolve(python):
    api, lib = resolve_scripting()
    if not api:
        return False
    environment = dict(os.environ)
    environment["RESOLVE_SCRIPT_API"] = api
    if lib:
        environment["RESOLVE_SCRIPT_LIB"] = lib
    try:
        done = subprocess.run([python, "-c", PROBE_RESOLVE],
                              capture_output=True, timeout=120,
                              env=environment)
        return done.returncode == 0
    except Exception:
        return False


# --------------------------------------------------------------- reporting


def report():
    api, lib = resolve_scripting()
    rows = [
        ("root", ROOT),
        ("ffmpeg", ffmpeg() or "MISSING"),
        ("ffprobe", ffprobe() or "MISSING"),
        ("Resolve API", api or "MISSING"),
        ("fusionscript", lib or "MISSING"),
        ("this python", sys.executable),
    ]
    for label, value in rows:
        print("  %-14s %s" % (label, value))


if __name__ == "__main__":
    print("What the factory found on this computer:")
    report()
    print()
    print("  python with Pillow        " + python_with("PIL"))
    print("  python with faster-whisper  " + python_with("faster_whisper"))
    print()
    print("Remembered in " + CACHE)
