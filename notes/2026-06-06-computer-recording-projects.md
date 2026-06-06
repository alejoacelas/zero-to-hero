# Computer Recording Projects And Zero To Hero Format

Date: 2026-06-06

## Short Answer

Yes, there are precedents, but the exact shape of "record my whole computer day while becoming an AI power user, then publish the raw archive plus highlights plus dependency graph" looks unusually underexplored.

The closest ancestors are:

- **Lifecasting / lifelogging:** public or private attempts to record a whole life or working life.
- **Live programming streams:** people broadcasting software work in real time, often archived on YouTube.
- **Long-form build-in-public course archives:** projects where the learning value comes from seeing the full decision path, not only the polished result.
- **AI-memory desktop tools:** modern continuous screen/audio capture tools that index computer activity, mostly for private recall rather than publication.

My independent view: the concept is strong, but the dangerous part is not editing. The dangerous part is privacy and consent. If the project starts with "new Mac setup", it will include account creation, API keys, card details, email inboxes, Slack messages, calendars, DMs, customer data, and other people's private information. Treat raw footage as toxic until proven safe.

## Useful Precedents

### Handmade Hero

Link: https://hero.handmade.network/

Casey Muratori's *Handmade Hero* is probably the cleanest precedent for "watch the whole craft process, not just the answer." It is an ongoing project to build a complete game, with video explanations of every line of source code. The format is not a life-recording project, but it has the right educational mechanics:

- numbered daily/episode structure
- real work shown in order
- long raw videos
- companion episode guide
- searchable archive
- dependency on previous episodes

This is the precedent I would study most closely for your "dependency tree with links to previous videos" idea.

### Livecoding.tv And Programming Livestreams

YC post: https://www.ycombinator.com/blog/livecoding-dot-tv-yc-s15-is-twitch-for-coding/

Livecoding.tv was explicitly framed as "Twitch for coding": developers streamed themselves coding products live, and viewers could ask questions or give feedback. The specific platform is less important than the category it demonstrated: there is viewer demand for watching raw development work.

Related research:

- *An Exploratory Study of Live-Streamed Programming*: https://arxiv.org/abs/1907.05931
- *Streaming Software Development: Accountability, Community, and Learning*: https://arxiv.org/abs/2302.00169

Those papers are useful because they treat programming livestreams as a real learning/accountability/community practice, not just content.

### Coding Garden / Twitch Archive Style

Link: https://github.com/codinggarden

Coding Garden is an example of the "stream, archive, and keep code/resources linked" pattern. The GitHub org mentions code and resources for Twitch and YouTube videos/livestreams, including a YouTube archive channel.

The relevant format lesson: do not make YouTube the only structure. Put the resources, links, repo state, timestamps, and daily notes somewhere web-native and navigable.

### Justin.tv And Lifecasting

Guardian story: https://www.theguardian.com/technology/2007/apr/01/news.theobserversuknewspages

Justin Kan's original Justin.tv project was a 24/7 wearable-camera lifecast. It is not computer-screen-first, but it is a direct ancestor of "publish almost everything I do." The obvious lesson is that the audience hook is real, but the privacy/social cost is real too.

### JenniCam

Reference: https://en.wikipedia.org/wiki/Jennifer_Ringley

Jennifer Ringley's JenniCam, launched in 1996, is one of the early examples of voluntarily exposing a private life online through a constantly updating webcam. Again, not screen capture, but historically important for understanding lifecasting as a format.

### MyLifeBits

Microsoft Research: https://www.microsoft.com/en-us/research/project/mylifebits/

MyLifeBits was a Microsoft Research project around a searchable lifetime archive: web pages, communications, media, annotations, and personal records. It was not primarily public content, but it is a strong conceptual ancestor for the indexing and dependency-map part of your idea.

## Current Tool Families

### Capture

**OBS Studio**

- Link: https://obsproject.com/kb/obs-studio-overview
- macOS audio capture guide: https://obsproject.com/kb/macos-desktop-audio-capture-guide
- multi-track audio guide: https://obsproject.com/kb/multiple-audio-track-recording-guide

OBS is the obvious backbone for full-day local capture. On current macOS, OBS supports desktop/application audio capture, and it can record multiple audio tracks. Multi-track audio matters because you can keep microphone, system audio, and app audio separable in editing.

Practical capture approach:

- record locally, not directly public
- use MKV for crash tolerance, then remux
- separate mic/system/audio tracks
- have a "privacy scene" hotkey that shows a safe holding screen
- have a "pause recording" hotkey for login/payment/account moments
- keep raw recordings private until redaction is complete

**Screen Studio / Tella / Recap.Studio / Tight Studio**

These are better for polished short tutorials than for full-day capture. They can add auto zooms, cursor smoothing, keyboard overlays, captions, and nicer exports.

Examples:

- Tella editing and auto zoom docs: https://www.tella.tv/help/editing/edit-a-video
- Recap.Studio: https://recap.studio/
- Tight Studio: https://tight.studio/

My read: use these for the 2-5 minute highlight video, not as the only source of truth for the day.

### Continuous Searchable Desktop Memory

**screenpipe**

- Site/use case: https://screenpipe.com/resources/use-cases/personal-ai-memory
- GitHub: https://github.com/screenpipe/screenpipe

screenpipe continuously captures screen and audio, extracts text, transcribes audio, and stores a searchable local memory. It is one of the closest tool matches for "agent runs through the whole transcript and finds unexplained dependencies." It may be more useful as a parallel indexing layer than as the final publishable recording pipeline.

**ActivityWatch**

Link: https://activitywatch.net/

ActivityWatch tracks active apps, windows, browser usage, and editor activity locally. It will not produce video, but it can give you a timeline skeleton:

- when Terminal was active
- when browser docs were active
- which apps dominated the day
- where to look in the recording

### Redaction / Privacy

**Commercial redaction tools**

Examples:

- Sighthound Redactor: https://www.redactor.com/features
- PiiBlur: https://piiblur.com/

These tools are aimed at automatically detecting and redacting faces, screens, documents, IDs, credit cards, QR codes, etc. They are worth testing, but I would not trust any automated system as the sole release gate for a full-day computer recording.

**DIY redaction stack**

Useful building blocks:

- Microsoft Presidio for PII detection: https://microsoft.github.io/presidio/
- FFmpeg filters such as drawbox/boxblur: https://www.ffmpeg.org/ffmpeg-filters.html
- OCR from macOS Vision, Tesseract, Google Vision, or other OCR engines
- a manual review checklist before upload

Important: blur is sometimes the wrong primitive. For passwords, card numbers, API keys, tokens, addresses, private messages, and client data, prefer opaque black boxes or deletion of that segment. Blur can be visually reversible or guessable, and it still leaves timing/context clues.

### Editing And Highlights

**Descript**

Docs: https://help.descript.com/hc/en-us/articles/10165881574413-Recorder-overview

Descript is useful for transcript-based editing, captions, filler removal, and rough cutting. It is not ideal as the only capture system for all-day screen recording, especially given cloud upload/privacy considerations.

**DaVinci Resolve**

Blackmagic support/manuals: https://www.blackmagicdesign.com/support

Resolve is the right serious editor if you want manual control and tracked masks/redaction. It is probably overkill for day one, but it is where I would expect the pipeline to end up if quality matters.

**FFmpeg**

Docs: https://www.ffmpeg.org/ffmpeg-filters.html

FFmpeg is the workhorse for automation:

- split long recordings into chapters
- generate thumbnails
- burn in timestamp overlays
- mute/remove sensitive audio segments
- apply scripted redaction boxes
- concatenate highlights
- compress for upload

**Silence/filler removal tools**

Examples:

- AutoTrim: https://www.autotrim.app/
- SavvyCut: https://www.savvycut.com/
- Seamcut: https://seamcut.com/

These are useful for highlight assembly if the daily narration is continuous. They do not solve the "what was interesting?" problem by themselves.

## YouTube Constraint

Official YouTube help says uploads can be up to **256 GB or 12 hours**, whichever is less, once the account is verified:

https://support.google.com/youtube/answer/71673

That makes a full working day plausible as one upload if you stay under 12 hours, but it argues for daily chapters or multiple parts rather than one giant raw artifact.

## Recommended Format

### Public Output

For each day:

1. **5-minute main video**
   - one thing the viewer can copy today
   - "what changed on the machine"
   - "what I learned"
   - "what broke"

2. **Full redacted archive**
   - unlisted or public depending on sensitivity
   - chaptered
   - with timestamps and links

3. **Dependency page**
   - tools installed
   - accounts needed
   - concepts introduced
   - previous days required
   - unresolved dependencies
   - links to guides/videos/docs

4. **Daily machine changelog**
   - installed apps
   - shell commands
   - config files changed
   - credentials created, without values
   - automations created

5. **Newsletter**
   - "try this 5-minute thing"
   - one concrete exercise
   - link to the daily dependency page

### Internal Pipeline

Capture:

- OBS full-day recording
- ActivityWatch timeline
- screenpipe searchable desktop memory
- shell history export
- transcript with Whisper or a similar speech-to-text tool

Index:

- generate transcript
- sample screenshots every N seconds
- OCR screenshots
- build a merged timeline of speech + OCR + app/window titles + shell commands

Detect:

- flag sensitive terms and visual regions
- flag unexplained dependencies
- flag "I installed X", "I used Y", "I logged into Z", "I assumed A"
- flag promising highlight candidates

Review:

- manual redaction pass
- automated redaction pass
- second manual pass before upload

Publish:

- highlights video
- full archive
- dependency page
- newsletter

## Key Product Decision

I would avoid uploading "everything" from the start. A better first commitment is:

- record everything locally
- publish a safe 5-minute daily highlight
- publish a redacted 30-90 minute "source tape" for the useful work
- only publish the full all-day archive after the redaction system has survived several dry runs

The public promise can still be radical transparency. The implementation should be conservative around secrets and other people's data.

## Specific Pilot

Run a 3-day pilot:

Day 0: install Claude Code and Codex

- Use a fresh macOS user account or a "public workbench" profile.
- Do not log into personal Gmail/Slack/cards on camera unless the recording is paused.
- Record with OBS.
- Track with ActivityWatch and screenpipe.
- Produce a dependency page.

Day 1: install WhisprFlow

- Capture installation, permissions, first useful workflow.
- Explain microphone/privacy permissions.
- Build the first automation: transcript extraction.

Day 2: install Git

- Capture actual setup and SSH key flow, but do not show private key contents.
- Make the dependency page explain terminal, shell, PATH, Homebrew, SSH, and GitHub.

At the end of the pilot, measure:

- hours recorded
- hours spent editing
- number of redaction incidents
- number of useful viewer-facing clips
- whether the dependency page made the day meaningfully easier to follow

If editing takes more than 90 minutes per day, the format is too heavy unless the automation improves.

## Strong Recommendation

The project should be framed less as "watch me use a computer for eight hours" and more as:

> A complete, navigable public apprenticeship in becoming an AI power user.

That makes the raw archive a trust layer, not the main product. The main product is the progression, dependency graph, five-minute daily challenge, and honest view of the mistakes.

