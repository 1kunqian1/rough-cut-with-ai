# Renders the SOUND of the cut plan at original speed, in one ffmpeg command. No picture, so it is quick and small.
# The result is only used to measure the speaking rate (pace_measure.py). It replaces the 4K "unsped rough cut" video.
#
# Usage: python3 render_plan_audio.py WORK [PLAN_JSON FILES_TXT]
#   WORK   temporary folder. Reads WORK/plan.json and WORK/files.txt unless other paths are given.
#          Writes WORK/unsped.wav (48 kHz). Stops if that file already exists.
import json, os, subprocess, sys

if __name__ == "__main__":
    WORK = sys.argv[1]
    PLAN = sys.argv[2] if len(sys.argv) > 2 else WORK + "/plan.json"
    FILES = sys.argv[3] if len(sys.argv) > 3 else WORK + "/files.txt"
    OUT = WORK + "/unsped.wav"
    if os.path.exists(OUT): sys.exit("already there, not overwritten: " + OUT)
    plan = json.load(open(PLAN)); files = [l.rstrip("\n") for l in open(FILES) if l.strip()]
    cmd = ["ffmpeg", "-nostdin", "-v", "error"]; parts = []
    for n, (i, a, b) in enumerate(plan):
        d = b - a
        cmd += ["-ss", f"{a:.6f}", "-t", f"{d + 0.5:.6f}", "-i", files[i - 1]]           # 0.5 s spare, trimmed exactly below
        parts.append(f"[{n}:a]aresample=48000,apad,atrim=0:{d:.6f},asetpts=PTS-STARTPTS[a{n}]")
    graph = ";".join(parts) + ";" + "".join(f"[a{n}]" for n in range(len(plan))) + f"concat=n={len(plan)}:v=0:a=1[out]"
    subprocess.run(cmd + ["-filter_complex", graph, "-map", "[out]", "-ac", "1", OUT], check=True)
    want = sum(b - a for _, a, b in plan)
    got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", OUT], capture_output=True, text=True).stdout)
    print(f"{OUT}: {got:.2f} s, plan says {want:.2f} s, difference {got - want:+.3f} s")
    if abs(got - want) > 0.05: sys.exit("LENGTH CHECK FAILED: the rendered sound does not match the plan")
