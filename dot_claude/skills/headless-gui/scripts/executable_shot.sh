#!/bin/bash
# shot.sh OUT.png [WINDOW-TITLE-REGEX]  — whole screen, or one window if a title regex is given (prints the absolute path).
# A window shot excludes the title bar/frame; its (0,0) is the client area's top-left. If several visible windows match, the
# last-listed wins, so use a specific regex (e.g. '^Browse', not 'Anki').
. "$(dirname "$0")/env.sh"
out=$(realpath -m "${1:?usage: shot.sh OUT.png [WINDOW-TITLE-REGEX]}"); mkdir -p "$(dirname "$out")"   # relative paths resolve against the CWD: prefer absolute
if [ -n "$2" ]; then
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -n "$id" ] || { echo "no window matching '$2'" >&2; exit 1; }
  import -window "$id" "$out"
else import -window root "$out"; fi
echo "$out"
