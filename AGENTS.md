# AGENTS.md

## Project Context

Zero to Hero is Alejandro's daily public learning series about becoming an AI
power user from a fresh Mac setup onward. This repo currently supports the
recording-side capture workflow for that series.

Agents working here should optimize for practical, repeatable workflows that make
each day easy to record and verify. Treat raw recordings, browser timelines, browser action logs, terminal commands, input logs, transcripts, screenshots, and activity logs as private until a redaction/review pass proves they are safe to publish.

## Capture Scope

The current priority is reliable capture, not indexing.

Capture streams:

- `raw/*.mov` - segmented macOS screen recordings.
- `raw/*.z2h.json` - recording sidecars with UTC start/end and ffprobe metadata.
- `inputs.jsonl` - Hammerspoon keyboard/mouse/scroll events.
- `activity.jsonl` - Hammerspoon app/window activity ticks.
- `browser/url-timeline.jsonl` - Chrome/Safari/Chromium tab URL snapshots.
- `browser/actions.jsonl` - Google Chrome website click/input/submit/scroll events with replay-oriented selectors.
- `terminal/commands.jsonl` - zsh command start/end/cwd/status logs.
- `terminal/terminal-*.cast` - asciinema terminal replay captures.
- `terminal/command-output/*/{stdout,stderr}.log` - explicit `z2h run -- ...` command output captures.
- `agents/` - copied local Codex/Claude transcript files for the day.
- `reports/doctor-report.md` - pre-session machine health.
- `reports/capture-report.md` - post-session stream coverage.
- `reports/archive-manifest.json` - daily file inventory and agent transcript archive manifest.

Do not add OCR, transcription, redaction, editing, or dependency-graph indexing
unless the user explicitly asks to move beyond capture. Raw capture, manifesting,
backup staging, and local transcript copying are in scope.

## Fresh Mac Setup

Expected first-run flow:

```sh
xcode-select --install
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
mkdir -p ~/code
git clone <repo-url> ~/code/zero-to-hero
cd ~/code/zero-to-hero
./bin/z2h bootstrap
./bin/z2h doctor --open-permissions
```

After granting macOS permissions, reopen Hammerspoon and the terminal app if
macOS asks for it. Open a new terminal so zsh command hooks are loaded.
The doctor writes and deletes a one-second recording by default to verify native
video/audio capture. Use `./bin/z2h doctor --skip-smoke-recording` only when a
non-recording health check is needed.

Detailed human setup instructions live in `docs/fresh-mac-setup.md`.

## Session Runbook

Before a real session:

```sh
./bin/z2h doctor
```

Start capture:

```sh
./bin/z2h session
```

Short smoke session:

```sh
Z2H_RECORD_SECONDS=20 Z2H_SEGMENT_SECONDS=10 ./bin/z2h session
```

After a session:

```sh
./bin/z2h sync
./bin/z2h inputs
./bin/z2h report
./bin/z2h manifest
./bin/z2h backup
./bin/z2h folder
```

Useful overrides:

```sh
Z2H_RECORD_SECONDS=14400 Z2H_SEGMENT_SECONDS=600 ./bin/z2h session
Z2H_BROWSER_INTERVAL=5 ./bin/z2h session
Z2H_CHROME_ACTION_INTERVAL=2 ./bin/z2h session
Z2H_BACKUP_INTERVAL=300 ./bin/z2h session
```

Remote backup uses `rclone` with `Z2H_BACKUP_REMOTE`, for example a Cloudflare
R2 remote such as `z2h-r2:zero-to-hero-capture`. The backup command stages
content-addressed objects under `~/.cache/zero-to-hero/backup-stage/` and uploads
with `rclone copy --ignore-existing --immutable`.

## Permissions To Check

The doctor opens these with `--open-permissions`:

- Screen Recording: Terminal or Superconductor, Hammerspoon, OBS if used.
- Accessibility: Hammerspoon, Terminal or Superconductor.
- Input Monitoring: Hammerspoon.
- Microphone: Terminal or Superconductor, OBS if used.
- Automation: Terminal or Superconductor controlling Google Chrome/System Events.

macOS permissions are per app. If the user runs `z2h` from a different terminal
later, that terminal may need its own grants.

## Transcription Reference

Transcription is not part of the current capture workflow. If the user asks for
it later, use the EAG London Action work as a reference, not as project-specific
context to copy blindly:

- `/Users/alejo/superconductor/projects/eag-london-action/notes/2026-06-05-clean-transcript-pipeline.md`
- `/Users/alejo/superconductor/projects/eag-london-action/archive/2026-06-05-repo-cleanup/EAG_TRANSCRIPTION_CONTEXT.md`

That pipeline used audio cleanup variants, OpenAI transcription candidates, and
LLM merge passes. For Zero to Hero, a future transcript pipeline should use
generic AI-tooling context rather than EAG conference names/orgs.
