# Content check, BEFORE any speed change: is everything from the script in the cut, once, in order, and nothing else?
# It listens to the real sound of the cut (unsped.wav from render_plan_audio.py), not to the plan.
#
# Usage: python3 check_content.py WORK SCRIPT_TXT [LANGUAGE]
#   WORK        folder with plan.json and unsped.wav
#   SCRIPT_TXT  the spoken script as plain text (the AI copies it out of the project's script note)
#   LANGUAGE    whisper language code, default "en"
# Needs OPENAI_API_KEY in the environment.
#
# How: every segment of the plan is cut out of unsped.wav and transcribed ON ITS OWN. Whisper merges repeated
#      speech when it hears two takes in one file, so a whole-file transcript would hide a take that was not cut out.
# Result: PASS or FAIL, and exit code 1 on FAIL.
#   FAIL     3 or more script words in a row are missing; 3 or more words in a row are not in the script;
#            a run of 4 words is heard more often than the script says it.
#   warning  shorter differences. These are usually Whisper hearing a word differently ("scale" for "skill").
# Also writes WORK/words.json (all words with their times in unsped.wav). pace_measure.py uses that file,
# so the sound is transcribed only once.
import difflib, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

NUM = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten"}
SAME = {"i'm": "i am", "i'll": "i will", "i've": "i have", "you'll": "you will", "you're": "you are", "you've": "you have", "it's": "it is",
        "that's": "that is", "here's": "here is", "there's": "there is", "what's": "what is", "don't": "do not", "doesn't": "does not",
        "didn't": "did not", "can't": "can not", "cannot": "can not", "isn't": "is not", "won't": "will not", "gonna": "going to",
        "wanna": "want to", "okay": "ok", "login": "log in"}

def words(text):
    out = []
    for w in re.findall(r"[a-z0-9']+", text.lower().replace("’", "'")):
        w = w.strip("'")
        out += SAME.get(w, NUM.get(w, w)).split()
    return [w for w in out if w]

def transcribe(wav, a, d, lang, tmp, k):
    f = f"{tmp}/seg{k:03d}.mp3"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{a:.4f}", "-t", f"{d:.4f}", "-i", wav, "-af", "apad=pad_dur=0.8", "-b:a", "64k", f], check=True)
    r = subprocess.run(["curl", "-s", "--max-time", "300", "https://api.openai.com/v1/audio/transcriptions", "-H", "Authorization: Bearer " + os.environ["OPENAI_API_KEY"],
                        "-F", "file=@" + f, "-F", "model=whisper-1", "-F", "language=" + lang, "-F", "response_format=verbose_json", "-F", "timestamp_granularities[]=word"],
                       capture_output=True, text=True).stdout
    try: j = json.loads(r)
    except Exception: j = {}
    if "text" not in j: raise RuntimeError(f"transcription failed for segment {k + 1}: {r[:200]}")
    return dict(text=" ".join(j["text"].split()), words=[dict(word=w["word"], start=round(a + min(w["start"], d), 3), end=round(a + min(w["end"], d), 3)) for w in j.get("words", [])])

if __name__ == "__main__":
    WORK, SCRIPT = sys.argv[1], sys.argv[2]; LANG = sys.argv[3] if len(sys.argv) > 3 else "en"
    plan = json.load(open(WORK + "/plan.json")); wav = WORK + "/unsped.wav"
    starts = []; t = 0.0
    for _, a, b in plan: starts.append((t, b - a)); t += b - a
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(6) as ex:
        segs = list(ex.map(lambda k: transcribe(wav, starts[k][0], starts[k][1], LANG, tmp, k), range(len(plan))))
    json.dump(dict(text=" ".join(s["text"] for s in segs), words=[w for s in segs for w in s["words"]]), open(WORK + "/words.json", "w"), ensure_ascii=False)

    want = words(open(SCRIPT, encoding="utf-8").read())
    got = []                                                    # (word, segment number)
    for k, s in enumerate(segs, 1): got += [(w, k) for w in words(s["text"])]
    gw = [w for w, _ in got]
    seg_at = lambda j: got[min(j, len(got) - 1)][1] if got else 0
    fails = []; warns = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, want, gw, autojunk=False).get_opcodes():
        if tag == "equal": continue
        a, b = " ".join(want[i1:i2]), " ".join(gw[j1:j2]); where = f"segment {seg_at(j1)}"
        if tag == "delete": (fails if i2 - i1 >= 3 else warns).append(f"{where}: in the script but not heard: \"{a}\"")
        elif tag == "insert": (fails if j2 - j1 >= 3 else warns).append(f"{where}: heard but not in the script: \"{b}\"")
        else: (fails if max(i2 - i1, j2 - j1) >= 5 else warns).append(f"{where}: script \"{a}\" -> heard \"{b}\"")
    count = lambda ws: {g: n for g, n in ((g, sum(1 for i in range(len(ws) - 3) if " ".join(ws[i:i + 4]) == g)) for g in {" ".join(ws[i:i + 4]) for i in range(len(ws) - 3)})}
    cw, cg = count(want), count(gw)
    for g, n in sorted(cg.items()):
        if n > cw.get(g, 0) and n > 1:
            where = sorted({got[i][1] for i in range(len(gw) - 3) if " ".join(gw[i:i + 4]) == g})
            fails.append(f"segments {where}: \"{g}\" is heard {n} times, the script has it {cw.get(g, 0)} time(s)")

    json.dump(dict(segments=[s["text"] for s in segs], fails=fails, warnings=warns), open(WORK + "/content_check.json", "w"), ensure_ascii=False, indent=1)
    print(f"script {len(want)} words, heard {len(gw)} words in {len(segs)} segments")
    for k, s in enumerate(segs, 1): print(f"  [{k:2d}] {s['text']}")
    if warns:
        print(f"warnings ({len(warns)}), usually Whisper hearing a word differently:")
        for w in warns: print("   " + w)
    if fails:
        print(f"CONTENT FAIL ({len(fails)}):")
        for f in fails: print("   " + f)
        sys.exit(1)
    print("CONTENT PASS: every script sentence is there once, in order, and nothing else")
