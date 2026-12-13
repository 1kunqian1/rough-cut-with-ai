# Cut rules (step 2.1)

How the cut plan is made: which seconds of which clip end up in the video.

## The main trap: Whisper hides retakes

**Never transcribe a whole clip and trust the result for cutting.** Whisper merges repeated speech, so a clip full of failed takes can read like one clean sentence.

| What was really in the clip | What a whole-clip transcript showed |
|---|---|
| A failed "Look at MrBeast, his early video was early early", then the full take | One sentence: "Look at MrBeast, his early videos were…" |

**Warning sign:** a line that takes far too long for its word count (that one took about 9 seconds).

**Fix:** split each clip at its silences and transcribe each piece on its own. `transcribe_pieces.py` does this (silences of at least 0.22 s at −42 dB; a low threshold so soft words are not treated as silence).

## Map the takes

For every script line, name the **last** piece that contains it:

| Script line | Clip | Failed takes | Last take (kept) |
|---|---|---|---|
| "This is the number one mistake…" | 1 | none | 3.31–24.37 |
| "You don't need them…" | 2 | 4.22–9.79 | 10.81–23.48 |
| "And honestly, too many…" | none | | **missing** |
| "Look at MrBeast…" | 5 | 4.18–14.96 | 15.32–22.68 |
| "However, that didn't stop him…" | 5 | 23.53–29.39 | 31.12–37.00 |

- **One clip can give several segments.** In `plan.json` the same clip number then appears more than once.
- **A complete-looking earlier take still loses.**
- **If the last take looks incomplete,** tell the user in the report. Don't quietly pick an earlier take.
- **Order follows the script,** not the recording order. Long video: chapter by chapter, script order inside each chapter.
- **Sound not in the script** (tests, coughs, talking to someone) is dropped.
- **Whisper turns clicks and breaths into stock phrases** like "You" or "Thanks for watching". `cut_plan.py` treats such short pieces as noise.

**If a script line seems missing,** look harder before reporting it:

1. Check the gaps between pieces for quiet speech.
2. Look for a large time gap between clip names: the missing line may have been recorded but saved elsewhere.
3. Report it. The user decides whether to re-record it or drop it.

## Exact cut points

Piece boundaries from silence detection are loose: −42 dB also catches breaths and room noise. `cut_plan.py` sets each segment's start and end from the loudness of the audio (20 ms windows, thresholds relative to the clip's own speech level):

| Cut | Rule |
|---|---|
| Start | Where the voice begins, minus 0.12 s |
| End | Where the voice stops, plus 0.2 s |
| Noise | A short, weak sound with quiet around it (a breath, a click) is skipped, not treated as the start or end of speech |

Every start and end is snapped to a whole frame, so every later script works with exactly the same lengths.

## Where to cut, and where not to

The aim is **as few hard cuts as possible**, because every cut inside one clip makes the picture jump. Go through the kept pieces in script order and look at each pair of neighbours:

| Between two kept pieces | What to do |
|---|---|
| They are in different clips | Always a cut (the picture jumps anyway) |
| A dropped piece lies between them (a failed take, a repeat) | Cut. The dropped piece and the silence around it go |
| Nothing dropped between them, pause longer than the limit | Cut. The speaker was adjusting; the pause goes |
| Nothing dropped between them, pause at or under the limit | **Don't cut.** One segment, the pause stays as it is |

- **Pause limit: 1.5 s** by default (third argument of `cut_plan.py`). 1.5 s keeps a natural pause of about one second inside one piece.
- At every cut, the start/end rules above apply, so a join sounds like a pause of about 0.3 s.
- A kept pause can be as long as the limit, longer than a normal sentence pause (0.2–0.5 s). If one sounds too long, the user trims it in Final Cut Pro.

## Special case: a re-recorded sentence stuck inside a kept piece

**Check for this every time you write `keep.json`.** If it's missed, the viewer hears the same sentence twice.

**What it is.** The speaker records a paragraph, isn't happy with one sentence (usually the last) and records that sentence again later. Normally the old sentence is its own piece, because there's a pause between sentences. **The special case:** the old sentence runs straight on from the sentence before it with no 0.22 s pause, so it sits inside the same piece as speech that must stay. Dropping pieces can't remove it.

**How to find it.** For every sentence that was recorded again later, read the kept piece just before it in the script. If that piece's text still contains the sentence, this is the case. No script finds it; you must.

**How to cut it.**

1. In `pieces.json`, look up the word timestamps of that piece. Take the end of the last word that stays and the start of the second word of the old sentence. These two times are the window.
2. Put the window on that entry in `keep.json`: `"end_window": [t0, t1]`. Use `"start_window"` when the old sentence is at the start of the piece.
3. `cut_plan.py` cuts at the quietest point inside the window and snaps it to a whole frame.

Word timestamps are only accurate to about 0.1 s. That's why they only set the window and the loudness sets the cut.

**How to verify it.**

| Check | Pass when |
|---|---|
| `cutlist.md`, the flag on that segment | Says "quiet" (below −45 dB). "CUTS THROUGH SOUND" means the two words ran together |
| `check_content.py` | CONTENT PASS: the sentence isn't heard twice, and no kept word is missing |
| The user's ears | The segment is listed under "Listen to these first" |

If the cut goes through sound, cutting can't fix it: use the earlier full take instead, or the user re-records the paragraph.

**Example.** "...it checks your email for the answer, and writes it down right here". The last five words were recorded again in a later clip. Window 22.107–23.027 s (end of "answer" to start of "writes"). Cut found at 22.62 s, level −58 dB: quiet. Content check: "writes it down right here" heard once.

## The cut list

`cut_plan.py` writes `WORK/cutlist.md`: every segment, every cut with its reason ("different clips", "dropped speech removed: …", "pause of 2.3 s removed"), every merge with the pause that was kept, and a **"Listen to these first"** section (mid-speech cuts, noise left out at an edge, slow starts). It's a working file: don't hand it to the user, but put its "listen first" items into the final report with positions converted to the timeline after the speed change.
