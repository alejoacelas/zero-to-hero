# Account Strategy For Zero To Hero

Date: 2026-06-06

## Context

Zero to Hero should show the setup path from scratch without pretending Alejandro
is a beginner. The series can be faithful by going through the steps on camera:
creating clean projects, configuring accounts, making beginner-facing choices, and
explaining what each step does.

The tension is account state. Some existing accounts carry valuable identity and
credibility. Other accounts carry private history, clutter, OAuth grants, inboxes,
files, billing history, and settings that make the series harder to record safely.

## Working Principle

Start fresh where state matters. Keep the existing account where identity matters.

That means:

- If the account is mainly a public identity, handle, reputation, or long-term
  trust anchor, keep the durable identity.
- If the account is mainly a container for private data, demos, files, email,
  browser history, OAuth apps, cloud resources, or screenshots, prefer a clean
  account or clean organization.
- Be transparent with the audience: "I already have this account, but I am doing
  the setup path from scratch. If you do not have the account yet, this is where
  you would create it."

## Current Lean

### GitHub

Keep the existing `alejoacelas` GitHub account.

Reasoning:

- The handle is good and likely hard to replace with an equally good one.
- GitHub identity compounds over time: repos, stars, followers, contribution
  history, trust, and recognizability.
- The beginner-relevant part is not whether the account is brand new. It is
  whether the series shows how to create a repo, clone it, set up SSH keys, make
  commits, push branches, open PRs, and read GitHub UI states.

Fresh elements to create inside the existing GitHub account:

- new repo(s)
- new SSH key for the new Mac
- new GitHub auth flow on the machine
- fresh project secrets/tokens
- clean browser profile if screenshots are risky

### Google

Create a fresh Google identity for the series, or at least a fresh Google browser
profile backed by a separate account.

Reasoning:

- Google accounts expose a lot of private surface area: Gmail, Drive, Calendar,
  YouTube, Photos, Chrome history, OAuth grants, contacts, payments, and account
  recovery details.
- A fresh account makes screen recording much safer.
- A clean account makes the viewer experience clearer because there is less
  legacy clutter.
- The Google account is more likely to become the root identity for many other
  tools, so the decision should be deliberate.

The open question is whether that fresh identity should be:

1. A simple new Gmail account.
2. A custom-domain Google Workspace account.
3. A temporary Gmail used only for recording, with durable assets later moved to
   a more permanent domain-backed identity.

### OpenAI Developer Account

Do not automatically create a disposable OpenAI developer account just for purity.

The better default is to separate durable billing/identity from demo state:

- Use a durable identity for paid API access, billing, and production-ish work.
- Create fresh projects, API keys, service accounts, evals, prompts, and example
  apps for the series.
- If a new account or organization is created, tie it to an email/domain that is
  meant to survive the series, not to a throwaway account that may later become
  annoying to migrate away from.

This needs verification before final setup: how OpenAI currently handles account,
organization, project, billing, ownership, and email changes. Treat migration as
frictionful unless confirmed otherwise.

## Domain-Backed Google Account Question

A custom-domain Google Workspace account is attractive because it can become the
long-term root identity for the series:

- cleaner email address
- better separation from personal Gmail
- easier to reason about as an organization
- better fit for cloud projects, billing, Drive, YouTube, and future collaborators
- more professional if the series becomes a real property

The risk is choosing the domain too early.

Even when account/domain changes are technically possible, migrations tend to be
annoying. Assume that email identity, OAuth ownership, Drive ownership, YouTube
channels, cloud projects, billing profiles, and recovery flows will not migrate
cleanly without planning.

## Migration Stance

Plan as if migration is possible but expensive.

Do not put durable assets into a disposable account unless there is a clear exit
plan. Durable assets include:

- domains
- YouTube channels
- Google Cloud projects
- OAuth apps
- billing profiles
- OpenAI organizations/projects with real usage
- source-of-truth Drive folders
- production API keys
- long-term email addresses shown publicly

For throwaway or demo state, migration does not matter much:

- sandbox repos
- tutorial projects
- temporary API keys
- test Google Cloud projects
- demo Drive files
- example OAuth clients
- browser profiles

## Practical Operating Model

Use three layers:

1. Durable public identity
   - GitHub: keep `alejoacelas`.
   - Domain: choose carefully before making it the public root.
   - OpenAI/API billing: prefer a long-term identity or organization.

2. Clean recording identity
   - Fresh Google account/profile for the series.
   - Clean Chrome profile.
   - Fresh Drive/Gmail/Calendar/YouTube surface so recordings are safer.

3. Fresh project state
   - New repos.
   - New keys.
   - New cloud projects.
   - New API keys.
   - New local machine setup.

This keeps the series faithful without sacrificing long-term identity assets.

## Open Decisions

- What domain should the series use, if any?
- Should the new Google identity be consumer Gmail or Google Workspace?
- Should YouTube live under the fresh Google identity, a Brand Account, or a
  longer-term domain-backed Workspace identity?
- Should OpenAI developer work live under the existing personal account, a new
  organization, or a series-specific organization?
- Which assets need to be considered permanent from day one?

## Next Step

Before creating long-lived accounts, make a one-page account map:

- account name
- purpose
- public/private
- durable/temporary
- what assets it will own
- what would happen if it needed to be migrated later

Then create the minimum fresh account set needed for the next recording session,
while keeping durable identity decisions reversible where possible.
