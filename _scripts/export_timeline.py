#!/usr/bin/env python
"""
export_timeline.py - the whole edit as one file, for Resolve to import.

    python export_timeline.py 5        one project
    python export_timeline.py          every project that has a shot list
    python export_timeline.py --list   which projects are ready

WHY THIS EXISTS. From Resolve 19.1 onwards Blackmagic restricted external
scripting to Resolve STUDIO. On the free edition nothing can drive Resolve
from another process, so button 5 cannot work there at all.

But Resolve imports timelines from a file on any edition, and that path does
not touch the scripting bridge. So instead of building the edit inside
Resolve, this writes it out:

    <project>\\_out\\timeline.fcpxml

and you import it with **File > Import > Timeline**. Resolve lays out the
tracks itself.

WHAT SURVIVES, AND WHAT DOES NOT. An honest table, because the difference is
the whole reason Studio is worth having:

    b-roll, cut to the voice        yes - every clip, at its own in-point
    voice, music, effects           yes - on separate tracks, still movable
    subtitles                       separately: import the .srt from 04_srt
    the colour grade                no - apply your own, or a LUT
    the hook card                   no - Text+ cannot travel in FCPXML
    saturation, tint, markers       no

So the free edition gets the cut, which is the part that takes an hour by
hand. The rest is a few minutes of work you were doing anyway.

Nothing here talks to Resolve. It reads files and writes a file.
"""

import io
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import paths

from media_cache import media_seconds

ROOT = paths.ROOT
CLIPS = os.path.join(ROOT, "Clips", "temp_pexels")
SCREENS = os.path.join(ROOT, "Clips", "screen_recordings")

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac")
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v", ".mkv", ".avi")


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


def config_of(slot):
    path = os.path.join(ROOT, slot, "project.json")
    try:
        with io.open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return {}


def shots_of(slot):
    path = os.path.join(ROOT, slot, "shots.json")
    try:
        with io.open(path, encoding="utf-8") as handle:
            found = json.load(handle)
        return found if isinstance(found, list) else []
    except Exception:
        return []


def locate(name, base):
    """
    Where a clip named in shots.json actually lives.

    Same order the builder uses: the project's own folder first, then the
    shared pool, then the screen recordings.
    """
    if not name:
        return None
    if os.path.isabs(name) and os.path.isfile(name):
        return name
    for folder in (os.path.join(base, "02_video"), CLIPS, SCREENS):
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate):
            return candidate
    return None


def first_file(folder, extensions):
    if not os.path.isdir(folder):
        return None
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(extensions) and not name.startswith("_"):
            return os.path.join(folder, name)
    return None


def available_clips(base):
    """Everything that could go on V1, nearest source first."""
    found = []
    for folder in (os.path.join(base, "02_video"), CLIPS, SCREENS):
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if name.lower().endswith(VIDEO_EXT) and not name.startswith("_"):
                found.append(os.path.join(folder, name))
    return found


def fill_shots(shots, base, seed):
    """
    Choose a clip for every shot that has none.

    The builder does this inside Resolve, which is exactly the thing a free
    edition cannot run - so a shot list written by button 4 arrives here with
    every `file` still empty. Without this, the export would have timings and
    nothing to show during them.

    Deliberately simple: shuffled, then dealt round-robin so the same clip
    never lands twice in a row. The builder's matching of clip to sentence
    needs the tag index and the vocabulary; that stays a Studio advantage.
    """
    named = [s for s in shots if (s.get("file") or "").strip()]
    if len(named) == len(shots):
        return shots, 0

    pool = available_clips(base)
    if not pool:
        return shots, 0

    order = list(pool)
    random.Random(seed).shuffle(order)

    filled, index, previous = 0, 0, None
    for shot in shots:
        if (shot.get("file") or "").strip():
            previous = shot["file"]
            continue
        choice = order[index % len(order)]
        if len(order) > 1 and os.path.basename(choice) == previous:
            index += 1
            choice = order[index % len(order)]
        shot["file"] = os.path.basename(choice)
        previous = shot["file"]
        index += 1
        filled += 1
    return shots, filled


# ------------------------------------------------------------------- fcpxml


def rational(seconds, fps):
    """
    FCPXML wants times as an exact rational, not a decimal.

    Rounding to whole frames first is what keeps a clip from landing half a
    frame off and Resolve then rendering a one-frame flash of the clip before.
    """
    frames = int(round(float(seconds) * fps))
    return "%d/%ds" % (frames * 100, int(round(fps)) * 100)


def file_url(path):
    return "file://localhost/" + (os.path.abspath(path).replace("\\", "/")
                                  .replace("%", "%25")
                                  .replace(" ", "%20")
                                  .replace("#", "%23"))


def escape(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def build(slot):
    base = os.path.join(ROOT, slot)
    config = config_of(slot)
    timeline = config.get("timeline") or {}
    width = int(timeline.get("width") or 1080)
    height = int(timeline.get("height") or 1920)
    fps = float(timeline.get("fps") or 30)

    shots = shots_of(slot)
    if not shots:
        return None, "no shots.json - press button 4 first"

    shots, filled = fill_shots(shots, base, slot)

    placed, missing = [], []
    for shot in shots:
        name = (shot.get("file") or "").strip()
        path = locate(name, base)
        if not path:
            if name:
                missing.append(name)
            continue
        start = float(shot.get("start") or 0)
        end = float(shot.get("end") or 0)
        if end - start <= 0.04:
            continue
        placed.append({
            "path": path,
            "offset": start,
            "span": end - start,
            "inpoint": float(shot.get("in") or 0),
        })

    if not placed:
        return None, "shots.json names no clip that exists on disk"

    total = max(entry["offset"] + entry["span"] for entry in placed)

    # audio: the voice, and the music if the factory rendered a mix
    tracks = []
    voice = first_file(os.path.join(base, "01_voice"), AUDIO_EXT)
    if voice:
        tracks.append(("Voice", voice, 0.0, min(total, media_seconds(voice)), 0))
    music = os.path.join(base, "_out", "_muzica.wav")
    if os.path.isfile(music):
        tracks.append(("Music", music, 0.0, min(total, media_seconds(music)), -20))

    # one asset per distinct file, video and audio kept apart because a
    # b-roll clip usually carries sound nobody asked for
    identifiers, assets = {}, []

    def asset_for(path, has_video, has_audio):
        key = (path, has_video)
        if key not in identifiers:
            identifiers[key] = "r%d" % (len(identifiers) + 1)
            assets.append((identifiers[key], path, has_video, has_audio))
        return identifiers[key]

    for entry in placed:
        entry["ref"] = asset_for(entry["path"], True, False)
    for index, (name, path, offset, span, level) in enumerate(tracks):
        tracks[index] = (name, path, offset, span, level,
                         asset_for(path, False, True))

    resource_lines = []
    for ident, path, has_video, has_audio in assets:
        seconds = media_seconds(path) or 60.0
        resource_lines.append(
            '    <asset id="%s" name="%s" src="%s" start="0s" duration="%s" '
            'hasVideo="%d" hasAudio="%d"%s/>'
            % (ident, escape(os.path.splitext(os.path.basename(path))[0]),
               file_url(path), rational(seconds, fps),
               1 if has_video else 0, 1 if has_audio else 0,
               ' audioSources="1" audioChannels="2" audioRate="48000"'
               if has_audio else ""))

    # The video goes ON the spine, not in a positive lane.
    #
    # Hanging it off a full-length gap was simpler and it imported fine - but
    # the gap occupies V1, so every clip landed on V2 with an empty track
    # underneath it. A spine of clips and gaps, laid end to end, puts the cut
    # where it belongs. The cost is that the pieces have to tile exactly, so
    # each element's duration is measured from one frame boundary to the next
    # rather than from the shot's own length.
    placed.sort(key=lambda entry: entry["offset"])

    frame = 1.0 / fps
    spine, cursor = [], 0.0
    for entry in placed:
        if entry["offset"] > cursor + frame / 2:
            spine.append(('gap', cursor, entry["offset"] - cursor, None))
        start = max(cursor, entry["offset"])
        finish = entry["offset"] + entry["span"]
        if finish - start <= frame / 2:
            continue
        spine.append(('video', start, finish - start, entry))
        cursor = finish

    # The audio rides on the first spine element, in negative lanes. Offsets
    # on a connected clip are relative to its parent, and the first element
    # starts at zero, so they stay absolute.
    #
    # Side effect, measured rather than guessed: on Resolve 19 the connected
    # audio pushed the video up a track, so the cut arrived on V2 with an
    # empty V1 underneath - removing the audio put it back, which is how we
    # knew. Resolve 21 imports it straight onto V1. It is cosmetic either way
    # - every clip is at the right time - so the possible empty track is
    # mentioned in the instructions instead of fought over.
    audio_lines = []
    for index, (name, path, offset, span, level, ref) in enumerate(tracks):
        volume = ('<adjust-volume amount="%ddB"/>' % level) if level else ""
        audio_lines.append(
            '              <audio ref="%s" lane="%d" offset="%s" start="0s" '
            'duration="%s" name="%s">%s</audio>'
            % (ref, -(index + 1), rational(offset, fps),
               rational(span, fps), escape(name), volume))

    clip_lines = []
    for position, (kind, start, span, entry) in enumerate(spine):
        children = "\n".join(audio_lines) if position == 0 and audio_lines else ""
        if kind == 'gap':
            if children:
                clip_lines.append(
                    '            <gap name="Gap" offset="%s" start="0s" '
                    'duration="%s">\n%s\n            </gap>'
                    % (rational(start, fps), rational(span, fps), children))
            else:
                clip_lines.append(
                    '            <gap name="Gap" offset="%s" start="0s" '
                    'duration="%s"/>'
                    % (rational(start, fps), rational(span, fps)))
            continue

        skipped = start - entry["offset"]
        head = (
            '            <video ref="%s" offset="%s" start="%s" duration="%s" '
            'name="%s"'
            % (entry["ref"], rational(start, fps),
               rational(entry["inpoint"] + skipped, fps),
               rational(span, fps),
               escape(os.path.basename(entry["path"]))))
        if children:
            clip_lines.append(head + ">\n" + children + "\n            </video>")
        else:
            clip_lines.append(head + "/>")

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE fcpxml>\n'
        '<fcpxml version="1.8">\n'
        '  <resources>\n'
        '    <format id="r0" name="FFVideoFormat%dx%dp%d" frameDuration="100/%ds" '
        'width="%d" height="%d"/>\n'
        '%s\n'
        '  </resources>\n'
        '  <library>\n'
        '    <event name="ShortsFactory">\n'
        '      <project name="%s">\n'
        '        <sequence format="r0" duration="%s" tcStart="0s" tcFormat="NDF" '
        'audioLayout="stereo" audioRate="48k">\n'
        '          <spine>\n'
        '%s\n'
        '          </spine>\n'
        '        </sequence>\n'
        '      </project>\n'
        '    </event>\n'
        '  </library>\n'
        '</fcpxml>\n'
    ) % (width, height, int(round(fps)), int(round(fps)) * 100, width, height,
         "\n".join(resource_lines), escape(slot),
         rational(total, fps), "\n".join(clip_lines))

    out_dir = os.path.join(base, "_out")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "timeline.fcpxml")
    io.open(out_path, "w", encoding="utf-8", newline="\n").write(xml)

    return {
        "path": out_path,
        "clips": len(placed),
        "audio": len(tracks),
        "seconds": total,
        "missing": missing,
        "filled": filled,
    }, None


def srt_of(slot):
    folder = os.path.join(ROOT, slot, "04_srt")
    if not os.path.isdir(folder):
        return None
    wanted = [n for n in sorted(os.listdir(folder)) if n.lower().endswith(".srt")]
    for name in wanted:
        if "PHRASES" in name.upper():
            return os.path.join(folder, name)
    return os.path.join(folder, wanted[0]) if wanted else None


def main():
    args = sys.argv[1:]

    if "--list" in args:
        say("%-38s %s" % ("PROJECT", "SHOTS"))
        say("-" * 56)
        for slot in slots():
            found = shots_of(slot)
            named = len([s for s in found if (s.get("file") or "").strip()])
            say("%-38s %s" % (slot[:38], named or "-"))
        return

    targets = [a for a in args if not a.startswith("--")]
    chosen = []
    if targets:
        for token in targets:
            slot = find_slot(token)
            if slot:
                chosen.append(slot)
            else:
                say("Cannot find project '%s'." % token)
    else:
        chosen = [s for s in slots() if shots_of(s)]

    if not chosen:
        say("No project has a shot list yet. Press button 4 first.")
        return

    done = 0
    for slot in chosen:
        result, problem = build(slot)
        if problem:
            say("[%s] %s" % (slot, problem))
            continue
        done += 1
        say("[%s] %d clips, %d audio tracks, %.1fs"
            % (slot, result["clips"], result["audio"], result["seconds"]))
        if result["missing"]:
            say("        %d clips named in shots.json were not on disk"
                % len(result["missing"]))
            for name in result["missing"][:4]:
                say("          " + name)
        say("        " + result["path"])

    if not done:
        return

    say()
    say("=" * 64)
    say("  HOW TO GET THIS INTO RESOLVE")
    say("=" * 64)
    say()
    say("  1. Open Resolve, make a new project")
    say("  2. File > Import > Timeline...")
    say("  3. Pick the timeline.fcpxml above")
    say("  4. When it asks, point it at the folder with your clips")
    say()
    say("  On Resolve 21 the cut lands straight on V1. On older versions it")
    say("  can arrive on V2 with an empty V1 underneath - the connected audio")
    say("  pushing it up a track. The timing is right either way; if you get")
    say("  the empty V1, delete it or keep it for your own titles.")
    say()
    say("  Subtitles come in separately, and only if you want them:")
    for slot in chosen:
        srt = srt_of(slot)
        if srt:
            say("     File > Import > Subtitle...   %s" % srt)
            break
    say()
    say("  This route works on the FREE edition of Resolve. It carries the")
    say("  cut and the sound - not the grade, the tint or the hook card.")
    say("  Those need Studio, where button 5 does the whole thing for you.")
    say()


if __name__ == "__main__":
    main()
