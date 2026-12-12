# The extras — voice, AI stills, keyword b-roll, and the file route

A few optional buttons. The factory works without any of them; each one answers
a question the base product leaves open.

---

# 22 · Export a timeline file — the route without Studio

**The problem:** from Resolve 19.1 Blackmagic restricted external scripting to
Studio. Button 5 drives Resolve from another process, so on the free edition it
cannot work at all.

```bash
21 - Export timeline file - no Studio needed.bat
```

Instead of building the edit inside Resolve, this writes it to disk:

```
<project>\_out\timeline.fcpxml
```

You bring it in with **File → Import → Timeline**. Importing a file never
touches the scripting bridge, so this works on any edition of Resolve.

| you type | what happens |
|---|---|
| `5` | one project |
| *(nothing)* | every project that has a shot list |
| `--list` | which projects are ready |

Run button **4** first — it writes the shot list this reads. If the shot list
has no clips named in it yet, this fills them in from whatever you have.

### What comes across, and what does not

| | |
|---|---|
| b-roll, cut to the voice | **yes** — every clip at its own in-point |
| the voice, the music | **yes** — separate tracks, still movable |
| subtitles | separately: **File → Import → Subtitle**, pick the `.srt` from `04_srt` |
| the colour grade | no — apply your own, or a LUT |
| the tint layer | no |
| the hook card | no — Text+ cannot travel in FCPXML |

The hour is in finding b-roll and cutting it to the voice. That you get. The
rest is a few minutes.

### One quirk

The cut lands on **V2**, with an empty **V1** underneath. That is the connected
audio pushing the video up a track — it was measured, not guessed: take the
audio out and the video goes back to V1.

Everything is at the right time either way. Delete V1, or keep it for your own
titles.

### If you have Studio

Use button 5. It does all of the above plus the grade, the tint, the hook card,
the markers and a queued render job, without you importing anything.

---

# 20 · Choose an ElevenLabs voice

**The problem:** picking a voice by reading its name is guessing. "Rachel" and
"Sarah" tell you nothing about which one carries a sentence about your
weekend special.

```bash
19 - Choose an ElevenLabs voice.bat
```

| you type | what happens |
|---|---|
| *(nothing)* | lists every voice on your account, premade first |
| `--search female` | only voices matching a word |
| `--try Sarah` | generates a sample of that one voice |
| `--try-all` | a sample of every premade voice, in one folder |
| `--use Sarah` | makes it the default for every build after |
| `--models` | which models exist and what each one costs |

Samples land in `_library\tts\_samples`, all reading the same line, so you are
comparing voices and not sentences. It shows the credit cost and asks before
spending anything — and refuses outright if your balance would not cover it.

### The trap worth knowing

Voices in your account marked **professional** or **cloned** appear in the
ElevenLabs web app and play fine there. Through the API on a free plan they
return `402 paid_plan_required`. The list marks those, so you find out before
you build ten projects around a voice you cannot use.

### The model

`eleven_flash_v2_5` is the default: half the credits, fastest, very slightly
flatter. On a paid plan `eleven_multilingual_v2` is richer. On a free plan
every model bills the same per character — the only real way to spend less is
to write shorter scripts.

---

# 21 · Turn stills into b-roll

No stock footage for your niche yet? Generate stills with any AI image tool,
take product photos, or screenshot your own work — drop them into the
project's `05_images` folder and press the button.

Every image becomes a short clip in `02_video` that **moves**:

| move | what it does |
|---|---|
| `in` | pushes slowly towards the picture |
| `out` | pulls slowly back |
| `left`, `right` | pans across it |
| `up`, `down` | tilts along it |

By default the moves **rotate from one image to the next**, so a run of stills
never repeats the same move twice in a row, and every move eases in and out
instead of starting and stopping dead.

| type | what happens |
|---|---|
| `5` | every image in project 5 |
| `5 --motion left` | the same move for every image |
| `5 --fit cover` | always fill the frame |
| `5 --seconds 3` | how long each clip lasts |
| `5 --zoom 1.2` | how far it moves |
| `5 --force` | redo clips already made |
| `--shared` | do `_library\images` into the shared pool |
| `--list` | which projects have images |

### How it handles the picture

A **vertical** image fills the whole frame. A **wide or square** one is shown
whole, over a blurred, darkened copy of itself — cropping a wide image to
vertical throws away the sides, and the sides are usually where the subject
is.

The clip is rendered at the project's own frame rate and runs a little longer
than the longest shot the project allows, so the build always has room to cut
it. Press the button again after adding two new images and only those two get
rendered.

### Why it moves at all

A still on a timeline reads as a slide. The same still moving slowly reads as
a shot. Resolve's API cannot keyframe a zoom, so the movement is rendered into
the file before Resolve ever sees it.

### What makes a good still

Bigger than 1080x1920 if you can — the move crops as it goes, and a small
image softens once it is scaled past its own size. One clear subject per image
reads best on a phone.

---

# 9 · B-roll on your own keywords

**One to five words per run.** Each word is its own search, so `gym, running, treadmill`
brings back three different sets of clips. More than five in one go and the
pool fills with things only loosely related to any single video.

```
9 - Download clips by keyword.bat
```

Button 9 downloads from a fixed list of searches, all of them on the developer
and security beat, because that is what the bundled scripts talk about. This
one takes **your** words, so the factory can make a clip about anything.

```
  Words: mall, shopping centre
  How many per word (Enter = 8): 20
```

Forty vertical clips, tagged and measured on the way in, in the same pool
everything else uses. Then press **4** and **5** and the edit pulls from them.

Several words, separated by commas, get searched one by one. One word is fine
too:

```
  Words: gym
  Words: coffee shop, barista, espresso
  Words: car wash
```

**It does not filter.** Button 9 throws away anything off its niche — no
cooking, no yoga, no weddings. Here that would be wrong: if you searched for
"wedding", you want weddings. You get what you asked for.

You need a free key from [pexels.com/api](https://www.pexels.com/api/) in
`_library\pexels_key.txt`. Two minutes, no card.

---

# 23 · Clear the downloaded clips

```
22 - Clear downloaded clips.bat
```

Changing subject? The pool still holds whatever you searched for last, and
those clips are only noise the matcher has to work around.

```
  Enter   = show what would go, delete nothing
  d       = delete, after one confirmation
```

**What goes:** everything downloaded from Pexels.

**What never goes:** the 73 screen b-roll clips, any recording of your own you
put there, every project you have made, and any footage you placed in a
project's `02_video` by hand.

It asks once, and there is no recycle bin — but it costs nothing to be wrong.
Pexels is free and button 9 fills it again in a minute.

---

## Using all three together

They stack, and the order is the sensible one:

1. **20** — pick a voice, once. It applies to everything after.
2. **11** — generate the voice.
3. **21** — turn your stills into b-roll, if the pool is thin.
4. **5** — BUILD. Everything lands on its own track.

The resulting timeline: b-roll on V1, tint on V2, grade, captions,
and the hook card on top. Every one of them separate, every one of them yours
to move.
