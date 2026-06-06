# ScreenPipe vs Zero To Hero Capture Comparison

Date: 2026-06-06

## Scope

ScreenPipe repository cloned to:

```text
/Users/alejo/code/tries/2026-06-06-screenpipe
```

Clone commit:

```text
f62ba66f45497cd32597a52224a58d8bcccc3e5e
```

This is a code/docs inspection, not a live ScreenPipe run. I compared that clone
against the current Zero to Hero repo at `/Users/alejo/superconductor/projects/zero-to-hero`.

Primary ScreenPipe sources checked:

- `README.md`
- `docs/mintlify/docs-mintlify-mig-tmp/architecture.mdx`
- `docs/EVENT_DRIVEN_CAPTURE_SPEC.md`
- `crates/screenpipe-engine/src/event_driven_capture.rs`
- `crates/screenpipe-capture/src/paired_capture.rs`
- `crates/screenpipe-a11y/src/lib.rs`
- `crates/screenpipe-a11y/src/config.rs`
- `crates/screenpipe-a11y/src/platform/macos.rs`
- `crates/screenpipe-a11y/src/tree/macos.rs`
- `crates/screenpipe-audio/src/audio_manager/builder.rs`
- `crates/screenpipe-db/src/migrations/`
- `crates/screenpipe-engine/src/cli/mod.rs`

Primary Zero to Hero sources checked:

- `README.md`
- `AGENTS.md`
- `docs/fresh-mac-setup.md`
- `bin/z2h`
- `tools/hammerspoon/zero-to-hero.lua`
- `tools/browser_timeline.py`
- `tools/zsh/z2h-hooks.zsh`
- `tools/capture_report.py`
- `tools/readable_inputs.py`
- `tools/doctor.py`

## Short Answer

ScreenPipe and Zero to Hero are pointed at adjacent but different jobs.

ScreenPipe is a local semantic memory/indexing engine. It captures event-driven
screenshots, accessibility-tree text, OCR fallback, UI events, browser URLs,
document paths, audio chunks, transcription, speakers, search, local API, MCP,
filters, retention, and optional sync/archive features.

Zero to Hero is a deliberately small recording-side capture kit for making a
daily publishable learning series. It captures raw segmented `.mov` screen
recordings with default input audio, visible key overlays, low-level
Hammerspoon input/activity logs, all-tab browser URL snapshots, zsh command
start/end/cwd/status logs, recording sidecars, and health reports.

My read: use ScreenPipe as a parallel indexing layer, not as a replacement for
Zero to Hero's raw recording archive. Running both is likely feasible, but it
should be smoke-tested because they overlap on macOS Screen Recording,
Accessibility, Input Monitoring, microphone/system-audio permissions, and CPU.

## Capture Matrix

| Stream | Zero to Hero | ScreenPipe | Practical difference |
|---|---|---|---|
| Raw screen video | Yes. Segmented `.mov` via `/usr/sbin/screencapture -V ... -g -k`. | Not primarily. Current code writes event-driven JPEG snapshots, with legacy/compaction/HD video paths for timeline/export. | Z2H is better for a continuous publishable archive. ScreenPipe is better for searchable memory. |
| Audio | Default input audio in the `.mov` via `screencapture -g`. | Microphone and system/output audio devices, chunked, VAD, transcription, diarization/speaker tables, local/cloud engines. | ScreenPipe is far ahead for audio understanding. Z2H currently does not separate mic/system tracks and does not transcribe. |
| Screen text | Not yet. Raw pixels only. | Accessibility tree first, OCR fallback/hybrid, stored in `frames.accessibility_text`, `frames.full_text`, `ocr_text`, `elements`. | ScreenPipe captures semantic screen text that Z2H intentionally deferred. |
| UI element tree | No. | Yes. Accessibility nodes/elements with roles, bounds, hierarchy, FTS. | ScreenPipe can answer "what button/text field was on screen"; Z2H cannot. |
| Keyboard | Raw Hammerspoon key events with key code, chars, flags, secure-input state. | Text aggregation, key events/shortcuts, trigger-only key captures; default CLI record path enables keyboard capture unless disabled. | Z2H is more forensic per-keystroke. ScreenPipe is more integrated with frame/search and can redact/disable payloads. |
| Mouse/scroll | Mouse down and scroll events via Hammerspoon. No mouse up/drag/hover/target. | Clicks, optional scroll/move, element context. Scroll rows are off by default, though visual-change checks can still catch screen changes. | ScreenPipe has richer click context. Z2H has simpler raw stream. |
| Clipboard | No explicit clipboard events/content today. | Clipboard operations and optional clipboard content; can be trigger-only when storage disabled. | ScreenPipe covers a big Z2H gap, but this is sensitive. |
| App/window activity | Hammerspoon 5s ticks plus context on inputs. | App switches/window focus events plus frame metadata. | Both capture this; ScreenPipe links it to frames and search. |
| Browser URLs | Polls all tabs/windows across Chrome, Chromium, Brave, Edge, Arc, Safari; stores active flag, title, URL. | Stores focused/current browser URL on frame/tree/event context via AX/AppleScript/value extraction. | Z2H is better for all-tab timeline and inactive tab recovery. ScreenPipe is better for the focused frame's searchable context. |
| Terminal commands | zsh preexec/precmd logs command, cwd, shell, terminal, start/end, status. Optional asciinema. | No generic shell preexec/precmd command ledger found in the core recording path. Terminal content can be captured via OCR/accessibility if visible. | Z2H is much better for exact command history and exit codes. |
| Document path | No. | Yes, for focused documents where platform state exposes it; includes `frames.document_path`. | ScreenPipe has a useful semantic layer Z2H lacks. |
| Manual markers | Hammerspoon marker hotkey/menu writes `markers.jsonl`. | Not the same simple day-folder marker stream found in core path. | Z2H has a recording-operator affordance. |
| Health/gap report | `z2h doctor`, `z2h report`, stream overlap warnings, sidecars. | `/health`, permission monitoring, UI recorder status, resource metrics. | Both have health, but for different surfaces. Z2H validates daily archive completeness. |
| Storage | Day folders under `~/Movies/zero-to-hero/day-YYYY-MM-DD/`, JSONL sidecars and reports. | `~/.screenpipe/db.sqlite`, `~/.screenpipe/data/`, media chunks/snapshots, FTS tables. | ScreenPipe is queryable; Z2H is simple, portable, and editing-friendly. |
| API/MCP | No. | REST API on localhost, MCP, pipes/agents, raw SQL read endpoint. | ScreenPipe is immediately useful to agents. |
| Privacy filters | Mostly operator discipline plus future redaction. Raw video records what is visible. | Ignored/included windows, password manager excludes, incognito/private detection, PII removal, optional image redaction, retention. | ScreenPipe intentionally misses some sensitive things that Z2H will still record unless paused/redacted. |

## Things ScreenPipe Captures That Z2H Does Not

1. Accessibility-tree text and structured UI elements.
   ScreenPipe's `paired_capture` writes snapshot frames with accessibility text,
   tree JSON, content hashes, text source, OCR data, and element rows. This is
   the biggest gap from Z2H's current capture-only design.

2. OCR fallback and hybrid OCR.
   ScreenPipe runs OCR when accessibility data is absent or "thin" for canvas
   apps, meeting apps, docs apps, and some terminal/editor cases. Z2H currently
   has no screenshot OCR/indexing.

3. System/output audio and speech-to-text.
   ScreenPipe has multi-device audio capture, VAD, transcription engines
   including local Whisper/Parakeet/Deepgram-style paths, diarization, speaker
   tables, and meeting logic. Z2H's current `screencapture -g` records default
   input audio into the video, not a searchable/separated audio model.

4. Clipboard operations and possibly clipboard content.
   This fills a Z2H gap around paste/autocomplete/selection replacement, but
   it is also a major privacy hazard.

5. Document paths and active document context.
   ScreenPipe tries to extract focused document paths from `AXDocument` and
   app-managed state for editors. Z2H has browser URLs and terminal cwd, but
   not general focused document paths.

6. Search, API, MCP, and agent workflows.
   ScreenPipe's local DB, FTS, REST API, MCP server, and pipes make it
   queryable during or after a session. Z2H intentionally does not yet index.

7. Retention, filters, and redaction controls.
   ScreenPipe can ignore windows/apps, avoid incognito/private windows, remove
   PII from text, redact images asynchronously, and retain/delete data by policy.

## Things Z2H Captures That ScreenPipe Does Not Capture The Same Way

1. Continuous raw video for publication.
   ScreenPipe's normal path is event-driven snapshots plus searchable metadata.
   It can compact snapshots and has HD/video/export paths, but that is not the
   same as a simple continuous `.mov` archive of the day. Z2H's raw segmented
   video is better for a public course archive and manual editing.

2. All-tabs browser URL timeline.
   Z2H's AppleScript watcher records every tab in every supported browser
   window, including inactive tabs and active flags. ScreenPipe's browser URL is
   tied to focused/current frame context. That is more semantically aligned but
   less complete as a tab-history ledger.

3. Exact terminal command ledger.
   Z2H's zsh hooks capture command text, cwd, terminal, shell, start/end events,
   and exit status even if the terminal is not visible. ScreenPipe can capture
   visible terminal text, but that is not equivalent to a shell event log.

4. Per-keystroke raw event stream.
   Z2H logs raw key down events with `key_code`, `characters`, flags, app/window,
   and secure-input state. ScreenPipe defaults are more privacy-aware and
   semantic: text bursts and key/shortcut rows, with options to disable storage.

5. Visible keystroke overlay.
   KeyCastr appearing inside the recorded `.mov` is a teaching/editing aid.
   ScreenPipe records input data, but that does not produce a visual overlay in
   a publishable video.

6. Simple day-folder auditability.
   Z2H's output is easy to inspect with `rg`, `jq`, Finder, and a video editor:
   one day folder, JSONL streams, sidecars, reports. ScreenPipe is much richer,
   but its evidence is distributed across SQLite, snapshots/media, logs, and API
   views.

7. Fewer intentional privacy skips.
   This is not purely good. Z2H will record password managers, private tabs, and
   sensitive windows unless the operator pauses or redacts. ScreenPipe has code
   paths that intentionally skip or black out ignored/private/protected contexts.
   For raw archival completeness, Z2H catches more; for safety, ScreenPipe is
   better behaved.

## Compatibility And Conflict Risk

I would expect both to run at the same time, but not with zero cost.

### Likely compatible

- **Screen recording permission:** macOS allows multiple apps/processes to have
  Screen Recording permission. Z2H uses `screencapture`; ScreenPipe uses
  ScreenCaptureKit/sck-rs for normal capture. These should coexist in principle.

- **Accessibility permission:** Hammerspoon and ScreenPipe can both use AX APIs.
  This can coexist, but both walking app/window trees can add latency in heavy
  Electron apps.

- **Input Monitoring / event taps:** Hammerspoon and ScreenPipe can both create
  event taps if both are granted Input Monitoring. They should not consume events
  exclusively because both return/pass through events. The practical risk is
  input lag or CPU, not a hard conflict.

- **Browser automation:** Z2H polls browsers with AppleScript. ScreenPipe mostly
  gets focused browser URL via AX/AppleScript fallback. This should coexist, but
  both may need Automation/Accessibility permissions depending on path.

### Main risks

1. **CPU/GPU/WindowServer pressure.**
   Z2H continuous video plus ScreenPipe event-driven screenshots/OCR/audio can
   push WindowServer, `replayd`, OCR, and audio transcription simultaneously.
   This is the most likely real conflict: dropped frames, fan/thermal load, or
   input lag.

2. **Audio capture confusion.**
   Z2H's `screencapture -g` uses the default input device. ScreenPipe follows
   input and output devices and can use ScreenCaptureKit or CoreAudio process
   tap for system audio. Multiple mic consumers usually work, but system audio
   capture permissions and backends are more fragile. ScreenPipe's own doctor
   warns that CLI system-audio capture is tied to the responsible terminal app.

3. **Permission identity mismatch.**
   macOS TCC permissions are per app/bundle/process. Z2H run from Superconductor
   or Terminal needs grants for that app. Hammerspoon needs its own grants.
   ScreenPipe desktop app has its bundle ID; ScreenPipe CLI may need the
   terminal's grants. A setup can look "granted" while one process is still
   denied.

4. **DRM/protected content side effects.**
   ScreenPipe detects DRM/protected apps and can pause/release ScreenCaptureKit
   handles. Z2H's raw `screencapture` may still record black/protected output or
   may itself trigger blacking in DRM apps. Running two capture systems makes
   this class of issue more likely.

5. **Privacy duplication.**
   If ScreenPipe clipboard/keyboard storage stays enabled while Z2H also records
   raw video and keystrokes, sensitive content has multiple copies in multiple
   locations. That makes redaction and deletion harder.

6. **Disk usage shape.**
   Z2H stores large day folders in `~/Movies/zero-to-hero`. ScreenPipe stores
   DB/media under `~/.screenpipe`. ScreenPipe's event-driven storage is modest,
   but audio, snapshots, compaction, exports, and Z2H `.mov` files can add up.

## Recommended Combined Setup

For Zero to Hero, I would not replace Z2H with ScreenPipe yet.

Use this split:

- Z2H = source-of-truth recording archive for the public series.
- ScreenPipe = private semantic index/search layer over the same day.

First run a 10-20 minute smoke test, not an all-day session:

```sh
# Terminal 1: Z2H
Z2H_RECORD_SECONDS=1200 Z2H_SEGMENT_SECONDS=300 ./bin/z2h session

# Terminal 2 or ScreenPipe app/CLI: ScreenPipe
# Prefer a config with privacy-conscious defaults for the first test.
```

For the first combined test, I would configure ScreenPipe conservatively:

- Enable vision/accessibility/OCR and audio transcription.
- Keep ScreenPipe clipboard content disabled unless explicitly testing it.
- Consider disabling keyboard payload storage if Z2H already logs keys.
- Use ignored windows for password managers, banking, private email/Slack, and
  account setup flows.
- Keep Z2H's all-tabs browser watcher and zsh command hooks; ScreenPipe does
  not replace those.
- After the test, compare:
  - Z2H `reports/capture-report.md`
  - ScreenPipe `/health`
  - ScreenPipe DB rows for frames/audio/ui_events
  - CPU/thermal behavior during capture
  - whether keyboard/mouse responsiveness degraded

## Concrete Gaps To Fill In Z2H If We Do Not Depend On ScreenPipe

If Zero to Hero remains self-contained, ScreenPipe highlights the next gaps:

1. Add clipboard event logging, probably operation-only by default and content
   only behind an explicit unsafe toggle.
2. Add OCR/screenshot indexing for sampled frames.
3. Add audio extraction/transcription with timestamps.
4. Add system-audio or multi-track audio if narration plus app audio matters.
5. Add focused document path capture.
6. Add privacy filters/ignored windows and a sensitive-interval manifest.
7. Add a local query API or generated searchable index if agents need direct
   access without reading JSONL/video files manually.

## Concrete Gaps In ScreenPipe For This Project

If we rely on ScreenPipe too heavily, the project loses some things that matter:

1. A straightforward continuous raw archive for editing and publication.
2. Exact shell command/cwd/status history.
3. All-tab browser state, including inactive tabs.
4. Explicit video segment sidecars with UTC start/end aligned to all Z2H logs.
5. Operator markers and daily capture reports shaped around recording quality.
6. Visible keystroke overlay in the published footage.

## Bottom Line

ScreenPipe made a bunch of decisions that are sane for private computer memory:
event-driven capture, semantic extraction, filters, local DB/search, audio
transcription, retention, and redaction. Z2H made different decisions that are
sane for a public recording workflow: raw continuous footage, simple JSONL logs,
all-tab URLs, terminal command ledger, sidecars, and gap reports.

Those are complementary. The strongest near-term architecture is both together:
Z2H records the canonical publishable timeline, ScreenPipe gives agents a rich
private index for finding moments, dependencies, and explanations. The main
engineering work is not format compatibility; it is making sure permissions,
CPU, audio capture, and privacy deletion are sane when both are running.
