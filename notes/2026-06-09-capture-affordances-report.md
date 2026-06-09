# Capture Affordances Report

Date: 2026-06-09

## Scope

This report answers: if the goal is to record a fresh Mac workflow so that humans and AIs can reconstruct, search, and sometimes replay it, what do we currently capture, what is missing, and what stack should be used next?

I used three read-only subagent passes plus local repo inspection. The subagents covered the z2h capture inventory, browser replayability, and terminal/agent transcript capture. I did not inspect private raw recording contents or conversation bodies; I only checked paths, schemas, counts, and implementation.

## Short Answer

The current Zero to Hero stack is a good canonical raw archive, not a complete computer-replay system.

Use this shape for the new computer:

1. Keep `z2h` as the source-of-truth day folder: segmented screen recording, microphone audio, input/activity logs, all-tab URL timeline, Chrome action hints, terminal command ledger, sidecars, and health reports.
2. Run Screenpipe in parallel as a private semantic index: accessibility text, OCR fallback, screenshots, audio chunks/transcription, UI events, local search/API. Do not treat it as the publishable raw recording.
3. Drop DayTracker for the new setup. It overlaps with Screenpipe/z2h and records a weaker subset: screenshots, active window, visible apps, summaries. It is useful only as historical data.
4. Add two missing replay layers before relying on AI reconstruction: automatic terminal PTY capture and a browser trace/recorder strategy for tasks that must be replayable.
5. Add a redaction/sensitive-interval manifest before publishing any raw capture outputs.

The blunt version: z2h tells us what happened and gives us the publishable video spine. Screenpipe helps agents find and understand moments. Neither currently gives exact Playwright replay of arbitrary browser work or exact stdout/stderr replay of arbitrary terminal work.

## Capture Affordances

| Affordance | Current status | Where it lives | Main limitation |
|---|---|---|---|
| Full screen video | Yes | `raw/*.mov` via `/usr/sbin/screencapture` in [bin/z2h](../bin/z2h) | No webcam/facecam by default; no system-audio separation; raw privacy risk. |
| Recording time sync | Yes | `raw/*.z2h.json`, segment manifest | Good enough for reconstruction; not frame-accurate forensic sync. |
| Microphone audio | Partial | Mixed into `.mov` with `screencapture -g` | Not separated from other audio; no transcript in default workflow. |
| System/app audio | No in z2h default | Screenpipe may capture output audio; OBS can do better | z2h does not create separate system/app audio tracks. |
| Webcam/face camera | No in z2h default | OBS is installed but optional | Needs OBS or a separate camera recorder if facecam is required. |
| Keyboard input | Yes | `inputs.jsonl` via Hammerspoon | Secure Input blocks some keys; paste/autocomplete/IME/dictation are not reliably represented. |
| Mouse and scroll | Partial | `inputs.jsonl` via Hammerspoon | Mouse down and scroll only; no mouse up, drag path, hover, target element, or selection range. |
| Active app/window | Yes | `activity.jsonl` via Hammerspoon | Five-second ticks can miss brief switches; app state is shallow. |
| Manual markers | Yes | `markers.jsonl` via Hammerspoon | Only when user remembers the hotkey/menu. |
| Browser URL timeline | Yes | `browser/url-timeline.jsonl` via [tools/browser_timeline.py](../tools/browser_timeline.py) | Poll-derived; no DOM, network, cookies, storage, or exact navigation causality. |
| Browser DOM actions | Partial | `browser/actions.jsonl` via [tools/chrome_actions.py](../tools/chrome_actions.py) | Chrome only; selector quality is medium; no iframes, shadow DOM, downloads/uploads, DOM snapshots, auth/session capture. |
| Playwright replay | No | No current replayer | Current action stream can seed best-effort scripts, not deterministic Playwright traces. |
| Terminal command ledger | Yes when hooks enabled | `terminal/commands.jsonl` via [tools/zsh/z2h-hooks.zsh](../tools/zsh/z2h-hooks.zsh) | Records command/cwd/status, not stdout, stderr, interactive stdin, or terminal screen state. |
| Terminal visual replay | Manual only | `./bin/z2h terminal` writes `terminal/*.cast` via asciinema | Not automatic for normal shells; stdout/stderr are merged; secrets shown in terminal are captured. |
| Command stdout/stderr separation | No | Not implemented | Needs wrapper-based capture for non-interactive commands or lower-level PTY instrumentation. |
| Codex transcripts | Present outside z2h | `~/.codex/sessions`, `~/.codex/log`, `~/.codex/history.jsonl`, `~/.codex/shell_snapshots` | Not copied into day folders; format/retention is tool-owned; highly private. |
| Claude Code transcripts | Present outside z2h | `~/.claude/projects`, `~/.claude/history.jsonl`, `~/.claude/debug`, `~/.claude/shell-snapshots` | Not copied into day folders; likely includes full prompts, tool outputs, file context, and secrets. |
| Screen text/OCR | No in z2h | Screenpipe does this | z2h intentionally deferred OCR/indexing. |
| Audio transcription | No in z2h | Screenpipe can do this; future z2h transcript pipeline possible | z2h only has audio extraction helper. |
| Clipboard/paste | No in z2h | Screenpipe can capture clipboard events/content depending on config | Very privacy-sensitive; needed to explain paste/autocomplete gaps. |
| File/package/install timeline | Partial via terminal commands | z2h terminal ledger, git history, Homebrew logs if later ingested | App installs, downloads, edits, and background changes are not first-class streams. |
| Health checks | Yes | `reports/doctor-report.md`, `reports/capture-report.md` | Reports stream presence/overlap, not semantic completeness or publish safety. |
| Redaction/publish safety | No | Not implemented | Needs sensitive intervals, ignored apps/windows, raw secret scanning, and manual review gate. |

## What z2h Currently Records

The default output root is `~/Movies/zero-to-hero/day-YYYY-MM-DD/`. The runner creates `raw/`, `browser/`, `terminal/`, `reports/`, `transcript/`, and `exports/`.

`./bin/z2h session` runs `z2h doctor`, starts browser URL capture, starts Chrome website action capture, records screen segments, stops watchers on cleanup, syncs video sidecars, rebuilds readable input summaries, and writes `capture-report.md`.

The important streams are:

- `raw/*.mov`: segmented macOS screen recordings. These are the canonical publishable archive.
- `raw/*.mov.z2h.json`: UTC/local start and end timestamps, Unix milliseconds, ffprobe metadata, exit code, file size, segment index, and session id.
- `inputs.jsonl`: Hammerspoon key down, modifier, mouse down, and scroll events with app/window context and Secure Input status.
- `activity.jsonl`: Hammerspoon foreground app/window ticks every five seconds plus logger session start/stop rows.
- `markers.jsonl`: manual interesting-moment markers.
- `browser/url-timeline.jsonl`: AppleScript snapshots of all windows/tabs in Chrome, Chromium, Brave, Edge, Arc, and Safari.
- `browser/actions.jsonl`: JavaScript-injected action rows from normal Google Chrome website tabs.
- `terminal/commands.jsonl`: zsh `preexec`/`precmd` command start/end rows with command text, cwd, shell, terminal app, command id, and exit status.
- `reports/doctor-report.md`: preflight checks for dependencies, permissions, disk, Hammerspoon, browser capture, Chrome action capture, and a one-second recording/audio smoke test.
- `reports/capture-report.md`: post-session stream counts, first/last timestamps, and obvious missing stream warnings.

The repo also has a local viewer, [tools/capture_viewer.py](../tools/capture_viewer.py), which scans z2h, DayTracker, and Screenpipe data. It is a forensics viewer, not a recorder.

Operational caveat: the June 9 shutdown note says the z2h Hammerspoon loader and zsh hook source line were disabled locally. The repo supports these streams, but the current machine may need `./bin/z2h install-hammerspoon`, `./bin/z2h install-shell-hooks`, and a Hammerspoon/terminal restart before another real session.

Current archive caveat: existing local z2h captures do not contain every implemented stream on every day. A previous note found June 6 had the complete older capture set except no `browser/actions.jsonl`, while June 9 only had input/activity logs. The implementation is ahead of the historical archive.

## Browser Replay

The current browser action recorder is useful, but it is not a Playwright-grade trace.

It captures `page_view`, `click`, `double_click`, `input`, `change`, `submit`, selected `keydown`, and throttled `scroll` rows from Google Chrome tabs. Each row includes page URL/title, target metadata, a CSS selector, coordinates, modifiers, and sometimes input value information.

The selector strategy is best-effort: `id`, `data-testid`/`data-test`/`data-qa`, `name`, `aria-label`, and then `nth-of-type` paths. That is enough to help a human or agent infer intent. It is not robust enough for replay across dynamic apps.

Specific gaps:

- No DOM snapshots.
- No network request/response trace.
- No cookies, localStorage/sessionStorage, profile state, or auth capture.
- No viewport/device scale/display topology.
- No iframe or shadow DOM handling.
- No SPA route-change hook beyond periodic URL/page context.
- No file upload/download events.
- No dialog, permission prompt, extension UI, or browser chrome interactions.
- No wait conditions or assertions.
- Action buffers can be lost around fast navigations before the watcher drains the tab buffer.

Playwright itself can generate code from a controlled browser session, and its trace viewer can record DOM snapshots, screenshots, network, console logs, and action timing for test runs. Chrome DevTools Recorder can record user flows and export JSON/Puppeteer formats. Those are strong for intentional replayable browser tasks, but they are not passive all-day normal-browser capture.

Recommendation: keep z2h `browser/actions.jsonl` as the passive evidence layer. For moments that must be replayable, launch a dedicated Playwright/Chrome Recorder session and store its trace or exported flow in the day folder.

## Terminal And Agent Capture

The current terminal command ledger is valuable and should stay. It records the commands you or agents run in zsh, their cwd, start/end times, and status codes. It is much better than relying on video OCR for shell history.

But it is not a terminal transcript. It does not record stdout, stderr, prompt rendering, full-screen TUI state, interactive stdin, cursor state, or timing of output.

`./bin/z2h terminal` uses asciinema and writes `.cast` files. Asciinema is the right shape for replaying terminal text output; its current format is newline-delimited JSON with a header and timed event stream, including output, optional input, resize, marker, and exit events. Official asciinema does not capture keyboard input by default, which is the right privacy default but means it is not a complete stdin ledger unless explicitly configured or supplemented.

For "I want everything a command printed and whether it failed," there are two distinct needs:

1. Interactive terminal replay: use automatic asciinema/PTY capture for z2h-launched shells. This gives a faithful terminal screen playback, but stdout/stderr are merged and secrets visible in terminal are captured.
2. Non-interactive command evidence: add a wrapper mode that runs commands with stdout and stderr tee'd to separate files linked by `command_id`. This gives cleaner machine analysis, but it will not handle full-screen TUIs or arbitrary interactive sessions.

Codex and Claude Code already appear to keep their own local transcripts outside z2h:

- Codex: `~/.codex/sessions` has 463 JSONL files, about 285 MB; `~/.codex/log` has 146 JSONL files, about 7.2 MB; `~/.codex/history.jsonl` and `~/.codex/shell_snapshots` also exist.
- Claude Code: `~/.claude/projects` is about 2.7 GB across 157 project directories; the zero-to-hero project has its own JSONL under `~/.claude/projects/-Users-alejo-superconductor-projects-zero-to-hero`; `~/.claude/history.jsonl`, `~/.claude/debug`, `~/.claude/paste-cache`, `~/.claude/file-history`, and `~/.claude/shell-snapshots` also exist.

These are high-value, but they should be treated as private source material. A safe next step is metadata-only manifests in the day folder: path, mtime, size, rough time span, session id if exposed, and owning tool. Content indexing should be opt-in and behind redaction because these files likely contain prompts, assistant responses, tool outputs, snippets of private files, environment details, and sometimes secrets.

## Retention And Immutability

Nothing currently guarantees "not deleted ever" across all the relevant data.

z2h writes simple day folders and does not currently delete them, but it also does not create content hashes, immutable snapshots, off-machine backups, or a lockfile that proves all expected streams were archived.

Codex and Claude Code transcripts are tool-owned local storage. They exist today, but z2h does not copy them into the daily archive, and their retention behavior should not be treated as a project contract.

Screenpipe is also tool-owned storage under `~/.screenpipe`; it has its own database/media layout and may have retention or compaction behavior depending on configuration.

The right project-level answer is a daily archive manifest plus backup step:

- Write `manifest.json` or `manifest.jsonl` into each day folder with all expected files, sizes, hashes, time spans, tool versions, privacy class, and source paths.
- Copy or snapshot agent transcript files into a private `agent-transcripts/` area only after deciding the privacy policy.
- Back up the day folder to a second local disk or object storage bucket with versioning.
- Keep a `redactions.jsonl`/`sensitive-intervals.jsonl` file separate from raw capture, so deletion/redaction decisions are explicit and auditable.
- Treat `~/.config/credentials`, browser profiles, keychains, auth files, and raw agent logs as private inputs that need explicit inclusion rules rather than broad recursive ingestion.

## Screenpipe, DayTracker, And z2h

Screenpipe and z2h solve adjacent problems.

z2h is better for the public archive: continuous segmented video, simple day folders, all-tab URL timeline, exact command ledger, sidecars, and session health reports.

Screenpipe is better for private search and AI context: event-driven screenshots, accessibility-tree text, OCR fallback, UI events, audio chunks/transcription, local SQLite, local API, and pipes. Its architecture docs describe event-driven capture that pairs screenshots with accessibility tree data, OCR fallback when accessibility is empty, and local SQLite/media storage.

DayTracker should not be in the future core stack. Existing notes found DayTracker output under `/Users/alejo/Documents/day-tracker/data` with screenshots, active window, visible apps, and AI summaries. It does not appear to record video, audio, terminal commands, or browser action streams. Screenpipe plus z2h dominate it.

Recommended roles:

- z2h: canonical daily archive and publishable recording package.
- Screenpipe: private semantic memory and search layer.
- DayTracker: historical data only, not part of new-computer recording.
- Playwright/Chrome Recorder: targeted replay artifact for browser workflows that must be reproducible.
- asciinema/PTY capture: targeted or automatic terminal replay artifact.
- OBS: optional upgrade when facecam, multi-track audio, or serious production recording matters.

## Options

### Option A: z2h Only

Use `./bin/z2h session` after re-enabling Hammerspoon and shell hooks.

Pros:

- Lowest moving-parts count.
- Produces a clean day folder.
- Good enough for public raw video plus structured reconstruction.
- Already has doctor/report checks.

Cons:

- No OCR/search.
- No audio transcription.
- No webcam.
- No system audio separation.
- No true browser or terminal replay.
- No redaction manifest.

Use this for quick low-risk smoke sessions, not for the final new-computer system.

### Option B: z2h Plus Screenpipe

Run both. z2h records the publishable archive; Screenpipe gives private searchable context.

Pros:

- Best immediate coverage without building much new infrastructure.
- Screenpipe fills screen text, OCR, audio transcription, UI element, and search gaps.
- z2h keeps the simpler archive and terminal/browser ledgers.

Cons:

- Higher CPU, disk, and permission complexity.
- Multiple copies of sensitive data.
- Screenpipe is not a continuous publishable video archive.
- Still does not solve exact Playwright or terminal stdout/stderr replay.

Use this as the default baseline for the new computer.

### Option C: z2h Plus Screenpipe Plus Targeted Replay Layers

Add automatic PTY capture for z2h-launched terminal sessions, metadata ingestion for Codex/Claude transcripts, and a deliberate browser replay mode for tasks that need reproduction.

Pros:

- Covers raw archive, semantic search, terminal replay, agent transcripts, and replayable browser sessions.
- Keeps passive capture separate from deterministic replay.
- Best fit for "humans can follow, AIs can reconstruct, selected tasks can be replayed."

Cons:

- More implementation work.
- Needs a clear privacy model before content indexing.
- Browser replay still requires intentional task boundaries.

This is my recommended target.

### Option D: OBS As The Primary Recorder

Use OBS for screen, webcam, mic, system audio, and multi-track recording, while z2h still records side streams.

Pros:

- Best for facecam and production-quality raw media.
- Multi-track audio makes editing and redaction easier.
- More control over scenes and sources.

Cons:

- Setup is more fragile on a fresh Mac.
- More knobs and permissions.
- Still needs z2h/Screenpipe for structured logs and semantic search.

Use this once the first few sessions prove the content format is worth production polish.

## Recommended Build Order

1. Re-enable and smoke-test the existing z2h stack: Hammerspoon, shell hooks, browser URL watcher, Chrome action watcher, segmented video, doctor, and report.
2. Run a 20-minute z2h plus Screenpipe combined smoke test and measure CPU, disk, dropped streams, and input lag.
3. Add a daily manifest that lists every local source by path, type, size, mtime, start/end span if known, hash where cheap, and privacy class.
4. Add automatic terminal PTY capture for z2h-launched shells, probably asciinema first because it is already installed and integrated.
5. Add agent transcript manifests for `~/.codex` and `~/.claude`, metadata-only by default.
6. Add a targeted browser replay command that launches either Playwright codegen/tracing or Chrome DevTools Recorder-style capture and saves artifacts under `browser/replay/`.
7. Add a redaction/sensitive-interval manifest before any public release workflow.
8. Add optional OBS mode for webcam and multi-track audio once capture reliability is proven.

## Clarifying Questions Before Implementation

1. Is facecam required for the raw archive, or is screen plus mic enough for the first recorded fresh-Mac run?
2. Do you want system audio captured, or should the early sessions avoid app/system sound and rely on narration?
3. Should agent transcripts be indexed by content, or only linked as private manifests until a redaction pass exists?
4. For browser replay, do you want passive best-effort reconstruction of normal Chrome, or explicit "record this workflow for replay" sessions in a controlled browser?
5. Are you comfortable capturing clipboard contents, or should we start with clipboard event metadata only?

## External References Checked

- [Screenpipe architecture](https://docs.screenpi.pe/architecture): event-driven screen/audio capture, accessibility text, OCR fallback, local SQLite/media, API.
- [asciinema CLI](https://docs.asciinema.org/manual/cli/): terminal session recording and replay in `.cast` format.
- [asciicast v3 format](https://docs.asciinema.org/manual/asciicast/v3/): newline-delimited JSON header plus timed event stream for terminal output/input/resize/exit.
- [Playwright test generator](https://playwright.dev/docs/codegen): controlled browser action recording and locator generation.
- [Playwright trace viewer](https://playwright.dev/docs/trace-viewer-intro): recorded traces with screenshots, DOM snapshots, network, console, and action timing.
- [Chrome DevTools Recorder](https://developer.chrome.com/docs/devtools/recorder/overview): record, replay, edit, and export browser user flows.
