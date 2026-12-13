# Checks: what is verified, and why only this

Two things must be true at the end:

1. **The content is right.** What should be in the cut is in, and what shouldn't be is out.
2. **The speed is right.** Each segment plays at its own speed with sound and picture together, and the speed change added no cut.

Each check answers one question, and no question is asked twice.

| # | When | Question | How | Pass when |
|---|---|---|---|---|
| A | 2.2, before any speed change | Is every script sentence in the cut, once, in order, with nothing extra? | `check_content.py` cuts the real sound of the cut into its segments, transcribes each on its own, compares with the script | CONTENT PASS: no run of 3+ words missing or extra; no 4-word run heard more often than the script has it |
| B | 2.3 | Is the pace even, and did the speed change add a cut? | The summary of `clip_speed_plan.py` | Pace after step 1 close to the target; number of segments = rows of the cut plan. Segments that hit a speed limit are listed, not failed |
| C | 2.5 | Do sound and picture of every segment sit where the plan says? | `proof.py` renders a 720p proof from `speedplan.json` and measures it | Sound within 0.05 s, picture within 2 frames, for every segment |
| D | 2.5 | Does the timeline file say what the plan says? | `check_fcpxml.py` reads the file back | 0 mismatches, everything on whole frames, valid against Final Cut Pro's DTD |
| E | 2.6 | Did Final Cut Pro read the file as written? | Look at the imported project | Same clip count and total length as the plan, no red missing-media clips |

Content is covered by A. Speed by B and C. D and E only make sure that what was verified is what arrives in Final Cut Pro.

**Why segments are transcribed one by one in check A:** Whisper merges repeated speech when it hears two takes in one file, so a whole-file transcript would hide a retake that wasn't cut out.

**Why check C looks at picture as well as sound:** matching total lengths don't prove sync. Audio and video can have the same length while the audio is late in the middle.

## Still the AI's own reading (no script can do it)

- Choosing the kept pieces against the script (`keep.json`), including the special case of a re-recorded sentence stuck inside a kept piece. Check A catches a mistake afterwards: a sentence left in twice shows up as a repeat; a dropped sentence shows up as missing.
- Reading check A's warnings. Short differences are usually Whisper mishearing a word; a real slip of the tongue looks the same, so list them for the user.

## Can't be verified by any check

How Final Cut Pro's speed change sounds, how each cut feels, and anything the user changes after the import. Those are the user's ears. Say so in the final report.

## Pitfalls already solved (don't reintroduce them)

| What happened | What the scripts do now |
|---|---|
| Sound drifted later at every join (0.6 s after 20 segments), because segments were encoded separately and joined with `-c copy` | Render everything in **one** ffmpeg command with the `concat` filter |
| Output 0.1 s longer than planned after the speed change | Every segment rounded to whole frames; sound trimmed to exactly that length |
| Sound and picture felt out of sync although checks passed | One speed per whole segment, no small pieces; picture-position check added |
| 18 stray one-frame clips at the end of the Final Cut Pro timeline | Every position, length and in-point on a whole frame, also after the speed change |
| Picture check reported offsets that weren't real | Seek half a frame early; 5 sample frames per clip, take the middle value |
| Proof checks failed after the plan changed | `proof.py` renders again whenever the plan is newer than the proof |
| Clicks and breaths transcribed as "You", "Thanks for watching" | `cut_plan.py` treats such short pieces as noise |
| `xmllint` couldn't read the DTD (path with spaces) | `check_fcpxml.py` copies both files to a temp folder first |
