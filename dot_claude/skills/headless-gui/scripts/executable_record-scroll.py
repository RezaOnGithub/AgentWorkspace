#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.64.1"]
# ///
"""Record a real browser window while its page scrolls from top to bottom, evenly, at 60 frames a second.

Usage: record-scroll.py URL OUT.nut [--speed 480] [--ramp 1] [--hold 1] [--slow 6]

Without a GPU a browser cannot draw a busy page 60 times a second. So the page is scrolled in steps, one per frame of
the result. Each step waits until the browser has drawn it and stays for --slow/60 s; the result gets the last picture
taken before the next step. A heavy page takes longer to record, but does not stutter.
Use it for pages that depend on the scroll position only (CSS scroll-driven animations, sticky layouts, reveals).
Whatever runs on a clock (videos, timed CSS animations) comes out at least --slow times too fast.
Only the document itself is scrolled, not a scrolling element inside it.

--speed  pixels per second in the result; a multiple of 60 gives the same whole number of pixels every frame
--ramp   seconds to speed up and slow down     --hold  seconds of standstill at each end
Then: encode.sh OUT.nut OUT.mp4
"""
import argparse, glob, math, os, shutil, signal, subprocess, sys, tempfile
BROWSERS = os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.expanduser("~/.local/share/ms-playwright"))
from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("url"); p.add_argument("output")
p.add_argument("--speed", type=float, default=480); p.add_argument("--ramp", type=float, default=1)
p.add_argument("--hold", type=float, default=1); p.add_argument("--slow", type=float, default=6)
a = p.parse_args()
if a.speed <= 0 or a.ramp <= 0 or a.hold < 0 or a.slow < 4:
    p.error("--speed and --ramp must be above 0, --hold at least 0, --slow at least 4")
FPS, GRAB = 60, 30                                    # frames a second of the result, and of the capture
here = os.path.dirname(os.path.realpath(__file__))
home = os.environ.get("HG_HOME") or os.path.expanduser("~/.local/share/headless-gui")
display = os.environ["DISPLAY"] = os.environ.get("HG_DISPLAY") or ":99"
out = os.path.abspath(a.output); raw = out + ".takes.nut"
os.makedirs(os.path.dirname(out), exist_ok=True); os.makedirs(home, exist_ok=True)
signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))                   # so that the clean-up below runs
# A window on screen needs the full Chromium; the headless shell of playwright-screenshot has none.
own = glob.glob(os.path.join(BROWSERS, "chromium-*", "chrome-linux*", "chrome"))
chrome = next(filter(None, [*sorted(own)[-1:], os.environ.get("CHROME_PATH"), shutil.which("google-chrome"),
                            shutil.which("chromium")]), None)
if not chrome:
    sys.exit(f"no full Chromium in {BROWSERS} or on PATH:\n"
             f"  PLAYWRIGHT_BROWSERS_PATH={BROWSERS} uvx playwright@1.64.1 install chromium")
subprocess.run([os.path.join(here, "display.sh"), "start"], check=True)
size = subprocess.run("xdpyinfo | awk '/dimensions:/{print $2}'", shell=True, capture_output=True, text=True).stdout
size = size.strip().replace("x", ",")

# Scrolls through the positions. A step lasts `stay` ms, or longer where the page is slow to draw: three times what the
# next two animation frames took, because the picture reaches the screen some time after them.
# Returns when each step was applied, in ms since the epoch: the clock of the capture's time stamps.
SCROLL = """async ([positions, stay]) => {
  const frame = () => new Promise(requestAnimationFrame), applied = [];
  await frame();
  for (const top of positions) {
    const t = Date.now();
    applied.push(t); scrollTo({top, behavior: 'instant'});
    await frame(); await frame();
    const until = t + Math.max(stay, 3 * (Date.now() - t));
    while (Date.now() < until) await frame();
  }
  return applied;
}"""
rec = None
try:
    with tempfile.TemporaryDirectory(dir=home, ignore_cleanup_errors=True) as profile, sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            profile, headless=False, executable_path=chrome, no_viewport=True, ignore_default_args=["--enable-automation"],
            args=["--window-position=0,0", f"--window-size={size}", "--test-type", "--no-first-run", "--no-sandbox"])
        page = ctx.pages[0]
        answer = page.goto(a.url)
        if answer and not answer.ok:                  # None for file: URLs
            sys.exit(f"{a.url}: HTTP {answer.status}")
        page.evaluate("document.fonts.ready.then(() => 0)")
        end = page.evaluate("document.documentElement.scrollHeight - innerHeight")
        if end <= 0:
            sys.exit("this document does not scroll (scrolling elements inside a page are not supported)")
        if end <= a.speed * a.ramp:
            sys.exit(f"the page scrolls only {end} px: lower --speed or --ramp")
        page.evaluate("document.activeElement?.blur()")
        page.bring_to_front()
        page.wait_for_timeout(1500)                   # first paint
        wid = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--class", "chrom"], text=True).split()[-1]
        dur = end / a.speed + a.ramp                  # seconds of scrolling in the result

        def pos(t):
            if t >= dur: return end
            if t < a.ramp: return a.speed * t * t / 2 / a.ramp
            return a.speed * (t - a.ramp / 2) if t < dur - a.ramp else end - a.speed * (dur - t) ** 2 / 2 / a.ramp
        steps = [pos(i / FPS) for i in range(math.ceil(dur * FPS) + 1)]
        print(f"{end} px in {dur:.1f} s; recording takes at least {len(steps) * a.slow / FPS:.0f} s", flush=True)
        rec = subprocess.Popen(                       # -copyts keeps the wall-clock time stamps
            ["ffmpeg", "-v", "error", "-xerror", "-y", "-copyts", "-thread_queue_size", "512", "-f", "x11grab",
             "-framerate", str(GRAB), "-draw_mouse", "0", "-window_id", wid, "-i", display, "-fps_mode", "passthrough",
             "-enc_time_base", "demux", "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", raw], stdin=subprocess.PIPE)
        page.wait_for_timeout(1000)
        applied = []
        for i in range(0, len(steps), FPS):           # in pieces, to notice a dead capture
            if rec.poll() is not None:
                sys.exit("the capture failed")
            applied += page.evaluate(SCROLL, [steps[i:i + FPS], a.slow / FPS * 1000])
        page.wait_for_timeout(200)
        if rec.poll() is not None:
            sys.exit("the capture failed")
        rec.communicate(b"q")
        ctx.close()

    grabbed = [float(x.strip(",")) * 1000 for x in subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "packet=pts_time", "-of", "csv=p=0", raw], text=True).split()]
    keep, late, n = [], 0, 0
    for i, t in enumerate(applied):                   # the last capture that began before the next step
        until = applied[i + 1] - 5 if i + 1 < len(applied) else math.inf
        while n + 1 < len(grabbed) and grabbed[n + 1] < until:
            n += 1
        late += grabbed[n] - t < 1000 / GRAB or (bool(keep) and keep[-1] == n)
        keep.append(n)
    md5 = [l.split(",")[-1] for l in subprocess.check_output(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", raw, "-fps_mode", "passthrough", "-f", "framemd5", "-"],
        text=True).splitlines() if l[0] != "#"]
    still = sum(md5[k] == md5[l] and round(y) != round(z) for k, l, y, z in zip(keep, keep[1:], steps, steps[1:]))
    keep = sorted(set(keep))
    hold = round(a.hold * FPS)
    with tempfile.NamedTemporaryFile("w", dir=home, suffix=".filter") as script:
        script.write("select='" + "+".join(f"eq(n,{k})" for k in keep) + f"',setpts=N/({FPS}*TB),fps={FPS},"
                     f"tpad=start={hold}:start_mode=clone:stop={hold}:stop_mode=clone")
        script.flush()
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", raw, "-filter_script:v", script.name, "-r", str(FPS),
                        "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", out], check=True)
    print(f"{out}: {len(keep) + 2 * hold} frames from {len(steps)} scroll steps, {late} captured too early, "
          f"{still} without a change in the picture")
    if late or still:
        sys.exit("WARNING: those steps may stutter (unless the page is blank there). Is something else using the CPU? "
                 "Try again, or raise --slow")
finally:
    if rec and rec.poll() is None:
        rec.terminate(); rec.wait()
    if os.path.exists(raw):
        os.remove(raw)
