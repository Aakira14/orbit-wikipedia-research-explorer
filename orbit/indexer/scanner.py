"""Safe, deterministic discovery and text extraction for supported files."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path

SUPPORTED_EXTENSIONS = {".txt", ".md", ".py", ".json"}
IGNORED_DIRECTORIES = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__",
    ".mypy_cache", ".pytest_cache", "node_modules", "dist", "build",
}


@dataclass(frozen=True, slots=True)
class ScannedDocument:
    path: str
    root_path: str
    title: str
    file_type: str
    content: str
    content_hash: str
    size_bytes: int
    mtime_ns: int
    indexed_at: str


@dataclass(frozen=True, slots=True)
class ScanIssue:
    path: str
    message: str


def discover_files(source: Path):
    """Yield supported regular files without descending into generated folders."""
    if source.is_file():
        if source.suffix.casefold() in SUPPORTED_EXTENSIONS and not source.name.startswith("."):
            yield source
        return

    for current, directory_names, file_names in os.walk(source, topdown=True, followlinks=False):
        current_path = Path(current)
        directory_names[:] = sorted(
            name for name in directory_names
            if name not in IGNORED_DIRECTORIES
            and not name.startswith(".")
            and not (current_path / name).is_symlink()
        )
        for filename in sorted(file_names, key=str.casefold):
            path = current_path / filename
            if path.is_symlink() or filename.startswith("."):
                continue
            if path.suffix.casefold() in SUPPORTED_EXTENSIONS:
                yield path


def scan_source(source: str | Path, max_file_bytes: int = 5 * 1024 * 1024) -> tuple[list[ScannedDocument], list[ScanIssue]]:
    """Read supported documents, returning successful records and per-file issues.

    Files larger than max_file_bytes are skipped. Invalid UTF-8 is replaced rather
    than crashing the whole scan. NUL-containing files are treated as binary.
    """
    raw_source = Path(source).expanduser()
    try:
        resolved_source = raw_source.resolve(strict=True)
    except OSError as exc:
        return [], [ScanIssue(str(raw_source), f"Cannot access source: {exc}")]

    if not resolved_source.exists():
        return [], [ScanIssue(str(resolved_source), "Path does not exist")]
    if not (resolved_source.is_file() or resolved_source.is_dir()):
        return [], [ScanIssue(str(resolved_source), "Source must be a file or directory")]

    root_path = resolved_source.parent if resolved_source.is_file() else resolved_source
    records: list[ScannedDocument] = []
    issues: list[ScanIssue] = []
    candidates = list(discover_files(resolved_source))
    if not candidates:
        issues.append(ScanIssue(str(resolved_source), "No supported files found (.txt, .md, .py, .json)"))

    for path in candidates:
        try:
            stat = path.stat()
            if stat.st_size > max_file_bytes:
                issues.append(ScanIssue(str(path), f"Skipped: file exceeds {max_file_bytes:,} byte limit"))
                continue
            raw = path.read_bytes()
            if b"\x00" in raw:
                issues.append(ScanIssue(str(path), "Skipped: file appears to be binary"))
                continue
            content = raw.decode("utf-8-sig", errors="replace")
            digest = hashlib.sha256(raw).hexdigest()
            records.append(
                ScannedDocument(
                    path=str(path.resolve()),
                    root_path=str(root_path.resolve()),
                    title=path.stem.replace("_", " ").replace("-", " ").strip().title() or path.name,
                    file_type=path.suffix.casefold().lstrip("."),
                    content=content,
                    content_hash=digest,
                    size_bytes=stat.st_size,
                    mtime_ns=stat.st_mtime_ns,
                    indexed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                )
            )
        except (OSError, PermissionError) as exc:
            issues.append(ScanIssue(str(path), f"Could not read file: {exc}"))
    return records, issues
