#!/bin/bash
# click.sh TITLE-REGEX X Y [button=1] — click at (X,Y) in *window-relative* pixels, i.e. the same
# coordinates you see in a `shot.sh OUT.png TITLE-REGEX` image. (A full-screen shot: use `xdotool mousemove X Y click 1`.)
# Uses xwininfo's absolute origin: `xdotool getwindowgeometry` is off by the title-bar height under a window manager.
. "$(dirname "$0")/env.sh"
id=$(xdotool search --onlyvisible --name "${1:?usage: click.sh TITLE X Y [button]}" | tail -1)
[ -n "$id" ] || { echo "no window matching '$1'" >&2; exit 1; }
read -r ax ay < <(xwininfo -id "$id" | awk '/Absolute upper-left X/{x=$4} /Absolute upper-left Y/{y=$4} END{print x, y}')
xdotool mousemove $((ax + $2)) $((ay + $3)) click "${4:-1}"
