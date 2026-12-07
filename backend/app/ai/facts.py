# Turns the finished analysis of a repo into plain-text facts (size, lines, depth, type, architecture, problems) the assistant can read.
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from posixpath import basename, splitext
from typing import Optional

from .store import RepoInfo

TOP_N = 8
MAX_NAMED_FILES = 6
MAX_NAMED_FOLDERS = 4
MAX_PROBLEMS = 30
MIN_NAME_CHARS = 3
SEVERITY_RANK = {"high": 3, "medium": 2, "low": 1}

PROBLEM_WORDS = re.compile(
    r"\b(problems?|issues?|findings?|lint\w*|rules?|bugs?|vulnerab\w*|security|secure|insecure|unsafe|risks?|"
    r"injection|severity|errors?|warnings?|probleme?|fehler\w*|sicherheit\w*|schwachstelle\w*|unsicher\w*)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Facts:
    text: str
    files: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class _FileRow:
    path: str
    size: int
    lines: Optional[int]

    @property
    def depth(self) -> int:
        return self.path.count("/") + 1

    @property
    def kind(self) -> str:
        return splitext(self.path)[1].lower().lstrip(".") or "none"


@dataclass
class _FolderRow:
    path: str
    files: int = 0
    size: int = 0
    lines: int = 0

    @property
    def depth(self) -> int:
        return self.path.count("/") + 1


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def is_problem_question(question: str) -> bool:
    return PROBLEM_WORDS.search(question) is not None


def _rows(info: RepoInfo) -> list[_FileRow]:
    paths = sorted(set(info.files) | set(info.sizes))
    return [_FileRow(path, info.sizes.get(path, 0), info.files.get(path)) for path in paths]


def _folders(rows: list[_FileRow]) -> dict[str, _FolderRow]:
    folders: dict[str, _FolderRow] = {}
    for row in rows:
        parts = row.path.split("/")[:-1]
        for index in range(1, len(parts) + 1):
            path = "/".join(parts[:index])
            folder = folders.setdefault(path, _FolderRow(path))
            folder.files += 1
            folder.size += row.size
            folder.lines += row.lines or 0
    return folders


def _mentions(question: str, name: str) -> bool:
    return len(name) >= MIN_NAME_CHARS and re.search(rf"(?<![\w.]){re.escape(name)}(?![\w])", question, re.IGNORECASE) is not None


def _named_files(question: str, rows: list[_FileRow]) -> list[_FileRow]:
    lowered = question.lower()
    found = [r for r in rows if r.path.lower() in lowered or _mentions(question, basename(r.path))]
    exact = [r for r in found if r.path.lower() in lowered]
    return (exact or found)[:MAX_NAMED_FILES]


def _named_folders(question: str, folders: dict[str, _FolderRow]) -> list[_FolderRow]:
    found = [f for f in folders.values() if _mentions(question, basename(f.path))]
    found.sort(key=lambda f: (f.depth, f.path))
    return found[:MAX_NAMED_FOLDERS]


def _architecture_by_file(info: RepoInfo) -> dict[str, Counter]:
    result: dict[str, Counter] = {}
    for item in info.architecture:
        result.setdefault(item.fileId, Counter())[item.kind] += 1
    return result


def _problems_by_file(info: RepoInfo) -> dict[str, list]:
    result: dict[str, list] = {}
    for finding in info.findings:
        result.setdefault(finding.fileId, []).append(finding)
    return result


def _worst(findings: list) -> str:
    return max((f.severity for f in findings), key=lambda s: SEVERITY_RANK[s])


def _file_line(row: _FileRow, architecture: dict[str, Counter], problems: dict[str, list]) -> str:
    parts = [f"{row.path}: {human_size(row.size)} ({row.size} bytes)"]
    parts.append(f"{row.lines} lines" if row.lines is not None else "no text lines")
    parts.append(f"depth {row.depth}")
    parts.append(f"type {row.kind}")
    if row.path in architecture:
        parts.append("architecture " + ", ".join(f"{kind} x{count}" for kind, count in sorted(architecture[row.path].items())))
    if row.path in problems:
        parts.append(f"{len(problems[row.path])} possible problems (worst {_worst(problems[row.path])})")
    return " | ".join(parts)


def _folder_line(folder: _FolderRow) -> str:
    return f"{folder.path}/ (folder): {folder.files} files below, {human_size(folder.size)}, {folder.lines} lines, depth {folder.depth}"


def _list_by_kind(label: str, kind: str, rows: list[_FileRow], architecture: dict[str, Counter]) -> Optional[str]:
    paths = [r.path for r in rows if architecture.get(r.path, Counter())[kind] > 0]
    return f"{label}: " + ", ".join(paths[:15]) + (f" (+{len(paths) - 15} more)" if len(paths) > 15 else "") if paths else None


def build_facts(question: str, info: RepoInfo) -> Facts:
    rows = _rows(info)
    if not rows:
        return Facts("")
    folders = _folders(rows)
    architecture = _architecture_by_file(info)
    problems = _problems_by_file(info)
    mentioned: set[str] = set()
    blocks: list[str] = []

    types = Counter(r.kind for r in rows)
    counts = Counter(f.severity for f in info.findings)
    blocks.append(
        f"Repo {info.root_name}: {len(rows)} files, {len(folders)} folders, {human_size(sum(r.size for r in rows))}, "
        f"{sum(r.lines or 0 for r in rows)} lines, deepest level {max(r.depth for r in rows)}. "
        f"File types: {', '.join(f'{kind} x{n}' for kind, n in types.most_common(10))}. "
        f"Possible problems: {len(info.findings)} (high {counts['high']}, medium {counts['medium']}, low {counts['low']})."
    )
    for label, key in (
        ("Largest files by size", lambda r: r.size),
        ("Files with the most lines", lambda r: r.lines or 0),
        ("Deepest files", lambda r: r.depth),
        ("Files with the most possible problems", lambda r: len(problems.get(r.path, []))),
    ):
        if label.endswith("problems") and not info.findings:
            continue
        top = sorted(rows, key=lambda r: (-key(r), r.path))[:TOP_N]
        mentioned.update(r.path for r in top)
        blocks.append(f"{label}:\n" + "\n".join("- " + _file_line(r, architecture, problems) for r in top))
    for label, kind in (("Files with API gates", "api"), ("Files with database access", "database"), ("Files with external services", "external"), ("Files with servers or containers", "server")):
        line = _list_by_kind(label, kind, rows, architecture)
        if line:
            blocks.append(line)
            mentioned.update(r.path for r in rows if architecture.get(r.path, Counter())[kind] > 0)

    named = _named_files(question, rows)
    named_folders = _named_folders(question, folders)
    if named or named_folders:
        mentioned.update(r.path for r in named)
        blocks.append(
            "Files and folders named in the question:\n"
            + "\n".join(["- " + _file_line(r, architecture, problems) for r in named] + ["- " + _folder_line(f) for f in named_folders])
        )

    if info.findings and is_problem_question(question):
        scope = {r.path for r in named}
        chosen = [f for f in info.findings if not scope or f.fileId in scope]
        chosen.sort(key=lambda f: (-SEVERITY_RANK[f.severity], f.fileId, f.line))
        mentioned.update(f.fileId for f in chosen[:MAX_PROBLEMS])
        lines = [f"- {f.fileId}:{f.line} [{f.severity}] {f.rule}: {f.message}" for f in chosen[:MAX_PROBLEMS]]
        blocks.append("Possible problems (from a linter and simple rules, not proven bugs):\n" + ("\n".join(lines) or "none"))

    return Facts("\n".join(blocks), frozenset(p for p in mentioned if p in info.files))
