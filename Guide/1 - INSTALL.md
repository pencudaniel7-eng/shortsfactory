# Install

Ten minutes, once. Four things, in this order.

---

## 1. DaVinci Resolve

From [blackmagicdesign.com](https://www.blackmagicdesign.com/products/davinciresolve).

**Built and tested against Resolve 19 and Resolve 21.x.** 18 and 20 use the
same scripting calls and should be fine. Below 18, some of the calls the build
depends on do not exist yet.

### Studio or free — both work, differently

**From Resolve 19.1 (November 2024) Blackmagic restricted external scripting to
Resolve Studio.** Button 5 drives Resolve from another process, so on the free
edition it cannot work — `6 - Doctor.bat` will say `NOT RESPONDING` no matter
what you set in Preferences. That is a gate inside Resolve, not a choice here.

So there are two routes:

| you have | you press | you get |
|---|---|---|
| **Resolve Studio** | **5** | the whole edit built for you, in ~30 seconds |
| **Free Resolve** | **22** | a timeline file you import; the cut and the sound |

Button 22 writes the edit to `<project>\_out\timeline.fcpxml` and you bring it
in with **File → Import → Timeline**. Importing a file does not touch the
scripting bridge, which is why it works on any edition.

What you give up on the free route: the colour grade, the tint, and the hook
card. Those are a few minutes of work. The hour — finding b-roll and cutting it
to the voice — you get either way.

Full detail in `Guide\3 - THE EXTRAS.md`.

### Where the scripting setting lives

Once you have Studio, check the setting — it moved, and the guides that say
"Preferences > General" are out of date:

> **Preferences → SYSTEM tab** (not the User tab) **→ General**
> **External scripting using = Local**

**Restart Resolve after changing it.**

`6 - Doctor.bat` prints exactly what you have:

```
  Resolve   : connected
  version   : DaVinci Resolve Studio 21.1.0.14
```

Without that setting, Resolve answers nothing from outside and button 5 will
say it cannot connect. Remember where it lives — it is the first question in
any troubleshooting.

---

## 2. Python

**Press `0 - SETUP.bat` and it installs one for you.** If you would rather do
it yourself: [python.org/downloads](https://www.python.org/downloads/), and
tick **"Add python.exe to PATH"** during setup.

### Which version — it depends on your Resolve

There is no single right answer here, and every guide on the internet that
gives you one is describing a different Resolve than yours. Measured on one
machine, same day, same folder:

| | |
|---|---|
| Resolve 19 or 20 + Python 3.14 | crashes, no message |
| Resolve 21 + Python 3.13 | crashes, access violation |
| Resolve 21 + Python 3.14 | works |

So the received wisdom "use 3.13, never 3.14" is right for Resolve 19 and
exactly wrong for Resolve 21.

**You do not have to work this out.** The factory launches each Python it can
find and asks it to load Resolve's dll for real. The first one that survives
is the one it uses, and it remembers the answer.

If nothing works, `0 - SETUP.bat` tells you which version to add. You never
have to remove the one you have — they install side by side.

---

## 3. ffmpeg

In a terminal:

```bash
winget install Gyan.FFmpeg
```

Close and reopen the terminal afterwards. Check it:

```bash
ffmpeg -version
```

If you do not have winget, download a build from
[gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/), unzip it, and
put the folder containing `ffmpeg.exe` either on your PATH or straight into
`ShortsFactory\_tools\ffmpeg\bin\` — the factory looks there too.

---

## 4. The Python packages

Open a terminal and run:

```bash
pip install pillow faster-whisper
```

| package | what for | required |
|---|---|---|
| `pillow` | drawing the screen recordings (button 17) | yes |
| `faster-whisper` | transcription and subtitles | yes |
| `piper-tts` | free local voice | optional |
| `requests` | downloading clips and sounds | usually already there |

Local voice works without `piper-tts` if you use ElevenLabs (button 11), but
then every clip spends credits.

---

## The two Python worlds

This is the one part of the install that surprises everybody, so it gets a
paragraph.

The factory needs **two** Python environments that do not overlap:

| the world | what it needs | what runs there |
|---|---|---|
| **Resolve** | whichever version loads *your* Resolve's dll | button 5, the build |
| **tools** | any version, but with Pillow and faster-whisper | screens, voice, subtitles |

On many computers those are two separate installs. **You do not have to deal
with this.** The launcher looks once, finds them, and remembers what it found
in `_library\_cai.json`.

If you would rather choose yourself, write the full path to `python.exe` in
`_library\python.txt`. What you write always wins.

---


## The final check

Press **`6 - Doctor.bat`**.

It tells you, one by one: whether it found the right Python, whether it found
ffmpeg, whether Resolve answers, whether the fonts exist, which libraries are
missing. Everything it shows in red has the fix next to it.

When the Doctor is clean, go to `Guide\2 - YOUR FIRST CLIP.md`.

---

## Unusual installs

**Resolve on a drive other than the default.** Handled — the factory finds
`fusionscript.dll` through the desktop shortcut. If it still cannot, write the
full path into `_library\_cai.json`, under the `resolve_lib` key.

**Several Windows accounts.** The factory installs per folder, not per user.
Copy the folder wherever you like; the paths work themselves out.

**The folder on a network share or an external drive.** It works, but the
build gets much slower — Resolve reads every clip several times. Keep it on a
local drive, ideally an SSD.
