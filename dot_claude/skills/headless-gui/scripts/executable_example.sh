#!/bin/bash
# End-to-end demo of the generic loop using xmessage (no app install needed):
#   start display -> launch app -> wait for window -> screenshot -> click a button by position -> verify exit.
set -e; D="$(cd "$(dirname "$0")" && pwd)"; . "$D/env.sh"; OUT="${1:-$HG_HOME/example}"; mkdir -p "$OUT"
"$D/display.sh" start
xmessage -name hgdemo -buttons "Yes:10,No:20" "Headless GUI demo" 2>/dev/null & APP=$!   # (stderr: harmless font-charset warning)
id=$("$D/wait-window.sh" hgdemo 10)
sleep 0.5; "$D/shot.sh" "$OUT/before.png" hgdemo                    # look at it with the Read tool
# Click in window-relative pixels. These came from LOOKING at before.png: the "Yes" button is centred at (22,49).
"$D/click.sh" hgdemo 22 49
rc=0; wait $APP || rc=$?; echo "xmessage exit code: $rc (10 = Yes was clicked)"
