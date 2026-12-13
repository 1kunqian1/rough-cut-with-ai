# Check C: render a small proof video from speedplan.json (same cuts, same speeds), then check it.
#   sound   - every clip's audio sits where the plan says (loudness shape, within 0.05 s)
#   picture - every clip shows the source frames the plan says (5 sample frames per clip, middle value, within 2 frames)
# Words are NOT checked here: check_content.py compares the cut with the script before the speed change, and a clip whose
# sound and picture are in the planned place cannot have gained or lost words. Exit code 1 if a check fails.
# Usage: python3 proof.py WORK      (WORK holds speedplan.json, and in.wav from pace_measure.py)
import json, subprocess, sys, wave, array, math, os, re, difflib
WORK=sys.argv[1]; p=json.load(open(WORK+"/speedplan.json")); C=p["clips"]; FPS=p["fps"]; OUT=WORK+"/proof_720p.mp4"
if not os.path.exists(OUT) or os.path.getmtime(OUT)<os.path.getmtime(WORK+"/speedplan.json"):   # never reuse a proof made from an older plan
    if os.path.exists(OUT): os.remove(OUT)   # the stale proof is a temporary file in the work folder
    cmd=["ffmpeg","-nostdin","-v","error","-n"]; fc=[]; lab=""     # ONE ffmpeg command, concat filter (never "-c copy" joins)
    for n,c in enumerate(C):
        d=c["d"]/FPS; o=c["N"]/FPS; f=c["f"]
        cmd+=["-ss",f"{c['s']/FPS:.5f}","-t",f"{d+0.5:.4f}","-i",c["src"]]
        fc.append(f"[{n}:v]trim=0:{d:.5f},setpts=(PTS-STARTPTS)/{f:.6f},fps={FPS},trim=end_frame={c['N']},setpts=PTS-STARTPTS,scale=1280:720[v{n}];"
                  f"[{n}:a]atrim=0:{d:.5f},asetpts=PTS-STARTPTS,atempo={f:.6f},apad,atrim=0:{o:.5f},afade=t=in:d=0.02,afade=t=out:st={o-0.03:.4f}:d=0.03[a{n}]")
        lab+=f"[v{n}][a{n}]"
    fc.append(f"{lab}concat=n={len(C)}:v=1:a=1[v][a]")
    cmd+=["-filter_complex",";".join(fc),"-map","[v]","-map","[a]","-c:v","h264_videotoolbox","-b:v","8M","-pix_fmt","yuv420p","-r",str(FPS),"-c:a","aac","-b:a","192k","-movflags","+faststart",OUT]
    subprocess.run(cmd,check=True)
subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",OUT,"-vn","-ac","1","-ar","16000",WORK+"/proof.wav"],check=True)
def load(x):
    f=wave.open(x); return array.array('h',f.readframes(f.getnframes()))
def env(x,a,n,step): return [sum(abs(v) for v in x[int((a+k*step)*16000):int((a+(k+1)*step)*16000)]) for k in range(n)]
def gray(src,t,n):   # n consecutive frames from time t, 96x54 gray
    r=subprocess.run(["ffmpeg","-nostdin","-v","error","-ss",f"{t:.5f}","-i",src,"-frames:v",str(n),"-vf","scale=96:54,format=gray","-f","rawvideo","-"],capture_output=True).stdout
    return [r[k*5184:(k+1)*5184] for k in range(len(r)//5184)]
I=load(WORK+"/in.wav"); O=load(WORK+"/proof.wav"); print(f"length {len(O)/16000:.2f}s, planned {p['total']/FPS:.2f}s")
wA=wV=0
for c in C:
    n=int(c["N"]/FPS/.01); src=env(I,c["in_a"],n,.01*c["f"]); best=None
    for s in range(-30,31):
        if c["out_a"]+s*.01<0: continue
        e=env(O,c["out_a"]+s*.01,n,.01); cc=sum(x*y for x,y in zip(src,e))/(math.sqrt(sum(x*x for x in src)*sum(y*y for y in e))+1)
        if best is None or cc>best[0]: best=(cc,s*.01)
    W=9; offs=[]
    for k in sorted({max(1,c["N"]*q//6) for q in range(1,6)}):         # 5 sample frames across the clip; one frame alone is unreliable when the picture hardly moves
        pf=gray(OUT,c["out_a"]+(k-0.5)/FPS,1)[0]                       # seek half a frame early: returns exactly frame k
        want=c["s"]+k*c["f"]; first=round(want)-W                      # source frame numbers
        sf=gray(c["src"],(first-0.5)/FPS,2*W+1); dif=[sum(abs(a-b) for a,b in zip(pf,x))/5184 for x in sf]; j=dif.index(min(dif))
        offs.append(((first+j)-want)/FPS/c["f"])
    voff=sorted(offs)[len(offs)//2]; wA=max(wA,abs(best[1])); wV=max(wV,abs(voff))   # the middle value of the samples
    print(f"clip {c['take']:2d} {100*c['f']:5.1f}%  sound {best[1]:+.2f}s (match {best[0]:.2f})  picture {voff:+.3f}s")
print("SOUND","PASS" if wA<=0.05 else "FAIL",f"(worst {wA:.2f}s)   PICTURE","PASS" if wV<=2.01/FPS else "FAIL",f"(worst {wV:.3f}s)")
if wA>0.05 or wV>2.01/FPS: sys.exit(1)
