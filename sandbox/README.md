# Agent sandbox

Docker images for running a coding agent with a full C/C++, Rust, Go, Python (`uv`), Node and Java
toolchain, TeX Live and a headless browser, plus Blender with optional GPU acceleration. For a native x86-64 Linux host.
WSL2 and Docker Desktop are not covered.

| Target | Contents | GPU |
|---|---|---|
| `dev` | CLI tools, GCC, Clang, Rust, Go, uv, Node, Java, TeX Live, Pandoc, Typst, headless Chromium | none |
| `cpu` | `dev` + Blender + virtual display | software (llvmpipe, lavapipe) |
| `intel` | `cpu` + Intel compute runtime | Arc: OpenGL, Vulkan, Cycles oneAPI |
| `nvidia` | `cpu` + NVIDIA settings | RTX: OpenGL, Vulkan, Cycles OptiX and CUDA |
| `claude-dev`, `claude-cpu`, `claude-intel`, `claude-nvidia` | the matching image + Claude Code, booting into Remote Control | as above |

**Status:** `dev`, `cpu` and `claude-cpu` were built with podman and with Docker (BuildKit) and tested on
machines without a GPU: every toolchain, the screenshot skill, and Blender through the
`blender-sandbox` skill. Remote Control was run with `claude-cpu`. `intel` and `nvidia` have not been
run on real hardware, nor built since the package list moved; `gpu-doctor` is the test for them.

Have about 30 GB free: `claude-cpu` is 9.6 GB unpacked, and building it took about 26 GB with the build cache.

## Quick start

```bash
docker compose build cpu
```

```bash
docker compose run --rm cpu
```

For the Intel and NVIDIA images, run `./scripts/detect-gpu.sh` first.

## Files in and out

`/workspace`, the agent's home directory and `~/.claude` are Docker volumes, so work, logins and caches
survive `--rm`. **No folder of the host is mounted**, and the compose file accepts no path for one.

- **git** is the normal way: clone, commit and push inside the container. `gh auth login` there keeps its
  login in the home volume.
- **A folder in**, as the agent's own files. `docker compose cp` would make them root's, and the agent
  could not change them.

```bash
tar c -C ~/some/project . | docker compose run --rm -T cpu tar x -C /workspace
```

- **Files out:**

```bash
docker compose run --rm -T cpu tar c -C /workspace results | tar x
```

With a service that is already running, use `docker compose exec -T claude-cpu` in place of
`docker compose run --rm -T cpu`. Treat what comes out as the agent's work, not yours: unpack it into an
empty folder and look before you run any of it.

`docker compose down` keeps the volumes. **`docker compose down -v` deletes them**, work and login included.

## What is installed

The packages are not in the `Dockerfile` but in `sets.txt` of the repository's `env-doctor` skill
(`../dot_claude/skills/env-doctor/`), in named sets. The cloud setup (`../cloud/setup.sh`) installs from
the same list, and on an ordinary machine `env-doctor` checks against it. To add a package, add a
line there and build again. Each image runs `env-doctor` at the end of its build, which fails if
something on the list is missing.

Tools with a pinned download (Rust, Go, Node, Typst, Blender and others) are `ARG`s in the
`Dockerfile`. `../tests/sync.sh` checks the versions that also appear elsewhere.

## Claude Code Remote Control

These variants start [`claude remote-control`][rc], so you drive the container from
claude.ai/code or the Claude app. No ports are opened: it only makes outbound HTTPS requests.
It needs a Claude subscription, and on Team or Enterprise an Owner must have enabled it.

**1. Build, then run once in a terminal.** Use `claude-dev`, `claude-cpu`, `claude-intel` or
`claude-nvidia`. Open the printed URL in any browser and paste the code back. Then answer the
two questions, trusting `/workspace` and enabling Remote Control. Stop it with Ctrl+C.

```bash
docker compose build claude-intel
```

```bash
docker compose run --rm claude-intel
```

**2. From then on, run it in the background.** Look for `claude-intel` at claude.ai/code. To see
the session URL, use `docker compose logs claude-intel`.

```bash
docker compose up -d claude-intel
```

The same image also runs Claude Code in the terminal:

```bash
docker compose run --rm claude-intel claude
```

### Configuration

The `claude-*` images carry the Claude Code configuration of the repository this folder is in:
settings, `CLAUDE.md`, agents and skills, among them `blender-sandbox`.

- **Build:** chezmoi renders `../dot_claude` and `../dot_config/git` into the image. The build takes
  out of `settings.json` the variables that Remote Control refuses to start with, first of all
  `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`. Setting them to `0` would not do.
- **Start:** `claude-config`, the entry point, copies the result into the home directory, once per
  version of the configuration. Changes made in the container last until an image brings a new
  version, which overwrites the files it contains.
- **To update:** build again, then `docker compose up -d`. Files that are gone from the repository stay in the volume.
- **A `~/.claude` that already has a `settings.json` from elsewhere is left alone.**

### Credentials

- **You sign in once.** The login is in the `claude` volume, mounted at `~/.claude`, where
  `CLAUDE_CONFIG_DIR` points; that is also what the [docs][cc-dev] recommend. All four variants share it.
- **Your host's `~/.claude` is never used.** The agent could edit your settings there, including hooks,
  which are commands that run on the host.
- **Tokens and API keys do not work** with Remote Control. That covers `ANTHROPIC_API_KEY`,
  `CLAUDE_CODE_OAUTH_TOKEN` and `claude setup-token`.
- **Do not copy** `.credentials.json` between machines. Refresh tokens are single-use, so the
  copies are likely to sign each other out.
- When the login expires, run this and restart the service:

```bash
docker compose exec claude-intel claude auth login
```

### Settings (`.env`)

| Variable | Effect |
|---|---|
| `CLAUDE_PERMISSION_MODE` | Starting mode, such as `acceptEdits`, `auto` or `plan`. Unset: Claude Code decides |
| `CLAUDE_SPAWN` | `same-dir` (default), or `worktree` for a git worktree per session (`/workspace` must be a repository) |
| `CLAUDE_CODE_CHANNEL` | `latest` (default) or `stable`. The build fails if the version is too old for the configured models |
| `CLAUDE_CODE_REFRESH` | Set to a new value and rebuild to update Claude Code |
| `WORKSPACE`, `CLAUDE_CONFIG` | Names of other volumes for `/workspace` and `~/.claude`, for example one workspace per project |

- Run one `claude-*` service at a time. To run two, give the second its own `WORKSPACE` and
  `CLAUDE_CONFIG`: two servers in one directory interfere with each other's session recovery.
- Trust is stored for the path `/workspace`. If you point `WORKSPACE` at another volume, it may
  already count as trusted.
- **If a session does not appear** at claude.ai/code, look at `docker compose logs claude-cpu`. The service
  restarts after every exit, because the server gives up when it has been offline for a while. An error that
  repeats needs fixing; stop it with `docker compose stop claude-cpu`.
- Do not set `SANDBOX_NETWORK=none` or `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`: Remote Control
  needs both the network and feature flags.
- `claude/CLAUDE.md` tells the agent how to use this sandbox, including `blender-gui`. It is
  installed as `/etc/claude-code/CLAUDE.md`, which every session reads.

## Testing on real GPUs

### Intel Arc

Host: a kernel that supports the card. On Ubuntu 24.04, Battlemage (B-series) needs the HWE
kernel; 26.04 supports it natively ([Intel][intel-ppa]). No user-space driver is needed on the host.

```bash
./scripts/detect-gpu.sh && docker compose build intel
```

```bash
docker compose run --rm intel gpu-doctor --render
```

### NVIDIA RTX

Host: NVIDIA driver 580 or newer, Docker 28.3 or newer, and the
[NVIDIA Container Toolkit][nv-install] 1.18 or newer, which generates the CDI device
description by itself. This must list `nvidia.com/gpu=all`:

```bash
nvidia-ctk cdi list
```

```bash
docker compose build nvidia && docker compose run --rm nvidia gpu-doctor --render
```

### Reading the result

`gpu-doctor` prints the renderer Blender really used and exits 1 if it is not the expected
GPU. This matters because Mesa falls back to `llvmpipe` without an error.

| Symptom | Likely cause |
|---|---|
| `renderD…: no access` | Wrong `RENDER_GID`. Run `detect-gpu.sh` again |
| OpenGL works, `Cycles sees no ONEAPI device` | Compute runtime too old, or not an Arc-class GPU |
| `Cycles sees no OPTIX device` | Driver older than 580 |
| NVIDIA image reports `llvmpipe` | Driver libraries were not injected: check `nvidia-ctk cdi list` |
| Anything Intel, with an integrated GPU too | Wrong node: check `INTEL_RENDER_NODE` in `.env` |

## What `renderD128` is

A DRM *render node*. It allows rendering and compute, but no modesetting and no privileged
calls, and access is controlled by ordinary file permissions ([kernel docs][drm]). That makes
it the right thing to pass to a sandbox, in place of `/dev/dri/card0`.

- **The number says nothing about the vendor.** Render nodes are numbered from 128 in the
  order the drivers register. With an Arc, an RTX and integrated graphics, any of them can be
  128. `detect-gpu.sh` picks by PCI vendor and prefers a discrete Intel card.
- **Intel:** the render node is all the container needs.
- **NVIDIA:** the render node is not enough. CUDA, OptiX and NVIDIA's OpenGL use
  `/dev/nvidia*` and libraries that match the host driver. The toolkit supplies both.

## Blender: OpenGL or Vulkan

Everything here uses OpenGL. `/usr/local/bin/blender` adds `--gpu-backend opengl` unless you
pass that option yourself. A saved preference would not be enough, because
`--factory-startup` ignores preferences.

- Since 5.3, [Vulkan is the default][bl53] on Linux. OpenGL is still included.
- Removal is [being planned][glremoval], but "it is not yet decided if or when". 6.0 is
  called "a good target", and the [release list][blcompat] has 6.0 in March 2028.
- Blender 5.2 LTS (supported until July 2028) also has OpenGL, if you want to stay on it longer.

**Without a GPU, stay on OpenGL.** On lavapipe, a Vulkan EEVEE render completes, but the
interface's 3D viewport is full of garbled tiles, and redrawing does not clear them.

To test Vulkan on a real GPU, check rendering and then the interface:

```bash
docker compose run --rm -e BLENDER_GPU_BACKEND=vulkan intel gpu-doctor --render
```

```bash
docker compose run --rm intel vulkan-check
```

`vulkan-check` draws the interface with OpenGL and with Vulkan and compares the viewports, since
Blender reports success even when the picture is broken. The limit is a 0.5% difference:
in software, OpenGL against itself gave 0.00% and the garbled lavapipe viewport 1.67%. It has not
met a real GPU yet, so copy out the images in `/workspace/vulkan-check` and look at them, whatever it says. If it
passes, set `BLENDER_GPU_BACKEND` in the `Dockerfile` to make Vulkan the default.

Cycles does not depend on this setting: it uses oneAPI, OptiX or CUDA directly.

```bash
blender -b scene.blend -f 1 -- --cycles-device OPTIX
```

### GUI

`blender-gui up` starts the real interface at 1920x1080 on a virtual display. Then use
`blender-gui shot out.png`, `blender-gui run xdotool key a` and `blender-gui down`.

- Without a GPU it uses Xvfb.
- With a render node it uses headless Sway and Xwayland, because Xvfb draws OpenGL on the CPU
  even when a GPU is present. This is the least certain part on real hardware, above all on
  NVIDIA. `blender-gui up` prints the renderer it got. `BLENDER_DISPLAY=xvfb` is the way back.

Background rendering (`blender -b`) needs no display.

## Isolation

- The agent is a normal user. All capabilities are dropped, `no-new-privileges` is set, and
  there is no `sudo`. System packages therefore go in the list above; `uv`, `cargo install`,
  `npm install -g` and `rustup` work at run time.
- **No host folder is mounted.** The agent sees neither your files nor the paths of your projects.
- **What the host still shows:** the kernel lists every mount in `/proc/self/mountinfo`, volumes
  included. There an agent can read the name of the disk or volume Docker stores its data on, and the
  path of that storage, which contains your home directory if Docker or podman runs rootless. Docker's own
  mounts, such as `/etc/hosts`, show the same, so no choice of volumes hides it. A virtual machine, or a
  runtime with its own kernel such as gVisor, does.
- Limits: 16 GB of memory (`SANDBOX_MEM`) and 4096 processes.
- **Network access is open.** Set `SANDBOX_NETWORK=none` to cut it off. There is no
  per-domain allowlist.
- A container shares the host kernel, and passing a GPU also exposes its kernel driver. For
  hostile code, use a virtual machine.

## Changing versions

Versions and checksums are `ARG`s in the `Dockerfile`; run `../tests/sync.sh` afterwards. When you change `BLENDER_VERSION`, also
check two minimums in Blender's source:

- Intel: `lowest_supported_driver_version_neo` in `intern/cycles/device/oneapi/device_impl.cpp`.
  Copy it to `MIN_NEO_BUILD`; the build fails if the package is older. For 5.3.1 it is 37435.
  Ubuntu 26.04 ships 37020, which is why the image uses Intel's PPA. (The Blender manual
  still says 34666.)
- NVIDIA: the driver check in `intern/cycles/device/cuda/device.cpp`. For 5.3.1 it is 580.
  (The manual says 575 for OptiX.)

[rc]: https://code.claude.com/docs/en/remote-control
[cc-dev]: https://code.claude.com/docs/en/devcontainer#persist-authentication-and-settings-across-rebuilds
[drm]: https://docs.kernel.org/gpu/drm-uapi.html#render-nodes
[intel-ppa]: https://dgpu-docs.intel.com/legacy/installation-guides/installing-packages-from-the-intel-ppa.html
[nv-install]: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html
[bl53]: https://developer.blender.org/docs/release_notes/5.3/eevee/
[glremoval]: https://projects.blender.org/blender/blender/issues/165441
[blcompat]: https://developer.blender.org/docs/release_notes/compatibility/
