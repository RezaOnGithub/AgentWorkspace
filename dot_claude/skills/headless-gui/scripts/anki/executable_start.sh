#!/bin/bash
# start.sh — display + Anki + wait until AnkiConnect (127.0.0.1:8765) answers. Idempotent.
# Refuses to run if something we didn't start already answers on 8765 (e.g. the user's real Anki).
. "$(dirname "$0")/../env.sh"; H="$(dirname "$0")/.."; A="$HG_HOME/anki"; PIDF="$HG_HOME/run/anki.pid"
[ -x "$A/venv/bin/anki" ] || { echo "run setup.sh first" >&2; exit 1; }
ac_up() { curl -s -m 2 localhost:8765 -d '{"action":"version","version":6}' | grep -q '"result"'; }
ours() { [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }
if ac_up && ! ours; then
  echo "Port 8765 already answers and it's not our Anki (pidfile $PIDF). Refusing to touch it — it may be the user's real profile." >&2; exit 1
fi
"$H/display.sh" start >/dev/null || exit 1
if ! ours; then
  QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox" "$A/venv/bin/anki" -b "$A/profile" >"$HG_HOME/run/anki.log" 2>&1 &
  echo $! >"$PIDF"
fi
# Wait for AnkiConnect. A fresh profile first shows two windows both titled exactly "Anki": the tall language picker
# (accept with Return) then the short "Are you sure ...?" box (accept with y; Return would choose "No" and loop back).
# Both block startup before add-ons load. The main window is titled "<profile> - Anki", so it never matches.
# Find them with wmctrl -lG (real WM clients, with geometry), focus with wmctrl -i -a, then type: `xdotool search`
# also returns stale/child ids and `xdotool key --window` (synthetic events) fails with BadWindow on Qt.
# Actions are logged to $HG_HOME/run/start.log. Each window id gets one key press.
anki_dialogs() { wmctrl -lG | awk '{t=$8; for(i=9;i<=NF;i++) t=t" "$i} t=="Anki"{print $1, $6}'; }
seen=""
for i in $(seq 90); do
  ac_up && break
  while read -r id h; do
    [ -n "$id" ] || continue
    case " $seen " in *" $id "*) continue;; esac
    seen="$seen $id"; sleep 1; wmctrl -i -a "$id"; sleep 0.5
    if [ "$h" -gt 150 ]; then k=Return; else k=y; fi
    echo "$(date +%T) window $id height $h -> key $k" >>"$HG_HOME/run/start.log"; xdotool key $k
  done < <(anki_dialogs)
  ours || { echo "Anki exited early; see $HG_HOME/run/anki.log" >&2; exit 1; }
  sleep 1
done
ac_up || { echo "AnkiConnect did not come up. Run: wmctrl -l ; $H/shot.sh \$PWD/.local/anki.png  (a dialog may be blocking). Log: $HG_HOME/run/anki.log" >&2; exit 1; }
sleep 3   # the deck-list webview paints a few seconds after AnkiConnect answers
echo "Anki + AnkiConnect up"
