# Checks that everything this skill needs is installed. Changes nothing, costs nothing (no API call).
# Usage: python3 check_setup.py
# Exit code 0 when every required item is there, 1 otherwise.
import os, platform, shutil, subprocess, sys

ok = True
def line(state, what, note=""):
    print(f"  [{state}] {what}" + (f"  ({note})" if note else ""))

def need(cond, what, fix):
    global ok
    if cond: line("ok", what)
    else: line("MISSING", what, fix); ok = False

def nice(cond, what, note):
    line("ok" if cond else "--", what, "" if cond else note)

print("Required")
need(platform.system() == "Darwin", "macOS", "Final Cut Pro and the h264_videotoolbox encoder are macOS only")
need(sys.version_info >= (3, 8), f"Python 3.8+ (found {platform.python_version()})", "install a newer python3")
for tool in ("ffmpeg", "ffprobe", "curl"):
    need(shutil.which(tool) is not None, tool, "brew install ffmpeg" if tool != "curl" else "comes with macOS")
if shutil.which("ffmpeg"):
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    need("h264_videotoolbox" in enc, "ffmpeg has the h264_videotoolbox encoder", "use a macOS build of ffmpeg, e.g. brew install ffmpeg")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-f", "lavfi", "-i", "anullsrc", "-t", "0.1", "-f", "null", "-"], capture_output=True, text=True)
    need(r.returncode == 0, "ffmpeg runs", (r.stderr.strip().splitlines() or ["unknown error"])[-1][:120])
need(bool(os.environ.get("OPENAI_API_KEY")), "OPENAI_API_KEY is set (value not shown)", 'export OPENAI_API_KEY="sk-..." in the shell that starts your agent')
need(os.path.isdir("/Applications/Final Cut Pro.app"), "Final Cut Pro in /Applications", "install Final Cut Pro from the Mac App Store")

print("Optional")
nice(shutil.which("xmllint") is not None, "xmllint (validates the timeline against Final Cut Pro's DTD)", "the schema check is skipped without it")

print("\nREADY" if ok else "\nNOT READY: fix the items marked MISSING")
sys.exit(0 if ok else 1)
