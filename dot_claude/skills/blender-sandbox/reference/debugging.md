# Debugging a Blender plugin

## Where errors go

| Failure | Where it shows | How to read it |
|---|---|---|
| Exception in `execute()`/`invoke()` from a click | stdout traceback + red status-bar report (+ maybe a popup) | `bsx log --errors`, `bsx shot --crop 1000x40+460+1040` |
| Exception in `Panel.draw()` | stdout traceback on every redraw. The panel is cut off where it failed | `bsx log --errors` (repeats) |
| Exception in `register()` | `dev-link` / `reload` fail with the traceback | the `bsx` command's own output |
| Operator called through the bridge | raised directly to the caller | `bsx eval` output, exit 1 |
| Headless script error | stdout. **Exit code 0 unless `--python-exit-code N`** | `bsx test` sets it |
| Viewport garbled, no error anywhere | only in screenshots. Vulkan on software drivers | `bsx status` shows the backend; use OpenGL |
| Segfault | process dies. `/tmp/blender.crash.txt` (or `/tmp/<blend>.crash.txt`) | `bsx status` shows DEAD, read the crash file |
| `poll()` returning False | button greyed out, F3 entry missing, no error at all | `bsx eval 'bpy.ops.my.op.poll()'` inside `in_area()` |

## Fast loop

```bash
bsx up
bsx eval 'with in_area(): bpy.ops.my.op()'   # exception + traceback straight back
# fix code
bsx reload my_addon                           # disable, purge sys.modules, enable
bsx eval 'with in_area(): bpy.ops.my.op()'
```

`bsx reload` purges every `sys.modules` entry under the add-on's package, so
sub-modules reload too. State the add-on keeps outside its modules does not reset:
scene properties, handlers it forgot to remove in `unregister()`, timers. A reload that
behaves differently from a fresh start usually means `unregister()` is incomplete. Check
with `bsx down && bsx up`.

## Inspecting state

```bash
bsx eval 'panels(space="VIEW_3D", region="UI")'          # what is registered where
bsx eval 'bpy.app.handlers.depsgraph_update_post[:]'      # leftover handlers?
bsx eval 'last_ops(5)'                                    # REGISTER ops that ran
bsx eval 'C.preferences.addons.keys()'                    # enabled add-ons
bsx eval 'import sys; [m for m in sys.modules if "my_addon" in m]'
bsx ui                                                    # areas, regions, active sidebar tab
```

Prints from add-on code go to `blender.log` (`bsx log`). Prints from code run with
`bsx eval` come back to the caller.

## Context problems

Most "context is incorrect" / `poll()` failures come from calling ops without a
window/area. In the bridge, wrap the call: `with in_area("VIEW_3D"):` or
`with bpy.context.temp_override(**ctx("IMAGE_EDITOR")):`. In headless tests there is
no window at all, so ops that need a 3D view cannot run there. Test their underlying
logic directly, or move that check to the GUI layer.

## Step debuggers

Not set up here. debugpy could be installed with `bsx pip-install debugpy` and attached by a DAP
client, but driving DAP non-interactively is awkward for an agent. Use the bridge as
a REPL into the live process instead. For a post-mortem in tests: `bsx test -- -x --tb=long -l`.

## Useful Blender flags

- `--debug-python`: extra Python diagnostics (`bsx up --debug`).
- `--python-exit-code N`: non-zero exit on an uncaught exception in `--python` scripts.
- `--factory-startup`: ignore user prefs and add-ons. Use it for reproducible headless runs.
- `--log "*"` / `--log-level`: very verbose internal logging. Grep it, do not read it all.
