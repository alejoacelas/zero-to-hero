# /// script
# requires-python = ">=3.11"
# ///
"""Create a daily archive manifest and optionally copy local agent transcripts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Any


HOME = Path.home()
DEFAULT_HASH_THRESHOLD = 64 * 1024 * 1024


@dataclass(frozen=True)
class AgentPattern:
    system: str
    root: Path
    patterns: tuple[str, ...]


AGENT_PATTERNS = (
    AgentPattern(
        "codex",
        HOME / ".codex",
        (
            "sessions/**/*.jsonl",
            "log/*.jsonl",
            "history.jsonl",
            "shell_snapshots/*",
        ),
    ),
    AgentPattern(
        "claude",
        HOME / ".claude",
        (
            "projects/**/*.jsonl",
            "history.jsonl",
            "sessions/*.json",
            "shell-snapshots/*",
            "paste-cache/*.txt",
            "debug/*.txt",
        ),
    ),
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_from_epoch(value: float) -> str:
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_day_start(day_dir: Path) -> float:
    name = day_dir.name
    if name.startswith("day-"):
        try:
            day = datetime.strptime(name.removeprefix("day-"), "%Y-%m-%d").date()
            return datetime.combine(day, time.min).astimezone().timestamp()
        except ValueError:
            pass
    return datetime.combine(datetime.now().date(), time.min).astimezone().timestamp()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify_day_file(relative_path: str) -> str:
    if relative_path.startswith("raw/") and relative_path.endswith(".mov"):
        return "video"
    if relative_path.startswith("raw/") and relative_path.endswith(".z2h.json"):
        return "video_metadata"
    if relative_path.startswith("raw/") and relative_path.endswith(".manifest.jsonl"):
        return "segment_manifest"
    if relative_path == "inputs.jsonl":
        return "input_log"
    if relative_path == "activity.jsonl":
        return "activity_log"
    if relative_path == "markers.jsonl":
        return "marker_log"
    if relative_path.startswith("browser/"):
        return "browser"
    if relative_path.startswith("terminal/") and relative_path.endswith(".cast"):
        return "terminal_cast"
    if relative_path.startswith("terminal/"):
        return "terminal"
    if relative_path.startswith("agents/"):
        return "agent_transcript_copy"
    if relative_path.startswith("reports/"):
        return "report"
    if relative_path.startswith("transcript/"):
        return "transcript"
    if relative_path.startswith("exports/"):
        return "export"
    return "other"


def file_record(path: Path, root: Path, hash_threshold: int, hash_all: bool) -> dict[str, Any]:
    stat = path.stat()
    relative_path = path.relative_to(root).as_posix()
    record: dict[str, Any] = {
        "path": relative_path,
        "kind": classify_day_file(relative_path),
        "size_bytes": stat.st_size,
        "mtime_utc": iso_from_epoch(stat.st_mtime),
        "mode": oct(stat.st_mode & 0o777),
    }
    if hash_all or stat.st_size <= hash_threshold:
        record["sha256"] = sha256_file(path)
    else:
        record["sha256"] = None
        record["hash_skipped"] = f"larger_than_{hash_threshold}_bytes"
    return record


def iter_day_files(day_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(day_dir.rglob("*")):
        if not path.is_file():
            continue
        if ".z2h-backup-stage" in path.parts:
            continue
        files.append(path)
    return files


def iter_agent_candidates(since_epoch: float | None, include_all: bool) -> list[tuple[str, Path, Path]]:
    out: list[tuple[str, Path, Path]] = []
    seen: set[Path] = set()
    for source in AGENT_PATTERNS:
        if not source.root.exists():
            continue
        for pattern in source.patterns:
            for path in sorted(source.root.glob(pattern)):
                if not path.is_file():
                    continue
                try:
                    resolved = path.resolve()
                    stat = path.stat()
                except OSError:
                    continue
                if resolved in seen:
                    continue
                if not include_all and since_epoch is not None and stat.st_mtime < since_epoch:
                    continue
                seen.add(resolved)
                out.append((source.system, source.root, path))
    return out


def copy_agent_file(system: str, root: Path, path: Path, day_dir: Path) -> Path:
    rel = path.relative_to(root)
    target = day_dir / "agents" / system / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)
    return target


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n")


def agent_records(day_dir: Path, mode: str, include_all: bool, since_epoch: float | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for system, root, path in iter_agent_candidates(since_epoch, include_all):
        try:
            stat = path.stat()
        except OSError:
            continue
        row: dict[str, Any] = {
            "kind": "agent_source",
            "system": system,
            "source_path": str(path),
            "source_root": str(root),
            "relative_path": path.relative_to(root).as_posix(),
            "size_bytes": stat.st_size,
            "mtime_utc": iso_from_epoch(stat.st_mtime),
            "archived": False,
        }
        if mode == "copy":
            try:
                copied = copy_agent_file(system, root, path, day_dir)
                row["archived"] = True
                row["archived_path"] = copied.relative_to(day_dir).as_posix()
            except OSError as exc:
                row["archive_error"] = str(exc)
        rows.append(row)
    if rows:
        write_jsonl(day_dir / "agents" / "agent-sources.jsonl", rows)
    return rows


def build_manifest(
    day_dir: Path,
    repo_dir: Path | None,
    agent_mode: str,
    agent_scope: str,
    hash_threshold: int,
    hash_all: bool,
) -> dict[str, Any]:
    day_dir = day_dir.expanduser().resolve()
    since_epoch = parse_day_start(day_dir)
    include_all = agent_scope == "all"
    agent_rows: list[dict[str, Any]] = []
    if agent_mode != "off":
        agent_rows = agent_records(day_dir, agent_mode, include_all, since_epoch)

    files = [file_record(path, day_dir, hash_threshold, hash_all) for path in iter_day_files(day_dir)]
    counts = Counter(record["kind"] for record in files)
    total_bytes = sum(int(record["size_bytes"]) for record in files)
    manifest = {
        "kind": "z2h_archive_manifest",
        "schema_version": 1,
        "generated_at_utc": utc_now().isoformat(timespec="seconds").replace("+00:00", "Z"),
        "host": socket.gethostname(),
        "day_dir": str(day_dir),
        "repo_dir": str(repo_dir.expanduser().resolve()) if repo_dir else None,
        "agent_mode": agent_mode,
        "agent_scope": agent_scope,
        "agent_since_utc": iso_from_epoch(since_epoch),
        "hash_policy": {
            "hash_all": hash_all,
            "hash_threshold_bytes": hash_threshold,
        },
        "summary": {
            "file_count": len(files),
            "total_bytes": total_bytes,
            "counts_by_kind": dict(sorted(counts.items())),
            "agent_source_count": len(agent_rows),
            "agent_archived_count": sum(1 for row in agent_rows if row.get("archived")),
        },
        "files": files,
        "agent_sources": agent_rows,
    }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day-dir", required=True)
    parser.add_argument("--repo-dir")
    parser.add_argument("--output", help="Default: DAY_DIR/reports/archive-manifest.json")
    parser.add_argument("--agent-mode", choices=["off", "metadata", "copy"], default=os.environ.get("Z2H_AGENT_ARCHIVE_MODE", "copy"))
    parser.add_argument("--agent-scope", choices=["today", "all"], default=os.environ.get("Z2H_AGENT_ARCHIVE_SCOPE", "today"))
    parser.add_argument("--hash-threshold-mib", type=int, default=int(os.environ.get("Z2H_MANIFEST_HASH_THRESHOLD_MIB", "64")))
    parser.add_argument("--hash-all", action="store_true", default=os.environ.get("Z2H_MANIFEST_HASH_ALL", "0") == "1")
    args = parser.parse_args()

    day_dir = Path(args.day_dir).expanduser()
    repo_dir = Path(args.repo_dir).expanduser() if args.repo_dir else None
    output = Path(args.output).expanduser() if args.output else day_dir / "reports" / "archive-manifest.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    manifest = build_manifest(
        day_dir=day_dir,
        repo_dir=repo_dir,
        agent_mode=args.agent_mode,
        agent_scope=args.agent_scope,
        hash_threshold=args.hash_threshold_mib * 1024 * 1024,
        hash_all=args.hash_all,
    )
    output.write_text(json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Archive manifest: {output}")
    print(
        "Files: {file_count}; bytes: {total_bytes}; agent sources: {agent_source_count}; archived: {agent_archived_count}".format(
            **manifest["summary"]
        )
    )


if __name__ == "__main__":
    main()
