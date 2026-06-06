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
| Terminal commands | zsh `preexec`/`precmd` hooks | `command: "echo z2h-hook-smoke-20260606"`, `status: 0` |
| Visual keystroke overlay | KeyCastr | keys appear in the screen recording |
| Capture health | `z2h doctor` and `z2h report` | checks tools, permissions, fresh logs, disk, and stream gaps |

OBS is installed as an optional recorder for future all-day/multitrack setups. The current default path uses native macOS screen-recording segments because it is simple and scriptable.

## Why This Is Useful Later

Raw video alone is hard to search.

The structured logs make later indexing possible:

- video sidecars tell us exact recording spans,
- input logs tell us what was typed,
- app/window logs tell us where attention was,
- browser logs recover URLs that may not be visible later,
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

It runs the doctor, starts browser URL capture, records screen segments, syncs metadata, rebuilds readable inputs, and writes the capture report.

Setup instructions and agent runbooks live in [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md), not here.
