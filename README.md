# Rough Cut with AI

**Raw talking-head clips in, an editable Final Cut Pro timeline out.** An AI agent sorts your takes, keeps the last good one of every line, cuts out the dead air, evens out your pace, checks its own work, and imports the timeline into Final Cut Pro. You watch it once, fix anything small right on the timeline, and export.

Agent Skill (`SKILL.md` format) for Claude Code and other agents that support Agent Skills · macOS + Final Cut Pro · MIT license

📺 The video this comes from: [Edit Talking-Head Videos with AI, Fast](https://youtu.be/KcRWFI0vNZU) by KelvinNextStop
📄 The written notes for the video: [`docs/written-notes.md`](docs/written-notes.md) ([PDF](docs/written-notes.pdf))

---

## Why a timeline, not a video

Most AI editing tools hand you a finished video. You watch it, spot a mistake, tell the AI, wait, and watch the whole thing again. Round and round.

Most of those mistakes are small: a cut a bit too tight, a pause left in, the wrong take. On a timeline each one is a two-second fix you make yourself while you're watching anyway. **The AI does 90% of the work; you do the last 10% during the one watch-through you'd do anyway.**

## How it works

```
 Your raw clips + script          The agent does                                    You finish
┌─────────────────────┐   ┌───────────────────────────────────────────────┐   ┌──────────────────────┐
│ C0001.MP4 ...       │   │ 1. Sort: chapter folders, retakes marked       │   │ play the timeline    │
│ C0072.MP4           │ → │ 2. Cut: last take of every line, long pauses   │ → │ once, fix anything   │
│ script.md           │   │    out, one speed per clip, 5 checks,          │   │ small, export        │
└─────────────────────┘   │    import into Final Cut Pro                   │   └──────────────────────┘
                          └───────────────────────────────────────────────┘
```

| Step | Who | What happens | You get |
|---|---|---|---|
| 1. Sort | Agent | Transcribes every clip piece by piece, finds each clip's place in your script, moves it into a chapter folder, marks every earlier take `_abandon❌`. Nothing is deleted | Chapter folders + a sorting report |
| 2. Timeline | Agent | Builds the cut plan, checks every script line is in once, sets one speed per clip, writes the `.fcpxml`, checks sound and picture sync, imports it | A project in Final Cut Pro + a report of which cuts to listen to first |
| 3. Check & export | You | Play once. Drag clip edges, swap takes, change a speed. Export | The finished video |

What a real run looked like (the video above): **72 raw clips → 27 kept, 44 retakes marked, 1 test clip set aside**, every script line covered, in one go.

---

## Quick start

### 1. Requirements

| What | How |
|---|---|
| A Mac with **Final Cut Pro** | Mac App Store |
| **Claude Code** (or another agent with Agent Skills support) | [claude.com/claude-code](https://claude.com/claude-code) |
| **ffmpeg** | `brew install ffmpeg` |
| **Python 3.8+** | Comes with the Xcode command line tools. No packages to install |
| An **OpenAI API key** | Used for Whisper transcription (`whisper-1`) with word timestamps |

### 2. Install the skill

```bash
git clone https://github.com/1kunqian1/rough-cut-with-ai.git
cp -R rough-cut-with-ai/skills/rough-cut-to-fcp-timeline ~/.claude/skills/
```

`~/.claude/skills/` makes it available in every project. For one project only, copy it into that project's `.claude/skills/` instead.

### 3. Set your API key

Add this to `~/.zshrc` (or set it in the terminal you start your agent from):

```bash
export OPENAI_API_KEY="sk-..."
```

### 4. Check your setup (free, no API call)

```bash
python3 ~/.claude/skills/rough-cut-to-fcp-timeline/scripts/check_setup.py
python3 ~/.claude/skills/rough-cut-to-fcp-timeline/scripts/selftest.py
```

`check_setup.py` should end with `READY`. `selftest.py` makes two tiny test clips and runs the whole cut → timeline → checks chain on them; it should end with `SELFTEST PASSED`. Add `--keep` to keep the test timeline and import it into Final Cut Pro.

### 5. Record

The skill relies on one recording habit. Get this right and the AI gets the cut right:

- **Your last take is your best take.** Repeat a paragraph as often as you like; the last complete one is what gets kept. Don't stop on a take you don't want.
- **Pause for a second before every retake.** Pauses are where the AI can cut.
- Keep paragraphs short (around 10 seconds). Re-recording just the last sentence of a paragraph is fine.
- One long recording or one clip per line: both work.

### 6. Ask your agent

Put the clips in one folder and tell it where they and the script are:

> Rough cut my clips in `~/Videos/my-video/raw clips`. The script is `~/Videos/my-video/script.md`.

The script is plain text with one `##` heading per chapter. See [`examples/script.md`](examples/script.md).

The agent runs straight through, imports the timeline into Final Cut Pro, and reports back with the checks and **which cuts to listen to first**.

### 7. Check and export

In Final Cut Pro: play the project. Every clip is already at its final speed. Fix what you see:

| You notice | Do this |
|---|---|
| A cut is a bit too tight or loose | Drag the clip's edge |
| The wrong take was used | Swap in another clip from the same chapter folder (the abandoned takes are right there) |
| A sentence feels rushed | Change that clip's speed in the retime bar |
| A whole stretch is wrong | Tell the agent; it fixes the plan and makes a new version |

Then File → Share → Export File (check that Format is **Video and Audio**).

---

## What's in this repo

```
rough-cut-with-ai/
├── README.md                          ← you are here
├── docs/
│   ├── written-notes.md               ← the notes for the video (the why, the rules, lessons learned)
│   └── written-notes.pdf
├── examples/
│   ├── script.md                      ← the real script of the video: the input format
│   ├── sorting-report.md              ← the real sorting report: 72 clips → 27 kept
│   └── keep.json                      ← what the agent's "which pieces to keep" file looks like
└── skills/rough-cut-to-fcp-timeline/  ← copy this folder into your skills folder
    ├── SKILL.md                       ← the instructions the agent follows
    ├── references/                    ← details the agent reads when needed
    │   ├── sorting.md                 ← step 1
    │   ├── cut-rules.md               ← where to cut and where not to
    │   ├── speed.md                   ← the speed standard and how to tune it
    │   ├── checks.md                  ← what is verified, pitfalls already solved
    │   └── final-cut-pro.md           ← import, export, optional layouts
    ├── scripts/                       ← Python, standard library only
    └── evals/evals.json               ← test prompts for the skill
```

### The scripts

| Script | Step | What it does |
|---|---|---|
| `check_setup.py` | — | Checks macOS, Python, ffmpeg, the API key and Final Cut Pro |
| `selftest.py` | — | Offline test of the whole chain on generated clips |
| `transcribe_pieces.py` | 1 | Splits every clip at its silences and transcribes each piece with word timestamps (once, for sorting and cutting) |
| `cut_plan.py` | 2.1 | Turns the kept pieces into exact cut points; writes the plan and a cut list with a reason for every cut |
| `render_plan_audio.py` | 2.2 | Renders the sound of the plan (no picture) |
| `check_content.py` | 2.2 | Is every script sentence in the cut, once, in order? |
| `pace_measure.py` | 2.3 | Measures the speaking rate of every segment |
| `clip_speed_plan.py` | 2.3 | One speed per clip |
| `make_fcpxml.py` | 2.4 | Writes the Final Cut Pro timeline |
| `check_fcpxml.py` | 2.5 | Reads the timeline back and compares it with the plan; validates it against Final Cut Pro's DTD |
| `proof.py` | 2.5 | Renders a small proof video and measures sound and picture sync of every clip |
| `compare_timeline.py` | 3 | Optional: did you change the timeline in Final Cut Pro? Keeps a copy if so |
| `render_final.py` | 3 | Optional: export with ffmpeg instead of Final Cut Pro's Share menu |

---

## Settings

The defaults are in `SKILL.md` under **Settings**. Tell your agent if you want something different, e.g. *"use a pause limit of 1 second"* or *"no extra speed-up"*.

| Setting | Default | What it does |
|---|---|---|
| Pause limit | 1.5 s | Pauses up to this long between two kept lines stay in (no cut). Longer pauses are cut out |
| Target rate | 4.6 | Every clip is sped up or slowed down (95%–135%) to 4.6 syllables per second of actual speech. `0` = skip |
| Overall speed-up | 1.15 | Multiplies every clip's speed. `1` = none |

Why these numbers: [`references/speed.md`](skills/rough-cut-to-fcp-timeline/references/speed.md).

---

## What it checks

| Check | Passes when |
|---|---|
| Content | Every script sentence is in the cut once, in order, with no leftover retake |
| Pace | Pace is even, and the speed change added no cut |
| Sync | In a rendered proof, every clip's sound is within 0.05 s and its picture within 2 frames of the plan |
| File | The timeline file matches the plan clip for clip, on whole frames, and is valid for Final Cut Pro |
| Import | Final Cut Pro shows the same clip count and length, with no missing media |

What no check can tell you is how a cut *feels*. That's what your one watch-through is for.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `check_setup.py` says `OPENAI_API_KEY` is missing | Set it in the shell that starts your agent, then restart the agent |
| `transcription failed for piece ...` | Check the API key and your OpenAI credit. Re-run: finished clips are skipped |
| Red clips (missing media) in Final Cut Pro | A raw clip was moved or renamed after the timeline was made. Put it back, or ask the agent for a new version |
| `CONTENT FAIL` | A line is missing or a retake was left in. The agent fixes its plan and re-runs; if a line was never recorded, it tells you |
| A sentence is heard twice | The special case of a re-recorded sentence with no pause before the old one. Tell the agent which sentence; see [`references/cut-rules.md`](skills/rough-cut-to-fcp-timeline/references/cut-rules.md) |
| A clip sounds rushed | Tech words (API, 2026) are counted with too few syllables. Lower that clip's speed in Final Cut Pro, or ask for a calmer setting |
| `only whole-number frame rates are supported` | Record at 24, 25, 30 or 60 fps (not 29.97 / 59.94) |
| The export is a WAV with no picture | Final Cut Pro's export Format was "Audio Only". Set it to Video and Audio |

## Limits

- **macOS and Final Cut Pro only.** The idea (ask for a timeline, not a video) works with any editor, but this skill only writes Final Cut Pro files.
- **Speed evening is English-only** (the syllable counter is English). For other languages the agent skips that step and only applies the overall speed-up.
- **Whole-number frame rates only.** Tested on 4K, 60 fps, Rec. 709 H.264 clips, on videos up to about 4 minutes. Longer videos should work the same way but haven't been tested yet.
- Transcription goes through the OpenAI API, so your clips' audio is sent to OpenAI.

## License

[MIT](LICENSE) © 2026 KelvinNextStop
