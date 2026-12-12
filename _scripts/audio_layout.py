"""
Sound layout for ShortsFactory.

Resolve's scripting API cannot place an audio clip on a timeline - every call
comes back empty - but it imports FCPXML without complaint. So the whole sound
design is written out as one FCPXML and Resolve lays the tracks itself:

    A1  voice
    A2  a hit on every cut
    A3  accents (riser, ding)
    A4  music, looped to length and turned down

Everything stays a separate clip you can move, mute or replace by hand.
"""

import os
import random
import subprocess
import sys

import paths

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FFPROBE = paths.ffprobe()

# same cache the builder uses - see media_cache.py for why it exists
from media_cache import media_seconds


def pick_by_words(paths, words):
    for path in paths:
        name = os.path.basename(path).lower()
        if any(word in name for word in words):
            return path
    return None


FFMPEG = FFPROBE.replace("ffprobe.exe", "ffmpeg.exe")


def _run(command, timeout=600):
    try:
        done = subprocess.run(command, capture_output=True, timeout=timeout)
    except Exception:
        return False
    return done.returncode == 0


def _recipe(sources, settings):
    """What a rendered file was made from: the inputs, and the knobs used."""
    parts = [repr(settings)]
    for path in sources:
        try:
            stat = os.stat(path)
            parts.append("%s|%d|%d" % (os.path.normcase(path), stat.st_mtime_ns, stat.st_size))
        except OSError:
            parts.append(path)
    return "\n".join(parts)


def _already_made(out_path, recipe):
    """
    Rebuilding the same project asks ffmpeg for a file it produced last time,
    and merely starting ffmpeg costs a second on this machine. Skip it when
    nothing that went into the file has changed.
    """
    marker = out_path + ".recipe"
    if not (os.path.isfile(out_path) and os.path.isfile(marker)):
        return False
    try:
        with open(marker, encoding="utf-8") as handle:
            return handle.read() == recipe
    except Exception:
        return False


def _remember(out_path, recipe):
    try:
        with open(out_path + ".recipe", "w", encoding="utf-8") as handle:
            handle.write(recipe)
    except Exception:
        pass


def normalise_voice(voice, out_path, target_lufs=-14.0):
    """
    Platforms turn everything down to about -14 LUFS anyway. Getting there
    first means the voice keeps its punch instead of being squashed on upload.
    """
    if not os.path.isfile(FFMPEG):
        return None
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    recipe = _recipe([voice], ("loudnorm", target_lufs))
    if _already_made(out_path, recipe):
        return out_path
    ok = _run([FFMPEG, "-y", "-i", voice,
               "-af", "loudnorm=I=%s:TP=-1.5:LRA=11" % target_lufs,
               "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", out_path])
    if not (ok and os.path.isfile(out_path)):
        return None
    _remember(out_path, recipe)
    return out_path


def duck_music(voice, music, out_path, total, gain_db=-20, ratio=8):
    """
    Pre-render the music with the voice keyed into a sidechain compressor, so
    it steps back under every word instead of fighting it at a fixed level.
    The result is one file the length of the edit - no looping in the XML.
    """
    if not os.path.isfile(FFMPEG) or total <= 0:
        return None
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # the length of the edit is part of the recipe: the bed is rendered to fit
    recipe = _recipe([voice, music], ("duck", round(total, 3), gain_db, ratio))
    if _already_made(out_path, recipe):
        return out_path
    length = media_seconds(music)
    loops = max(0, int(total // max(0.5, length)) + 1)
    graph = (
        "[1:a]volume=%sdB,atrim=0:%.3f,asetpts=N/SR/TB,"
        "afade=t=in:st=0:d=0.8,afade=t=out:st=%.3f:d=1.0[bed];"
        "[bed][0:a]sidechaincompress=threshold=0.03:ratio=%d:attack=15:release=350[out]"
        % (gain_db, total, max(0.1, total - 1.0), ratio)
    )
    ok = _run([FFMPEG, "-y",
               "-i", voice,
               "-stream_loop", str(loops), "-i", music,
               "-filter_complex", graph,
               "-map", "[out]", "-c:a", "pcm_s16le",
               "-ar", "48000", "-ac", "2", out_path])
    if not (ok and os.path.isfile(out_path)):
        return None
    _remember(out_path, recipe)
    return out_path


def _rational(seconds, fps):
    return "%d/%ds" % (int(round(seconds * fps)) * 100, int(round(fps)) * 100)


def _file_url(path):
    return "file://localhost/" + (path.replace("\\", "/")
                                  .replace("%", "%25")
                                  .replace(" ", "%20")
                                  .replace("#", "%23"))


def build_audio_fcpxml(voice, sfx, cut_times, config, out_path, total, fps, width,
                       height, music_hint=None):
    """Return (fcpxml_path, notes) or (None, reason)."""
    audio = config["audio"]

    music = None
    wanted = (audio.get("music_file") or "").strip().lower()
    if wanted:
        music = next((p for p in sfx if os.path.basename(p).lower() == wanted), None)
        if not music:
            return None, "music_file '%s' is not in 03_sfx" % wanted
    elif music_hint:
        # the builder already knows which file it picked as the bed; measuring
        # the whole pool again to rediscover it costs a second per effect
        music = music_hint
    elif sfx:
        scored = sorted(((media_seconds(p), p) for p in sfx), reverse=True)
        if scored and scored[0][0] > max(20.0, total):
            music = scored[0][1]

    # a pool, not a single file - one whoosh repeated on every cut is the
    # fastest way to make a short sound cheap
    cut_pool = []
    if audio.get("sfx_on_cuts", True):
        wanted = (audio.get("sfx_cut_file") or "").strip().lower()
        if wanted:
            cut_pool = [p for p in sfx if os.path.basename(p).lower() == wanted]
        else:
            cut_pool = [p for p in sfx if any(
                word in os.path.basename(p).lower()
                for word in ("whoosh", "woosh", "swoosh", "transition", "pop",
                             "magic", "impact", "hit", "swipe"))]
    whoosh = cut_pool[0] if cut_pool else None
    def any_of(words):
        found = [p for p in sfx if any(w in os.path.basename(p).lower() for w in words)]
        return random.choice(found) if found else None

    riser = any_of(("riser", "build", "rise")) if audio.get("riser_before_last_beat", True) else None
    ding = (any_of(("ding", "bell", "notification", "chime"))
            if audio.get("ding_on_last_beat", True) else None)

    gain = audio.get("sfx_gain_db", -9)

    voice_layer = [("voice", voice, 0.0, min(total, media_seconds(voice)), 0)]
    hits, accents, music_pieces = [], [], []

    def family(path):
        name = os.path.basename(path).lower()
        for tag in ("whoosh", "woosh", "swoosh", "swipe"):
            if tag in name:
                return "air"
        for tag in ("impact", "hit", "boom"):
            if tag in name:
                return "impact"
        for tag in ("transition",):
            if tag in name:
                return "transition"
        return "other"

    if cut_pool:
        chance = float(audio.get("sfx_cut_chance", 0.6))
        spacing = float(audio.get("sfx_min_spacing", 0.9))
        previous, previous_family, last_at = None, None, -99.0
        for index, moment in enumerate(cut_times):
            if not (0.05 < moment < total - 0.2):
                continue
            if moment - last_at < spacing:
                continue
            # the opening cut always gets one, it carries the hook
            if index > 0 and chance < 1.0 and random.random() > chance:
                continue
            choices = [c for c in cut_pool
                       if c != previous and family(c) != previous_family]
            choices = choices or [c for c in cut_pool if c != previous] or cut_pool
            chosen = random.choice(choices)
            previous, previous_family, last_at = chosen, family(chosen), moment
            span = min(1.6, media_seconds(chosen))
            hits.append(("cut", chosen, max(0.0, moment - 0.12),
                         min(span, total - moment + 0.12), gain))
    cta_at = cut_times[-1] if cut_times else None
    ding_at = min(cta_at, total - 0.6) if (ding and cta_at is not None) else None
    if riser and total > 3 and cta_at is not None:
        # the riser should run INTO the call to action, not over the end
        span = min(2.5, media_seconds(riser))
        start = max(0.0, cta_at - span)
        accents.append(("riser", riser, start, max(0.4, span - 0.05), gain - 5))
    if ding_at is not None:
        accents.append(("ding", ding, ding_at, min(1.5, media_seconds(ding)), gain))

    impact = any_of(("impact", "boom", "hit")) if audio.get("impact_on_cta", True) else None
    if impact and cta_at is not None:
        accents.append(("impact", impact, cta_at, min(2.0, media_seconds(impact)), gain - 1))
    if music:
        level = audio.get("music_gain_db", -20)
        ducked = None
        if audio.get("duck_music", True):
            ducked = duck_music(voice, music,
                                os.path.join(os.path.dirname(out_path), "_muzica.wav"),
                                total, level, int(audio.get("duck_ratio", 8)))
        if ducked:
            # already at level, faded and shaped - drop it in as one piece
            music_pieces.append(("muzica", ducked, 0.0, total, 0))
        else:
            length = media_seconds(music)
            tail = 1.2 if total > 4 else 0.0
            body = max(0.5, total - tail)
            position = 0.0
            while position < body - 0.05 and len(music_pieces) < 20 and length > 0.5:
                span = min(length, body - position)
                music_pieces.append(("muzica", music, position, span, level))
                position += span
            if tail:
                music_pieces.append(("muzica-final", music, body,
                                     min(tail, max(0.1, length - (body % length))),
                                     level - 8))

    layers = [voice_layer]
    notes = ["A1 voice"]
    track = 2
    if hits:
        layers.append(hits)
        used = sorted({os.path.basename(h[1]) for h in hits})
        notes.append("A%d %d effects on cuts, %d different sounds" % (
            track, len(hits), len(used)))
        track += 1
    if accents:
        # two accents that overlap would silently drop one another, so anything
        # that clashes goes to its own lane
        lanes = []
        for entry in accents:
            for lane in lanes:
                if all(entry[2] >= other[2] + other[3] - 0.02
                       or entry[2] + entry[3] <= other[2] + 0.02 for other in lane):
                    lane.append(entry)
                    break
            else:
                lanes.append([entry])
        for lane in lanes:
            layers.append(lane)
            notes.append("A%d %s" % (track, ", ".join(
                "%s at %.1fs" % (name, at) for name, _, at, _, _ in lane)))
            track += 1
    if music_pieces:
        layers.append(music_pieces)
        shaped = " (ducked under the voice)" if music_pieces[0][1] != music else ""
        notes.append("A%d muzica: %s%s" % (track, os.path.basename(music), shaped))

    if len(layers) == 1:
        return None, None

    identifiers, assets = {}, []
    for layer in layers:
        for entry in layer:
            path = entry[1]
            if path not in identifiers:
                identifiers[path] = "a%d" % (len(identifiers) + 1)
                assets.append((identifiers[path], path))

    resource_lines = "\n".join(
        '    <asset id="%s" name="%s" src="%s" start="0s" duration="%s" hasVideo="0" '
        'hasAudio="1" audioSources="1" audioChannels="2" audioRate="48000"/>'
        % (ident, os.path.splitext(os.path.basename(path))[0], _file_url(path),
           _rational(media_seconds(path), fps))
        for ident, path in assets)

    # lane -1 is the TOP audio track, so the voice needs the deepest lane
    lane_count = len(layers)
    clip_lines = []
    for index, layer in enumerate(layers):
        lane = -(lane_count - index)
        for name, path, offset, span, level in layer:
            if span <= 0.02:
                continue
            volume = ('<adjust-volume amount="%sdB"/>' % level) if level else ""
            clip_lines.append(
                '        <audio ref="%s" lane="%d" offset="%s" name="%s" start="0s" '
                'duration="%s">%s</audio>'
                % (identifiers[path], lane, _rational(offset, fps), name,
                   _rational(span, fps), volume))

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
        '      <project name="Main">\n'
        '        <sequence format="r0" duration="%s" tcStart="0s" tcFormat="NDF" '
        'audioLayout="stereo" audioRate="48k">\n'
        '          <spine>\n'
        '        <gap name="Gap" offset="0s" start="0s" duration="%s">\n'
        '%s\n'
        '        </gap>\n'
        '          </spine>\n'
        '        </sequence>\n'
        '      </project>\n'
        '    </event>\n'
        '  </library>\n'
        '</fcpxml>\n'
    ) % (width, height, int(round(fps)), int(round(fps)) * 100, width, height,
         resource_lines, _rational(total, fps), _rational(total, fps),
         "\n".join(clip_lines))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(xml)
    return out_path, notes
