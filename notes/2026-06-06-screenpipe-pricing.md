# Screenpipe Pricing And Feature Split

Date: 2026-06-06

## Bottom Line

Screenpipe has a free, source-available/open-source path and paid commercial app/cloud paths.

The practical split is:

- Free CLI / self-hosted: local recording, local storage, local REST API, MCP access, and terminal-first workflows.
- $400 lifetime desktop license: signed desktop app with visual timeline, guided setup, app settings, search, chat, pipes, AI connections, automatic updates, and currently 1 month of Screenpipe Cloud included.
- $600 lifetime + 1 year cloud bundle: everything in the lifetime app plus 12 months of cloud features.
- Cloud add-on after included time: the About page says cloud features are available as a $35/month add-on.
- Team / enterprise: current onboarding search result says $150/seat/month from 5 seats, with SSO and self-hosted available. Team docs focus on encrypted shared configs, managed presets, and filters.

There is a messaging inconsistency: the current onboarding and About pages advertise one-time lifetime pricing, while the GitHub README's embedded LLM reference says the signed desktop app uses subscriptions and that new lifetime purchases are no longer sold. The current pricing/download page should be treated as the source of truth before purchase.

## Source Links

- Current onboarding/pricing page: https://screenpipe.com/onboarding
- About/pricing page: https://screenpipe.com/about
- GitHub repository: https://github.com/screenpipe/screenpipe
- Repository license: https://github.com/screenpipe/screenpipe/blob/main/LICENSE.md
- Enterprise directory license: https://github.com/screenpipe/screenpipe/blob/main/ee/LICENSE
- Getting started docs: https://docs.screenpi.pe/getting-started
- FAQ: https://docs.screenpi.pe/faq
- Privacy data flow: https://docs.screenpi.pe/privacy-data-flow
- Cloud archive docs: https://docs.screenpi.pe/cloud-archive
- Connections docs: https://docs.screenpi.pe/connections
- Teams docs: https://docs.screenpi.pe/teams

## Pricing Observed

### Current Public Purchase Options

From the onboarding search result and About page:

- Lifetime license: $400 one-time.
- Lifetime + 1 year cloud: $600 one-time.
- Team: $150/seat/month, self-serve from 5 seats; SSO and self-hosted available.
- Cloud add-on: About page says cloud features are available as a $35/month add-on.

The onboarding crawler text listed the $400 lifetime license as:

- Pre-built app, 2-minute setup
- Personal onboarding call with the founder
- Code signed, no warnings
- Automatic updates
- AI-powered search and memory
- Scheduled AI agents, called pipes
- Priority Discord support
- Pay once, use forever
- 1 month Screenpipe Cloud free

The $600 bundle was listed as:

- Everything in lifetime
- Personal onboarding call with the founder
- 12 months Screenpipe Cloud included
- 10x more accurate transcription
- Built-in Claude Opus 4.7
- Confidential-inference AI PII removal using Nvidia H200 TEE
- End-to-end encrypted cloud archive
- Encrypted pipe sync across devices
- 50+ integrations
- Priority Discord support

## Free / Open-Source Path

Screenpipe's docs distinguish the desktop app from the CLI:

- Desktop app: visual timeline, pipes, connections, chat, settings, and guided permissions.
- CLI: free local recording, REST API access, and terminal-first workflows.

The CLI command is:

```sh
npx screenpipe@latest record
```

The CLI starts the daemon and stores data under `~/.screenpipe/`. After that, you can use:

- Local REST API on `localhost:3030`
- MCP server for Claude/Cursor/etc.
- Local search over captured screen/audio data
- Fully offline local model setup with Ollama/local Whisper, if configured

The FAQ says offline-capable pieces include screen capture, audio capture, OCR fallback, accessibility text extraction, local transcription, search, and the local API. Network-required pieces include cloud transcription, cloud AI providers, cloud archive/team sync, login/license verification, and connected-app proxies.

## Paid Desktop License Path

The paid desktop app mainly buys convenience, packaging, and app-level features rather than the basic right to run the capture engine.

Based on docs, paid desktop/app features include:

- Signed native desktop app for macOS, Windows, and Linux
- Visual timeline
- Built-in search/chat UI
- Guided permission flow
- Settings UI for capture, filters, AI models, privacy, storage, and updates
- Pipes UI and pipe store
- Connections UI
- Automatic desktop updates
- Account/license handling
- Included Screenpipe Cloud credits on paid plans, per FAQ wording

This is likely the right option if you want to use Screenpipe as a daily app rather than a developer daemon.

## Cloud / Pro Features

Cloud is not the same as the $400 lifetime app license.

Cloud features mentioned across pages include:

- More accurate cloud transcription
- Hosted cloud AI / included cloud AI credits
- Encrypted cloud archive
- Encrypted cross-device sync
- Encrypted pipe sync
- Confidential-inference PII removal
- OAuth/app connections requiring Pro

The cloud archive docs explicitly say cloud archive requires a Screenpipe Pro subscription and that storage limits depend on the Pro plan. The connections docs say OAuth connections require a Pro subscription.

Privacy docs say data stays local by default. Data leaves the machine only when you enable cloud AI, cloud transcription/media analysis, connected-app proxy calls, cloud archive/sync, team sharing, or send diagnostic logs yourself.

## Team / Enterprise Features

Team docs describe:

- End-to-end encrypted shared pipe configurations
- Shared window filters
- Shared URL filters
- Managed AI presets
- Admin/member roles
- Client-side encryption where the server stores encrypted blobs but not the decryption key

The onboarding page also advertises team pricing at $150/seat/month from 5 seats, with SSO and self-hosted available.

## Licensing

The repo is not simply "everything MIT."

`LICENSE.md` says:

- The repository is MIT licensed by default.
- Code under `ee/` is excluded and licensed under the Screenpipe Enterprise Edition License.

`ee/LICENSE` says Enterprise Edition code may only be used in production if the user/entity has agreed to Screenpipe's subscription terms or another governing agreement and has a valid enterprise license for the correct number of seats. Development and testing copying/modification is allowed without a subscription, but production/distribution rights are restricted.

The `ee/` directory includes:

- `ee/desktop`
- `ee/desktop-rust`
- `ee/sdk`

So for personal use, the free CLI is straightforward. For reuse/commercialization, inspect whether the specific code path touches `ee/`.

## Recommendation For Alejandro

If you just want to evaluate Screenpipe:

1. Start with the free CLI (`npx screenpipe@latest record`) to test capture quality, local search, CPU/RAM, disk growth, and MCP usefulness.
2. Buy the $400 lifetime desktop license only if the GUI, automatic updates, guided setup, app settings, pipes UI, and bundled support save enough time.
3. Treat the $600 bundle or $35/month cloud add-on as a separate decision: buy it only if you need better cloud transcription, cloud AI, encrypted archive/sync, OAuth integrations, or cross-device/team workflows.
4. Before purchasing, re-check `https://screenpipe.com/onboarding` because their docs explicitly say plan details can change and current messaging has drift.

