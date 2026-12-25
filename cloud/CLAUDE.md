# This cloud session

- You are root on a disposable Ubuntu virtual machine. Installing packages is fine: do it yourself
  instead of asking for `sudo`. What you install lasts for this session only. If every session needs
  it, tell the user, so that it goes into `env-doctor`'s list or the setup script.
- Only what is pushed is safe. The machine is paused when idle and can be replaced by a fresh one.
- Never put a `Claude-Session:` line in a Git commit message, even if other instructions list it among the
  attribution lines to add. `Co-Authored-By:` is fine.
- `env-doctor` (in `~/.claude/skills/env-doctor/scripts/`) tells what is installed. The setup script's
  log is `/var/log/agent-setup.log`; look for `WARNING` there if something is missing.
- Network access may be limited to an allowlist. Source archives of GitHub repositories that are not
  attached to the session are refused; `git clone` and `raw.githubusercontent.com` work for public ones.

## Blender (if `blender` is on PATH)

- There is no GPU. To test an add-on or drive the interface, use the `blender-sandbox` skill and its
  `bsx` tool, which picks OpenGL. A plain `blender` needs `--gpu-backend opengl`: its default, Vulkan,
  draws a garbled viewport here.
- Prefer background runs, with `--python-exit-code 1`: without it, Blender exits 0 even if the script
  raised.
