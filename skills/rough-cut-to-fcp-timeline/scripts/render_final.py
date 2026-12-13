# Optional "AI export": export without Final Cut Pro's Share menu.
# Two jobs, both from files only, no control of Final Cut Pro needed:
#   plan    turn the timeline that Final Cut Pro exported (File -> Export XML...) into speedplan.json
#   render  render speedplan.json at full resolution with one ffmpeg command
#
# Usage: python3 render_final.py plan   CURRENT(.fcpxml or .fcpxmld) WORK
#        python3 render_final.py render WORK OUT.mov [VIDEO_MBPS]
#
# Limits: only cut points and per-clip speeds are carried over. Effects, color changes, volume changes, titles and
# connected clips made in Final Cut Pro are NOT in the result. The speed change of the sound is done by ffmpeg
# (atempo), not by Final Cut Pro, so it is not the sound the user heard in Final Cut Pro.
import json, os, subprocess, sys, urllib.parse
import xml.etree.ElementTree as ET
from fractions import Fraction as F

def t(s): return F(0) if not s else F(s[:-1])

def plan(cur, work):
    if os.path.isdir(cur): cur = os.path.join(cur, "Info.fcpxml")
    root = ET.parse(cur).getroot()
    fmt = root.find("resources/format"); fd = t(fmt.get("frameDuration")); FPS = round(1 / fd)
    assets = {}
    for a in root.iter("asset"):
        rep = a.find("media-rep"); src = rep.get("src") if rep is not None else a.get("src", "")
        assets[a.get("id")] = urllib.parse.unquote(urllib.parse.urlparse(src).path)
    projects = list(root.iter("project")); assert len(projects) == 1, "expected exactly one project"
    spine = projects[0].find("sequence/spine"); refs = [x for x in spine if x.tag == "ref-clip"]
    if refs:
        assert refs[0].find("timeMap") is None, "the compound clip is not at normal speed: set it to Normal (100%) first"
        spine = {m.get("id"): m for m in root.iter("media")}[refs[0].get("ref")].find("sequence/spine")
    clips = []; pos = F(0); skipped = []
    for x in spine:
        if x.tag != "asset-clip" or x.get("enabled") == "0":
            if x.tag != "asset-clip": skipped.append(x.tag)
            continue
        assert t(x.get("offset")) == pos, f"gap or overlap before clip {len(clips) + 1}: this script only handles clips placed end to end"
        m = x.find("timeMap"); sp = F(1)
        if m is not None:
            p = m.findall("timept"); assert len(p) == 2, f"clip {len(clips) + 1} has a speed ramp, which is not supported"
            sp = t(p[1].get("value")) / t(p[1].get("time"))
        N = t(x.get("duration")) * FPS; assert N.denominator == 1, "a clip length is not on a whole frame"
        d = round(N * sp); s = round(t(x.get("start")) * FPS * sp)
        extra = sorted({c.tag for c in x} - {"timeMap", "adjust-colorConform", "note", "conform-rate"})
        if extra: skipped += extra
        src = assets[x.get("ref")]; assert os.path.exists(src), "source clip not found: " + src
        clips.append(dict(take=len(clips) + 1, src=src, s=int(s), d=int(d), N=int(N), f=d / int(N), in_a=0, out_a=float(pos)))
        pos += t(x.get("duration"))
    os.makedirs(work, exist_ok=True)
    json.dump(dict(fps=FPS, clips=clips, total=int(pos * FPS)), open(work + "/speedplan.json", "w"), ensure_ascii=False, indent=1)
    print(f"{len(clips)} clips, {int(pos * FPS)} frames = {float(pos):.2f}s")
    if skipped: print("NOT carried over (made in Final Cut Pro, ignored here):", ", ".join(sorted(set(skipped))))

def render(work, out, mbps):
    assert not os.path.exists(out), "output exists; pick a new name, never overwrite"
    p = json.load(open(work + "/speedplan.json")); C = p["clips"]; FPS = p["fps"]
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n"]; fc = []; lab = ""
    for n, c in enumerate(C):
        d = c["d"] / FPS; o = c["N"] / FPS; f = c["d"] / c["N"]
        cmd += ["-ss", f"{c['s'] / FPS:.5f}", "-t", f"{d + 0.5:.4f}", "-i", c["src"]]
        fc.append(f"[{n}:v]trim=0:{d:.5f},setpts=(PTS-STARTPTS)/{f:.6f},fps={FPS},trim=end_frame={c['N']},setpts=PTS-STARTPTS[v{n}];"
                  f"[{n}:a]atrim=0:{d:.5f},asetpts=PTS-STARTPTS,atempo={f:.6f},apad,atrim=0:{o:.5f},afade=t=in:d=0.02,afade=t=out:st={o - 0.03:.4f}:d=0.03[a{n}]")
        lab += f"[v{n}][a{n}]"
    fc.append(f"{lab}concat=n={len(C)}:v=1:a=1[v][a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-c:v", "h264_videotoolbox", "-profile:v", "high", "-b:v", f"{mbps}M",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("rendered", out, f"({p['total']} frames planned)")

if __name__ == "__main__":
    if sys.argv[1] == "plan": plan(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "render": render(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 120)
    else: sys.exit("first argument must be plan or render")
