# ShortsFactory

**A script goes in. A finished vertical edit comes out of DaVinci Resolve.**

You write 40-50 words. You press two buttons. In Resolve there is a new project
with b-roll cut to the rhythm of the voice, word-by-word captions, a hook card
on the first frame, a colour grade, music ducked under the voice and effects on
the cuts. You open it and render.

It is not a template. Every clip is edited differently, because the edit is
built from what the voice actually says.

Free, MIT, no account, no key required to build the demos.

---

## What you need

| | |
|---|---|
| Windows 10 or 11 | the buttons are `.bat` files |
| DaVinci Resolve 19+ | either edition - see the two routes below |
| Python | `0 - SETUP.bat` installs the right one |
| ffmpeg | `0 - SETUP.bat` installs this too |

## The two routes

**Resolve Studio → button 5.** The whole edit appears in Resolve on its own:
b-roll cut to the voice, captions, hook card, grade, tint, audio on separate
tracks, a render job queued. About thirty seconds, no clicking.

**Free Resolve → button 21.** The factory writes the edit to disk instead and
you import it with `File > Import > Timeline`. You get the cut and the sound -
the part that takes an hour by hand - and you add the grade and the hook card
yourself.

From Resolve 19.1 onwards Blackmagic restricted external scripting to Studio.
Button 5 drives Resolve from another process, so it cannot work on the free
edition. Importing a timeline file does not touch scripting at all, which is
why button 21 works everywhere. Nothing is locked on this side.

## Getting started

1. Clone or download this repository.
2. Press `0 - SETUP.bat` - Python, ffmpeg, the packages. Ten minutes, once.
3. Install DaVinci Resolve if you do not have it.
4. Read `Guide\0 - FREE OR STUDIO - READ THIS FIRST.md` - two pages.
5. Press `6 - Doctor.bat` with Resolve open. It names anything missing.
6. Build a demo: press 5 (Studio) or 21 (free) and type `1`.

Two demo projects ship ready to build - no keys, nothing to download. Then
`Guide\2 - YOUR FIRST CLIP.md` takes you to your own clip.

## What is in here

```
0..22 .bat                 the buttons. This is the interface; no code
_scripts\                  the engine - 27 Python scripts, commented
_library\                  settings, the footage vocabulary, the screen scenes
Clips\screen_recordings\   73 screen b-roll clips, drawn by the factory
Scripts\                   18 ready-written scripts to try
Prompts\                   what you write your own scripts with
Guide\                     the manual
01_demo_malls\             a finished demo project
02_demo_subscriptions\     a second one, different script
```

## What the buttons do

| | |
|---|---|
| `0` | setup - Python, ffmpeg, the packages |
| `1` `2` | list projects, new project |
| `3` | transcribe the voice to SRT |
| `4` | check and plan the shots |
| `5` | **BUILD in Resolve** (Studio) |
| `6` | Doctor - what is installed, what is missing |
| `7` `8` | download music, download sound effects |
| `9` | b-roll on your own words - type `mall`, get malls (1 to 5 words) |
| `10` | import a batch of scripts |
| `11` `14` | generate the voice - ElevenLabs, or locally |
| `12` `13` | shorter caption phrases, cut the pauses out |
| `15` `16` | tidy up and collect renders, tag and clean the clips |
| `17` | draw the screen recordings |
| `18` | add your own footage |
| `19` | choose an ElevenLabs voice |
| `20` | turn stills into moving b-roll - six eased moves |
| `21` | **export the timeline file** - no Studio needed |
| `22` | clear the downloaded clips |

## Keys - all optional

| | |
|---|---|
| **Pexels** | free key, two minutes, for button 9. Without it the factory uses the 73 screen clips and your own footage. |
| **ElevenLabs** | only for button 11. Button 14 makes the voice without an account. |

Nothing in this repository contains a key. Put yours in
`_library\pexels_key.txt` / `_library\elevenlabs_key.txt`; `.gitignore` already
keeps both out of git.

## What stays manual

The grade (on the GRADE track), transitions (the Resolve API cannot add them),
the insert inside a laptop screen, and Render All when you leave
`start_render` off.

## License and what is not mine

MIT - see [LICENSE](LICENSE). Use it, change it, sell what you make with it,
pass it on.

The clips, sounds, music, voice models and fonts the factory downloads or talks
to are **not** mine and do not ship here. See `Guide\THIRD PARTY.txt`.

## Support the project

It is free and it stays free. If it saved you a day of editing:

**[☕ ko-fi.com/danigraphix](https://ko-fi.com/danigraphix)**
