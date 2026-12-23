#!/usr/bin/env bash
# Scan what a git repo would publish for details that usually should not be public.
#
#   scan.sh [-t TERM]... [REPO_DIR]
#
#   -t TERM   extra string to look for, case-insensitive (the real domain, a hostname,
#             a username, a project codename). Repeatable. These are the ones only the
#             user or the session can name, and the ones generic patterns miss.
#
# Looks at every commit reachable from a local branch or tag, because history is
# published along with the tip, and at commit metadata. Prints candidates for a human
# to judge; it does not decide anything.
# Exit status: 0 nothing flagged, 1 something flagged, 2 usage or not a repo.
set -uo pipefail

terms=()
while getopts t: opt; do
	case $opt in
	t) [[ -n $OPTARG ]] && terms+=("$OPTARG") ;;
	*) sed -n '2,13p' "$0"; exit 2 ;;
	esac
done
shift $((OPTIND - 1))
cd "${1:-.}" || exit 2
git rev-parse --git-dir >/dev/null 2>&1 || { echo "not a git repository: $PWD" >&2; exit 2; }
[[ -n $(git rev-list -n 1 --branches --tags 2>/dev/null) ]] || { echo "no commits on any branch or tag" >&2; exit 2; }

flagged=0
show() { # title, text
	if [[ -n $2 ]]; then
		flagged=1
		printf '\n## %s\n%s\n' "$1" "$(head -n 30 <<<"$2")"
		local n
		n=$(wc -l <<<"$2")
		((n > 30)) && printf '… %d more lines\n' $((n - 30))
	else
		printf '\n## %s\nnone\n' "$1"
	fi
}
# grep all published commits; print path:line:text once, however many commits contain it.
# The commit ids are appended after the pattern by xargs, so callers must not pass "--".
hist() { # git-grep options and pattern
	git rev-list --branches --tags |
		xargs -r sh -c 'git grep -I -n "$@" 2>/dev/null' _ "$@" |
		sed -E 's/^[0-9a-f]{40,64}://' | sort -u
}

echo "repo: $PWD"
echo "refs that could be pushed: $(git for-each-ref --format='%(refname:short)' refs/heads refs/tags | tr '\n' ' ')"
echo "commits in them: $(git rev-list --count --branches --tags)"

for t in "${terms[@]}"; do
	show "term \"$t\" in file contents (any commit)" "$(hist -i -F -e "$t")"
	show "term \"$t\" in commit messages or author fields" \
		"$(git log --branches --tags --format='%h %an <%ae> %s%n%b' | grep -i -F -- "$t")"
	show "term \"$t\" in file names" \
		"$(git log --branches --tags --name-only --format= | sort -u | grep -i -F -- "$t")"
done

show "private keys" "$(hist -E -e '-----BEGIN [A-Z ]*PRIVATE KEY')"
show "things shaped like access tokens" "$(hist -E \
	-e 'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9_-]{24,}|AIza[0-9A-Za-z_-]{35}')"
show "assignments that look like credentials" "$(hist -i -E \
	-e "(password|passwd|secret|api[_-]?key|auth[_-]?token)[\"']?[[:space:]]*[:=][[:space:]]*[\"'][^\"' ]{8,}")"

# 127/8, 0.0.0.0, broadcast and the documentation ranges (RFC 5737) are fine to publish.
show "IPv4 addresses other than loopback and documentation ranges" "$(hist -E \
	-e '(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)' |
	grep -vE '(^|[^0-9.])(127\.[0-9]+\.[0-9]+\.[0-9]+|0\.0\.0\.0|255\.255\.255\.[0-9]+|192\.0\.2\.[0-9]+|198\.51\.100\.[0-9]+|203\.0\.113\.[0-9]+)([^0-9.]|$)')"

show "email addresses" "$(hist -E -e '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}' |
	grep -viE '@(example\.(com|org|net)|[a-z0-9.-]*\.(invalid|test|example)|users\.noreply\.github\.com|noreply\.[a-z.]+|anthropic\.com)\b')"

show "home-directory paths and this machine's name" "$(hist -E \
	-e "/home/[a-z_][a-z0-9_-]*/|/Users/[A-Za-z][A-Za-z0-9._-]*/|C:\\\\Users\\\\"
	h=$(hostname 2>/dev/null)
	[[ ${#h} -gt 3 && $h != localhost* ]] && hist -i -F -e "$h")"

show "file names that suggest secrets, data or logs (any commit)" \
	"$(git log --branches --tags --name-only --format= | sort -u |
		grep -iE '(^|/)\.env($|\.)|\.(pem|key|p12|pfx|jks|kdbx|sqlite3?|db|log|pcap|har)$|id_(rsa|ed25519|ecdsa)|credential|secret' |
		grep -viE '\.env\.(example|sample|template)$')"

show "files over 1 MB at HEAD" "$(git ls-tree -r -l HEAD 2>/dev/null | awk '$4 ~ /^[0-9]+$/ && $4 > 1048576 {printf "%.1f MB  %s\n", $4/1048576, $5}')"

# Informational: always shown, never counted as a finding.
printf '\n## identities that become public with the commits (not a finding by itself)\n'
git log --branches --tags --format='%an <%ae>%n%cn <%ce>' | sort | uniq -c | sort -rn
git log --branches --tags --format='%b' | grep -iE '^(co-authored-by|signed-off-by):' | sort | uniq -c | sort -rn

imgs=$(git ls-files | grep -ciE '\.(png|jpe?g|gif|webp|pdf)$')
((imgs > 0)) && printf '\n%d image/PDF files are tracked. Their pixels are not scanned: look at each one.\n' "$imgs"

echo
((flagged)) && echo "RESULT: candidates found above. Judge each one; ask the user about anything that identifies them." ||
	echo "RESULT: nothing flagged by pattern. This does not cover things only a reader would recognise."
exit $flagged
