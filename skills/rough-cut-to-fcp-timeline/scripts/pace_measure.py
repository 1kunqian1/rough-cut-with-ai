# Cut a talking-head video into "speech" pieces and "pause" pieces, and measure each one.
# Usage: python3 pace_measure.py VIDEO WORK [PLAN_JSON FILES_TXT]
#   VIDEO      the cut to adjust (never changed). With PLAN + FILES it may be sound only (unsped.wav from render_plan_audio.py)
#   WORK       scratch folder for wav / transcript / units.json
#   PLAN_JSON  optional: the cut plan from the last take cut workflow, [[clip_no, start, end], ...]
#   FILES_TXT  optional: one source clip path per line, clip_no 1 = line 1
# With PLAN + FILES the render later reads the original clips (best quality), and a change of
# the clip's parent folder counts as a chapter change.
# Without them the whole VIDEO is one take and the render reads VIDEO itself.
# "take" in units.json is the segment's POSITION in the plan (1, 2, 3...), not the clip number, so one clip can give
# several segments. "clip" holds the clip number.
# Needs OPENAI_API_KEY in the environment (word timestamps from whisper-1).
import json, re, subprocess, sys, os, difflib
REL=13       # silence threshold = average level of the file minus this many dB (same rule as the Jeff Su analysis)
MINP=0.18    # a silence this long (s) is a pause piece; shorter ones stay inside the speech
MINSYL=14    # speech pieces with fewer syllables share one speed with a neighbour (too short to measure alone)
SPECIAL={"ai":2,"dm":2,"paypal":2,"ok":2,"okay":2,"i'm":1,"i'll":1,"i've":1,"you'll":1,"it's":1,"that's":1,"here's":1,"there's":1,"don't":1,"didn't":2,"isn't":2,"can't":1,"every":2,"everything":3,"actually":3,"especially":4,"business":2,"different":2}
MARK=re.compile(r"^(tip|step|number|rule|part|first|second|third|fourth|fifth|sixth|seventh|eighth|next|finally|moving on|lastly|one|two|three|four|five|six)\b",re.I)
FILLER=re.compile(r"^((ok|okay|so|alright|all right|now|and|then)\W+)+",re.I)
def syl(w):
    w=re.sub(r"[^a-z0-9']","",w.lower())
    if not w: return 0
    if w in SPECIAL: return SPECIAL[w]
    if w.isdigit(): return max(1,len(w))
    w=re.sub(r"'s$|'","",w); n=len(re.findall(r"[aeiouy]+",w))
    if w.endswith("e") and not w.endswith(("le","ee","ie")) and n>1: n-=1
    if w.endswith("ed") and not w.endswith(("ted","ded")) and n>1: n-=1
    if w.endswith("es") and not re.search(r"(s|x|z|ch|sh|c|g)es$",w) and n>1: n-=1
    return max(1,n)
def level(wav):
    out=subprocess.run(["ffmpeg","-nostdin","-v","info","-i",wav,"-af","astats=metadata=0","-f","null","-"],capture_output=True,text=True).stderr
    return float(re.findall(r"RMS level dB: (-?[\d.]+)",out)[-1])
def silences(wav,thr=None,d=0.10):
    if thr is None: thr=level(wav)-REL
    out=subprocess.run(["ffmpeg","-nostdin","-v","info","-i",wav,"-af",f"silencedetect=noise={thr:.1f}dB:d={d}","-f","null","-"],capture_output=True,text=True).stderr
    ss=[float(x) for x in re.findall(r"silence_start: ([\d.]+)",out)]; se=[float(x) for x in re.findall(r"silence_end: ([\d.]+)",out)]
    if len(ss)>len(se): se.append(1e9)       # file ends in silence
    return list(zip(ss,se))
def silence_in(sil,a,b): return sum(max(0,min(b,e)-max(a,s)) for s,e in sil)
def punctuation(d):
    """Punctuation mark after each word ('' if none), from whisper's punctuated text."""
    words=d["words"]; toks=d["text"].split(); norm=lambda s:re.sub(r"[^a-z0-9]","",s.lower()); punct=[""]*len(words)
    for t,i1,i2,j1,j2 in difflib.SequenceMatcher(None,[norm(w["word"]) for w in words],[norm(t) for t in toks],autojunk=False).get_opcodes():
        if t=="equal":
            for k in range(i2-i1):
                m=re.search(r"[.?!,;:]+[\"')]*$",toks[j1+k]); punct[i1+k]=m.group(0)[0] if m else ""
    return punct
def boundary_class(words,punct,i):
    """What kind of boundary follows word i: none / comma / sentence / step."""
    nxt=FILLER.sub(""," ".join(w["word"] for w in words[i+1:i+5]))
    if MARK.match(nxt) and punct[i]: return "step"
    if punct[i] and punct[i] in ".?!": return "sentence"
    if punct[i]: return "comma"
    return "none"
if __name__=="__main__":
    VIDEO,WORK=sys.argv[1],sys.argv[2]; os.makedirs(WORK,exist_ok=True)
    wav=WORK+"/in.wav"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",VIDEO,"-vn","-ac","1","-ar","16000",wav],check=True)
    if not os.path.exists(WORK+"/words.json"):
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",wav,"-b:a","64k",WORK+"/in.mp3"],check=True)
        subprocess.run(["curl","-s","--max-time","300","https://api.openai.com/v1/audio/transcriptions","-H","Authorization: Bearer "+os.environ["OPENAI_API_KEY"],"-F","file=@"+WORK+"/in.mp3","-F","model=whisper-1","-F","language=en","-F","response_format=verbose_json","-F","timestamp_granularities[]=word","-o",WORK+"/words.json"],check=True)
    d=json.load(open(WORK+"/words.json")); words=d["words"]; punct=punctuation(d)
    pj=json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=r_frame_rate:format=duration","-of","json",VIDEO],capture_output=True,text=True).stdout)
    total=float(pj["format"]["duration"])
    if not pj.get("streams"):                           # sound-only input: take the frame rate from the first source clip
        first=[l.rstrip("\n") for l in open(sys.argv[4]) if l.strip()][json.load(open(sys.argv[3]))[0][0]-1]
        pj=json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=r_frame_rate","-of","json",first],capture_output=True,text=True).stdout)
    num,den=pj["streams"][0]["r_frame_rate"].split("/"); fps=float(num)/float(den)
    if len(sys.argv)>4:
        plan=json.load(open(sys.argv[3])); files=[l.rstrip("\n") for l in open(sys.argv[4]) if l.strip()]
        takes=[]; t=0
        for k,(i,a,b) in enumerate(plan,1): takes.append(dict(take=k,clip=i,src=files[i-1],src_a=a,t0=t,t1=t+b-a,chapter=os.path.basename(os.path.dirname(files[i-1])))); t+=b-a
    else: takes=[dict(take=1,src=VIDEO,src_a=0.0,t0=0.0,t1=total,chapter="")]
    sil=silences(wav); pieces=[]; gid=0
    for tk in takes:
        a,b=tk["t0"],tk["t1"]; cuts=[]
        for x,y in sil:
            x,y=max(x,a),min(y,b)
            if y-x<=0.03: continue
            edge=(x<=a+0.02) or (y>=b-0.02)            # silence at the start or end of the take
            if edge or y-x>=MINP: cuts.append((x,y))
        ps=[]; t=a
        for x,y in cuts:
            if x>t+0.05: ps.append(dict(kind="speech",a=t,b=x))
            elif ps and ps[-1]["kind"]=="pause": x=ps.pop()["a"]      # two silences with nothing between: one pause
            else: x=t
            ps.append(dict(kind="pause",a=x,b=y)); t=y
        if b>t+0.05: ps.append(dict(kind="speech",a=t,b=b))
        elif ps and ps[-1]["kind"]=="pause": ps[-1]["b"]=b
        sp=[p for p in ps if p["kind"]=="speech"]
        for p in sp: p["w"]=[]
        for wi,w in enumerate(words):                    # every word goes to the nearest speech piece of its take
            m=(w["start"]+w["end"])/2
            if a<=m<b and sp: min(sp,key=lambda p:0 if p["a"]<=m<p["b"] else min(abs(m-p["a"]),abs(m-p["b"])))["w"].append(wi)
        for p in sp:
            p["syl"]=sum(syl(words[i]["word"]) for i in p["w"]); p["voiced"]=(p["b"]-p["a"])-silence_in(sil,p["a"],p["b"]); p["text"]=" ".join(words[i]["word"] for i in p["w"])
        groups=[[p] for p in sp]                         # speech pieces too short to measure share a speed
        while len(groups)>1 and min(sum(p["syl"] for p in g) for g in groups)<MINSYL:
            S=[sum(p["syl"] for p in g) for g in groups]; k=S.index(min(S))
            j=k-1 if k==len(groups)-1 or (k>0 and S[k-1]<=S[k+1]) else k+1
            lo,hi=min(j,k),max(j,k); groups[lo]+=groups[hi]; del groups[hi]
        for g in groups:
            gid+=1; r=sum(p["syl"] for p in g)/max(0.05,sum(p["voiced"] for p in g))
            for p in g: p["group"]=gid; p["rate"]=r
        for n,p in enumerate(ps):
            p.update(take=tk["take"],chapter=tk["chapter"],src=tk["src"],src_a=tk["src_a"]+p["a"]-a,src_b=tk["src_a"]+p["b"]-a)
            if p["kind"]=="pause":
                prev=[q for q in ps[:n] if q["kind"]=="speech" and q["w"]]
                p["pos"]="head" if n==0 else ("tail" if n==len(ps)-1 else "inside")
                p["cls"]=boundary_class(words,punct,prev[-1]["w"][-1]) if prev else None
        pieces+=ps
    # a pause between two takes = tail of one take + head of the next; it takes its class from the last word before it
    for n,p in enumerate(pieces):
        if p["kind"]=="pause" and p["pos"]=="head":
            prev=[q for q in pieces[:n] if q["kind"]=="speech" and q["w"]]
            p["cls"]=boundary_class(words,punct,prev[-1]["w"][-1]) if prev else "start"
            if prev and prev[-1]["chapter"]!=p["chapter"]: p["cls"]="chapter"
    for n,p in enumerate(pieces):
        if p["kind"]=="pause" and p["pos"]=="tail":
            nx=pieces[n+1] if n+1<len(pieces) else None
            if nx is None: p["cls"]="end"
            elif nx["kind"]=="pause": p["cls"]=nx["cls"]
            elif nx["chapter"]!=p["chapter"]: p["cls"]="chapter"
    for p in pieces: p.pop("w",None)
    json.dump(dict(fps=fps,video=VIDEO,pieces=pieces),open(WORK+"/units.json","w"),ensure_ascii=False,indent=1)
    sp=[p for p in pieces if p["kind"]=="speech"]; S=sum(p["syl"] for p in sp); V=sum(p["voiced"] for p in sp)
    print(f"{len(words)} words, {S} syllables, {total:.1f}s -> {len(words)/total*60:.0f} wpm (whisper word count), pauses {100*silence_in(sil,0,total)/total:.0f}% of the time")
    print(f"speaking rate (syllables per second of actual speech): overall {S/V:.2f}, slowest group {min(p['rate'] for p in sp):.2f}, fastest {max(p['rate'] for p in sp):.2f}")
    for p in pieces:
        if p["kind"]=="speech": print(f"take {p['take']:<2} {p['a']:6.2f}-{p['b']:6.2f} speech g{p['group']:<2} syl {p['syl']:2d} rate {p['rate']:.2f}  {p['text'][:56]}")
        else: print(f"take {p['take']:<2} {p['a']:6.2f}-{p['b']:6.2f} pause  {p['b']-p['a']:.2f}s  {p['pos']:6s} {p['cls']}")
