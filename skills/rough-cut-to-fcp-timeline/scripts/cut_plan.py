# Turn "which pieces are kept" into the cut plan, following the cut rules in references/cut-rules.md.
#
# Usage: python3 cut_plan.py WORK KEEP_JSON [PAUSE_LIMIT]
#   WORK         folder with pieces.json and audio/ from transcribe_pieces.py. Results are written here.
#   KEEP_JSON    the kept pieces in SCRIPT ORDER, written by the AI after comparing pieces.json with the script:
#                  [{"clip": "<current full path of the clip>", "pieces": [3, 4], "note": "optional: the script line"}, ...]
#                "pieces" are the piece numbers ("i") of that clip in pieces.json. A clip may appear in several entries.
#                Optional, for a piece that still contains a sentence recorded again later (take the times from the
#                word timestamps in pieces.json; the cut is made at the quietest point inside the window):
#                  "end_window": [t0, t1]    cut the END of the entry's last piece somewhere between t0 and t1
#                  "start_window": [t0, t1]  cut the START of the entry's first piece somewhere between t0 and t1
#   PAUSE_LIMIT  seconds, default 1.5. Two kept neighbours with a pause up to this long stay in one segment.
#
# Rules (between two kept pieces that follow each other in the script):
#   different clips                              -> always a cut
#   a dropped piece with speech between them     -> cut
#   pause longer than PAUSE_LIMIT                -> cut, the pause goes
#   otherwise                                    -> no cut: one segment, the pause stays as it is
#
# Writes: WORK/plan.json   [[clip_no, start_s, end_s], ...]   (clip_no = line number in files.txt)
#                          Start and end are snapped to whole frames of the clip, so every later script
#                          (sound render, rate measuring, speed plan, proof) works with exactly the same lengths.
#         WORK/files.txt   one clip path per line
#         WORK/cutlist.md  every cut with its reason, every merge with the pause that was kept
import array, json, math, os, subprocess, sys, wave

LEAD = 0.12       # start this long before the voice begins
TRAIL = 0.20      # end this long after the voice stops
ON_DB = -40.0     # the voice begins at the first window louder than this (fallback; normally set per clip, see ON_REL)
OFF_DB = -45.0    # the voice has stopped after the last window louder than this (fallback; see OFF_REL)
ON_REL = 27.0     # per clip: ON = the clip's speech level minus this. With speech at -13 dB that gives -40 dB
OFF_REL = 32.0    # per clip: OFF = the clip's speech level minus this
NOISE_MAX = 0.30  # a sound shorter than this ...
NOISE_GAP = 0.22  # ... with at least this much quiet between it and the speech ...
NOISE_WEAK = 15.0 # ... and never within this many dB of the speech level is a noise (breath, click), not the voice
SLOW_START = 1.0  # warn when the first word ends later than this after the voice start (a sign of noise before the speech)
WIN = 0.02        # window length (s) for the loudness search
FLAG_GAP = 0.6    # a cut this close (s) to dropped speech is flagged as a mid-speech cut
SR = 16000

def load(wav):
    w = wave.open(wav); assert w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2, wav
    return array.array("h", w.readframes(w.getnframes()))

def db(x, t):
    s = x[max(0, int(t * SR)):max(0, int((t + WIN) * SR))]
    return -99.0 if not s else 20 * math.log10(max(1.0, math.sqrt(sum(v * v for v in s) / len(s))) / 32768)

def speech_level(x):
    """How loud the voice is in this clip: the level that only the loudest 5% of the windows exceed."""
    v = sorted(db(x, k * WIN) for k in range(int(len(x) / SR / WIN)))
    return v[int(len(v) * 0.95)] if v else -15.0

def voice_start(x, a, b, lvl=None):
    """First moment louder than ON, searched from a little before the piece. Returns (time, [noises skipped]).
    A short weak sound with quiet after it (a breath, a click) is not the voice: the search goes on behind it"""
    on, off = (lvl - ON_REL, lvl - OFF_REL) if lvl is not None else (ON_DB, OFF_DB)
    t = max(0.0, a - 0.1); skipped = []; first = None
    while t < b:
        if db(x, t) > on:
            if first is None: first = t
            u = t; end = t + WIN; peak = db(x, t)                # follow the sound until NOISE_GAP of quiet
            while u < b and u - end < NOISE_GAP:
                u += WIN; d = db(x, u)
                if d > off: end = u + WIN; peak = max(peak, d)
            noise = lvl is not None and end - t < NOISE_MAX and peak < lvl - NOISE_WEAK and u < b
            if not noise: return t, skipped
            skipped.append((round(t, 2), round(end, 2), round(peak))); t = u
        else: t += WIN
    return (first if first is not None else a), []               # nothing but short weak sounds: keep the old result

def voice_end(x, a, b, stop, lvl=None):
    """End of the last window louder than OFF, searched up to a little after the piece (never past `stop`).
    The mirror of voice_start: a short weak sound with quiet before it is skipped. Returns (time, [noises skipped])."""
    off = lvl - OFF_REL if lvl is not None else OFF_DB
    t = min(b + 0.3, stop) - WIN; skipped = []; first = None
    while t > a:
        if db(x, t) > off:
            if first is None: first = t + WIN
            u = t; beg = t; peak = db(x, t)
            while u > a and beg - u < NOISE_GAP:
                u -= WIN; d = db(x, u)
                if d > off: beg = u; peak = max(peak, d)
            noise = lvl is not None and t + WIN - beg < NOISE_MAX and peak < lvl - NOISE_WEAK and u > a
            if not noise: return t + WIN, skipped
            skipped.append((round(beg, 2), round(t + WIN, 2), round(peak))); t = u
        else: t -= WIN
    return (first if first is not None else b), []

GHOST = ("", "you", "thank you", "thanks for watching", "bye", "subs by www.zeoranger.co.uk")
def spoken(p):
    """False for silence and for short noises (a click, a breath) that Whisper turns into stock phrases such as "You"."""
    t = p["text"].strip().lower().strip(".!?, ")
    if "blank_audio" in t: return False
    return not (t in GHOST and p["b"] - p["a"] < 1.2)

def quietest(x, t0, t1):
    best = t0; t = t0
    while t < t1:
        if db(x, t) < db(x, best): best = t
        t += WIN
    return best + WIN / 2
def clock(t): return f"{int(t // 60)}:{t % 60:05.2f}"

if __name__ == "__main__":
    WORK, KEEP = sys.argv[1], sys.argv[2]; LIMIT = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
    clips = json.load(open(WORK + "/pieces.json"))["clips"]
    by_size = {}
    for c in clips: by_size.setdefault(c["size"], []).append(c)
    def find_clip(path):                                        # the clip may have been renamed and moved by sorting
        cand = by_size.get(os.path.getsize(path), [])
        if len(cand) > 1: cand = [c for c in cand if c["name"] == os.path.basename(path)] or cand
        if len(cand) != 1: sys.exit(f"cannot match this clip to pieces.json (found {len(cand)}): {path}")
        return cand[0]

    kept = []                                                   # (path, clip record, piece), in script order
    for e in json.load(open(KEEP)):
        c = find_clip(e["clip"])
        for n, i in enumerate(e["pieces"]):
            if not spoken(c["pieces"][i]): sys.exit(f"piece {i} of {e['clip']} is silence or noise, not speech")
            win = dict(start=e.get("start_window") if n == 0 else None, end=e.get("end_window") if n == len(e["pieces"]) - 1 else None)
            kept.append((e["clip"], c, c["pieces"][i], win))
    if not kept: sys.exit("KEEP_JSON lists no pieces")

    # 1. group the kept pieces into segments
    groups = [[kept[0]]]; joins = []                            # joins[n] describes what lies between kept[n] and kept[n+1]
    for prev, cur in zip(kept, kept[1:]):
        (pp, pc, p, pw), (cp, cc, q, qw) = prev, cur
        if pc is not cc: why = ("cut", "different clips", "")
        elif q["i"] <= p["i"]: why = ("cut", "earlier position in the same clip (script order differs from recording order)", "")
        else:
            between = [r for r in pc["pieces"][p["i"] + 1:q["i"]] if spoken(r)]
            gap = q["a"] - p["b"]
            if between: why = ("cut", "dropped speech removed: " + " / ".join(r["text"][:50] for r in between), "")
            elif pw["end"] or qw["start"]: why = ("cut", "cut inside a piece (a sentence was recorded again later)", "")
            elif gap > LIMIT: why = ("cut", f"pause of {gap:.1f} s removed", "")
            else: why = ("merge", f"pause of {gap:.2f} s kept", "")
        joins.append(why)
        if why[0] == "merge": groups[-1].append(cur)
        else: groups.append([cur])

    # 2. exact start and end of every segment, from the loudness of the audio
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", kept[0][0]], capture_output=True, text=True).stdout.strip().split("/")
    FPS = float(r[0]) / float(r[1] if len(r) > 1 else 1)
    files = []; plan = []; segs = []; audio = {}; level = {}
    for g in groups:
        path, c, first, fw = g[0]; last = g[-1][2]; lw = g[-1][3]
        if path not in files: files.append(path)
        x = audio.get(c["no"]) or audio.setdefault(c["no"], load(c["wav"]))
        ps = c["pieces"]
        before = [r for r in ps[:first["i"]] if spoken(r)]; after = [r for r in ps[last["i"] + 1:] if spoken(r)]
        lo = before[-1]["b"] + 0.02 if before else 0.0          # never reach back into dropped speech
        hi = after[0]["a"] - 0.02 if after else c["duration"]   # never reach forward into dropped speech
        lvl = level.get(c["no"]) or level.setdefault(c["no"], speech_level(x))
        vs, skip_s = voice_start(x, first["a"], first["b"], lvl)
        ve, skip_e = voice_end(x, last["a"], last["b"], hi, lvl)
        s = max(lo, vs - LEAD)
        e = min(hi, ve + TRAIL)
        flags = []
        for n0, n1, pk in skip_s: flags.append(f"noise before the voice left out ({n0:.2f}–{n1:.2f} s, {pk} dB)")
        for n0, n1, pk in skip_e: flags.append(f"noise after the voice left out ({n0:.2f}–{n1:.2f} s, {pk} dB)")
        w0 = first.get("words") or []
        if w0 and not fw["start"] and w0[0]["end"] - vs > SLOW_START:
            flags.append(f"slow start: the first word (\"{w0[0]['word']}\") ends {w0[0]['end'] - vs:.1f} s after the segment's voice start; check for noise before the speech")
        if fw["start"]:
            q = quietest(x, *fw["start"]); s = q; lv = db(x, q - WIN / 2)
            flags.append(f"mid-speech cut at the start, inside a piece (at {q:.2f} s, level there {lv:.0f} dB" + (", CUTS THROUGH SOUND" if lv > OFF_DB else ", quiet") + ")")
        if lw["end"]:
            q = quietest(x, *lw["end"]); e = min(q, voice_end(x, last["a"], q, q)[0] + TRAIL); lv = db(x, q - WIN / 2)
            flags.append(f"mid-speech cut at the end, inside a piece (at {q:.2f} s, level there {lv:.0f} dB" + (", CUTS THROUGH SOUND" if lv > OFF_DB else ", quiet") + ")")
        if before and first["a"] - before[-1]["b"] <= FLAG_GAP: flags.append(f"mid-speech cut at the start (dropped speech ends {first['a'] - before[-1]['b']:.2f} s before)")
        if after and after[0]["a"] - last["b"] <= FLAG_GAP: flags.append(f"mid-speech cut at the end (dropped speech starts {after[0]['a'] - last['b']:.2f} s after)")
        s = round(s * FPS) / FPS; e = round(e * FPS) / FPS                     # whole frames
        plan.append([files.index(path) + 1, round(s, 6), round(e, 6)])
        segs.append(dict(path=path, s=s, e=e, flags=flags, text=" ".join(it[2]["text"] for it in g), n=len(g)))

    json.dump(plan, open(WORK + "/plan.json", "w"))
    open(WORK + "/files.txt", "w").write("\n".join(files) + "\n")

    # 3. the cut list
    L = ["# Cut list", "", f"Pause limit: {LIMIT} s. {len(segs)} segments from {len(files)} clips, {sum(s['e'] - s['s'] for s in segs):.2f} s at original speed.", "",
         "## Segments", "", "| # | Timeline (original speed) | Clip | Source time | Pieces | Flag | Text |", "|---|---|---|---|---|---|---|"]
    t = 0.0
    for n, s in enumerate(segs, 1):
        L.append(f"| {n} | {clock(t)} | `{os.path.basename(s['path'])}` | {s['s']:.2f}–{s['e']:.2f} | {s['n']} | {'; '.join(s['flags'])} | {s['text'][:70]} |")
        s["t"] = t; t += s["e"] - s["s"]
    L += ["", "## Cuts", "", "| After segment | Timeline (original speed) | Why |", "|---|---|---|"]
    n = 0; merges = []
    for (kind, why, _), (prev, cur) in zip(joins, zip(kept, kept[1:])):
        if kind == "cut":
            n += 1; L.append(f"| {n} | {clock(segs[n]['t'])} | {why} |")
        else: merges.append((n + 1, why, prev[2]["text"][-30:], cur[2]["text"][:30]))
    L += ["", "## Merges (no cut made)", "", "| In segment | Pause | Between |", "|---|---|---|"]
    for seg, why, a, b in merges: L.append(f"| {seg} | {why} | …{a} ‖ {b}… |")
    flagged = [n for n, s in enumerate(segs, 1) if any("mid-speech" in f for f in s["flags"])]
    edges = [n for n, s in enumerate(segs, 1) if any("noise" in f or "slow start" in f for f in s["flags"])]
    L += ["", "## Listen to these first", "", ("Segments " + ", ".join(map(str, flagged)) + ": the cut falls in the middle of a stretch of speech.") if flagged else "No mid-speech cuts."]
    if edges: L += ["", "Segments " + ", ".join(map(str, edges)) + ": a noise was left out at the start or end, or the start looks slow (see the Flag column). Check that no word is clipped."]
    open(WORK + "/cutlist.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))
