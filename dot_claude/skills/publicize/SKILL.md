---
name: publicize
description: Pre-publication checklist. Run it BEFORE anything leaves the machine for a public place — the first push to a public GitHub/GitLab repo, flipping a repo from private to public, pushing a new branch or tag to a public repo, publishing a package or container image, posting a gist, or sharing a write-up, diagram or screenshot publicly. Use it whenever the user says "push it", "publish", "make it public", "open-source this", "create a repo and push", "send it to my friend/the internet", or gives a public repo URL, even if they did not ask for a check. It catches real domains, hostnames, IPs, account names and secrets in code, docs, diagrams, defaults and git history while fixing them is still cheap.
---

# Publicize: check before it goes public

Publishing is one-way. Once a commit has been on a public host, amending and force-pushing does
not take it back: the old commit stays reachable by its hash, hosts keep a public log of
force-pushes that reveals that hash, and scrapers may already have a copy. So the checks run
**before the first push**, and the judgment calls go to the user **before** the first push.

Why this skill exists: a real domain, used as the working value all session, once reached a public
repo in script defaults, docs, diagram text and a module path, because nobody had asked whether it
could be public. One question before the push would have avoided the cleanup.

## Procedure

1. **Work out what is about to be published.** Which refs, which commits (all of their history,
   not only the tip), which files. `git log --oneline <refs>` and `git ls-files`.
2. **List the session's real-world values.** Everything concrete that identifies the user or
   their infrastructure and was used while working: domains, hostnames, IP addresses, usernames,
   account and organisation names, email addresses, cloud project or account IDs, paths, the
   names of other people or internal projects. These are the terms generic patterns cannot know.
3. **Run the scan** with those values as terms, then read its output:
   ```
   ~/.claude/skills/publicize/scripts/scan.sh -t real.domain -t hostname -t 198.51.100.7 [repo]
   ```
   It searches file contents in every commit on every local branch and tag, commit messages,
   author fields and file names, and prints candidates. It decides nothing.
4. **Go through the checklist below** for what a scan cannot see.
5. **Ask the user before publishing** about anything that identifies them or that you are unsure
   about, in one batch, naming each item and where it appears. Default to a placeholder when the
   user has not said the real value may be public; do not assume that a value is fine to publish
   because it was fine to use.
6. **Fix, re-scan, publish, then verify** what actually became public (last section).

If the scan and checklist come back clean and nothing needs a decision, say so in one line and
publish. The point is the check, not ceremony.

## Checklist

### Things that identify the user or their systems
- Real domains, hostnames and URLs: script defaults, config examples, README walkthroughs, test
  fixtures, comments, and **text inside diagrams** (SVG is text; screenshots are pixels).
- IP addresses, public and private. Use the documentation ranges instead: `192.0.2.0/24`,
  `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`. For names use `example.com`, `.test`,
  `.invalid`.
- Package and module paths that embed a domain or account (`go.mod` module line, Java packages,
  npm scopes, container image names).
- Home-directory paths, usernames, machine names, other users on the box.
- Account identifiers: cloud account or project IDs, ACME account URLs, bucket names, internal
  ticket or wiki links.
- Pasted output in docs: logs, command transcripts and tables often carry addresses, hostnames
  and tokens that were never in the code.
- How to fix without breaking the user's own setup: keep the real value in an untracked local
  file (for example `.local/<name>.env`) or an environment variable that the scripts read, and
  put the placeholder in the tracked default. Then check the user's running instance still works.

### Secrets
- Keys, tokens, passwords, `.env` files, certificates with private keys, session cookies,
  database dumps. Check history, not just the working tree.
- A secret that was ever pushed is burned. Rotating it comes first; removing it from the repo
  is cleanup.
- When checking for specific secret values with `grep -F -f patterns`, make sure the pattern
  file has no empty line. An empty pattern matches every line, and the result looks like
  "every file contains the secret" (or, read carelessly, gets dismissed as noise).

### Git history and metadata
- Everything reachable from the pushed refs is published: earlier commits, files added and later
  deleted, old commit messages. For a first publication of scratch work, a single fresh commit
  is usually what the user wants; ask if the history looks like something worth keeping.
- Author and committer name and email on every commit become public, as do `Co-Authored-By`
  lines. Show the user the list (the scan prints it) if it has not been published before.
- Which refs get pushed: only the ones asked for. Do not create `main` or `master` on the remote
  as a side effect. On GitHub the first branch pushed to an empty repo becomes the default.

### Files that should not be there
- `git ls-files` against `.gitignore`: scratch directories, build output, editor state, local
  databases, logs, large binaries, anything under a secrets or state directory.
- Images and PDFs: look at each one. Screenshots show URLs, tabs, usernames, notifications.
  Photos carry EXIF location and device data.

### What the docs claim
- Security and capability claims match what was built and tested, and known gaps are stated.
  Public readers take a README at its word.
- Instructions work for an outsider: placeholders are explained, nothing depends on a file only
  the user has.
- No licence file is added, and no third-party code or assets are included, without the user
  having decided so.

### The destination
- Right host, owner and repo name, and the visibility the user expects. Look before pushing:
  `gh repo view OWNER/REPO --json visibility,isEmpty,defaultBranchRef`.
- Object format. A push failing with "the receiving end does not support this repository's hash
  algorithm" means local and remote differ (SHA-1 vs SHA-256). Find out which side is which
  before changing anything: `git rev-parse --show-object-format` locally, and the remote's
  `object-format=` capability in `GIT_TRACE_PACKET=1 git ls-remote <url>`. Do not guess.

## Other kinds of publication
- **Packages** (npm, PyPI, crates): inspect the actual archive (`npm pack --dry-run`,
  `tar tf dist/*.tar.gz`), which often includes files git ignores. Versions usually cannot be
  replaced or fully withdrawn.
- **Container images**: every layer is published, including files deleted in a later layer and
  build arguments recorded in the image history.
- **Gists, pastes, issue comments, forum posts, blog posts**: the same checklist applies to the
  text and attachments. Pasted logs are the usual leak.
- **A live service the docs point at**: publishing the link brings visitors and scanners. Make
  sure the user wants it linked.

## After publishing
- Confirm what is public: remote refs and default branch, the rendered page, and that the
  sensitive terms are absent (`git ls-remote`, `gh repo view`, re-run the scan on a fresh clone
  if in doubt).
- If something slipped through:
  1. Tell the user at once, with exactly what is exposed and where.
  2. Rotate any secret first.
  3. Purge. An amend plus force-push only changes the branch tip; the old commit remains
     fetchable by hash and the force-push is listed publicly with that hash. For a new repo,
     deleting and recreating it is the reliable fix, and deletion is the user's action to take
     or approve. For an established repo, rewrite history and ask the host to drop cached
     objects.
  4. Check it is really gone: request the old commit by hash and expect "not found".
  5. Re-initialise the local repo too if its old commits should not be pushed again by accident.

## Reporting
Before publishing, give the user a short list: what will be published (refs, commit count), what
the checks found, what you changed, and the questions that need their answer. After publishing,
one or two lines: where it is, what the default branch is, and what you verified.
