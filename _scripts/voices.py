#!/usr/bin/env python
"""
voices.py - browse ElevenLabs voices, hear them, pick one.

    python voices.py                    list every voice on your account
    python voices.py --search female    only voices matching a word
    python voices.py --try Rachel       generate a sample of one voice
    python voices.py --try-all          a sample of every premade voice
    python voices.py --use Rachel       make it the default for new builds
    python voices.py --models           which models exist, and what they cost

Picking a voice by reading its name is guessing. "Rachel" and "Sarah" tell you
nothing about which one carries a sentence about your weekend special. So this
generates the same line in every voice, into one folder, and you listen.

Samples land in `_library\\tts\\_samples`. They cost credits - one short line
each - so `--try-all` tells you the total and asks first.

Whatever you choose is written into `_library\\voice.json` and every build
after that uses it.
"""

import io
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import net
import paths

ROOT = paths.ROOT
LIBRARY = os.path.join(ROOT, "_library")
KEY_FILE = os.path.join(LIBRARY, "elevenlabs_key.txt")
VOICE_FILE = os.path.join(LIBRARY, "voice.json")
SAMPLES = os.path.join(LIBRARY, "tts", "_samples")

# One line, long enough to hear the rhythm, short enough to be cheap.
SAMPLE_LINE = ("Your API key is sitting in the repository right now. "
               "Deleting the commit does not un-leak it.")

MODELS = [
    ("eleven_flash_v2_5", "Flash 2.5", "half the credits, fastest, slightly flatter"),
    ("eleven_turbo_v2_5", "Turbo 2.5", "half the credits, a middle ground"),
    ("eleven_multilingual_v2", "Multilingual v2", "full credits, the richest"),
    ("eleven_monolingual_v1", "Monolingual v1", "full credits, English only, older"),
]


def say(message=""):
    try:
        print(message)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "cp1252"
        print(str(message).encode(encoding, "replace").decode(encoding, "replace"))
    sys.stdout.flush()


def read_key():
    if not os.path.isfile(KEY_FILE):
        say("No key file. Expected: " + KEY_FILE)
        return None
    with io.open(KEY_FILE, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    say("The key is missing from " + KEY_FILE)
    say("Get one at elevenlabs.io -> profile picture -> API Keys.")
    return None


def config():
    if os.path.isfile(VOICE_FILE):
        try:
            with io.open(VOICE_FILE, encoding="utf-8") as handle:
                return json.load(handle)
        except ValueError:
            pass
    return {}


def save_config(data):
    with io.open(VOICE_FILE, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)


def api(path, key):
    done = net.request(["-sL", "--max-time", "60",
                        "https://api.elevenlabs.io/v1" + path],
                       headers=["xi-api-key: " + key], timeout=90)
    if done.returncode != 0:
        return None
    try:
        return json.loads((done.stdout or b"").decode("utf-8", "ignore"))
    except ValueError:
        return None


def all_voices(key):
    data = api("/voices", key)
    return (data or {}).get("voices") or []


def balance(key):
    data = api("/user/subscription", key)
    if not data:
        return None, None
    used, limit = data.get("character_count"), data.get("character_limit")
    if used is None or limit is None:
        return None, None
    return int(used), int(limit)


def describe(voice):
    labels = voice.get("labels") or {}
    parts = [labels.get(k) for k in
             ("gender", "age", "accent", "description", "use case")]
    return ", ".join(p for p in parts if p)


def show(voices, needle=""):
    """
    Premade first, because on a free plan those are the only ones the API will
    actually speak with. A Voice Library voice looks available in the web app
    and answers 402 through the API, which is a confusing half hour the first
    time it happens.
    """
    if needle:
        low = needle.lower()
        voices = [v for v in voices
                  if low in (v.get("name") or "").lower()
                  or low in describe(v).lower()
                  or low in (v.get("category") or "").lower()]

    order = {"premade": 0, "professional": 1, "cloned": 2, "generated": 3}
    voices.sort(key=lambda v: (order.get(v.get("category"), 9),
                               (v.get("name") or "").lower()))

    if not voices:
        say("No voice matched.")
        return

    say("%-22s %-13s %s" % ("NAME", "CATEGORY", "WHAT IT IS"))
    say("-" * 78)
    for voice in voices:
        category = voice.get("category") or "?"
        mark = "" if category == "premade" else "  (paid plan only via API)"
        say("%-22s %-13s %s%s"
            % ((voice.get("name") or "?")[:22], category,
               describe(voice)[:34], mark))
    say()
    say("%d voices. Hear one:  python voices.py --try NAME" % len(voices))
    say("Hear all premade:     python voices.py --try-all")


def find(voices, name):
    low = (name or "").lower()
    for voice in voices:
        if (voice.get("name") or "").lower() == low:
            return voice
    for voice in voices:
        if low in (voice.get("name") or "").lower():
            return voice
    return None


def speak(key, voice, model, target):
    payload = {
        "text": SAMPLE_LINE,
        "model_id": model,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75,
                           "style": 0.35, "use_speaker_boost": True},
    }
    body = target + ".json"
    with io.open(body, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)

    url = ("https://api.elevenlabs.io/v1/text-to-speech/%s"
           "?output_format=mp3_44100_128" % voice.get("voice_id"))
    done = net.request(["-sL", "-X", "POST", url,
                        "-H", "Content-Type: application/json",
                        "--data-binary", "@" + body,
                        "-o", target],
                       headers=["xi-api-key: " + key], timeout=180)
    try:
        os.remove(body)
    except OSError:
        pass

    if done.returncode != 0 or not os.path.isfile(target):
        return "curl failed"
    if os.path.getsize(target) < 8000:
        # the API answers errors as JSON even when audio was asked for
        try:
            problem = json.loads(io.open(target, encoding="utf-8",
                                         errors="replace").read())
            detail = problem.get("detail") or {}
            message = detail.get("message") or json.dumps(detail)[:120]
        except Exception:
            message = "response too small to be audio"
        os.remove(target)
        return message
    return ""


def slug(text):
    keep = [c if c.isalnum() else "-" for c in (text or "").lower()]
    return "".join(keep).strip("-").replace("--", "-") or "voice"


def try_voices(key, voices, names, model):
    os.makedirs(SAMPLES, exist_ok=True)
    cost = len(SAMPLE_LINE) * len(names)
    used, limit = balance(key)
    if used is not None:
        say("Credits: %s of %s used. This costs about %s characters."
            % ("{:,}".format(used), "{:,}".format(limit), "{:,}".format(cost)))
        if used + cost > limit:
            say("Not enough credits left. Nothing generated.")
            return
    else:
        say("About %s characters." % "{:,}".format(cost))

    if len(names) > 1:
        answer = input("Generate %d samples? (y = yes): " % len(names)).strip().lower()
        if answer not in ("y", "yes", "d", "da"):
            say("Stopped. Nothing was spent.")
            return

    made = 0
    for name in names:
        voice = find(voices, name)
        if not voice:
            say("  %-20s not on your account" % name)
            continue
        target = os.path.join(SAMPLES, "%s-%s.mp3" % (slug(name), model[:12]))
        problem = speak(key, voice, model, target)
        if problem:
            say("  %-20s %s" % (name, problem[:52]))
        else:
            made += 1
            say("  %-20s %s" % (name, os.path.basename(target)))

    say()
    if made:
        say("%d samples in:" % made)
        say("  " + SAMPLES)
        say()
        say("Listen, then lock one in:  python voices.py --use NAME")
        try:
            os.startfile(SAMPLES)
        except Exception:
            pass


def use(voices, name, model):
    voice = find(voices, name)
    if not voice:
        say("'%s' is not on your account. Run without arguments to see the list."
            % name)
        return
    if voice.get("category") != "premade":
        say("Careful: '%s' is a %s voice. On a free plan the API refuses those"
            % (voice.get("name"), voice.get("category")))
        say("with 402 paid_plan_required, even though the web app plays them.")
        say()

    data = config()
    data["voice_name"] = voice.get("name")
    data["voice_id"] = voice.get("voice_id")
    if model:
        data["model_id"] = model
    data.setdefault("stability", 0.5)
    data.setdefault("similarity_boost", 0.75)
    data.setdefault("style", 0.35)
    data.setdefault("use_speaker_boost", True)
    data.setdefault("speed", 1.0)
    save_config(data)

    say("Default voice is now %s (%s)." % (data["voice_name"], data["voice_id"]))
    say("Model: %s" % data.get("model_id", "eleven_flash_v2_5"))
    say("Written to " + VOICE_FILE)
    say()
    say("Every build from now on uses it. Button 11 generates the voice.")


def show_models():
    current = config().get("model_id", "")
    say("%-26s %-18s %s" % ("MODEL ID", "NAME", "WHAT IT COSTS YOU"))
    say("-" * 78)
    for model_id, label, note in MODELS:
        mark = "  <- yours" if model_id == current else ""
        say("%-26s %-18s %s%s" % (model_id, label, note, mark))
    say()
    say("On a free plan every model bills the same per character. The only")
    say("real way to spend less is to write shorter scripts.")
    say()
    say("Change it:  python voices.py --use NAME --model eleven_flash_v2_5")


def main():
    args = sys.argv[1:]

    def value(flag, fallback=None):
        return args[args.index(flag) + 1] if flag in args and len(args) > args.index(flag) + 1 else fallback

    if "--models" in args:
        show_models()
        return

    key = read_key()
    if not key:
        return

    model = value("--model", config().get("model_id") or "eleven_flash_v2_5")
    voices = all_voices(key)
    if not voices:
        say("The account answered with no voices. Is the key correct?")
        return

    if "--try-all" in args:
        premade = [v.get("name") for v in voices if v.get("category") == "premade"]
        try_voices(key, voices, premade, model)
    elif "--try" in args:
        try_voices(key, voices, [value("--try")], model)
    elif "--use" in args:
        use(voices, value("--use"), value("--model"))
    else:
        show(voices, value("--search", ""))


if __name__ == "__main__":
    main()
