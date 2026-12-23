#!/bin/bash
# stop.sh [--display] — graceful SIGTERM of Anki (flushes the profile). Never SIGKILLs.
# Exits 1 and leaves the pidfile (and the display) alone if Anki ignores SIGTERM for ~20s.
. "$(dirname "$0")/../env.sh"; f="$HG_HOME/run/anki.pid"
if [ -f "$f" ]; then p=$(cat "$f"); kill -TERM "$p" 2>/dev/null
  for i in $(seq 40); do kill -0 "$p" 2>/dev/null || break; sleep 0.5; done
  if kill -0 "$p" 2>/dev/null; then echo "Anki (pid $p) still running after SIGTERM; look for a blocking dialog (wmctrl -l)" >&2; exit 1; fi
  rm -f "$f"
fi
[ "$1" = "--display" ] && "$(dirname "$0")/../display.sh" stop
echo "anki stopped"
