# Your first clip, in fifteen minutes

No theory. Make one, look at it, read the manual afterwards.

---

## 1 · A new project — 10 seconds

Press **`2 - New project.bat`** and give it a short name:

```
first-clip
```

You get a folder `01_first-clip` with everything in place inside it.

---

## 2 · Write the text — 3 minutes

Open `01_first-clip\01_voice\text.txt` and write what you want said.
**Forty to fifty words** — that lands around fifteen seconds.

Out of ideas? Take the prompt from `Prompts\PROMPT MASTER.md` and put it into
any language model. It is written for exactly this.

The one rule that matters on a first clip: **the first five words are
everything**. Not "let's talk about" — the thing itself, straight away.

---

## 3 · The voice — 2 minutes

**Free:** press **`14 - Generate voice LOCALLY.bat`**, then Enter.

**ElevenLabs:** put your key in `_library\elevenlabs_key.txt`, then press
**`11 - Generate voice with ElevenLabs.bat`**. It shows the cost and asks
before spending anything. Press **`20`** first if you want to pick a voice by
ear rather than by name.

**Your own voice:** record yourself, put the mp3 or wav into
`01_first-clip\01_voice\`, then press **`3 - Transcribe the voice.bat`**.

Whichever you use, you end up with a voice file and three subtitle files in
`04_srt`.

---

## 4 · B-roll — 5 minutes, once

The factory needs something to cut with.

**You already have 73 screen b-roll clips** in `Clips\screen_recordings` —
orders coming in, bookings, checklists, stats, chats, search results, drawn
for all kinds of business. A first build works with nothing else.

For real footage, press **`9 - Download clips by keyword.bat`**. Type one to
five words about what your videos show — `coffee shop, barista, latte` — and
say how many clips you want per word. It needs a free key from
[pexels.com/api](https://www.pexels.com/api/), put into
`_library\pexels_key.txt`. Every project draws from that pool.

Sound: **`7`** for music, **`8`** for effects. Also once.

*No Pexels key yet? Drop AI-generated stills or your own photos into
`05_images` and press **`21`** — they become moving b-roll.*

---

## 5 · Build — 30 seconds

**Open DaVinci Resolve.** Actually open, not just installed.

Press **`5 - BUILD in Resolve.bat`**, type the project number (`1`), Enter.

It reads what you say, picks clips that match each line, cuts on the rhythm,
puts the captions on two tracks, the hook card, the grade, the music under the
voice, effects on the cuts. Twenty to forty seconds.

When it finishes: **Resolve > File > Project Manager**. The new project is
there.

---

## 6 · What to do with it

Open it. Look at it. Change whatever you do not like by hand — it is an
ordinary Resolve project, nothing is locked.

To render: **Deliver**, the job is already queued, press Start Render. It
comes out in `_render`.

---

## What to expect

The first clip will not be perfect. It cannot be — the factory knows nothing
about what you do yet. Worth adjusting, in the order that matters:

| what you see | where to fix it |
|---|---|
| clips unrelated to what you say | `_library\footage_vocab.json` |
| too many screens, or too few | `project.json` → `edit.screen_ratio` |
| captions too long | button **12**, two words |
| dead pauses in the voice | button **13** |
| the edit runs past the voice | normal at first, it trims itself |

Full manual: `Guide\3 - MANUAL.md`.

---

## One habit that changes everything

After every clip you post, look at where retention drops. It is almost always
in the same two places: second 2 (a weak hook) or second 7 (a line that goes
nowhere).

The factory gives you the speed to make ten clips a day. Speed without
feedback is only faster noise.
