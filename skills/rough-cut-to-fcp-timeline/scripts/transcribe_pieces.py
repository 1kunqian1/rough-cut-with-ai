# The one transcription pass for the whole pipeline (used by sorting AND by cutting).
# Splits every clip at its silences and transcribes each piece on its own, with word timestamps.
#
# Usage: python3 transcribe_pieces.py CLIPS_DIR WORK [LANGUAGE]
#   CLIPS_DIR  folder with the raw clips (searched in subfolders too). Nothing in it is changed.
#   WORK       temporary work folder (not inside the clips folder). Audio goes to WORK/audio/, the result to WORK/pieces.json
#   LANGUAGE   whisper language code, default "en"
# Needs OPENAI_API_KEY in the environment. Run it again to continue after a stop: finished clips are skipped.
#
# pieces.json:
#   {"clips": [{"no": 1, "name": "<file name at transcription time>", "path": "...", "size": <bytes>,
#               "duration": <s>, "wav": "WORK/audio/0001.wav",
#               "pieces": [{"i": 0, "a": <start s>, "b": <end s>, "text": "...",
#                           "words": [{"word": "...", "start": <s in the clip>, "end": <s in the clip>}]}]}]}
# A clip is recognised later by its size (and name), because sorting renames and moves the clips.
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

NOISE = "-42dB"   # low threshold so that soft words are not treated as silence
MIN_SIL = 0.22    # a silence this long (s) splits two pieces
PAD = 0.1         # audio kept on each side of a piece when it is sent for transcription
TAIL = 0.8        # silence added after each piece, so the last word is not swallowed
WORKERS = 6       # pieces transcribed at the same time
EXT = (".mp4", ".mov", ".mkv", ".m4v")

def run(cmd): return subprocess.run(cmd, capture_output=True, text=True)

def find_pieces(wav, dur):
    err = run(["ffmpeg", "-nostdin", "-i", wav, "-af", f"silencedetect=noise={NOISE}:d={MIN_SIL}", "-f", "null", "-"]).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    if len(en) < len(st): en.append(dur)                      # the clip ends in silence
    out = []; cur = 0.0
    for a, b in zip(st, en):
        if a > cur + 0.08: out.append((cur, a))
        cur = b
    if dur > cur + 0.08: out.append((cur, dur))
    return out

def transcribe(wav, a, b, lang, tmpdir, tag):
    start = max(0.0, a - PAD)
    mp3 = os.path.join(tmpdir, tag + ".mp3")                    # unique name per piece: pieces run in parallel
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", wav, "-ss", f"{start:.3f}", "-to", f"{b + PAD:.3f}",
                    "-af", f"apad=pad_dur={TAIL}", "-b:a", "64k", mp3], check=True)
    r = run(["curl", "-s", "--max-time", "300", "https://api.openai.com/v1/audio/transcriptions",
             "-H", "Authorization: Bearer " + os.environ["OPENAI_API_KEY"],
             "-F", "file=@" + mp3, "-F", "model=whisper-1", "-F", "language=" + lang,
             "-F", "response_format=verbose_json", "-F", "timestamp_granularities[]=word"])
    os.remove(mp3)
    try: d = json.loads(r.stdout)
    except Exception: d = {}
    if "text" not in d: raise RuntimeError("transcription failed for piece %s: %s" % (tag, r.stdout[:200]))
    words = [dict(word=w["word"], start=round(start + w["start"], 3), end=round(start + w["end"], 3)) for w in d.get("words", [])]
    return dict(a=round(a, 3), b=round(b, 3), text=" ".join(d["text"].split()), words=words)

if __name__ == "__main__":
    CLIPS, WORK = sys.argv[1], sys.argv[2]; LANG = sys.argv[3] if len(sys.argv) > 3 else "en"
    os.makedirs(WORK + "/audio", exist_ok=True); OUT = WORK + "/pieces.json"
    files = sorted(os.path.join(r, f) for r, _, fs in os.walk(CLIPS) for f in fs if f.lower().endswith(EXT) and not f.startswith("."))
    res = json.load(open(OUT)) if os.path.exists(OUT) else {"clips": []}
    done = {(c["name"], c["size"]) for c in res["clips"]}
    with tempfile.TemporaryDirectory() as tmp:
        for path in files:
            name, size = os.path.basename(path), os.path.getsize(path)
            if (name, size) in done: continue
            no = len(res["clips"]) + 1; wav = f"{WORK}/audio/{no:04d}.wav"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
            dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav]).stdout)
            sp = find_pieces(wav, dur)
            with ThreadPoolExecutor(WORKERS) as ex:
                ps = list(ex.map(lambda k: transcribe(wav, sp[k][0], sp[k][1], LANG, tmp, f"{no:04d}_{k:03d}"), range(len(sp))))
            for k, p in enumerate(ps): p["i"] = k
            res["clips"].append(dict(no=no, name=name, path=path, size=size, duration=round(dur, 3), wav=wav, pieces=ps))
            json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1)     # saved after every clip
            print(f"clip {no} {name} ({dur:.1f}s, {len(ps)} pieces)")
            for p in ps: print(f"   [{p['i']:2d}] {p['a']:7.2f}-{p['b']:7.2f}  {p['text']}", flush=True)
    print(f"{len(res['clips'])} clips in {OUT}")
