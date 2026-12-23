# Sourced by the other scripts. Override any of these before calling them.
export HG_HOME="${HG_HOME:-$HOME/.local/share/headless-gui}"   # venvs, run state, app profiles
export HG_DISPLAY="${HG_DISPLAY:-:99}"
export HG_SIZE="${HG_SIZE:-1280x800x24}"
export DISPLAY="$HG_DISPLAY"
mkdir -p "$HG_HOME/run"
