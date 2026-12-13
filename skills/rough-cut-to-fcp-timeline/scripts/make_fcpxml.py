# Write a Final Cut Pro timeline (FCPXML 1.9) from speedplan.json. Clips point at the original files.
# Usage: python3 make_fcpxml.py WORK OUT.fcpxml PROJECT_NAME [EVENT_NAME] [REVIEW_SPEED]
#   REVIEW_SPEED  default 0: the plain layout, one project with the clips directly on its timeline.
#                 The 1.15x is already on every clip (clip_speed_plan.py, step 2), so nothing has to be reset before export.
#                 OPTIONAL, only when the user asks for a compound clip: make speedplan.json with OVERALL 1, then pass 1.15 here.
#                 The file then holds, in ONE event:
#                   - a compound clip "<PROJECT_NAME> Clip" with all the clips and their own speeds. All edits are made inside it.
#                   - ONE project "<PROJECT_NAME>": that compound clip sped up to REVIEW_SPEED, so the user can check it quickly.
#                 Before exporting, the user sets the compound clip back to Normal (100%) in Final Cut Pro.
# Only tested with 3840x2160 60 fps Rec.709 sources.
import json, sys, os, subprocess, urllib.parse
from fractions import Fraction as F
from xml.sax.saxutils import quoteattr as q
WORK,OUT,NAME=sys.argv[1:4]; EVENT=sys.argv[4] if len(sys.argv)>4 else NAME
REVIEW=F(sys.argv[5]) if len(sys.argv)>5 else F(0)
p=json.load(open(WORK+"/speedplan.json")); FPS=p["fps"]
assert REVIEW==0 or p.get("overall",1)==1, "this speedplan.json already has the overall speed-up on its clips; for the compound layout re-run clip_speed_plan.py with OVERALL 1"

assert not os.path.exists(OUT), "output exists; pick a new name, never overwrite"
def tm(x): x=F(x); return "0s" if x==0 else (f"{x.numerator}s" if x.denominator==1 else f"{x.numerator}/{x.denominator}s")
def probe(f): return json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,width,height","-of","json",f],capture_output=True,text=True).stdout)["streams"][0]
j=probe(p["clips"][0]["src"]); W,H=j["width"],j["height"]
res=[f'    <format id="r1" name="FFVideoFormat{W}x{H}p{FPS}" frameDuration="1/{FPS}s" width="{W}" height="{H}" colorSpace="1-1-1 (Rec. 709)"/>']; spine=[]; ids={}; t=0
for c in p["clips"]:
    f=c["src"]; name=os.path.splitext(os.path.basename(f))[0]
    if f not in ids:
        ids[f]=(f"r{len(ids)+2}",int(probe(f)["nb_frames"]))
        res.append(f'    <asset id="{ids[f][0]}" name={q(name)} start="0s" duration="{tm(F(ids[f][1],FPS))}" hasVideo="1" format="r1" hasAudio="1" audioSources="1" audioChannels="2" audioRate="48000">\n      <media-rep kind="original-media" src={q("file://"+urllib.parse.quote(f))}/>\n    </asset>')
    rid,A=ids[f]; sp=F(c["d"],c["N"])                       # speed = source frames / timeline frames
    if sp==1:
        spine.append(f'            <asset-clip ref="{rid}" name={q(name)} offset="{tm(F(t,FPS))}" start="{tm(F(c["s"],FPS))}" duration="{tm(F(c["N"],FPS))}" format="r1" tcFormat="NDF" audioRole="dialogue"/>')
    else:
        # timeMap: clip time (after the speed change) -> source time. start and duration are in clip time.
        # Everything in clip time must sit on whole frames, or Final Cut Pro adds stray one-frame clips at the end.
        S=round(F(c["s"])/sp); T=int(F(A)/sp)               # in-point and end of the map, in whole timeline frames
        spine.append(f'            <asset-clip ref="{rid}" name={q(name)} offset="{tm(F(t,FPS))}" start="{tm(F(S,FPS))}" duration="{tm(F(c["N"],FPS))}" format="r1" tcFormat="NDF" audioRole="dialogue">\n'
                     f'              <timeMap>\n                <timept time="0s" value="0s" interp="linear"/>\n                <timept time="{tm(F(T,FPS))}" value="{tm(F(T,FPS)*sp)}" interp="linear"/>\n              </timeMap>\n            </asset-clip>')
    t+=c["N"]
SEQ='format="r1" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k"'
if REVIEW==0:                                              # default layout: the clips directly on the project's timeline
    body=f'''      <project name={q(NAME)}>
        <sequence duration="{tm(F(t,FPS))}" {SEQ}>
          <spine>
{chr(10).join(spine)}
          </spine>
        </sequence>
      </project>'''
else:
    CID=f"r{len(ids)+2}"; CNAME=NAME+" Clip"; M=int(F(t)/REVIEW)   # review length in whole frames
    res.append(f'''    <media id="{CID}" name={q(CNAME)}>
      <sequence duration="{tm(F(t,FPS))}" {SEQ}>
        <spine>
{chr(10).join(spine)}
        </spine>
      </sequence>
    </media>''')
    body=f'''      <ref-clip ref="{CID}" name={q(CNAME)} duration="{tm(F(t,FPS))}"/>
      <project name={q(NAME)}>
        <sequence duration="{tm(F(M,FPS))}" {SEQ}>
          <spine>
            <ref-clip ref="{CID}" name={q(CNAME)} offset="0s" start="0s" duration="{tm(F(M,FPS))}">
              <timeMap>
                <timept time="0s" value="0s" interp="linear"/>
                <timept time="{tm(F(M,FPS))}" value="{tm(F(M,FPS)*REVIEW)}" interp="linear"/>
              </timeMap>
            </ref-clip>
          </spine>
        </sequence>
      </project>'''
open(OUT,"w").write(f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.9">
  <resources>
{chr(10).join(res)}
  </resources>
  <library>
    <event name={q(EVENT)}>
{body}
    </event>
  </library>
</fcpxml>
''')
print(len(p["clips"]),"clips,",t,"frames"+("" if REVIEW==0 else f"; compound clip in one project at {float(REVIEW):g}x = {int(F(t)/REVIEW)} frames"))
