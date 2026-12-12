#!/usr/bin/env python
"""
make_broll_images.py - turn still images into moving b-roll.

    python make_broll_images.py 5                 every image in project 5
    python make_broll_images.py 5 --seconds 3     how long each clip lasts
    python make_broll_images.py 5 --zoom 1.18     how far it moves
    python make_broll_images.py 5 --motion left   one move for every image
    python make_broll_images.py 5 --fit cover     always fill the frame
    python make_broll_images.py 5 --force         redo clips already made
    python make_broll_images.py --list            which projects have images
    python make_broll_images.py --shared          do the shared _library\\images

A still on a timeline reads as a slide. The same still, moving slowly, reads
as a shot. That is the whole difference.

WHERE THE IMAGES COME FROM. Anywhere: an AI image generator, a product
screenshot, a photograph. Drop them into the project's `05_images` folder, or
into `_library\\images` to share them across projects.

WHAT IT DOES WITH THEM

  Six moves - push in, pull out, pan left, pan right, tilt up, tilt down.
  By default they rotate from one image to the next, so a run of stills never
  repeats the same move twice in a row. Every move eases in and out instead of
  starting and stopping dead.

  A vertical image fills the frame. A wide or square one is shown whole, over
  a blurred, darkened copy of itself - cropping a wide image to vertical
  throws away the sides, and the sides are usually where the subject is.

  The clip is rendered at the project's own frame rate and runs a little
  longer than the longest shot the project allows, so the build always has
  room to cut it.

  A clip already made with the same settings is skipped, so running it again
  after adding two new images only renders those two.

WHY IT IS BAKED IN. Resolve's API cannot keyframe a zoom - there is no way to
ask it for a move from the outside. So the movement is rendered into an mp4
before Resolve ever sees the file.
"""

import io
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import paths

ROOT = paths.ROOT
FFMPEG = paths.ffmpeg()

WIDTH, HEIGHT = 1080, 1920
IMAGE_DIR = "05_images"
SHARED = os.path.join(ROOT, "_library", "images")
OUT_DIR = "02_video"
RECORD = "_stills.json"

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
MOTIONS = ("in", "left", "out", "right", "up", "down")

# The move is worked out on a copy this many times the output size. zoompan
# steps in whole pixels, so without the headroom a slow move arrives as a
# visible stair-step. Four is smooth; more only costs time and memory.
OVERSAMPLE = 4

README = """IMAGES
======

Drop stills in here and press the "Turn stills into b-roll" button. Each one
becomes a short clip that moves - push in, pull out, pan or tilt - and lands
in 02_video, ready for the build.

WHERE TO GET THEM
  An AI image generator
  A screenshot of your own product
  A photograph

WHAT WORKS BEST
  Vertical images fill the whole frame.
  Wide or square ones are shown whole, over a blurred copy of themselves.
  Bigger than 1080x1920 if you can - the move crops as it goes, and a small
  image softens once it is scaled past its own size.

The originals stay here. Only the moving copies go to 02_video, so you can
redo them with other settings whenever you like (add --force).
"""


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def slots():
    return [name for name in sorted(os.listdir(ROOT))
            if re.match(r"^\d{2}_", name)
            and os.path.isdir(os.path.join(ROOT, name))]


def find_slot(token):
    token = str(token).strip()
    if not token:
        return None
    if token.isdigit():
        prefix = "%02d_" % int(token)
        return next((n for n in slots() if n.startswith(prefix)), None)
    return next((n for n in slots() if n.lower().startswith(token.lower())), None)


def images_in(folder):
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder))
            if name.lower().endswith(IMAGE_EXT) and not name.startswith("_")]


def project_timing(slot):
    """The project's frame rate, and how long a clip should run for it."""
    fps, longest = 24.0, 2.5
    if slot:
        try:
            with io.open(os.path.join(ROOT, slot, "project.json"), encoding="utf-8-sig") as handle:
                config = json.load(handle)
            fps = float((config.get("timeline") or {}).get("fps") or fps)
            longest = float((config.get("edit") or {}).get("max_shot_seconds") or longest)
        except (OSError, ValueError, TypeError):
            pass
    # half a second of spare so the cutter never runs out of picture
    return fps, max(2.0, longest + 0.5)


def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as image:
            return image.size
    except Exception:
        return None


def even(number):
    number = int(round(number))
    return number - (number % 2)


def motion_expressions(motion, zoom, frames):
    """
    zoompan expressions for one move, eased with a smoothstep so the move
    starts and ends softly - a linear move reads as a machine.
    """
    last = max(1, frames - 1)
    ease = "(st(0,min(on/%d,1))*0+ld(0)*ld(0)*(3-2*ld(0)))" % last
    centre_x = "iw/2-(iw/zoom/2)"
    centre_y = "ih/2-(ih/zoom/2)"
    if motion == "in":
        return "1+%.6f*%s" % (zoom - 1.0, ease), centre_x, centre_y
    if motion == "out":
        return "%.6f-%.6f*%s" % (zoom, zoom - 1.0, ease), centre_x, centre_y
    # pans and tilts hold a steady zoom so there is picture to travel across
    hold = "%.6f" % zoom
    if motion == "left":
        return hold, "(iw-iw/zoom)*(1-%s)" % ease, centre_y
    if motion == "right":
        return hold, "(iw-iw/zoom)*%s" % ease, centre_y
    if motion == "up":
        return hold, centre_x, "(ih-ih/zoom)*(1-%s)" % ease
    return hold, centre_x, "(ih-ih/zoom)*%s" % ease          # down


def render(source, target, seconds, zoom, motion, fit, fps):
    """One still, one move. Returns an empty string, or what went wrong."""
    frames = max(2, int(round(seconds * fps)))
    size = image_size(source)
    aspect = (size[0] / float(size[1])) if size and size[1] else 0.5625

    # near 9:16 already, or asked to: fill the frame. Otherwise show it whole.
    cover = fit == "cover" or (fit == "auto" and 0.5 <= aspect <= 0.62)
    z, x, y = motion_expressions(motion, zoom, frames)

    if cover:
        graph = (
            "[0:v]scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos,"
            "crop=%d:%d,setsar=1,"
            "zoompan=z='%s':x='%s':y='%s':d=%d:s=%dx%d:fps=%.3f,"
            "format=yuv420p[out]"
            % (WIDTH * OVERSAMPLE, HEIGHT * OVERSAMPLE,
               WIDTH * OVERSAMPLE, HEIGHT * OVERSAMPLE,
               z, x, y, frames, WIDTH, HEIGHT, fps))
    else:
        ratio = min(WIDTH / float(size[0]), HEIGHT / float(size[1])) if size else 1.0
        front_w = even(size[0] * ratio) if size else WIDTH
        front_h = even(size[1] * ratio) if size else even(WIDTH / aspect)
        graph = (
            # behind: the same picture filling the frame, blurred and darker
            "[0:v]scale=%d:%d:force_original_aspect_ratio=increase,"
            "crop=%d:%d,boxblur=luma_radius=40:luma_power=2,"
            "eq=brightness=-0.08:saturation=0.75,setsar=1,loop=loop=-1:size=1,"
            "fps=%.3f,trim=end_frame=%d[bg];"
            # in front: the whole picture, moving
            "[0:v]scale=%d:%d:flags=lanczos,setsar=1,"
            "zoompan=z='%s':x='%s':y='%s':d=%d:s=%dx%d:fps=%.3f[fg];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,format=yuv420p[out]"
            % (WIDTH, HEIGHT, WIDTH, HEIGHT, fps, frames,
               front_w * OVERSAMPLE, front_h * OVERSAMPLE,
               z, x, y, frames, front_w, front_h, fps))

    command = [
        FFMPEG, "-y", "-i", source,
        "-filter_complex", graph, "-map", "[out]",
        "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-r", "%.3f" % fps,
        "-movflags", "+faststart", "-an", target,
    ]
    done = subprocess.run(command, capture_output=True,
                          encoding="utf-8", errors="replace")
    if done.returncode != 0 or not os.path.isfile(target):
        tail = [l for l in (done.stderr or "").splitlines() if l.strip()][-2:]
        return " / ".join(tail) if tail else "code %d" % done.returncode
    return ""


def slug(path):
    base = os.path.splitext(os.path.basename(path))[0].lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return re.sub(r"-+", "-", base) or "still"


def load_record(out_folder):
    try:
        with io.open(os.path.join(out_folder, RECORD), encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def do_folder(folder, out_folder, settings, label, force):
    images = images_in(folder)
    if not images:
        return 0

    os.makedirs(out_folder, exist_ok=True)
    readme = os.path.join(folder, "READ ME - what goes here.txt")
    if not os.path.isfile(readme):
        io.open(readme, "w", encoding="utf-8").write(README)

    record = load_record(out_folder)
    say("[%s] %d images" % (label, len(images)))
    made = skipped = 0
    for index, image in enumerate(images):
        motion = settings["motion"]
        if motion == "auto":
            motion = MOTIONS[index % len(MOTIONS)]
        name = "still-%s.mp4" % slug(image)
        target = os.path.join(out_folder, name)
        wanted = {"motion": motion, "seconds": round(settings["seconds"], 3),
                  "zoom": round(settings["zoom"], 3), "fit": settings["fit"],
                  "fps": settings["fps"], "source_mtime": int(os.path.getmtime(image))}
        if (not force and os.path.isfile(target) and record.get(name) == wanted):
            skipped += 1
            continue
        problem = render(image, target, settings["seconds"], settings["zoom"],
                         motion, settings["fit"], settings["fps"])
        if problem:
            say("   %-34s FAILED: %s" % (os.path.basename(image)[:34], problem[:70]))
            continue
        record[name] = wanted
        made += 1
        say("   %-34s -> %-30s %s" % (os.path.basename(image)[:34], name[:30], motion))

    try:
        with io.open(os.path.join(out_folder, RECORD), "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=1)
    except OSError:
        pass
    if skipped:
        say("   %d already made with these settings (--force redoes them)" % skipped)
    return made


def main():
    args = sys.argv[1:]

    if not FFMPEG:
        say("Cannot find ffmpeg. Press the Doctor button.")
        return

    def value(flag, fallback):
        if flag in args and len(args) > args.index(flag) + 1:
            return args[args.index(flag) + 1]
        return fallback

    if "--list" in args:
        say("%-38s %s" % ("PROJECT", "IMAGES"))
        say("-" * 56)
        for slot in slots():
            count = len(images_in(os.path.join(ROOT, slot, IMAGE_DIR)))
            say("%-38s %s" % (slot[:38], count or "-"))
        say()
        say("%-38s %s" % ("_library\\images (shared)", len(images_in(SHARED)) or "-"))
        return

    motion = value("--motion", "auto").lower()
    if "--out" in args:
        motion = "out"
    if motion not in MOTIONS + ("auto",):
        say("Unknown --motion '%s'. Use one of: auto, %s" % (motion, ", ".join(MOTIONS)))
        return
    fit = value("--fit", "auto").lower()
    if fit not in ("auto", "cover", "contain"):
        say("Unknown --fit '%s'. Use auto, cover or contain." % fit)
        return
    try:
        zoom = max(1.02, min(1.6, float(value("--zoom", "1.14"))))
    except ValueError:
        zoom = 1.14
    force = "--force" in args

    targets = [a for a in args if not a.startswith("--")]
    for flag in ("--seconds", "--zoom", "--motion", "--fit"):
        taken = value(flag, None)
        if taken in targets:
            targets.remove(taken)

    def settings_for(slot):
        fps, seconds = project_timing(slot)
        try:
            seconds = max(1.0, min(10.0, float(value("--seconds", seconds))))
        except ValueError:
            pass
        return {"motion": motion, "zoom": zoom, "fit": fit,
                "fps": fps, "seconds": seconds}

    if "--shared" in args:
        settings = settings_for(None)
        made = do_folder(SHARED, os.path.join(ROOT, "Clips", "temp_pexels"),
                         settings, "shared library", force)
        say()
        say("%d clips added to the shared pool." % made)
        return

    chosen = []
    if targets:
        for token in targets:
            slot = find_slot(token)
            if slot:
                chosen.append(slot)
            else:
                say("Cannot find project '%s'." % token)
    else:
        chosen = [slot for slot in slots()
                  if images_in(os.path.join(ROOT, slot, IMAGE_DIR))]

    if not chosen:
        say("No project has images yet.")
        say()
        say("Put some in <project>\\%s and run this again." % IMAGE_DIR)
        say("Anything works - generated stills, screenshots, photographs.")
        return

    made = 0
    for slot in chosen:
        settings = settings_for(slot)
        say("%s: %.1fs each at %g fps, zoom %.2f, motion %s, fit %s"
            % (slot, settings["seconds"], settings["fps"], zoom, motion, fit))
        made += do_folder(os.path.join(ROOT, slot, IMAGE_DIR),
                          os.path.join(ROOT, slot, OUT_DIR),
                          settings, slot, force)

    say()
    say("%d clips written into 02_video. Press BUILD and they are used" % made)
    say("like any other b-roll.")


if __name__ == "__main__":
    main()
