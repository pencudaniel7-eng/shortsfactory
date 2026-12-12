#!/usr/bin/env python
"""
make_voice_local.py - the voice-over, without ElevenLabs and without credits.

    python make_voice_local.py            every project that has no voice yet
    python make_voice_local.py 20         project 20 only
    python make_voice_local.py 20 --force redo the voice over the existing one
    python make_voice_local.py --voices   which voices are available
    python make_voice_local.py 20 --engine piper    try another engine

Same contract as make_voice.py: reads <slot>\\01_voice\\text.txt, writes
<slot>\\01_voice\\<slot>.mp3, then runs make_srt.py over it. Nothing is
metered, so a script can be re-recorded as many times as it takes.

Four engines, chosen in _library\\voice_local.json:

  chatterbox  Clones a voice from 10-15 seconds of reference audio, on the
              GPU. The most realistic, and the only one that can keep the
              new clips sounding like the ones already published - the
              reference is cut from the ElevenLabs voice-over itself.
              Slowest: about two minutes for a fifteen second read.
  kokoro      Kokoro-82M on onnxruntime. Fully offline, good, and quick -
              ~26s for a 35 second read. The workhorse when speed matters.
  piper       Smallest and simplest, fully offline. A step below Kokoro.
  edge        Microsoft's neural voices. NOT offline - it calls the same
              endpoint Edge's Read Aloud uses - but free and unlimited.
              Undocumented, so it can break without warning; the offline
              engines are the fallback.
"""

import io
import json
import os
import re
import subprocess
import sys
import tempfile

import paths

ROOT = paths.ROOT
LIBRARY = os.path.join(ROOT, "_library")
TTS_DIR = os.path.join(LIBRARY, "tts")
VOICE_FILE = os.path.join(LIBRARY, "voice_local.json")
TRANSCRIBER = os.path.join(ROOT, "_scripts", "make_srt.py")

FFMPEG = paths.ffmpeg()

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac")

DEFAULT_CONFIG = {
    "_help": "engine = chatterbox | kokoro | piper | edge. Run with --voices to see them all.",
    "engine": "edge",
    "kokoro": {
        "voice": "am_michael",
        "speed": 1.15,
        "model": "kokoro-v1.0.onnx",
        "voices_file": "voices-v1.0.bin",
    },
    "piper": {
        "voice": "en_US-ryan-high.onnx",
        "speed": 1.0,
    },
    "edge": {
        "voice": "en-US-AndrewNeural",
        "rate": "+12%",
        "pitch": "+0Hz",
    },
    "chatterbox": {
        "voice": "reference_daniel.wav",
        "exaggeration": 0.5,
        "cfg_weight": 0.5,
        "temperature": 0.7,
        "device": "auto",
    },
}


def say(message=""):
    print(message)
    sys.stdout.flush()


def load_config():
    stored = {}
    if os.path.isfile(VOICE_FILE):
        try:
            with io.open(VOICE_FILE, encoding="utf-8") as handle:
                stored = json.load(handle)
        except ValueError as error:
            say("voice_local.json e stricat (%s) - folosesc valorile implicite" % error)
    config = json.loads(json.dumps(DEFAULT_CONFIG))
    for key, value in (stored or {}).items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    with io.open(VOICE_FILE, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2, ensure_ascii=False)
    return config


# ---------------------------------------------------------------- engines


def _to_mp3(wav_path, target):
    """Everything lands as mp3, the way the ElevenLabs path already does."""
    if not os.path.isfile(FFMPEG):
        return None
    done = subprocess.run(
        [FFMPEG, "-y", "-i", wav_path, "-codec:a", "libmp3lame",
         "-b:a", "192k", "-ar", "44100", target],
        capture_output=True, timeout=600)
    return target if done.returncode == 0 and os.path.isfile(target) else None


_kokoro = None


def speak_kokoro(text, target, settings):
    """Kokoro-82M through onnxruntime. The model loads once per run."""
    global _kokoro
    import soundfile
    from kokoro_onnx import Kokoro
    if _kokoro is None:
        model = os.path.join(TTS_DIR, settings.get("model", "kokoro-v1.0.onnx"))
        voices = os.path.join(TTS_DIR, settings.get("voices_file", "voices-v1.0.bin"))
        for path in (model, voices):
            if not os.path.isfile(path):
                return None, "missing %s - see _library\\tts" % os.path.basename(path)
        _kokoro = Kokoro(model, voices)
    samples, rate = _kokoro.create(
        text, voice=settings.get("voice", "am_michael"),
        speed=float(settings.get("speed", 1.0)), lang="en-us")
    scratch = os.path.join(tempfile.gettempdir(), "_kokoro.wav")
    soundfile.write(scratch, samples, rate)
    return _to_mp3(scratch, target), "ffmpeg could not make the mp3"


_piper = None


def speak_piper(text, target, settings):
    global _piper
    import wave
    from piper import PiperVoice
    if _piper is None:
        model = os.path.join(TTS_DIR, settings.get("voice", "en_US-ryan-high.onnx"))
        if not os.path.isfile(model):
            return None, "missing %s - see _library\\tts" % os.path.basename(model)
        _piper = PiperVoice.load(model)
    scratch = os.path.join(tempfile.gettempdir(), "_piper.wav")
    with wave.open(scratch, "wb") as handle:
        _piper.synthesize_wav(text, handle)
    return _to_mp3(scratch, target), "ffmpeg could not make the mp3"


def speak_edge(text, target, settings):
    """Microsoft's neural voices. Online, but free and unmetered."""
    import asyncio
    import edge_tts

    async def go():
        speaker = edge_tts.Communicate(
            text, settings.get("voice", "en-US-AndrewNeural"),
            rate=settings.get("rate", "+0%"), pitch=settings.get("pitch", "+0Hz"))
        await speaker.save(target)

    asyncio.run(go())
    if os.path.isfile(target) and os.path.getsize(target) > 20000:
        return target, ""
    return None, "empty answer - the Edge endpoint may be down, try kokoro"


_chatterbox = None


def _sentences(text, limit=280):
    """
    Chatterbox loses the thread past roughly half a minute of speech, so the
    read is cut on sentence ends and stitched back together afterwards.
    """
    parts, current = [], ""
    for piece in re.split(r"(?<=[.!?])\s+", text.strip()):
        if not piece:
            continue
        if current and len(current) + len(piece) + 1 > limit:
            parts.append(current)
            current = piece
        else:
            current = (current + " " + piece).strip()
    if current:
        parts.append(current)
    return parts


def speak_chatterbox(text, target, settings):
    """
    Chatterbox clones a voice from a few seconds of reference audio, so the
    clips keep sounding like the ones already published instead of restarting
    the channel with a different narrator.
    """
    global _chatterbox
    import soundfile
    import torch
    from chatterbox.tts import ChatterboxTTS

    reference = os.path.join(TTS_DIR, settings.get("voice", "reference_daniel.wav"))
    if not os.path.isfile(reference):
        return None, ("reference %s is missing - put 10-15s of clean voice in "
                      "_library\\tts" % os.path.basename(reference))

    device = settings.get("device", "auto")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if _chatterbox is None:
        say("  loading the model on %s (the first time is slow, it downloads)" % device)
        _chatterbox = ChatterboxTTS.from_pretrained(device=device)

    chunks = _sentences(text)
    waves = []
    for index, chunk in enumerate(chunks):
        if len(chunks) > 1:
            say("  bucata %d/%d" % (index + 1, len(chunks)))
        waves.append(_chatterbox.generate(
            chunk, audio_prompt_path=reference,
            exaggeration=float(settings.get("exaggeration", 0.5)),
            cfg_weight=float(settings.get("cfg_weight", 0.5)),
            temperature=float(settings.get("temperature", 0.7))))
    # a breath between sentences, so the stitching does not sound clipped
    gap = torch.zeros(1, int(_chatterbox.sr * 0.18))
    joined = waves[0]
    for wave in waves[1:]:
        joined = torch.cat([joined, gap, wave], dim=1)

    # torchaudio.save now wants torchcodec on top; soundfile is already here
    # for Kokoro and writes the same wav
    scratch = os.path.join(tempfile.gettempdir(), "_chatterbox.wav")
    soundfile.write(scratch, joined.squeeze(0).cpu().numpy(), _chatterbox.sr)
    return _to_mp3(scratch, target), "ffmpeg could not make the mp3"


ENGINES = {"kokoro": speak_kokoro, "piper": speak_piper, "edge": speak_edge,
           "chatterbox": speak_chatterbox}


def speak(engine, text, target, settings):
    handler = ENGINES.get(engine)
    if not handler:
        return None, ("unknown engine '%s' - pick chatterbox, kokoro, piper or edge"
                      % engine)
    try:
        written, complaint = handler(text, target, settings)
    except Exception as error:
        return None, "%s a crapat: %s" % (engine, error)
    if written:
        return written, ""
    return None, complaint or "generation failed"


def list_voices():
    say("KOKORO  (offline, cea mai buna calitate)")
    try:
        from kokoro_onnx import Kokoro
        model = os.path.join(TTS_DIR, "kokoro-v1.0.onnx")
        voices = os.path.join(TTS_DIR, "voices-v1.0.bin")
        names = sorted(Kokoro(model, voices).get_voices())
        for prefix, label in (("am_", "barbat US"), ("bm_", "barbat UK"),
                              ("af_", "femeie US"), ("bf_", "femeie UK")):
            found = [n for n in names if n.startswith(prefix)]
            if found:
                say("  %-12s %s" % (label, ", ".join(found)))
    except Exception as error:
        say("  indisponibil: %s" % error)

    say()
    say("PIPER  (offline, cel mai rapid)")
    models = sorted(n for n in os.listdir(TTS_DIR) if n.endswith(".onnx")
                    and not n.startswith("kokoro")) if os.path.isdir(TTS_DIR) else []
    say("  " + (", ".join(models) if models else "no model downloaded"))
    say("  altele: huggingface.co/rhasspy/piper-voices")

    say()
    say("EDGE  (online, free, closest to ElevenLabs)")
    try:
        import asyncio
        import edge_tts
        found = asyncio.run(edge_tts.list_voices())
        males = [v["ShortName"] for v in found
                 if v.get("Locale", "").startswith(("en-US", "en-GB"))
                 and v.get("Gender") == "Male"]
        say("  " + ", ".join(sorted(males)))
    except Exception as error:
        say("  indisponibil: %s" % error)


# ---------------------------------------------------------------- projects


def slots():
    return [name for name in sorted(os.listdir(ROOT))
            if re.match(r"^\d{2}_", name) and os.path.isdir(os.path.join(ROOT, name))]


def resolve_slot(token):
    token = str(token).strip()
    if token.isdigit():
        prefix = "%02d_" % int(token)
        return next((n for n in slots() if n.startswith(prefix)), None)
    return next((n for n in slots() if n.lower().startswith(token.lower())), None)


def has_voice(base):
    folder = os.path.join(base, "01_voice")
    return any(n.lower().endswith(AUDIO_EXT) for n in os.listdir(folder)) \
        if os.path.isdir(folder) else False


def pending(chosen, force):
    plan = []
    for slot in chosen:
        text_file = os.path.join(ROOT, slot, "01_voice", "text.txt")
        if not os.path.isfile(text_file):
            continue
        if has_voice(os.path.join(ROOT, slot)) and not force:
            continue
        with io.open(text_file, encoding="utf-8") as handle:
            text = handle.read().strip()
        if text:
            plan.append((slot, len(text)))
    return plan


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
    say("  transcribing...")
    done = subprocess.run([transcriber_python(), TRANSCRIBER, slot],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    output = (done.stdout or "") + (done.stderr or "")
    if "wrote" not in output:
        # Silence here used to mean the project kept the subtitles belonging to
        # whatever voice it had before, which is worse than no subtitles at all
        say("  TRANSCRIPTION FAILED - the subtitles stay as they were:")
        for line in output.strip().splitlines()[-3:]:
            say("    " + line.strip())
        return
    for line in output.splitlines():
        if line.strip().startswith(("wrote", "  wrote", "Transcript")):
            say("  " + line.strip())


def process(slot, engine, settings, force):
    base = os.path.join(ROOT, slot)
    text_file = os.path.join(base, "01_voice", "text.txt")
    if not os.path.isfile(text_file):
        return False
    if has_voice(base) and not force:
        say("[%s] already has a voice, skipping" % slot)
        return False

    with io.open(text_file, encoding="utf-8") as handle:
        text = handle.read().strip()
    if not text:
        say("[%s] text.txt e gol" % slot)
        return False

    say("[%s] %d words" % (slot, len(text.split())))
    target = os.path.join(base, "01_voice", "%s.mp3" % slot)
    written, complaint = speak(engine, text, target, settings)
    if written:
        say("  wrote %s (%.1f MB)"
            % (os.path.basename(target), os.path.getsize(target) / 1e6))
        transcribe(slot)
        return True
    say("  failed: " + complaint)
    return False


def main():
    force = "--force" in sys.argv
    dry = "--dry" in sys.argv
    if "--voices" in sys.argv:
        list_voices()
        return

    config = load_config()
    engine = config.get("engine", "edge")
    if "--engine" in sys.argv:
        position = sys.argv.index("--engine")
        if position + 1 < len(sys.argv):
            engine = sys.argv[position + 1].strip().lower()
    settings = config.get(engine) or {}

    args, previous = [], ""
    for value in sys.argv[1:]:
        if not value.startswith("--") and previous != "--engine":
            args.append(value)
        previous = value
    target = args[0] if args else "all"

    say("Engine: %s   voice: %s" % (engine, settings.get("voice", "?")))
    if engine == "edge":
        say("  (online, but free and unlimited)")
    else:
        say("  (offline, nothing leaves this computer)")
    say()

    if target.lower() in ("all", "toate"):
        chosen = slots()
    else:
        one = resolve_slot(target)
        if not one:
            say("Cannot find project '%s'." % target)
            return
        chosen = [one]

    plan = pending(chosen, force)
    if not plan:
        say("Nothing to generate: they all have a voice already, or no text.")
        say("Add --force to redo a voice that already exists.")
        return

    say("To generate: %d projects, %s characters. Cost: nothing."
        % (len(plan), "{:,}".format(sum(chars for _, chars in plan))))
    for slot, chars in plan:
        say("  %-40s %5s chars" % (slot[:40], "{:,}".format(chars)))
    say()
    if dry:
        say("--dry: nothing generated.")
        return

    done = sum(1 for slot, _ in plan if process(slot, engine, settings, force))
    say()
    say("Generated %d voices with %s. Zero credits spent." % (done, engine))


if __name__ == "__main__":
    main()
