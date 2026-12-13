# Final Cut Pro: timeline file, import, export

## The timeline file (step 2.4)

`make_fcpxml.py` writes one file with one event and **one project**, with the clips directly on its timeline, each already at its final speed.

- FCPXML 1.9, Rec. 709, resolution and frame rate taken from the clips. Clips point at the original files (nothing is copied or re-encoded).
- Speed is written with `timeMap`, so it shows up as a normal retime in Final Cut Pro and can be changed per clip. Pitch is preserved.
- **Every position, length and in-point is on a whole frame.** Otherwise Final Cut Pro adds stray one-frame clips.
- Only whole-number frame rates are supported (e.g. 24, 25, 30, 60; not 29.97). Tested only on 3840×2160, 60 fps, Rec. 709 clips.
- It refuses to overwrite an existing file: use the next version number.

## Import (step 2.6)

1. `open -a "Final Cut Pro" "TIMELINE_DIR/PROJECT_NAME-rough-cut_v1.fcpxml"` (or File → Import → XML…).
2. Library dialog: pick the library the user works in, click **Choose**.
3. If a color dialog appears (wide-gamut library, standard-color file): click **Continue**. This isn't a conflict; the project keeps its Rec. 709 setting.
4. Open the project. Check the clip count and total length against `speedplan.json` and that no clip is red (missing media).
5. Show the speed bars: **Edit → Select All**, then **Modify → Retime → Show Retime Editor**. Every clip now shows its speed (blue = faster). This is a display setting and can't be stored in the file, so it's done after every import.

Notes for agents that control the Mac screen:

| In Final Cut Pro | Result |
|---|---|
| Screenshots, ordinary buttons and menus | Work |
| File → Share (export) | Often blocked by computer-control tools. Don't work around it; ask the user to press Command-E |
| Importing the same project name again | Both stay. Use a new version number |

## Step 3: the user checks and exports

- Play the project once. Every clip is at its final speed; what plays is what gets exported. Nothing to reset.
- Fix small things directly: drag a clip's edge to change what stays in, swap a clip for another take (the abandoned takes are right there in the chapter folders), change a clip's speed in the retime bar.
- The raw clips must stay where they are. Moved or renamed clips show up red.
- If a whole stretch is wrong, tell the AI: it fixes `keep.json` and makes a new version. Hand edits are not carried over.

### Export from Final Cut Pro (default)

File → Share → Export File (Command-E). Check the **Settings** tab first:

| Setting | Value |
|---|---|
| Format | **Video and Audio** (check it: it can default to "Audio Only") |
| Video codec | H.264 for a final file; Apple ProRes 422 if someone will keep editing it (much bigger) |
| Resolution | Same as the clips |
| Color space | Standard - Rec. 709 |

Don't go above ProRes 422 for 8-bit H.264 camera clips; it gains nothing. If an `.mp4` is needed from an H.264 `.mov`, change only the container:

```bash
ffmpeg -i "EXPORT.mov" -c copy -movflags +faststart "EXPORT.mp4"
```

### Optional: keep a copy of the user's edits

Edits made in Final Cut Pro stay in its library; they're never written back into the delivered `.fcpxml`. To keep a copy:

1. In Final Cut Pro: File → Export XML… → Save. It writes a `.fcpxmld` bundle.
2. Compare it with the delivered file:

    ```bash
    python3 SKILL_DIR/scripts/compare_timeline.py "TIMELINE_DIR/PROJECT_NAME-rough-cut_v1.fcpxml" "PATH/TO/EXPORTED.fcpxmld" "TIMELINE_DIR/PROJECT_NAME-rough-cut_v2_edited-in-fcp.fcpxml"
    ```

    `UNCHANGED` (exit 0): nothing saved. `CHANGED` (exit 2): lists every difference (clip added/removed/moved, in-point, length, speed, effects) and saves the current timeline under the new name. The delivered file is never changed.

### Optional: "AI export" without the Share menu

Renders the video with ffmpeg from the timeline as it is now in Final Cut Pro. Useful when the agent can't open the Share menu.

```bash
python3 SKILL_DIR/scripts/render_final.py plan "PATH/TO/EXPORTED.fcpxmld" "WORK/export"
python3 SKILL_DIR/scripts/render_final.py render "WORK/export" "OUTPUT_DIR/PROJECT_NAME-rough-cut_v1_AI-export.mov"
```

- **Only cut points and per-clip speeds are carried over.** Effects, color, volume changes, titles and connected clips are not. If `plan` prints "NOT carried over", or stops (speed ramp, gap, overlapping clips), don't render: export from Final Cut Pro instead.
- The sound's speed change is done by ffmpeg, not Final Cut Pro: close, not identical. In one comparison with Final Cut Pro's own export of the same plan: same total length, each clip's sound within 0.01 s, level within 0.9 dB, picture SSIM 0.983.
- Output: H.264 High, `bt709` color tags, AAC 48 kHz stereo, 120 Mbps by default (4th argument of `render`).
- Name it "AI export" so it's never mistaken for a Final Cut Pro export.

## Optional layout: compound clip at 1.15× (only if the user asks)

Some people prefer to keep every clip at its pace speed and put the 1.15× on the outside, so it can be switched off in one place.

1. `clip_speed_plan.py ... 4.6 1.35 1` (no overall speed-up on the clips)
2. `make_fcpxml.py "WORK" "OUT.fcpxml" "NAME" "NAME" 1.15`

The file then holds a compound clip `NAME Clip` with all the clips at their own speeds, and one project that plays that compound clip at 115%. Edits are made inside the compound clip (double-click it). **Before exporting**, select the compound clip and set Modify → Retime → Normal (100%). `make_fcpxml.py` refuses this layout if the plan already has × 1.15 on its clips, so the 1.15 is never applied twice; `check_fcpxml.py` checks the layout too.
