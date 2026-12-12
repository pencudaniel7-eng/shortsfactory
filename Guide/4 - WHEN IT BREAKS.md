# When it breaks

**Press `6 - Doctor.bat` first.** It checks everything that can be checked
automatically and tells you what is missing. Nine problems out of ten end
there.

What follows is for the tenth.

---

## "Cannot connect to Resolve"

Three causes, in the order worth checking.

**1. Resolve is not open.** Actually open, with the interface on screen.
Installed is not enough.

**2. Scripting is switched off.**
`Resolve > Preferences > System > General > External scripting using = Local`

**3. The only Python you have is the wrong one for your Resolve.** It
**crashes** while loading `fusionscript.dll`, usually with no message at all,
sometimes with `0xC0000005`. Which version is wrong depends on your Resolve:
3.14 dies on Resolve 19 and 20, 3.13 dies on Resolve 21. Install the other one
**alongside** the one you have, never instead of it — they live side by side
and the factory tries each until one survives.

**4. You are on the free edition of Resolve.** From Resolve 19.1, external
scripting is Studio-only, so button 5 cannot work — no setting changes that.

**Use button 21 instead.** It writes the edit to a file you import with
`File → Import → Timeline`, which works on any edition. You get the cut and the
sound; you add the grade and the hook card yourself. See
`Guide\3 - THE EXTRAS.md`.

If the right version is installed somewhere unusual — a portable copy, a
folder of your own, an install `py --list-paths` does not know about — write
its full path in `_library\python_resolve.txt` and that wins over everything.

---

## A button opens and closes instantly

Run it from a terminal so you can read the error:

```bash
cd "path\to\ShortsFactory"
"6 - Doctor.bat"
```

Most often: Python not found. Write the full path to `python.exe` in
`_library\python.txt`.

---

## "is not recognized as an internal or external command"

Your Windows has `NoDefaultCurrentDirectoryInExePath` set — a security setting
that stops cmd looking in the current folder.

The buttons are written to work with it anyway. If it still shows up, run with
the full path:

```bash
"C:\full\path\ShortsFactory\6 - Doctor.bat"
```

---

## The build works but there are no captions

The caption template is missing. The factory says so in the log, loudly, and
carries on without it.

Import `Assets\Caption Template\ShortsFactory-TEMPLATE.drp` into Resolve
(`Project Manager > right-click > Import`) and leave its name alone.

---

## Captions show boxes instead of letters

The chosen font does not have those characters. **Century Gothic has no ș or
ț** — that one cost two days of blaming the encoding, wrongly.

Change the font in `project.json`, under `captions.font`. **Segoe UI** has the
whole alphabet.

---

## The voice ends before the picture does

The subtitles belong to a previous voice. This used to happen when
transcription failed quietly.

Redo the voice with `--force`, or run button 3 over it. If transcription
really is failing, it now says so out loud — install `faster-whisper`.

---

## V1 is empty, captions over black

No b-roll was found. On a fresh install with no Pexels key, the factory falls
back to the 73 screen b-roll clips — so if V1 is still empty, the screens are
missing too. Check `Clips\screen_recordings` actually has files in it.

Quickest fix with no key at all: drop some images into `05_images` and press
button 20.

---

## The clips have nothing to do with what I say

Three causes, in order:

1. **The pool is too small.** Under a hundred clips there is nothing to choose
   from. Button 9, with a bigger number.
2. **Tags are missing.** Button 16.
3. **The vocabulary does not know your niche.** `_library\footage_vocab.json`.
   Every concept has `say` (what the voice says), `see` (what you want on
   screen) and `avoid` (the other meaning of the same word).

For the third, the rule that matters: **a word in `say` picks the concept**,
so it has to appear almost only when the sentence really is about that
subject. Common words like "route", "id", "number" wreck the matching — their
place is in `see`.

---

## Resolve crashes partway through a batch of builds

Almost always **video memory**. If something else is on the GPU at the same
time — voice generation with torch, a game, another render — Resolve runs out
of VRAM and dies.

Do them one at a time. On a 6 GB card, a long run of builds wants the GPU to
itself.

---

## The build takes minutes instead of seconds

The first run measures every file in the library and remembers the answers.
The second is fast.

If it stays slow: the factory is on a network drive or an external one. Move
it to a local disk.

---

## "Resolve refused to create the project"

Every name tried was free, and Resolve still said no. That means one of three
things:

- a dialog is open in Resolve, waiting for an answer
- Resolve is about to crash — restart it
- video memory is full

---

## None of the above

Open an issue on GitHub with:

1. which button you pressed
2. **all** the text in the black window (select it, Ctrl+C)
3. the output of `6 - Doctor.bat`

With those three it is usually solved on the first reply.
