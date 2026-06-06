# /// script
# requires-python = ">=3.11"
# ///
"""Convert Zero to Hero Hammerspoon input JSONL into a readable timeline."""

from __future__ import annotations

import argparse
import csv
import glob
import json
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SPECIAL_KEYS = {
    36: "Enter",
    48: "Tab",
    49: "Space",
    50: "`",
    51: "Backspace",
    53: "Escape",
    55: "Command",
    56: "Shift",
    57: "CapsLock",
    58: "Option",
    59: "Control",
    60: "RightShift",
    61: "RightOption",
    62: "RightControl",
    63: "Fn",
    123: "Left",
    124: "Right",
    125: "Down",
    126: "Up",
}

PRINTABLE_KEY_FALLBACKS = {
    24: "=",
    27: "-",
    30: "]",
    33: "[",
    39: "'",
    41: ";",
    42: "\\",
    43: ",",
    44: "/",
    47: ".",
    50: "`",
}

MODIFIER_ORDER = ["cmd", "ctrl", "alt", "shift", "fn", "capslock"]
MODIFIER_LABELS = {
    "cmd": "Cmd",
    "ctrl": "Ctrl",
    "alt": "Opt",
    "shift": "Shift",
    "fn": "Fn",
    "capslock": "Caps",
}


@dataclass
class TypingBurst:
    start_ts: str
    end_ts: str
    app: str
    windows: list[str] = field(default_factory=list)
    text: str = ""
    raw_chars: int = 0
    backspaces: int = 0
    enters: int = 0
    tabs: int = 0
    secure_events: int = 0

    def add_window(self, window: str) -> None:
        if window and (not self.windows or self.windows[-1] != window):
            self.windows.append(window)

    @property
    def window_summary(self) -> str:
        if not self.windows:
            return ""
        if len(self.windows) == 1:
            return self.windows[0]
        return f"{self.windows[0]} -> {self.windows[-1]}"


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def epoch_ms(value: str) -> int:
    return int(parse_ts(value).timestamp() * 1000)


def row_epoch_ms(row: dict[str, Any]) -> int:
    raw_ms = row.get("ts_unix_ms")
    if isinstance(raw_ms, int):
        return raw_ms
    if isinstance(raw_ms, float):
        return int(raw_ms)
    if isinstance(raw_ms, str) and raw_ms.isdigit():
        return int(raw_ms)
    return epoch_ms(str(row.get("ts", "1970-01-01T00:00:00Z")))


def format_offset(ms: int) -> str:
    sign = "-" if ms < 0 else ""
    ms = abs(ms)
    total_seconds, millis = divmod(ms, 1000)
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                row["_line_number"] = line_number
                rows.append(row)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_number}: invalid JSON: {exc}") from exc
    rows.sort(key=lambda row: (row_epoch_ms(row), row.get("_line_number", 0)))
    return rows


def expand_recording_metadata(explicit_paths: list[str], patterns: list[str]) -> list[str]:
    paths = list(explicit_paths)
    for pattern in patterns:
        expanded = str(Path(pattern).expanduser())
        paths.extend(glob.glob(expanded))
    return sorted(dict.fromkeys(paths))


def read_recording_metadata(paths: list[str]) -> list[dict[str, Any]]:
    recordings: list[dict[str, Any]] = []
    for raw_path in paths:
        path = Path(raw_path).expanduser()
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as handle:
            meta = json.load(handle)
        start_ms = int(meta.get("started_at_unix_ms") or 0)
        end_ms = int(meta.get("ended_at_unix_ms") or 0)
        if not start_ms or not end_ms:
            continue
        recordings.append(
            {
                "path": path,
                "video_path": meta.get("video_path") or "",
                "video_name": Path(meta.get("video_path") or path.stem).name,
                "start_ms": start_ms,
                "end_ms": end_ms,
                "started_at_utc": meta.get("started_at_utc") or "",
                "ended_at_utc": meta.get("ended_at_utc") or "",
            }
        )
    recordings.sort(key=lambda item: item["start_ms"])
    return recordings


def sync_label(ts: str, recordings: list[dict[str, Any]]) -> str:
    if not ts or not recordings:
        return ""
    ts_ms = epoch_ms(ts)
    for recording in recordings:
        if recording["start_ms"] <= ts_ms <= recording["end_ms"]:
            return f"{recording['video_name']} +{format_offset(ts_ms - recording['start_ms'])}"
    nearest: tuple[int, dict[str, Any], str] | None = None
    for recording in recordings:
        if ts_ms < recording["start_ms"]:
            distance = recording["start_ms"] - ts_ms
            label = f"{recording['video_name']} starts in {format_offset(distance)}"
        else:
            distance = ts_ms - recording["end_ms"]
            label = f"{recording['video_name']} ended {format_offset(distance)} ago"
        if nearest is None or distance < nearest[0]:
            nearest = (distance, recording, label)
    return nearest[2] if nearest else ""


def is_plain_text(chars: str) -> bool:
    if len(chars) != 1:
        return False
    if chars in {"\r", "\n", "\t", "\x1b", "\x7f"}:
        return False
    return chars.isprintable()


def key_name(row: dict[str, Any]) -> str:
    chars = row.get("characters") or ""
    key_code = row.get("key_code")
    if chars == "\r":
        return "Enter"
    if chars == "\t":
        return "Tab"
    if chars == "\x1b":
        return "Escape"
    if chars == "\x7f":
        return "Backspace"
    if chars and chars.isprintable():
        return chars.upper() if len(chars) == 1 else repr(chars)
    if key_code in PRINTABLE_KEY_FALLBACKS:
        return PRINTABLE_KEY_FALLBACKS[key_code]
    return SPECIAL_KEYS.get(key_code, f"Key{key_code}")


def shortcut_name(row: dict[str, Any]) -> str:
    flags = row.get("flags") or []
    mods = [MODIFIER_LABELS[flag] for flag in MODIFIER_ORDER if flag in flags]
    name = key_name(row)
    if name in {"Command", "Shift", "Option", "Control", "Fn", "CapsLock"}:
        return name
    if mods:
        return "+".join([*mods, name])
    return name


def should_treat_as_shortcut(row: dict[str, Any]) -> bool:
    flags = set(row.get("flags") or [])
    # Shift/Fn/Caps can still produce normal text. Cmd/Ctrl/Opt generally means
    # navigation or app command, not typed content.
    return bool(flags.intersection({"cmd", "ctrl", "alt"}))


def markdown_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def display_text(value: str) -> str:
    if not value:
        return ""
    return value.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def maybe_start_or_continue(
    current: TypingBurst | None,
    row: dict[str, Any],
    max_gap_seconds: float,
) -> TypingBurst:
    ts = row.get("ts") or ""
    app = row.get("app") or "unknown"
    window = row.get("window") or ""
    if current is None:
        current = TypingBurst(start_ts=ts, end_ts=ts, app=app)
    else:
        gap = (parse_ts(ts) - parse_ts(current.end_ts)).total_seconds()
        if app != current.app or gap > max_gap_seconds:
            raise ValueError("current burst should have been flushed before continuing")
        current.end_ts = ts
    current.add_window(window)
    return current


def build_digest(rows: list[dict[str, Any]], max_gap_seconds: float) -> dict[str, Any]:
    bursts: list[TypingBurst] = []
    shortcuts: list[dict[str, str]] = []
    clicks: list[dict[str, Any]] = []
    scroll_counter: Counter[tuple[str, str]] = Counter()
    event_counter = Counter(row.get("input_type") or "unknown" for row in rows)

    current: TypingBurst | None = None

    def flush_current() -> None:
        nonlocal current
        if current and (current.text or current.raw_chars or current.backspaces or current.enters or current.tabs):
            bursts.append(current)
        current = None

    for row in rows:
        input_type = row.get("input_type")
        ts = row.get("ts") or ""
        app = row.get("app") or "unknown"
        window = row.get("window") or ""

        if input_type != "key_down":
            if input_type == "mouse_down":
                flush_current()
                clicks.append(row)
            elif input_type == "scroll":
                scroll_counter[(app, window)] += 1
            continue

        chars = row.get("characters") or ""
        secure = bool(row.get("secure_input"))

        if current is not None:
            gap = (parse_ts(ts) - parse_ts(current.end_ts)).total_seconds()
            if app != current.app or gap > max_gap_seconds or should_treat_as_shortcut(row):
                flush_current()

        if should_treat_as_shortcut(row):
            shortcuts.append(
                {
                    "ts": ts,
                    "app": app,
                    "window": window,
                    "shortcut": shortcut_name(row),
                }
            )
            continue

        if secure:
            current = maybe_start_or_continue(current, row, max_gap_seconds)
            current.secure_events += 1
            current.raw_chars += 1
            continue

        if chars == "\x7f":
            current = maybe_start_or_continue(current, row, max_gap_seconds)
            current.text = current.text[:-1]
            current.backspaces += 1
            current.raw_chars += 1
            continue

        if chars == "\r":
            current = maybe_start_or_continue(current, row, max_gap_seconds)
            current.enters += 1
            current.raw_chars += 1
            flush_current()
            continue

        if chars == "\t":
            current = maybe_start_or_continue(current, row, max_gap_seconds)
            current.tabs += 1
            current.raw_chars += 1
            continue

        if is_plain_text(chars):
            current = maybe_start_or_continue(current, row, max_gap_seconds)
            current.text += chars
            current.raw_chars += 1
            continue

        fallback = PRINTABLE_KEY_FALLBACKS.get(row.get("key_code"))
        if fallback:
            current = maybe_start_or_continue(current, row, max_gap_seconds)
            current.text += fallback
            current.raw_chars += 1
            continue

        shortcuts.append(
            {
                "ts": ts,
                "app": app,
                "window": window,
                "shortcut": shortcut_name(row),
            }
        )

    flush_current()

    return {
        "event_counter": event_counter,
        "bursts": bursts,
        "shortcuts": shortcuts,
        "clicks": clicks,
        "scroll_counter": scroll_counter,
    }


def write_markdown(
    output: Path,
    source: Path,
    rows: list[dict[str, Any]],
    digest: dict[str, Any],
    tsv_path: Path | None,
    recordings: list[dict[str, Any]],
) -> None:
    event_counter: Counter[str] = digest["event_counter"]
    bursts: list[TypingBurst] = digest["bursts"]
    shortcuts: list[dict[str, str]] = digest["shortcuts"]
    clicks: list[dict[str, Any]] = digest["clicks"]
    scroll_counter: Counter[tuple[str, str]] = digest["scroll_counter"]

    first_ts = rows[0].get("ts", "") if rows else ""
    last_ts = rows[-1].get("ts", "") if rows else ""

    lines: list[str] = [
        "# Readable Inputs",
        "",
        f"Generated: {iso_now()}",
        f"Source: `{source}`",
        f"Time span: `{first_ts}` to `{last_ts}`",
        f"Events: `{len(rows)}`",
        "",
        "## Recording Sync",
        "",
    ]

    if recordings:
        lines.extend(["| Video | Start UTC | End UTC |", "|---|---|---|"])
        for recording in recordings:
            lines.append(
                "| "
                + " | ".join(
                    [
                        markdown_escape(recording["video_name"]),
                        markdown_escape(recording["started_at_utc"]),
                        markdown_escape(recording["ended_at_utc"]),
                    ]
                )
                + " |"
            )
    else:
        lines.append("No recording metadata sidecars were provided.")

    lines.extend(
        [
            "",
            "## Event Counts",
            "",
            "| Type | Count |",
            "|---|---:|",
        ]
    )

    for event_type, count in event_counter.most_common():
        lines.append(f"| {markdown_escape(event_type)} | {count} |")

    lines.extend(
        [
            "",
            "## Typing Bursts",
            "",
            "These are reconstructed from individual key events. Backspaces are applied to the final text.",
            "",
            "| Start | End | Sync | App | Window | Final Text | Raw Keys | Edits |",
            "|---|---|---|---|---|---|---:|---|",
        ]
    )

    for burst in bursts:
        edits: list[str] = []
        if burst.backspaces:
            edits.append(f"{burst.backspaces} backspace")
        if burst.enters:
            edits.append(f"{burst.enters} enter")
        if burst.tabs:
            edits.append(f"{burst.tabs} tab")
        if burst.secure_events:
            edits.append(f"{burst.secure_events} secure")
        lines.append(
            "| "
            + " | ".join(
                [
                    markdown_escape(burst.start_ts),
                    markdown_escape(burst.end_ts),
                    markdown_escape(sync_label(burst.start_ts, recordings)),
                    markdown_escape(burst.app),
                    markdown_escape(burst.window_summary),
                    f"`{markdown_escape(display_text(burst.text))}`",
                    str(burst.raw_chars),
                    markdown_escape(", ".join(edits)),
                ]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Shortcuts And Special Keys",
            "",
            "| Time | App | Window | Key |",
            "|---|---|---|---|",
        ]
    )

    for row in shortcuts:
        lines.append(
            "| "
            + " | ".join(
                [
                    markdown_escape(row["ts"]),
                    markdown_escape(row["app"]),
                    markdown_escape(row["window"]),
                    f"`{markdown_escape(row['shortcut'])}`",
                ]
            )
            + " |"
        )

    click_counter: Counter[tuple[str, str]] = Counter((row.get("app") or "unknown", row.get("window") or "") for row in clicks)
    lines.extend(
        [
            "",
            "## Click Summary",
            "",
            "| Count | App | Window |",
            "|---:|---|---|",
        ]
    )
    for (app, window), count in click_counter.most_common(30):
        lines.append(f"| {count} | {markdown_escape(app)} | {markdown_escape(window)} |")

    lines.extend(
        [
            "",
            "## Scroll Summary",
            "",
            "| Count | App | Window |",
            "|---:|---|---|",
        ]
    )
    for (app, window), count in scroll_counter.most_common(30):
        lines.append(f"| {count} | {markdown_escape(app)} | {markdown_escape(window)} |")

    if tsv_path:
        lines.extend(["", f"TSV export: `{tsv_path}`"])

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_tsv(output: Path, bursts: list[TypingBurst]) -> None:
    write_tsv_with_recordings(output, bursts, [])


def write_tsv_with_recordings(output: Path, bursts: list[TypingBurst], recordings: list[dict[str, Any]]) -> None:
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(
            [
                "start",
                "end",
                "sync",
                "app",
                "window",
                "text",
                "raw_keys",
                "backspaces",
                "enters",
                "tabs",
                "secure_events",
            ]
        )
        for burst in bursts:
            writer.writerow(
                [
                    burst.start_ts,
                    burst.end_ts,
                    sync_label(burst.start_ts, recordings),
                    burst.app,
                    burst.window_summary,
                    burst.text,
                    burst.raw_chars,
                    burst.backspaces,
                    burst.enters,
                    burst.tabs,
                    burst.secure_events,
                ]
            )


def process_once(args: argparse.Namespace) -> None:
    source = Path(args.input).expanduser()
    if not source.exists():
        raise SystemExit(f"Input file does not exist: {source}")

    rows = read_jsonl(source)
    digest = build_digest(rows, args.max_gap)
    metadata_paths = expand_recording_metadata(args.recording_metadata, args.recording_metadata_glob)
    recordings = read_recording_metadata(metadata_paths)

    output = Path(args.output).expanduser() if args.output else source.with_name("inputs-readable.md")
    tsv_path = Path(args.tsv).expanduser() if args.tsv else source.with_name("typed-fragments.tsv")

    output.parent.mkdir(parents=True, exist_ok=True)
    tsv_path.parent.mkdir(parents=True, exist_ok=True)

    write_tsv_with_recordings(tsv_path, digest["bursts"], recordings)
    write_markdown(output, source, rows, digest, tsv_path, recordings)

    if not args.quiet:
        print(f"Wrote {output}")
        print(f"Wrote {tsv_path}")
        print(f"Typing bursts: {len(digest['bursts'])}")
        print(f"Shortcuts/special keys: {len(digest['shortcuts'])}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", "-i", required=True, help="Path to inputs.jsonl")
    parser.add_argument("--output", "-o", help="Markdown output path")
    parser.add_argument("--tsv", help="TSV output path")
    parser.add_argument("--max-gap", type=float, default=2.0, help="Seconds between typed keys before starting a new burst")
    parser.add_argument("--recording-metadata", action="append", default=[], help="Path to a .z2h.json recording sidecar")
    parser.add_argument("--recording-metadata-glob", action="append", default=[], help="Glob for .z2h.json recording sidecars")
    parser.add_argument("--watch", type=float, default=0, help="Re-process every N seconds")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if args.watch <= 0:
        process_once(args)
        return

    while True:
        process_once(args)
        time.sleep(args.watch)


if __name__ == "__main__":
    main()
