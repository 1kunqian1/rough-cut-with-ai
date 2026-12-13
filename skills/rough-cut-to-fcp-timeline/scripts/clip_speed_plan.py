# Step 2.3: one speed per segment of the plan. Reads the cut plan and (for speed) the pieces measured by pace_measure.py.
# A segment is one row of the plan. One clip can give several segments; each gets its own speed
# In speedplan.json "take" is the segment's position, "clip" the clip number.
# Two steps:
#   1. pace step: each segment gets TARGET_RATE / its measured rate, kept between 0.95 and MAX_SPEED
#   2. overall step: every segment's speed from step 1 is multiplied by OVERALL (default 1.15), so the clips themselves
#      carry the final speed. No compound clip is needed. Pass OVERALL 1 for the backup compound-clip layout
#      (make_fcpxml.py then puts the 1.15x on the compound clip instead).
# Usage: python3 clip_speed_plan.py WORK PLAN_JSON FILES_TXT [TARGET_RATE] [MAX_SPEED] [OVERALL]
#   WORK         folder that holds units.json (from pace_measure.py); speedplan.json is written here
#   PLAN_JSON    cut plan: [[clip_no, start_s, end_s], ...] in script order
#   FILES_TXT    one source clip path per line, clip_no 1 = line 1
#   TARGET_RATE  syllables per second of actual speech, default 4.6. Pass 0 for "no speed change" (all clips 100%).
#   MAX_SPEED    highest speed allowed in step 1, default 1.35 (lowest is always 0.95)
#   OVERALL      step 2, default 1.15. Final speed = step-1 speed x OVERALL (so 1.0925 to 1.5525 with the defaults)
import json, sys, subprocess
WORK,PLAN,FILES=sys.argv[1:4]; TARGET=float(sys.argv[4]) if len(sys.argv)>4 else 4.6; FMAX=float(sys.argv[5]) if len(sys.argv)>5 else 1.35; FMIN=0.95; OVERALL=float(sys.argv[6]) if len(sys.argv)>6 else 1.15
plan=json.load(open(PLAN)); files=[l.rstrip("\n") for l in open(FILES) if l.strip()]
num,den=json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=r_frame_rate","-of","json",files[plan[0][0]-1]],capture_output=True,text=True).stdout)["streams"][0]["r_frame_rate"].split("/")
assert den=="1", "only whole-number frame rates are supported"; FPS=int(num)
P=json.load(open(WORK+"/units.json"))["pieces"] if TARGET else []
out=[]; t=tin=0
for k,(i,a,b) in enumerate(plan,1):
    s=round(a*FPS); d=round(b*FPS)-s                       # source in-point and length, whole frames
    if TARGET:
        sp=[p for p in P if p["take"]==k and p["kind"]=="speech"]
        syl=sum(p["syl"] for p in sp); voiced=sum(p["voiced"] for p in sp); text=" ".join(p["text"] for p in sp)
        rate=syl/voiced if syl and voiced>0 else 0
        fp=min(FMAX,max(FMIN,TARGET/rate)) if rate else 1.0    # step 1. Nothing measurable in this segment: 100%
    else: rate=0; text=""; fp=1.0
    N=round(d/(fp*OVERALL))                                # step 2 included. Timeline length, whole frames; exact speed = d/N
    out.append(dict(take=k,clip=i,src=files[i-1],s=s,d=d,N=N,f=d/N,pace_f=fp,rate=rate,in_a=tin/FPS,out_a=t/FPS,text=text)); t+=N; tin+=d
json.dump(dict(fps=FPS,target=TARGET,overall=OVERALL,clips=out,total=t),open(WORK+"/speedplan.json","w"),ensure_ascii=False,indent=1)
for c in out: print(f"clip {c['take']:2d} rate {c['rate']:.2f} -> step 1 {100*c['pace_f']:5.1f}% -> {c['rate']*c['pace_f']:.2f} -> final {100*c['f']:5.1f}%  {c['d']:4d}f -> {c['N']:4d}f  {c['text'][:44]}")
print(f"total {t} frames = {t/FPS:.2f}s (before {tin/FPS:.2f}s)")
if TARGET:
    r=[c["rate"]*c["pace_f"] for c in out if c["rate"]]; cap=[c["take"] for c in out if c["rate"] and abs(c["rate"]*c["pace_f"]-TARGET)>0.05]
    print(f"pace after step 1: {min(r):.2f} to {max(r):.2f} syllables per second (target {TARGET}); before: {min(c['rate'] for c in out if c['rate']):.2f} to {max(c['rate'] for c in out):.2f}")
    print("segments that could not reach the target because of the speed limits:", cap if cap else "none")
print(f"step 2: every speed x {OVERALL:g}; final speeds {100*min(c['f'] for c in out):.1f}% to {100*max(c['f'] for c in out):.1f}%"+("" if TARGET==0 else f", final pace about {TARGET*OVERALL:.2f} syllables per second"))
print("segments:", len(out), "= rows in the cut plan:", len(plan), "(the speed change adds no cut)")
