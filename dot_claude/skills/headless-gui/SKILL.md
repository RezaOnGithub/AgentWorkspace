---
name: headless-gui
description: See, click and type into native desktop GUI apps (Qt/GTK/Electron) on a Linux machine without a screen (server, container, cloud session) — a computer-use replacement built on Xvfb + openbox + xdotool + wmctrl + screenshots; needs no real desktop and no root. Use to screenshot a native app, verify how a GUI renders, drive a dialog/menu, make a screen recording (video) of a window or of a scrolling web page, or install and run a desktop app here (e.g. Anki + AnkiConnect). Not for screenshots of web pages (use playwright-screenshot). Ends with per-application pages.
---

# headless-gui — computer use without a screen

There is no desktop here, so the `computer-use` / Chrome skills (they drive the *user's* real computer)
don't apply. Instead: a virtual X display (Xvfb) + tiny window manager (openbox), driven with `xdotool`/`wmctrl`
and observed through screenshots you open with the Read tool. For **web pages** use `playwright-screenshot`.

## 0. Do you need the GUI at all?
Prefer, in order: (1) the app's API/CLI/Python library (e.g. AnkiConnect), (2) the files/DB it writes, (3) the GUI.
Driving a GUI is slow and brittle — use it to *look* (does it render? is a dialog blocking?) and for things with no
other interface. Each application page says which interface that app has.

## 1. Environment
- **Tools:** `~/.claude/skills/env-doctor/scripts/env-doctor base gui` checks them all and prints the install command
  for what is missing. Who runs it depends on the machine: the `env-doctor` skill says (the user where `sudo` needs
  a password, you as root in a cloud session, a new image build for a container).
- **Python: use `uv`, not system Python.** Scripts: `uv run script.py` (PEP 723 `# /// script` header for deps).
  App environments: `uv venv DIR && uv pip install --python DIR/bin/python PKG`. (uv picks the interpreter itself;
  it chose 3.12 and 3.13 on different runs, both fine.) Use `python -I` when reading untrusted files.
- Locations: shared state, venvs and profiles live in `$HG_HOME` (default `~/.local/share/headless-gui`; logs and
  pidfiles in `$HG_HOME/run/`). Screenshots/scratch for a task go in `<project root>/.local/` (globally git-ignored)
  — pass **absolute** paths such as `"$PWD/.local/x.png"` from the project root; relative paths land in whatever
  the cwd is. Downloads go in their own new empty directory, never next to scripts.

## 2. The loop
1. `scripts/display.sh start` — Xvfb on `:99` (1280x800) + openbox. Idempotent. The scripts set `DISPLAY` themselves;
   for your own `xdotool`/`wmctrl` calls run `. ~/.claude/skills/headless-gui/scripts/env.sh` (sets `DISPLAY`,
   `HG_HOME`) or `export DISPLAY=$HG_DISPLAY`. Don't hard-code `:99` — `HG_DISPLAY` can be overridden.
2. Launch the app **in the background with a log and a pidfile**:
   `app >"$HG_HOME/run/app.log" 2>&1 & echo $! >"$HG_HOME/run/app.pid"`.
3. `scripts/wait-window.sh 'TITLE-REGEX' [secs]` instead of blind `sleep`.
4. `scripts/shot.sh OUT.png ['TITLE-REGEX']`, then **Read the PNG**. A window shot excludes the title bar/frame and
   its (0,0) is the window's client-area top-left. If several visible windows match, the last-listed wins: use a
   specific regex (`'^Browse'`, not `'Anki'`).
5. Act, with coordinates *read off that screenshot*, never guessed:
   - `scripts/click.sh 'TITLE-REGEX' X Y [button]` — click at window-relative pixels (same space as the window shot).
   - Full-screen shot coordinates: `xdotool mousemove X Y click 1`.
   - Keys/text go to the **focused** window: `wmctrl -i -a WINID` (or click it) first, then
     `xdotool key Return|Escape|ctrl+s|alt+f4` / `xdotool type --delay 20 'text'`.
   - Windows: `wmctrl -lG` (id, geometry, title), `wmctrl -r TITLE -e 0,X,Y,W,H` (move/resize), `wmctrl -c TITLE`
     (close politely).
6. Screenshot again to **verify the effect**. Dialogs are modal: when a click "does nothing", run `wmctrl -l`
   and look for an unexpected window; dismiss it by focusing it (`wmctrl -i -a ID`) and sending `Escape`/`Return`.
7. Shut the app down gracefully (SIGTERM to the pidfile's PID, wait for exit), then `scripts/display.sh stop`.

## 3. Scripts (`scripts/`, no root needed)
| script | purpose |
|---|---|
| `env.sh` | sourced by the rest; sets `HG_HOME`, `HG_DISPLAY` (`:99`), `HG_SIZE`, `DISPLAY` |
| `display.sh start\|stop\|status` | Xvfb + openbox with pidfiles; `status` also lists windows |
| `shot.sh OUT.png [TITLE]` | full-screen or single-window PNG; prints the absolute path |
| `wait-window.sh TITLE [secs]` | block until a visible window matches; prints its id |
| `click.sh TITLE X Y [btn]` | click in window-relative pixels |
| `record.sh OUT.nut TITLE\|root SECS [fps] [mouse]` | lossless video of a window or the screen |
| `encode.sh IN.nut OUT.mp4 [--444]` | H.264 for sharing, colours tagged; prints the quality |
| `video-check.py FILE [--sheet PNG] [--strip WxH+X+Y]` | gaps, stalls, evenness of motion, contact sheet |
| `move-pointer.py SECS X Y [X Y ...]` | smooth, real pointer motion through screen points |
| `record-scroll.py URL OUT.nut` | browser window while its page scrolls, 60 fps without a GPU |
| `example.sh [outdir]` | end-to-end demo with `xmessage` (start, wait, shot, click, check exit code 10), ~3 s |

Run `scripts/example.sh` once to see the loop work; it writes `$HG_HOME/example/before.png` (a tiny ~190x70 image).
Its core:

```bash
D=~/.claude/skills/headless-gui/scripts
$D/display.sh start
xmessage -name demo -buttons "Yes:10,No:20" "Hello" 2>/dev/null & APP=$!
$D/wait-window.sh demo 10
$D/shot.sh "$PWD/.local/demo.png" demo   # Read it, find the button: "Yes" is at (22,49)
$D/click.sh demo 22 49
wait $APP; echo $?                       # 10 => Yes was clicked
```

**Recording video:** read [recording.md](recording.md) first. It has the two recipes, the rules and what went wrong before.

## 4. Gotchas (each cost time once)
- **`xdotool getwindowgeometry` is wrong under a window manager** (Y off by the ~22px title bar). Use
  `xwininfo -id ID` "Absolute upper-left" — `click.sh` does. `wmctrl -lG` reports the client area correctly.
- **`xdotool search` returns stale/child ids and `xdotool key --window ID` (synthetic events) fails with `BadWindow`
  on Qt.** Find windows with `wmctrl -l`, focus with `wmctrl -i -a ID`, then plain `xdotool key`.
- **`xdotool mousemove` makes no XInput2 raw motion event**, so some programs ignore it. Use `move-pointer.py`.
- **Blank or partial first screenshot.** Web-based UIs (Qt WebEngine, Electron) paint a few seconds after the window
  exists or an API port opens. Wait 3 s+ and shoot again.
- **Never `timeout N app` / `kill -9` an app that keeps state**: stale journals make it report corruption. SIGTERM and
  wait (`timeout` is fine for throwaway probes). **`pgrep -f`/`pkill -f` match their own shell**: use pidfiles.
- **Chromium-based apps** (Qt WebEngine, Electron) need `--no-sandbox` / `QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox`
  without root. `GpuControl.CreateCommandBuffer` / GPU errors in logs are harmless (software rendering).
- **Qt: "could not load the Qt platform plugin xcb"** → `ldd .../plugins/platforms/libqxcb.so | grep 'not found'`
  (usually `libxcb-cursor0`, which the `gui` set of `env-doctor` covers). No-root workaround: see anki.md.
- **First run of many apps shows setup dialogs** (language, licence, profile) that block everything behind them,
  including any API the app would serve. Screenshot, then dismiss them (focus + key, or `click.sh`).
- **Downloaded add-ons/archives are untrusted**: unpack into a fresh empty dir and read the manifest before using.
- **Screenshots cost context.** Prefer window shots; crop when detail isn't needed:
  `convert in.png -crop 400x300+100+50 +repage out.png`.
- **A bare Xvfb has no focus handling or frames**; `display.sh` starts openbox for that reason.
- **Check the port/profile isn't already someone else's** before starting an app that serves an API (the user's real
  app may be running).

## 5. Troubleshooting by symptom
| symptom | look at |
|---|---|
| no window appears | `$HG_HOME/run/<app>.log` (missing lib? crashed?), `display.sh status`, is `DISPLAY` right? |
| app runs, API/port silent | modal first-run dialog: `wmctrl -lG`, screenshot it |
| click does nothing | wrong coordinates space (window vs screen shot), a modal on top, window not focused |
| keys do nothing | window not focused: `wmctrl -i -a ID` first |
| screenshot is black/blank | UI still painting: wait and retry; or wrong `DISPLAY` |
| `Cannot open display` | `DISPLAY` unset in your own command: source `env.sh` |
| Qt `xcb` plugin abort | missing system lib, see gotchas |

## 6. Application-specific advice
One page per app in `apps/`: install recipe, launch/stop, first-run dialogs, the preferred non-GUI interface,
verified commands, quirks. When you get a new app working, add a page and a line here.

- [Anki + AnkiConnect](apps/anki.md) — flashcards; install with uv, drive through the AnkiConnect HTTP API, GUI only
  for visual checks. Scripts in `scripts/anki/`.
