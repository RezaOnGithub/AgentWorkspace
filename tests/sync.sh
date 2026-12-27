#!/usr/bin/env bash
# Do the places that must agree still agree? Run after changing versions, sets or the cloud script.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2
fail=0
same() { # what, values...
  local what=$1
  shift
  if [ "$(printf '%s\n' "$@" | sort -u | wc -l)" = 1 ] && [ -n "$1" ]; then echo "ok    $what: $1"; else
    echo "FAIL  $what: $*"
    fail=1
  fi
}
check() { # what, command...
  local what=$1
  shift
  if "$@"; then echo "ok    $what"; else
    echo "FAIL  $what"
    fail=1
  fi
}
arg() { sed -n "s/^ARG $1=//p" sandbox/Dockerfile; }
doctor=dot_claude/skills/env-doctor
playwright() { grep -ohE 'playwright[@=]+[0-9.]+[0-9]' "$@" | grep -oE '[0-9.]+$' | sort -u | paste -sd ' '; }

same "chezmoi" "$(arg CHEZMOI_VERSION)" "$(sed -n 's/^CM=\([^ ]*\) .*/\1/p' cloud/setup.sh)"
same "chezmoi checksum" "$(arg CHEZMOI_SHA256)" "$(sed -n 's/.*CM_SHA=\([^ ]*\) .*/\1/p' cloud/setup.sh)"
same "Playwright" "$(arg PLAYWRIGHT_VERSION)" "$(playwright $doctor/sets.txt sandbox/tests/toolchain.sh)" \
  "$(playwright dot_claude/skills/playwright-screenshot/SKILL.md dot_claude/skills/playwright-screenshot/scripts/screenshot.py \
    dot_claude/skills/headless-gui/recording.md dot_claude/skills/headless-gui/scripts/executable_record-scroll.py)"
check "cloud/setup.sh within 100 lines of 200 columns" \
  awk 'length > 200 {bad = 1} END {exit bad || NR > 100}' cloud/setup.sh

# Entries under "volumes:" must start with the name of a volume; a host path starts with . / ~ or $.
check "the sandbox mounts no host folder" \
  awk '/^ *volumes:/ {in_volumes = 1; next} in_volumes && /^ *#/ {next} in_volumes && !/^ *- / {in_volumes = 0}
       in_volumes && !/^ *- [a-z][a-z0-9_-]*:\// {print "      " $0; bad = 1} / type: *bind/ {print "      " $0; bad = 1}
       END {exit bad}' sandbox/compose.yaml

known=$(sed -n 's/^\[\(.*\)\]$/\1/p' $doctor/sets.txt)
used=$({ sed -n 's/^SETS="\([^"]*\)".*/\1/p' cloud/setup.sh
  sed -nE 's/^RUN env-doctor ([a-z ]+)$/\1/p; s/.*env-doctor --packages ([a-z ]+)\).*/\1/p' sandbox/Dockerfile; } | tr ' ' '\n' | sort -u | grep .)
check "the sets the cloud and the images use exist" [ -z "$(comm -13 <(sort <<<"$known") <(echo "$used"))" ]
# shellcheck disable=SC2016
check "every line of sets.txt has a probe and two package columns" \
  awk '/^(#|\[|$)/ {next} NF < 3 || ($2 == "-" && $3 == "-" && NF < 4) {print "      " $0; bad = 1} END {exit bad}' $doctor/sets.txt
exit $fail
