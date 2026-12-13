# Changelog

## 1.0.0 (2026-12-13)

First public release.

### Skill: `rough-cut-to-fcp-timeline`

- Step 1, sorting: one piece-by-piece transcription pass, clips matched to script chapters by position, latest take kept, earlier takes marked `_abandon❌`, zero-loss count check, sorting report
- Step 2, timeline: cut plan with the pause-limit rule and a reason for every cut, the re-recorded-sentence special case (`end_window` / `start_window`), content check against the script, one speed per clip (4.6 syllables per second target, × 1.15), FCPXML 1.9 on whole frames, file check against Final Cut Pro's DTD, sound and picture sync proof, import into Final Cut Pro
- Step 3, export: Final Cut Pro export settings, optional copy of the user's edits (`compare_timeline.py`), optional ffmpeg export (`render_final.py`), optional compound-clip layout

### Included

- `check_setup.py`: checks the setup without any API call
- `selftest.py`: offline test of the whole chain on generated clips
- Written notes for the video (Markdown + PDF)
- Examples from a real run: the script, the sorting report, a `keep.json`
- Test prompts (`evals/evals.json`)
