# /// script
# requires-python = ">=3.11"
# ///
"""Doctor checks for the Zero to Hero capture stack."""

from __future__ import annotations

import argparse
import ctypes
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


def is_macos() -> bool:
    return sys.platform == "darwin"


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def status_icon(status: str) -> str:
    return {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "info": "INFO"}.get(status, status.upper())


def responsible_app_label() -> str:
    term_program = os.environ.get("TERM_PROGRAM") or ""
    bundle_id = os.environ.get("__CFBundleIdentifier") or ""
    if term_program and bundle_id:
        return f"{term_program} ({bundle_id})"
    if term_program:
        return term_program
    if bundle_id:
        return bundle_id
    return "the terminal app running z2h"


def responsible_app_check() -> Check:
    detail = (
        f"macOS permissions for z2h are usually granted to {responsible_app_label()}; "
        "Hammerspoon needs its own Accessibility/Input Monitoring grants"
    )
    return Check("responsible app for permissions", "info", detail)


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


def hammerspoon_input_monitoring() -> Check:
    if not shutil.which("hs"):
        return Check("Hammerspoon Input Monitoring", "fail", "hs CLI not found", True)
    script = (
        "local tap = hs.eventtap.new({hs.eventtap.event.types.keyDown}, function() return false end); "
        "tap:start(); local ok = tap:isEnabled(); tap:stop(); return tostring(ok)"
    )
    code, out, err = run(["hs", "-c", script])
    if code == 0 and out == "true":
        return Check("Hammerspoon Input Monitoring", "pass", "event tap can start")
    return Check(
        "Hammerspoon Input Monitoring",
        "fail",
        err or out or "event tap could not start; grant Hammerspoon Input Monitoring",
        True,
    )


def hammerspoon_secure_input() -> Check:
    if not shutil.which("hs"):
        return Check("Secure Input", "warn", "hs CLI not found")
    code, out, err = run(["hs", "-c", "return tostring(hs.eventtap.isSecureInputEnabled())"])
    if code == 0 and out == "false":
        return Check("Secure Input", "pass", "not active")
    if code == 0 and out == "true":
        return Check("Secure Input", "warn", "active; key characters may be hidden until disabled")
    return Check("Secure Input", "warn", err or out or "unknown")


def framework_bool(framework: str, symbol: str) -> bool | None:
    try:
        lib = ctypes.cdll.LoadLibrary(f"/System/Library/Frameworks/{framework}.framework/{framework}")
        func = getattr(lib, symbol)
        func.restype = ctypes.c_bool
        return bool(func())
    except (AttributeError, OSError):
        return None


def screen_recording_preflight() -> bool | None:
    if not is_macos():
        return None
    return framework_bool("CoreGraphics", "CGPreflightScreenCaptureAccess")


def screen_recording_capture_probe(day_dir: Path) -> tuple[bool, str]:
    probe_dir = day_dir / "reports"
    probe_dir.mkdir(parents=True, exist_ok=True)
    probe = probe_dir / "z2h-screen-probe.tmp.png"
    try:
        if probe.exists():
            probe.unlink()
        code, out, err = run(
            ["/usr/sbin/screencapture", "-x", "-R0,0,1,1", str(probe)],
            timeout=8,
        )
        if code == 0 and probe.exists() and probe.stat().st_size > 0:
            return True, "1x1 screencapture probe succeeded"
        detail = err or out or f"screencapture exited {code}"
        return False, detail
    finally:
        try:
            probe.unlink()
        except FileNotFoundError:
            pass


def screen_recording_check(day_dir: Path) -> Check:
    if not is_macos():
        return Check("Screen Recording permission", "info", "not checked on this platform")
    preflight = screen_recording_preflight()
    probe_ok, probe_detail = screen_recording_capture_probe(day_dir)
    if preflight is True and probe_ok:
        return Check("Screen Recording permission", "pass", f"preflight granted; {probe_detail}", True)
    if probe_ok:
        return Check(
            "Screen Recording permission",
            "pass",
            f"real capture works; preflight={preflight} (macOS TCC preflight can be stale)",
            True,
        )
    return Check(
        "Screen Recording permission",
        "fail",
        f"{probe_detail}; grant {responsible_app_label()} in Screen & System Audio Recording",
        True,
    )


def current_process_accessibility() -> Check:
    if not is_macos():
        return Check("current process Accessibility", "info", "not checked on this platform")
    trusted = framework_bool("ApplicationServices", "AXIsProcessTrusted")
    if trusted is True:
        return Check("current process Accessibility", "pass", f"{responsible_app_label()} appears trusted")
    if trusted is False:
        return Check(
            "current process Accessibility",
            "warn",
            f"grant {responsible_app_label()} in Accessibility if browser automation or System Events fail",
        )
    return Check("current process Accessibility", "warn", "could not query AXIsProcessTrusted")


MIC_STATUS_LABELS = {
    "0": "not determined",
    "1": "restricted",
    "2": "denied",
    "3": "authorized",
}


def microphone_permission_check() -> Check:
    if not is_macos():
        return Check("Microphone permission", "info", "not checked on this platform")
    if not shutil.which("swift"):
        return Check("Microphone permission", "warn", "swift not found; cannot query AVFoundation status")
    code, out, err = run(
        [
            "swift",
            "-e",
            "import AVFoundation; print(AVCaptureDevice.authorizationStatus(for: .audio).rawValue)",
        ],
        timeout=60,
    )
    if code != 0:
        return Check("Microphone permission", "warn", err or out or "AVFoundation status query failed")
    status = out.strip()
    label = MIC_STATUS_LABELS.get(status, f"unknown ({status})")
    if status == "3":
        return Check("Microphone permission", "pass", f"AVFoundation status: {label}", True)
    if status == "0":
        return Check(
            "Microphone permission",
            "warn",
            f"AVFoundation status: {label}; grant {responsible_app_label()} when the smoke recording prompts",
            True,
        )
    return Check(
        "Microphone permission",
        "fail",
        f"AVFoundation status: {label}; grant {responsible_app_label()} in Microphone",
        True,
    )


def smoke_recording_check(day_dir: Path) -> Check:
    if not is_macos():
        return Check("screencapture audio/video smoke", "info", "not checked on this platform")
    probe_dir = day_dir / "reports"
    probe_dir.mkdir(parents=True, exist_ok=True)
    probe = probe_dir / "z2h-recording-smoke.tmp.mov"
    try:
        if probe.exists():
            probe.unlink()
        code, out, err = run(
            ["/usr/sbin/screencapture", "-V1", "-g", "-k", "-x", str(probe)],
            timeout=15,
        )
        if code != 0 or not probe.exists() or probe.stat().st_size == 0:
            detail = err or out or f"screencapture exited {code}"
            return Check("screencapture audio/video smoke", "fail", detail, True)

        if shutil.which("ffprobe"):
            probe_code, probe_out, probe_err = run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "a",
                    "-show_entries",
                    "stream=index",
                    "-of",
                    "csv=p=0",
                    str(probe),
                ],
                timeout=10,
            )
            if probe_code == 0 and probe_out.strip():
                return Check("screencapture audio/video smoke", "pass", "1s temp recording has an audio stream", True)
            return Check(
                "screencapture audio/video smoke",
                "warn",
                probe_err or "1s temp recording succeeded but ffprobe found no audio stream",
                True,
            )

        return Check("screencapture audio/video smoke", "pass", "1s temp recording succeeded", True)
    finally:
        try:
            probe.unlink()
        except FileNotFoundError:
            pass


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


def chrome_action_probe(repo_dir: Path, day_dir: Path) -> Check:
    out = day_dir / "browser" / "actions.jsonl"
    code, stdout, stderr = run(
        [sys.executable, str(repo_dir / "tools" / "chrome_actions.py"), "--output", str(out), "--once"],
        timeout=20,
    )
    detail = stderr or stdout
    if code == 0:
        return Check("Chrome website action capture", "pass", stdout or f"wrote {out}")
    if code == 3:
        return Check("Chrome website action capture", "warn", detail or "open Google Chrome to a normal website tab")
    if code == 4:
        return Check(
            "Chrome website action capture",
            "warn",
            detail
            or "Chrome blocked JavaScript from Apple Events; enable View > Developer > Allow JavaScript from Apple Events",
        )
    return Check("Chrome website action capture", "warn", detail or "Chrome action probe failed")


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


def collect_checks(repo_dir: Path, day_dir: Path, smoke_recording: bool = True) -> list[Check]:
    checks: list[Check] = [
        responsible_app_check(),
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
        ("swift", False),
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
            screen_recording_check(day_dir),
            microphone_permission_check(),
            current_process_accessibility(),
            hammerspoon_init_check(repo_dir),
            shell_hook_check(repo_dir),
            hammerspoon_accessibility(),
            hammerspoon_input_monitoring(),
            hammerspoon_secure_input(),
            freshness_check(day_dir / "activity.jsonl", "activity logger freshness", 30),
            freshness_check(day_dir / "inputs.jsonl", "input logger freshness", 300),
            browser_probe(repo_dir, day_dir),
            chrome_action_probe(repo_dir, day_dir),
        ]
    )
    if smoke_recording:
        checks.append(smoke_recording_check(day_dir))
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


def plural(count: int, singular: str) -> str:
    if count == 1:
        return f"1 {singular}"
    return f"{count} {singular}s"


def terminal_detail(check: Check) -> str:
    detail = check.detail
    if "not found on PATH" in detail:
        return "Not available in this terminal. Run ./bin/z2h bootstrap, then open a new terminal."
    if "no timestamped rows found at" in detail:
        return "No recent log rows yet. Start the helper or run a short session, then check again."
    if "stale; last row" in detail:
        return detail.replace("stale; ", "Last activity is old: ")
    if check.name == "Chrome website action capture" and "Allow JavaScript from Apple Events" in detail:
        return "In Chrome, turn on View > Developer > Allow JavaScript from Apple Events."
    if check.name == "browser URL capture" and "No supported browser tabs" in detail:
        return "Open Google Chrome to a normal tab before a smoke test."
    if "AVFoundation status:" in detail:
        return detail.replace("AVFoundation status: ", "Microphone access is ")
    if "AXIsProcessTrusted" in detail:
        return "macOS did not confirm Accessibility access for this terminal."
    return detail


def print_issue_summary(checks: Iterable[Check], report_path: Path) -> None:
    checks = list(checks)
    failures = [check for check in checks if check.status == "fail"]
    warnings = [check for check in checks if check.status == "warn"]
    issues = failures + warnings

    if not issues:
        print("Z2H doctor: no warnings or failures.")
        print(f"Full details: {report_path}")
        return

    print(f"Z2H doctor: {plural(len(failures), 'failure')}, {plural(len(warnings), 'warning')} to review.")
    print(f"Full details: {report_path}")
    print("")
    for check in issues:
        required = " (required)" if check.critical and check.status == "fail" else ""
        print(f"{status_icon(check.status)} {check.name}{required}: {terminal_detail(check)}")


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
    parser.add_argument("--verbose", action="store_true", help="print every check, including passing checks")
    smoke_group = parser.add_mutually_exclusive_group()
    smoke_group.add_argument("--smoke-recording", action="store_true", help=argparse.SUPPRESS)
    smoke_group.add_argument(
        "--skip-smoke-recording",
        action="store_true",
        help="skip the default 1-second temp recording used to verify screencapture video/audio",
    )
    args = parser.parse_args()

    repo_dir = Path(args.repo_dir).expanduser().resolve()
    day_dir = Path(args.day_dir).expanduser()
    report_path = Path(args.report).expanduser().resolve()
    checks = collect_checks(repo_dir, day_dir, not args.skip_smoke_recording)
    write_report(report_path, checks)
    if args.verbose:
        print_report(checks)
        print(f"Full details: {report_path}")
    else:
        print_issue_summary(checks, report_path)

    if args.open_permissions:
        open_permissions()

    failed_critical = [check for check in checks if check.critical and check.status == "fail"]
    if failed_critical and args.fail_critical:
        print("A required check failed, so the capture session did not start.", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
