# Sample Capture Timeline

The clip this timeline describes is not in the repository.

Source video:

```text
~/Movies/zero-to-hero/day-2026-06-06/raw/screen-20260606-080135.mov
```

The source recording starts at `2026-06-06T07:01:35Z`.
This sample starts at source offset `+00:00:09.000`, so sample time `+00:00:00.000` is `2026-06-06T07:01:44Z`.

| Sample Time | Source Time | Stream | What The Log Says |
|---:|---:|---|---|
| `+00:00:02` | `2026-06-06T07:01:46Z` | input | KeyCastr receives typed text: `is ` |
| `+00:00:03` | `2026-06-06T07:01:47Z` | activity | Front app is `KeyCastr` |
| `+00:00:05` | `2026-06-06T07:01:49Z` | input | `Cmd+Tab` from Superconductor |
| `+00:00:06` | `2026-06-06T07:01:50Z` | input | Chrome receives `Cmd+T` |
| `+00:00:07` | `2026-06-06T07:01:51Z` | input digest | Chrome typing burst starts |
| `+00:00:08` | `2026-06-06T07:01:52Z` | activity | Front window is `New Tab - Google Chrome` |
| `+00:00:15` | `2026-06-06T07:01:59Z` | input digest | Chrome typing burst ends |

Readable reconstructed burst:

```text
is this key stroke being captured? how? ;lds'ds;'
```

The important thing is not this specific text. The important thing is that the video, keystroke log, app/window log, and generated readable digest can point to the same moment with explicit timestamps.
