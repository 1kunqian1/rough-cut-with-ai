# Step 1: Sort raw clips

**Goal:** a camera gives you `C0001.MP4`, `C0002.MP4`, ... You can't tell from the names which clip is which paragraph, and they're full of failed takes. This step transcribes them, matches each to a chapter of the script, sorts them into folders, renames them so the name says what's inside, and marks every clip that won't be used.

Everything runs straight through without stopping for confirmation. The user reviews the folders and the report afterwards.

```
0. Count the clips (zero-loss baseline)
1. Chapters from the script
2. Transcribe piece by piece (once for the whole pipeline)
3. Match clips → chapters, decide kept / abandoned
4. Create chapter folders, move clips in
5. Rename every clip
6. Report + zero-loss check
```

---

## 0. Count the clips

1. **Make sure these are raw clips.** Camera names (`C0001.MP4`) or recorder names with timestamps mean raw. If the files look like exports from an editor (`Untitled Project 1.mp4`), stop and tell the user: the "latest recording wins" rule needs real recording times.
2. **Camera sidecar files** (e.g. Sony `.XML` next to every clip): leave them alone, but don't count them as clips.
3. **Count the video files and keep the list** for the check at the end:

    ```bash
    VIDEO_DIR="CLIPS_DIR"
    find "$VIDEO_DIR" -maxdepth 1 -type f \( -iname "*.mp4" -o -iname "*.mov" -o -iname "*.mxf" -o -iname "*.m4v" -o -iname "*.mkv" \) | sort > "WORK/initial_clips.txt"
    wc -l < "WORK/initial_clips.txt"
    ```

4. **Sort in place.** The chapter folders are created **inside** `CLIPS_DIR`. Don't move the clips anywhere else.

## 1. Chapters from the script

- The chapters are the script's `##` headings, in order. If the script has no headings, the whole video is one chapter (still give it a folder, e.g. `01_Main`).
- Don't wait for confirmation. The user checks the result in the report.

## 2. Transcribe piece by piece

Run this once. Step 2 reuses the result, so the clips are never transcribed twice.

```bash
python3 SKILL_DIR/scripts/transcribe_pieces.py "CLIPS_DIR" "WORK" en
```

- Each clip is split at silences (`-42 dB`, at least 0.22 s) and every piece is transcribed on its own with word timestamps.
- `pieces.json` records each clip's original name and file size, so the clips can be renamed and moved afterwards.
- For sorting, join a clip's pieces to read what it says. For cutting (step 2), the pieces are used as they are.

> **Clip numbers are recording order, not chapter order.** People often record the end before the beginning. Match by content only.

## 3. Match clips → chapters

### Where a clip belongs

- Find the clip's sentences in the script. **The heading they sit under is the chapter.** Don't go by topic keywords: a transition line at the end of a chapter ("Next, let's look at how it works") talks about the next chapter, but it belongs to the current one.
- **Whole-chapter vs. single-line recordings.** If a clip only matches one or two sentences of the script, it was recorded for that line. Note the exact script line in the report.
- **A clip that covers two chapters** goes into the earlier chapter's folder (only one copy). Note the time where the next chapter starts.
- **Can't tell** where it belongs: mark it "to check" and ask in the report.

### Kept or abandoned: only the latest recording counts

> The user repeats a line until it's right, so **the latest recording of each piece of content is the final one**.

- Same content recorded more than once → the clip with the **latest** recording time is kept. All earlier ones are **abandoned**, with "replaced by CXXXX" in the report.
- An earlier take is abandoned **even if it is complete and clean**. "It's complete" is not a reason to keep it.
- There are only three states: **kept**, **abandoned** (belongs to a chapter), **fully abandoned** (belongs nowhere). No "alternative", "backup" or `_alt`.
- Don't override the rule with your own judgment. If the last take has a flaw (a stumble at the start, an odd word in the transcript), still keep it and mention the flaw in the report.

**What counts as "the same content":** the same sentence or the same paragraph of the script.

- A later clip that re-records **one sentence** of a paragraph only replaces earlier recordings of that sentence. The full-paragraph clip stays kept; step 2 takes that one sentence from the later clip.
- A paragraph recorded in one go, then later **re-recorded sentence by sentence** → the later sentence clips replace the whole-paragraph clip.

| Case | Where it goes |
|---|---|
| Kept | Its chapter folder |
| Abandoned (failed take, replaced by a later one, only a false start) | Its chapter folder, with `_abandon❌` at the end of its name |
| Fully abandoned (test recording, silence, recorded by accident) | `CLIPS_DIR/_fully_abandon❌/` (next to the chapter folders, not inside one) |

Judge by content, never by length: a short clip that holds one useful line is kept.

## 4. Create chapter folders, move clips in

```
CLIPS_DIR/
├── 01_Hook/
├── 02_Video or Timeline/
├── 03_How Do You Get It Right the First Time/
├── _fully_abandon❌/
└── PROJECT_NAME-sorting-report.md
```

- Folder name: two-digit number + `_` + the chapter heading **exactly as in the script**. Only allowed changes: drop trailing punctuation (`?`, `,`), and fix capitalisation of product names and acronyms (`ai` → `AI`, `claude code` → `Claude Code`). Never shorten, reword or drop words. If a heading is very long, ask the user.
- Move with `mv`. Check that the source exists before and the target exists after.

## 5. Rename every clip

```
NN_Chapter_short-summary_DDHHMM_ORIGINAL.ext              kept
NN_Chapter_short-summary_DDHHMM_ORIGINAL_abandon❌.ext     abandoned
```

| Part | Meaning | Example |
|---|---|---|
| `NN` | Chapter number, same as the folder | `01` |
| `Chapter` | Chapter name, short form | `Hook` |
| `short-summary` | A few words on what the clip says. Several kept clips in one chapter: `part1_...`, `part2_...`. Abandoned: why and by what it was replaced | `full-paragraph`, `only-first-line-replaced-by-C0008` |
| `DDHHMM` | The file's creation day, hour, minute (`stat -f %SB -t %d%H%M FILE` on macOS). Keeps names unique | `261403` |
| `ORIGINAL` | The camera name without extension. Keeps the real recording order visible and searchable | `C0008` |
| `_abandon❌` | Abandoned clips only, always the very end of the name | |

- No spaces in file names; use `_` or `-`.
- Clips in `_fully_abandon❌/` keep their original names.
- **Recorder names that already hold the recording time** (OBS: `2026-11-27 12-33-05.mp4`): don't add `DDHHMM`, keep the timestamp as the last part instead: `01_Hook_There-are-tons-of-AI-tools_2026-11-27_12-33-05.mp4`. A real report made this way: `examples/sorting-report.md` in the repo.

Example:

```
01_Hook/
├── C0008.MP4 → 01_Hook_full-paragraph_261403_C0008.MP4
├── C0005.MP4 → 01_Hook_one-line-then-stopped-replaced-by-C0008_261358_C0005_abandon❌.MP4
└── C0007.MP4 → 01_Hook_false-starts-replaced-by-C0008_261401_C0007_abandon❌.MP4
```

## 6. Report + zero-loss check

Write `CLIPS_DIR/PROJECT_NAME-sorting-report.md` with:

- **Kept clips**: file name, length, chapter, note (for single-line recordings, the script line).
- **Abandoned clips**: file name, length, chapter, why (and replaced by which clip).
- **Fully abandoned clips**: file name, length, why.
- **Chapter coverage**: every chapter, how many kept clips, and any chapter with **no** clip (⚠️).
- Date, script used, and totals (kept + abandoned + fully abandoned = initial count).

Then check nothing was lost:

```bash
find "CLIPS_DIR" -type f \( -iname "*.mp4" -o -iname "*.mov" -o -iname "*.mxf" -o -iname "*.m4v" -o -iname "*.mkv" \) | wc -l
```

The number must equal the initial count. If it doesn't, stop and find the missing file before doing anything else.

If the user later says a clip is in the wrong place, move/rename it **and update the report**, so the report always matches the folders.
