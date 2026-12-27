#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.64.1"]
# ///
"""Record a real browser window while its page scrolls from top to bottom, evenly, at 60 frames a second.

Usage: record-scroll.py URL OUT.nut [--speed 480] [--ramp 1] [--hold 1] [--slow 6]

Without a GPU a browser cannot draw a busy page 60 times a second. So the page is scrolled in steps, one per frame of
the result, --slow times slower than it will play; each step is captured three times and the settled one is kept.
Use it for pages that depend on the scroll position only (CSS scroll-driven animations, sticky layouts, reveals).
Whatever runs on a clock (videos, timed CSS animations) comes out --slow times too fast.

--speed  pixels per second in the result; a multiple of 60 gives the same whole number of pixels every frame
--ramp   seconds to speed up and slow down     --hold  seconds of standstill at each end
Then: encode.sh OUT.nut OUT.mp4
"""
import argparse, glob, os, shutil, subprocess, sys, tempfile
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.expanduser("~/.local/share/ms-playwright"))
from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("url"); p.add_argument("output")
p.add_argument("--speed", type=float, default=480); p.add_argument("--ramp", type=float, default=1)
p.add_argument("--hold", type=float, default=1); p.add_argument("--slow", type=int, default=6)
a = p.parse_args()
FPS, TAKES = 60, 3                                    # of the result; captures of each step
if a.slow < 2 or FPS % a.slow:
    sys.exit("--slow must divide 60: 2, 3, 4, 5, 6, 10, ...")
here = os.path.dirname(os.path.realpath(__file__))
display = os.environ.get("HG_DISPLAY", ":99")
os.environ["DISPLAY"] = display
out = os.path.abspath(a.output); raw = out + ".takes.nut"
# A window on screen needs the full Chromium; the headless shell of playwright-screenshot has none.
own = glob.glob(os.path.join(os.environ["PLAYWRIGHT_BROWSERS_PATH"], "chromium-*", "chrome-linux*", "chrome"))
chrome = next(filter(None, [*sorted(own)[-1:], os.environ.get("CHROME_PATH"), shutil.which("google-chrome"),
                            shutil.which("chromium")]), None)
if not chrome:
    sys.exit("no full Chromium: uvx playwright@1.64.1 install chromium")
subprocess.run([os.path.join(here, "display.sh"), "start"], check=True)
size = subprocess.run("xdpyinfo | awk '/dimensions:/{print $2}'", shell=True, capture_output=True, text=True).stdout
size = size.strip().replace("x", ",")

SCROLL = """([speed, ramp, dur, end, rate]) => new Promise(done => {
  let t0;
  const pos = t => t <= 0 ? 0 : t < ramp ? speed * t * t / 2 / ramp : t < dur - ramp ? speed * (t - ramp / 2)
                 : t < dur ? end - speed * (dur - t) ** 2 / 2 / ramp : end;
  const frame = now => {
    t0 ??= now;
    const t = Math.floor((now - t0) / 1000 * rate + 1e-6) / rate;       // hold each position for 1/rate s
    scrollTo({top: pos(t), behavior: 'instant'});
    t < dur ? requestAnimationFrame(frame) : done();
  };
  requestAnimationFrame(frame);
})"""

with tempfile.TemporaryDirectory() as profile, sync_playwright() as pw:
    ctx = pw.chromium.launch_persistent_context(
        profile, headless=False, executable_path=chrome, no_viewport=True, ignore_default_args=["--enable-automation"],
        args=["--window-position=0,0", f"--window-size={size}", "--test-type", "--no-first-run", "--no-sandbox"])
    page = ctx.pages[0]
    page.goto(a.url)
    page.evaluate("document.fonts.ready.then(() => 0)")
    end = page.evaluate("document.documentElement.scrollHeight - innerHeight")
    if end <= a.speed * a.ramp:
        ctx.close(); sys.exit(f"the page scrolls only {end} px: lower --speed or --ramp")
    page.evaluate("document.activeElement?.blur()")
    page.bring_to_front()
    page.wait_for_timeout(1500)                       # fonts, first paint
    wid = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--class", "chrom"], text=True).split()[-1]
    dur = end / a.speed + a.ramp                      # seconds in the result
    secs = (dur + 2 * a.hold + .5) * a.slow
    print(f"{end} px in {dur:.1f} s; recording takes {secs:.0f} s", flush=True)
    rec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-thread_queue_size", "512", "-f", "x11grab", "-framerate",
         str(FPS // a.slow * TAKES), "-draw_mouse", "0", "-window_id", wid, "-i", display, "-t", str(secs),
         "-fps_mode", "passthrough", "-enc_time_base", "demux", "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", raw])
    page.wait_for_timeout(a.hold * a.slow * 1000)
    page.evaluate(SCROLL, [a.speed / a.slow, a.ramp * a.slow, dur * a.slow, end, FPS // a.slow])
    if rec.wait():
        sys.exit("ffmpeg failed")
    ctx.close()

# Which of the three takes is the settled one? The one that most often equals both its neighbours: the first take of a
# step can show the page scrolled but its scroll-driven animations one frame behind, the last can be the next step.
md5 = [l.split(",")[-1] for l in subprocess.check_output(
    ["ffmpeg", "-v", "error", "-nostdin", "-i", raw, "-fps_mode", "passthrough", "-f", "framemd5", "-"],
    text=True).splitlines() if l[0] != "#"]
score = [sum(md5[i - 1] == md5[i] == md5[i + 1] for i in range(k + TAKES, len(md5) - 1, TAKES)) for k in range(TAKES)]
best = score.index(max(score))
subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", raw, "-vf",
                f"select=eq(mod(n\\,{TAKES})\\,{best}),setpts=N/({FPS}*TB)", "-r", str(FPS),
                "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", out], check=True)
os.remove(raw)
print(f"{out}  (take {best + 1} of each {TAKES}; steady takes {score})")
