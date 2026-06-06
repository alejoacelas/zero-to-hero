# Zero to Hero zero-friction capture options

Date: 2026-06-06

## Goal

Record the new-Mac transition with as little conscious effort as possible, aimed at beginners following along from day 0. The useful output is not just a video file. It is a daily source package:

- full screen recording
- microphone narration
- visible keystrokes
- local input/activity log
- terminal session captures when useful
- transcript for editing
- candidate highlights
- dependency tree linking today's unexplained concepts to earlier or future videos

The key constraint is zero friction. If the workflow depends on remembering to blur, mark, or manually save context before doing the work, it will fail.

## Recommendation

Use a three-layer setup:

1. **Native Mac screen recording or OBS for raw capture**
   - Fastest path: `screencapture -V <seconds> -g -k <file.mov>`.
   - Better long-term path: OBS scene with screen, webcam, mic, and KeyCastr overlay.

2. **KeyCastr plus Hammerspoon for input visibility and local logs**
   - KeyCastr shows keystrokes on screen for the viewer.
   - Hammerspoon writes local JSONL logs of key/mouse/app/window activity so later agents can reconstruct what happened.

3. **Transcript-first editing**
   - Off-the-shelf: Descript or OpusClip for fast experiments.
   - Own pipeline: ffmpeg extracts audio, Whisper/WhisperX transcribes, an agent scores segments, ffmpeg cuts highlights.

Do not start by building a full screen recorder. macOS already gives you screen capture. The first valuable custom layer is the daily package format and the post-processing manifest.

## Options

### Option A: Native Mac recorder plus local logs

Summary: Use macOS `screencapture` for full-screen video, KeyCastr for visible keystrokes, and Hammerspoon for activity/input logs.

Effort: Small

Risk: Low

Pros:

- Almost zero setup.
- No vendor lock-in.
- Works before OBS is configured.
- Easy to script into one command.

Cons:

- No polished webcam layouts.
- Stopping long recordings is still a macOS UI action.
- Less control than OBS for multi-source scenes.

Use this for the first few days.

### Option B: OBS as the main capture console

Summary: Configure OBS once with display capture, webcam, mic, KeyCastr overlay, and optionally OBS websocket control.

Effort: Medium

Risk: Medium

Pros:

- Best free long-form recording tool.
- Handles multiple audio/video sources.
- Scriptable later through OBS websocket.
- Good for all-day capture.

Cons:

- Initial setup has more knobs.
- macOS permissions can be annoying.
- Raw output is less polished than Screen Studio.

Use this once the series is real enough that recording reliability matters.

### Option C: Screen Studio or Recap for polished tutorials

Summary: Use a Mac-native paid/polished screen recorder that automatically zooms and beautifies cursor movement.

Effort: Small

Risk: Medium

Pros:

- Best-looking beginner tutorial output with minimal editing.
- Auto zoom and cursor polish matter a lot for “follow along” content.
- Lower editing burden.

Cons:

- Less automatable than a CLI/OBS pipeline.
- Cost and export limits.
- Might not be good for all-day raw recording.

Use this for the 2-5 minute polished highlight video if OBS/native output feels too raw.

### Option D: Descript/OpusClip for highlight generation

Summary: Upload/import the full recording, edit by transcript, and let AI propose clips.

Effort: Small

Risk: Medium

Pros:

- Fastest way to see whether automatic highlights are good enough.
- Transcript editing is the right editing model for this project.
- Captions and social formats are built in.

Cons:

- AI clip selection may miss what matters for beginner pedagogy.
- Uploading full-day footage may be slow or expensive.
- You still need a review pass.

Use this as a benchmark against the custom pipeline. If Descript/OpusClip is “good enough,” do not build the editor yet.

### Option E: Custom transcript/highlight pipeline

Summary: Keep local media and build scripts that generate transcript, segment scores, cuts, and dependency docs.

Effort: Medium to Large

Risk: Medium

Pros:

- Full control over what “interesting” means.
- Can optimize for beginner explanations, not viral clips.
- Can build the dependency tree automatically.
- Local-first.

Cons:

- More engineering.
- Needs evals, because highlight selection can become vague quickly.
- The first version will be worse than human judgment.

Build this after 3-5 recorded days, when there is real sample footage.

## Input logging stance

The system should be visible, local-only, and explicitly installed by you on your own machine. It should not be hidden, persistent without an indicator, networked, or packaged as a generic keylogger.

The practical version:

- Hammerspoon logs `keyDown`, modifier changes, mouse clicks, app name, bundle ID, and window title to local JSONL files.
- KeyCastr displays typed keys in the video.
- Secure password fields may not be captured by Hammerspoon and should not be relied on.
- If a website or app fails to mark sensitive input as secure, typed text may be logged. For this project you said that is acceptable, but the output still needs review before publishing.

## Daily folder format

```text
~/Movies/zero-to-hero/day-YYYY-MM-DD/
  raw/
    screen-YYYYMMDD-HHMMSS.mov
  terminal/
    terminal-YYYYMMDD-HHMMSS.cast
  inputs.jsonl
  activity.jsonl
  markers.jsonl
  transcript/
  exports/
```

## Starter commands

Start a native Mac recording:

```sh
./bin/z2h start
```

The default duration cap is 8 hours. Stop it early with `Command-Control-Escape` or the macOS menu-bar stop button.

Open today’s folder:

```sh
./bin/z2h folder
```

Record a terminal session:

```sh
./bin/z2h terminal
```

Extract audio from a recording:

```sh
./bin/z2h extract-audio ~/Movies/zero-to-hero/day-YYYY-MM-DD/raw/screen-YYYYMMDD-HHMMSS.mov
```

## First test

1. Run `./bin/z2h start`.
2. Install or open one beginner-facing tool.
3. Narrate out loud what you are doing.
4. Stop the recording.
5. Run `./bin/z2h folder`.
6. Check that the day folder contains a `.mov`, `inputs.jsonl`, and `activity.jsonl`.

If that works, the next build step is a `z2h digest` command:

- extract audio
- transcribe
- summarize steps
- list unexplained dependencies
- propose 5 highlight clips with timestamps

## Sources checked

- Apple Support: macOS Screenshot app can record screen, microphone, clicks, and save recordings.
- Apple Developer: ScreenCaptureKit is the native framework for high-performance screen/audio capture.
- OBS docs: OBS Virtual Camera shares an OBS scene as a webcam source for apps.
- Screen Studio: Mac screen recorder with automatic zoom, smooth cursor, and backgrounds.
- KeyCastr GitHub/Homebrew: open-source macOS keystroke visualizer, installable via Homebrew cask.
- Hammerspoon docs: `hs.eventtap` can observe keyboard/mouse events and reports when secure input prevents keyboard interception.
- Auto-Editor: local/browser video editor that cuts silence and stillness.
- Descript docs: transcript-based video editing and AI clip creation.
- OpenAI Whisper GitHub: speech recognition model that requires ffmpeg for local transcription.
- asciinema docs/Homebrew: terminal session recording for macOS.
