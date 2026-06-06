# ScreenPipe Permission Import

Date: 2026-06-06

## Decision

Keep Zero to Hero and ScreenPipe as parallel tools. Import only ScreenPipe's
fresh-machine permission discipline into `z2h doctor`; do not import
ScreenPipe's OCR, transcription, indexing, API, or database layers.

## ScreenPipe Ideas Copied

- Treat macOS permissions as runtime state, not just setup instructions.
- Check Screen Recording with both the CoreGraphics preflight API and a real
  capture probe, because preflight can be stale.
- Check Microphone authorization through AVFoundation.
- Surface which terminal/bundle is responsible for the terminal-side TCC grants.
- Verify Hammerspoon input capture by starting an event tap, not only checking
  that Hammerspoon is installed.
- Keep an end-to-end smoke probe for native audio/video recording.

## Zero To Hero Changes

- `tools/doctor.py` now checks:
  - responsible app/bundle for permissions,
  - Screen Recording preflight plus a 1x1 `screencapture` probe,
  - Microphone authorization via Swift/AVFoundation,
  - current process Accessibility via `AXIsProcessTrusted`,
  - Hammerspoon Accessibility,
  - Hammerspoon Input Monitoring via a temporary event tap.
- `./bin/z2h doctor` writes and deletes a one-second temporary `.mov`, then
  checks for an audio stream when `ffprobe` is present.
- `./bin/z2h doctor --skip-smoke-recording` keeps a non-recording health-check
  path available when needed.
- Fresh Mac docs and agent runbooks now mention the new checks.

## Validation

Commands run:

```sh
uv run python3 -m py_compile tools/doctor.py
git diff --check
./bin/z2h doctor
```

The default doctor passed the new Screen Recording, Microphone,
current-process Accessibility, Hammerspoon Accessibility, and Hammerspoon Input
Monitoring checks on this machine. It still warned about low disk space and no
visible supported browser tabs.

The smoke probe was made part of the default doctor because fresh-machine setup
should verify the actual native screen/audio recorder before a real session
starts.
