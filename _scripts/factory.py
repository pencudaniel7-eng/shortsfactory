#!/usr/bin/env python
"""
ShortsFactory - build a DaVinci Resolve project out of a numbered asset folder.

    python factory.py list
    python factory.py new "nume scurt"
    python factory.py use 12
    python factory.py scan 12
    python factory.py build 12
    python factory.py doctor

No command builds whatever active.txt points at, which is what the .bat files
and the Resolve Scripts menu entry use.
"""

import json
import os
import random
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_layout import build_audio_fcpxml

import paths

ROOT = paths.ROOT
ACTIVE_FILE = os.path.join(ROOT, "active.txt")

# every render lands here, not scattered through the project folders
RENDER_DIR = os.path.join(ROOT, "_render")

# how long an exported copy of the captions template stays usable
TEMPLATE_CACHE_HOURS = 24

FFMPEG = paths.ffmpeg()
FFPROBE = paths.ffprobe()

SUBFOLDERS = ["01_voice", "02_video", "03_sfx", "04_srt", "05_images", "_out"]
VIDEO_EXT = (".mp4", ".mov", ".mxf", ".webm", ".m4v", ".avi")
AUDIO_EXT = (".wav", ".mp3", ".aac", ".m4a", ".flac")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr")

DEFAULT_PROJECT = {
    "_help": "The options are explained in README.txt in this folder.",
    "name": "",
    "template_project": "ShortsFactory TEMPLATE",
    "timeline": {"width": 1080, "height": 1920, "fps": 24},

    "captions": {
        "enabled": True,
        "srt": "auto",
        "case": "keep",
        "remove_punctuation": True,
        "template_bin": "Captions Templates",
        "template_name": "Text+",
        "mode": "words",
        "font": "",
        "size": 0,
        "color": "",
        "height": 0.62,
    },

    "hook": {
        "card": True,
        "seconds": 1.6,
        "text": "",
        "template_name": "",
        "size": 0.16,
        "height": 0.55,
        "color": "#FFFFFF",
        "line_width": 18,
        "hide_captions_under": True,
    },

    "edit": {
        "auto_fill_shots": True,
        "clips_folder": "",
        "screen_folder": "",
        "screen_ratio": 0.6,
        "screen_bonus": 3.0,
        "screen_max": 3,
        "screen_gap": 2,
        "screen_fill": False,
        "random_clips": True,
        "match_footage_to_words": True,
        "min_shots": 8,
        "max_shots": 10,
        "use_every_clip": False,
        "max_shot_seconds": 2.5,
        "tint_opacity": 20,
        "tint_color": "black",
        "fit_clips_to_frame": True,
        "punch_in": 0.0,
        "alternate_flip": False,
        "markers_on_beats": True,
        "color_code_clips": True,
        "adjustment_layer": True,
        "grade_saturation": 25,
        "images_on_v2": True,
        "exclude_words": [],
    },

    "audio": {
        "mode": "tracks",
        "use_library": True,
        "music_file": "",
        "music_gain_db": -20,
        "tighten_pauses": True,
        "pause_seconds": 0.25,
        "normalise_voice": True,
        "voice_lufs": -14,
        "duck_music": True,
        "duck_ratio": 8,
        "sfx_on_cuts": True,
        "sfx_cut_chance": 0.6,
        "sfx_min_spacing": 0.9,
        "sfx_cut_file": "",
        "sfx_gain_db": -9,
        "riser_before_last_beat": True,
        "ding_on_last_beat": True,
        "impact_on_cta": True,
    },

    "render": {
        "queue_job": True,
        "start_render": False,
        "bitrate_kbps": 20000,
        "format": "mp4",
        "codec": "H264",
        "output_dir": "",
    },
}

README = """ShortsFactory - one short's folder
=====================================

You put files in here and press the buttons in the folder above. No code.

  01_voice\\    the voice (a single file)
  02_video\\    clips for this short only
  03_sfx\\      music and effects - optional; leave it empty and the build
                takes them from the shared _library\\sfx and _library\\music
  04_srt\\      the subtitles (button 3 makes them)
  05_images\\   stills: a product screenshot, a logo
  _out\\        renders and the audio mixdown

project.json - the options
shots.json   - which clip runs when


THE EDIT  (the "edit" block)
----------------------------

auto_fill_shots     true  if shots.json is empty, choose the shots itself
clips_folder        ""    where b-roll comes from when 02_video is empty;
                          defaults to Clips\\temp_pexels next to the factory
random_clips        true  pick from the shared folder at random; never repeat
                          a clip until every other one has been used
min_shots           8     fewest shots in the clip
max_shots           10    and most - a number between the two, every build
use_every_clip      false true = cut as often as needed to fit them all in
max_shot_seconds    2.5   no shot longer than this; 1.5 = an aggressive cut
tint_opacity        20    a colour layer over the b-roll, like a solid layer
                          at 20% in Photoshop; 0 = none
tint_color          black the layer colour: black, white, #101828 and so on
fit_clips_to_frame  true  landscape clips scale up to fill the 9:16 frame
punch_in            0     1.06 = a fixed 6% zoom on every shot
alternate_flip      false true = mirror every second shot, useful when the
                          same clip shows up more than once
markers_on_beats    true  a marker on every line
color_code_clips    true  b-roll orange, captions green, images blue
adjustment_layer    true  a GRADE track with an empty Adjustment Clip over the
                          b-roll, for the look you build yourself
grade_saturation    25    saturation applied straight to the b-roll clips
                          (50 = neutral, 25 = half, 0 = leave it alone).
                          It goes on the clips, not the Adjustment Clip: the
                          API cannot see colour nodes on an adjustment layer
images_on_v2        true  stills from 05_images go on V2
screen_ratio        0.6   how often a screen recording is used instead of stock
screen_max          3     at most this many screens in one clip
screen_fill         false false = a landscape screen stays a band in the middle
                          so nothing you are showing gets cropped away
exclude_words       words that push clips out of the pool - for when a
                    search keeps bringing back something unrelated


THE HOOK CARD  (the "hook" block)
---------------------------------

The first frame decides everything. The build puts big text over the whole
frame at second zero, before the b-roll gets a chance to look like stock.

card         true  place the card
seconds      1.6   how long it stays
text         ""    empty = take the HOOK line from 00_script.txt
size         0.16  the largest size; it drops on its own if the text is long
line_width   18    characters per line before it wraps
height       0.55  a little above centre
color        "#FFFFFF"

The voice has to say the SAME words at the same moment. When it does not, the
brief in _out warns you.


AUDIO  (the "audio" block)
--------------------------

Audio arrives on separate tracks, every clip movable on its own:

  A1  the voice
  A2  one effect on each cut
  A3  accents: a riser before the end, a ding on the CTA
  A4  music, cut to the length of the voice and pushed down under it

use_library            true  when 03_sfx is empty, take effects and music
                             from the shared _library
mode                   "tracks"     separate tracks (recommended)
                       "mixdown"    everything into one wav, made with ffmpeg
                       "voice_only" the voice alone, the rest is yours
music_file             ""    a file name from 03_sfx; empty = the longest one
normalise_voice        true  brings the voice to the level TikTok and IG use
voice_lufs             -14   the loudness target; -16 is gentler
duck_music             true  music steps back under every word instead of
                             sitting at one volume over the voice
duck_ratio             8     how far it steps back; 4 = subtle, 12 = hard
music_gain_db          -20   how loud the music sits under the voice
sfx_on_cuts            true  effects on cuts, picked at random from whatever
                             sounds like a whoosh, a pop or an impact
sfx_cut_chance         0.6   what share of cuts get one (1 = all of them)
sfx_min_spacing        0.9   the fewest seconds between two effects
sfx_cut_file           ""    name one file here to always use the same sound
sfx_gain_db            -9    how loud the effects are
riser_before_last_beat true  a riser before the ending
ding_on_last_beat      true  a ding on the CTA

How it works: the Resolve API cannot place audio clips on a timeline - every
call comes back empty. It imports FCPXML without complaint, so the whole
arrangement is written as a file and Resolve builds the tracks itself. The
file stays in _out\\_audio.fcpxml.


CAPTIONS  (the "captions" block)
--------------------------------

enabled             true/false
srt                 "auto" takes the first .srt in 04_srt
case                keep | upper | lower | title
remove_punctuation  true strips punctuation
font                "" keeps the template font; "Anton" changes it
size                0 keeps it; 0.10 is a good size on vertical
color               "" keeps it; "#FFD400" changes it
height              0 keeps it; 0.27 sits a little above the bottom


RENDER
------

queue_job        true  add a job to the Render Queue
start_render     false true = start the render itself
bitrate_kbps     20000 good for 1080x1920


SHOTS.JSON
----------

  { "start": 0.0, "end": 1.4, "file": "phone.mp4", "in": 0, "note": "It's 1AM" }

  start / end  the second on the timeline
  file         a file name from 02_video
  in           which second of the source to cut from

Delete the file and it is written again. Leave "file" empty and the build
fills it in, then saves it back so you can adjust.


WHAT STAYS MANUAL
-----------------

  - the insert inside a laptop screen (Fusion: Tracker + Delta Keyer + Merge)
  - the grade, on the GRADE track
  - transitions (the Resolve API cannot add them; Ctrl+T)
  - Render All, when start_render is false
"""


# ---------------------------------------------------------------- basics


def say(message=""):
    print(message)
    sys.stdout.flush()


# Where a build spends its time. Every call to mark() closes the previous
# stretch, so the summary at the end says which part to go and look at.
_marks = []
_mark_at = [time.time()]


def mark(name):
    now = time.time()
    _marks.append((name, now - _mark_at[0]))
    _mark_at[0] = now


def timing_report(limit=6):
    if not _marks:
        return ""
    total = sum(seconds for _, seconds in _marks)
    top = sorted(_marks, key=lambda pair: -pair[1])[:limit]
    return "%.0fs total: " % total + ", ".join(
        "%s %.1fs" % (name, seconds) for name, seconds in top if seconds >= 0.15)


def slot_dirs():
    if not os.path.isdir(ROOT):
        return []
    return [name for name in sorted(os.listdir(ROOT))
            if os.path.isdir(os.path.join(ROOT, name)) and re.match(r"^\d{2}_", name)]


def resolve_slot(token):
    token = str(token).strip()
    slots = slot_dirs()
    if not slots:
        return None
    if token.isdigit():
        prefix = "%02d_" % int(token)
        return next((n for n in slots if n.startswith(prefix)), None)
    found = next((n for n in slots
                  if n == token or n.lower().startswith(token.lower())), None)
    if found:
        return found
    # folders get renamed once a script gives them a title, which leaves
    # active.txt pointing at "26_free" while the folder is now "26_the_api..."
    number = re.match(r"^(\d{2})", token)
    if number:
        prefix = number.group(1) + "_"
        return next((n for n in slots if n.startswith(prefix)), None)
    return None


def slot_path(slot):
    return os.path.join(ROOT, slot)


def files_in(folder, extensions, by_time=False):
    if not os.path.isdir(folder):
        return []
    paths = [os.path.join(folder, n) for n in os.listdir(folder)
             if n.lower().endswith(extensions)]
    if by_time:
        paths.sort(key=lambda p: (os.path.getctime(p), os.path.basename(p).lower()))
    else:
        paths.sort(key=lambda p: os.path.basename(p).lower())
    return paths


def read_active():
    if os.path.isfile(ACTIVE_FILE):
        with open(ACTIVE_FILE, encoding="utf-8") as handle:
            return handle.read().strip()
    return ""


def write_active(slot):
    with open(ACTIVE_FILE, "w", encoding="utf-8") as handle:
        handle.write(slot)


def merge_defaults(stored):
    config = json.loads(json.dumps(DEFAULT_PROJECT))
    for key, value in (stored or {}).items():
        if key == "options":
            continue
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    # older project.json files kept everything in a flat "options" block
    if isinstance((stored or {}).get("audio"), dict) and "build_bed" in stored["audio"]:
        config["audio"]["mode"] = "tracks" if stored["audio"]["build_bed"] else "voice_only"
        config["audio"].pop("build_bed", None)
    for key, value in ((stored or {}).get("options") or {}).items():
        if key in config["edit"]:
            config["edit"][key] = value
        elif key == "music_mixdown":
            config["audio"]["mode"] = "mixdown" if value else "tracks"
        elif key in config["audio"]:
            config["audio"][key] = value
    return config


def save_project_config(slot, config):
    path = os.path.join(slot_path(slot), "project.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2, ensure_ascii=False)


def load_project_config(slot):
    path = os.path.join(slot_path(slot), "project.json")
    stored = {}
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as handle:
                stored = json.load(handle)
        except ValueError as error:
            say("  project.json e stricat (%s) - folosesc valorile implicite" % error)
    config = merge_defaults(stored)
    if not config.get("name"):
        config["name"] = slot
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2, ensure_ascii=False)
    return config


# ---------------------------------------------------------------- media info


# durations come from a cache on disk: ffprobe.exe is 242 MB and Windows needs
# about a second to start it, which a build used to pay nearly 200 times
from media_cache import media_seconds


LIBRARY = os.path.join(ROOT, "_library")


def library_files(kind):
    """Shared sounds, used whenever a project folder does not carry its own."""
    folder = os.path.join(LIBRARY, kind)
    return files_in(folder, AUDIO_EXT)


def with_library(sfx, total, use_library, wanted=""):
    """
    Top the project's own sounds up from the shared library: effects always, and
    a music bed whenever the project did not bring one of its own.

    Returns (pool, notes, music). Only the project's own folder gets measured.
    The library keeps effects and music in separate folders, so a hundred short
    whooshes never have to be probed to learn they are not a music bed.

    `wanted` names a track the project already settled on, so rebuilding a clip
    does not hand it different music than the version you were just watching.
    """
    if not use_library:
        return sfx, [], None
    notes = []
    pool = list(sfx)
    music = next((path for path in pool
                  if media_seconds(path) > max(20.0, total)), None)
    wanted = (wanted or "").strip().lower()
    if wanted and not music:
        music = next((path for path in library_files("music")
                      if os.path.basename(path).lower() == wanted), None)
        if music:
            pool.append(music)
            notes.append("music asked for in project.json: " + os.path.basename(music))
        else:
            notes.append("'%s' is not in _library\\music - picking another" % wanted)
    # always top up from the library: the more sounds in the pool, the less the
    # edit sounds like the same whoosh on repeat
    known = {os.path.basename(path).lower() for path in pool}
    extra = [path for path in library_files("sfx")
             if os.path.basename(path).lower() not in known]
    if extra:
        pool += extra
        notes.append("effects from the library: +%d" % len(extra))
    if not music:
        tracks = library_files("music")
        if tracks:
            music = tracks[hash(os.path.basename(tracks[0])) % len(tracks)] \
                if len(tracks) > 1 else tracks[0]
            pool.append(music)
            notes.append("muzica din biblioteca: " + os.path.basename(music))
    return pool, notes, music


TINT_SECONDS = 180.0        # longer than any short will ever be


def make_tint_clip(width, height, fps, seconds, colour="black"):
    """
    A still imported into Resolve always lands with the default five-second
    duration, so the tint is a clip instead - and since the timeline trims it
    anyway, one long clip per colour and size serves every project. Rendering
    a fresh one each build cost four seconds for a picture of nothing.
    """
    if not os.path.isfile(FFMPEG) or seconds <= 0:
        return None
    folder = os.path.join(LIBRARY, "_tint")
    safe = re.sub(r"[^A-Za-z0-9]+", "", str(colour)) or "black"
    out_path = os.path.join(folder, "%s_%dx%d_%d.mp4" % (safe, width, height, round(fps)))
    if os.path.isfile(out_path) and media_seconds(out_path) >= seconds + 0.4:
        return out_path
    os.makedirs(folder, exist_ok=True)
    length = max(TINT_SECONDS, seconds + 0.5)
    command = [
        FFMPEG, "-y", "-f", "lavfi",
        "-i", "color=c=%s:s=%dx%d:r=%s:d=%.3f" % (colour, width, height, fps, length),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
        "-pix_fmt", "yuv420p", "-an", out_path,
    ]
    try:
        done = subprocess.run(command, capture_output=True, timeout=300)
    except Exception:
        return None
    return out_path if done.returncode == 0 and os.path.isfile(out_path) else None


def pick_by_words(paths, words):
    for path in paths:
        name = os.path.basename(path).lower()
        if any(word in name for word in words):
            return path
    return None


# ---------------------------------------------------------------- subtitles


def parse_srt(path):
    with open(path, "rb") as handle:
        raw = handle.read()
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
            "text": "\n".join(lines[2:]),
        })
    return entries


def script_hook(slot):
    """The on-screen hook line written in 00_script.txt by import_scripts."""
    path = os.path.join(slot_path(slot), "00_script.txt")
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="ignore") as handle:
        lines = [line.rstrip() for line in handle]
    for index, line in enumerate(lines):
        if line.strip().upper().startswith("HOOK"):
            for follow in lines[index + 1:]:
                if follow.strip():
                    return follow.strip()
    return ""


def wrap_hook(text, width=18):
    """Short lines. A hook that runs off the edge of the frame is worthless."""
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def fit_hook(text, wanted_size, width=18):
    """
    Text+ neither wraps nor shrinks on its own, so the size has to come down
    when the longest line would spill past the edges. Around size 0.16 a
    1080-wide frame holds roughly 18 characters.
    """
    lines = wrap_hook(text, width)
    longest = max((len(line) for line in lines), default=1)
    size = wanted_size
    if longest > width:
        size = wanted_size * (float(width) / longest)
    if len(lines) > 3:
        size *= 0.85
    return "\n".join(lines), round(max(0.06, min(size, wanted_size)), 3)


def pick_srt(slot, config):
    found = files_in(os.path.join(slot_path(slot), "04_srt"), (".srt",))
    if not found:
        return None
    wanted = (config["captions"].get("srt") or "auto").strip()
    if wanted and wanted != "auto":
        for path in found:
            if os.path.basename(path).lower() == wanted.lower():
                return path
        say("  '%s' is not in 04_srt - using the first one found" % wanted)
    mode = (config["captions"].get("mode") or "words").lower()
    if mode.startswith("phrase"):
        phrases = [p for p in found if "_PHRASES" in os.path.basename(p).upper()]
        if phrases:
            return phrases[0]
    words = [p for p in found
             if "_WORDS" in os.path.basename(p).upper()
             and "CAPS" not in os.path.basename(p).upper()]
    return (words or found)[0]


def group_into_beats(entries, max_gap=0.35):
    beats = []
    for entry in entries:
        joinable = (beats and entry["start"] - beats[-1]["end"] <= max_gap
                    and not beats[-1]["text"].endswith((".", "!", "?")))
        if joinable:
            beats[-1]["end"] = entry["end"]
            beats[-1]["text"] += " " + entry["text"]
        else:
            beats.append(dict(entry))
    return beats


def beats_to_slots(beats):
    """Contiguous slots - the b-roll should never leave a hole."""
    slots = [{"start": round(b["start"], 3), "end": round(b["end"], 3), "file": "",
              "in": 0, "note": b["text"].replace("\n", " ")} for b in beats]
    for index in range(len(slots) - 1):
        slots[index]["end"] = slots[index + 1]["start"]
    if slots:
        slots[0]["start"] = 0.0
        slots[-1]["end"] = round(slots[-1]["end"] + 0.3, 3)
    return slots


def write_shots(slot, shots):
    path = os.path.join(slot_path(slot), "shots.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(shots, handle, indent=2, ensure_ascii=False)
    return path


def read_shots(slot):
    path = os.path.join(slot_path(slot), "shots.json")
    if not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except ValueError as error:
        say("  shots.json e stricat: %s" % error)
        return []


CLIPS = os.path.join(ROOT, "Clips", "temp_pexels")
SCREENS = os.path.join(ROOT, "Clips", "screen_recordings")

# how many unused clips from the shared pool still get imported, so gap patching
# and missing-clip substitution have somewhere to go
POOL_SPARES = 12


def clip_pool(config):
    """The shared folder everyone pulls b-roll from."""
    folder = (config["edit"].get("clips_folder") or "").strip() or CLIPS
    return files_in(folder, VIDEO_EXT, by_time=True), folder


def screen_pool(config):
    """
    Your own screen recordings. Stock footage says "a video about security";
    a recording of the actual exposed table says "look at this".
    """
    folder = (config["edit"].get("screen_folder") or "").strip() or SCREENS
    return files_in(folder, VIDEO_EXT, by_time=True), folder


def clip_family(name):
    """
    Roughly what a clip looks like. Everything Pexels returned for one search
    term looks alike - "pexels-network-cables-283.mp4" and the next one are the
    same patch panel from a different angle - so the search slug is the family.
    Screen recordings are all one family: they share a palette and a layout.
    """
    name = os.path.basename(name)
    if name.startswith("screen_"):
        return "screen"
    found = re.match(r"pexels-(.+?)-\d+\.[a-zA-Z0-9]+$", name)
    return found.group(1) if found else ""


def merge_shortest(shots):
    """Glue the shortest slot onto its neighbour - fewer, longer cuts."""
    if len(shots) < 2:
        return False
    index = min(range(len(shots)), key=lambda i: shots[i]["end"] - shots[i]["start"])
    if index == 0:
        shots[1]["start"] = shots[0]["start"]
        shots.pop(0)
    else:
        shots[index - 1]["end"] = shots[index]["end"]
        shots.pop(index)
    return True


def plan_shots(shots, target):
    """Land on roughly `target` cuts by splitting or merging the beats."""
    guard = 0
    while len(shots) > target and guard < 80:
        guard += 1
        if not merge_shortest(shots):
            break
    guard = 0
    while len(shots) < target and guard < 80:
        guard += 1
        if not split_longest(shots):
            break
    return shots


def split_longest(shots, minimum=0.6):
    """Halve the longest slot, so one more clip fits into the edit."""
    index, best = -1, 0
    for position, shot in enumerate(shots):
        span = shot["end"] - shot["start"]
        if span > best:
            index, best = position, span
    if index < 0 or best < minimum * 2:
        return False
    shot = shots[index]
    middle = round(shot["start"] + best / 2.0, 3)
    second = dict(shot)
    second["start"] = middle
    shot["end"] = middle
    shots.insert(index + 1, second)
    return True


def auto_fill(shots, videos, config, from_pool=False, screens=None):
    """
    Decide how many cuts the short gets, then hand each one a clip. Clips from
    the shared folder are drawn at random and never repeat until the pool runs
    dry; clips sitting in the project's own 02_video keep their order.
    """
    edit = config["edit"]
    low = max(1, int(edit.get("min_shots", 8) or 8))
    high = max(low, int(edit.get("max_shots", 10) or low))
    target = random.randint(low, high)
    # "use every clip" only makes sense for a hand-picked project folder; the
    # shared pool can hold hundreds and the short still wants 8-10 cuts
    if edit.get("use_every_clip") and not from_pool:
        target = max(target, len(videos))
    if shots:
        target = min(target, max(1, int(round(shots[-1]["end"] / 0.7))))

    plan_shots(shots, target)

    # a long slot can still be halved, but never past the cut budget
    limit = float(edit.get("max_shot_seconds") or 0)
    ceiling = target if from_pool else max(target, high)
    guard = 0
    while limit > 0 and len(shots) < ceiling and guard < 60:
        guard += 1
        longest = max((s["end"] - s["start"] for s in shots), default=0)
        if longest <= limit or not split_longest(shots):
            break

    order = list(videos)
    if edit.get("random_clips", True):
        random.shuffle(order)

    screen_order = list(screens or [])
    random.shuffle(screen_order)
    screen_ratio = float(edit.get("screen_ratio", 0.6) or 0)
    screen_bag = list(screen_order)

    # what each clip in the pool actually shows, so a sentence can ask for a
    # picture of itself instead of taking whatever the shuffle handed over
    matcher = None
    if edit.get("match_footage_to_words", True):
        try:
            from footage_match import load_vocab, load_tags, rank
            tags = load_tags(os.path.join(CLIPS, "_tags.json"))
            if tags:
                matcher = (tags, load_vocab(), rank)
        except Exception:
            matcher = None
    matched = 0
    # screens are an accent, not the edit; too many and it stops
    # looking like a video and starts looking like a slide deck
    screen_cap = int(edit.get('screen_max', 3) or 0)
    screen_gap = int(edit.get('screen_gap', 2) or 0)
    screens_used, last_screen = 0, -99
    last_family = ""

    bag, used = list(order), {}
    for index, shot in enumerate(shots):
        path = None
        if matcher and (bag or screen_bag):
            # The screen recordings are made for these exact scripts, so they
            # are ranked alongside the pool rather than dropped in at random -
            # a recording of npm audit belongs under the sentence about npm
            # audit, not wherever the shuffle put it. The bonus is what makes
            # a real screen win a tie against generic stock.
            tags, vocab, rank_fn = matcher
            floor = float((vocab.get("scoring") or {}).get("min_score", 1.0))
            bonus = float(edit.get("screen_bonus", 5.0) or 0)
            options = {os.path.basename(p): (p, 0.0) for p in bag}
            # the opening shot stays stock; a screen recording explains, it
            # does not hook
            if index > 0:
                for candidate in screen_bag:
                    options[os.path.basename(candidate)] = (candidate, bonus)
            ranked = rank_fn(shot.get("note") or "", list(options), tags, vocab)
            best_score, best_name = 0.0, None
            for score, _why, name in ranked:
                extra = options[name][1]
                # A screen recording has to be clearly ABOUT the sentence, not
                # merely allowed: it is a strong, specific picture, and one that
                # lands on the wrong line is worse than any stock clip. The
                # bonus only breaks ties among screens that already earned it.
                if extra and (score < floor * 3 or screens_used >= screen_cap):
                    continue
                # Three drawn screens back to back stop being an edit and start
                # being a slide deck - they all share a look. Same for two clips
                # out of the same search: shot after shot of the same patch
                # panel reads as one long clip nobody bothered to cut.
                if extra and index - last_screen < screen_gap:
                    continue
                if clip_family(name) == last_family:
                    continue
                score += extra
                if score > best_score:
                    best_score, best_name = score, name
            if best_name and best_score >= floor:
                path = options[best_name][0]
                if path in screen_bag:
                    screen_bag.remove(path)
                    screens_used += 1
                    last_screen = index
                else:
                    bag.remove(path)
                last_family = clip_family(best_name)
                matched += 1
        elif screen_order and index > 0 and random.random() < screen_ratio:
            # no tags to go on: the old behaviour, a screen every so often
            if not screen_bag:
                screen_bag = list(screen_order)
                random.shuffle(screen_bag)
            path = screen_bag.pop(0)
        if path is None:
            if not bag:
                bag = list(order)
                if edit.get("random_clips", True):
                    random.shuffle(bag)
            if not bag:
                continue
            path = bag.pop(0)
        name = os.path.basename(path)
        span = shot["end"] - shot["start"]
        offset = used.get(name, 0.0)
        length = media_seconds(path)
        if length and offset + span > length - 0.1:
            offset = 0.0
        shot["file"] = name
        shot["in"] = round(offset, 2)
        used[name] = offset + span + 0.4
    if matcher:
        say("  matched to what the voice says: %d of %d shots" % (matched, len(shots)))
    return shots


# ---------------------------------------------------------------- audio bed


def build_audio_bed(voice, sfx, cut_times, config, out_path, total, music_hint=None):
    """
    Resolve's API refuses to place audio clips on a timeline, so the mix is
    baked here: voice at full level, music underneath, a hit on every cut.
    Returns (path, notes) or (None, reason).
    """
    audio = config["audio"]
    if not os.path.isfile(FFMPEG):
        return None, "ffmpeg not found - no audio mixdown"

    music = None
    wanted = (audio.get("music_file") or "").strip().lower()
    if wanted:
        music = next((p for p in sfx if os.path.basename(p).lower() == wanted), None)
        if not music:
            return None, "music_file '%s' is not in 03_sfx" % wanted
    elif music_hint:
        music = music_hint
    elif sfx:
        scored = sorted(((media_seconds(p), p) for p in sfx), reverse=True)
        if scored and scored[0][0] > max(20.0, total):
            music = scored[0][1]

    whoosh = None
    if audio.get("sfx_on_cuts", True):
        wanted = (audio.get("sfx_cut_file") or "").strip().lower()
        if wanted:
            whoosh = next((p for p in sfx if os.path.basename(p).lower() == wanted), None)
        else:
            whoosh = pick_by_words(sfx, ("whoosh", "woosh", "swoosh", "transition"))

    riser = pick_by_words(sfx, ("riser",)) if audio.get("riser_before_last_beat", True) else None
    ding = (pick_by_words(sfx, ("ding", "bell", "notification", "pop"))
            if audio.get("ding_on_last_beat", True) else None)

    inputs = ["-i", voice]
    filters, labels, notes = [], ["[0:a]"], []
    index = 1

    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        filters.append(
            "[%d:a]volume=%sdB,atrim=0:%.3f,afade=t=in:st=0:d=0.8,"
            "afade=t=out:st=%.3f:d=0.8[mus]"
            % (index, audio.get("music_gain_db", -20), total, max(0.1, total - 0.8)))
        labels.append("[mus]")
        notes.append("muzica: " + os.path.basename(music))
        index += 1

    def add_hit(path, at_seconds, gain, tag):
        nonlocal index
        inputs.extend(["-i", path])
        milliseconds = int(max(0.0, at_seconds) * 1000)
        filters.append("[%d:a]volume=%sdB,adelay=%d|%d[%s]"
                       % (index, gain, milliseconds, milliseconds, tag))
        labels.append("[%s]" % tag)
        index += 1

    gain = audio.get("sfx_gain_db", -9)
    if whoosh:
        hits = 0
        for number, moment in enumerate(cut_times):
            if moment <= 0.05 or moment >= total - 0.2:
                continue
            add_hit(whoosh, moment - 0.12, gain, "w%d" % number)
            hits += 1
        if hits:
            notes.append("%d cuts: %s" % (hits, os.path.basename(whoosh)))
    if riser and total > 3:
        add_hit(riser, total - 4.5, gain - 3, "riser")
        notes.append("riser: " + os.path.basename(riser))
    if ding and cut_times:
        add_hit(ding, min(cut_times[-1], total - 0.6), gain, "ding")
        notes.append("accent: " + os.path.basename(ding))

    if len(labels) == 1:
        return None, None

    filters.append("%samix=inputs=%d:duration=first:normalize=0,alimiter=limit=0.95[out]"
                   % ("".join(labels), len(labels)))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    command = [FFMPEG, "-y"] + inputs + [
        "-filter_complex", ";".join(filters),
        "-map", "[out]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", out_path]
    try:
        done = subprocess.run(command, capture_output=True, timeout=600)
    except Exception as error:
        return None, "ffmpeg a crapat: %s" % error
    if done.returncode != 0 or not os.path.isfile(out_path):
        tail = (done.stderr or b"").decode("utf-8", "ignore").strip().splitlines()[-1:]
        return None, "ffmpeg failed: %s" % (tail[0] if tail else "cod %d" % done.returncode)
    return out_path, notes



WEAK_OPENERS = ("did you know", "hey guys", "hey everyone", "hi guys", "welcome",
                "in this video", "today i", "let me", "so basically", "have you ever")

HASHTAGS = ("#smallbusiness", "#contentcreator", "#reels", "#shorts", "#tiktok",
            "#tips", "#howto", "#behindthescenes", "#marketing", "#creator")


def hook_check(entries):
    """The first two seconds decide the video. Say so when they look soft."""
    opening = " ".join(e["text"] for e in entries
                       if e["start"] < 2.2).replace("\n", " ").strip()
    if not opening:
        return None, []
    lowered = opening.lower()
    problems = []
    for phrase in WEAK_OPENERS:
        if lowered.startswith(phrase):
            problems.append("starts with '%s' - a worn-out opener" % phrase)
            break
    words = len(opening.split())
    if words < 3:
        problems.append("too little said in the first 2 seconds")
    if words > 12:
        problems.append("too many words crammed into the first 2 seconds")
    # numbers are spelled out for the TTS, so "ten minutes" counts as a number
    spelled = ("one", "two", "three", "four", "five", "six", "seven", "eight",
               "nine", "ten", "twelve", "twenty", "thirty", "fifty", "hundred",
               "thousand", "million", "zero", "every", "second", "seconds",
               "minute", "minutes")
    has_number = any(char.isdigit() for char in opening) or         any(word in lowered.split() for word in spelled)
    if not has_number and "?" not in opening:
        problems.append("no number and no question - the hook has nothing to catch on")
    return opening, problems



# terms an outsider will not follow unless you explain them in the clip
GLOSSARY = {}


def jargon_check(text):
    """
    Which technical terms show up without a plain-language explanation next
    to them. The clip can stay professional and still be understood by
    someone who has never opened a terminal.
    """
    lowered = " " + re.sub(r"[^a-z0-9 .]+", " ", text.lower()) + " "
    found = []
    for term, plain in GLOSSARY.items():
        if (" %s " % term) not in lowered:
            continue
        # a short explanation usually sits within a sentence of the term
        position = lowered.find(" %s " % term)
        around = lowered[max(0, position - 160):position + 200]
        explained = any(word in around for word in
                        ("means", "which is", "that is", "in other words",
                         "basically", "think of", "is when", "is the"))
        if not explained:
            found.append((term, plain))
    return found


def write_publish_notes(base, project_name, entries, total, on_screen=""):
    """
    A short brief next to the render: the hook, a caption with a question that
    invites comments, hashtags, and the checks worth doing before posting.
    """
    if not entries:
        return None
    opening, problems = hook_check(entries)
    full = " ".join(e["text"] for e in entries).replace("\n", " ")
    full = re.sub(r"\s+", " ", full).strip()
    # the caption should read as a whole thought, so take the last sentence
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", full) if s.strip()]
    tail = sentences[-1] if sentences else full
    if len(tail) < 40 and len(sentences) > 1:
        tail = sentences[-2] + " " + tail

    keyword = ""
    found = re.search(r"comment\s+([A-Za-z]{3,})", full, re.I)
    if found:
        keyword = found.group(1).upper()

    if keyword:
        question = ('Comment "%s" and I will send you the resource.' % keyword)
    else:
        question = "Has this happened to you? Tell me in the comments."

    if on_screen and opening:
        shared = set(re.findall(r"[a-z]{4,}", on_screen.lower())) & \
            set(re.findall(r"[a-z]{4,}", opening.lower()))
        if len(shared) < 2:
            problems.append("the voice does not say what is on screen - the first 1.5 "
                            "seconds have to be the same words")

    lines = [
        "POSTING BRIEF - %s" % project_name,
        "=" * (12 + len(project_name)),
        "",
        "HOOK on screen (frame 0)",
        "  " + (on_screen or "(not defined in 00_script.txt)"),
        "",
        "HOOK spoken (first 2 seconds)",
        "  " + (opening or "(nothing)"),
    ]
    if problems:
        lines.append("")
        lines.append("  Fix before you post:")
        for problem in problems:
            lines.append("    - " + problem)
        lines.append("    A good hook = a number, a contradiction, or a concrete loss.")
        lines.append("    e.g. \"I lost the database in four minutes.\"")
    else:
        lines.append("  Looks good.")

    lines += [
        "",
        "SUGGESTED CAPTION",
        "  " + (tail or full)[:180],
        "  " + question,
        "  " + " ".join(HASHTAGS[:6]),
        "",
        "THE FIRST 3 SECONDS  (this is where 80% of people leave)",
        "  [ ] frame 0 = big text on screen, not b-roll. The hook card does that -",
        "      the script puts it there, but check it reads on a phone",
        "  [ ] the voice says the SAME words as the on-screen text, within 1.5s",
        "  [ ] the hook opens a question the rest of the clip answers:",
        "      '...and the reason surprised me' / '...here is what changed'",
        "  [ ] your face in the first 3 seconds if you can - a person holds",
        "      attention longer than b-roll. Then cut to the footage",
        "",
        "THE PICTURE",
        "  [ ] your own footage wherever you can: your shop, your work, your",
        "      team - it beats stock every time",
        "  [ ] no b-roll that has nothing to do with the words - a random",
        "      clip tells the viewer the footage was picked at random",
        "  [ ] captions 2-4 words, upper centre, heavy font, black outline",
        "      (captions.mode = phrases, captions.height = 0.62)",
        "",
        "BEFORE YOU POST",
        "  [ ] profile is complete: picture, bio with your offer + CTA, link",
        "  [ ] a bait question in the caption AND spoken in the clip",
        "  [ ] AI content label, if the voice or the face is generated",
        "  [ ] you answer comments in the first minutes after posting",
        "  [ ] 1-2 clips a day, for 2-3 weeks minimum, then judge",
        "  [ ] do not delete weak clips - deleting hurts more than it helps",
        "  [ ] posting time picked from Analytics, not 3 in the morning",
        "",
    ]

    unexplained = jargon_check(full)
    if unexplained:
        lines.append("TERMENI DE EXPLICAT IN CLIP")
        lines.append("  Someone who has never opened a terminal does not know these.")
        lines.append("  Put a three-word explanation next to each of these:")
        lines.append("")
        for term, plain in unexplained[:8]:
            lines.append("    %s" % plain)
        lines.append("")

    lines += [
        "TRANSCRIPT",
        "  " + full,
        "",
    ]
    target = os.path.join(base, "_out", "posting brief.txt")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    return target, problems


# ---------------------------------------------------------------- Resolve


def connect():
    api = paths.resolve_environment()[0] or ""
    modules = os.path.join(api, "Modules")
    if os.path.isdir(modules) and modules not in sys.path:
        sys.path.append(modules)
    if "resolve" in globals():
        return globals()["resolve"]
    try:
        import DaVinciResolveScript as bmd
    except ImportError:
        return None
    return bmd.scriptapp("Resolve")


def to_frames(seconds, fps):
    return int(round(float(seconds) * fps))


def frames_to_timecode(frame, fps):
    fps_int = int(round(fps))
    frame = max(0, int(frame))
    seconds, rest = divmod(frame, fps_int)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return "%02d:%02d:%02d:%02d" % (hours, minutes, secs, rest)


def clip_frames(item, fps):
    for key in ("Frames", "Duration"):
        value = str(item.GetClipProperty(key) or "")
        if value.isdigit():
            return int(value)
        stamp = re.match(r"(\d+):(\d+):(\d+)[:;](\d+)", value)
        if stamp:
            h, m, s, f = (int(part) for part in stamp.groups())
            return to_frames(h * 3600 + m * 60 + s, fps) + f
    return 0


def find_bin(media_pool, name):
    def walk(folder):
        if folder.GetName() == name:
            return folder
        for sub in folder.GetSubFolderList():
            hit = walk(sub)
            if hit:
                return hit
        return None
    return walk(media_pool.GetRootFolder())


def get_or_create_bin(media_pool, name):
    return find_bin(media_pool, name) or media_pool.AddSubFolder(
        media_pool.GetRootFolder(), name)


def text_templates(media_pool, bin_name):
    """Every Text+ style sitting in the templates bin, by name."""
    folder = find_bin(media_pool, bin_name)
    found = {}
    for clip in (folder.GetClipList() if folder else []):
        if clip.GetClipProperty("File Path") != "":
            continue
        if clip.GetClipProperty("Type") == "Timeline":
            continue
        name = clip.GetClipProperty("Clip Name") or ""
        if name:
            found[name] = clip
    return found


def pick_template(media_pool, bin_name, wanted, purpose):
    """
    Choose a caption style by name. Falling back to whatever happens to be
    first in the bin is fine while there is only one, and turns into a puzzle
    the moment a second style shows up - so say which one was taken and why.
    """
    available = text_templates(media_pool, bin_name)
    if not available:
        return None, "no Text+ in the '%s' bin - see the README" % bin_name
    wanted = (wanted or "").strip()
    if wanted and wanted in available:
        return available[wanted], ""
    fallback = sorted(available)[0]
    if wanted:
        return available[fallback], (
            "%s: '%s' is not in '%s', used '%s' instead. Available: %s"
            % (purpose, wanted, bin_name, fallback, ", ".join(sorted(available))))
    return available[fallback], ""


def project_names(manager):
    """
    GetProjectListInCurrentFolder misses projects that exist but have never
    been saved, so the currently open one has to be added by hand.
    """
    names = set(manager.GetProjectListInCurrentFolder() or [])
    current = manager.GetCurrentProject()
    if current:
        names.add(current.GetName())
    return names


def candidate_names(manager, base, count=12):
    taken = project_names(manager)
    names, index = [], 1
    while len(names) < count:
        name = base if index == 1 else "%s %d" % (base, index)
        if name not in taken:
            names.append(name)
        index += 1
        if index > 200:
            break
    return names


def transform_text(text, strip_punctuation, case):
    if strip_punctuation:
        text = re.sub(r"[.,!?;:\"]", "", text)
    if case == "upper":
        return text.upper().strip()
    if case == "lower":
        return text.lower().strip()
    if case == "title":
        return text.title().strip()
    return text.strip()


def hex_to_rgb(value):
    value = (value or "").strip().lstrip("#")
    if len(value) != 6:
        return None
    try:
        return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return None


# ---------------------------------------------------------------- commands


def cmd_list():
    slots = slot_dirs()
    if not slots:
        say("No project folder in " + ROOT)
        return
    active = read_active()
    # folder names carry the title now, so the column has to follow them
    width = max(24, min(46, max(len(s) for s in slots)))
    say("%-*s %5s %6s %4s %5s %7s" % (width, "FOLDER", "VOICE", "VIDEO",
                                      "SRT", "SFX", "SHOTS"))
    say("-" * (width + 32))
    for slot in slots:
        base = slot_path(slot)
        shots = read_shots(slot)
        filled = len([s for s in shots if (s.get("file") or "").strip()])
        say("%-*s %5d %6d %4d %5d %7s%s" % (
            width, slot[:width],
            len(files_in(os.path.join(base, "01_voice"), AUDIO_EXT)),
            len(files_in(os.path.join(base, "02_video"), VIDEO_EXT)),
            len(files_in(os.path.join(base, "04_srt"), (".srt",))),
            len(files_in(os.path.join(base, "03_sfx"), AUDIO_EXT)),
            ("%d/%d" % (filled, len(shots))) if shots else "-",
            "   <- activ" if slot == active else ""))


def cmd_new(name):
    used = {int(s[:2]) for s in slot_dirs()}
    index = 1
    while index in used:
        index += 1
    # people type "03 hook" out of habit; the number comes from the slot itself
    clean = re.sub(r"^[\d_\s-]+", "", name or "").strip()
    clean = re.sub(r"[^A-Za-z0-9 _-]", "", clean).strip().replace(" ", "_")
    slot = "%02d_%s" % (index, clean or "free")
    base = slot_path(slot)
    for sub in SUBFOLDERS:
        os.makedirs(os.path.join(base, sub), exist_ok=True)
    load_project_config(slot)
    with open(os.path.join(base, "README.txt"), "w", encoding="utf-8") as handle:
        handle.write(README)
    note = os.path.join(ROOT, "_library", "voice_note.txt")
    if os.path.isfile(note):
        with open(note, encoding="utf-8") as source:
            body = source.read()
        with open(os.path.join(base, "01_voice", "READ ME - where the voice goes.txt"),
                  "w", encoding="utf-8", newline="\r\n") as handle:
            handle.write(body)
    write_active(slot)
    say("Created: " + base)
    say("Marked as active.")


def cmd_use(token):
    slot = resolve_slot(token)
    if not slot:
        say("Cannot find project '%s'." % token)
        return
    write_active(slot)
    say("Activ: " + slot)


def cmd_scan(token):
    slot = resolve_slot(token)
    if not slot:
        say("Cannot find project '%s'." % token)
        return
    base = slot_path(slot)
    config = load_project_config(slot)
    with open(os.path.join(base, "README.txt"), "w", encoding="utf-8") as handle:
        handle.write(README)

    voice = files_in(os.path.join(base, "01_voice"), AUDIO_EXT)
    video = files_in(os.path.join(base, "02_video"), VIDEO_EXT, by_time=True)
    sfx = files_in(os.path.join(base, "03_sfx"), AUDIO_EXT)
    images = files_in(os.path.join(base, "05_images"), IMAGE_EXT)
    srt = pick_srt(slot, config)

    # ---- pauses, before anything is measured against the voice
    # Button 13 used to be a separate run, and forgetting it left dead air
    # exactly where people scroll. Here it costs one ffmpeg pass: the silences
    # are measured first, so the subtitles can be shifted arithmetically
    # instead of being transcribed all over again.
    if voice and config["audio"].get("tighten_pauses", True) and srt:
        from tighten_voice import tighten, voice_files
        if not voice_files(slot)[1]:          # no backup: not tightened yet
            if tighten(slot, float(config["audio"].get("pause_seconds", 0.25)),
                       quick=True):
                voice = files_in(os.path.join(base, "01_voice"), AUDIO_EXT)
                srt = pick_srt(slot, config)
                shots_path = os.path.join(base, "shots.json")
                if os.path.isfile(shots_path):
                    os.remove(shots_path)

    say("Project: " + slot)
    say("  voice  : " + (os.path.basename(voice[0]) if voice else "MISSING"))
    say("  srt    : " + (os.path.basename(srt) if srt else "MISSING - press button 3"))
    say("  video  : %d files" % len(video))
    say("  sfx    : %d files" % len(sfx))
    say("  images: %d files" % len(images))

    if not srt:
        return
    shots = read_shots(slot)
    if not shots:
        shots = beats_to_slots(group_into_beats(parse_srt(srt)))
        write_shots(slot, shots)
        say("  wrote shots.json: %d lines" % len(shots))
    filled = len([s for s in shots if (s.get("file") or "").strip()])
    if filled:
        names = {os.path.basename(p) for p in video}
        for shot in shots:
            name = (shot.get("file") or "").strip()
            if name and name not in names:
                say("  WARNING: '%s' is not in 02_video" % name)
        say("  shots.json: %d/%d filled in" % (filled, len(shots)))
    elif config["edit"].get("auto_fill_shots", True):
        say("  shots.json is empty - Build will fill it from the %d clips"
            % len(video))


def cmd_build(token):
    slot = resolve_slot(token)
    if not slot:
        say("Cannot find project '%s'. Press button 1 to see what exists." % token)
        return
    base = slot_path(slot)
    config = load_project_config(slot)
    edit = config["edit"]
    warnings = []

    app = connect()
    if not app:
        say("Cannot connect to Resolve.")
        say("  - is DaVinci Resolve open, with its window up?")
        say("  - Preferences > System > General > External scripting using = Local")
        return

    voice = files_in(os.path.join(base, "01_voice"), AUDIO_EXT)
    video = files_in(os.path.join(base, "02_video"), VIDEO_EXT, by_time=True)
    sfx = files_in(os.path.join(base, "03_sfx"), AUDIO_EXT)
    images = files_in(os.path.join(base, "05_images"), IMAGE_EXT)
    srt = pick_srt(slot, config)

    screens, screen_folder = screen_pool(config)
    if screens:
        say("Screen recordings: %d in %s" % (len(screens), screen_folder))

    from_pool = False
    if not video:
        video, folder = clip_pool(config)
        banned = [w.lower() for w in (edit.get("exclude_words") or [])]
        if banned:
            keep = [path for path in video
                    if not any(word in os.path.basename(path).lower() for word in banned)]
            if len(keep) < len(video):
                say("  %d clips skipped as off-topic"
                    % (len(video) - len(keep)))
                video = keep
        from_pool = bool(video)
        if video:
            say("B-roll from the shared folder: %d clips in %s" % (len(video), folder))
        elif screens:
            # No stock pool yet - which is exactly where a new install starts,
            # before anyone has a Pexels key. The screen recordings ARE b-roll;
            # refusing to use them left V1 empty and the first build of a fresh
            # copy produced captions over black.
            video, folder, from_pool = list(screens), screen_folder, True
            say("No stock pool yet - building from the %d screen recordings."
                % len(screens))
            # everything is a screen here, so the "screens are an accent" cap
            # would only fight itself
            screens = []
        else:
            warnings.append("no clips in 02_video and none in " + folder)

    # the classic trap: the script was rewritten after the voice was made, so
    # the captions say one thing and the hook card says another
    script_text = os.path.join(base, "01_voice", "text.txt")
    generated = voice and os.path.basename(voice[0]).startswith(slot)
    if generated and os.path.isfile(script_text):
        if os.path.getmtime(script_text) > os.path.getmtime(voice[0]) + 30:
            warnings.append("text.txt is newer than the voice - the audio says "
                            "the old version. Regenerate the voice (button 11)")

    # The voice first, and on its own. `video` may have just been filled from
    # the shared screen recordings, which says nothing about whether THIS
    # project has anything to build - it is the same pool for every project.
    if not voice:
        say()
        say("=" * 62)
        say("  NOTHING TO BUILD - this project has no voice")
        say("=" * 62)
        say("  looked in: " + os.path.join(base, "01_voice"))
        say()
        say("  The voice carries the timing for everything else: where the")
        say("  cuts land, how long each shot runs, when a caption shows up.")
        say("  Without it there is no edit to make.")
        say()
        say("  Pick one:")
        say()
        say("    14 - Generate voice LOCALLY.bat        free, on this machine")
        say("    11 - Generate voice with ElevenLabs    spends credits")
        say("    drop your own mp3 in 01_voice, then press")
        say("    3 - Transcribe the voice to SRT.bat")
        say()
        say("  For 11 and 14, write 40-50 words first in:")
        say("    " + os.path.join(base, "01_voice", "text.txt"))
        say("=" * 62)
        say()
        return

    if not video:
        say("No clips anywhere. Put them in 02_video, or in " + CLIPS)
        return

    fps = float(config["timeline"]["fps"])
    width = int(config["timeline"]["width"])
    height = int(config["timeline"]["height"])

    mark("shots")
    # ---- shot list
    shots = read_shots(slot)
    # Button 13 shortens the voice file itself, but a shot list written before
    # that still carries the old, longer timings - so the edit would run on
    # past the last word with b-roll over silence. Notice and start over.
    if shots and voice and srt:
        spoken = media_seconds(voice[0])
        planned = max((s["end"] for s in shots), default=0.0)
        if spoken and planned > spoken + 0.75:
            say("shots.json is %.1fs longer than the voice - rebuilding it from the SRT"
                % (planned - spoken))
            shots = []
    if not shots and srt:
        shots = beats_to_slots(group_into_beats(parse_srt(srt)))
    if shots and video and not any((s.get("file") or "").strip() for s in shots):
        if edit.get("auto_fill_shots", True):
            shots = auto_fill(shots, video, config, from_pool=from_pool,
                              screens=screens)
            write_shots(slot, shots)
            say("Shot list filled in automatically: %d shots from %d clips"
                % (len(shots), len(video)))
        else:
            warnings.append("shots.json is empty and auto_fill_shots is false")
    elif shots:
        write_shots(slot, shots)

    total = max([s["end"] for s in shots], default=0.0)
    if voice:
        total = max(total, media_seconds(voice[0]))

    mark("audio")
    # ---- sound layout, written before the project exists
    cuts = [s["start"] for s in shots[1:]] if len(shots) > 1 else []
    audio_mode = (config["audio"].get("mode") or "tracks").lower()

    # bring the voice to the level the platforms use, before anything is mixed
    if voice and config["audio"].get("normalise_voice", True):
        from audio_layout import normalise_voice
        levelled = normalise_voice(
            voice[0], os.path.join(base, "_out", "_voce.wav"),
            config["audio"].get("voice_lufs", -14))
        if levelled:
            voice = [levelled]
            say("Voice normalised to %s LUFS" % config["audio"].get("voice_lufs", -14))
        else:
            warnings.append("normalising the voice failed - using the original")

    music_hint = None
    if audio_mode != "voice_only":
        sfx, library_notes, music_hint = with_library(
            sfx, total, config["audio"].get("use_library", True),
            config["audio"].get("music_file", ""))
        for line in library_notes:
            say("  " + line)
        # remember it, so the next build of this clip keeps the same bed
        if music_hint and not (config["audio"].get("music_file") or "").strip():
            config["audio"]["music_file"] = os.path.basename(music_hint)
            save_project_config(slot, config)
            say("  saved in project.json; delete music_file to pick another")
    fcpxml = None
    if voice and sfx and audio_mode == "tracks":
        fcpxml, notes = build_audio_fcpxml(
            voice[0], sfx, cuts, config,
            os.path.join(base, "_out", "_audio.fcpxml"),
            total, fps, width, height, music_hint=music_hint)
        if fcpxml:
            say("Audio, on separate tracks:")
            for line in (notes or []):
                say("  " + line)
        elif notes:
            warnings.append(str(notes))
    elif voice and sfx and audio_mode == "mixdown":
        mixed, notes = build_audio_bed(
            voice[0], sfx, cuts, config,
            os.path.join(base, "_out", "_audio_bed.wav"), total,
            music_hint=music_hint)
        if mixed:
            voice = [mixed]
            say("Mixaj audio, totul intr-o pista:")
            for line in (notes or []):
                say("  " + line)
        elif notes:
            warnings.append(str(notes))

    mark("project")
    # ---- project
    manager = app.GetProjectManager()
    existing = project_names(manager)
    source = config.get("template_project") or ""
    if source and source not in existing:
        warnings.append("template project '%s' does not exist - captions will need setting up" % source)
        source = ""

    # Exporting the template takes a few seconds and produces the same file
    # every time, so it is kept for a day. Edit the template in Resolve and the
    # copy goes stale - delete it, or wait out the day.
    drp = os.path.join(LIBRARY, "_template.drp")
    fresh = (os.path.isfile(drp)
             and time.time() - os.path.getmtime(drp) < TEMPLATE_CACHE_HOURS * 3600)
    if source and fresh:
        say("Template from cache (delete %s if you changed it)" % os.path.basename(drp))
    elif source:
        os.makedirs(LIBRARY, exist_ok=True)
        if manager.ExportProject(source, drp):
            say("Template exported, reusing it for %d hours" % TEMPLATE_CACHE_HOURS)
        else:
            warnings.append("could not export the template - starting from scratch")
            source = ""

    project, project_name = None, None
    for name in candidate_names(manager, config["name"]):
        if source and manager.ImportProject(drp, name):
            project = manager.LoadProject(name)
            if project:
                project_name = name
                say("Cloned '%s' -> '%s'" % (source, name))
                break
        created = manager.CreateProject(name)
        if created:
            project, project_name = created, name
            say("New project: " + name)
            if source:
                warnings.append("cloning the template failed - captions will need setting up")
            break
        # candidate_names() already removed every name Resolve reports as
        # taken, so a refusal here is not a collision - it is Resolve saying no
        # for a reason it will not name. Saying "already taken" sent a whole
        # debugging session after the wrong thing.
        say("  Resolve refused to create '%s', trying another name" % name)

    if not project:
        say("Could not create the project, even though every name tried was free.")
        say("Resolve refused every time. That usually means one of:")
        say("  - a dialog open in Resolve waiting for an answer")
        say("  - Resolve has crashed or is about to (restart it)")
        say("  - video memory is full - close whatever else uses the GPU")
        return

    for key, value in (
        ("timelineResolutionWidth", str(width)),
        ("timelineResolutionHeight", str(height)),
        ("timelineOutputResolutionWidth", str(width)),
        ("timelineOutputResolutionHeight", str(height)),
        ("timelineFrameRate", str(config["timeline"]["fps"])),
        ("timelinePlaybackFrameRate", str(config["timeline"]["fps"])),
    ):
        project.SetSetting(key, value)

    media_pool = project.GetMediaPool()

    def import_into(bin_name, paths):
        if not paths:
            return []
        media_pool.SetCurrentFolder(get_or_create_bin(media_pool, bin_name))
        items = media_pool.ImportMedia(paths) or []
        say("  %-12s %d" % (bin_name, len(items)))
        return items

    wanted = {(s.get("file") or "").strip() for s in shots}
    used_screens = [path for path in screens if os.path.basename(path) in wanted]

    # Resolve opens and indexes every file handed to it, so importing a pool of
    # hundreds to use eight of them is most of the wait. Take what the shot list
    # asks for, plus a few spares for patching gaps and for clips that went
    # missing since the plan was written. A hand-picked 02_video comes in whole.
    if from_pool and video:
        needed = [path for path in video if os.path.basename(path) in wanted]
        spares = [path for path in video if os.path.basename(path) not in wanted]
        random.shuffle(spares)
        keep = (needed + spares[:POOL_SPARES]) if needed else spares[:POOL_SPARES]
        if keep and len(keep) < len(video):
            say("  importing only %d of %d pool clips (%d used + %d spares)"
                % (len(keep), len(video), len(needed), len(keep) - len(needed)))
            video = keep

    say("Import:")
    vo_items = import_into("01 Voice", voice[:1])
    video_items = import_into("02 Video", video)
    video_items += import_into("04 Screen", used_screens)
    if fcpxml:
        # Resolve pulls the sounds in itself while reading the FCPXML; importing
        # the whole effects library a second time only fills a bin nobody opens
        say("  %-12s prin FCPXML" % "03 SFX")
    else:
        import_into("03 SFX", sfx)
    image_items = import_into("05 Images", images)
    media_pool.SetCurrentFolder(media_pool.GetRootFolder())

    by_name = {item.GetClipProperty("File Name"): item for item in video_items}
    vo_item = vo_items[0] if vo_items else None

    mark("import")
    # ---- timeline
    timeline = None
    if fcpxml:
        try:
            timeline = media_pool.ImportTimelineFromFile(fcpxml, {"timelineName": "Main"})
        except Exception as error:
            warnings.append("FCPXML import failed (%s) - placing the voice only" % error)
        if not timeline:
            warnings.append("Resolve refused the FCPXML - placing the voice on A1 only")
    if not timeline:
        timeline = (media_pool.CreateTimelineFromClips("Main", [vo_item]) if vo_item
                    else media_pool.CreateEmptyTimeline("Main"))
    if not timeline:
        say("Could not create the timeline.")
        return
    project.SetCurrentTimeline(timeline)
    app.OpenPage("edit")
    timeline.SetStartTimecode("00:00:00:00")
    while timeline.GetTrackCount("video") < 4:
        timeline.AddTrack("video")
    origin = int(timeline.GetStartFrame())
    say("Timeline 'Main' from %s" % timeline.GetStartTimecode())
    for index in range(1, timeline.GetTrackCount("audio") + 1):
        count = len(timeline.GetItemListInTrack("audio", index) or [])
        if count:
            say("  A%d: %d clips" % (index, count))

    mark("timeline")
    # ---- b-roll
    def place(item, start_frame, length, source_seconds=0.0):
        """Drop one clip on V1. Returns True when it actually landed."""
        if length < 1 or not item:
            return False
        try:
            source_fps = float(item.GetClipProperty("FPS") or fps)
        except (TypeError, ValueError):
            source_fps = fps
        ratio = (source_fps / fps) if source_fps > 0 else 1.0
        source_len = max(1, int(round(length * ratio)) + 1)
        source_in = int(round(source_seconds * source_fps))
        available = clip_frames(item, fps)
        if available:
            source_len = min(source_len, available)
            source_in = min(source_in, max(0, available - source_len))
        outcome = media_pool.AppendToTimeline([{
            "mediaPoolItem": item,
            "startFrame": source_in,
            "endFrame": source_in + source_len - 1,
            "mediaType": 1,
            "trackIndex": 1,
            "recordFrame": origin + start_frame,
        }])
        return bool(outcome and outcome[0])

    def long_enough(seconds):
        """A clip from the pool that can cover this many seconds."""
        options = [n for n, item in by_name.items()
                   if clip_frames(item, fps) >= to_frames(seconds, fps) + 2]
        return random.choice(options) if options else (
            random.choice(list(by_name)) if by_name else None)

    placed, substituted = 0, 0
    for shot in shots:
        name = (shot.get("file") or "").strip()
        if not name:
            continue
        item = by_name.get(name)
        if not item:
            # the clip was renamed, moved or tidied away since the plan was made
            replacement = long_enough(shot["end"] - shot["start"])
            item = by_name.get(replacement) if replacement else None
            if not item:
                warnings.append("'%s' is missing and there is nothing to replace it with" % name)
                continue
            shot["file"] = replacement
            shot["in"] = 0
            substituted += 1
        # frame maths on the boundaries, never on the duration, otherwise
        # rounding leaves one-frame holes between cuts
        start_frame = to_frames(shot["start"], fps)
        length = to_frames(shot["end"], fps) - start_frame
        if place(item, start_frame, length, float(shot.get("in", 0))):
            placed += 1

    if substituted:
        say("  %d missing clips, replaced from the pool" % substituted)

    # nothing may show through to the black: sweep the track and patch holes
    end_frame = to_frames(total, fps)
    patched, guard = 0, 0
    while guard < 12:
        guard += 1
        items = sorted(timeline.GetItemListInTrack("video", 1) or [],
                       key=lambda x: x.GetStart())
        holes, cursor = [], origin
        for item in items:
            if item.GetStart() - cursor >= 2:
                holes.append((cursor - origin, item.GetStart() - origin))
            cursor = max(cursor, item.GetEnd())
        if cursor - origin < end_frame - 2:
            holes.append((cursor - origin, end_frame))
        if not holes:
            break
        filled_any = False
        for gap_start, gap_end in holes:
            seconds = (gap_end - gap_start) / float(fps)
            name = long_enough(seconds)
            if name and place(by_name.get(name), gap_start, gap_end - gap_start):
                patched += 1
                filled_any = True
        if not filled_any:
            break
    if patched:
        say("  %d gaps patched on V1" % patched)

    if placed:
        say("  b-roll on V1: %d shots" % (placed + patched))
    elif shots:
        warnings.append("no clip landed on V1 - check the names in shots.json")
    write_shots(slot, shots)

    mark("broll")
    # ---- look of the b-roll
    broll = timeline.GetItemListInTrack("video", 1) or []
    # zooming a 16:9 screen recording to fill a 9:16 frame throws away the part
    # you wanted to show, so those keep their own scale
    screen_names = {os.path.basename(path) for path in screens}
    fitted = 0
    for number, item in enumerate(broll):
        try:
            pool_item = item.GetMediaPoolItem()
            zoom = 1.0
            is_screen = os.path.basename(
                str(pool_item.GetClipProperty("File Path") or "")) in screen_names
            match = re.match(r"(\d+)x(\d+)", str(pool_item.GetClipProperty("Resolution") or ""))
            if match and edit.get("fit_clips_to_frame", True) and not (
                    is_screen and not edit.get("screen_fill", False)):
                source_w, source_h = int(match.group(1)), int(match.group(2))
                if source_w and source_h:
                    # Resolve fits the whole source inside the frame; this turns
                    # that "contain" into "cover" so nothing is letterboxed
                    source_aspect = source_w / float(source_h)
                    frame_aspect = width / float(height)
                    zoom = max(source_aspect / frame_aspect, frame_aspect / source_aspect)
            punch = float(edit.get("punch_in") or 0)
            if punch > 1:
                zoom *= punch
            if zoom > 1.001:
                item.SetProperty("ZoomX", zoom)
                item.SetProperty("ZoomY", zoom)
                fitted += 1
            if edit.get("alternate_flip") and number % 2 == 1:
                item.SetProperty("FlipX", 1)
            if edit.get("color_code_clips", True):
                item.SetClipColor("Orange")
        except Exception:
            continue
    if fitted:
        say("  scaled to fill the frame: %d" % fitted)

    # Adjustment Clips have no colour nodes as far as the API is concerned, so
    # the saturation goes straight onto the b-roll. Same picture, and it leaves
    # the GRADE track free for whatever look you build by hand.
    saturation = float(edit.get("grade_saturation", 0) or 0)
    if saturation > 0 and broll:
        value = "%.4f" % (saturation / 50.0)   # the slider reads 50 when neutral
        graded = 0
        for item in broll:
            try:
                if item.SetCDL({"NodeIndex": "1", "Slope": "1 1 1", "Offset": "0 0 0",
                                "Power": "1 1 1", "Saturation": value}):
                    graded += 1
            except Exception:
                break
        if graded:
            say("  saturation %d on %d b-roll clips" % (int(saturation), graded))
        else:
            warnings.append("could not set saturation on the b-roll")

    mark("look")
    # ---- images on V2
    if edit.get("images_on_v2", True) and image_items and total:
        span = max(1, int(round(total * fps / len(image_items))))
        added = 0
        for index, item in enumerate(image_items):
            result = media_pool.AppendToTimeline([{
                "mediaPoolItem": item, "startFrame": 0, "endFrame": span - 1,
                "mediaType": 1, "trackIndex": 2, "recordFrame": origin + index * span}])
            if result and result[0]:
                added += 1
                if edit.get("color_code_clips", True):
                    try:
                        result[0].SetClipColor("Blue")
                    except Exception:
                        pass
        if added:
            say("  images on V2: %d" % added)

    mark("images")
    # ---- tint: a black frame over the b-roll at low opacity, the way a solid
    # layer at 20% works in Photoshop. A still is used because its length can be
    # set exactly, unlike a generator.
    tint_opacity = float(edit.get("tint_opacity", 0) or 0)
    if tint_opacity > 0 and total:
        overlay = make_tint_clip(width, height, fps, total,
                                 edit.get("tint_color", "black"))
        if overlay:
            media_pool.SetCurrentFolder(get_or_create_bin(media_pool, "06 Overlays"))
            tint_items = media_pool.ImportMedia([overlay]) or []
            media_pool.SetCurrentFolder(media_pool.GetRootFolder())
            track = 3 if image_items else 2
            while timeline.GetTrackCount("video") < track:
                timeline.AddTrack("video")
            length = to_frames(total, fps)
            result = media_pool.AppendToTimeline([{
                "mediaPoolItem": tint_items[0], "startFrame": 0,
                "endFrame": length - 1, "mediaType": 1,
                "trackIndex": track, "recordFrame": origin}]) if tint_items else None
            if result and result[0]:
                result[0].SetProperty("Opacity", tint_opacity)
                result[0].SetClipColor("Violet")
                timeline.SetTrackName("video", track, "TINT")
                say("  tint on V%d at %d%%, %d frames" % (
                    track, int(tint_opacity), result[0].GetDuration()))
            else:
                warnings.append("could not place the tint layer")
        else:
            warnings.append("ffmpeg could not generate the tint layer")

    mark("tint")
    # ---- adjustment layer.
    # InsertGenerator lands on the topmost track that holds something, and the
    # track cannot be chosen: park a one-frame decoy up top, lock everything
    # else so the insert cannot ripple the edit, fill, then drop the decoy.
    if edit.get("adjustment_layer", True):
        timeline = project.GetCurrentTimeline() or timeline
        decoy_source = video_items[0] if video_items else None
        if total and decoy_source and timeline.AddTrack("video"):
            top = timeline.GetTrackCount("video")
            media_pool.AppendToTimeline([{
                "mediaPoolItem": decoy_source, "startFrame": 0, "endFrame": 0,
                "mediaType": 1, "trackIndex": top, "recordFrame": origin}])
            for index in range(1, top):
                timeline.SetTrackLock("video", index, True)
            for index in range(1, timeline.GetTrackCount("audio") + 1):
                timeline.SetTrackLock("audio", index, True)
            time.sleep(0.4)

            end_frame = to_frames(total, fps)
            pieces, position, guard = 0, 0, 0
            while position < end_frame - 2 and guard < 40:
                guard += 1
                timeline.SetCurrentTimecode(frames_to_timecode(origin + position, fps))
                try:
                    item = timeline.InsertGeneratorIntoTimeline("Adjustment Clip")
                except Exception:
                    item = None
                if not item:
                    break
                # a piece that mostly hangs past the end is the thing the user
                # keeps trimming by hand before export - drop it instead
                overshoot = (int(item.GetEnd()) - origin) - end_frame
                length = int(item.GetDuration()) or 1
                if overshoot > 0 and overshoot > length * 0.5:
                    timeline.DeleteClips([item], False)
                    break
                pieces += 1
                position = int(item.GetEnd()) - origin

            for index in range(1, top):
                timeline.SetTrackLock("video", index, False)
            for index in range(1, timeline.GetTrackCount("audio") + 1):
                timeline.SetTrackLock("audio", index, False)
            leftovers = [x for x in (timeline.GetItemListInTrack("video", top) or [])
                         if "Adjustment" not in x.GetName()]
            if leftovers:
                timeline.DeleteClips(leftovers, False)
            if pieces:
                timeline.SetTrackName("video", top, "GRADE")
                say("  GRADE track on V%d: %d pieces" % (top, pieces))
            else:
                warnings.append("the Adjustment Clip did not go in. Color page > "
                                "Node Editor > switch Clip to Timeline, just as good")

    mark("grade")
    # ---- captions
    beats = group_into_beats(parse_srt(srt)) if srt else []
    if config["captions"].get("enabled", True) and srt:
        entries = parse_srt(srt)
        template, complaint = pick_template(
            media_pool, config["captions"]["template_bin"],
            config["captions"].get("template_name"), "captions")
        if complaint:
            warnings.append(complaint)

        if not template:
            pass
        elif entries:
            timeline.AddTrack("video")
            track = timeline.GetTrackCount("video")
            colour = hex_to_rgb(config["captions"].get("color"))
            font = (config["captions"].get("font") or "").strip()
            size = float(config["captions"].get("size") or 0)
            level = float(config["captions"].get("height") or 0)
            # the hook card owns the opening; a caption under it is clutter
            hook_config = config.get("hook") or {}
            blocked_until = (float(hook_config.get("seconds", 1.6))
                             if hook_config.get("card", True)
                             and hook_config.get("hide_captions_under", True) else 0.0)
            created, hidden = 0, 0
            for entry in entries:
                if entry["start"] < blocked_until - 0.05:
                    hidden += 1
                    continue
                record = origin + to_frames(entry["start"], fps)
                length = max(1, to_frames(entry["end"], fps) - to_frames(entry["start"], fps))
                result = media_pool.AppendToTimeline([{
                    "mediaPoolItem": template, "startFrame": 0, "endFrame": length - 1,
                    "trackIndex": track, "recordFrame": record}])
                if not result or not result[0]:
                    continue
                item = result[0]
                drift = length - int(item.GetDuration())
                if drift > 0:
                    timeline.DeleteClips([item], False)
                    result = media_pool.AppendToTimeline([{
                        "mediaPoolItem": template, "startFrame": 0,
                        "endFrame": length + drift - 1,
                        "trackIndex": track, "recordFrame": record}])
                    if not result or not result[0]:
                        continue
                    item = result[0]
                if item.GetFusionCompCount() <= 0:
                    continue
                comp = item.GetFusionCompByIndex(1)
                tool = comp.FindToolByID("TextPlus") if comp else None
                if not tool:
                    # many downloaded title packs wrap Text+ in a
                    # MacroOperator, and Resolve's API cannot see inside one -
                    # the comp comes back with no tools at all
                    warnings.append(
                        "the caption template has no Text+ at the top level. "
                        "Title packs hide Text+ inside a macro the script "
                        "cannot open - use a plain Text+, styled your way")
                    break
                tool.SetInput("StyledText", transform_text(
                    entry["text"],
                    config["captions"].get("remove_punctuation", True),
                    config["captions"].get("case", "keep")))
                if font:
                    tool.SetInput("Font", font)
                if size > 0:
                    tool.SetInput("Size", size)
                if colour:
                    tool.SetInput("Red1", colour[0])
                    tool.SetInput("Green1", colour[1])
                    tool.SetInput("Blue1", colour[2])
                if level > 0:
                    tool.SetInput("Center", [0.5, level])
                if edit.get("color_code_clips", True):
                    item.SetClipColor("Green")
                created += 1
            say("  captions on V%d: %d%s" % (
                track, created,
                (", %d hidden under the hook card" % hidden) if hidden else ""))

    mark("captions")
    # ---- hook card: the first frame has to carry the promise, before any
    # b-roll gets a chance to look like generic stock
    hook_config = config.get("hook") or {}
    if hook_config.get("card", True) and total:
        hook_text = (hook_config.get("text") or "").strip() or script_hook(slot)
        if not hook_text and beats:
            hook_text = beats[0]["text"].replace("\n", " ").strip()
        # the card can carry its own style - it is one big line, not a caption
        template, complaint = pick_template(
            media_pool, config["captions"]["template_bin"],
            (hook_config.get("template_name") or "").strip()
            or config["captions"].get("template_name"), "hook")
        if complaint:
            warnings.append(complaint)
        if hook_text and template:
            timeline = project.GetCurrentTimeline() or timeline
            timeline.AddTrack("video")
            track = timeline.GetTrackCount("video")
            length = max(1, to_frames(float(hook_config.get("seconds", 1.6)), fps))
            outcome = media_pool.AppendToTimeline([{
                "mediaPoolItem": template, "startFrame": 0, "endFrame": length - 1,
                "trackIndex": track, "recordFrame": origin}])
            if outcome and outcome[0] and outcome[0].GetFusionCompCount() > 0:
                comp = outcome[0].GetFusionCompByIndex(1)
                tool = comp.FindToolByID("TextPlus") if comp else None
                if tool:
                    wanted = float(hook_config.get("size") or 0.16)
                    shaped, size = fit_hook(
                        hook_text, wanted, int(hook_config.get("line_width", 18)))
                    tool.SetInput("StyledText", shaped)
                    tool.SetInput("Size", size)
                    if size < wanted - 0.004:
                        say("  hook too long, size dropped to %.3f" % size)
                    colour = hex_to_rgb(hook_config.get("color"))
                    if colour:
                        tool.SetInput("Red1", colour[0])
                        tool.SetInput("Green1", colour[1])
                        tool.SetInput("Blue1", colour[2])
                    if hook_config.get("height"):
                        tool.SetInput("Center", [0.5, float(hook_config["height"])])
                    outcome[0].SetClipColor("Pink")
                    timeline.SetTrackName("video", track, "HOOK")
                    say("  hook card on V%d: %s" % (track, hook_text[:46]))
            else:
                warnings.append("could not place the hook card")
        elif not hook_text:
            warnings.append("could not find the hook text (00_script.txt or the SRT)")

    mark("hook")
    # ---- markers
    if edit.get("markers_on_beats", True) and beats:
        added = 0
        for beat in beats:
            try:
                if timeline.AddMarker(origin + to_frames(beat["start"], fps), "Blue",
                                      beat["text"][:40], "", 1):
                    added += 1
            except Exception:
                break
        if added:
            say("  markers: %d" % added)

    mark("markers")
    # ---- render
    if config["render"].get("queue_job", True):
        # one folder for every finished clip, so publishing means opening a
        # single place instead of hunting through twenty-odd _out folders
        out_dir = (config["render"].get("output_dir") or "").strip() or RENDER_DIR
        os.makedirs(out_dir, exist_ok=True)
        try:
            project.SetCurrentRenderFormatAndCodec(
                config["render"].get("format", "mp4"), config["render"].get("codec", "H264"))
            last = max([len(timeline.GetItemListInTrack("video", 1) or []) and
                        (timeline.GetItemListInTrack("video", 1) or [])[-1].GetEnd() or 0,
                        to_frames(total, fps) + origin])
            project.SetRenderSettings({
                "SelectAllFrames": False,
                "MarkIn": origin,
                "MarkOut": max(origin + 1, last - 1),
                "TargetDir": out_dir,
                "CustomName": project_name.replace(" ", "_"),
                "FormatWidth": width, "FormatHeight": height, "FrameRate": fps,
                "VideoQuality": int(config["render"].get("bitrate_kbps", 20000)),
                "AudioCodec": "aac", "AudioBitRate": 320000,
                "ExportVideo": True, "ExportAudio": True})
            if project.AddRenderJob():
                say("  render job -> " + out_dir)
                if config["render"].get("start_render"):
                    project.StartRendering()
                    say("  render pornit")
        except Exception as error:
            warnings.append("render job failed: %s" % error)

    mark("render")
    # ---- summary
    say()
    say("--- %s ---" % project_name)
    for index in range(timeline.GetTrackCount("video"), 0, -1):
        say("  V%-2d %-8s %d clips" % (
            index, timeline.GetTrackName("video", index),
            len(timeline.GetItemListInTrack("video", index) or [])))
    for index in range(1, timeline.GetTrackCount("audio") + 1):
        say("  A%-2d %-8s %d clips" % (
            index, timeline.GetTrackName("audio", index),
            len(timeline.GetItemListInTrack("audio", index) or [])))
    if warnings:
        say()
        say("To fix by hand:")
        for note in warnings:
            say("  - " + note)

    if srt:
        written = write_publish_notes(base, project_name, parse_srt(srt), total,
                                      script_hook(slot))
        if written:
            target, problems = written
            say()
            if problems:
                say("Weak hook in the first 2 seconds:")
                for problem in problems:
                    say("  - " + problem)
            jargon = jargon_check(" ".join(e["text"] for e in parse_srt(srt)))
            if jargon:
                say("Termeni neexplicati: %s"
                    % ", ".join(term for term, _ in jargon[:6]))
            say("Posting brief: " + target)

    mark("sumar")
    manager.SaveProject()
    mark("salvare")
    from media_cache import flush, stats
    flush()
    known, probed = stats()
    say()
    say("Durations: %d measured now, %d cached" % (probed, known))
    say("Time: " + timing_report())
    say("Done. Fusion, grading and transitions are still yours.")


def cmd_doctor():
    say("ShortsFactory - checking the install")
    say("  root      : %s  %s" % (ROOT, "OK" if os.path.isdir(ROOT) else "MISSING"))
    say("  python    : %s" % sys.version.split()[0])
    # Printed whatever the version is. Which Python can drive Resolve is not a
    # property of the Python - 3.13 works on Resolve 19 and crashes on 21,
    # 3.14 the other way round - so there is no version here worth flagging,
    # only the fact that it was chosen by trying it.
    say("    (which Python works depends on your Resolve version;")
    say("     the factory tests them and uses one that loads)")
    say("  ffmpeg    : %s" % ("OK" if os.path.isfile(FFMPEG) else "MISSING - no audio mixdown"))
    say("  projects  : %d" % len(slot_dirs()))
    say("  active    : %s" % (read_active() or "none"))
    app = connect()
    if not app:
        say("  Resolve   : NOT RESPONDING")
        say("    1. Is Resolve actually open? Installed is not enough.")
        say("    2. Preferences > SYSTEM tab (not User) > General >")
        say("       External scripting using = Local, then restart Resolve.")
        say("    3. Are you on the FREE edition? From Resolve 19.1 onwards")
        say("       external scripting is Resolve STUDIO only, and no")
        say("       setting changes that.")
        say("       -> Use BUTTON 21 instead. It exports a timeline file you")
        say("          import with File > Import > Timeline, which works on")
        say("          any edition. You get the cut and the sound.")
        return
    say("  Resolve   : connected")

    # Which Resolve, and is it one this was built against. A buyer on 16 gets
    # told here, in one line, instead of meeting a confusing failure four
    # buttons later.
    try:
        product = app.GetProductName() or "DaVinci Resolve"
        version = app.GetVersionString() or "?"
    except Exception:
        product, version = "DaVinci Resolve", "?"
    say("  version   : %s %s" % (product, version))

    # If it answered at all, scripting works - so this is informational rather
    # than a gate. Worth saying anyway: someone on the free edition who somehow
    # got a connection is on borrowed time, because Blackmagic closed external
    # scripting to the free edition in 19.1.
    if "studio" not in str(product).lower():
        say("    NOTE: this is not the Studio edition. External scripting is")
        say("    Studio-only from Resolve 19.1 onwards - if it is working for")
        say("    you here, do not count on it surviving an update.")

    try:
        major = int(str(version).split(".")[0])
    except (ValueError, IndexError):
        major = 0
    if major and major < 18:
        say("    WARNING: built and tested on 19 and 21.x. Below 18 some of")
        say("    scripting calls this uses do not exist yet - the build will")
        say("    fail rather than misbehave. Updating is free.")
    elif major > 21:
        say("    NOTE: newer than what this was tested on (19 and 21.x).")
        say("    Nothing here is pinned to a version - the scripting library")
        say("    is found next to whichever Resolve is running - so it should")
        say("    be fine. Tell me if anything behaves oddly.")

    manager = app.GetProjectManager()
    project = manager.GetCurrentProject()
    say("  project   : %s" % (project.GetName() if project else "none"))
    projects = manager.GetProjectListInCurrentFolder() or []
    say("  template  : %s" % ("ShortsFactory TEMPLATE OK" if "ShortsFactory TEMPLATE" in projects
                              else "MISSING - captions cannot be generated"))


HELP = """ShortsFactory

  list              every project, and which files it has
  new "name"        a new numbered folder
  use 12            mark a project as the active one
  scan 12           check the files, write shots.json
  build 12          build it in Resolve
  doctor            check the connections

With no argument: builds the active project.
"""


def main():
    args = sys.argv[1:]
    command = args[0].lower() if args else "build"
    rest = [a for a in args[1:] if a.strip()]

    if command in ("help", "-h", "--help"):
        say(HELP)
    elif command == "list":
        cmd_list()
    elif command == "new":
        cmd_new(" ".join(rest) if rest else "free")
    elif command == "use":
        cmd_use(rest[0] if rest else "")
    elif command == "scan":
        cmd_scan((rest[0] if rest else "") or read_active())
    elif command == "doctor":
        cmd_doctor()
    elif command == "build":
        target = (rest[0] if rest else "") or read_active()
        if not target:
            say("No active project. Press button 1, then use the number.")
            return
        cmd_build(target)
    else:
        cmd_build(command)


if __name__ == "__main__":
    main()
