#!/bin/bash
# record.sh OUT.nut TITLE-REGEX|root SECONDS [FPS=60] [MOUSE=1] — lossless capture of one window, or of the whole screen.
# Encode afterwards with encode.sh: a slow encoder running live makes the capture drop frames.
# A window capture excludes the title bar and frame. MOUSE=0 leaves the pointer out. Runs in the foreground.
# The window must stay open and entirely on the screen; otherwise this fails, and OUT holds what came before.
. "$(dirname "$0")/env.sh"
[ $# -ge 3 ] || { sed -n '2,5p' "$0" >&2; exit 2; }
out=$(realpath -m "$1"); mkdir -p "$(dirname "$out")"; win=()
case $out in *.nut) ;; *) echo "OUT must end in .nut (it keeps microsecond timestamps)" >&2; exit 2;; esac
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264rgb || {
  echo "needs an ffmpeg with libx264 (Fedora's ffmpeg-free may lack it)" >&2; exit 1; }
if [ "$2" != root ]; then
  id=$(xdotool search --onlyvisible --name "$2" | tail -1); [ -n "$id" ] || { echo "no window matching '$2'" >&2; exit 1; }
  win=(-window_id "$id")
fi
prio=(); [ "$(id -u)" = 0 ] && prio=(nice -n -5)   # ahead of the recorded program, if we may
# passthrough + the demuxer's time base keep the real capture times; by default they are rounded to 1/FPS and look like drops.
# -xerror: without it, ffmpeg calls it a success when the window goes away.
"${prio[@]}" ffmpeg -hide_banner -loglevel error -xerror -nostdin -y -thread_queue_size 512 -f x11grab -framerate "${4:-60}" \
  -draw_mouse "${5:-1}" "${win[@]}" -i "$DISPLAY" -t "$3" -fps_mode passthrough -enc_time_base demux \
  -c:v libx264rgb -preset ultrafast -qp 0 "$out" ||
  { echo "recording failed: did the window close, or reach over the edge of the screen? (wmctrl -lG)" >&2; exit 1; }
echo "$out"
