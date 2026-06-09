# Zero to Hero Capture Kit

This repo is for recording the raw material behind **Zero to Hero: Becoming an AI Power User**.

The idea is simple: start from a fresh Mac, record the real workflow, and keep enough structured data that an agent can later reconstruct what happened.

This repo is capture-first. Editing, indexing, redaction, OCR, and transcript polishing come later.

## What We Are Trying To Capture

We want a machine-readable record of a work session:

- what was visible on screen,
- what app/window was active,
- what was typed,
- what browser page was open,
- what terminal commands ran,
- when each recording started and stopped,
- whether the capture stack was healthy.

The output goes under:

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/
```

## Sample

Small synced sample clip:

[docs/assets/sample-capture.mp4](docs/assets/sample-capture.mp4)

Timeline for that clip:

[docs/assets/sample-timeline.md](docs/assets/sample-timeline.md)

That sample shows a short screen recording lined up with input/activity logs. The useful bit is the sync: the video, keystrokes, active-window log, and readable digest all point to the same moment.

## What We Record

| Stream | Tool | Example |
|---|---|---|
| Screen video | macOS `screencapture` segments | `raw/session-...-segment-0001.mov` |
| Video sync metadata | `ffprobe` + `.z2h.json` sidecars | `started_at_utc: 2026-06-06T07:01:35Z` |
| Keystrokes and mouse/scroll events | Hammerspoon event tap | `key_down`, `characters: "i"`, `app: "Google Chrome"` |
| Readable typing bursts | `tools/readable_inputs.py` | `is this key stroke being captured? how?` |
| Active app/window | Hammerspoon timer | `app: "Google Chrome"`, `window: "New Tab - Google Chrome"` |
| Browser URL timeline | AppleScript browser poller | `browser: "Google Chrome"`, `url: "chrome://newtab/"` |
| Chrome website actions | AppleScript-injected page recorder | `event_type: "click"`, `target.selector: "button[name=\"save\"]"` |
| Terminal commands | zsh `preexec`/`precmd` hooks | `command: "echo z2h-hook-smoke-20260606"`, `status: 0` |
| Terminal replay | asciinema, opened at login by default | `terminal/terminal-YYYYMMDD-HHMMSS.cast` |
| Captured command output | `z2h run -- ...` | `terminal/command-output/.../stdout.log` and `stderr.log` |
| Agent transcript archive | local Codex/Claude session files | `agents/codex/...`, `agents/claude/...` |
| Archive manifest | `tools/archive_manifest.py` | `reports/archive-manifest.json` |
| Remote backup staging | content-addressed `rclone` upload | `objects/sha256/...`, `manifests/day-.../*.json` |
| Visual keystroke overlay | KeyCastr, optional | keys appear in the screen recording when `Z2H_OPEN_KEYCASTR=1` |
| Capture health | `z2h doctor` and `z2h report` | checks tools, permissions, fresh logs, disk, and stream gaps |

OBS is installed as an optional recorder for future all-day/multitrack setups. The current default path uses native macOS screen-recording segments because it is simple and scriptable.

## Why This Is Useful Later

Raw video alone is hard to search.

The structured logs make later indexing possible:

- video sidecars tell us exact recording spans,
- input logs tell us what was typed,
- app/window logs tell us where attention was,
- browser logs recover URLs that may not be visible later,
- Chrome website action logs capture replay-oriented click/input/submit/scroll events from normal website tabs,
- terminal logs preserve commands and exit codes,
- capture reports tell us whether a session is complete enough to trust.

The goal is not to perfectly understand everything during recording. The goal is to avoid losing information that cannot be reconstructed later.

## How We Check Capture Quality

Every session can produce:

```text
reports/doctor-report.md
reports/capture-report.md
```

`doctor-report.md` checks the machine before recording:

- required commands exist,
- helper apps are installed,
- Hammerspoon is loaded,
- macOS permissions look usable, including Screen Recording, Microphone,
  Accessibility, and Hammerspoon input capture,
- logs are fresh,
- disk space is enough.

The terminal output only shows failures and warnings by default, plus the full path to `doctor-report.md`. Use `./bin/z2h doctor --verbose` when you want every passing check printed in the terminal too.

On a fresh Mac, `./bin/z2h doctor --open-permissions` opens the relevant
Privacy & Security panes. The doctor writes and deletes a one-second test
recording by default to verify the native recorder and audio stream end to end;
use `./bin/z2h doctor --skip-smoke-recording` only when you need a non-recording
health check.

`capture-report.md` checks the day folder after recording:

- how many video sidecars exist,
- the first and last timestamp for each stream,
- whether browser, input, activity, and terminal streams overlap with video,
- obvious missing capture layers.

## Current Shape

The main recording command is:

```sh
./bin/z2h session
```

It runs the doctor, starts browser URL capture, starts Chrome website action capture, records screen segments, syncs metadata, rebuilds readable inputs, and writes the capture report.

It also writes `reports/archive-manifest.json`, copies recent Codex/Claude transcript files into `agents/` by default, and runs a final backup when `Z2H_BACKUP_REMOTE` is configured. During a session, `Z2H_BACKUP_INTERVAL=300` starts a background backup watcher.

Chrome website action capture writes to:

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/browser/actions.jsonl
```

It uses the normal Google Chrome app. In Chrome, enable `View > Developer > Allow JavaScript from Apple Events`; the doctor will warn when that bridge is unavailable.

To make macOS open Terminal and start the capture command on the next login:

```sh
./bin/z2h install-login-terminal
```

That installs an environment file at:

```text
~/Library/Application Support/ZeroToHero/env
```

Set `Z2H_BACKUP_REMOTE` there after configuring `rclone`. By default login startup opens one Terminal running `./bin/z2h session` and a second Terminal running `./bin/z2h terminal`, so there is a replayable shell available immediately.

Setup instructions and agent runbooks live in [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md), not here.
