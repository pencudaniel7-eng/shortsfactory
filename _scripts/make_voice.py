#!/usr/bin/env python
"""
Generate the voice-over with ElevenLabs and transcribe it, without touching
anything else in the project.

    python make_voice.py 16        # one project
    python make_voice.py all       # every project that has a script and no voice
    python make_voice.py 16 --force
    python make_voice.py all --dry    # shows the cost, generates nothing
    python make_voice.py all --yes    # nu mai intreaba, porneste direct

Before every run it shows how many characters it will cost and how many
credits are left, and stops by itself if there are not enough.

Reads the text from <slot>\\01_voice\\text.txt (written by import_scripts.py),
saves the mp3 next to it, then runs the local transcription so 04_srt is filled
in as well. From there the project is ready for Build.

Needs an ElevenLabs key in

    E:\\Misc\\ShortsFactory\\_library\\elevenlabs_key.txt

The voice and its settings live in _library\\voice.json and are created with
sensible defaults on the first run.
"""

import io
import json
import os
import re
import subprocess
import sys

import paths
import net

ROOT = paths.ROOT
LIBRARY = os.path.join(ROOT, "_library")
KEY_FILE = os.path.join(LIBRARY, "elevenlabs_key.txt")
VOICE_FILE = os.path.join(LIBRARY, "voice.json")
TRANSCRIBER = os.path.join(ROOT, "_scripts", "make_srt.py")

DEFAULT_VOICE = {
    "_help": "voice_name is looked up in your account; voice_id overrides it when set",
    "voice_name": "Daniel",
    "voice_id": "",
    "model_id": "eleven_multilingual_v2",
    "stability": 0.5,
    "similarity_boost": 0.75,
    "style": 0.6,
    "use_speaker_boost": True,
    "speed": 1.2,
}

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac")


def say(message=""):
    print(message)
    sys.stdout.flush()


def read_key():
    if not os.path.isfile(KEY_FILE):
        os.makedirs(LIBRARY, exist_ok=True)
        with io.open(KEY_FILE, "w", encoding="utf-8") as handle:
            handle.write("# The key from elevenlabs.io, under Profile -> API Key.\n")
            handle.write("# One line, no quotes.\n")
        say("Created " + KEY_FILE)
        say("Put the key there and run again.")
        return None
    with io.open(KEY_FILE, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if not line.startswith("sk_"):
                say("The key in %s does not look like an ElevenLabs key." % KEY_FILE)
                say("  You pasted: %s...%s  (%d characters)"
                    % (line[:6], line[-4:], len(line)))
                say("  Keys start with 'sk_'. What you pasted looks like the key ID,")
                say("  that is, the string shown in the dashboard list.")
                say("  The real key is shown ONCE, when you create it:")
                say("  elevenlabs.io -> profile picture -> API Keys -> Create API Key")
                say("  Copy it then and paste it here. If you lost it, rotate the key.")
                return None
            return line
    say("The key is missing from " + KEY_FILE)
    return None


def voice_config():
    config = dict(DEFAULT_VOICE)
    if os.path.isfile(VOICE_FILE):
        try:
            with io.open(VOICE_FILE, encoding="utf-8") as handle:
                config.update(json.load(handle))
        except ValueError:
            say("voice.json e stricat, folosesc valorile implicite")
    with io.open(VOICE_FILE, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2, ensure_ascii=False)
    return config


def call(args, timeout=300, key=""):
    """
    O cerere catre ElevenLabs.

    Cheia NU intra in `args`. Pe Windows linia de comanda a oricarui
    proces se poate citi de catre alt proces al aceluiasi utilizator,
    so a header put there is a secret on public display for as long as the
    request lasts. net.request passes it through standard input instead.
    """
    headers = ["xi-api-key: " + key] if key else None
    try:
        return net.request(args[1:], headers=headers, timeout=timeout)
    except Exception as error:
        say("  request failed: %s" % error)
        return None


def server_message(path):
    """ElevenLabs answers errors as JSON, even when we asked for audio."""
    try:
        with io.open(path, "rb") as handle:
            head = handle.read(2000)
    except OSError:
        return ""
    if not head.startswith(b"{"):
        return ""
    try:
        detail = json.loads(head.decode("utf-8", "ignore")).get("detail")
    except ValueError:
        return ""
    if isinstance(detail, dict):
        return detail.get("message") or detail.get("status") or ""
    return str(detail or "")


def balance(key):
    """
    Characters left on the account. Every model bills the same on the free
    tier, so the only way to spend less is to write less.
    """
    done = call(["curl", "-sL",
                 "https://api.elevenlabs.io/v1/user/subscription"], 90, key)
    if not done:
        return None, None
    try:
        data = json.loads(done.stdout.decode("utf-8", "ignore"))
    except ValueError:
        return None, None
    used = data.get("character_count")
    limit = data.get("character_limit")
    if used is None or limit is None:
        return None, None
    return int(used), int(limit)


def account_voices(key):
    done = call(["curl", "-sL",
                 "https://api.elevenlabs.io/v1/voices"], 90, key)
    if not done:
        return []
    try:
        return json.loads(done.stdout.decode("utf-8", "ignore")).get("voices") or []
    except ValueError:
        return []


def resolve_voice(key, config):
    """
    Free accounts can only drive 'premade' voices through the API. The ones you
    added from the Voice Library come back as 'professional' and the API turns
    them down, so the category matters as much as the name.
    """
    voices = account_voices(key)
    by_id = {v.get("voice_id"): v for v in voices}

    if config.get("voice_id"):
        known = by_id.get(config["voice_id"])
        name = (known or {}).get("name") or config.get("voice_name") or config["voice_id"]
        return config["voice_id"], name, (known or {}).get("category", "?")

    wanted = (config.get("voice_name") or "").strip().lower()
    ordered = sorted(voices, key=lambda v: 0 if v.get("category") == "premade" else 1)
    for voice in ordered:
        if voice.get("name", "").strip().lower() == wanted:
            return voice.get("voice_id"), voice.get("name"), voice.get("category")
    for voice in ordered:
        if wanted and wanted in voice.get("name", "").lower():
            return voice.get("voice_id"), voice.get("name"), voice.get("category")

    say("  '%s' is not in your account." % config.get("voice_name"))
    premade = [v.get("name") for v in voices if v.get("category") == "premade"]
    if premade:
        say("  Premade voices available: " + ", ".join(premade[:8]))
    return None, None, None


def premade_fallback(key, preferred=("daniel", "adam", "brian", "eric", "bill")):
    """Something the account is definitely allowed to use."""
    voices = [v for v in account_voices(key) if v.get("category") == "premade"]
    for wanted in preferred:
        for voice in voices:
            if wanted in voice.get("name", "").lower():
                return voice.get("voice_id"), voice.get("name")
    if voices:
        return voices[0].get("voice_id"), voices[0].get("name")
    return None, None


def speak(key, voice_id, config, text, target):
    settings = {
        "stability": config.get("stability", 0.5),
        "similarity_boost": config.get("similarity_boost", 0.75),
        "style": config.get("style", 0.6),
        "use_speaker_boost": bool(config.get("use_speaker_boost", True)),
    }
    if config.get("speed"):
        settings["speed"] = config["speed"]
    payload = {"text": text, "model_id": config.get("model_id", "eleven_multilingual_v2"),
               "voice_settings": settings}

    body = os.path.join(os.path.dirname(target), "_request.json")
    with io.open(body, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)

    url = ("https://api.elevenlabs.io/v1/text-to-speech/%s?output_format=mp3_44100_128"
           % voice_id)
    done = call(["curl", "-sL", "-X", "POST", url,
                 "-H", "Content-Type: application/json",
                 "--data-binary", "@" + body,
                 "-o", target], 600, key)
    ok = bool(done and os.path.isfile(target) and os.path.getsize(target) > 20000)
    complaint = "" if ok else server_message(target)

    if not ok and config.get("speed"):
        # older models reject "speed" - retry without it
        settings.pop("speed", None)
        with io.open(body, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        done = call(["curl", "-sL", "-X", "POST", url,
                     "-H", "Content-Type: application/json",
                     "--data-binary", "@" + body,
                     "-o", target], 600, key)
        ok = bool(done and os.path.isfile(target) and os.path.getsize(target) > 20000)
        if not ok:
            complaint = server_message(target) or complaint

    try:
        os.remove(body)
    except OSError:
        pass
    if not ok and os.path.isfile(target):
        os.remove(target)
    return ok, complaint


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
    """What a run would actually send, before it sends it."""
    plan = []
    for slot in chosen:
        base = os.path.join(ROOT, slot)
        text_file = os.path.join(base, "01_voice", "text.txt")
        if not os.path.isfile(text_file):
            continue
        if has_voice(base) and not force:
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
        if line.strip().startswith(("wrote", "  wrote", "  ", "Transcript")):
            say("  " + line.strip())


LIBRARY_BLOCKED = "cannot use library voices"


def process(slot, key, voice_id, config, force, state):
    base = os.path.join(ROOT, slot)
    text_file = os.path.join(base, "01_voice", "text.txt")
    if not os.path.isfile(text_file):
        return False
    if has_voice(base) and not force:
        stale = ""
        folder = os.path.join(base, "01_voice")
        for name in os.listdir(folder):
            if name.lower().endswith(AUDIO_EXT):
                if os.path.getmtime(text_file) > os.path.getmtime(
                        os.path.join(folder, name)) + 30:
                    stale = name
                break
        if stale:
            say("[%s] has a voice, but the text changed after it was made." % slot)
            say("  run with --force to redo it (spends credits)")
        else:
            say("[%s] already has a voice, skipping" % slot)
        return False

    with io.open(text_file, encoding="utf-8") as handle:
        text = handle.read().strip()
    if not text:
        say("[%s] text.txt e gol" % slot)
        return False

    say("[%s] %d words" % (slot, len(text.split())))
    target = os.path.join(base, "01_voice", "%s.mp3" % slot)
    ok, complaint = speak(key, state["voice_id"], config, text, target)

    if not ok and LIBRARY_BLOCKED in complaint.lower() and not state["switched"]:
        state["switched"] = True
        new_id, new_name = premade_fallback(key)
        if new_id:
            say("  the chosen voice is from the Voice Library and a free plan cannot use it")
            say("  switching to '%s', which works on any account" % new_name)
            state["voice_id"] = new_id
            state["voice_name"] = new_name
            ok, complaint = speak(key, new_id, config, text, target)

    if ok:
        say("  wrote " + os.path.basename(target))
        transcribe(slot)
        return True
    say("  voice generation failed: " + (complaint or "empty response from the server"))
    return False


def main():
    force = "--force" in sys.argv
    dry = "--dry" in sys.argv or "--cost" in sys.argv
    skip_ask = "--yes" in sys.argv or dry
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    target = args[0] if args else "all"

    key = read_key()
    if not key:
        return
    config = voice_config()
    voice_id, voice_name, category = resolve_voice(key, config)
    if not voice_id:
        say("Put voice_id directly in " + VOICE_FILE + " if you know which one it is.")
        return
    say("Voice: %s  (%s, %s)" % (voice_name, voice_id, category))
    if category and category != "premade":
        say("  careful: a Voice Library voice. On a free plan the API refuses it;")
        say("  if it fails, I fall back to a premade one.")
    state = {"voice_id": voice_id, "voice_name": voice_name, "switched": False}
    say("Setari: stability %.2f, similarity %.2f, style %.2f, speed %s"
        % (config.get("stability", 0), config.get("similarity_boost", 0),
           config.get("style", 0), config.get("speed", "implicit")))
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
    cost = sum(chars for _, chars in plan)
    used, limit = balance(key)
    left = (limit - used) if used is not None else None

    if not plan:
        say("Nothing to generate: they all have a voice already, or no text.")
        if left is not None:
            say("Credits left: %s of %s." % ("{:,}".format(left), "{:,}".format(limit)))
        return

    say("To generate: %d projects, %s characters." % (len(plan), "{:,}".format(cost)))
    if left is not None:
        say("Credits left: %s. After this run: %s."
            % ("{:,}".format(left), "{:,}".format(left - cost)))
        if cost > left:
            say()
            say("NOT ENOUGH CREDITS. Short by %s characters."
                % "{:,}".format(cost - left))
            fits, running = [], 0
            for slot, chars in plan:
                if running + chars > left:
                    break
                fits.append(slot)
                running += chars
            if fits:
                say("%d of them fit: %s" % (len(fits), ", ".join(fits[:6])
                    + (" ..." if len(fits) > 6 else "")))
                say("Run them one at a time, or change the key in _library.")
            else:
                say("Nu incape nici macar primul. Schimba cheia sau scurteaza textul.")
            return
    else:
        say("Could not read the account balance - carrying on anyway.")

    for slot, chars in plan:
        say("  %-40s %5s chars" % (slot[:40], "{:,}".format(chars)))
    say()

    if dry:
        say("--dry: nothing generated. Drop --dry to start.")
        return

    if not skip_ask:
        # credits do not come back, so ask once before spending them
        try:
            answer = raw_input("Generate? (y = yes, anything else = no): ")
        except NameError:
            answer = input("Generate? (y = yes, anything else = no): ")
        except EOFError:
            answer = "d"
        if answer.strip().lower() not in ("d", "da", "y", "yes"):
            say("Stopped. Nothing was spent.")
            return
    say()

    done = 0
    for slot, _chars in plan:
        if process(slot, key, voice_id, config, force, state):
            done += 1
    say()
    say("Generated %d voices with %s." % (done, state["voice_name"]))
    used, limit = balance(key)
    if used is not None:
        say("Credite: %s folosite din %s, raman %s."
            % ("{:,}".format(used), "{:,}".format(limit),
               "{:,}".format(limit - used)))
    if state["switched"]:
        say("The voice was switched along the way. Put it in voice.json to keep it:")
        say('  "voice_name": "%s",  "voice_id": "%s"'
            % (state["voice_name"], state["voice_id"]))


if __name__ == "__main__":
    main()
