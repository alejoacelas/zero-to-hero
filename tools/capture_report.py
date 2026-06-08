# /// script
# requires-python = ">=3.11"
# ///
"""Summarize recording-side capture health for a Zero to Hero day folder."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class StreamSummary:
    name: str
    count: int
    first_ms: int | None
    last_ms: int | None
    detail: str


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def iso_from_ms(value: int | None) -> str:
    if value is None:
        return ""
    seconds, millis = divmod(value, 1000)
    base = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{base}.{millis:03d}Z"


def parse_ts(row: dict[str, Any]) -> int | None:
    raw_ms = row.get("ts_unix_ms")
    if isinstance(raw_ms, int):
        return raw_ms
    if isinstance(raw_ms, float):
        return int(raw_ms)
    if isinstance(raw_ms, str) and raw_ms.isdigit():
        return int(raw_ms)
    raw_ts = row.get("ts")
    if isinstance(raw_ts, str):
        try:
            return int(datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).timestamp() * 1000)
        except ValueError:
            return None
    return None


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def summarize_jsonl(name: str, path: Path, detail: str = "") -> StreamSummary:
    rows = read_jsonl(path)
    timestamps = [ts for row in rows if (ts := parse_ts(row)) is not None]
    return StreamSummary(
        name=name,
        count=len(rows),
        first_ms=min(timestamps) if timestamps else None,
        last_ms=max(timestamps) if timestamps else None,
        detail=detail or str(path),
    )


def summarize_videos(day_dir: Path) -> StreamSummary:
    sidecars = sorted((day_dir / "raw").glob("*.z2h.json"))
    starts: list[int] = []
    ends: list[int] = []
    total_duration = 0.0
    for sidecar in sidecars:
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        start_ms = meta.get("started_at_unix_ms")
        end_ms = meta.get("ended_at_unix_ms")
        if isinstance(start_ms, int):
            starts.append(start_ms)
        if isinstance(end_ms, int):
            ends.append(end_ms)
        try:
            total_duration += float(meta.get("ffprobe", {}).get("format", {}).get("duration") or 0)
        except (TypeError, ValueError):
            pass
    detail = f"{len(sidecars)} sidecars; {total_duration:.1f}s total ffprobe duration"
    return StreamSummary("video sidecars", len(sidecars), min(starts) if starts else None, max(ends) if ends else None, detail)


def command_summary(day_dir: Path) -> StreamSummary:
    rows = read_jsonl(day_dir / "terminal" / "commands.jsonl")
    timestamps = [ts for row in rows if (ts := parse_ts(row)) is not None]
    starts = sum(1 for row in rows if row.get("event") == "start")
    ends = sum(1 for row in rows if row.get("event") == "end")
    detail = f"{starts} starts; {ends} ends"
    return StreamSummary("terminal commands", len(rows), min(timestamps) if timestamps else None, max(timestamps) if timestamps else None, detail)


def browser_summary(day_dir: Path) -> StreamSummary:
    rows = read_jsonl(day_dir / "browser" / "url-timeline.jsonl")
    timestamps = [ts for row in rows if (ts := parse_ts(row)) is not None]
    tabs = sum(1 for row in rows if row.get("kind") == "browser_tab")
    errors = sum(1 for row in rows if row.get("kind") == "browser_error")
    detail = f"{tabs} tab rows; {errors} errors"
    return StreamSummary("browser URL timeline", len(rows), min(timestamps) if timestamps else None, max(timestamps) if timestamps else None, detail)


def chrome_action_summary(day_dir: Path) -> StreamSummary:
    rows = read_jsonl(day_dir / "browser" / "actions.jsonl")
    timestamps = [ts for row in rows if (ts := parse_ts(row)) is not None]
    actions = [row for row in rows if row.get("kind") == "browser_action"]
    event_types = sorted({str(row.get("event_type")) for row in actions if row.get("event_type")})
    if event_types:
        detail = f"{len(actions)} action rows; events: {', '.join(event_types[:8])}"
    else:
        detail = "0 action rows"
    return StreamSummary(
        "Chrome website actions",
        len(rows),
        min(timestamps) if timestamps else None,
        max(timestamps) if timestamps else None,
        detail,
    )


def warnings(summaries: list[StreamSummary]) -> list[str]:
    out: list[str] = []
    by_name = {summary.name: summary for summary in summaries}
    for required in ["video sidecars", "activity log", "input log", "browser URL timeline"]:
        if by_name[required].count == 0:
            out.append(f"No rows for {required}.")
    videos = by_name["video sidecars"]
    for summary in summaries:
        if summary.name == "video sidecars" or summary.count == 0 or videos.first_ms is None or videos.last_ms is None:
            continue
        if summary.last_ms is not None and summary.last_ms < videos.first_ms:
            out.append(f"{summary.name} has no events during the video span.")
        if summary.first_ms is not None and summary.first_ms > videos.last_ms:
            out.append(f"{summary.name} starts after the video span.")
    return out


def write_markdown(path: Path, day_dir: Path, summaries: list[StreamSummary]) -> list[str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Capture Report",
        "",
        f"Generated: {iso_now()}",
        f"Day folder: `{day_dir}`",
        "",
        "| Stream | Rows/Files | First UTC | Last UTC | Detail |",
        "|---|---:|---|---|---|",
    ]
    for summary in summaries:
        lines.append(
            "| "
            + " | ".join(
                [
                    summary.name,
                    str(summary.count),
                    iso_from_ms(summary.first_ms),
                    iso_from_ms(summary.last_ms),
                    summary.detail.replace("|", "\\|"),
                ]
            )
            + " |"
        )
    found_warnings = warnings(summaries)
    lines.extend(["", "## Warnings", ""])
    if found_warnings:
        lines.extend(f"- {item}" for item in found_warnings)
    else:
        lines.append("- No obvious capture-stream gaps detected.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return found_warnings


def print_terminal_summary(path: Path, found_warnings: list[str]) -> None:
    print(f"Capture report: {path}")
    if not found_warnings:
        print("Capture report: no obvious stream gaps.")
        return
    for warning in found_warnings:
        print(f"WARN {warning}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    day_dir = Path(args.day_dir).expanduser()
    summaries = [
        summarize_videos(day_dir),
        summarize_jsonl("activity log", day_dir / "activity.jsonl"),
        summarize_jsonl("input log", day_dir / "inputs.jsonl"),
        browser_summary(day_dir),
        chrome_action_summary(day_dir),
        command_summary(day_dir),
        summarize_jsonl("markers", day_dir / "markers.jsonl"),
    ]
    output = Path(args.output).expanduser().resolve()
    found_warnings = write_markdown(output, day_dir, summaries)
    print_terminal_summary(output, found_warnings)


if __name__ == "__main__":
    main()
