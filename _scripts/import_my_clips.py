#!/usr/bin/env python
"""
import_my_clips.py - brings your own footage into the factory.

    python import_my_clips.py                 takes everything from the Desktop folder
    python import_my_clips.py --list          shows what it would do, copies nothing
    python import_my_clips.py "C:\\some\\x.mp4"  one file, or one folder
    python import_my_clips.py --broll         comes in as ordinary b-roll, not as a screen
    python import_my_clips.py --move          moves instead of copying
    python import_my_clips.py --with-audio    keeps the audio track
    python import_my_clips.py --no-frame      leaves a 16:9 clip exactly as it is

Stock footage says "a clip about security". Your own footage says "look".

The problem is not where you put the file, it is what is inside it: phones and
Game Bar write HEVC with a variable frame rate, and Resolve either refuses to
open it or opens it and drifts slowly out of sync across the edit. So every
file is checked before it comes in, and only the ones that need it are
re-encoded.

The filename is not cosmetic. `tag_clips.py` pulls the words out of it that the
build uses to match a clip to the right phrase, so

    kitchen-before-after-clean.mp4  works
    IMG_4471.mp4                    means nothing to anybody

A 16:9 frame dropped whole into a vertical one takes up a fifth of the screen
and cannot be read on a phone. So horizontal footage is cropped to 4:3 - taller,
therefore bigger - and laid over a blurred copy of itself that fills the rest of
the frame. The background is the same clip: the colours match on their own, and
the eye does not see two black bars, it sees a picture.

The frame is baked with ffmpeg before the import, not in Resolve. The Resolve
API cannot build a blurred layer under a clip, and if it could it would be
re-rendered on every build.

After importing it runs the tagging and the measuring by itself, so the footage
is ready for a build.
"""

import json
import os
import re
import shutil
import subprocess
import sys

import paths

ROOT = paths.ROOT
SCREENS = os.path.join(ROOT, "Clips", "screen_recordings")
POOL = os.path.join(ROOT, "Clips", "temp_pexels")
SCRIPTS = os.path.join(ROOT, "_scripts")

# where you drop files without having to think about where the factory is
DROP = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop",
                    "ShortsFactory - my clips")
DROP_FALLBACK = os.path.join(os.path.expanduser("~"), "Desktop",
                             "ShortsFactory - my clips")

FFMPEG = paths.ffmpeg()
FFPROBE = paths.ffprobe()

PYTHON = sys.executable

VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v", ".mkv", ".avi", ".mts", ".m2ts")

DROP_README = """MY CLIPS
========

Drop anything you film in here: screen recordings, phone footage, camera.
Then press the import button and they go where they belong.

NAME THE FILES LIKE A HUMAN. The build takes the words it matches against
your script straight out of the file name:

    kitchen-before-after-clean.mp4
    env-with-the-key-in-it.mp4
    cursor-writes-cors-star.mp4

    IMG_4471.mp4        <- says nothing, lands at random in the edit

Vertical 1080x1920 is ideal. Landscape works too: it becomes a 4:3 panel over
a blurred copy of itself, so nothing you are showing gets cropped away. To
have it fill the whole frame instead, run the button with --no-frame.

Files stay here after importing - they are copied, not moved. Delete them
yourself whenever you like, or use --move.
"""


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def drop_folder():
    """The folder on the Desktop, created the first time this runs."""
    for candidate in (DROP, DROP_FALLBACK):
        if os.path.isdir(os.path.dirname(candidate)):
            if not os.path.isdir(candidate):
                os.makedirs(candidate)
                with open(os.path.join(candidate, "READ ME - how to add clips.txt"),
                          "w", encoding="utf-8") as handle:
                    handle.write(DROP_README)
                say("Made the folder: %s" % candidate)
            return candidate
    return None


def probe(path):
    """Codec, size, framerate - everything needed to decide copy or convert."""
    command = [
        FFPROBE, "-v", "error",
        "-select_streams", "v:0",
        "-show_entries",
        "stream=codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate",
        "-show_entries", "format=duration",
        "-of", "json", path,
    ]
    try:
        done = subprocess.run(command, capture_output=True, timeout=60,
                              encoding="utf-8", errors="replace")
        data = json.loads(done.stdout or "{}")
    except Exception:
        return None
    streams = data.get("streams") or []
    if not streams:
        return None
    stream = streams[0]

    def rate(text):
        try:
            top, bottom = str(text or "0/1").split("/")
            return float(top) / float(bottom or 1)
        except (ValueError, ZeroDivisionError):
            return 0.0

    return {
        "codec": stream.get("codec_name") or "",
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "pix_fmt": stream.get("pix_fmt") or "",
        "r_fps": rate(stream.get("r_frame_rate")),
        "avg_fps": rate(stream.get("avg_frame_rate")),
        "seconds": float((data.get("format") or {}).get("duration") or 0),
    }


def needs_convert(info):
    """
    Why a file gets re-encoded instead of copied.

    Resolve is fine with H.264 in an mp4 at a steady framerate. Everything else
    is a gamble: HEVC from a phone often will not decode at all, 10-bit ends up
    with the wrong colours, and a variable framerate looks right for the first
    five seconds and then drifts away from the voice.
    """
    if info is None:
        return "cannot be read - re-encoding it and we will see"
    if info["codec"] not in ("h264",):
        return "codec %s" % (info["codec"] or "necunoscut")
    if info["pix_fmt"] not in ("yuv420p", "yuvj420p"):
        return "pix_fmt %s" % info["pix_fmt"]
    if info["avg_fps"] and info["r_fps"] and info["r_fps"] > info["avg_fps"] * 1.15:
        return "framerate variabil (%.0f/%.0f)" % (info["r_fps"], info["avg_fps"])
    if info["avg_fps"] > 61:
        return "%.0f fps" % info["avg_fps"]
    return ""


def slugify(name):
    base = os.path.splitext(os.path.basename(name))[0]
    base = base.lower()
    replacements = {"ă": "a", "â": "a", "î": "i", "ș": "s", "ş": "s",
                    "ț": "t", "ţ": "t"}
    for bad, good in replacements.items():
        base = base.replace(bad, good)
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return re.sub(r"_+", "_", base) or "clip"


def free_name(folder, stem):
    candidate = stem + ".mp4"
    counter = 2
    while os.path.exists(os.path.join(folder, candidate)):
        candidate = "%s_%d.mp4" % (stem, counter)
        counter += 1
    return candidate


FRAME_WIDTH = 1080
FRAME_HEIGHT = 1920

# where the top of the panel sits, as a share of the room left over. Low
# because the subtitles live at 62% of the frame height - the panel has to
# finish above them or the two fight over the same pixels.
PANEL_TOP = 0.26


def frame_filter(top=PANEL_TOP, anchor="stanga", zoom=1.0):
    """
    A 4:3 panel of the recording over a blurred, filled copy of itself.

    Two things this gets wrong if you are not careful, both learned the hard
    way on a 4K terminal recording:

    `anchor` - a centred 4:3 crop of a 16:9 screen throws away 480 pixels from
    each side, and on a terminal or an editor the left edge is where every line
    starts. So the default hugs the left and spends the whole loss on the right,
    which is usually empty. Photography wants "centru"; screens want "stanga".

    `zoom` - 2880 source pixels squeezed into a 1080-wide panel is a third of
    original size, and a phone cannot read that. Above 1 the crop keeps less of
    the frame, so what it does keep arrives bigger. 1.5 is about the point where
    terminal text becomes comfortable.

    The blur is boxblur rather than gblur: several times faster, and nobody has
    ever looked at a background and wished it were blurred more precisely. It is
    darkened and desaturated so the panel is clearly the thing being looked at.
    """
    panel_w = FRAME_WIDTH
    panel_h = int(round(FRAME_WIDTH * 3 / 4.0))
    panel_h -= panel_h % 2
    y = int(round((FRAME_HEIGHT - panel_h) * top))

    zoom = max(1.0, float(zoom or 1.0))
    # the biggest 4:3 window that fits, then divided by the zoom
    keep_h = "min(ih,iw*3/4)/%s" % ("%.4f" % zoom)
    keep_w = "(%s)*4/3" % keep_h
    if anchor.startswith("centru"):
        crop_x, crop_y = "(iw-ow)/2", "(ih-oh)/2"
    elif anchor.startswith("dreapta"):
        crop_x, crop_y = "iw-ow", "0"
    else:
        crop_x, crop_y = "0", "0"

    return (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=%d:%d:force_original_aspect_ratio=increase,"
        "crop=%d:%d,boxblur=luma_radius=40:luma_power=2,"
        "eq=brightness=-0.10:saturation=0.55[b];"
        "[fg]crop=w='%s':h='%s':x='%s':y='%s',"
        "scale=%d:%d,"
        # a hairline edge so the panel reads as a panel and not as a patch of
        # sharpness floating in the blur
        "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.12:t=3[f];"
        "[b][f]overlay=x=(W-w)/2:y=%d"
        % (FRAME_WIDTH, FRAME_HEIGHT, FRAME_WIDTH, FRAME_HEIGHT,
           keep_w, keep_h, crop_x, crop_y, panel_w, panel_h, y)
    )


def convert(source, target, keep_audio, framed=False, top=PANEL_TOP,
            anchor="stanga", zoom=1.0):
    command = [FFMPEG, "-y", "-i", source]
    if framed:
        command += ["-filter_complex", frame_filter(top, anchor, zoom)]
    else:
        command += ["-map", "0:v:0"]
    command += [
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p",
        # a steady framerate is the whole point: without -vsync cfr a phone
        # clip keeps its variable timing and slides out of sync in Resolve
        "-vsync", "cfr", "-r", "30",
        "-movflags", "+faststart",
    ]
    if keep_audio:
        command += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "160k"]
    else:
        command += ["-an"]
    command.append(target)
    done = subprocess.run(command, capture_output=True,
                          encoding="utf-8", errors="replace")
    if done.returncode != 0 or not os.path.isfile(target):
        tail = [l for l in (done.stderr or "").splitlines() if l.strip()][-1:]
        return tail[0] if tail else "cod %d" % done.returncode
    return ""


def sources_from(arguments):
    """Every video in the folders and files named, or in the drop folder."""
    paths = []
    explicit = [a for a in arguments if not a.startswith("--")]
    if not explicit:
        folder = drop_folder()
        explicit = [folder] if folder else []
    for entry in explicit:
        if os.path.isfile(entry) and entry.lower().endswith(VIDEO_EXT):
            paths.append(entry)
        elif os.path.isdir(entry):
            for name in sorted(os.listdir(entry)):
                full = os.path.join(entry, name)
                if os.path.isfile(full) and name.lower().endswith(VIDEO_EXT):
                    paths.append(full)
        else:
            say("Cannot find: %s" % entry)
    return paths


def run_after(script, arguments=None):
    path = os.path.join(SCRIPTS, script)
    if not os.path.isfile(path):
        return
    say()
    say("--- %s" % script)
    subprocess.run([PYTHON, path] + (arguments or []), cwd=SCRIPTS)


def main():
    arguments = sys.argv[1:]
    dry = ("--list" in arguments
           or "--dry" in arguments)
    move = "--move" in arguments
    keep_audio = "--with-audio" in arguments
    as_broll = "--broll" in arguments
    no_frame = "--no-frame" in arguments or "--fara-rama" in arguments
    top = PANEL_TOP
    # screens start their lines at the left edge; a photograph does not care
    anchor = "centru" if as_broll else "stanga"
    # a 4K terminal shrunk to a 1080-wide panel is a third of original size and
    # unreadable on a phone; 1.5 is where the text comes back. A photograph
    # loses nothing by staying whole, so b-roll keeps its full frame.
    zoom = 1.0 if as_broll else 1.5
    for argument in arguments:
        if argument.startswith("--top=") or argument.startswith("--sus="):
            try:
                top = max(0.0, min(0.8, float(argument.split("=", 1)[1])))
            except ValueError:
                pass
        elif argument.startswith("--anchor=") or argument.startswith("--ancora="):
            anchor = argument.split("=", 1)[1].strip().lower() or anchor
        elif argument.startswith("--zoom="):
            try:
                zoom = max(1.0, min(3.0, float(argument.split("=", 1)[1])))
            except ValueError:
                pass

    target_folder = POOL if as_broll else SCREENS
    prefix = "mine-" if as_broll else "screen_"
    os.makedirs(target_folder, exist_ok=True)

    if not os.path.isfile(FFPROBE):
        say("Cannot find ffprobe - I cannot check the files.")
        say("  " + FFPROBE)
        return

    sources = sources_from(arguments)
    if not sources:
        folder = drop_folder()
        say("No clips to import.")
        if folder:
            say("Put the files in:")
            say("  " + folder)
        return

    say("%d files to check. Going into: %s"
        % (len(sources), os.path.basename(target_folder)))
    say()

    imported, converted, failed, skipped = 0, 0, 0, 0
    for source in sources:
        info = probe(source)
        stem = prefix + slugify(source)
        reason = needs_convert(info)

        landscape = bool(info and info["width"] > info["height"])
        framed = landscape and not no_frame
        if framed and not reason:
            reason = "landscape - putting it in a 4:3 frame over a blurred background"
        elif framed:
            reason += " + 4:3 frame over a blurred background"

        shape = ""
        if info and info["width"]:
            shape = "%dx%d" % (info["width"], info["height"])
            if landscape:
                shape += " orizontal"
        seconds = (info or {}).get("seconds") or 0

        letters = len(re.sub(r"[^a-z]", "", slugify(source)))
        say("%s   %s %s" % (os.path.basename(source), shape,
                            ("%.0fs" % seconds) if seconds else ""))
        if letters <= 6:
            say("   ! the name says nothing about what it shows - the build cannot match it to any line")

        if dry:
            say("   -> %s%s" % (stem + ".mp4",
                               ("  (reconvertit: %s)" % reason) if reason else "  (copiat)"))
            say()
            continue

        name = free_name(target_folder, stem)
        target = os.path.join(target_folder, name)

        if reason:
            say("   reconvertesc: %s" % reason)
            error = convert(source, target, keep_audio, framed, top,
                            anchor, zoom)
            if error:
                say("   FAILED: %s" % error)
                failed += 1
                say()
                continue
            converted += 1
            if move:
                try:
                    os.remove(source)
                except OSError:
                    pass
        else:
            try:
                if move:
                    shutil.move(source, target)
                else:
                    shutil.copy2(source, target)
            except OSError as error:
                say("   FAILED: %s" % error)
                failed += 1
                say()
                continue

        imported += 1
        say("   -> %s" % name)
        say()

    if dry:
        say("Preview only. Run without --list to actually import them.")
        return

    say("Imported %d (%d re-encoded, %d failed, %d skipped)."
        % (imported, converted, failed, skipped))

    if imported:
        run_after("tag_clips.py")
        run_after("warm_cache.py")
        say()
        say("Done. Button 5 uses them from the next build on.")
        if not as_broll:
            say("How often they appear is set in project.json:")
            say('  "edit": { "screen_ratio": 0.6, "screen_max": 3 }')


if __name__ == "__main__":
    main()
