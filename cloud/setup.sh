#!/usr/bin/env bash
# Claude Code cloud setup (Ubuntu 24.04, root). Paste it into the environment's "Setup script" box.
# Brings the agent config in ~/.claude, the packages in SETS, and Blender (SHA-256 checked) with pytest.
# The packages come from the env-doctor list in the same repository, like those of its container images.
# The result is snapshotted if done in ~5 min and kept ~2 days, so leave no processes or download caches.
# Any edit here rebuilds the snapshot. To pull new dotfiles now, bump this number: 3
# Problems print WARNING and go to $LOG; only an existing ~/.claude/settings.json blocks session start.
SETS="base gui blender web retro" # see env-doctor --sets. "tex" is 765 MB: watch the time in the last lines
PIN=""  # Blender, e.g. 5.3.1; empty = newest at snapshot time. Set it here: env vars aren't visible yet.
DOTS="RezaOnGithub/AgentWorkspace" # this repository on GitHub (public)
CM=2.75.0 CM_SHA=939c4014ba174d7cc8af9080d6f140746454775605fab551badf2877fc09e98a # chezmoi-linux-amd64
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive GIT_TERMINAL_PROMPT=0 HOME="${HOME:-/root}"
LOG=/var/log/agent-setup.log BASE=https://download.blender.org/release
: >"$LOG"
log() { echo "[agent-setup] $*" | tee -a "$LOG"; }
warn() { log "WARNING: $*"; } # the last line greps for these, so background jobs can warn too

if [ -e ~/.claude/settings.json ] || [ -L ~/.claude/settings.json ]; then
  log "FAILED: ~/.claude/settings.json already exists, not overwriting it"; exit 1 # before any install
fi

newest() { curl -fsSL "$1" | grep -oP "$2" | sort -V | tail -1; }
get_blender() ( # subshell: cd and trap stay local
  v=${PIN:-$(newest "$BASE/$(newest "$BASE/" 'Blender\d+\.\d+/')" 'blender-\K\d+\.\d+\.\d+(?=-linux-x64\.tar\.xz)')}
  [ -n "$v" ] || { warn "cannot read the newest version from $BASE (host allowed?)"; exit; }
  dir=/opt/blender-$v f=blender-$v-linux-x64.tar.xz url=$BASE/Blender${v%.*}
  if [ ! -x "$dir/blender" ]; then
    tmp=$(mktemp -d) && cd "$tmp" && trap 'rm -rf "$tmp" "$dir.part"' EXIT && log "downloading Blender $v" &&
      curl -fsSLO "$url/$f" && curl -fsSLO "$url/blender-$v.sha256" &&
      grep -F -- "$f" "blender-$v.sha256" | sha256sum -c --quiet - && mkdir -p "$dir.part" &&
      tar -xJf "$f" -C "$dir.part" --strip-components=1 && mv "$dir.part" "$dir" ||
      { warn "Blender $v download, checksum or extract failed"; exit; }
  fi
  ln -sfn "$dir" /opt/blender && ln -sf /opt/blender/blender /usr/local/bin/blender
)
get_dotfiles() ( # In a session, refresh with: chezmoi git pull && chezmoi apply --force ~/.claude
  bin=/usr/local/bin/chezmoi
  curl -fsSLo $bin "https://github.com/twpayne/chezmoi/releases/download/v$CM/chezmoi-linux-amd64" &&
    echo "$CM_SHA  $bin" | sha256sum -c --quiet - && chmod 755 $bin &&
    $bin init --promptDefaults --depth 1 "https://github.com/$DOTS.git" &&
    mkdir -p ~/.config/git && $bin apply --force ~/.claude ~/.config/git/ignore &&
    install -m755 "$($bin source-path)/sandbox/bin/bsx" /usr/local/bin/bsx
) </dev/null >>"$LOG" 2>&1

# Blender downloads meanwhile. The config comes first, because the list of packages is in it.
get_blender &
get_dotfiles || warn "chezmoi: the config from $DOTS failed (see $LOG)"
notes=/etc/claude-code/CLAUDE.md # what is special about these sessions; read in addition to ~/.claude/CLAUDE.md
if [ -e $notes ]; then warn "$notes already exists, left alone"; else
  install -Dm644 ~/.local/share/chezmoi/cloud/CLAUDE.md $notes || warn "could not install $notes"
fi
doctor=~/.claude/skills/env-doctor/scripts/env-doctor
# shellcheck disable=SC2086 # SETS and packages are lists
{ packages=$($doctor --packages $SETS) && apt-get update -qq &&
  apt-get install -y -qq --no-install-recommends --no-upgrade $packages; } >>"$LOG" 2>&1 ||
  warn "installing the packages for '$SETS' failed (see $LOG)"
apt-get clean
wait
# shellcheck disable=SC2211 # one Blender, so one match
/opt/blender/[0-9]*/python/bin/python3.[0-9]* -m pip install -q --no-cache-dir --disable-pip-version-check \
  pytest >>"$LOG" 2>&1 || warn "pip install pytest into Blender's Python failed"

# shellcheck disable=SC2086
$doctor $SETS >>"$LOG" 2>&1 || warn "env-doctor still misses something (see $LOG)"
log "$(blender --version 2>/dev/null | head -1) in ${SECONDS}s"
[ "$SECONDS" -lt 240 ] || warn "took ${SECONDS}s: close to the ~5 min limit for caching the result"
if grep -qF '[agent-setup] WARNING' "$LOG"; then log "done WITH WARNINGS (see $LOG)"; else log "done"; fi
exit 0
