#!/usr/bin/env python
"""
Tighten the pauses in a voice-over, then rebuild its subtitles.

    python tighten_voice.py 19          # cut pauses down to 0.25s
    python tighten_voice.py 19 0.18     # tighter
    python tighten_voice.py all
    python tighten_voice.py 19 --undo   # put the original back

ElevenLabs leaves 0.4-0.6s between sentences. On a short that is dead air
exactly where people scroll. This trims every pause to a fixed length, keeps
the original as a backup, and re-runs the local transcription so the .srt
matches the new timing.

Nothing is uploaded and no credits are spent.
"""

import io
import os
import re
import subprocess
import sys

import paths

ROOT = paths.ROOT
FFMPEG = paths.ffmpeg()
FFPROBE = paths.ffprobe()
TRANSCRIBER = os.path.join(ROOT, "_scripts", "make_srt.py")

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac")
BACKUP_TAG = "_original_long"
THRESHOLD_DB = -40          # anything under this counts as silence
DEFAULT_PAUSE = 0.25        # what a pause becomes


def say(message=""):
    print(message)
    sys.stdout.flush()


def seconds(path):
    try:
        out = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout.strip()
        return float(out)
    except Exception:
        return 0.0


def silences(path, minimum=0.10):
    """Where the voice stops, according to ffmpeg's own detector."""
    try:
        done = subprocess.run(
            [FFMPEG, "-i", path, "-af",
             "silencedetect=noise=%ddB:d=%.2f" % (THRESHOLD_DB, minimum),
             "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=300)
    except Exception:
        return []
    spans, start = [], None
    for kind, value in re.findall(r"silence_(start|end):\s*(-?[0-9.]+)",
                                  done.stderr or ""):
        if kind == "start":
            start = float(value)
        elif start is not None:
            spans.append((max(0.0, start), float(value)))
            start = None
    return spans


def moved_to(moment, spans, pause):
    """
    Where a timestamp lands once the pauses are squeezed. Re-running Whisper
    would answer the same question in forty seconds; this answers it from the
    silence list in none, because the cut is arithmetic - every gap loses
    whatever it had beyond `pause`, and everything after it slides left.
    """
    removed = 0.0
    for start, end in spans:
        if end <= moment:
            removed += max(0.0, (end - start) - pause)
        elif start < moment:
            removed += max(0.0, min(moment - start, (end - start) - pause))
            break
        else:
            break
    return max(0.0, moment - removed)


def stamp(seconds_value):
    seconds_value = max(0.0, seconds_value)
    hours, rest = divmod(seconds_value, 3600)
    minutes, secs = divmod(rest, 60)
    whole = int(secs)
    return "%02d:%02d:%02d,%03d" % (hours, minutes, whole,
                                    round((secs - whole) * 1000))


def reslot_subtitles(slot, spans, pause):
    """Every .srt in the project, shifted onto the shortened voice."""
    folder = os.path.join(ROOT, slot, "04_srt")
    if not os.path.isdir(folder):
        return 0
    pattern = re.compile(
        r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")

    def shift(match):
        numbers = [int(v) for v in match.groups()]
        begin = numbers[0] * 3600 + numbers[1] * 60 + numbers[2] + numbers[3] / 1000.0
        finish = numbers[4] * 3600 + numbers[5] * 60 + numbers[6] + numbers[7] / 1000.0
        return "%s --> %s" % (stamp(moved_to(begin, spans, pause)),
                              stamp(moved_to(finish, spans, pause)))

    done = 0
    for name in sorted(os.listdir(folder)):
        if not name.lower().endswith(".srt"):
            continue
        path = os.path.join(folder, name)
        try:
            with io.open(path, encoding="utf-8-sig", errors="replace") as handle:
                text = handle.read()
            with io.open(path, "w", encoding="utf-8") as handle:
                handle.write(pattern.sub(shift, text))
            done += 1
        except OSError:
            continue
    return done


def slots(token=""):
    names = [n for n in sorted(os.listdir(ROOT))
             if re.match(r"^\d{2}_", n) and os.path.isdir(os.path.join(ROOT, n))]
    if not token or token.lower() in ("all", "toate"):
        return names
    if token.isdigit():
        prefix = "%02d_" % int(token)
        return [n for n in names if n.startswith(prefix)]
    return [n for n in names if n.lower().startswith(token.lower())]


def voice_files(slot):
    folder = os.path.join(ROOT, slot, "01_voice")
    if not os.path.isdir(folder):
        return None, None
    audio = [n for n in sorted(os.listdir(folder))
             if n.lower().endswith(AUDIO_EXT)]
    current = [n for n in audio if BACKUP_TAG not in n]
    backup = [n for n in audio if BACKUP_TAG in n]
    return (os.path.join(folder, current[0]) if current else None,
            os.path.join(folder, backup[0]) if backup else None)


def transcriber_python():
    """
    Which interpreter can run make_srt.

    faster-whisper is not installed in every Python on this machine - the one
    that drives Resolve is 3.13 and does not have it. Handing the transcriber
    to sys.executable therefore failed silently and left the old subtitles in
    place next to a new voice. Look for one that works instead.
    """
    candidates = [paths.python_with("faster_whisper")]
    for python in candidates:
        if not python or not os.path.isfile(python):
            continue
        try:
            probe = subprocess.run(
                [python, "-c", "import faster_whisper"],
                capture_output=True, timeout=120)
            if probe.returncode == 0:
                return python
        except Exception:
            continue
    return sys.executable


def transcribe(slot):
    if not os.path.isfile(TRANSCRIBER):
        say("  make_srt.py is missing, skipping subtitles")
        return
    say("  re-transcribing...")
    done = subprocess.run([transcriber_python(), TRANSCRIBER, slot],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    output = (done.stdout or "") + (done.stderr or "")
    if "wrote" not in output:
        # Silence here used to mean the project kept the subtitles belonging to
        # whatever voice it had before, which is worse than no subtitles at all
        say("  TRANSCRIPTION FAILED - the subtitles stay as they were:")
        for line in output.strip().splitlines()[-3:]:
            say("    " + line.strip())
        return
    for line in output.splitlines():
        if "wrote" in line or "words," in line:
            say("  " + line.strip())


def tighten(slot, pause, quick=False):
    voice, backup = voice_files(slot)
    if not voice:
        return False
    if backup:
        say("[%s] already has a tightened version. --undo to get the original back." % slot)
        return False

    before = seconds(voice)
    if before < 1:
        say("[%s] cannot read the duration" % slot)
        return False

    # measured before the cut, so the subtitles can be shifted instead of
    # transcribed all over again
    spans = silences(voice) if quick else []

    stem, ext = os.path.splitext(voice)
    keep = stem + BACKUP_TAG + ext
    trimmed = stem + "_scurtat" + ext

    # stop_silence is what a pause shrinks TO, not what gets removed
    graph = ("silenceremove=start_periods=1:start_silence=%.2f:start_threshold=%ddB:"
             "stop_periods=-1:stop_silence=%.2f:stop_threshold=%ddB:detection=rms"
             % (pause, THRESHOLD_DB, pause, THRESHOLD_DB))
    command = [FFMPEG, "-y", "-i", voice, "-af", graph]
    if ext.lower() == ".mp3":
        command += ["-c:a", "libmp3lame", "-q:a", "2"]
    command.append(trimmed)

    try:
        done = subprocess.run(command, capture_output=True, timeout=600)
    except Exception as error:
        say("[%s] ffmpeg a crapat: %s" % (slot, error))
        return False
    if done.returncode != 0 or not os.path.isfile(trimmed):
        tail = (done.stderr or b"").decode("utf-8", "ignore").strip().splitlines()[-1:]
        say("[%s] ffmpeg failed: %s" % (slot, tail[0] if tail else "cod necunoscut"))
        return False

    after = seconds(trimmed)
    if after < before * 0.5:
        # something went wrong - a real voice-over never halves
        os.remove(trimmed)
        say("[%s] the result is suspiciously short (%.1fs of %.1fs), gave up"
            % (slot, after, before))
        return False
    if before - after < 0.15:
        os.remove(trimmed)
        say("[%s] there were no pauses to cut (%.1fs)" % (slot, before))
        return False

    os.replace(voice, keep)
    os.replace(trimmed, voice)
    say("[%s] %.1fs -> %.1fs  (minus %.1fs)" % (slot, before, after, before - after))
    retire_shots(slot)
    if quick:
        moved = reslot_subtitles(slot, spans, pause)
        say("  %d subtitles moved onto the new timings (no re-transcription)" % moved)
    else:
        transcribe(slot)
    return True


def retire_shots(slot):
    """
    The shot list was cut to the old timings. Leaving it in place means the
    next build lays b-roll past the end of the voice - so it goes aside, and
    Build writes a fresh one from the new subtitles.
    """
    path = os.path.join(ROOT, slot, "shots.json")
    if not os.path.isfile(path):
        return
    aside = os.path.join(ROOT, slot, "shots_before_tightening.json")
    try:
        os.replace(path, aside)
        say("  shots.json set aside - Build will rebuild it on the new timings")
    except OSError as error:
        say("  could not move shots.json: %s" % error)


def undo(slot):
    voice, backup = voice_files(slot)
    if not backup:
        say("[%s] has no backup" % slot)
        return False
    if voice:
        os.remove(voice)
    os.replace(backup, backup.replace(BACKUP_TAG, ""))
    say("[%s] original restaurat" % slot)
    retire_shots(slot)
    transcribe(slot)
    return True


def main():
    args = [a for a in sys.argv[1:] if a.strip()]
    reverse = "--undo" in args
    args = [a for a in args if not a.startswith("--")]
    token = args[0] if args else ""
    pause = DEFAULT_PAUSE
    if len(args) > 1:
        try:
            pause = max(0.05, min(1.0, float(args[1])))
        except ValueError:
            pass

    chosen = slots(token)
    if not chosen:
        say("Cannot find project '%s'." % token)
        return
    if not os.path.isfile(FFMPEG):
        say("Cannot find ffmpeg.")
        return

    if not reverse:
        say("Pauses drop to %.2f seconds. The original is kept." % pause)
    done = 0
    for slot in chosen:
        done += 1 if (undo(slot) if reverse else tighten(slot, pause)) else 0
    say()
    say("Done: %d projects." % done)
    if done and not reverse:
        say("Run Build again to bring it into Resolve.")


if __name__ == "__main__":
    main()
