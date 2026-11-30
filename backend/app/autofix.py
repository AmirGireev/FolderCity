# Verified auto-fix: the AI proposes a patch, a temporary copy is checked, and only a patch that passes is shown.
from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from tree_sitter import Node

from .ai.assistant import AssistantError
from .ai.fix_patch import NoSafePatch, Patch, request_patch
from .ai.llm import LLM
from .analysis.findings import find_findings
from .analysis.parsing import JAVASCRIPT_FAMILY, language_of, parse
from .fix_context import build_context
from .models import Finding

MAX_CONTENT_CHARS = 1_000_000
MAX_PATH_CHARS = 300


class FixInputError(AssistantError):
    status_code = 422


class FixNotConfigured(AssistantError):
    status_code = 503


@dataclass(frozen=True)
class FixResult:
    ok: bool
    reason: str
    start_line: int = 0
    end_line: int = 0
    replacement: str = ""
    explanation: str = ""
    diff: str = ""
    before: str = ""
    after: str = ""


MIN_KEPT_SHARE = 0.5
STRING_LITERAL = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")
IDENTIFIER = re.compile(r"[A-Za-z_]\w*")


FIXABLE_STYLE_RULES = {"F401", "F811", "F821", "F841", "B006", "B007", "B904"}
REMOVAL_RULES = {"F401", "F811", "F841"}
UNDEFINED_NAME = re.compile(r"`(\w+)`")


def is_security_rule(rule: str) -> bool:
    return rule.startswith("S") or rule.startswith("FC")


def is_fixable_rule(rule: str) -> bool:
    return is_security_rule(rule) or rule in FIXABLE_STYLE_RULES


def _identifiers(text: str) -> set[str]:
    return set(IDENTIFIER.findall(STRING_LITERAL.sub('""', text)))


def discards_the_code(old: str, new: str) -> bool:
    if new.strip() == "":
        return True
    old_names = _identifiers(old)
    if not old_names:
        return False
    return len(old_names & _identifiers(new)) / len(old_names) < MIN_KEPT_SHARE


def supports_fix(path: str) -> bool:
    language = language_of(path)
    return language == "python" or language in JAVASCRIPT_FAMILY


def count_syntax_errors(path: str, content: str) -> int:
    language = language_of(path)
    if language is None:
        return 0
    root, _ = parse(language, content)
    count = 0
    stack: list[Node] = [root]
    while stack:
        node = stack.pop()
        if node.type == "ERROR" or node.is_missing:
            count += 1
        stack.extend(node.children)
    return count


def _signature(findings: list[Finding]) -> Counter[tuple[str, str]]:
    return Counter((f.rule, f.message) for f in findings)


def verify_patch(path: str, before: str, after: str, target: Finding) -> Optional[str]:
    if after == before:
        return "The patch does not change anything."
    errors_before = count_syntax_errors(path, before)
    errors_after = count_syntax_errors(path, after)
    if errors_after > errors_before:
        return "The patched code has syntax errors."
    before_findings = _signature(find_findings({path: before}))
    after_findings = _signature(find_findings({path: after}))
    target_key = (target.rule, target.message)
    expected = before_findings.copy()
    expected[target_key] -= 1
    if after_findings[target_key] >= before_findings[target_key]:
        return "The finding is still there after the patch."
    new = after_findings - expected
    if new:
        rule = sorted(new)[0][0]
        return f"The patch causes a new finding ({rule})."
    return None


SIMPLE_IMPORT = re.compile(r"^import\s+[\w.]+(\s+as\s+\w+)?\s*$")


def drop_unused_imports(path: str, before: str, after: str) -> str:
    known = _signature(find_findings({path: before}))
    new = [f for f in find_findings({path: after}) if f.rule == "F401" and (f.rule, f.message) not in known]
    lines = after.split("\n")
    for finding in sorted(new, key=lambda item: item.line, reverse=True):
        if 1 <= finding.line <= len(lines) and SIMPLE_IMPORT.match(lines[finding.line - 1]):
            del lines[finding.line - 1]
    return "\n".join(lines)


def make_diff(path: str, before: str, after: str) -> str:
    diff = difflib.unified_diff(
        before.splitlines(), after.splitlines(), fromfile=f"a/{path}", tofile=f"b/{path}", lineterm="", n=3
    )
    return "\n".join(diff)


def apply_patch(content: str, patch: Patch, import_line: int = 0) -> str:
    lines = content.split("\n")
    replacement = patch.replacement.split("\n") if patch.replacement != "" else []
    result = lines[: patch.start_line - 1] + replacement + lines[patch.end_line :]
    if patch.add_import and import_line > 0 and not patch.start_line <= import_line <= patch.end_line:
        removed = patch.end_line - patch.start_line + 1
        index = import_line if import_line < patch.start_line else import_line - removed + len(replacement)
        result.insert(index, patch.add_import)
    return "\n".join(result)


def propose_fix(llm: Optional[LLM], path: str, content: str, rule: str, line: int) -> FixResult:
    if llm is None:
        raise FixNotConfigured("No AI model is set up on the server.")
    if not path or len(path) > MAX_PATH_CHARS or len(content) > MAX_CONTENT_CHARS:
        raise FixInputError("The file is missing or too large.")
    if not supports_fix(path):
        raise FixInputError("Auto-fix works for Python, JavaScript and TypeScript files.")
    if not is_fixable_rule(rule):
        raise FixInputError("Auto-fix is not offered for this kind of finding.")
    content = content.removeprefix("﻿").replace("\r\n", "\n")

    findings = find_findings({path: content})
    target = next((f for f in findings if f.rule == rule and f.line == line), None)
    if target is None:
        raise FixInputError("That finding does not exist in this file (any more).")

    lines = content.split("\n")
    context = build_context(path, content, line)
    window_start, window_end = context.window_start, context.window_end
    window = lines[window_start - 1 : window_end]
    try:
        patch = request_patch(
            llm, path, target.rule, target.message, line, window_start, window,
            context.imports, context.related, context.import_line > 0,
        )  # fmt: skip
    except NoSafePatch as err:
        return FixResult(False, err.message)

    old_text = "\n".join(lines[patch.start_line - 1 : patch.end_line])
    name = UNDEFINED_NAME.search(target.message)
    if rule == "F821" and name and name.group(1) in old_text and name.group(1) not in patch.replacement:
        return FixResult(False, "The suggestion removes the name instead of defining it.")
    if rule not in REMOVAL_RULES and discards_the_code(old_text, patch.replacement):
        return FixResult(False, "The suggestion only removes or replaces the code instead of fixing the cause.")
    patched = apply_patch(content, patch, context.import_line)
    if language_of(path) == "python":
        patched = drop_unused_imports(path, content, patched)
    problem = verify_patch(path, content, patched, target)
    if problem is not None:
        return FixResult(False, problem)
    return FixResult(
        ok=True,
        reason="",
        start_line=patch.start_line,
        end_line=patch.end_line,
        replacement=patch.replacement,
        explanation=patch.explanation,
        diff=make_diff(path, content, patched),
        before="\n".join(lines[patch.start_line - 1 : patch.end_line]),
        after=patch.replacement,
    )
