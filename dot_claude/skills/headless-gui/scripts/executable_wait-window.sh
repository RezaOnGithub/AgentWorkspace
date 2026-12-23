#!/bin/bash
# wait-window.sh TITLE-REGEX [TIMEOUT_S=30] — block until a visible window matches; print its id.
. "$(dirname "$0")/env.sh"
for i in $(seq "${2:-30}"); do
  id=$(xdotool search --onlyvisible --name "$1" | tail -1)
  [ -n "$id" ] && { echo "$id"; exit 0; }; sleep 1
done
echo "timeout waiting for window '$1'" >&2; exit 1
