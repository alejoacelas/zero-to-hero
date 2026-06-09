# Fresh Mac Setup

This is the recording-side setup only. It captures screen segments, input/activity logs, browser URL timeline, and terminal command logs. OCR, transcription, indexing, and editing come later.

## 1. Install Command Line Tools

```sh
xcode-select --install
```

## 2. Install Homebrew

If `brew --version` works, skip this.

```sh
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Follow Homebrew's final shell setup instructions, then open a new terminal.

## 3. Clone The Repo

```sh
mkdir -p ~/code
git clone <repo-url> ~/code/zero-to-hero
cd ~/code/zero-to-hero
```

## 4. Bootstrap Capture Tools

```sh
./bin/z2h bootstrap
```

This installs the Brewfile tools, installs the Hammerspoon loader, installs zsh command logging hooks, opens Hammerspoon, and creates the capture folders. KeyCastr is still installed, but it only opens automatically when `Z2H_OPEN_KEYCASTR=1`.

The Brewfile includes `rclone` for remote backup staging. Configure the remote after permissions are working.

Open a new terminal after bootstrap so zsh command logging is active.

## 5. Grant macOS Permissions

```sh
./bin/z2h doctor --open-permissions
```

In System Settings, allow the relevant apps for:

- Screen Recording: Terminal or Superconductor, Hammerspoon, OBS if used.
- Accessibility: Hammerspoon, Terminal or Superconductor.
- Input Monitoring: Hammerspoon.
- Microphone: Terminal or Superconductor, OBS if used.
- Automation: Terminal or Superconductor controlling Google Chrome and System Events.

macOS permissions are per app. If you run `z2h` from a different terminal app later, that app may need permission too.

After granting permissions, quit and reopen Hammerspoon and the terminal app if macOS asks for it.

For Chrome website action capture, open Google Chrome and enable `View > Developer > Allow JavaScript from Apple Events`. This lets the terminal-side recorder inject a small listener into normal website tabs so clicks, inputs, submits, scrolls, and replay-oriented selectors can be written to `browser/actions.jsonl`.

## 6. Run Doctor Until It Is Clean Enough

```sh
./bin/z2h doctor
```

By default the terminal only prints failures and warnings, plus the full path to `doctor-report.md`. Use this when you want every passing check too:

```sh
./bin/z2h doctor --verbose
```

The doctor checks more than the existence of tools. On macOS it verifies:

- which app is responsible for the terminal-side permissions,
- Screen Recording with both the system preflight API and a tiny real capture probe,
- Microphone authorization through AVFoundation,
- Accessibility for the terminal process,
- Hammerspoon Accessibility and Input Monitoring by starting a temporary event tap.
- Native audio/video recording by writing and deleting a one-second temporary
  `.mov`, then checking whether the file has an audio stream when `ffprobe` is
  available.

If you need a non-recording health check, skip only that final smoke probe:

```sh
./bin/z2h doctor --skip-smoke-recording
```

The report is written to:

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/reports/doctor-report.md
```

Warnings are acceptable when they describe optional tools or stale logs before a session. Critical failures mean capture is not reliable enough yet.

## 7. Smoke Test Capture

Run a short segmented session:

```sh
Z2H_RECORD_SECONDS=20 Z2H_SEGMENT_SECONDS=10 ./bin/z2h session
```

During the recording:

1. Open Chrome to a unique page or search for a unique nonce.
2. Type a unique phrase, for example `z2h-smoke-20260606`.
3. Run one command in a new terminal, for example `echo z2h-smoke-20260606`.

After the session exits, check:

```sh
./bin/z2h status
./bin/z2h report
./bin/z2h inputs
```

Expected files:

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/raw/*.mov
~/Movies/zero-to-hero/day-YYYY-MM-DD/raw/*.z2h.json
~/Movies/zero-to-hero/day-YYYY-MM-DD/browser/url-timeline.jsonl
~/Movies/zero-to-hero/day-YYYY-MM-DD/browser/actions.jsonl
~/Movies/zero-to-hero/day-YYYY-MM-DD/terminal/commands.jsonl
~/Movies/zero-to-hero/day-YYYY-MM-DD/inputs.jsonl
~/Movies/zero-to-hero/day-YYYY-MM-DD/activity.jsonl
~/Movies/zero-to-hero/day-YYYY-MM-DD/reports/capture-report.md
~/Movies/zero-to-hero/day-YYYY-MM-DD/reports/archive-manifest.json
~/Movies/zero-to-hero/day-YYYY-MM-DD/agents/agent-sources.jsonl
```

Additional files appear when using login startup, `./bin/z2h terminal`, or `./bin/z2h run -- ...`:

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/terminal/terminal-*.cast
~/Movies/zero-to-hero/day-YYYY-MM-DD/terminal/command-output/*/stdout.log
~/Movies/zero-to-hero/day-YYYY-MM-DD/terminal/command-output/*/stderr.log
```

Search for the smoke phrase:

```sh
rg "z2h-smoke" ~/Movies/zero-to-hero/day-$(date +%F)
```

## 8. Start A Real Session

```sh
./bin/z2h session
```

Defaults:

- Total cap: 8 hours.
- Segment length: 15 minutes.
- Browser URL polling: every 2 seconds.

Useful overrides:

```sh
Z2H_RECORD_SECONDS=14400 Z2H_SEGMENT_SECONDS=600 ./bin/z2h session
Z2H_BROWSER_INTERVAL=5 ./bin/z2h session
Z2H_CHROME_ACTION_INTERVAL=2 ./bin/z2h session
Z2H_BACKUP_INTERVAL=300 ./bin/z2h session
```

Stop with `Ctrl-C` in the terminal running the session. The cleanup path stops the browser URL, Chrome action, and backup watchers, refreshes video sidecars, rebuilds readable inputs when possible, writes `capture-report.md`, writes `archive-manifest.json`, copies today's local Codex/Claude transcript files into `agents/`, and runs a final backup when `Z2H_BACKUP_REMOTE` is configured.

## 9. Configure Remote Backup

The backup path is built for append-friendly object storage. It stages files under content-addressed `objects/sha256/...` paths plus timestamped backup manifests, then uploads with `rclone copy --ignore-existing --immutable`. That avoids rewriting remote objects when local JSONL logs keep growing.

Recommended remote: Cloudflare R2 through `rclone`'s S3 backend.

1. Create an R2 bucket for the archive.
2. Create R2 access keys with write access to that bucket.
3. Run `rclone config` and create an S3-compatible remote, for example `z2h-r2`.
4. Set the backup destination in the login environment file:

```sh
mkdir -p "$HOME/Library/Application Support/ZeroToHero"
cat >> "$HOME/Library/Application Support/ZeroToHero/env" <<'EOF'
Z2H_BACKUP_REMOTE=z2h-r2:zero-to-hero-capture
Z2H_BACKUP_PREFIX=fresh-mac
Z2H_BACKUP_INTERVAL=300
Z2H_AGENT_ARCHIVE_MODE=copy
Z2H_OPEN_CAPTURED_SHELL=1
EOF
```

Manual backup test:

```sh
./bin/z2h manifest
./bin/z2h backup
```

The local staging cache is under:

```text
~/.cache/zero-to-hero/backup-stage/
```

## 10. Optional Login Startup

Install a user LaunchAgent that opens a new Terminal window and runs `./bin/z2h session` at the next macOS login:

```sh
./bin/z2h install-login-terminal
```

The command prints the full path to the installed LaunchAgent and environment file. By default it also opens a second Terminal running `./bin/z2h terminal`, which gives you a replayable asciinema shell immediately after login.

To start the same Terminal commands immediately without waiting for login:

```sh
./bin/z2h launch-terminal-session
```
