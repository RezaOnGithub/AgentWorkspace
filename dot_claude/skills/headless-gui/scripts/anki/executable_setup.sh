#!/bin/bash
# One-time Anki install into $HG_HOME/anki using uv (not system Python): venv + aqt + AnkiConnect add-on.
# Safe to re-run. Needs network; needs no root.
set -euo pipefail
for t in uv curl unzip ldd; do command -v $t >/dev/null || { echo "missing tool: $t (ask the user to install it)" >&2; exit 4; }; done
. "$(dirname "$0")/../env.sh"; A="$HG_HOME/anki"; mkdir -p "$A/dl" "$A/profile/addons21"
[ -x "$A/venv/bin/anki" ] || { uv venv "$A/venv" && uv pip install --python "$A/venv/bin/python" aqt; }

# Qt's xcb plugin needs libxcb-cursor0. Report (don't fix: it needs root) if it's missing.
q=$(find "$A/venv" -name libqxcb.so | head -1)
if ldd "$q" | grep -q "not found"; then
  echo "MISSING SYSTEM LIB(S):"; ldd "$q" | grep "not found"
  echo "Usually libxcb-cursor0: run env-doctor gui (the env-doctor skill). No-root fallback: apps/anki.md"; exit 3
fi

# AnkiConnect = AnkiWeb add-on 2055492159. The download URL wants v=2.1 and p=<numeric Anki int version>.
AC="$A/profile/addons21/2055492159"
if [ ! -f "$AC/manifest.json" ]; then
  p=$("$A/venv/bin/python" -I -c 'import anki.utils as u; print(u.int_version())')
  rm -rf "$A/dl/ac" && mkdir -p "$A/dl/ac"                      # downloaded files go in their own empty dir
  curl -fsSL -o "$A/dl/ac/ankiconnect.ankiaddon" "https://ankiweb.net/shared/download/2055492159?v=2.1&p=$p"
  unzip -q "$A/dl/ac/ankiconnect.ankiaddon" -d "$A/dl/ac/x"
  echo "Add-on manifest:"; cat "$A/dl/ac/x/manifest.json"; echo   # eyeball it: this is third-party code
  mkdir -p "$AC" && cp -r "$A/dl/ac/x/." "$AC/"
fi
# Anki checks AnkiWeb for add-on updates at startup (at most once per 24h, and after an Anki upgrade) and shows an
# "Update Add-ons" modal if the installed add-on's meta.json "mod" is older than AnkiWeb's. A hand-copied add-on has
# mod 0, so give it the install time. Only touch it when it's 0/missing, and do it while Anki is NOT running.
"$A/venv/bin/python" -I - "$AC/meta.json" <<'PY'
import json, os, sys, time
p = sys.argv[1]; m = json.load(open(p)) if os.path.exists(p) else {}
if not m.get("mod"): m["mod"] = int(time.time()); json.dump(m, open(p, "w"))
PY
echo "Anki ready: $A (venv, profile with AnkiConnect). Next: start.sh"
