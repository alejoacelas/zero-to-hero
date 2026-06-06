# /// script
# requires-python = ">=3.11"
# ///
"""Doctor checks for the Zero to Hero capture stack."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


PERMISSION_PANES = [
    "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture",
    "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
    "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent",
    "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
    "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation",
]


@dataclass
class Check:
    name: str
    status: str
    detail: str
    critical: bool = False


def run(cmd: list[str], timeout: float = 10) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout, check=False)
    except FileNotFoundError as exc:
        return 127, "", str(exc)
    except subprocess.TimeoutExpired as exc:
        return 124, exc.stdout or "", exc.stderr or "command timed out"
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def status_icon(status: str) -> str:
    return {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "info": "INFO"}.get(status, status.upper())


def command_check(name: str, critical: bool = False) -> Check:
    path = shutil.which(name)
    if path:
        return Check(f"command: {name}", "pass", path, critical)
    return Check(f"command: {name}", "fail" if critical else "warn", "not found on PATH", critical)


def app_bundle_id(name: str) -> str | None:
    code, out, _ = run(["osascript", "-e", f'id of app "{name}"'])
    if code == 0 and out:
        return out
    return None


def app_check(name: str, critical: bool = False) -> Check:
    bundle_id = app_bundle_id(name)
    if bundle_id:
        return Check(f"app: {name}", "pass", bundle_id, critical)
    return Check(f"app: {name}", "fail" if critical else "warn", "not installed", critical)


def file_contains(path: Path, needle: str) -> bool:
    try:
        return needle in path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    except UnicodeDecodeError:
        return False


def latest_jsonl_ts(path: Path) -> float | None:
    if not path.exists():
        return None
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(size - 8192, 0))
            lines = handle.read().decode("utf-8", errors="ignore").splitlines()
    except OSError:
        return None

    for line in reversed(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        raw_ms = row.get("ts_unix_ms")
        if isinstance(raw_ms, (int, float)):
            return float(raw_ms) / 1000
        raw_ts = row.get("ts")
        if isinstance(raw_ts, str):
            try:
                return datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).timestamp()
            except ValueError:
                continue
    return None


def freshness_check(path: Path, label: str, warn_after_seconds: int, critical: bool = False) -> Check:
    ts = latest_jsonl_ts(path)
    if ts is None:
        return Check(label, "fail" if critical else "warn", f"no timestamped rows found at {path}", critical)
    age = time.time() - ts
    if age <= warn_after_seconds:
        return Check(label, "pass", f"fresh; last row {age:.0f}s ago")
    return Check(label, "warn", f"stale; last row {age:.0f}s ago at {path}", critical)


def disk_check(path: Path) -> Check:
    usage = shutil.disk_usage(path)
    free_gb = usage.free / (1024**3)
    if free_gb < 10:
        return Check("disk space", "fail", f"{free_gb:.1f} GiB free at {path}", True)
    if free_gb < 100:
        return Check("disk space", "warn", f"{free_gb:.1f} GiB free at {path}; all-day capture wants 100+ GiB")
    return Check("disk space", "pass", f"{free_gb:.1f} GiB free at {path}")


def hammerspoon_accessibility() -> Check:
    if not shutil.which("hs"):
        return Check("Hammerspoon Accessibility", "fail", "hs CLI not found", True)
    code, out, err = run(["hs", "-c", "return tostring(hs.accessibilityState())"])
    if code == 0 and out == "true":
        return Check("Hammerspoon Accessibility", "pass", "Accessibility permission granted")
    return Check("Hammerspoon Accessibility", "fail", err or out or "not granted", True)


def hammerspoon_secure_input() -> Check:
    if not shutil.which("hs"):
        return Check("Secure Input", "warn", "hs CLI not found")
    code, out, err = run(["hs", "-c", "return tostring(hs.eventtap.isSecureInputEnabled())"])
    if code == 0 and out == "false":
        return Check("Secure Input", "pass", "not active")
    if code == 0 and out == "true":
        return Check("Secure Input", "warn", "active; key characters may be hidden until disabled")
    return Check("Secure Input", "warn", err or out or "unknown")


def browser_probe(repo_dir: Path, day_dir: Path) -> Check:
    out = day_dir / "browser" / "url-timeline.jsonl"
    code, stdout, stderr = run(
        [sys.executable, str(repo_dir / "tools" / "browser_timeline.py"), "--output", str(out), "--once"],
        timeout=20,
    )
    if code == 0:
        return Check("browser URL capture", "pass", stdout or f"wrote {out}")
    if code == 2:
        return Check("browser URL capture", "warn", stderr or stdout or "browser automation needs permission")
    if code == 3:
        return Check("browser URL capture", "warn", stderr or stdout or "open a supported browser tab before smoke testing")
    return Check("browser URL capture", "warn", stderr or stdout or "browser probe failed")


def shell_hook_check(repo_dir: Path) -> Check:
    zshrc = Path.home() / ".zshrc"
    hook = str(repo_dir / "tools" / "zsh" / "z2h-hooks.zsh")
    if file_contains(zshrc, hook):
        return Check("zsh command hooks", "pass", f"{zshrc} sources {hook}")
    return Check("zsh command hooks", "warn", f"not installed; run ./bin/z2h install-shell-hooks")


def hammerspoon_init_check(repo_dir: Path) -> Check:
    init = Path.home() / ".hammerspoon" / "init.lua"
    script = str(repo_dir / "tools" / "hammerspoon" / "zero-to-hero.lua")
    if file_contains(init, script):
        return Check("Hammerspoon init", "pass", f"{init} loads {script}")
    return Check("Hammerspoon init", "fail", "not installed; run ./bin/z2h install-hammerspoon", True)


def writable_check(path: Path) -> Check:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".z2h-write-test"
        probe.write_text("ok\n", encoding="utf-8")
        probe.unlink()
        return Check("day folder writable", "pass", str(path))
    except OSError as exc:
        return Check("day folder writable", "fail", f"{path}: {exc}", True)


def collect_checks(repo_dir: Path, day_dir: Path) -> list[Check]:
    checks: list[Check] = [
        writable_check(day_dir),
        disk_check(day_dir),
    ]

    for command, critical in [
        ("uv", True),
        ("jq", True),
        ("ffmpeg", False),
        ("ffprobe", True),
        ("asciinema", False),
        ("osascript", True),
        ("screencapture", True),
        ("hs", True),
        ("brew", False),
    ]:
        checks.append(command_check(command, critical))

    for app, critical in [
        ("Hammerspoon", True),
        ("KeyCastr", False),
        ("Google Chrome", False),
        ("OBS", False),
    ]:
        checks.append(app_check(app, critical))

    checks.extend(
        [
            hammerspoon_init_check(repo_dir),
            shell_hook_check(repo_dir),
            hammerspoon_accessibility(),
            hammerspoon_secure_input(),
            freshness_check(day_dir / "activity.jsonl", "activity logger freshness", 30),
            freshness_check(day_dir / "inputs.jsonl", "input logger freshness", 300),
            browser_probe(repo_dir, day_dir),
        ]
    )
    return checks


def write_report(path: Path, checks: Iterable[Check]) -> None:
    checks = list(checks)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Zero To Hero Doctor",
        "",
        f"Generated: {iso_now()}",
        "",
        "| Status | Check | Detail |",
        "|---|---|---|",
    ]
    for check in checks:
        detail = check.detail.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {status_icon(check.status)} | {check.name} | {detail} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def print_report(checks: Iterable[Check]) -> None:
    for check in checks:
        print(f"{status_icon(check.status):4} {check.name}: {check.detail}")


def open_permissions() -> None:
    for pane in PERMISSION_PANES:
        subprocess.run(["open", pane], check=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-dir", required=True)
    parser.add_argument("--day-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--fail-critical", action="store_true")
    parser.add_argument("--open-permissions", action="store_true")
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir).expanduser().resolve()
    day_dir = Path(args.day_dir).expanduser()
    checks = collect_checks(repo_dir, day_dir)
    write_report(Path(args.report).expanduser(), checks)
    print_report(checks)
    print(f"Report written to: {Path(args.report).expanduser()}")

    if args.open_permissions:
        open_permissions()

    failed_critical = [check for check in checks if check.critical and check.status == "fail"]
    if failed_critical and args.fail_critical:
        print("Critical capture checks failed:", file=sys.stderr)
        for check in failed_critical:
            print(f"- {check.name}: {check.detail}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
