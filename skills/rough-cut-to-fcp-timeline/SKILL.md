---
name: rough-cut-to-fcp-timeline
description: Turns a folder of raw talking-head clips (full of retakes) plus the script into an editable Final Cut Pro timeline (.fcpxml). Sorts the clips into chapter folders and marks the unused ones, keeps the last take of every line, cuts out long pauses, gives every clip one speed, checks content and sync, and imports the timeline into Final Cut Pro. Use when the user wants to rough cut talking-head or voiceover recordings with AI, sort raw clips, remove retakes, speed up a talking-head video evenly, or get a Final Cut Pro timeline instead of a rendered video.
---

# Rough cut to Final Cut Pro timeline

Raw talking-head clips + the script → **one Final Cut Pro timeline** in which every cut point and every clip speed can still be changed by hand. The AI does the sorting, cutting, speed and checks. The user plays the timeline once, fixes anything small directly in Final Cut Pro, and exports.

Do not render a finished video as the deliverable. The deliverable is the `.fcpxml` timeline, so the user can fix small mistakes themselves instead of sending the video back for another round.

```
Step 1  Sort raw clips (AI)            clips → chapter folders, unused clips marked "_abandon❌"
Step 2  Generate the timeline (AI)     cut plan → content check → speed → .fcpxml → checks → import
Step 3  Check and export (user)        play once, adjust in Final Cut Pro, export
```

Run steps 1 and 2 in one go, without stopping for confirmation. Problems go into the final report.

---

## Requirements

| What | Notes |
|---|---|
| macOS + Final Cut Pro | The timeline is FCPXML 1.9. Tested with Final Cut Pro on 3840×2160, 60 fps, Rec. 709 H.264 clips |
| `python3` | Standard library only, no `pip install` |
| `ffmpeg`, `ffprobe` | e.g. `brew install ffmpeg` |
| `curl` | Comes with macOS |
| `xmllint` (optional) | Comes with macOS. Used to validate the timeline against Final Cut Pro's own DTD |
| `OPENAI_API_KEY` | Environment variable. Used for Whisper (`whisper-1`) transcription with word timestamps. **Never print it** |

All scripts are in `scripts/` next to this file. Call them by full path: `SKILL_DIR/scripts/NAME.py`.

**Before the first run, check the setup** (free, changes nothing):

```bash
python3 SKILL_DIR/scripts/check_setup.py
```

If it prints `NOT READY`, tell the user exactly which items are missing and stop. `scripts/selftest.py` runs the whole cut → timeline → checks chain on two generated test clips without any API call; use it when the user wants to try the skill without footage, or when a script fails in a way that looks like a setup problem.

## Inputs

Ask only for what is missing:

1. **The clips folder**: the raw clips straight from the camera or recorder (e.g. `C0001.MP4`, `C0002.MP4`, ...).
2. **The script**: the text the user read. Markdown is best: `##` headings become chapters. No headings = one chapter.
3. **A short project name** (optional): used in file names. Default: the clips folder name.

## Folders

| Name in this skill | What | Default |
|---|---|---|
| `CLIPS_DIR` | The raw clips. Sorting happens **inside** it | Given by the user |
| `WORK` | Temporary work folder: audio, transcripts, plans, proof video | `~/rough-cut-work/PROJECT_NAME` |
| `TIMELINE_DIR` | Where the `.fcpxml` goes | A `timeline/` folder next to `CLIPS_DIR` |

Timeline file name: `PROJECT_NAME-rough-cut_vN.fcpxml`. Start at `v1`; never overwrite, use the next number.

## Settings

| Setting | Value | Passed to |
|---|---|---|
| Pause limit | **1.5 s**. Two kept pieces with a pause up to this long stay in one segment (no cut); a longer pause is cut out | `cut_plan.py`, 3rd argument |
| Target speaking rate | **4.6** syllables per second of actual speech (`0` = no pace step) | `clip_speed_plan.py`, 4th argument |
| Highest pace speed | **1.35** (lowest is always 0.95) | `clip_speed_plan.py`, 5th argument |
| Overall speed-up | **1.15**, on top of the pace speed (`1` = none) | `clip_speed_plan.py`, 6th argument |

If the user wants a different feel, change these numbers. Details: `references/speed.md`.

## What the skill assumes about the recording

- **The last take wins.** The user repeats a paragraph or sentence until it is right, so the *last* complete take of every line is the one to keep. Never compare takes for quality. Never keep an earlier take as a "backup".
- The user leaves a short pause before a retake, so the retake can be cut apart.
- Whether everything is in one long clip or one clip per line makes no difference: the clips are treated as one stream of pieces, and a clip boundary is always a cut.

## Rules that always hold

- **Never change or delete the content of the raw clips.** They are only renamed and moved into folders during sorting. Unused clips are marked, never deleted, unless the user says so.
- **Finish step 1 before step 2.** The timeline points at the clips by path. A clip renamed or moved afterwards shows up red (missing media) in Final Cut Pro.
- **Transcribe once**, piece by piece, at the start of step 1 (`transcribe_pieces.py`), and use the result for both sorting and cutting.
- **Never transcribe a whole clip and trust it for cutting.** Whisper merges repeated speech, so a clip full of failed takes reads like one clean sentence. That is why clips are split at silences and each piece is transcribed on its own.
- **Speed comes after the cut plan is fixed**, and a speed change never adds a cut.
- **Every sub-step has a check.** If it fails, go back to the sub-step that made the mistake, fix it and run on from there. Do not carry on past a failed check and do not ask the user.
- **One timeline file per video**, also for a long video with chapters: chapters in order, script order inside each chapter.

| Situation during a run | What to do |
|---|---|
| A script line was never recorded, a last take looks incomplete, a clip fits no chapter | Don't stop. Finish with what is there and list it in the final report |
| No script, `check_setup.py` says NOT READY, a permission refused | Stop and tell the user |

---

## Step 1: Sort raw clips

Full procedure: `references/sorting.md`. In short:

1. Count the video files in `CLIPS_DIR` (the zero-loss baseline).
2. Read the script and list its chapters (`##` headings).
3. Transcribe every clip piece by piece, **once for the whole pipeline**:

    ```bash
    python3 SKILL_DIR/scripts/transcribe_pieces.py "CLIPS_DIR" "WORK" en
    ```

    Writes `WORK/pieces.json` (every clip, its pieces, their text and word timestamps) and `WORK/audio/`. Re-running continues where it stopped.

4. Match each clip to a chapter **by where its words sit in the script**, not by its file number (the user may record chapters out of order).
5. Create chapter folders inside `CLIPS_DIR` (`01_Hook`, `02_...`), move the clips in, and rename them so the name says what is in them. For each piece of content only the **latest** recording is used; every earlier one gets `_abandon❌` at the end of its name, even if it is complete. Clips with nothing usable (tests, silence) go to `CLIPS_DIR/_fully_abandon❌/`.
6. Write `PROJECT_NAME-sorting-report.md` into `CLIPS_DIR` and check that the clip count equals the baseline.

Go straight on to step 2.

---

## Step 2: Generate the Final Cut Pro timeline

| Sub-step | What | Script | Check right after | Output (in `WORK`) |
|---|---|---|---|---|
| 2.1 | Cut plan: which seconds of which clip are used | AI writes `keep.json`, then `cut_plan.py` | Cut list: every cut has a reason; mid-speech cuts flagged | `plan.json`, `files.txt`, `cutlist.md` |
| 2.2 | **Content check**: is the script in the cut, once, in order? | `render_plan_audio.py`, then `check_content.py` | **CONTENT PASS** | `unsped.wav`, `words.json` |
| 2.3 | Measure the speaking rate, give each segment one speed, × 1.15 | `pace_measure.py`, then `clip_speed_plan.py` | Read the pace summary | `speedplan.json` |
| 2.4 | Write the timeline file | `make_fcpxml.py` | — | `.fcpxml` in `TIMELINE_DIR` |
| 2.5 | **Sync and file check** | `check_fcpxml.py`, `proof.py` | **PASS**, **SOUND PASS**, **PICTURE PASS** | `proof_720p.mp4` (temporary) |
| 2.6 | Import into Final Cut Pro | `open -a "Final Cut Pro" FILE.fcpxml` | Clip count, length, no red clips | Project in Final Cut Pro |

### Commands

```bash
S=SKILL_DIR/scripts
python3 $S/cut_plan.py "WORK" "WORK/keep.json" 1.5
python3 $S/render_plan_audio.py "WORK"
python3 $S/check_content.py "WORK" "WORK/script.txt" en
python3 $S/pace_measure.py "WORK/unsped.wav" "WORK" "WORK/plan.json" "WORK/files.txt"
python3 $S/clip_speed_plan.py "WORK" "WORK/plan.json" "WORK/files.txt" 4.6 1.35 1.15
python3 $S/make_fcpxml.py "WORK" "TIMELINE_DIR/PROJECT_NAME-rough-cut_v1.fcpxml" "PROJECT_NAME-rough-cut_v1"
python3 $S/check_fcpxml.py "WORK" "TIMELINE_DIR/PROJECT_NAME-rough-cut_v1.fcpxml"
python3 $S/proof.py "WORK"
```

- `WORK/script.txt`: the spoken script as plain text (no headings, no notes). Copy it out of the user's script file.
- `check_content.py` also writes `words.json`, which `pace_measure.py` reuses, so the cut is transcribed only once.

### 2.1 Writing `keep.json` (the AI's own judgment)

This is the one part no script does. Compare `pieces.json` with the script and list the kept pieces **in script order**:

```json
[
  {"clip": "/full/current/path/01_Hook/01_Hook_full-paragraph_261403_C0008.MP4", "pieces": [3, 4], "note": "There are tons of AI tools..."},
  {"clip": "/full/current/path/02_Intro/02_Intro_part1_261410_C0013.MP4", "pieces": [0, 1, 2]}
]
```

- `clip` is the clip's **current** path (after sorting). `cut_plan.py` recognises clips by file size, so renaming and moving in step 1 is fine.
- `pieces` are the piece numbers (`i`) from `pieces.json`. For every script line, take the **last** piece that contains it. Drop failed takes, repeats and anything not in the script.
- **The last take wins sentence by sentence.** If a paragraph was recorded in full and one sentence of it was re-recorded later, keep the paragraph without that sentence and take the sentence from the later piece.
- **Special case, check it every time:** a re-recorded sentence whose old version runs straight on from the sentence before it (no 0.22 s pause), so it sits *inside* a piece that must stay. Read the kept piece just before every re-recorded sentence; if its text still contains that sentence, add `"end_window": [t0, t1]` (or `"start_window"`) from the word timestamps. Full explanation: `references/cut-rules.md`.

Cut rules applied by `cut_plan.py` between two kept pieces:

| Between two kept pieces | What happens |
|---|---|
| Different clips | Always a cut |
| A dropped piece lies between them | Cut |
| Pause longer than the pause limit | Cut; the pause goes |
| Pause at or under the pause limit, nothing dropped between | **No cut.** One segment, the pause stays |

The aim is as few hard cuts as possible: every cut inside one clip makes the picture jump.

### 2.2 Content check

`check_content.py` cuts the real sound of the cut into its segments, transcribes each on its own and compares the words with the script.

- **CONTENT FAIL** (exit code 1): 3+ script words in a row missing, 3+ words in a row not in the script, or a 4-word run heard more often than the script has it (a retake left in). Fix `keep.json`, re-run from 2.1.
- **Warnings**: short differences, usually Whisper hearing a word differently ("scale" for "skill"). A real slip of the tongue looks the same, so list them for the user; don't decide for them.

### 2.3 Speed

One speed per segment (the whole segment, never split for speed). Step 1 brings every segment to the target rate (4.6 syllables per second of actual speech, kept between 95% and 135%). Step 2 multiplies every speed by 1.15. Final speeds: 109%–155%. Read the summary: segments that hit the limit are listed, not failed. Details and tuning: `references/speed.md`.

The syllable counter is English-only. For another language pass `0` as the target (every clip 100% before the 1.15).

### 2.5 Checks

| Check | Pass when |
|---|---|
| `check_fcpxml.py` (file says what the plan says) | `PASS`: 0 mismatches, everything on whole frames, valid against Final Cut Pro's DTD |
| `proof.py` (renders a 720p proof from the plan and measures it) | `SOUND PASS` (every segment's sound within 0.05 s) and `PICTURE PASS` (within 2 frames) |

The proof video stays in `WORK`. It is not a deliverable. More on what each check covers: `references/checks.md`.

### 2.6 Import into Final Cut Pro

```bash
open -a "Final Cut Pro" "TIMELINE_DIR/PROJECT_NAME-rough-cut_v1.fcpxml"
```

Then (by hand, or with computer control if the agent has it): pick the library, confirm the color dialog with Continue, open the project, and check the clip count and total length against the plan. To show the speed bars: Edit → Select All, then Modify → Retime → Show Retime Editor. Details and known quirks: `references/final-cut-pro.md`.

If the same project name is imported again, Final Cut Pro keeps both. Use a new version number.

---

## Final report

Give the user, in this order:

1. **Sorting result**: how many clips kept / abandoned / fully abandoned, the chapter folders, anything that fit no chapter.
2. **Speed table**: each segment's measured rate and final speed.
3. **Check results**: content, file, sound, picture.
4. **Open problems**: missing script lines, incomplete last takes, Whisper warnings worth listening to.
5. **Listen to these first**: the flagged cuts from `cutlist.md` (mid-speech cuts, noise left out at an edge), with positions converted to the timeline after the speed change.
6. **One question**: "Do you want me to delete the abandoned clips?" with their count and size. Delete nothing until the user says yes, and first make sure no abandoned clip is in `files.txt`.

End with this tip:

> Every clip is already at its final speed. Just press play. If something's off, fix it right on the timeline (drag a clip's edge, swap a clip, change a speed), then export. Nothing needs to be reset before export.

---

## Step 3: Check and export (user)

The user plays the timeline once, adjusts cut points or speeds in Final Cut Pro, and exports (File → Share → Export File, Format **Video and Audio**). Export options, the optional "AI export" (`render_final.py`) and keeping a copy of the user's edits (`compare_timeline.py`): `references/final-cut-pro.md`.

If a whole stretch is cut wrong, fix `keep.json` and run step 2 again into a new version (`_v2`). Edits made by hand in Final Cut Pro are not carried into the new timeline.

---

## Reference files

| File | Read it when |
|---|---|
| `references/sorting.md` | Doing step 1 |
| `references/cut-rules.md` | Writing `keep.json`, or a cut looks wrong |
| `references/speed.md` | Changing the speed standard, or a segment sounds rushed or slow |
| `references/checks.md` | A check fails, or the user asks what was verified |
| `references/final-cut-pro.md` | Importing, exporting, the optional compound-clip layout |
