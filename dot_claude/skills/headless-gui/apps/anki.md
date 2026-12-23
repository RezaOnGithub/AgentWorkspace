# Anki + AnkiConnect (headless-gui application page)

Verified 2026-11-22 on Anki/aqt **26.09.4**, PyQt6 6.12, AnkiConnect (AnkiWeb 2055492159, API v6).
General skill: [../SKILL.md](../SKILL.md). Paths are relative to `~/.claude/skills/headless-gui/`;
`A=$HG_HOME/anki` (default `~/.local/share/headless-gui/anki`).

## TL;DR
```bash
S=~/.claude/skills/headless-gui/scripts
$S/anki/setup.sh               # once: uv venv + aqt + AnkiConnect (<1s with a warm uv cache; cold ≈ 620 MB download)
$S/anki/start.sh               # display + Anki; returns when AnkiConnect answers (~12s on a fresh profile, ~6s after)
uv run $S/anki/roundtrip.py    # create deck -> add note -> query -> delete; prints "round trip OK"
$S/shot.sh "$PWD/.local/anki.png"   # look at the GUI, then Read the PNG
$S/anki/stop.sh --display      # graceful SIGTERM + stop Xvfb/openbox
```
Exit codes: `setup.sh` 3 = missing Qt system lib (named in its output), 4 = missing tool; `start.sh` 1 = port 8765 is
held by something that isn't our Anki / Anki died / AnkiConnect never answered; `stop.sh` 1 = Anki ignored SIGTERM.

## Prefer AnkiConnect over clicking
Anki has no CLI for card work, but with AnkiConnect nearly everything is HTTP:
`POST http://127.0.0.1:8765` with `{"action":…, "version":6, "params":{…}}` → `{"result":…, "error":…}`.
Useful actions: `version deckNames createDeck deleteDecks(cardsToo=true) addNote findNotes notesInfo getDeckStats
guiBrowse guiDeckBrowser sync`. `scripts/anki/roundtrip.py` is a stdlib-only client (`ac()` helper) to copy from.
Use the GUI to *see*: `curl -s localhost:8765 -d '{"action":"guiBrowse","version":6,"params":{"query":"deck:Default"}}'`
opens the Browser; then `shot.sh "$PWD/.local/b.png" '^Browse'`. (The add-on also exposes JSON-RPC at `/api/v1`; see
`$A/profile/addons21/2055492159/config.md`. Not needed for the above.)

## What the scripts do, and why
- **uv, not system Python:** `uv venv $A/venv && uv pip install --python $A/venv/bin/python aqt` (pulls `anki`,
  PyQt6 + bundled Qt/WebEngine, ~620 MB). Launcher: `$A/venv/bin/anki`.
- **Isolated profile:** `anki -b $A/profile`, never the user's real `~/.local/share/Anki2`.
- **AnkiConnect download quirk:** AnkiWeb wants the numeric version params Anki itself sends:
  `https://ankiweb.net/shared/download/2055492159?v=2.1&p=<anki.utils.int_version()>` (260904 for 26.09.4).
  `v=2.1.66`, `p=26.09.4`, or no `p` give 400/404 ("Your version of Anki is too old" / "Failed to deserialize").
  `setup.sh` downloads into `$A/dl/ac/` (its own dir), prints the manifest to eyeball, and unpacks to
  `$A/profile/addons21/2055492159/`. Add-ons load only at startup: restart Anki after installing or changing one.
- **`meta.json` `mod`:** Anki checks AnkiWeb for add-on updates at startup (at most once per 24 h, and after an Anki
  upgrade) and shows an "Update Add-ons" modal when the installed `mod` is older. A hand-copied add-on has `mod: 0`,
  so `setup.sh` sets it to the install time (only if 0/missing; run setup while Anki is stopped). It's a precaution:
  the modal is intermittent because of the 24 h rate limit, but we reproduced it on fresh profiles.
- **Launch:** `QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox` (rootless Chromium) — keep it. `start.sh` refuses to run if
  port 8765 already answers and the pidfile isn't alive (that would be the user's real Anki or another instance;
  `roundtrip.py` against it would modify a real profile).
- **First run on a fresh profile:** two windows, both titled exactly `Anki`: the language picker (tall) and
  "Are you sure … English (United States)?" (short). Both block startup *before add-ons load*, so AnkiConnect stays
  silent until they're dismissed. `start.sh` finds them with `wmctrl -lG`, sends `Return` to the tall one and `y` to
  the short one (Return there would pick "No" and loop), and logs each action to `$HG_HOME/run/start.log`.
  Counting windows or using `xdotool key --window` was tried and failed (see the main skill's gotchas).
  The main window is titled `User 1 - Anki` (profile name + ` - Anki`).
- **Wait for paint:** AnkiConnect answers before the deck list renders; `start.sh` sleeps 3 s afterwards.
- **Logs:** `$HG_HOME/run/anki.log` (Anki stdout/stderr), `start.log`, `xvfb.log`, `openbox.log`. The profile's
  `crash.log` and `logs/` were empty in our runs.

## System libraries
- Beyond the pip wheels, only **`libxcb-cursor0`** (Qt ≥ 6.5 xcb plugin) was missing. Everything else in
  `ldd` of `libqxcb.so` and `libQt6WebEngineCore.so.6` resolved. It is in the `gui` set of `env-doctor`.
- No-root way to prove that's the only gap: `apt-get download libxcb-cursor0` into an empty dir,
  `dpkg-deb -x *.deb "$HG_HOME/libs"`, then run Anki with
  `LD_LIBRARY_PATH=$HG_HOME/libs/usr/lib/x86_64-linux-gnu`. (This is how it was first verified.)

## Windows seen (1280x800 screen, openbox)
Main window ~667x570, roughly centred (x≈307, y≈145); the Browser opens at ~750x493 at (530,324) and overflows the
screen's bottom edge, so enlarge/move it: `wmctrl -r '^Browse' -e 0,0,0,1000,600`. Others: "Add", "Update Add-ons"
(see `meta.json` above), first-run dialogs. Positions can differ from run to run: read `wmctrl -lG`, don't assume.

## Cautions
- AnkiConnect binds `127.0.0.1:8765` with no API key by default and can read/modify the whole profile: keep the
  isolated profile, and check the port is free (`start.sh` does).
- No `timeout`/SIGKILL on Anki: a stale `prefs21.db-journal` once produced "prefs21.db was corrupt and has been
  recreated". `stop.sh` sends SIGTERM and waits (it works even with a modal dialog open); if it exits 1, find the
  blocking window with `wmctrl -l`.
- One Anki per profile and per port. `start.sh`/`stop.sh` track it with `$HG_HOME/run/anki.pid`.
- `GpuControl.CreateCommandBuffer` in `anki.log` is harmless.
