# Humanizer

Text written by a model sounds like a model. Not because it is wrong —
because it has habits, and the habits are audible the moment the text is
**spoken** rather than read.

This prompt fixes exactly that, on **whole scripts**: the hook, the voice-over
and the caption together, in the same format the factory imports. Paste one
script or thirty; you get them back in the same shape, ready for
`10 - Import scripts`.

---

## The nine tells, and why they are audible

| the tell | how it sounds | what you hear in the voice |
|---|---|---|
| **Rule of three** | "fast, simple and affordable" | ad rhythm; the third word adds nothing |
| **Negative parallelism** | "it's not X, it's Y" | once is fine, three times is a tic |
| **Inflated symbolism** | "stands as a testament to", "represents a shift" | nobody talks like this at a table |
| **Model vocabulary** | "crucial", "essential", "revolutionary", "elevate" | words you would never say out loud |
| **Vague attribution** | "experts say", "studies show" | which ones? if you cannot name it, cut it |
| **-ing analyses** | "highlighting the fact that", "underscoring the importance" | filler wearing the clothes of analysis |
| **Em dashes everywhere** | "this — and it matters — changes" | in speech it becomes a pause that breaks the line |
| **Passive voice** | "was prepared by our team" | moves the actor to the back; the ear hunts for them |
| **Ceremonial ending** | "in conclusion, it is clear that" | the clip already ended, you are still talking |

---

## THE PROMPT

```
Rewrite the scripts below so they sound like a person speaking, not like a
document being read. Each one is a short vertical video: the voice-over is
spoken aloud over an edit, the hook is big text on screen for the first two
seconds, and the caption goes under the post.

KEEP THE FORMAT EXACTLY. Every script must come back as:

Script N - Title
Hook (on-screen text): ...
Voiceover: ...
Caption: ...

Same numbers, same order, one blank line between scripts. Never write the
words "Hook", "Voiceover" or "Caption" inside the text itself, and never start
a sentence with "Script" followed by a number - the import reads those as
labels.

THE HOOK
  - 10 words or fewer
  - a number or a question, so the eye has something to catch on
  - it must be the SAME words the voice-over starts with. The viewer reads it
    and hears it in the same second; if they differ, the opening feels wrong

THE VOICE-OVER
  - 40 to 60 words, which is roughly 15 to 20 seconds spoken
  - the first sentence repeats the hook, word for word
  - one idea per video; anything that belongs to a second idea goes
  - end on something to do: follow, save, comment, book, visit

THE CAPTION
  - one line, under 12 words
  - adds something the voice-over did not say, or says it shorter
  - no hashtags, the factory adds those

CUT, WHEREVER THEY APPEAR:
  - strings of three adjectives when one carries the meaning
  - "it's not X, it's Y" - keep at most one per script, and only if it turns
    something
  - "crucial", "essential", "vital", "revolutionary", "powerful", "elevate",
    "invaluable", "innovative", "cutting-edge", "game-changer", "unlock"
  - "experts say", "studies show", "it is known that" - name the source or cut
  - "highlighting", "underscoring", "demonstrating" tacked onto a sentence
  - em dashes used as parentheses; use a full stop and make two sentences
  - "in conclusion", "therefore", "thus", "finally"
  - any sentence that would sit equally well in any other video
  - any number or claim that is not in the original - do not invent facts

CHANGE:
  - passive into active: whoever does the thing goes at the front
  - abstract into concrete: not "improve your space", but "clear the counter"
  - long sentences into two short ones, if the second stands on its own
  - pompous verbs into plain ones: "utilise" -> "use", "implement" -> "put in",
    "facilitate" -> "help"
  - numbers the voice will read: keep them as digits in the hook, and spell
    small ones out in the voice-over if they read more naturally that way

KEEP:
  - the meaning of every script, exactly
  - the business details: names, places, prices, offers
  - words specific to the field. A precise word is not pompous; do not swap
    "balayage" for "hair colour" if the audience knows it

THE FINAL TEST, applied to every sentence:
  Would you say this to a friend, standing up, without planning it first?
  If not - rewrite it until you would.

Give me only the rewritten scripts, in the format above. No explanation, no
list of what changed.

THE SCRIPTS:
[paste here]
```

---

## Before and after

**Before** — written by a model with no instructions:

> Script 1 - Morning Routine Tips
> Hook (on-screen text): Elevate Your Mornings With These Essential Tips
> Voiceover: In today's fast-paced world, it is crucial to understand that a
> productive morning is not merely a luxury, but a fundamental necessity.
> Experts say that small habits can be a game-changer, highlighting the
> importance of intentional living.
> Caption: Unlock your full potential every single morning!

A hook that the voice never says, a voice-over with nothing to put on screen,
and a caption that could sit under any video on the internet.

**After:**

> Script 1 - Morning Routine Tips
> Hook (on-screen text): 3 things I do before I touch my phone
> Voiceover: Three things I do before I touch my phone. Open the curtains.
> Drink a glass of water. Write down the one job that matters today. It takes
> four minutes, and the rest of the morning stops running me. Try it tomorrow
> and tell me how it went.
> Caption: Four minutes before the phone.

Same topic, same length. A hook the voice repeats, three things you can show,
and a line to act on.

---

## When NOT to use it

On text you wrote yourself. The humanizer smooths, and your own writing
already has what it needs: your mistakes of rhythm, which are in fact your
voice.

Use it on what the model wrote. Not on what you wrote.
