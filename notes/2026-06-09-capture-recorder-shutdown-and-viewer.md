# Capture Recorder Shutdown and Viewer

Date: 2026-06-09

## What Was Stopped

- Disabled the Zero to Hero Hammerspoon auto-loader in `~/.hammerspoon/init.lua` by commenting the `dofile("/Users/alejo/superconductor/projects/zero-to-hero/tools/hammerspoon/zero-to-hero.lua")` block.
- Disabled Zero to Hero zsh command capture for new shells by commenting the `z2h-hooks.zsh` source line in `~/.zshrc`.
- Quit/reloaded Hammerspoon so the already-running z2h local input/activity logger stopped.
- Unloaded and disabled the DayTracker launch agent `com.daytracker.capture`.

Verification after shutdown found no active `z2h`, DayTracker, Screenpipe, `screencapture`, `browser_timeline.py`, `chrome_actions.py`, or Hammerspoon process. The only remaining process matches were unrelated application helper services from apps such as Claude, Slack, Wispr Flow, and Granola.

One limitation: z2h zsh hooks that were already loaded in an existing open shell can remain active inside that shell until the shell is closed or its hooks are removed from that shell process. New shells will not load the hook because the `~/.zshrc` line is now commented.

## Output Folders Opened

- `/Users/alejo/Movies/zero-to-hero/day-2026-06-09`
- `/Users/alejo/Movies/zero-to-hero/day-2026-06-06/raw`
- `/Users/alejo/Documents/day-tracker/data/captures`
- `/Users/alejo/.screenpipe/data`

I also opened `/Users/alejo/Movies/zero-to-hero/day-2026-06-06/raw/screen-20260606-080135.mov` directly so the available z2h video recording is visible.

## Viewer

Added `tools/capture_viewer.py`, a stdlib-only local HTTP viewer. It scans:

- Zero to Hero at `/Users/alejo/Movies/zero-to-hero`
- DayTracker at `/Users/alejo/Documents/day-tracker/data`
- Screenpipe at `/Users/alejo/.screenpipe`

The viewer keeps raw data and interpretation connected through source path plus JSONL line range, generated media listing, or Screenpipe SQLite table/offset. It intentionally does not index Screenpipe's `secrets` table and does not call any external LLM or upload data.

Smoke-test index:

- Sources: 3,625
- Chunks: 6,877
- Media files: 8,642
- Media kinds: 4 z2h video files, 5,468 images, 3,170 audio files

The running viewer URL for this session is `http://127.0.0.1:8768/`.

## Sub-Agent Findings

### Zero to Hero

- June 9 has only `activity.jsonl` and `inputs.jsonl`; `raw/`, `browser/`, `terminal/`, `reports/`, `exports/`, and `transcript/` are empty.
- June 6 has the complete older capture: videos, input/activity logs, browser URL timeline, terminal commands, reports, and recording sidecars.
- No `browser/actions.jsonl` was found under the z2h capture root.
- June 9 latest activity line was line 102 at `2026-06-09T04:52:59.220Z`.
- June 9 latest input line was line 18 at `2026-06-09T04:51:03.848Z`.
- All z2h `.mov` files found were on June 6 and include H.264 video plus AAC stereo audio.

Recommended z2h viewer rules:

- Use JSONL line numbers as durable anchors.
- Collapse consecutive identical app/window activity ticks into intervals.
- Aggregate inputs by type unless reconstructing typed text is explicitly requested.
- Pair terminal start/end records by `command_id`.
- Map video metadata timestamps to `.mov` offsets.

### DayTracker and Screenpipe

- DayTracker output is in `/Users/alejo/Documents/day-tracker/data`, with captures from March 8-26, 2026.
- DayTracker records screenshots, active window, visible apps, and AI summaries. It does not appear to record video, audio, terminal commands, or browser action streams.
- Screenpipe output is in `/Users/alejo/.screenpipe`, with DB-backed capture from June 6-7, 2026.
- Screenpipe contains a local SQLite DB, short MP4 audio chunks, JPG snapshots, logs, and pipe templates.
- Screenpipe table counts observed by the sub-agent included `audio_chunks` 3,170, `frames` 2,170, `ocr_text` 1,965, `audio_transcriptions` 240, `ui_events` 31,706, `elements` 136,892, `meetings` 0, and `video_chunks` 0.

Caveat from the sub-agent: querying Screenpipe's SQLite DB appeared to checkpoint its WAL despite a read-only intent, changing DB/WAL mtimes and file sizes while leaving logical DB content unchanged. The viewer now opens the DB via `mode=ro&immutable=1` to avoid further SQLite write/checkpoint behavior.

