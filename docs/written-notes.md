# Rough Cut with AI: From Raw Clips to an Editable Timeline

*Written notes for the video [Edit Talking-Head Videos with AI, Fast](https://youtu.be/KcRWFI0vNZU) by KelvinNextStop.*

**Get the skill:** [github.com/1kunqian1/rough-cut-with-ai](https://github.com/1kunqian1/rough-cut-with-ai)

| What | Where |
|---|---|
| These notes | Everything from the video, plus the details that didn't fit: the cut rules, the speed rule, the checks, and what went wrong along the way |
| The skill I use | `skills/rough-cut-to-fcp-timeline/` in the repo. Give it to Claude Code (or any agent that supports Agent Skills) and it turns a folder of raw clips into a Final Cut Pro timeline |
| Setup, step by step | The repo's `README.md` |

---

## 1. The problem: the back-and-forth loop

There are tons of AI tools that can rough cut your talking-head videos now. But with most of them, getting to a finished video still takes forever:

1. The AI gives you a video.
2. You watch it. Something's off, so you tell the AI.
3. It works on it for a while. You watch the whole thing again.
4. You find something else. Round and round you go.

The AI *will* make mistakes, so a human check is never going away. You're going to watch the whole thing start to finish anyway. The question is what happens when you spot a mistake.

---

## 2. The big idea: ask for a timeline, not a video

**Don't let the AI hand you a finished, rendered video. Have it make a project file you can actually edit**, then open it in your editing app.

I use Final Cut Pro. My AI builds a Final Cut Pro timeline (an `.fcpxml` file) and even imports it into Final Cut Pro for me. Then I just hit play and check it right there.

Why that's faster: most of the AI's mistakes are small.

- It cuts a little too much.
- Or not enough.
- Or it grabs the wrong clip.

On a timeline, each of those is a two-second fix:

| Mistake | Fix in the timeline |
|---|---|
| Cut too much / too little | Drag the edge of the clip |
| Wrong take | Swap the clip for another one from the same folder |
| A sentence feels rushed | Change that one clip's speed |

Every clip on the timeline is your original footage, so nothing is lost and nothing is re-encoded. **The AI does 90% of the work. You do the last 10% while you're checking anyway.** No more rounds.

> If you don't use Final Cut Pro, the idea still works: ask your AI tool for a project or timeline file your editor can open. The skill in this pack only writes Final Cut Pro files, and it's only tested with Final Cut Pro on a Mac.

But ideally the AI gets it almost 100% right the first time: watch once, change nothing. That's what the next two tips are for.

---

## 3. Tip 1: Make the last take your best

This happens before the AI touches anything, while you record.

**Treat each paragraph as one unit.** Mess up as much as you want, repeat it as many times as you need. Just make sure **your last take is the one you want to keep**.

That does two things:

1. **Every paragraph has at least one usable take.** If there isn't a single clean take in your raw footage, the AI can't find one.
2. **Your rule for the AI becomes dead simple:** keep the last complete take of every paragraph.

Don't make the AI choose between your takes. It might pick one with the wrong expression or the wrong tone. Make that choice yourself, while recording.

**Recording habits that make the AI's job easy**

- Keep paragraphs short (around 10 seconds each on the teleprompter), so one paragraph = one take.
- **Leave a short pause before every retake.** The AI splits your audio at pauses, so a pause is what lets it cut the bad take away.
- It's fine to re-record just the last sentence of a paragraph. The skill keeps the paragraph and swaps in the newer sentence.
- One long recording or one clip per line: doesn't matter. There's always silence between two clips, so the AI treats everything as one stream either way.

---

## 4. Tip 2: Sort before you cut

When the AI gets your raw clips, **its first job isn't cutting, it's sorting.**

The skill transcribes every clip, finds where its words sit in your script, and moves it into a folder per chapter:

```
Raw clips/
├── 01_Hook/
│   ├── 01_Hook_full-paragraph_261403_C0008.MP4
│   ├── 01_Hook_one-line-then-stopped-replaced-by-C0008_261358_C0005_abandon❌.MP4
│   └── 01_Hook_false-starts-replaced-by-C0008_261401_C0007_abandon❌.MP4
├── 02_Video or Timeline/
├── 03_How Do You Get It Right the First Time/
├── _fully_abandon❌/            ← tests, silence, accidental recordings
└── PROJECT-sorting-report.md
```

Every clip you can't use (retakes, long pauses, total fails) gets marked **abandoned**: `_abandon❌` at the end of its name. Nothing is deleted. The clips left unmarked are exactly the ones that go into the video.

Why bother?

- **The cut only uses clips that aren't abandoned**, so the AI can't grab an old take by accident.
- **The AI can still get sorting wrong.** When you need to swap a clip in Final Cut Pro, you can see exactly which raw clips it used, and the chapter folder puts every other take of that paragraph right next to it.
- The file names keep the camera's original name (`C0008`) at the end, so the real recording order is never lost.

---

## 5. What the skill does, step by step

| Step | Who | What happens |
|---|---|---|
| 1. Sort raw clips | AI | Transcribe → match to the script → chapter folders → mark abandoned → report |
| 2. Generate the timeline | AI | Cut plan → content check → speed → `.fcpxml` → checks → import into Final Cut Pro |
| 3. Check and export | You | Play once, fix small things on the timeline, export |

Steps 1 and 2 run in one go, no stopping for confirmation. Problems are listed in a report at the end, along with **which cuts to listen to first**.

### 5.1 The biggest trap: Whisper hides retakes

If you transcribe a whole clip, Whisper (the speech-to-text model) **merges repeated speech**. A clip with three failed takes and one good one can come back as one clean sentence, and the AI happily keeps all four.

So the skill splits every clip at its silences and transcribes **each piece on its own**, with word timestamps. That single transcript is used for sorting *and* for cutting, so nothing is transcribed twice.

### 5.2 Where to cut, and where not to

Goal: **as few hard cuts as possible.** Every cut inside one clip makes the picture jump.

| Between two pieces that are kept | What happens |
|---|---|
| They're in different clips | Always a cut |
| A failed take or repeat sits between them | Cut, the bad take goes |
| Nothing between them, pause longer than 1.5 s | Cut, the long pause goes (you were adjusting) |
| Nothing between them, pause up to 1.5 s | **No cut.** They stay as one piece, pause and all |

The exact cut points come from the loudness of the audio, not the transcript: start 0.12 s before your voice begins, end 0.2 s after it stops, and skip short breaths and clicks.

One sneaky case: you re-record a sentence, but the old version ran straight on from the sentence before it with no pause. The AI looks for this every time and cuts at the quietest point between the two words. Miss it and the viewer hears the sentence twice.

### 5.3 Even speed, one speed per clip

Some paragraphs you say slowly, some fast. The skill evens them out:

1. Measure each clip's speaking rate in **syllables per second of actual speech** (pauses don't count).
2. Speed each clip to a target of **4.6** (the average of three Jeff Su videos: 4.45, 4.55 and 4.84), between 95% and 135%.
3. Multiply every speed by **1.15** for a punchier final pace.

Final speeds land between 109% and 155%, about 185–200 words per minute.

Why syllables, not words per minute? Long words make words per minute look slow when the speech isn't, and counting pauses mixes up "talks slowly" with "pauses a lot". When I compared my recordings with Jeff Su's, my speech was only about 9% slower. The bigger difference was my pauses.

**One speed per whole clip, never per sentence.** I tried giving every phrase and pause its own speed. Every check passed, and it sounded choppy and out of sync. One speed per clip sounds natural, and it never adds a cut.

### 5.4 The checks

| Check | Question | Passes when |
|---|---|---|
| Content | Is every script sentence in the cut, once, in order? | No 3+ words missing or extra, no repeated phrase. Each segment is transcribed separately so a leftover retake can't hide |
| Pace | Is the pace even, and did speed add any cut? | Segments = rows of the cut plan |
| Sync | Do sound and picture sit where the plan says? | A 720p proof video is rendered and measured: sound within 0.05 s, picture within 2 frames, every clip |
| File | Does the timeline file match the plan? | Every clip matches, everything on whole frames, valid against Final Cut Pro's own format definition |
| Import | Did Final Cut Pro read it right? | Same clip count and length, no missing media |

What no check can tell you: how a cut *feels*. That's your one watch-through.

---

## 6. Lessons learned the hard way

| What went wrong | What fixed it |
|---|---|
| Two failed takes stayed in the first version, and the check passed too | Transcribe piece by piece, never whole clips |
| Audio drifted later at every join: 0.6 s late after 20 clips, last word cut off. Total length looked fine | Render in one ffmpeg command with the concat filter, never join separately encoded pieces |
| 18 stray one-frame clips at the end of the Final Cut Pro timeline | Every position, length and in-point on a whole frame |
| Breaths and clicks transcribed as "You" and "Thanks for watching" | Treat short pieces with stock phrases as noise |
| Final Cut Pro's export dialog defaulted to "Audio Only" | Always check the Settings tab before exporting |

---

## 7. Set it up

### What you need

- A Mac with **Final Cut Pro**
- **Claude Code** (or another agent that supports Agent Skills)
- **ffmpeg**: `brew install ffmpeg`
- **Python 3** (comes with the Xcode command line tools). No extra packages
- An **OpenAI API key** for transcription (Whisper)

### Install the skill

```bash
git clone https://github.com/1kunqian1/rough-cut-with-ai.git
cp -R rough-cut-with-ai/skills/rough-cut-to-fcp-timeline ~/.claude/skills/
export OPENAI_API_KEY="sk-..."     # better: add this line to ~/.zshrc
```

`~/.claude/skills/` makes it available in every project; for one project only, use `.claude/skills/` inside that project.

Then check everything is in place. Both are free and send nothing anywhere:

```bash
python3 ~/.claude/skills/rough-cut-to-fcp-timeline/scripts/check_setup.py    # should end with READY
python3 ~/.claude/skills/rough-cut-to-fcp-timeline/scripts/selftest.py       # should end with SELFTEST PASSED
```

### Use it

Record your video (last take = best take, pause before every retake), copy the clips to a folder, and tell Claude Code something like:

> Rough cut my clips in `~/Videos/my-video/raw clips` using the script in `~/Videos/my-video/script.md`.

It sorts the clips, builds the timeline, runs the checks, imports it into Final Cut Pro, and tells you which cuts to listen to first. Then you play it once, fix what you see, and export.

The script is plain text with one `##` heading per chapter; the repo's `examples/script.md` is the real script of this video.

### Tweak it

All the numbers are in the skill's `SKILL.md` under **Settings**:

| Setting | Default | Change it if… |
|---|---|---|
| Pause limit | 1.5 s | You want more pauses kept (higher) or a tighter edit (lower) |
| Target rate | 4.6 | You want a calmer or faster base pace. `0` = don't even out the pace |
| Overall speed-up | 1.15 | `1` = no speed-up on top |

### Limits

- English only for the speed step (the syllable counter is English). Other languages: set the target to `0`.
- Whole-number frame rates only (24, 25, 30, 60; not 29.97).
- Tested on 4K, 60 fps, Rec. 709 H.264 clips, on videos up to about 4 minutes. Longer videos should work the same way but haven't been tested yet.

---

*Questions? Leave a comment on the video. Happy editing!* — KelvinNextStop
