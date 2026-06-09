#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Local capture forensics viewer for Zero to Hero, DayTracker, and Screenpipe.

This serves a local-only browser UI. It does not upload data or call external
models; chunk "interpretations" are deterministic summaries of local records.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import re
import sqlite3
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


HOME = Path.home()
Z2H_BASE = HOME / "Movies" / "zero-to-hero"
DAYTRACKER_BASE = HOME / "Documents" / "day-tracker" / "data"
SCREENPIPE_BASE = HOME / ".screenpipe"
MAX_RAW_BYTES = 2_000_000
JSONL_CHUNK_LINES = 250
TEXT_CHUNK_LINES = 300
SQL_CHUNK_ROWS = 50
SQL_MAX_CHUNKS_PER_TABLE = 200
MEDIA_GROUP_SIZE = 60

SQLITE_TABLES = [
    "frames",
    "audio_chunks",
    "video_chunks",
    "ui_events",
    "ocr_text",
    "audio_transcriptions",
    "meetings",
    "meeting_transcript_segments",
    "pipe_executions",
]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def rel(path: Path) -> str:
    try:
        return str(path.expanduser().resolve())
    except OSError:
        return str(path.expanduser())


def stat_info(path: Path) -> dict[str, Any]:
    try:
        st = path.stat()
    except OSError:
        return {"exists": False}
    return {
        "exists": True,
        "size": st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec="seconds"),
    }


def fmt_bytes(n: int | None) -> str:
    if n is None:
        return "unknown"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(n)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{n} B"


def safe_decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def json_loads_maybe(line: str) -> dict[str, Any] | None:
    try:
        value = json.loads(line)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else {"value": value}


def short(value: Any, limit: int = 120) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        return text[: limit - 1] + "..."
    return text


def first_present(record: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        value = record.get(key)
        if value not in (None, ""):
            return value
    return None


def top(counter: Counter[str], n: int = 5) -> list[dict[str, Any]]:
    return [{"value": key, "count": count} for key, count in counter.most_common(n)]


def host_from_url(url: Any) -> str | None:
    if not isinstance(url, str) or not url:
        return None
    parsed = urllib.parse.urlparse(url)
    if parsed.netloc:
        return parsed.netloc
    return None


def normalize_path_from_screenpipe(path_value: Any) -> Path | None:
    if not isinstance(path_value, str) or not path_value:
        return None
    p = Path(path_value).expanduser()
    if p.is_absolute():
        return p
    return SCREENPIPE_BASE / p


@dataclass
class Source:
    id: str
    system: str
    stream: str
    path: Path
    kind: str
    title: str
    size: int = 0
    mtime: str = ""
    lines: int | None = None
    chunks: int = 0

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "system": self.system,
            "stream": self.stream,
            "path": rel(self.path),
            "kind": self.kind,
            "title": self.title,
            "size": self.size,
            "sizeLabel": fmt_bytes(self.size),
            "mtime": self.mtime,
            "lines": self.lines,
            "chunks": self.chunks,
        }


@dataclass
class Chunk:
    id: str
    system: str
    stream: str
    title: str
    source_id: str | None = None
    path: Path | None = None
    start_line: int | None = None
    end_line: int | None = None
    start_byte: int | None = None
    end_byte: int | None = None
    summary: dict[str, Any] = field(default_factory=dict)
    media_ids: list[str] = field(default_factory=list)
    sqlite: dict[str, Any] | None = None
    raw_text: str | None = None

    def to_json(self) -> dict[str, Any]:
        out = {
            "id": self.id,
            "system": self.system,
            "stream": self.stream,
            "title": self.title,
            "sourceId": self.source_id,
            "path": rel(self.path) if self.path else None,
            "startLine": self.start_line,
            "endLine": self.end_line,
            "summary": self.summary,
            "mediaIds": self.media_ids,
            "sqlite": self.sqlite,
            "hasRawText": self.raw_text is not None,
        }
        return out


@dataclass
class Media:
    id: str
    system: str
    kind: str
    path: Path
    title: str
    size: int = 0
    mtime: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "system": self.system,
            "kind": self.kind,
            "path": rel(self.path),
            "title": self.title,
            "size": self.size,
            "sizeLabel": fmt_bytes(self.size),
            "mtime": self.mtime,
            "metadata": self.metadata,
        }


@dataclass
class Index:
    sources: dict[str, Source] = field(default_factory=dict)
    chunks: dict[str, Chunk] = field(default_factory=dict)
    media: dict[str, Media] = field(default_factory=dict)
    sqlite_tables: list[dict[str, Any]] = field(default_factory=list)
    roots: dict[str, str] = field(default_factory=dict)
    generated_at: str = field(default_factory=now_iso)
    notes: list[str] = field(default_factory=list)

    def add_source(self, source: Source) -> None:
        self.sources[source.id] = source

    def add_chunk(self, chunk: Chunk) -> None:
        self.chunks[chunk.id] = chunk
        if chunk.source_id and chunk.source_id in self.sources:
            self.sources[chunk.source_id].chunks += 1

    def add_media(self, media: Media) -> None:
        self.media[media.id] = media

    def to_json(self) -> dict[str, Any]:
        systems = Counter(chunk.system for chunk in self.chunks.values())
        streams = Counter(f"{chunk.system}:{chunk.stream}" for chunk in self.chunks.values())
        media_kinds = Counter(media.kind for media in self.media.values())
        return {
            "generatedAt": self.generated_at,
            "roots": self.roots,
            "sources": [s.to_json() for s in self.sources.values()],
            "chunks": [c.to_json() for c in self.chunks.values()],
            "media": [m.to_json() for m in self.media.values()],
            "sqliteTables": self.sqlite_tables,
            "stats": {
                "sources": len(self.sources),
                "chunks": len(self.chunks),
                "media": len(self.media),
                "systems": dict(systems),
                "streams": dict(streams),
                "mediaKinds": dict(media_kinds),
            },
            "notes": self.notes,
        }


def media_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".mov", ".mp4", ".m4v"}:
        if "microphone" in path.name.lower() or "audio" in path.name.lower() or "teams" in path.name.lower():
            return "audio"
        return "video"
    if suffix in {".wav", ".m4a", ".aac", ".mp3"}:
        return "audio"
    if suffix in {".jpg", ".jpeg", ".png", ".webp"}:
        return "image"
    return "file"


def ffprobe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration,size:stream=codec_type,codec_name,width,height,sample_rate,channels",
                "-of",
                "json",
                str(path),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if result.returncode != 0 or not result.stdout:
        return {}
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}
    streams = data.get("streams") or []
    return {
        "duration": (data.get("format") or {}).get("duration"),
        "streams": streams,
        "hasAudio": any(stream.get("codec_type") == "audio" for stream in streams),
        "hasVideo": any(stream.get("codec_type") == "video" for stream in streams),
    }


def summarize_records(system: str, stream: str, records: list[dict[str, Any]], parse_errors: int = 0) -> dict[str, Any]:
    keys: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    apps: Counter[str] = Counter()
    windows: Counter[str] = Counter()
    input_types: Counter[str] = Counter()
    event_types: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    hosts: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    start_ts: str | None = None
    end_ts: str | None = None
    secure_count = 0

    for record in records:
        keys.update(record.keys())
        if record.get("kind"):
            kinds[str(record["kind"])] += 1
        if record.get("app"):
            apps[short(record["app"], 80)] += 1
        if record.get("app_name"):
            apps[short(record["app_name"], 80)] += 1
        if record.get("window"):
            windows[short(record["window"], 100)] += 1
        if record.get("window_name"):
            windows[short(record["window_name"], 100)] += 1
        if record.get("input_type"):
            input_types[str(record["input_type"])] += 1
        if record.get("event_type"):
            event_types[str(record["event_type"])] += 1
        if record.get("reason"):
            reasons[str(record["reason"])] += 1
        if record.get("status") is not None:
            statuses[str(record["status"])] += 1
        if record.get("secure_input"):
            secure_count += 1
        for url_key in ("url", "browser_url", "tab_url"):
            host = host_from_url(record.get(url_key))
            if host:
                hosts[host] += 1
        ts = first_present(record, ["ts", "timestamp", "started_at_utc", "ended_at_utc", "captured_at"])
        if ts:
            if start_ts is None:
                start_ts = str(ts)
            end_ts = str(ts)

    bullets: list[str] = []
    if system == "z2h" and stream == "inputs":
        bullets.append("Keyboard, mouse, flag-key, and scroll events from the Hammerspoon event tap.")
    elif system == "z2h" and stream == "activity":
        bullets.append("Foreground app/window activity ticks and logger start/stop markers.")
    elif system == "z2h" and stream == "terminal":
        bullets.append("zsh preexec/precmd command lifecycle records with cwd, shell, and exit status.")
    elif system == "z2h" and stream == "browser":
        bullets.append("Browser URL or website action snapshots collected by the z2h watcher.")
    elif system == "screenpipe" and stream == "sqlite":
        bullets.append("Rows from Screenpipe's local SQLite database, chunked by table and offset.")
    elif system == "daytracker":
        bullets.append("DayTracker screenshot metadata and AI-generated activity classification.")
    else:
        bullets.append("Local raw records grouped into a navigable chunk.")

    if start_ts or end_ts:
        bullets.append(f"Time span: {start_ts or 'unknown'} to {end_ts or 'unknown'}.")
    if apps:
        bullets.append("Top apps: " + ", ".join(f"{item['value']} ({item['count']})" for item in top(apps, 4)) + ".")
    if input_types:
        bullets.append("Input mix: " + ", ".join(f"{item['value']} ({item['count']})" for item in top(input_types, 6)) + ".")
    if event_types:
        bullets.append("Event types: " + ", ".join(f"{item['value']} ({item['count']})" for item in top(event_types, 6)) + ".")
    if hosts:
        bullets.append("Hosts seen: " + ", ".join(f"{item['value']} ({item['count']})" for item in top(hosts, 5)) + ".")
    if statuses:
        bullets.append("Exit/status values: " + ", ".join(f"{item['value']} ({item['count']})" for item in top(statuses, 5)) + ".")
    if secure_count:
        bullets.append(f"{secure_count} records were marked secure-input-aware.")
    if parse_errors:
        bullets.append(f"{parse_errors} lines were not valid JSON.")

    return {
        "recordCount": len(records),
        "parseErrors": parse_errors,
        "timeStart": start_ts,
        "timeEnd": end_ts,
        "bullets": bullets,
        "top": {
            "kinds": top(kinds),
            "apps": top(apps),
            "windows": top(windows, 3),
            "inputTypes": top(input_types),
            "eventTypes": top(event_types),
            "reasons": top(reasons),
            "hosts": top(hosts),
            "keys": top(keys, 12),
        },
    }


def summarize_json_file(system: str, stream: str, path: Path, data: Any) -> dict[str, Any]:
    bullets = [f"JSON file with top-level type: {type(data).__name__}."]
    top_level: list[str] = []
    if isinstance(data, dict):
        top_level = list(data.keys())
        bullets.append("Top-level keys: " + ", ".join(top_level[:12]) + ".")
    if system == "daytracker" and isinstance(data, dict):
        analysis = data.get("analysis") or {}
        active_window = data.get("active_window") or {}
        screens = data.get("screens") or []
        if active_window:
            app = short(active_window.get("app"), 80)
            title = short(active_window.get("title"), 120)
            bullets.append(f"Active window: {app or 'unknown'} / {title or 'untitled'}.")
        if isinstance(analysis, dict):
            category = analysis.get("category")
            sensitive = analysis.get("sensitive")
            confidence = analysis.get("confidence")
            model = analysis.get("model")
            bullets.append(f"Analysis: category={category}, sensitive={sensitive}, confidence={confidence}, model={model}.")
        bullets.append(f"Screens referenced: {len(screens)}.")
    return {
        "recordCount": 1,
        "parseErrors": 0,
        "bullets": bullets,
        "top": {"keys": [{"value": key, "count": 1} for key in top_level[:12]]},
    }


def summarize_text_file(system: str, stream: str, path: Path, line_count: int, byte_count: int) -> dict[str, Any]:
    return {
        "recordCount": line_count,
        "parseErrors": 0,
        "bullets": [
            f"Plain text/log chunk from {path.name}.",
            f"Contains {line_count} lines and {fmt_bytes(byte_count)} in this slice.",
        ],
        "top": {},
    }


def source_id_for(path: Path, prefix: str) -> str:
    text = re.sub(r"[^A-Za-z0-9_.-]+", "-", rel(path))
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{digest}"


def add_file_source(index: Index, path: Path, system: str, stream: str, kind: str, title: str) -> Source:
    sid = source_id_for(path, f"src-{system}-{stream}")
    st = stat_info(path)
    source = Source(
        id=sid,
        system=system,
        stream=stream,
        path=path,
        kind=kind,
        title=title,
        size=int(st.get("size") or 0),
        mtime=str(st.get("mtime") or ""),
    )
    index.add_source(source)
    return source


def build_jsonl_chunks(index: Index, path: Path, system: str, stream: str, chunk_lines: int = JSONL_CHUNK_LINES) -> None:
    if not path.exists():
        return
    source = add_file_source(index, path, system, stream, "jsonl", path.name)
    offset = 0
    chunk_start_byte = 0
    chunk_start_line = 1
    records: list[dict[str, Any]] = []
    parse_errors = 0
    line_no = 0
    chunk_index = 1

    with path.open("rb") as fh:
        for raw in fh:
            line_no += 1
            text = safe_decode(raw).strip()
            record = json_loads_maybe(text)
            if record is None:
                parse_errors += 1
            else:
                records.append(record)
            offset += len(raw)
            if line_no - chunk_start_line + 1 >= chunk_lines:
                cid = f"chunk-{source.id}-{chunk_index}"
                index.add_chunk(
                    Chunk(
                        id=cid,
                        system=system,
                        stream=stream,
                        title=f"{path.name} lines {chunk_start_line}-{line_no}",
                        source_id=source.id,
                        path=path,
                        start_line=chunk_start_line,
                        end_line=line_no,
                        start_byte=chunk_start_byte,
                        end_byte=offset,
                        summary=summarize_records(system, stream, records, parse_errors),
                    )
                )
                chunk_index += 1
                chunk_start_byte = offset
                chunk_start_line = line_no + 1
                records = []
                parse_errors = 0

    if chunk_start_line <= line_no:
        cid = f"chunk-{source.id}-{chunk_index}"
        index.add_chunk(
            Chunk(
                id=cid,
                system=system,
                stream=stream,
                title=f"{path.name} lines {chunk_start_line}-{line_no}",
                source_id=source.id,
                path=path,
                start_line=chunk_start_line,
                end_line=line_no,
                start_byte=chunk_start_byte,
                end_byte=offset,
                summary=summarize_records(system, stream, records, parse_errors),
            )
        )
    source.lines = line_no


def build_text_chunks(index: Index, path: Path, system: str, stream: str, chunk_lines: int = TEXT_CHUNK_LINES) -> None:
    if not path.exists():
        return
    source = add_file_source(index, path, system, stream, "text", path.name)
    offset = 0
    chunk_start_byte = 0
    chunk_start_line = 1
    line_no = 0
    chunk_index = 1
    lines_in_chunk = 0

    with path.open("rb") as fh:
        for raw in fh:
            line_no += 1
            lines_in_chunk += 1
            offset += len(raw)
            if lines_in_chunk >= chunk_lines:
                cid = f"chunk-{source.id}-{chunk_index}"
                index.add_chunk(
                    Chunk(
                        id=cid,
                        system=system,
                        stream=stream,
                        title=f"{path.name} lines {chunk_start_line}-{line_no}",
                        source_id=source.id,
                        path=path,
                        start_line=chunk_start_line,
                        end_line=line_no,
                        start_byte=chunk_start_byte,
                        end_byte=offset,
                        summary=summarize_text_file(system, stream, path, lines_in_chunk, offset - chunk_start_byte),
                    )
                )
                chunk_index += 1
                chunk_start_byte = offset
                chunk_start_line = line_no + 1
                lines_in_chunk = 0

    if lines_in_chunk:
        cid = f"chunk-{source.id}-{chunk_index}"
        index.add_chunk(
            Chunk(
                id=cid,
                system=system,
                stream=stream,
                title=f"{path.name} lines {chunk_start_line}-{line_no}",
                source_id=source.id,
                path=path,
                start_line=chunk_start_line,
                end_line=line_no,
                start_byte=chunk_start_byte,
                end_byte=offset,
                summary=summarize_text_file(system, stream, path, lines_in_chunk, offset - chunk_start_byte),
            )
        )
    source.lines = line_no


def build_json_file_chunk(index: Index, path: Path, system: str, stream: str, media_ids: list[str] | None = None) -> None:
    if not path.exists():
        return
    source = add_file_source(index, path, system, stream, "json", path.name)
    data: Any
    try:
        data = json.loads(path.read_text(errors="replace"))
    except json.JSONDecodeError:
        data = {}
    size = path.stat().st_size
    cid = f"chunk-{source.id}-1"
    index.add_chunk(
        Chunk(
            id=cid,
            system=system,
            stream=stream,
            title=path.name,
            source_id=source.id,
            path=path,
            start_line=1,
            end_line=None,
            start_byte=0,
            end_byte=size,
            summary=summarize_json_file(system, stream, path, data),
            media_ids=media_ids or [],
        )
    )
    source.lines = None


def add_media_file(
    index: Index,
    path: Path,
    system: str,
    title: str | None = None,
    metadata: dict[str, Any] | None = None,
    probe: bool = False,
) -> str:
    mid = source_id_for(path, f"media-{system}")
    st = stat_info(path)
    meta = dict(metadata or {})
    if probe and path.suffix.lower() in {".mov", ".mp4", ".m4v", ".wav", ".m4a", ".aac", ".mp3"}:
        meta.update(ffprobe(path))
    media = Media(
        id=mid,
        system=system,
        kind=media_kind(path),
        path=path,
        title=title or path.name,
        size=int(st.get("size") or 0),
        mtime=str(st.get("mtime") or ""),
        metadata=meta,
    )
    index.add_media(media)
    return mid


def scan_z2h(index: Index) -> None:
    if not Z2H_BASE.exists():
        index.notes.append(f"Zero to Hero output folder not found: {Z2H_BASE}")
        return

    for day in sorted(Z2H_BASE.glob("day-*")):
        if not day.is_dir():
            continue
        build_jsonl_chunks(index, day / "inputs.jsonl", "z2h", "inputs")
        build_jsonl_chunks(index, day / "activity.jsonl", "z2h", "activity")
        for path in sorted((day / "terminal").glob("*.jsonl")):
            build_jsonl_chunks(index, path, "z2h", "terminal")
        for path in sorted((day / "browser").glob("*.jsonl")):
            build_jsonl_chunks(index, path, "z2h", "browser")
        for path in sorted((day / "reports").glob("*.md")):
            build_text_chunks(index, path, "z2h", "reports")
        for path in sorted((day / "reports").glob("*.jsonl")):
            build_jsonl_chunks(index, path, "z2h", "reports")

        for path in sorted((day / "raw").glob("*.mov")):
            media_id = add_media_file(index, path, "z2h", probe=True)
            meta = Path(str(path) + ".z2h.json")
            if meta.exists():
                build_json_file_chunk(index, meta, "z2h", "recording-metadata", [media_id])
            else:
                raw_text = f"{rel(path)}\n"
                index.add_chunk(
                    Chunk(
                        id=f"media-list-{media_id}",
                        system="z2h",
                        stream="recordings",
                        title=path.name,
                        raw_text=raw_text,
                        media_ids=[media_id],
                        summary={
                            "recordCount": 1,
                            "bullets": ["Video recording file with no adjacent z2h metadata JSON found."],
                            "top": {},
                        },
                    )
                )
        for path in sorted((day / "transcript").glob("*")):
            if path.is_file() and media_kind(path) in {"audio", "video"}:
                add_media_file(index, path, "z2h", probe=True)


def scan_daytracker(index: Index) -> None:
    if not DAYTRACKER_BASE.exists():
        index.notes.append(f"DayTracker output folder not found: {DAYTRACKER_BASE}")
        return

    capture_root = DAYTRACKER_BASE / "captures"
    if capture_root.exists():
        for capture_dir in sorted(capture_root.glob("*/*")):
            if not capture_dir.is_dir():
                continue
            media_ids: list[str] = []
            for image in sorted(capture_dir.glob("screen-*.jpg")):
                media_ids.append(add_media_file(index, image, "daytracker"))
            metadata = capture_dir / "metadata.json"
            if metadata.exists():
                build_json_file_chunk(index, metadata, "daytracker", "capture-metadata", media_ids)
            elif media_ids:
                raw_text = "\n".join(rel(index.media[mid].path) for mid in media_ids)
                index.add_chunk(
                    Chunk(
                        id=f"daytracker-capture-{abs(hash(rel(capture_dir)))}",
                        system="daytracker",
                        stream="screenshots",
                        title=capture_dir.name,
                        raw_text=raw_text,
                        media_ids=media_ids,
                        summary={"recordCount": len(media_ids), "bullets": ["Screenshot capture directory without metadata.json."], "top": {}},
                    )
                )

    for path in sorted((DAYTRACKER_BASE / "daily").glob("*.json")):
        build_json_file_chunk(index, path, "daytracker", "daily")
    for path in sorted(DAYTRACKER_BASE.glob("*.log")):
        build_text_chunks(index, path, "daytracker", "logs")


def add_screenpipe_media_groups(index: Index) -> None:
    data_root = SCREENPIPE_BASE / "data"
    if not data_root.exists():
        return
    grouped: dict[str, list[str]] = {}
    for path in sorted(data_root.rglob("*")):
        if not path.is_file():
            continue
        if media_kind(path) not in {"audio", "video", "image"}:
            continue
        media_id = add_media_file(index, path, "screenpipe")
        kind = index.media[media_id].kind
        date_match = re.search(r"(\d{4}-\d{2}-\d{2})", rel(path))
        day = date_match.group(1) if date_match else "unknown-date"
        key = f"{day}:{kind}"
        grouped.setdefault(key, []).append(media_id)

    for key, ids in sorted(grouped.items()):
        day, kind = key.split(":", 1)
        for i in range(0, len(ids), MEDIA_GROUP_SIZE):
            group = ids[i : i + MEDIA_GROUP_SIZE]
            lines = [rel(index.media[mid].path) for mid in group]
            cid = f"screenpipe-media-{day}-{kind}-{i // MEDIA_GROUP_SIZE + 1}"
            index.add_chunk(
                Chunk(
                    id=cid,
                    system="screenpipe",
                    stream=f"{kind}-files",
                    title=f"{day} {kind} files {i + 1}-{i + len(group)}",
                    raw_text="\n".join(lines),
                    media_ids=group[:12],
                    summary={
                        "recordCount": len(group),
                        "parseErrors": 0,
                        "bullets": [
                            f"Screenpipe {kind} files stored on disk.",
                            f"Raw side lists exact file paths; media panel shows the first {min(12, len(group))} files in this chunk.",
                            f"Chunk covers {i + 1}-{i + len(group)} of {len(ids)} {kind} files for {day}.",
                        ],
                        "top": {},
                    },
                )
            )


def sqlite_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    try:
        rows = conn.execute(f"PRAGMA table_info({quote_ident(table)})").fetchall()
    except sqlite3.DatabaseError:
        return []
    return [str(row[1]) for row in rows]


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def scan_screenpipe_sqlite(index: Index) -> None:
    db = SCREENPIPE_BASE / "db.sqlite"
    if not db.exists():
        return
    source = add_file_source(index, db, "screenpipe", "sqlite", "sqlite", "db.sqlite")
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error as exc:
        index.notes.append(f"Could not open Screenpipe SQLite DB read-only: {exc}")
        return
    with conn:
        for table in SQLITE_TABLES:
            try:
                count = int(conn.execute(f"SELECT count(*) FROM {quote_ident(table)}").fetchone()[0])
            except sqlite3.DatabaseError:
                continue
            columns = sqlite_columns(conn, table)
            index.sqlite_tables.append({"table": table, "rows": count, "columns": columns})
            chunks = min(SQL_MAX_CHUNKS_PER_TABLE, (count + SQL_CHUNK_ROWS - 1) // SQL_CHUNK_ROWS)
            for chunk_index in range(chunks):
                offset = chunk_index * SQL_CHUNK_ROWS
                cid = f"sqlite-screenpipe-{table}-{chunk_index + 1}"
                index.add_chunk(
                    Chunk(
                        id=cid,
                        system="screenpipe",
                        stream="sqlite",
                        title=f"{table} rows {offset + 1}-{min(offset + SQL_CHUNK_ROWS, count)}",
                        source_id=source.id,
                        path=db,
                        sqlite={"table": table, "offset": offset, "limit": SQL_CHUNK_ROWS},
                        summary={
                            "recordCount": min(SQL_CHUNK_ROWS, max(0, count - offset)),
                            "parseErrors": 0,
                            "bullets": [
                                f"Screenpipe table `{table}` raw rows.",
                                f"Columns: {', '.join(columns[:12])}{'...' if len(columns) > 12 else ''}.",
                                f"Rows {offset + 1}-{min(offset + SQL_CHUNK_ROWS, count)} of {count}.",
                            ],
                            "top": {"columns": [{"value": c, "count": 1} for c in columns[:12]]},
                        },
                    )
                )


def scan_screenpipe(index: Index) -> None:
    if not SCREENPIPE_BASE.exists():
        index.notes.append(f"Screenpipe folder not found: {SCREENPIPE_BASE}")
        return
    for path in sorted(SCREENPIPE_BASE.glob("screenpipe.*.log")):
        build_text_chunks(index, path, "screenpipe", "logs")
    for path in sorted((SCREENPIPE_BASE / "logs").glob("*.log")):
        build_text_chunks(index, path, "screenpipe", "logs")
    add_screenpipe_media_groups(index)
    scan_screenpipe_sqlite(index)


def build_index() -> Index:
    index = Index()
    index.roots = {
        "z2h": rel(Z2H_BASE),
        "daytracker": rel(DAYTRACKER_BASE),
        "screenpipe": rel(SCREENPIPE_BASE),
    }
    index.notes.extend(
        [
            "The viewer is local-only and uses deterministic summaries; it does not call external LLMs.",
            "Raw chunks preserve original file path plus line range or SQLite table offset.",
            "Screenpipe's `secrets` table is intentionally not indexed in this viewer.",
        ]
    )
    scan_z2h(index)
    scan_daytracker(index)
    scan_screenpipe(index)
    return index


INDEX = build_index()


def allowed_path(path: Path) -> bool:
    try:
        resolved = path.expanduser().resolve()
    except OSError:
        return False
    for root in (Z2H_BASE, DAYTRACKER_BASE, SCREENPIPE_BASE):
        try:
            resolved.relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


def raw_for_chunk(chunk: Chunk) -> str:
    if chunk.raw_text is not None:
        return chunk.raw_text
    if chunk.sqlite:
        return raw_sqlite(chunk.sqlite)
    if not chunk.path or chunk.start_byte is None or chunk.end_byte is None:
        return ""
    if not allowed_path(chunk.path):
        return "Path is outside allowed capture roots."
    length = min(max(chunk.end_byte - chunk.start_byte, 0), MAX_RAW_BYTES)
    with chunk.path.open("rb") as fh:
        fh.seek(chunk.start_byte)
        data = fh.read(length)
    text = safe_decode(data)
    if chunk.end_byte - chunk.start_byte > MAX_RAW_BYTES:
        text += f"\n\n[Truncated at {fmt_bytes(MAX_RAW_BYTES)}]"
    return text


def sanitize_sqlite_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>"
    if isinstance(value, str) and len(value) > 4000:
        return value[:4000] + "... [truncated]"
    return value


def raw_sqlite(info: dict[str, Any]) -> str:
    table = str(info.get("table") or "")
    if table not in SQLITE_TABLES:
        return "Table is not exposed by this viewer."
    offset = int(info.get("offset") or 0)
    limit = min(int(info.get("limit") or SQL_CHUNK_ROWS), SQL_CHUNK_ROWS)
    db = SCREENPIPE_BASE / "db.sqlite"
    if not db.exists():
        return "Screenpipe db.sqlite not found."
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            f"SELECT * FROM {quote_ident(table)} ORDER BY rowid LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    except sqlite3.Error as exc:
        return f"SQLite error: {exc}"
    finally:
        try:
            conn.close()
        except Exception:
            pass
    lines = []
    for row in rows:
        payload = {key: sanitize_sqlite_value(row[key]) for key in row.keys()}
        lines.append(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines)


HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Capture Forensics</title>
  <style>
    :root {
      --paper: #f4f0e8;
      --ink: #1f2423;
      --muted: #6a6f6a;
      --line: #c9c1b2;
      --steel: #24495a;
      --green: #2d6a4f;
      --red: #a33d2d;
      --gold: #b8802d;
      --panel: #fffaf0;
      --raw: #121615;
      --raw-ink: #d9eadf;
      --chip: #e6ddcd;
      --focus: #0d6efd;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
      background: var(--paper);
      color: var(--ink);
      letter-spacing: 0;
    }
    button, input, select {
      font: inherit;
    }
    button {
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--ink);
      min-height: 34px;
      border-radius: 6px;
      cursor: pointer;
    }
    button:hover, .chunk:hover { border-color: var(--steel); }
    header {
      display: grid;
      grid-template-columns: minmax(220px, 1fr) auto;
      gap: 16px;
      align-items: end;
      padding: 16px 18px 12px;
      border-bottom: 1px solid var(--line);
      background: #eee6d7;
    }
    h1 {
      margin: 0;
      font-size: 20px;
      line-height: 1.2;
      font-weight: 800;
    }
    .subhead {
      margin-top: 6px;
      color: var(--muted);
      font-size: 12px;
      line-height: 1.45;
    }
    .stats {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 8px;
      font-size: 12px;
    }
    .stat {
      padding: 6px 8px;
      border: 1px solid var(--line);
      background: var(--panel);
      border-radius: 6px;
      white-space: nowrap;
    }
    .app {
      display: grid;
      grid-template-columns: 320px minmax(360px, 1fr) minmax(360px, 0.9fr);
      min-height: calc(100vh - 79px);
    }
    aside, .raw-pane, .readable-pane {
      min-width: 0;
      overflow: hidden;
    }
    aside {
      border-right: 1px solid var(--line);
      background: #e9dfcf;
      display: grid;
      grid-template-rows: auto auto 1fr;
    }
    .controls {
      display: grid;
      gap: 8px;
      padding: 12px;
      border-bottom: 1px solid var(--line);
    }
    .controls input, .controls select {
      width: 100%;
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--ink);
      border-radius: 6px;
      padding: 8px;
      min-height: 34px;
    }
    .tabs {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 6px;
    }
    .tabs button {
      min-width: 0;
      padding: 0 5px;
      font-size: 11px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .tabs button.active {
      background: var(--steel);
      color: white;
      border-color: var(--steel);
    }
    .roots {
      padding: 10px 12px;
      border-bottom: 1px solid var(--line);
      font-size: 11px;
      color: var(--muted);
      display: grid;
      gap: 4px;
    }
    .root-row {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .list {
      overflow: auto;
      padding: 10px;
    }
    .sample-note {
      margin: 0 0 8px;
      padding: 8px 9px;
      border: 1px dashed var(--line);
      border-radius: 6px;
      background: rgba(255, 250, 240, 0.65);
      color: var(--muted);
      font-size: 10px;
      line-height: 1.45;
    }
    .chunk {
      width: 100%;
      text-align: left;
      display: block;
      margin: 0 0 8px;
      padding: 10px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 6px;
    }
    .chunk.active {
      border-color: var(--steel);
      box-shadow: inset 4px 0 0 var(--steel);
    }
    .chunk-title {
      font-size: 12px;
      line-height: 1.35;
      font-weight: 800;
      overflow-wrap: anywhere;
    }
    .chunk-meta {
      margin-top: 6px;
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      color: var(--muted);
      font-size: 10px;
    }
    .tag {
      display: inline-flex;
      align-items: center;
      min-height: 20px;
      padding: 2px 5px;
      border-radius: 4px;
      background: var(--chip);
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .raw-pane {
      display: grid;
      grid-template-rows: auto 1fr;
      background: var(--raw);
      color: var(--raw-ink);
    }
    .pane-head {
      min-height: 54px;
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      align-items: center;
      padding: 10px 12px;
      border-bottom: 1px solid rgba(255,255,255,0.12);
    }
    .raw-pane .pane-head {
      background: #171d1b;
    }
    .readable-pane .pane-head {
      border-bottom-color: var(--line);
      background: #eee6d7;
    }
    .pane-title {
      min-width: 0;
      font-size: 12px;
      font-weight: 800;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .pane-path {
      margin-top: 4px;
      color: var(--muted);
      font-size: 10px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .raw-pane .pane-path { color: #9faf9f; }
    .head-actions {
      display: flex;
      gap: 6px;
      align-items: center;
    }
    .head-actions button {
      width: 34px;
      padding: 0;
    }
    pre {
      margin: 0;
      padding: 14px;
      overflow: auto;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      font-size: 11px;
      line-height: 1.45;
    }
    .readable-pane {
      display: grid;
      grid-template-rows: auto 1fr;
      background: var(--paper);
    }
    .readable-body {
      overflow: auto;
      padding: 14px;
      display: grid;
      gap: 12px;
      align-content: start;
    }
    .section {
      border: 1px solid var(--line);
      background: var(--panel);
      border-radius: 6px;
      padding: 12px;
    }
    .section h2 {
      margin: 0 0 8px;
      font-size: 13px;
      line-height: 1.2;
    }
    .section p, .section li {
      font-size: 12px;
      line-height: 1.5;
    }
    .section ul {
      margin: 0;
      padding-left: 18px;
    }
    .kv {
      display: grid;
      grid-template-columns: minmax(110px, 0.35fr) minmax(0, 1fr);
      gap: 6px 10px;
      font-size: 11px;
      line-height: 1.45;
    }
    .kv div {
      min-width: 0;
      overflow-wrap: anywhere;
    }
    .kv .key {
      color: var(--muted);
    }
    .media-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
      gap: 8px;
    }
    .media-card {
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 8px;
      background: #f8f2e8;
      min-width: 0;
    }
    .media-card img, .media-card video {
      width: 100%;
      max-height: 180px;
      object-fit: contain;
      background: #111;
      border-radius: 4px;
    }
    .media-card audio {
      width: 100%;
    }
    .media-title {
      margin-top: 6px;
      font-size: 10px;
      overflow-wrap: anywhere;
    }
    .empty {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.5;
    }
    .top-table {
      display: grid;
      gap: 4px;
      font-size: 11px;
    }
    .bar {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 8px;
      align-items: center;
      min-height: 22px;
    }
    .bar-name {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .bar-count {
      color: var(--muted);
    }
    @media (max-width: 1100px) {
      .app {
        grid-template-columns: 280px minmax(0, 1fr);
        grid-template-rows: minmax(360px, 1fr) minmax(360px, 1fr);
      }
      aside { grid-row: 1 / span 2; }
      .readable-pane { grid-column: 2; }
    }
    @media (max-width: 760px) {
      header {
        grid-template-columns: 1fr;
      }
      .stats { justify-content: flex-start; }
      .app {
        display: block;
      }
      aside, .raw-pane, .readable-pane {
        height: auto;
        min-height: 320px;
        border-right: 0;
        border-bottom: 1px solid var(--line);
      }
      .list { max-height: 420px; }
      .kv { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Capture Forensics</h1>
      <div class="subhead">Raw stream on the left, chunk interpretation on the right. Every chunk keeps its source path and line range or SQLite offset.</div>
    </div>
    <div class="stats" id="stats"></div>
  </header>
  <main class="app">
    <aside>
      <div class="controls">
        <div class="tabs">
          <button type="button" data-system="all" class="active">All</button>
          <button type="button" data-system="z2h">Z2H</button>
          <button type="button" data-system="daytracker">DayTracker</button>
          <button type="button" data-system="screenpipe">Screenpipe</button>
        </div>
        <select id="streamFilter" aria-label="Stream filter"></select>
        <input id="search" type="search" placeholder="Filter chunks, paths, apps, hosts">
      </div>
      <div class="roots" id="roots"></div>
      <div class="list" id="chunkList"></div>
    </aside>
    <section class="raw-pane">
      <div class="pane-head">
        <div>
          <div class="pane-title" id="rawTitle">Select a chunk</div>
          <div class="pane-path" id="rawPath"></div>
        </div>
        <div class="head-actions">
          <button type="button" id="copyRaw" title="Copy raw chunk">C</button>
          <button type="button" id="revealRaw" title="Reveal source in Finder">F</button>
        </div>
      </div>
      <pre id="rawText">Loading index...</pre>
    </section>
    <section class="readable-pane">
      <div class="pane-head">
        <div>
          <div class="pane-title" id="summaryTitle">Interpretation</div>
          <div class="pane-path" id="summaryPath"></div>
        </div>
        <div class="head-actions">
          <button type="button" id="openMedia" title="Reveal first linked media file">M</button>
        </div>
      </div>
      <div class="readable-body" id="summary"></div>
    </section>
  </main>
  <script>
    const state = {
      index: null,
      chunks: [],
      mediaById: new Map(),
      sourceById: new Map(),
      selected: null,
      selectedSystem: 'all',
      selectedStream: 'all',
      query: ''
    };

    const els = {
      stats: document.getElementById('stats'),
      roots: document.getElementById('roots'),
      chunkList: document.getElementById('chunkList'),
      streamFilter: document.getElementById('streamFilter'),
      search: document.getElementById('search'),
      rawTitle: document.getElementById('rawTitle'),
      rawPath: document.getElementById('rawPath'),
      rawText: document.getElementById('rawText'),
      summaryTitle: document.getElementById('summaryTitle'),
      summaryPath: document.getElementById('summaryPath'),
      summary: document.getElementById('summary'),
      copyRaw: document.getElementById('copyRaw'),
      revealRaw: document.getElementById('revealRaw'),
      openMedia: document.getElementById('openMedia')
    };

    function esc(value) {
      return String(value ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[ch]));
    }

    function lineRange(chunk) {
      if (chunk.startLine && chunk.endLine) return `lines ${chunk.startLine}-${chunk.endLine}`;
      if (chunk.sqlite) return `${chunk.sqlite.table} @ ${chunk.sqlite.offset}`;
      if (chunk.hasRawText) return 'generated listing';
      return 'raw';
    }

    function chunkSearchText(chunk) {
      const source = state.sourceById.get(chunk.sourceId);
      const media = (chunk.mediaIds || []).map(id => state.mediaById.get(id)?.path || '').join(' ');
      const bullets = (chunk.summary?.bullets || []).join(' ');
      return `${chunk.system} ${chunk.stream} ${chunk.title} ${chunk.path || ''} ${source?.path || ''} ${media} ${bullets}`.toLowerCase();
    }

    function filteredChunks() {
      const q = state.query.trim().toLowerCase();
      return state.chunks.filter(chunk => {
        if (state.selectedSystem !== 'all' && chunk.system !== state.selectedSystem) return false;
        if (state.selectedStream !== 'all' && `${chunk.system}:${chunk.stream}` !== state.selectedStream) return false;
        if (q && !chunkSearchText(chunk).includes(q)) return false;
        return true;
      });
    }

    function sidebarGroupKey(chunk) {
      if (state.query.trim() || state.selectedStream !== 'all') {
        return chunk.sourceId || `${chunk.system}:${chunk.stream}:${chunk.path || chunk.title}`;
      }
      return `${chunk.system}:${chunk.stream}`;
    }

    function sampledChunks(chunks) {
      const groups = new Map();
      chunks.forEach(chunk => {
        const key = sidebarGroupKey(chunk);
        if (!groups.has(key)) {
          groups.set(key, { first: chunk, last: chunk, total: 0 });
        }
        const group = groups.get(key);
        group.last = chunk;
        group.total += 1;
      });

      const sampled = [];
      groups.forEach(group => {
        sampled.push(group.first);
        if (group.last.id !== group.first.id) {
          sampled.push(group.last);
        }
      });
      return { chunks: sampled, hidden: Math.max(0, chunks.length - sampled.length), groups: groups.size };
    }

    function renderStats() {
      const stats = state.index.stats;
      els.stats.innerHTML = [
        ['sources', stats.sources],
        ['chunks', stats.chunks],
        ['media', stats.media],
        ['z2h', stats.systems.z2h || 0],
        ['daytracker', stats.systems.daytracker || 0],
        ['screenpipe', stats.systems.screenpipe || 0]
      ].map(([k, v]) => `<div class="stat">${esc(k)}: <strong>${esc(v)}</strong></div>`).join('');
      els.roots.innerHTML = Object.entries(state.index.roots)
        .map(([k, v]) => `<div class="root-row"><strong>${esc(k)}</strong> ${esc(v)}</div>`)
        .join('');
    }

    function renderStreamFilter() {
      const streamKeys = [...new Set(state.chunks.map(c => `${c.system}:${c.stream}`))].sort();
      els.streamFilter.innerHTML = '<option value="all">All streams</option>' + streamKeys
        .map(key => `<option value="${esc(key)}">${esc(key)}</option>`)
        .join('');
    }

    function renderChunkList() {
      const filtered = filteredChunks();
      const sampled = sampledChunks(filtered);
      const chunks = sampled.chunks;
      if (!chunks.length) {
        els.chunkList.innerHTML = '<div class="empty">No chunks match the current filters.</div>';
        return;
      }
      const note = sampled.hidden
        ? `<div class="sample-note">Showing ${chunks.length} representative chunks across ${sampled.groups} groups. ${sampled.hidden} matching chunks are hidden here; use stream/search filters to drill in.</div>`
        : '';
      els.chunkList.innerHTML = note + chunks.map(chunk => {
        const active = state.selected?.id === chunk.id ? ' active' : '';
        const count = chunk.summary?.recordCount ?? '';
        const mediaCount = (chunk.mediaIds || []).length;
        return `<button class="chunk${active}" type="button" data-id="${esc(chunk.id)}">
          <div class="chunk-title">${esc(chunk.title)}</div>
          <div class="chunk-meta">
            <span class="tag">${esc(chunk.system)}</span>
            <span class="tag">${esc(chunk.stream)}</span>
            <span class="tag">${esc(lineRange(chunk))}</span>
            ${count !== '' ? `<span class="tag">${esc(count)} rec</span>` : ''}
            ${mediaCount ? `<span class="tag">${esc(mediaCount)} media</span>` : ''}
          </div>
        </button>`;
      }).join('');
      els.chunkList.querySelectorAll('.chunk').forEach(button => {
        button.addEventListener('click', () => selectChunk(button.dataset.id));
      });
    }

    function renderSummary(chunk) {
      const source = state.sourceById.get(chunk.sourceId);
      els.summaryTitle.textContent = chunk.title;
      els.summaryPath.textContent = source?.path || chunk.path || '';
      const summary = chunk.summary || {};
      const bullets = summary.bullets || [];
      const linked = (chunk.mediaIds || []).map(id => state.mediaById.get(id)).filter(Boolean);
      const topSections = Object.entries(summary.top || {})
        .filter(([, values]) => Array.isArray(values) && values.length)
        .map(([name, values]) => `<div class="section"><h2>${esc(name)}</h2><div class="top-table">${
          values.map(item => `<div class="bar"><div class="bar-name">${esc(item.value)}</div><div class="bar-count">${esc(item.count)}</div></div>`).join('')
        }</div></div>`)
        .join('');

      const kv = [
        ['System', chunk.system],
        ['Stream', chunk.stream],
        ['Source', source?.path || chunk.path || 'virtual/generated'],
        ['Raw link', lineRange(chunk)],
        ['Records', summary.recordCount ?? 'unknown'],
        ['Parse errors', summary.parseErrors ?? 0]
      ];
      if (summary.timeStart || summary.timeEnd) {
        kv.push(['Time span', `${summary.timeStart || '?'} to ${summary.timeEnd || '?'}`]);
      }

      const mediaHtml = linked.length ? `<div class="section"><h2>Linked Media</h2><div class="media-grid">${
        linked.map(mediaCard).join('')
      }</div></div>` : '';

      els.summary.innerHTML = `
        <div class="section">
          <h2>Agent-Style Interpretation</h2>
          ${bullets.length ? `<ul>${bullets.map(b => `<li>${esc(b)}</li>`).join('')}</ul>` : '<p class="empty">No interpretation available for this chunk.</p>'}
        </div>
        <div class="section">
          <h2>Origin</h2>
          <div class="kv">${kv.map(([k, v]) => `<div class="key">${esc(k)}</div><div>${esc(v)}</div>`).join('')}</div>
        </div>
        ${mediaHtml}
        ${topSections}
      `;
    }

    function mediaCard(media) {
      const src = `/media?id=${encodeURIComponent(media.id)}`;
      let body = '';
      if (media.kind === 'image') {
        body = `<img src="${src}" alt="${esc(media.title)}">`;
      } else if (media.kind === 'video') {
        body = `<video src="${src}" controls preload="metadata"></video>`;
      } else if (media.kind === 'audio') {
        body = `<audio src="${src}" controls preload="metadata"></audio>`;
      } else {
        body = `<button type="button" data-reveal="${esc(media.path)}">Reveal</button>`;
      }
      const meta = media.metadata || {};
      const stream = meta.hasAudio && meta.hasVideo ? 'audio+video' : meta.hasAudio ? 'audio' : meta.hasVideo ? 'video' : media.kind;
      return `<div class="media-card">
        ${body}
        <div class="media-title"><strong>${esc(stream)}</strong> ${esc(media.title)}</div>
        <div class="media-title">${esc(media.sizeLabel)} ${esc(media.mtime || '')}</div>
      </div>`;
    }

    async function selectChunk(id) {
      const chunk = state.chunks.find(c => c.id === id);
      if (!chunk) return;
      state.selected = chunk;
      renderChunkList();
      renderSummary(chunk);
      els.rawTitle.textContent = chunk.title;
      const source = state.sourceById.get(chunk.sourceId);
      els.rawPath.textContent = source?.path || chunk.path || 'generated raw listing';
      els.rawText.textContent = 'Loading raw chunk...';
      const res = await fetch(`/api/raw?chunk=${encodeURIComponent(chunk.id)}`);
      const data = await res.json();
      els.rawText.textContent = data.raw || '';
      els.rawText.scrollTop = 0;
    }

    function revealPath(path) {
      if (!path) return;
      fetch(`/api/reveal?path=${encodeURIComponent(path)}`).catch(() => {});
    }

    async function init() {
      const res = await fetch('/api/index');
      state.index = await res.json();
      state.chunks = state.index.chunks;
      state.mediaById = new Map(state.index.media.map(m => [m.id, m]));
      state.sourceById = new Map(state.index.sources.map(s => [s.id, s]));
      renderStats();
      renderStreamFilter();
      renderChunkList();
      const first = state.chunks.find(c => c.system === 'z2h') || state.chunks[0];
      if (first) {
        selectChunk(first.id);
      } else {
        els.rawText.textContent = 'No capture chunks found.';
      }
    }

    document.querySelectorAll('.tabs button').forEach(button => {
      button.addEventListener('click', () => {
        document.querySelectorAll('.tabs button').forEach(b => b.classList.remove('active'));
        button.classList.add('active');
        state.selectedSystem = button.dataset.system;
        renderChunkList();
      });
    });

    els.streamFilter.addEventListener('change', () => {
      state.selectedStream = els.streamFilter.value;
      renderChunkList();
    });
    els.search.addEventListener('input', () => {
      state.query = els.search.value;
      renderChunkList();
    });
    els.copyRaw.addEventListener('click', async () => {
      await navigator.clipboard.writeText(els.rawText.textContent || '');
    });
    els.revealRaw.addEventListener('click', () => {
      const source = state.sourceById.get(state.selected?.sourceId);
      revealPath(source?.path || state.selected?.path);
    });
    els.openMedia.addEventListener('click', () => {
      const first = state.selected?.mediaIds?.[0];
      const media = state.mediaById.get(first);
      revealPath(media?.path);
    });

    init().catch(err => {
      els.rawText.textContent = `Failed to load index: ${err}`;
    });
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write(f"{self.log_date_time_string()} {fmt % args}\n")

    def send_json(self, payload: Any, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_text(self, text: str, content_type: str = "text/html; charset=utf-8") -> None:
        data = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_HEAD(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        data = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/":
            self.send_text(HTML_PAGE)
        elif parsed.path == "/api/index":
            self.send_json(INDEX.to_json())
        elif parsed.path == "/api/raw":
            chunk_id = (query.get("chunk") or [""])[0]
            chunk = INDEX.chunks.get(chunk_id)
            if not chunk:
                self.send_json({"error": "unknown chunk"}, HTTPStatus.NOT_FOUND)
                return
            self.send_json({"chunk": chunk_id, "raw": raw_for_chunk(chunk)})
        elif parsed.path == "/api/reveal":
            path_text = (query.get("path") or [""])[0]
            path = Path(path_text).expanduser()
            if not path.exists() or not allowed_path(path):
                self.send_json({"ok": False, "error": "path not allowed or missing"}, HTTPStatus.BAD_REQUEST)
                return
            try:
                subprocess.Popen(["open", "-R", str(path)])
            except OSError as exc:
                self.send_json({"ok": False, "error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self.send_json({"ok": True})
        elif parsed.path == "/media":
            media_id = (query.get("id") or [""])[0]
            media = INDEX.media.get(media_id)
            if not media or not media.path.exists() or not allowed_path(media.path):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            self.send_file(media.path)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    def send_file(self, path: Path) -> None:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            size = path.stat().st_size
            fh = path.open("rb")
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        with fh:
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(size))
            self.end_headers()
            while True:
                chunk = fh.read(1024 * 1024)
                if not chunk:
                    break
                self.wfile.write(chunk)


def open_finder_targets() -> None:
    targets = [
        Z2H_BASE / f"day-{datetime.now().strftime('%Y-%m-%d')}",
        DAYTRACKER_BASE / "captures",
        SCREENPIPE_BASE / "data",
    ]
    for target in targets:
        if target.exists():
            subprocess.Popen(["open", str(target)])


def bind_server(host: str, port: int) -> tuple[ThreadingHTTPServer, int]:
    for candidate in range(port, port + 50):
        try:
            return ThreadingHTTPServer((host, candidate), Handler), candidate
        except OSError as exc:
            if exc.errno not in {48, 98}:
                raise
    raise OSError(f"Could not bind any port in range {port}-{port + 49}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve a local capture forensics viewer.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the viewer in the default browser.")
    parser.add_argument("--open-folders", action="store_true", help="Open capture output folders in Finder.")
    args = parser.parse_args(argv)

    if args.open_folders:
        open_finder_targets()

    server, actual_port = bind_server(args.host, args.port)
    url = f"http://{args.host}:{actual_port}/"
    print(f"Capture viewer: {url}", flush=True)
    print(f"Indexed {len(INDEX.sources)} sources, {len(INDEX.chunks)} chunks, {len(INDEX.media)} media files.", flush=True)
    if args.open:
        time.sleep(0.2)
        subprocess.Popen(["open", url])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping capture viewer.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
