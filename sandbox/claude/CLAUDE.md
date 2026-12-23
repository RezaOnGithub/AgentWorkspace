# This container

- You are a normal user without `sudo`. System packages cannot be installed; `uv`, `cargo install`,
  `npm install -g` and `rustup` work.
- `env-doctor` tells what is installed (`env-doctor --sets` lists the groups; `containers` and `host`
  do not apply in here). A missing system package cannot be added from inside: tell the user, so
  that it goes into the list and the image is built again.
- Nothing here is a folder of the host. `/workspace` and the home directory are volumes, which outlast the
  container; `/tmp` does not. The user cannot open a file you name: push the work with git, or say which
  files to copy out.

## Blender (if `blender` is on PATH)

- To test an add-on or drive the interface, use the `blender-sandbox` skill and its `bsx` tool, which
  can do more than `blender-gui`. Use one of the two at a time.
- `blender` runs with OpenGL. Do not use Vulkan for interface work without a GPU: the viewport is
  garbled there. With a GPU, `vulkan-check` tells whether Vulkan draws correctly.
- Prefer background runs: `blender -b --factory-startup --python-exit-code 1 --python script.py`.
  Without `--python-exit-code`, Blender exits 0 even if the script raised. `--factory-startup`
  also disables installed add-ons, so the script must enable the one it tests.
- `pytest` is installed in Blender's own Python.
- Extension commands: `blender -c extension --help` (build, validate, install).
- To check panels, menus and dialogs, use the real interface: `blender-gui up`,
  `blender-gui shot /tmp/ui.png` (then look at the image), `blender-gui run xdotool ...`,
  `blender-gui down`. Coordinates in the screenshot are screen coordinates. Blender sends keys to
  the area under the pointer, so move there first and pause briefly before clicking.
- Python errors from add-ons appear in `/tmp/runtime-$(id -u)/blender-gui/blender.log`.
- `gpu-doctor` shows whether rendering uses the GPU or the CPU.
