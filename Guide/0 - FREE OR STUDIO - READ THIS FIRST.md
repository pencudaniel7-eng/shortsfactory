# Free Resolve or Resolve Studio — how you use each

Both work. They differ in how much happens without you.

Read the two pages below, find yours, and follow it. Five minutes.

---

## Which one am I?

Open Resolve and look at the very bottom-left of the window, or at
**DaVinci Resolve → About DaVinci Resolve**.

| it says | you are on |
|---|---|
| `DaVinci Resolve Studio 21.x` | **Studio** — route A |
| `DaVinci Resolve 21.x` | **free** — route B |

Or just press **`6 - Doctor.bat`** with Resolve open. It prints the answer:

```
  Resolve   : connected
  version   : DaVinci Resolve Studio 21.1.0.14
```

If it says `NOT RESPONDING` and you have checked that Resolve is open, you are
almost certainly on the free edition. Go to route B.

---

# ROUTE A — Resolve Studio

**The whole edit builds itself. You press one button.**

### Once, at the start

```
0 - SETUP.bat          installs Python, ffmpeg, the packages
```

Then in Resolve, one setting:

> **Preferences → SYSTEM tab** (not User) **→ General**
> **External scripting using = Local**
>
> Restart Resolve afterwards.

Then press **`6 - Doctor.bat`**. Green? You are done setting up, forever.

### Every clip after that

| press | what happens |
|---|---|
| `2 - New project` | a folder for this clip |
| *write 40-50 words* | into `01_voice\text.txt` |
| `14` or `11` | the voice, and the subtitles with it |
| **`5 - BUILD in Resolve`** | **the whole edit appears** |

Open Resolve → **File → Project Manager** → your new project is there, with:

- b-roll cut to the rhythm of the voice, on V1
- word-by-word captions on their own tracks
- the hook card over the first two seconds
- the colour grade and the tint
- voice, music and effects on separate audio tracks
- a render job already queued

Nothing is locked. Change whatever you want by hand.

**Thirty seconds, start to finish.**

---

# ROUTE B — free Resolve

**The factory writes the edit to a file. You import it.**

### Why it is different

From Resolve 19.1, Blackmagic restricted *external scripting* to Studio.
Button 5 drives Resolve from another program, so on the free edition it cannot
work — and no setting changes that.

Importing a timeline file does not use scripting at all. That is route B.

### Once, at the start

```
0 - SETUP.bat          installs Python, ffmpeg, the packages
```

That is it. You do not need the scripting setting, and the Doctor saying
`Resolve : NOT RESPONDING` is expected here — ignore it.

### Every clip after that

| press | what happens |
|---|---|
| `2 - New project` | a folder for this clip |
| *write 40-50 words* | into `01_voice\text.txt` |
| `14` or `11` | the voice, and the subtitles with it |
| `4 - Check and plan the shots` | works out the timings |
| **`21 - Export timeline file`** | **writes `_out\timeline.fcpxml`** |

Then in Resolve:

1. **File → Import → Timeline…**
2. Pick `<your project>\_out\timeline.fcpxml`
3. If it asks where the clips are, point it at the `Clips` folder
4. **File → Import → Subtitle…** and pick the `.srt` from `04_srt`

### What you get, and what you add

| | |
|---|---|
| b-roll cut to the voice | **done for you** |
| voice and music, separate tracks | **done for you** |
| subtitles | one extra import |
| colour grade | you add it — or drop a LUT on an adjustment layer |
| the hook card | you add it — a Text+ title over the first two seconds |

**One quirk, on older Resolve:** the cut sometimes lands on **V2** with an
empty **V1** underneath — the connected audio pushing the video up a track.
Resolve 21 puts it straight on V1. Either way everything is at the right time.
If you get the empty V1, delete it or keep it for your own titles.

### How long it actually takes

The hour is in finding b-roll and cutting it to the voice. **You skip that on
either route.** Route B adds about five minutes of clicking per clip.

---

## Should I buy Studio?

Only you can answer that, and this product is not the reason to.

If you edit for money and use Resolve daily, Studio pays for itself on its own
features — better noise reduction, more effects, faster renders. Then route A
is a bonus.

If you edit occasionally, route B is genuinely fine. Five minutes a clip is
still an hour saved.

**Do not buy Studio just to use this faster.** That is a bad trade.

---

## Quick reference

| | free | Studio |
|---|---|---|
| setup button | `0` | `0` |
| scripting setting needed | no | yes |
| Doctor says connected | no, and that is fine | yes |
| the build button | **`22`** then import | **`5`** |
| your work per clip after | ~5 min | none |

Everything else in this guide — the voice, the subtitles, the screen
recordings, the AI stills — works exactly the same on both.
