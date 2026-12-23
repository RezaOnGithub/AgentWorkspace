#!/bin/bash
# display.sh start|stop|status — a headless X display (Xvfb) with the openbox window manager.
# Idempotent. Uses pidfiles (never pgrep -f). Stops with SIGTERM, never SIGKILL.
. "$(dirname "$0")/env.sh"; R="$HG_HOME/run"
up() { xdpyinfo >/dev/null 2>&1; }
case "${1:-status}" in
  start)
    up || { Xvfb "$HG_DISPLAY" -screen 0 "$HG_SIZE" >"$R/xvfb.log" 2>&1 & echo $! >"$R/xvfb.pid"
            for i in $(seq 20); do up && break; sleep 0.5; done; }
    up || { echo "Xvfb failed; see $R/xvfb.log" >&2; exit 1; }
    [ -f "$R/openbox.pid" ] && kill -0 "$(cat "$R/openbox.pid")" 2>/dev/null ||
      { openbox >"$R/openbox.log" 2>&1 & echo $! >"$R/openbox.pid"; sleep 0.5; }
    echo "display $HG_DISPLAY up";;
  stop)
    for n in openbox xvfb; do f="$R/$n.pid"; [ -f "$f" ] || continue; p=$(cat "$f")
      kill -TERM "$p" 2>/dev/null; for i in $(seq 20); do kill -0 "$p" 2>/dev/null || break; sleep 0.5; done; rm -f "$f"; done
    echo "display stopped";;
  status) up && { echo "display $HG_DISPLAY up"; wmctrl -l; } || { echo "display $HG_DISPLAY down"; exit 1; };;
  *) echo "usage: $0 start|stop|status" >&2; exit 2;;
esac
