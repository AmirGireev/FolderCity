# Collects the code that belongs to a finding: the enclosing function, the imports, where used names are defined and some callers.
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .analysis.symbols import extract_symbols

MAX_WINDOW_LINES = 80
FALLBACK_LINES = 12
MAX_IMPORTS = 30
MAX_RELATED = 8
MAX_CALLERS = 3
MAX_LINE_CHARS = 200

STRING_LITERAL = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")
IDENTIFIER = re.compile(r"[A-Za-z_]\w*")
IMPORT_LINE = re.compile(r"^(import\s|from\s+\S+\s+import\s|(const|let|var)\s+[\w{},\s*]+=\s*require\()")
KEYWORDS = {
    "if", "else", "elif", "for", "while", "return", "def", "class", "import", "from", "as", "in", "is", "not", "and", "or",
    "None", "True", "False", "self", "async", "await", "with", "try", "except", "finally", "raise", "lambda", "pass",
    "function", "const", "let", "var", "new", "this", "null", "undefined", "true", "false", "typeof", "of", "throw",
    "yield", "print", "len", "str", "int", "dict", "list", "set", "tuple", "range",
}  # fmt: skip


@dataclass(frozen=True)
class FixContext:
    window_start: int
    window_end: int
    imports: list[tuple[int, str]] = field(default_factory=list)
    related: list[tuple[int, str]] = field(default_factory=list)
    import_line: int = 0


def _clip(text: str) -> str:
    return text.strip()[:MAX_LINE_CHARS]


def _window(path: str, content: str, line: int, total: int) -> tuple[int, int]:
    inside = [
        symbol
        for symbol in extract_symbols(path, content)
        if symbol.kind != "class" and symbol.startLine <= line <= symbol.endLine
    ]
    if not inside:
        return max(1, line - FALLBACK_LINES), min(total, line + FALLBACK_LINES)
    best = min(inside, key=lambda symbol: symbol.endLine - symbol.startLine)
    start, end = best.startLine, best.endLine
    if end - start + 1 > MAX_WINDOW_LINES:
        half = MAX_WINDOW_LINES // 2
        start, end = max(start, line - half), min(end, line + half)
    return start, min(end, total)


def _definition_patterns(name: str) -> list[re.Pattern[str]]:
    escaped = re.escape(name)
    return [
        re.compile(rf"^\s*(async\s+)?(def|class|function)\s+{escaped}\b"),
        re.compile(rf"^\s*(const|let|var)\s+{escaped}\b"),
        re.compile(rf"^\s*(self\.)?{escaped}\s*(:[^=]+)?=(?!=)"),
    ]


def build_context(path: str, content: str, line: int) -> FixContext:
    lines = content.split("\n")
    start, end = _window(path, content, line, len(lines))

    outside = [(number, text) for number, text in enumerate(lines, start=1) if not start <= number <= end]
    imports = [(number, _clip(text)) for number, text in outside if IMPORT_LINE.match(text)][:MAX_IMPORTS]
    single = [number for number, text in imports if not text.rstrip().endswith(("(", "\\", ","))]
    import_line = max(single) if single else 0

    flagged = STRING_LITERAL.sub('""', lines[line - 1])
    names = [name for name in dict.fromkeys(IDENTIFIER.findall(flagged)) if name not in KEYWORDS and len(name) > 1]
    related: list[tuple[int, str]] = []
    seen: set[int] = set()
    for name in names:
        patterns = _definition_patterns(name)
        for number, text in outside:
            if any(pattern.match(text) for pattern in patterns) and number not in seen:
                related.append((number, _clip(text)))
                seen.add(number)
                break

    owner = next(
        (
            symbol
            for symbol in extract_symbols(path, content)
            if symbol.kind != "class" and symbol.startLine <= line <= symbol.endLine and symbol.startLine == start
        ),
        None,
    )
    if owner is not None:
        calls = re.compile(rf"\b{re.escape(owner.name)}\s*\(")
        callers = [(n, t) for n, t in outside if calls.search(t) and not re.match(r"^\s*(async\s+)?(def|function)\b", t)]
        for number, text in callers[:MAX_CALLERS]:
            if number not in seen:
                related.append((number, _clip(text)))
                seen.add(number)

    related.sort()
    return FixContext(start, end, imports, related[:MAX_RELATED], import_line)
