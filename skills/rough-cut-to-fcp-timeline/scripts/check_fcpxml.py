# Check D: read the timeline file back and compare every clip with speedplan.json; validate against FCP's own DTD.
# Usage: python3 check_fcpxml.py WORK FILE.fcpxml
import sys, json, os, urllib.parse, subprocess, shutil, tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction as F
WORK,X=sys.argv[1:3]; t=lambda s:F(s[:-1])
p=json.load(open(WORK+"/speedplan.json")); FPS=p["fps"]; r=ET.parse(X).getroot()
assets={a.get("id"):urllib.parse.unquote(a.find("media-rep").get("src")[7:]) for a in r.iter("asset")}
clips=list(r.iter("asset-clip")); off=F(0); bad=0; worst=F(0)
assert len(clips)==len(p["clips"]), "clip count differs"
for c,x in zip(p["clips"],clips):
    m=x.find("timeMap"); sp=F(1)
    if m is not None: pts=m.findall("timept"); sp=t(pts[1].get("value"))/t(pts[1].get("time"))
    shift=abs(t(x.get("start"))*sp-F(c["s"],FPS)); worst=max(worst,shift)
    ok=(assets[x.get("ref")]==c["src"] and os.path.exists(c["src"]) and t(x.get("offset"))==off and t(x.get("duration"))==F(c["N"],FPS) and sp==F(c["d"],c["N"])
        and all((t(x.get(k))*FPS).denominator==1 for k in ("offset","start","duration")) and shift<=F(1,FPS))
    if not ok: bad+=1; print("MISMATCH clip",c["take"])
    off+=t(x.get("duration"))
refs=[x for pr in r.iter("project") for x in pr.iter("ref-clip")]   # compound layout: one project that plays the compound clip sped up
if refs:
    med={m.get("id") for m in r.iter("media")}; total=F(p["total"],FPS); okc=len(med)==1 and len(refs)==1 and refs[0].get("ref") in med
    m2=refs[0].find("timeMap") if okc else None
    if m2 is not None:
        pts=m2.findall("timept"); dur=t(refs[0].get("duration"))
        okc=t(pts[1].get("time"))==dur and t(pts[1].get("value"))<=total and (dur*FPS).denominator==1 and total-t(pts[1].get("value"))<F(2,FPS)
        print(f"compound clip: {float(total):.2f}s inside; the project plays it at {float(t(pts[1].get('value'))/t(pts[1].get('time'))):g}x = {float(dur):.2f}s")
    else: okc=False
    if not okc: bad+=1; print("MISMATCH compound clip layout")
print(f"{len(clips)} clips; mismatches {bad}; worst in-point shift {float(worst):.4f}s; total {float(off):.2f}s (plan {p['total']/FPS:.2f}s)")
dtd="/Applications/Final Cut Pro.app/Contents/Frameworks/Interchange.framework/Versions/A/Resources/FCPXMLv1_9.dtd"
if os.path.exists(dtd):   # xmllint cannot read a DTD whose path has spaces: validate copies in a temp folder
    d=tempfile.mkdtemp(); shutil.copy(dtd,d+"/f.dtd"); shutil.copy(X,d+"/t.fcpxml")
    v=subprocess.run(["xmllint","--noout","--dtdvalid",d+"/f.dtd",d+"/t.fcpxml"],capture_output=True,text=True); shutil.rmtree(d)
    print("DTD VALID" if v.returncode==0 else "DTD INVALID\n"+v.stderr); bad+=v.returncode!=0
else: print("DTD not found, schema check skipped")
print("PASS" if not bad else "FAIL")
