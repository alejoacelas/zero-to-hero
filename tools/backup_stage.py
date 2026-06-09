# /// script
# requires-python = ">=3.11"
# ///
"""Prepare a content-addressed backup staging directory for a z2h day folder."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_STAGE_ROOT = Path.home() / ".cache" / "zero-to-hero" / "backup-stage"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_from_epoch(value: float) -> str:
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_files(day_dir: Path) -> list[Path]:
    out: list[Path] = []
    for path in sorted(day_dir.rglob("*")):
        if not path.is_file():
            continue
        if ".z2h-backup-stage" in path.parts:
            continue
        out.append(path)
    return out


def link_or_copy(source: Path, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return "exists"
    try:
        os.link(source, target)
        return "hardlink"
    except OSError:
        shutil.copy2(source, target)
        return "copy"


def should_skip_recent_large_file(path: Path, size: int, now_epoch: float, settle_seconds: int, large_threshold: int) -> bool:
    if size < large_threshold:
        return False
    try:
        age = now_epoch - path.stat().st_mtime
    except OSError:
        return True
    return age < settle_seconds


def make_stage(
    day_dir: Path,
    stage_root: Path,
    settle_seconds: int,
    large_live_threshold: int,
) -> tuple[Path, dict[str, Any]]:
    day_dir = day_dir.expanduser().resolve()
    run_id = utc_now().strftime("%Y%m%dT%H%M%SZ")
    stage_dir = stage_root.expanduser().resolve() / day_dir.name
    object_root = stage_dir / "objects" / "sha256"
    manifest_dir = stage_dir / "manifests" / day_dir.name
    now_epoch = datetime.now().timestamp()

    files: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    total_bytes = 0
    link_modes: Counter[str] = Counter()

    for path in iter_files(day_dir):
        try:
            stat = path.stat()
        except OSError as exc:
            skipped.append({"path": str(path), "reason": f"stat_failed: {exc}"})
            continue
        relative_path = path.relative_to(day_dir).as_posix()
        if should_skip_recent_large_file(path, stat.st_size, now_epoch, settle_seconds, large_live_threshold):
            skipped.append(
                {
                    "path": relative_path,
                    "reason": "large_recently_modified",
                    "size_bytes": stat.st_size,
                    "mtime_utc": iso_from_epoch(stat.st_mtime),
                }
            )
            continue

        digest = sha256_file(path)
        object_path = object_root / digest[:2] / digest
        mode = link_or_copy(path, object_path)
        link_modes[mode] += 1
        total_bytes += stat.st_size
        files.append(
            {
                "path": relative_path,
                "size_bytes": stat.st_size,
                "mtime_utc": iso_from_epoch(stat.st_mtime),
                "sha256": digest,
                "object_path": object_path.relative_to(stage_dir).as_posix(),
            }
        )

    manifest = {
        "kind": "z2h_backup_manifest",
        "schema_version": 1,
        "generated_at_utc": utc_now().isoformat(timespec="seconds").replace("+00:00", "Z"),
        "host": socket.gethostname(),
        "day_dir": str(day_dir),
        "day": day_dir.name,
        "run_id": run_id,
        "settle_seconds": settle_seconds,
        "large_live_threshold_bytes": large_live_threshold,
        "summary": {
            "file_count": len(files),
            "skipped_count": len(skipped),
            "total_bytes": total_bytes,
            "link_modes": dict(sorted(link_modes.items())),
        },
        "files": files,
        "skipped": skipped,
    }
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / f"{run_id}.json"
    manifest["stage_manifest_path"] = manifest_path.relative_to(stage_dir).as_posix()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return stage_dir, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day-dir", required=True)
    parser.add_argument("--stage-root", default=str(DEFAULT_STAGE_ROOT))
    parser.add_argument("--settle-seconds", type=int, default=int(os.environ.get("Z2H_BACKUP_SETTLE_SECONDS", "30")))
    parser.add_argument(
        "--large-live-threshold-mib",
        type=int,
        default=int(os.environ.get("Z2H_BACKUP_LARGE_LIVE_THRESHOLD_MIB", "64")),
    )
    parser.add_argument("--json", action="store_true", help="Print JSON instead of only the stage path")
    args = parser.parse_args()

    stage_dir, manifest = make_stage(
        day_dir=Path(args.day_dir),
        stage_root=Path(args.stage_root),
        settle_seconds=args.settle_seconds,
        large_live_threshold=args.large_live_threshold_mib * 1024 * 1024,
    )
    if args.json:
        out = dict(manifest)
        out["stage_dir"] = str(stage_dir)
        print(json.dumps(out, ensure_ascii=True, sort_keys=True))
    else:
        print(stage_dir)


if __name__ == "__main__":
    main()
