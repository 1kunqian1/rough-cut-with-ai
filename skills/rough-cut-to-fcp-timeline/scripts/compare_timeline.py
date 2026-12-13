# Did the user change the timeline in Final Cut Pro after it was imported?
# Compares the timeline file the AI delivered with the timeline as it is now (File -> Export XML... in Final Cut Pro).
#
# Usage: python3 compare_timeline.py DELIVERED.fcpxml CURRENT [SAVE_AS.fcpxml]
#   DELIVERED  the file the AI made and imported
#   CURRENT    what Final Cut Pro exported now: a .fcpxml file, or a .fcpxmld bundle (its Info.fcpxml is read)
#   SAVE_AS    optional. If the timeline was changed, the current timeline is copied to this path (never over an existing file)
# Prints UNCHANGED or CHANGED with the list of differences. Exit code 0 = unchanged, 2 = changed.
#
# What counts as a change: a clip added, removed or moved; another source file; another in-point, length or speed;
#   anything added to a clip (an effect, a volume change, a marker, a connected clip, a title).
# What does NOT count: the speed of the compound clip on the outside (115% for checking, 100% for export),
#   and the color-conform note Final Cut Pro writes on every clip by itself.
import os, shutil, sys, urllib.parse
import xml.etree.ElementTree as ET
from fractions import Fraction as F

IGNORED = {"timeMap", "adjust-colorConform", "note", "conform-rate"}

def t(s): return F(0) if not s else F(s[:-1])

def load(path):
    if os.path.isdir(path): path = os.path.join(path, "Info.fcpxml")
    return ET.parse(path).getroot(), path

def clips(root):
    """The clips the viewer hears, in order: those inside the compound clip, or directly in the project."""
    assets = {}
    for a in root.iter("asset"):
        rep = a.find("media-rep"); src = rep.get("src") if rep is not None else a.get("src", "")
        assets[a.get("id")] = os.path.basename(urllib.parse.unquote(src))
    projects = list(root.iter("project"))
    if len(projects) != 1: return None, [f"{len(projects)} projects in the file, expected 1"]
    spine = projects[0].find("sequence/spine"); items = list(spine); notes = []
    refs = [x for x in items if x.tag == "ref-clip"]
    if refs:
        if len(items) != 1: notes.append(f"the project's timeline holds {len(items)} items, expected only the compound clip")
        media = {m.get("id"): m for m in root.iter("media")}.get(refs[0].get("ref"))
        extra = sorted({c.tag for c in refs[0]} - IGNORED)
        if extra: notes.append("added to the compound clip: " + ", ".join(extra))
        spine = media.find("sequence/spine"); items = list(spine)
    out = []
    for x in items:
        if x.tag != "asset-clip":
            out.append(dict(kind=x.tag, name=x.get("name", ""), offset=t(x.get("offset")), dur=t(x.get("duration")))); continue
        m = x.find("timeMap"); sp = F(1)
        if m is not None:
            p = m.findall("timept"); sp = t(p[-1].get("value")) / t(p[-1].get("time")) if t(p[-1].get("time")) else F(1)
        out.append(dict(kind="clip", src=assets.get(x.get("ref"), "?"), offset=t(x.get("offset")), start=t(x.get("start")), dur=t(x.get("duration")),
                        speed=sp, extra=sorted({c.tag for c in x} - IGNORED), enabled=x.get("enabled", "1")))
    return out, notes

def describe(c): return f"{c.get('src', c['kind'])} at {float(c['offset']):.2f}s"

if __name__ == "__main__":
    (a_root, _), (b_root, b_path) = load(sys.argv[1]), load(sys.argv[2])
    A, na = clips(a_root); B, nb = clips(b_root); diff = list(nb)
    if A is None or B is None: sys.exit("cannot read one of the files: " + "; ".join(na + nb))
    if len(A) != len(B): diff.append(f"number of clips: {len(A)} delivered, {len(B)} now")
    for n, (x, y) in enumerate(zip(A, B), 1):
        if x["kind"] != "clip" or y["kind"] != "clip":
            if x["kind"] != y["kind"] or x.get("dur") != y.get("dur"): diff.append(f"item {n}: {x['kind']} delivered, {y['kind']} now")
            continue
        d = []
        if x["src"] != y["src"]: d.append(f"source {x['src']} -> {y['src']}")
        if x["offset"] != y["offset"]: d.append(f"position {float(x['offset']):.3f}s -> {float(y['offset']):.3f}s")
        if x["start"] != y["start"]: d.append(f"in-point {float(x['start']):.3f}s -> {float(y['start']):.3f}s")
        if x["dur"] != y["dur"]: d.append(f"length {float(x['dur']):.3f}s -> {float(y['dur']):.3f}s")
        if abs(x["speed"] - y["speed"]) > F(1, 100000): d.append(f"speed {float(100 * x['speed']):.1f}% -> {float(100 * y['speed']):.1f}%")
        if x["enabled"] != y["enabled"]: d.append("switched off" if y["enabled"] == "0" else "switched on")
        if y["extra"] != x["extra"]: d.append("added to the clip: " + ", ".join(e for e in y["extra"] if e not in x["extra"]) if set(y["extra"]) - set(x["extra"]) else "removed from the clip: " + ", ".join(set(x["extra"]) - set(y["extra"])))
        if d: diff.append(f"clip {n} ({y['src']}): " + "; ".join(d))
    for n, y in enumerate(B[len(A):], len(A) + 1): diff.append(f"clip {n} is new: {describe(y)}")
    for n, x in enumerate(A[len(B):], len(B) + 1): diff.append(f"clip {n} is gone: {describe(x)}")
    if not diff:
        print(f"UNCHANGED: the {len(B)} clips in Final Cut Pro are the ones that were delivered"); sys.exit(0)
    print(f"CHANGED ({len(diff)} differences):")
    for d in diff: print("   " + d)
    if len(sys.argv) > 3:
        if os.path.exists(sys.argv[3]): sys.exit("not saved, the file already exists: " + sys.argv[3])
        shutil.copyfile(b_path, sys.argv[3]); print("saved the current timeline as", sys.argv[3])
    sys.exit(2)
