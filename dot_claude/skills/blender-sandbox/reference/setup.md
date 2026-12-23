# Setup on different machines

`bsx doctor` reports what is missing. Nothing here has to be installed in a fixed place.

## What each layer needs

| Layer | Needs |
|---|---|
| Headless (`test`, `run`, `dev-link`) | Python 3.8+, Blender, pytest for Blender's Python |
| GUI (everything else) | the above + Xvfb, xdotool, ImageMagick 6 or 7; Openbox recommended |
| GUI on a GPU (`--server xwayland`) | the above + Sway, Xwayland, a readable and writable `/dev/dri/renderD*` |

Debian and Ubuntu (other distributions have the same tools under similar names):

```bash
sudo apt-get install -y xvfb xdotool imagemagick openbox
```

If Blender itself fails to start with `error while loading shared libraries`, it lacks system
libraries that a desktop would have. On Debian and Ubuntu:

```bash
sudo apt-get install -y libegl1 libgl1 libgl1-mesa-dri libglx-mesa0 libegl-mesa0 libsm6 libice6 \
  libx11-6 libxext6 libxfixes3 libxi6 libxkbcommon0 libxkbcommon-x11-0 libxrender1 libxxf86vm1
```

**No root?** Headless work still runs. The GUI tools must then come from whoever builds the image or
runs the machine. `bsx pip-install` never needs root: it installs into
`~/.local/share/bsx/<version>/site`, which `bsx test` puts on `sys.path`.

## Blender

- Use the official Linux build from blender.org: unpack it anywhere and set `BSX_BLENDER` to its
  `blender` file, or put it on PATH. `bsx` also looks in `/opt/blender*`, `/usr/local/blender*` and
  `~/blender*`. Verify the download against the `.sha256` file published beside it.
- Snap and Flatpak builds are untested. Their sandboxes may hide `/tmp`, where the bridge socket is
  (`BSX_RUN` moves it), and distribution packages are often old and use the system's Python.
- A wrapper script named `blender` is fine, if it passes its arguments on.

## Environment variables

| Variable | Meaning | Default |
|---|---|---|
| `BSX_BLENDER` | Blender executable | PATH, then the places above |
| `BSX_BACKEND` | `opengl`, `vulkan` or `default` (Blender's choice) | `opengl` |
| `BSX_PROFILE` | `user` for the real profile, or a directory | private, one per version |
| `BSX_RUN` | state, logs, socket, screenshots | `/tmp/bsx-<uid>` |
| `BSX_OPENBOX_RC` | another Openbox configuration | `assets/openbox-rc.xml` |

Two sessions at once, for example two Blender versions: give each its own `BSX_RUN`. Every session
picks a free display number.

## Containers

- Works as an ordinary user with all capabilities dropped, `no-new-privileges` and a read-only skill
  directory. It needs a writable `/tmp` and home directory.
- Keep `~/.local/share/bsx` in a volume if linked add-ons and preferences should survive.
- Start the container with an init process (`docker run --init`), or ended processes stay behind as
  zombies.
- Blender can use a lot of shared memory; `--shm-size 1g` or more avoids surprises.

## GPUs

Headless Blender (`bsx test`, `bsx run -- -b …`) uses the GPU directly if the driver and device are
available. The GUI is different: **Xvfb always draws OpenGL in software**, which is slow but the
same everywhere, and is enough for testing panels, operators and layout.

To put the GUI on the GPU:

```bash
bsx up --server xwayland                                   # first usable render node
bsx up --server xwayland --render-node /dev/dri/renderD129 # a particular one
```

Then read the renderer that `bsx up` prints; if it still says `llvmpipe`, the GPU is not in use.
This mode was tested only with software rendering, so expect to adapt it, above all on NVIDIA.

- `/dev/dri/renderD128` is simply the first render node, not a particular vendor.
  `cat /sys/class/drm/renderD128/device/vendor` tells: `0x8086` Intel, `0x10de` NVIDIA, `0x1002` AMD.
- "Permission denied" on it: the user must be in the group that owns it, usually `render`.
- NVIDIA in a container needs the NVIDIA Container Toolkit; the render node alone is not enough.
- Layout differs slightly between the two servers (font size), so measure coordinates again.

## An X server of your own

`bsx up --display :5` uses the server already running on `:5` and does not stop it on `bsx down`.
Do not point it at a desktop someone is using: it would take over the pointer.
