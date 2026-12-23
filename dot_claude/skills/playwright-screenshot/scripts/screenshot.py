# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.64.1"]
# ///
"""Headless Playwright screenshot. Run it with `uv run`.

Usage: screenshot.py URL OUT.png [--width N] [--height N] [--full-page]
       [--selector CSS] [--wait-ms N] [--wait-for-selector CSS] [--dark]
"""
import argparse, glob, os, shutil, sys, time
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH",
                      os.path.expanduser("~/.local/share/ms-playwright"))
from playwright.sync_api import sync_playwright

p = argparse.ArgumentParser()
p.add_argument("url")
p.add_argument("output")
p.add_argument("--width", type=int, default=1280)
p.add_argument("--height", type=int, default=800)
p.add_argument("--full-page", action="store_true")
p.add_argument("--selector", help="screenshot only this element")
p.add_argument("--wait-ms", type=int, default=0, help="extra sleep after load")
p.add_argument("--wait-for-selector", help="wait until this selector is visible")
p.add_argument("--dark", action="store_true", help="prefers-color-scheme: dark")
p.add_argument("--timeout-ms", type=int, default=30000)
a = p.parse_args()

out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
t0 = time.time()
with sync_playwright() as pw:
    # --disable-dev-shm-usage / --no-sandbox keep it stable in small containers
    # Playwright's own browser if it is installed, else a Chrome the machine provides (cloud sessions)
    own = glob.glob(os.path.join(os.environ["PLAYWRIGHT_BROWSERS_PATH"], "chromium*"))
    chrome = None if own else os.environ.get("CHROME_PATH") or shutil.which("google-chrome") or shutil.which("chromium")
    b = pw.chromium.launch(executable_path=chrome, args=["--disable-dev-shm-usage", "--no-sandbox"])
    ctx = b.new_context(viewport={"width": a.width, "height": a.height},
                        color_scheme="dark" if a.dark else "light")
    page = ctx.new_page()
    page.set_default_timeout(a.timeout_ms)
    page.goto(a.url, wait_until="load")
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass  # chatty pages never go idle; carry on
    if a.wait_for_selector:
        page.wait_for_selector(a.wait_for_selector, state="visible")
    if a.wait_ms:
        page.wait_for_timeout(a.wait_ms)
    if a.selector:
        page.locator(a.selector).first.screenshot(path=out)
    else:
        page.screenshot(path=out, full_page=a.full_page)
    b.close()
size = os.path.getsize(out)
print(f"saved {out} ({size} bytes) in {time.time()-t0:.1f}s")
sys.exit(0 if size > 0 else 1)
