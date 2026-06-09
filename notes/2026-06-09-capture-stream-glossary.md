# Capture Stream Glossary

## Zero to Hero

- `z2h:inputs` records Hammerspoon keyboard, mouse, modifier-key, and scroll events, with app/window context when available. It is the closest stream to "what did I physically do," but it should be treated as sensitive because it can include typed characters.
- `z2h:activity` records periodic foreground app/window ticks and logger start/stop markers. It is useful for seeing where attention was pointed over time, but it is less granular than inputs.
- `z2h:terminal` records zsh command start/end metadata, including command text, cwd, shell, terminal, and exit status. It is useful for reconstructing coding workflows and command outcomes.
- `z2h:browser` records browser URL timeline snapshots from the z2h browser watcher. It is useful for seeing navigation context, but this capture set did not include the richer Chrome `actions.jsonl` click/input stream.
- `z2h:reports` records doctor and capture health reports. These explain whether permissions, disk, dependencies, and stream freshness looked healthy during a capture session.
- `z2h:recording-metadata` records sidecars for `.mov` screen recordings. These connect a video file to start/end timestamps, segment IDs, exit status, and ffprobe metadata.

## DayTracker

- `daytracker:capture-metadata` records one screenshot capture event at a time, usually with `screen-*.jpg`, active window, visible apps, and an AI activity summary. It is best for quickly understanding what was on screen every couple of minutes.
- `daytracker:daily` records daily rollups built from individual DayTracker captures. It is useful for overview, but the per-capture metadata is more trustworthy when a rollup is malformed or too compressed.
- `daytracker:logs` records operational logs from the DayTracker capture process. These are mostly useful for debugging whether the recorder ran, skipped, failed, or classified something as sensitive.

## Screenpipe

- `screenpipe:image-files` lists Screenpipe's captured JPG frame/snapshot files. These are the visual evidence layer and can often be linked back to DB rows in `frames`, OCR, accessibility text, and UI events.
- `screenpipe:audio-files` lists Screenpipe's short MP4 audio chunks, including microphone and system-output devices. These are the raw audio layer behind any transcriptions or meeting summaries.
- `screenpipe:sqlite` exposes selected non-secret Screenpipe database tables such as frames, OCR, audio chunks, transcriptions, UI events, and pipe executions. This is the densest stream and is best read by table/row IDs rather than as plain files.
- `screenpipe:logs` records Screenpipe runtime logs. These are useful for understanding recorder startup, device handling, capture errors, and pipeline behavior.

