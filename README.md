# Zero to Hero Capture Kit

Local starter kit for recording the “Zero to Hero: Becoming an AI Power User” daily workflow.

## Project Intent

Zero to Hero is a daily public learning series about becoming an AI power user
from a fresh Mac setup onward. The goal is to document the real workflow, publish
safe short highlights, keep redacted source recordings where appropriate, and
build a dependency trail so viewers can start from day zero and try one practical
AI workflow at a time.

## Quick Start

On a fresh Mac, follow [docs/fresh-mac-setup.md](docs/fresh-mac-setup.md).

For a prepared Mac, run the capture doctor:

```sh
./bin/z2h doctor
```

Start the zero-friction capture session:

```sh
./bin/z2h session
```

This runs the doctor, starts the browser URL watcher, records screen video in
segments, and writes a capture report when the session ends.

Defaults:

- Total cap: 8 hours.
- Segment length: 15 minutes.
- Browser URL polling: every 2 seconds.

Override the duration or segment size:

```sh
Z2H_RECORD_SECONDS=1800 Z2H_SEGMENT_SECONDS=300 ./bin/z2h session
```

Stop with `Ctrl-C` in the terminal running the session.

If you only want one native macOS recording file:

```sh
./bin/z2h start
```

Stop the screen recording with `Command-Control-Escape` or the macOS menu-bar stop button.
By default `z2h start` caps the recording at 8 hours. Override it with:

```sh
Z2H_RECORD_SECONDS=1800 ./bin/z2h start
```

Open today’s capture folder:

```sh
./bin/z2h folder
```

Write a capture-stream health report:

```sh
./bin/z2h report
```

Turn raw input logs into something readable:

```sh
./bin/z2h inputs
```

This writes:

- `inputs-readable.md`
- `typed-fragments.tsv`

If recording sidecars exist, these files include sync offsets such as
`screen-20260606-080135.mov +00:00:16.000`.

Keep rebuilding those files while you record:

```sh
./bin/z2h watch-inputs 30
```

Backfill or refresh sync metadata for videos in today’s `raw/` folder:

```sh
./bin/z2h sync
```

Each recording gets a sidecar next to the video:

```text
raw/screen-YYYYMMDD-HHMMSS.mov.z2h.json
```

The sidecar stores UTC start/end timestamps, Unix epoch timestamps, file timestamps,
and ffprobe metadata so input/activity logs can be aligned to video time.
New input/activity events also include `ts_unix_ms` for tighter sync than the
human-readable ISO timestamp alone.

Record a terminal-only session:

```sh
./bin/z2h terminal
```

Install or repair local capture hooks:

```sh
./bin/z2h bootstrap
./bin/z2h install-hammerspoon
./bin/z2h install-shell-hooks
```

## What Gets Captured

Daily files are written under:

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/
```

The starter kit creates:

- `raw/*.mov` from native macOS screen recording segments
- `raw/*.z2h.json` sidecars for video sync metadata
- `browser/url-timeline.jsonl` from browser URL polling
- `terminal/commands.jsonl` from zsh command hooks
- `terminal/*.cast` from asciinema
- `inputs.jsonl` from Hammerspoon local input logging
- `activity.jsonl` from Hammerspoon app/window logging
- `markers.jsonl` when you hit the marker hotkey
- `reports/doctor-report.md` and `reports/capture-report.md`

## Hotkeys

The Hammerspoon module uses the Hyper key chord, `Cmd-Control-Option-Shift`:

- `Hyper-R`: toggle local input/activity logger
- `Hyper-M`: mark an interesting moment

The logger starts automatically when Hammerspoon loads and shows a `Z2H REC` menubar item.

## Notes

This is a local, visible capture setup for your own Mac. It is not a hidden recorder. Review anything before publishing.
