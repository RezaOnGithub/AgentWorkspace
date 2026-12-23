# User-wide guidance

## Scratch files: `.local/`, not `/tmp`
- Put temp files, downloads, build output and screenshots in `<project root>/.local/`.
  Outside a project, use `~/.local/share/<tool>/`.
- `.local/` is globally git-excluded (`~/.config/git/ignore`). If `git check-ignore .local/`
  fails in a repo, add it to that repo's `.git/info/exclude`.

## `pgrep -f` matches itself
- `pgrep -f`/`pkill -f` also match the shell running them, whose command line holds the pattern.
  Don't trust their result for checks, waits, or kills; wait on the process itself.
