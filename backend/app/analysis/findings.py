# Finds lint and rule findings: Ruff for Python (run on a copy) plus own tree-sitter rules for Python, JavaScript and TypeScript.
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from ..models import Finding
from ..scan.model import ScanFile
from .parsing import language_of
from .rules_security import is_low_priority_path, scan_rules

RUFF_SELECT = "E9,F,B,S"
RUFF_IGNORE = "S101,S603,S607,B008"
RUFF_TIMEOUT_SECONDS = 40
MAX_MESSAGE_CHARS = 300

HIGH_RULES = frozenset({
    "S102", "S105", "S106", "S107", "S301", "S307", "S501", "S506", "S602", "S604", "S605", "S608", "S701",
    "S313", "S314", "S315", "S316", "S317", "S318", "S319", "S320",
    "F822", "F823", "F631", "F632", "F702", "F706", "invalid-syntax", "E902",
})  # fmt: skip
LOW_RULES = frozenset({"F401", "F841", "F811", "S113", "B007", "B905", "S110", "S112", "S104", "F403", "F405", "B904"})

COVERED_BY_RUFF = {
    "FC001": {"S105", "S106", "S107"}, "FC002": {"S102", "S307"}, "FC003": {"S608"}, "FC004": {"S701"},
    "FC009": {"S602", "S604", "S605"},
}  # fmt: skip

CONSTANT_CODE = re.compile(r"\b(eval|exec)\(\s*[rbf]?['\"]")
QUOTED = re.compile(r"[rbf]?(['\"])(.*?)\1")
COMPARISON = re.compile(r"==|!=|\bnot in\b|\bin\b")
NOT_SECRET_NAME = re.compile(r"(field|prefix|name|url|type|param|header|kind|label|source|reason)$", re.IGNORECASE)
SLUG_VALUE = re.compile(r"^[!_\-]*[a-z][a-z_\-]*$")
DESCRIBES_A_FIELD = re.compile(r"password|token|session|reset|field|csrf")
MASK = re.compile(r"^[*xX#.\-]{3,}$")
PLACEHOLDER_VALUE = re.compile(r"(example|your[_ -]|changeme|change_me|placeholder|todo|dummy|<.*>)", re.IGNORECASE)
PASSWORD_WORDS = re.compile(r"pass(word|wd)?|pwd", re.IGNORECASE)
SECURITY_VALUE = re.compile(r"\b\w*(otp|token|pass|secret|key|session|nonce|salt|reset|code)\w*\s*=", re.IGNORECASE)
WEAK_RANDOM_MESSAGE = "Predictable random numbers are used for a security value. Use the `secrets` module instead."


def severity_for(rule: str) -> str:
    if rule in HIGH_RULES:
        return "high"
    if rule in LOW_RULES:
        return "low"
    return "medium"


COMMAND_LINE_TOOL = re.compile(r"^\s*(import click|from click|import argparse|from argparse|import typer|from typer)\b|\bsys\.argv\b", re.MULTILINE)


def adjust_finding(finding: Finding, line_text: str, file_text: str = "") -> Optional[Finding]:
    if finding.rule in ("S602", "S604", "S605") and "possible injection" in finding.message and COMMAND_LINE_TOOL.search(file_text):
        return finding.model_copy(update={"severity": "medium"})
    if finding.rule == "S311":
        if not SECURITY_VALUE.search(line_text):
            return None
        return finding.model_copy(update={"message": WEAK_RANDOM_MESSAGE, "severity": "medium"})
    if finding.rule == "S324":
        if PASSWORD_WORDS.search(line_text):
            severity = "high"
        elif SECURITY_VALUE.search(line_text) or "token" in line_text.lower():
            severity = "medium"
        else:
            severity = "low"
        return finding.model_copy(update={"severity": severity})
    if finding.rule in ("S102", "S307") and CONSTANT_CODE.search(line_text):
        return None
    if finding.rule in ("S102", "S307") and "compile(" in line_text:
        return finding.model_copy(update={"severity": "medium"})
    if finding.rule in ("S105", "S106", "S107"):
        literal = QUOTED.search(line_text)
        value = literal.group(2) if literal else ""
        named = re.search(r'"([^"]+)"', finding.message)
        variable = named.group(1) if named else ""
        looks_like_a_secret = any(
            len(found.group(2)) >= 8 and re.search(r"\d", found.group(2)) and re.search(r"[A-Za-z]", found.group(2))
            for found in QUOTED.finditer(line_text)
        )
        if value and (MASK.match(value) or re.search(r"\s", value)):
            return None
        if COMPARISON.search(line_text) and not looks_like_a_secret:
            return None
        if value and NOT_SECRET_NAME.search(variable):
            return None
        if value and SLUG_VALUE.match(value) and DESCRIBES_A_FIELD.search(value):
            return None
        if value and PLACEHOLDER_VALUE.search(value):
            return finding.model_copy(update={"severity": "low"})
    if finding.rule in ("S308", "S310", "S610", "S611"):
        return finding.model_copy(update={"severity": "low"})
    if finding.rule in ("S602", "S604", "S605") and "seems safe" in finding.message:
        return finding.model_copy(update={"severity": "low"})
    if finding.rule == "S608" and "quote_name(" in line_text:
        return None
    if finding.rule == "S704":
        return finding.model_copy(update={"severity": "low"})
    if finding.rule.startswith("S") and is_low_priority_path(finding.fileId):
        return finding.model_copy(update={"severity": "low"})
    return finding


def _clean(message: str) -> str:
    return " ".join(message.split())[:MAX_MESSAGE_CHARS]


def run_ruff(python_files: dict[str, str]) -> list[Finding]:
    if not python_files:
        return []
    with tempfile.TemporaryDirectory(prefix="foldercity-ruff-") as folder:
        names: dict[str, str] = {}
        for index, (path, content) in enumerate(sorted(python_files.items())):
            name = f"f{index}.py"
            (Path(folder) / name).write_text(content, encoding="utf-8", newline="")
            names[name] = path
        command = [
            sys.executable, "-m", "ruff", "check", "--isolated", "--no-cache", "--output-format", "json",
            "--select", RUFF_SELECT, "--ignore", RUFF_IGNORE, ".",
        ]  # fmt: skip
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=RUFF_TIMEOUT_SECONDS, cwd=folder, shell=False, check=False)
            raw = json.loads(completed.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            return []
    if not isinstance(raw, list):
        return []
    findings: list[Finding] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        path = names.get(Path(str(item.get("filename", ""))).name)
        location = item.get("location") or {}
        rule = item.get("code") or item.get("name")
        row = location.get("row") if isinstance(location, dict) else None
        if path is None or not rule or not isinstance(row, int) or row < 1:
            continue
        if rule == "F401" and path.rsplit("/", 1)[-1] == "__init__.py":
            continue
        findings.append(
            Finding(
                id=f"ruff:{rule}@{path}:{row}", fileId=path, line=row, rule=str(rule),
                message=_clean(str(item.get("message", ""))), severity=severity_for(str(rule)), source="ruff",  # type: ignore[arg-type]
            )
        )
    return findings


def find_findings(files: dict[str, str], use_ruff: bool = True) -> list[Finding]:
    python_files = {p: c for p, c in files.items() if language_of(p) == "python"}
    ruff = run_ruff(python_files) if use_ruff else []
    adjusted = []
    for finding in ruff:
        lines = python_files[finding.fileId].split("\n")
        text = lines[finding.line - 1] if 1 <= finding.line <= len(lines) else ""
        kept = adjust_finding(finding, text, python_files[finding.fileId])
        if kept is not None:
            adjusted.append(kept)
    ruff = adjusted
    covered = {(f.fileId, f.line, f.rule) for f in ruff}
    found: dict[str, Finding] = {f.id: f for f in ruff}
    for path, content in sorted(files.items()):
        for hit in scan_rules(path, content):
            if any((path, hit.line, code) in covered for code in COVERED_BY_RUFF.get(hit.rule, ())):
                continue
            finding = Finding(
                id=f"rules:{hit.rule}@{path}:{hit.line}", fileId=path, line=hit.line, rule=hit.rule,
                message=_clean(hit.message), source="rules",  # type: ignore[arg-type]
                severity="low" if is_low_priority_path(path) else hit.severity,  # type: ignore[arg-type]
            )
            found.setdefault(finding.id, finding)
    return sorted(found.values(), key=lambda f: (f.fileId, f.line, f.rule, f.source))


def findings_for_scan(files: list[ScanFile]) -> list[Finding]:
    return find_findings({f.path: f.content for f in files if f.content is not None})
