# Offline self-test: makes two tiny test clips, then runs the cut, speed, timeline and check scripts on them.
# No API key needed and nothing is sent anywhere: the transcription step is replaced by a made-up transcript.
# Usage: python3 selftest.py [--keep]
#   --keep  keep the temporary folder (it holds a test .fcpxml you can import into Final Cut Pro)
# Exit code 0 when every step passes.
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import transcribe_pieces as tp

def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)

def step(name, args):
    print(f"\n=== {name}")
    r = subprocess.run([sys.executable, os.path.join(HERE, args[0])] + args[1:], capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    print("\n".join(out[-6:]))
    if r.returncode != 0: sys.exit(f"\nSELFTEST FAILED at: {name}")
    return "\n".join(out)

def make_clip(path, secs, tone_hz, on):
    """A 640x360 60 fps test clip whose sound is a tone during the `on` stretches and silence elsewhere."""
    gate = "+".join(f"between(t,{a},{b})" for a, b in on)
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    vcodec = "libx264" if "libx264" in enc else "h264_videotoolbox"
    sh(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=60:d={secs}",
        "-f", "lavfi", "-i", f"sine=f={tone_hz}:d={secs},volume='if({gate},1,0)':eval=frame",
        "-c:v", vcodec, "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", path])

if __name__ == "__main__":
    T = tempfile.mkdtemp(prefix="rough-cut-selftest-")
    clips, work = os.path.join(T, "clips"), os.path.join(T, "work")
    os.makedirs(clips); os.makedirs(os.path.join(work, "audio"))
    print("test folder:", T)

    # Clip A: two "sentences" with a 0.5 s pause (should be merged into one segment). Clip B: one sentence.
    make_clip(f"{clips}/A.mp4", 6, 300, [(0.5, 2.5), (3.0, 5.0)])
    make_clip(f"{clips}/B.mp4", 4, 500, [(1.0, 3.0)])

    # Stand-in for transcribe_pieces.py: same silence splitting, made-up text instead of Whisper.
    rec = []
    for no, name in enumerate(["A.mp4", "B.mp4"], 1):
        p = f"{clips}/{name}"; wav = f"{work}/audio/{no:04d}.wav"
        sh(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", p, "-vn", "-ac", "1", "-ar", "16000", wav])
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav], capture_output=True, text=True).stdout)
        ps = [dict(i=k, a=round(a, 3), b=round(b, 3), text=f"test sentence {no}-{k}", words=[dict(word="test", start=a, end=a + 0.4)])
              for k, (a, b) in enumerate(tp.find_pieces(wav, dur))]
        rec.append(dict(no=no, name=name, path=p, size=os.path.getsize(p), duration=dur, wav=wav, pieces=ps))
    json.dump({"clips": rec}, open(f"{work}/pieces.json", "w"))
    json.dump([{"clip": f"{clips}/A.mp4", "pieces": [0, 1]}, {"clip": f"{clips}/B.mp4", "pieces": [0]}], open(f"{work}/keep.json", "w"))
    assert [len(c["pieces"]) for c in rec] == [2, 1], "silence splitting found the wrong number of pieces"

    out = step("cut plan (2.1)", ["cut_plan.py", work, f"{work}/keep.json", "1.5"])
    if "pause of 0.5" not in out: sys.exit("SELFTEST FAILED: the 0.5 s pause was not kept inside one segment")
    step("sound of the plan (2.2)", ["render_plan_audio.py", work])
    sh(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{work}/unsped.wav", "-ac", "1", "-ar", "16000", f"{work}/in.wav"])
    step("speed plan (2.3, no pace step, x1.15)", ["clip_speed_plan.py", work, f"{work}/plan.json", f"{work}/files.txt", "0", "1.35", "1.15"])
    fcpxml = os.path.join(T, "selftest_timeline.fcpxml")
    step("timeline file (2.4)", ["make_fcpxml.py", work, fcpxml, "Rough cut selftest"])
    step("file check (2.5)", ["check_fcpxml.py", work, fcpxml])
    step("sound and picture check (2.5)", ["proof.py", work])
    step("compare timeline (export helper)", ["compare_timeline.py", fcpxml, fcpxml])
    step("AI export plan (export helper)", ["render_final.py", "plan", fcpxml, f"{work}/export"])

    print("\nSELFTEST PASSED: cut plan, sound render, speed plan, timeline file, file check, sync check, export helpers")
    print("Not covered: the three steps that call OpenAI (transcribe_pieces.py, check_content.py, pace_measure.py).")
    if "--keep" in sys.argv: print("Kept:", T, "\nImport the test timeline with: open -a \"Final Cut Pro\" \"" + fcpxml + "\"")
    else: shutil.rmtree(T)
