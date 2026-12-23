# Driving the Blender GUI

Measured on Blender 5.3.1 with a 1920x1080 Xvfb screen, Openbox, the factory layout, UI scale 1.0.
Other versions, display servers and fonts shift things by some pixels.

## Coordinate system

- Screen pixels, origin top-left: what `xdotool`, `bsx click` and `bsx shot` use.
- Blender's `area.x/y` and `region.x/y` are window-relative with a bottom-left origin.
  `bsx ui` converts them to screen pixels (`rect=[x, y, w, h]`).
- Openbox runs with this skill's `assets/openbox-rc.xml`: no decorations, windows maximized. So the
  main window is at (0,0) and window pixels equal screen pixels.

Factory layout at 1920x1080, from `bsx ui`:

| Area | x | y | w | h |
|---|---|---|---|---|
| Top bar (menus, workspaces; from screenshots) | 0 | 0 | 1920 | 27 |
| 3D viewport (incl. its header at y=27..54, tool header y=54..81) | 2 | 27 | 1574 | 952 |
| 3D view sidebar (N panel), when open | 1284 | 81 | 292 | 898 |
| Sidebar tab strip | about x=1562 | | | |
| Outliner | 1579 | 27 | 339 | 189 |
| Properties | 1579 | 219 | 339 | 837 |
| Timeline | 2 | 982 | 1574 | 74 |
| Status bar (operator reports; from screenshots, not listed by `bsx ui`) | 0 | 1056 | 1920 | 24 |

Treat these as a starting point. Confirm with `bsx ui` and a gridded shot, because
add-ons, UI scale or a different screen size move everything.

## Finding a button

Python cannot give the pixel rectangle of a button. The workflow:

1. `bsx tab MyTab` (or `bsx eval 'show_sidebar()'`), so the panel is visible.
2. `bsx shot --crop 340x500+1250+60 --grid 50`, then read the button's position off the grid.
   Labels are absolute screen coordinates. Do not add the crop offset again.
3. `bsx click X Y`, then verify through the bridge (data changed, `last_ops()`), not
   through a second screenshot alone.

Panel rows are 23 px apart at UI scale 1.0. In the first panel, the first row is centred about
47 px below the sidebar's top edge, the next one 23 px further down, and so on.

## Timing

| Action | Needed delay |
|---|---|
| move, then press | until Blender has processed the move, or it shows a tooltip instead of pressing. `bsx click` waits 0.35 s and then asks the bridge, since a busy machine can need seconds |
| press, then release | about 0.08 s |
| after a click, before the next action | 0.6 s (the default `--settle`) |
| window resize/raise, then a screenshot | 1-2 s (software redraw) |
| render or long operator | `bsx wait --idle` (the bridge cannot answer while the main loop is busy) |

## Function keys

Use `bsx key F3`, not raw `xdotool key F3`. On some systems (seen on Ubuntu 26.04) xdotool sends
F1 to F12 together with Alt, so F12 rendered the sequencer instead of the scene. `bsx key` sends
keycodes instead. To see what Blender receives, run a small modal operator that prints `event.type`.

## Popups, menus and modal states

- Dropdowns and menus are drawn inside the Blender window (not X windows). Click to
  open, take a shot, click the item. `Escape` closes them (hover first).
- Error reports can open a "Report: Error" popup near the pointer. It captures
  input until dismissed with `bsx key Escape --at X Y` (over the popup) or by moving far away.
- Confirmation dialogs (e.g. quitting with unsaved changes) also capture input.
  Shut down with `bsx down`, not through the UI.
- F3 opens the menu search: `bsx key F3 --at 700 500`, `bsx type "Shade Smooth"`,
  `bsx key Return`. This is a layout-independent way to run an operator that is in a menu.
  It does not find operators that are only in a panel, such as the example add-on's.

## Windows

- `bsx windows` lists them. `bsx focus REGEX` raises one and makes it fill the screen.
  The main window title is `(Unsaved) — Blender 5.3.1` or `<file> — Blender 5.3.1`,
  so `bsx focus 'Blender [0-9]'` matches it.
- F12 opens "Blender Render", sometimes only after the first render tiles are ready. Its size is
  set by Blender after mapping, so it does not fill the screen until `bsx focus 'Blender Render'`.
- Alternative: make renders open in place, with
  `bsx eval 'C.preferences.view.render_display_type = "AREA"'` (a user pref).

## Without a window manager (`bsx up --no-wm`, or Openbox not installed)

Tested: the main window works, but the F12 window appeared at (67, -83), partly
off-screen and overlapping, and `xdotool windowactivate` fails ("window manager does
not support _NET_ACTIVE_WINDOW"). `bsx focus` then falls back to raising and moving the window
itself. Prefer Openbox for anything beyond the main window.

## Screenshots

- `bsx shot` grabs the whole X screen (`import -window root`). It does not use Blender's
  screenshot operator, so popups and tooltips are included.
- Images default to `$BSX_RUN/shots/` (`/tmp/bsx-<uid>/shots/`). `--scale 40` keeps overviews cheap to view.
  Crop for detail rather than viewing a full-resolution 1920x1080 image.
