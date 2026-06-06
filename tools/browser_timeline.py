# /// script
# requires-python = ">=3.11"
# ///
"""Record a timestamped browser URL timeline for Zero to Hero sessions."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DELIMITER = "\x1f"


@dataclass(frozen=True)
class BrowserSpec:
    name: str
    kind: str


BROWSERS = [
    BrowserSpec("Google Chrome", "chromium"),
    BrowserSpec("Chromium", "chromium"),
    BrowserSpec("Brave Browser", "chromium"),
    BrowserSpec("Microsoft Edge", "chromium"),
    BrowserSpec("Arc", "chromium"),
    BrowserSpec("Safari", "safari"),
]


def now_ms() -> int:
    return int(time.time() * 1000)


def iso_from_ms(value: int) -> str:
    seconds, millis = divmod(value, 1000)
    base = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{base}.{millis:03d}Z"


def run_osascript(script: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["osascript", "-e", script],
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def app_is_running(name: str) -> bool:
    code, out, _ = run_osascript(f'application "{name}" is running')
    return code == 0 and out.strip().lower() == "true"


def chromium_script(name: str) -> str:
    return f'''
set d to ASCII character 31
set out to ""
tell application "{name}"
  set windowNumber to 0
  repeat with w in windows
    set windowNumber to windowNumber + 1
    set activeIndex to active tab index of w
    set tabNumber to 0
    repeat with t in tabs of w
      set tabNumber to tabNumber + 1
      set activeFlag to (tabNumber is activeIndex)
      set tabUrl to URL of t
      set tabTitle to title of t
      set out to out & "{name}" & d & (windowNumber as string) & d & (tabNumber as string) & d & (activeFlag as string) & d & tabUrl & d & tabTitle & linefeed
    end repeat
  end repeat
end tell
return out
'''


def safari_script(name: str) -> str:
    return f'''
set d to ASCII character 31
set out to ""
tell application "{name}"
  set windowNumber to 0
  repeat with w in windows
    set windowNumber to windowNumber + 1
    set tabNumber to 0
    repeat with t in tabs of w
      set tabNumber to tabNumber + 1
      set activeFlag to (current tab of w is t)
      set tabUrl to URL of t
      set tabTitle to name of t
      set out to out & "{name}" & d & (windowNumber as string) & d & (tabNumber as string) & d & (activeFlag as string) & d & tabUrl & d & tabTitle & linefeed
    end repeat
  end repeat
end tell
return out
'''


def parse_bool(value: str) -> bool:
    return value.strip().lower() == "true"


def clean(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").strip()


def fetch_browser(spec: BrowserSpec) -> tuple[list[dict[str, Any]], str | None]:
    if not app_is_running(spec.name):
        return [], None

    script = chromium_script(spec.name) if spec.kind == "chromium" else safari_script(spec.name)
    code, out, err = run_osascript(script)
    if code != 0:
        return [], err or f"osascript failed with exit code {code}"

    rows: list[dict[str, Any]] = []
    for line in out.splitlines():
        parts = line.split(DELIMITER)
        if len(parts) < 6:
            continue
        browser, window_index, tab_index, active, url, title = parts[:6]
        rows.append(
            {
                "browser": clean(browser),
                "window_index": int(window_index),
                "tab_index": int(tab_index),
                "active": parse_bool(active),
                "url": clean(url),
                "title": clean(title),
            }
        )
    return rows, None


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n")


def snapshot() -> list[dict[str, Any]]:
    timestamp_ms = now_ms()
    timestamp = iso_from_ms(timestamp_ms)
    rows: list[dict[str, Any]] = []
    for spec in BROWSERS:
        tabs, error = fetch_browser(spec)
        if error:
            rows.append(
                {
                    "kind": "browser_error",
                    "ts": timestamp,
                    "ts_unix_ms": timestamp_ms,
                    "browser": spec.name,
                    "error": error,
                }
            )
            continue
        for tab in tabs:
            tab.update(
                {
                    "kind": "browser_tab",
                    "ts": timestamp,
                    "ts_unix_ms": timestamp_ms,
                }
            )
            rows.append(tab)
    if not rows:
        rows.append(
            {
                "kind": "browser_heartbeat",
                "ts": timestamp,
                "ts_unix_ms": timestamp_ms,
                "message": "no supported browser tabs visible",
            }
        )
    return rows


def row_key(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        row.get("kind"),
        row.get("browser"),
        row.get("window_index"),
        row.get("tab_index"),
        row.get("active"),
        row.get("url"),
        row.get("title"),
        row.get("error"),
    )


def run_watch(output: Path, interval: float, heartbeat_seconds: float) -> None:
    last_keys: set[tuple[Any, ...]] = set()
    last_heartbeat = 0.0
    while True:
        rows = snapshot()
        keys = {row_key(row) for row in rows}
        due_heartbeat = time.time() - last_heartbeat >= heartbeat_seconds
        if keys != last_keys or due_heartbeat:
            write_jsonl(output, rows)
            last_keys = keys
            last_heartbeat = time.time()
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", "-o", required=True, help="Path to browser URL JSONL output")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds")
    parser.add_argument("--heartbeat-seconds", type=float, default=60.0, help="Write unchanged state at least this often")
    parser.add_argument("--once", action="store_true", help="Write one snapshot and exit")
    parser.add_argument("--watch", action="store_true", help="Poll until interrupted")
    args = parser.parse_args()

    if not shutil.which("osascript"):
        raise SystemExit("osascript is required on macOS")

    output = Path(args.output).expanduser()
    if args.once or not args.watch:
        rows = snapshot()
        write_jsonl(output, rows)
        print(f"Wrote {len(rows)} browser rows to {output}")
        errors = [row for row in rows if row.get("kind") == "browser_error"]
        tabs = [row for row in rows if row.get("kind") == "browser_tab"]
        if errors:
            for row in errors:
                print(f"{row['browser']}: {row['error']}", file=sys.stderr)
            if not tabs:
                raise SystemExit(2)
        if not tabs:
            print("No supported browser tabs were visible.", file=sys.stderr)
            raise SystemExit(3)
        return

    try:
        run_watch(output, args.interval, args.heartbeat_seconds)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
