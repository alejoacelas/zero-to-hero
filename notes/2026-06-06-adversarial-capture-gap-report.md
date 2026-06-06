# Adversarial Capture Gap Report

Date: 2026-06-06

## Short Answer

Yes, we now have enough timestamps to sync current input/activity logs to video clips.

For the existing recording:

- Video: `/Users/alejo/Movies/zero-to-hero/day-2026-06-06/raw/screen-20260606-080135.mov`
- Sidecar: `/Users/alejo/Movies/zero-to-hero/day-2026-06-06/raw/screen-20260606-080135.mov.z2h.json`
- Video start UTC: `2026-06-06T07:01:35Z`
- Video end UTC: `2026-06-06T07:03:23Z`
- Duration: `108.829500` seconds
- Example: the Chrome search burst at `2026-06-06T07:01:51Z` maps to `screen-20260606-080135.mov +00:00:16.000`.

The formula is:

```text
video_offset_ms = event_ts_unix_ms - recording.started_at_unix_ms
```

The important caveat: old input events recorded before the Hammerspoon update only have second-resolution timestamps. Future Hammerspoon events now include `ts_unix_ms` and fractional ISO timestamps such as `2026-06-06T07:21:49.566Z`.

This is good enough for daily reconstruction and rough editing. It is not yet true frame-accurate forensic sync unless we add a visible/audio sync marker or move to a capture backend with explicit frame timing.

## What Changed In The Kit

- `z2h sync` backfills `.z2h.json` sidecars for videos in the day folder.
- `z2h start` writes a sidecar after recording.
- Sidecars include UTC start/end, Unix millisecond fields, local file timestamps, command-start timestamps, and ffprobe metadata.
- `z2h inputs` and `z2h watch-inputs` add a Sync column to the readable Markdown and TSV reports.
- `z2h watch-inputs` now rescans recording sidecars while running, so new recordings can appear in the live readable report.
- The Hammerspoon logger now emits `ts_unix_ms` and millisecond ISO timestamps for new input/activity events.
- Hammerspoon input/activity logging now rechecks the day folder on each event, reducing midnight rollover confusion.

## What The Current Setup Captures Well

- Screen pixels and mixed audio in `.mov` files.
- Keyboard events from Hammerspoon when macOS permissions and Secure Input allow it.
- Mouse down events, scroll events, app name, bundle id, and front window title.
- Activity ticks every five seconds.
- Manual markers through the Hammerspoon menu/hotkey.
- Optional terminal recordings through `z2h terminal`.
- Readable typing bursts reconstructed from raw key events.

## P0 Gaps: Unrecoverable Or Very Hard Later

### Browser State

Current capture logs app/window title, not the browser URL, tab id, scroll offset, DOM title, page text, focused form field, or selected element.

Why it matters: a video can show the screen, but dependency trees often need exact links. If a Chrome window title is generic, we may not know which docs page, search result, account page, or setting page was used.

Recommended fix: add a browser-state logger. Lowest-friction options are ActivityWatch's browser watcher, a tiny Chrome extension, or AppleScript URL polling for Chrome/Safari where possible.

### Terminal And Agent State

`z2h terminal` is manual. If regular terminal sessions are not wrapped, commands, cwd, exit codes, prompts, assistant responses, and tool outputs are only visible as pixels.

Why it matters: pixels are not searchable enough, and prompts/commands are the core artifact for an AI power-user course.

Recommended fix: add shell-level logging with preexec/precmd hooks plus automatic capture of Superconductor/Codex/Claude session transcripts where available.

### Paste, Autocomplete, IME, Dictation, And Text Replacement

The readable input digest reconstructs typed characters. It does not know pasted content, autocomplete substitutions, selected-text replacement, cursor movement, IME composition, speech dictation, or app-level autocorrect.

Why it matters: the reconstructed text can be confidently wrong. It is a useful clue, not a source of truth.

Recommended fix: log clipboard change events and paste events, plus focused app/window/context. Treat typed fragments as hints unless corroborated by terminal logs, browser form state, OCR, or transcripts.

### Crash-Tolerant Recording

Native `screencapture` writes one long `.mov`.

Why it matters: if the recorder crashes, the Mac sleeps, the disk fills, or the file is not finalized, hours can disappear.

Recommended fix: record rolling segments. Best practical path is OBS recording to MKV with remux to MP4/MOV, or a segmenting ScreenCaptureKit script.

### Audio Track Separation

The existing `.mov` has mixed AAC audio. It does not separate mic, system audio, calls, and app audio.

Why it matters: editing and transcription become harder. It is also harder to remove accidental background audio without damaging narration.

Recommended fix: use OBS multi-track audio for serious all-day recording.

## P1 Gaps: Reconstructable Sometimes, Painful Often

### Mouse Intent

We log mouse down and scroll, but not mouse up, drag path, hover, cursor movement, target element, scroll delta, or selection range.

Impact: drag/drop, selecting text, resizing panes, hover menus, and exact click intent may not reconstruct cleanly.

### Display Topology

We do not yet log display UUIDs, Retina scale factor, monitor layout, capture rectangle, or resolution changes.

Impact: mouse coordinates can be hard to map if the display setup changes.

### OCR And Searchable Screen Text

The video contains visible text, but we do not yet sample frames or OCR them.

Impact: finding "the moment I installed Git" or "the error message before I fixed it" requires scrubbing video unless another log captured it.

### Health And Gap Detection

There is no `z2h doctor` or end-of-day gap report yet.

Impact: Hammerspoon, KeyCastr, screen recording, mic, permissions, or disk space can fail silently. A day can look recorded while one layer was missing.

### Redaction/Privacy Intervals

There is no `redactions.jsonl` or sensitive-interval manifest.

Impact: even if privacy is low priority, publishable highlights need a structured way to remove passwords, card forms, API keys, Slack/email moments, recovery screens, and QR codes.

## P2 Gaps: Useful For A Serious Course Archive

- File-system/app-install timeline: Homebrew installs, app installs, downloads, edited files, and git changes.
- Browser history snapshots: useful fallback even if URL watcher misses something.
- Session manifest: one daily manifest with all files, hashes, spans, tool versions, and processing status.
- Clock-change detection: log timezone/system clock changes and possibly a monotonic clock.
- Dependency graph: extract linked tools/pages/packages/accounts from transcripts, browser URLs, terminal logs, and OCR.

## Recommended Build Order

1. Add `z2h doctor`.
   Verify Screen Recording, Accessibility, Input Monitoring, microphone/audio, ffprobe, disk space, Hammerspoon event flow, and that the logger is writing fresh events.

2. Add rolling video segments.
   Segment length should be 10-20 minutes. Keep a manifest that maps each segment to UTC start/end. This protects against corruption and makes editing less painful.

3. Add browser URL capture.
   This is the biggest dependency-tree unlock. Window titles are not enough.

4. Add terminal/agent transcript capture.
   Shell commands, agent prompts, tool outputs, cwd, and exit codes should be first-class logs, not just video.

5. Add audio transcription.
   Convert video audio into timestamped transcript chunks. This gives highlight selection a second timeline besides inputs.

6. Add screenshot/OCR indexing.
   Sample frames on a timer and scene changes. OCR visible text into a searchable timeline.

7. Add end-of-day validation.
   Produce one report that says: video span, input span, activity span, terminal span, transcript span, gaps, missing permissions, large files, and likely sensitive intervals.

## Hard Truth

The current kit is now a good rough diary recorder. It is not yet "everything happening on the computer."

The biggest missing layer is semantic state: URLs, commands, prompts, document content, pasted text, focused fields, app state, and intent. Pixels plus keystrokes are valuable, but they are too lossy to reliably reconstruct a beginner-friendly tutorial without browser, terminal, audio transcript, and OCR indexes.

For the first public version, the minimum reliable setup should be:

- segmented screen recording,
- millisecond input/activity logs,
- browser URL timeline,
- terminal/agent transcript timeline,
- audio transcript,
- daily gap report.

That is the point where the editing agent has enough structured evidence to build highlights and dependency links without guessing constantly.
