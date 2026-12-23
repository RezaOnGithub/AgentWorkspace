---
name: env-doctor
description: Check that this machine has the tools, libraries, headers and LaTeX packages a project needs, and get the exact install command for what is missing. Use it before dispatching agents or starting long or unattended work, on a new machine, container or cloud session, and when a build fails on a missing command, header, library or .sty file. Takes about a second.
---

# env-doctor

The point is to find a missing library now, while the user is here, and not hours into a run.

```bash
D=${CLAUDE_SKILL_DIR}/scripts/env-doctor
$D -C path/to/project   # what that project's files call for, plus the basics
$D cpp graphics         # these sets, for work whose files do not exist yet
$D all                  # everything on the list
$D --sets               # the names of the sets
```

It installs nothing. It prints what is missing, one command for the package manager (Debian, Ubuntu,
Fedora) and hints for the rest, and exits 1 if anything is missing. For LaTeX it also looks up every
class and package the project's `.tex` files load.

## What to do with the result

- **Before dispatching agents**, run it for the project and for what the task will add. If something the
  task needs is missing, tell the user before starting, with the printed command.
- **With `sudo` behind a password** (an ordinary machine), give the user the command to run. Do not
  build workarounds in the home directory.
- **As root in a disposable session** (a cloud sandbox), run it yourself.
- **In a container without root**, nothing can be added to the running container. Say which package
  is missing; it belongs in `sets.txt`, and the image has to be built again.
- Something missing that the task does not touch is worth a line at most, not a stop.

A clean result covers what is on the list, not the versions a project wants. Where the project has its
own setup or check command, run that too.

## The list

`sets.txt` in this folder is the only list. The container images and the cloud setup of the repository
this skill comes from install from it as well. When work turned out to need something that was not
checked, propose a line for it: the probe, and the package names. Its header explains the format.
