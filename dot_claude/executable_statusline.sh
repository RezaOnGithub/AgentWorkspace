#!/bin/sh
# Claude Code status line: <model> · <effort>[ (no thinking)] · <used context %>
jq -r '
  [ (.model.display_name // .model.id // "?"),
    ((.effort.level // "default") + (if .thinking.enabled == false then " (thinking off)" else "" end)),
    ((.context_window.used_percentage // 0 | floor | tostring) + "% ctx")
  ] | join(" · ")'
