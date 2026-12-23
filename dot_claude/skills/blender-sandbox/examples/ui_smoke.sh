#!/usr/bin/env bash
# GUI smoke test for the hello_probe example: real clicks, assertions through the bridge.
# Button positions are taken relative to the sidebar rect reported by `bsx ui`, which
# survives screen-size changes better than absolute pixels.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
bsx() { python3 "$HERE/../scripts/bsx" "$@"; } # this copy, whatever is on PATH
trap 'bsx down >/dev/null' EXIT
bsx dev-link "$HERE/hello_probe" >/dev/null
bsx up "$@" # e.g. --server xwayland
bsx eval 'assert panels(category="Hello"), "Hello panel not registered"' >/dev/null
bsx tab Hello >/dev/null
read -r SX SY < <(bsx ui --json | python3 -c '
import json, sys
for w in json.load(sys.stdin):
    for a in w["areas"]:
        for r in a["regions"]:
            if a["type"] == "VIEW_3D" and r["type"] == "UI":
                print(r["rect"][0], r["rect"][1])')
# Offsets measured on a gridded screenshot at UI scale 1.0 (see reference/gui-driving.md).
ADD=($((SX + 116)) $((SY + 93)))     # "Add Named Cube"
RENDER=($((SX + 116)) $((SY + 116))) # "Quick Render"
bsx click "${ADD[@]}"
bsx eval 'assert "HelloCube" in D.objects, sorted(o.name for o in D.objects); "add: ok"'
OUT=$(mktemp -d)
bsx eval "import os; os.environ['HELLO_PROBE_OUT'] = '$OUT'; C.scene.render.engine = 'CYCLES'; C.scene.cycles.samples = 8; C.scene.render.resolution_percentage = 25" >/dev/null
bsx click "${RENDER[@]}" --settle 0.2
bsx wait --file "$OUT/report.json" --timeout 120 >/dev/null
bsx wait --idle >/dev/null
bsx eval "import json; r = json.load(open('$OUT/report.json')); assert r['engine'] == 'CYCLES', r; 'render: ok ' + str(r['seconds']) + 's'"
SHOT=$(bsx shot --scale 50)
ERRORS=$(bsx log --errors) # not piped into `grep -q`: with pipefail that can hide a match
if [[ $ERRORS == *Traceback* ]]; then echo "$ERRORS"; exit 1; fi
echo "PASS  screenshot: $SHOT"
