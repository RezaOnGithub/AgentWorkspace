---
name: blender-sandbox
description: "Test Blender add-ons and drive the real Blender GUI from the command line on Linux, with or without a GPU, using the bundled `bsx` tool. Use this skill for any task involving Blender, bpy, a Blender add-on, extension or plugin, .blend files or scripted rendering: running pytest inside Blender's Python, hot-reloading an add-on into a live session, inspecting panels, operators and context, clicking through and screenshotting the interface on a private virtual display, or finding out why a panel, button or operator fails. Also use it when Blender's viewport looks garbled, Vulkan or OpenGL misbehaves, or Blender has to run in a container, VM, cloud sandbox or other machine without a screen."
compatibility: "Linux, Python 3.8+, Blender 5.x. GUI features also need Xvfb, xdotool and ImageMagick; Openbox is recommended."
---

# Blender: tests, live GUI, screenshots

`bsx` wraps a virtual display (Xvfb), a window manager (Openbox), input (xdotool),
screenshots (ImageMagick), and a **bridge** that runs Python inside the running GUI
Blender. It works the same in a container, a VM, a cloud sandbox and on a workstation.

## Start here

```bash
command -v bsx || python3 ${CLAUDE_SKILL_DIR}/scripts/bsx launcher   # only if there is no `bsx` yet
bsx doctor                                                           # what works here, and how to fix the rest
```

Run `doctor` first: this skill assumes nothing about the machine. It installs nothing itself and
prints the commands that would help. A machine may already provide `bsx`, for example one that picks a
repository's own copy of this skill; keep that one. `doctor` prints which copy runs. If it is the wrong
one, or `~/.local/bin` is not in PATH, call `python3 ${CLAUDE_SKILL_DIR}/scripts/bsx` instead.
Missing tools, no root, unusual installs: `reference/setup.md`.

**Versions.** It should probably work on Blender 5.x and above, but check and adapt if you
run into issues. It was tested on 5.0.1, 5.2.6 LTS and 5.3.1. Blender's Python API and UI layout
change between releases, so when something here disagrees with the Blender in front of you, trust
Blender: look with `bsx eval` and `bsx shot`, then adjust the script or the coordinates.

**On someone's own computer**, as opposed to a disposable sandbox, ask before installing packages.
`bsx` itself is careful there: it starts its own display and never uses the desktop's, stops only
processes it started, and keeps a separate Blender profile, so the person's preferences and
add-ons are untouched.

## OpenGL or Vulkan

`bsx` uses **OpenGL**, although Blender 5.3 and later default to Vulkan on Linux. Keep it that way
unless Vulkan is what you are testing.

- **Without a GPU, Vulkan runs on lavapipe, which draws Blender's viewport wrongly**: garbled tiles,
  missing grid, stray shapes. Seen with Mesa 25.2.8 and 26.2.4 on Blender 5.3.1. Redrawing does not
  clear it. Panels and buttons look normal and Blender logs no error, so a screenshot is the only
  sign. Do not mistake it for a bug in the add-on under test.
- `bsx up` prints the backend and renderer in use. `llvmpipe` and `lavapipe` mean software.
- To compare: `bsx up --backend vulkan`, take a shot, and set it beside the OpenGL one.
- With a real GPU, Vulkan may be fine. Check it the same way before relying on it.
- OpenGL is due to be removed from some later Blender version (6.0 has been discussed). If
  `--backend opengl` is refused, use `--backend default` and inspect the viewport first.
- Plain `blender` commands do not get this setting. Use `bsx run -- ARGS`, or pass
  `--gpu-backend opengl` yourself.

## Pick the lowest layer that answers the question

| Layer | Use for | Commands | Cost |
|---|---|---|---|
| 1. Headless Blender | Logic, operators, data, file I/O, renders, regression tests | `bsx test`, `bsx run -- -b --python-exit-code 1 --python x.py` | ~1-2 s startup, deterministic |
| 2. Live GUI + bridge | Is it registered? What does the UI/context look like? Call ops with a real window context; hot-reload | `bsx up`, `bsx eval`, `bsx ui`, `bsx reload` | ~2-10 s startup |
| 3. Real input + pixels | What a user sees and clicks: layout, `draw()` errors, greyed-out buttons, popups, tabs | `bsx tab`, `bsx click`, `bsx key`, `bsx shot` | slow, needs screenshots |

Do most work in layer 1. Use layer 2 to look inside the GUI without guessing pixels.
Use layer 3 for smoke checks and screenshots. Every click is a guess about pixels until
a screenshot confirms it.

## Plugin dev loop

```bash
bsx dev-link path/to/my_addon       # symlink into bsx's Blender profile + enable (extension or legacy bl_info)
bsx pip-install pytest              # once, if doctor says it is missing; needs no root
bsx test -- tests/ -q               # pytest inside background Blender (exit code = pytest's)
bsx up                              # GUI on a private 1920x1080 display, OpenGL, bridge loaded
bsx eval 'panels(category="MyTab")' # registered? (any Python; last expression is printed)
bsx tab MyTab                       # open the 3D-view sidebar on that tab
bsx shot --crop 340x500+1250+60 --grid 50   # look; grid labels are ABSOLUTE screen coords
bsx click 1400 174                  # press a button you located on the gridded shot
bsx eval 'sorted(o.name for o in D.objects), last_ops(3)'  # verify the effect
# edit code ...
bsx reload my_addon                 # disable, purge sys.modules, re-enable in the live GUI
bsx log --errors                    # tracebacks from draw()/execute() land here
bsx down                            # always stop at the end: processes outlive tool calls
```

`dev-link` names the module `bl_ext.user_default.<id>` for extensions
(`blender_manifest.toml`) and `<dirname>` for legacy add-ons (`bl_info`). It refuses to
replace an installed (non-symlink) copy unless `--force` is given.

The profile is separate for each Blender version, in `~/.local/share/bsx/<version>/profile`
(`doctor` prints it). An add-on linked with `bsx` is therefore visible to `bsx test`, `bsx run` and
`bsx up`, but not to plain `blender`. `BSX_PROFILE=user` selects the real profile, for when the
person wants their own settings or installed add-ons included; `bsx down` then saves preference
changes into it.

## The bridge (`bsx eval`)

It runs on Blender's main thread from a timer, so `bpy` works as in an operator, but
**there is no window/area in `bpy.context`**. Ops that need one:

```bash
bsx eval 'with in_area("VIEW_3D"): bpy.ops.view3d.view_all()'
bsx eval -f probe.py        # a whole script; globals persist between calls
echo 'C.scene.frame_current' | bsx eval -
```

Helpers: `C`, `D`, `in_area(type, region)`, `ctx(...)` (override dict), `ui()`,
`show_sidebar(type)`, `show_tab(name, type)`, `panels(space, region, category)`, `last_ops(n)` (needs
`bl_options={'REGISTER'}` on the operator). The process blocks while the call runs
(a render blocks the GUI). Calling an operator through the bridge raises its error
**directly**, with traceback. That is the fastest way to debug an `execute()`.

## Driving the real UI: rules that save time

- **Coordinates.** Take `bsx shot --grid 50` (optionally `--crop WxH+X+Y`) and read
  the labels. They are absolute, even on a crop. Never add crop offsets by hand.
  `bsx ui` gives exact area/region rects (sidebar, header, viewport) and the active
  sidebar tab. Coordinates measured on one machine can be a few pixels off on another.
- **Use `bsx click`, not raw `xdotool`.** Blender ignores a press that arrives together with the
  pointer motion (you get a tooltip instead). `bsx click` waits until Blender has processed the
  move, however slow the machine is.
- **Keys go to the area under the pointer.** Use `bsx key n --at X Y` (hover first).
- **Panel headers collapse on click.** If every second click on a button misses, something is
  toggling its panel.
- **Sidebar tabs**: use `bsx tab NAME`. It sets `Region.active_panel_category`, which stays
  read-only until Blender has drawn the sidebar, so it opens the sidebar and waits for that first.
- **After any error, take a screenshot before clicking again.** Blender may open a
  "Report: Error" popup that swallows the next clicks and keys. Dismiss it with
  `bsx key Escape --at <over it>`, then move the pointer away.
- **Waits.** `bsx wait --idle` returns once Blender's main loop is free again (after a
  render or long operator). Also `--file PATH` and `--log REGEX`.
- **Secondary windows** (F12 render, Preferences, file browser) open as new X
  windows that Blender sizes itself. Use `bsx windows`, then `bsx focus 'Blender Render'`
  (raises it and fills the screen), then `bsx focus 'Blender [0-9]'` to return to the main window.
  Software rendering redraws slowly: if a shot looks torn, wait about 1 s and take it again.
- The splash screen is disabled in bsx's own profile (`bsx up --splash` keeps it).
- **Prove that a click reached your operator** by its effect (`bsx eval` on the data)
  or with `last_ops()`, which needs `bl_options = {'REGISTER'}`. `--debug-wm` did *not*
  log button-invoked operators in 5.3.

## Debugging checklist

1. `bsx log --errors`: tracebacks from `register()`, `draw()`, `execute()`, handlers.
2. Reproduce through the bridge: `bsx eval 'with in_area(): bpy.ops.my.op()'` returns the exception.
3. Inspect state: `bsx eval 'C.scene.my_props.some_value'`, `panels(...)`, `ui()`.
4. Make it a headless test, fix, `bsx test`, then `bsx reload` and look again.
5. Crashes (segfaults): the process dies, `bsx status` shows DEAD, and Blender writes a
   backtrace to `/tmp/blender.crash.txt` (`/tmp/<file>.crash.txt` when a .blend is open).
   Reproduce headless with `bsx run -- -b … --debug-python`.

More: `reference/debugging.md`, `reference/gui-driving.md`, `reference/testing.md`,
`reference/setup.md` (installing, GPUs, containers, environment variables).

## Examples in this skill

- `examples/hello_probe/`: a minimal extension (sidebar tab, two `REGISTER` operators).
- `examples/tests/`: pytest suite with the add-on fixture pattern (`conftest.py`).
- `examples/ui_smoke.sh`: a click-driven GUI smoke test. Its button positions are relative to the
  sidebar rect from `bsx ui`, and its assertions go through the bridge. Copy the pattern.

Self-check of the whole stack, about 30 s. Run it on a machine or Blender version that is new to
you; if it passes, the tooling is sound and later failures are likely in the add-on:

```bash
cd ${CLAUDE_SKILL_DIR} && bsx dev-link examples/hello_probe && bsx test -- examples/tests -q -p no:cacheprovider && bash examples/ui_smoke.sh
```

## Gotchas

- `blender -b --python x.py` **exits 0 even if x.py raised**. Always add
  `--python-exit-code 1` (`bsx test` does).
- `--factory-startup` ignores user prefs, **including enabled add-ons and the GPU backend**. Tests
  that use it must enable the add-on themselves (`addon_utils.enable(...)`, see
  `examples/tests/conftest.py`).
- Prefs changed in the GUI are saved when Blender quits by itself. `bsx down` asks it to, but a Blender that
  is busy or has crashed loses them. `bsx eval 'bpy.ops.wm.save_userpref()'` saves them now.
- Without a GPU, EEVEE is slow: 30-45 s for a 640x360 still at the default 64 samples, against about 1 s
  for Cycles on the CPU with few samples. Use Cycles and small resolutions in tests, or lower
  `scene.eevee.taa_render_samples`.
- Without Openbox, secondary windows can land off-screen. The main window still works.
- `Material.use_nodes` and other deprecations print warnings in 5.x: grep logs for
  `Warning` before claiming a clean run.

## Limits: what not to promise

- On software drivers, the exact look of EEVEE, drawing speed and GPU compute (CUDA, OptiX,
  oneAPI, HIP) cannot be verified. Even with a GPU, the default Xvfb display draws OpenGL on the
  CPU; see `reference/setup.md`.
- UI clicking is coordinate-based and layout-sensitive (UI scale, window size,
  add-on panels above yours). Prefer the bridge and headless tests for assertions.
  Use clicks for smoke tests.
- Interactive step debuggers (debugpy/DAP) are untested here, and they need an interactive
  client, which suits an agent poorly. Use the bridge, logs and tests instead.
- Interactive modal operators (drag-to-transform, gizmos) can be driven with
  `bsx drag`, but expect trial and error.
