---
name: playwright-screenshot
description: Take headless browser screenshots (PNG) of a URL, local dev server, or page element with Playwright/Chromium, on a machine without a screen or root. Use when you need to see how a web page or UI renders, verify a frontend change visually, or capture full-page/element/dark-mode screenshots and then view them with the Read tool.
---

# Playwright headless screenshots (no root needed)

## Setup
Usually nothing: `uv run` fetches the pinned Playwright. The browser is the one in
`$PLAYWRIGHT_BROWSERS_PATH` (default `~/.local/share/ms-playwright`), or else a Chrome the machine provides
(`$CHROME_PATH`, `google-chrome`, `chromium`), as in cloud sessions.

- Check: the `env-doctor` skill, set `web`. It also names missing system libraries.
- No browser yet (no root needed, about 100 MB; never `--with-deps`, which needs root):
  ```
  PLAYWRIGHT_BROWSERS_PATH=~/.local/share/ms-playwright uvx playwright@1.64.1 install chromium-headless-shell
  ```
- The Playwright version is pinned in `scripts/screenshot.py`, and each version wants its own browser build.

## Usage
```
uv run ${CLAUDE_SKILL_DIR}/scripts/screenshot.py \
  URL OUT.png [--width 1280] [--height 800] [--full-page] [--selector CSS] \
  [--wait-ms N] [--wait-for-selector CSS] [--dark] [--timeout-ms 30000]
```
Examples:
- Page: `... https://example.com .local/shots/ex.png`
- Full page, narrow: `... http://localhost:8000/ .local/shots/full.png --full-page --width 800`
- Element: `... http://localhost:8000/ .local/shots/box.png --selector '#box'`
- Dark mode: add `--dark`.
Then view the result with the Read tool on the PNG.

Local pages: serve with `python3 -m http.server PORT` from the directory (run in background, kill after), or use a `file:///abs/path.html` URL.

## Measured (1 vCPU box)
About 1.6-1.8 s wall per screenshot (launch + load); peak RSS about 140 MB (max child, via rusage). Run one browser at a time.

## Pitfalls
- Output location: save under the project's `.local/` dir (e.g. `.local/shots/`), NOT /tmp. The script creates parent dirs.
- Waiting: script waits for `load`, then tries `networkidle` (max 5 s, ignored on failure). For SPAs/async content use `--wait-for-selector` or `--wait-ms`.
- Memory: very tall `--full-page` captures (tens of thousands of px) can use lots of RAM; use a selector or narrower width. For many shots, loop inside one Playwright session instead of launching repeatedly.
- Fonts: servers often have only basic ones (DejaVu). Latin, Arabic and Cyrillic render; CJK then shows as empty boxes. That is the machine, not the page; fonts can be added in `~/.fonts`.
- Launch args `--no-sandbox --disable-dev-shm-usage` are used for stability.
- Element screenshots use the first match of the selector; they time out if it is missing/hidden.
- Stop any http.server you started. Do not `pkill -f` a pattern that appears in your own command line.
- The headless shell is not full Chromium: no extensions, no headed mode.
