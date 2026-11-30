# Own simple rules with tree-sitter: hard-coded secrets, eval/exec, SQL built from strings and disabled template escaping.
from __future__ import annotations

import re
from typing import Optional

from tree_sitter import Node

from .parsing import JAVASCRIPT_FAMILY, language_of, parse, text_of
from .rules_model import RuleHit
from .taint import taint_hits
from .taint_js import taint_hits_js

SECRET_NAME = re.compile(
    r"(pass(word|wd)?|pwd|secret|api[_-]?key|apikey|token|private[_-]?key|access[_-]?key|credential|auth[_-]?key)",
    re.IGNORECASE,
)
NOT_A_SECRET = re.compile(
    r"(url|uri|path|file|name|field|type|header|prefix|endpoint|expires|length|count|id|label|hint|regex|pattern)$",
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(r"(example|your[_ -]|xxx|changeme|change_me|placeholder|todo|dummy|<.*>|\$\{|\{\{|%s|\*\*\*)", re.IGNORECASE)
TOKEN_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"sk_live_[0-9A-Za-z]{16,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
]
URL_WITH_PASSWORD = re.compile(r"^\s*[A-Za-z][\w+.-]*://[^\s:/@'\"]+:[^\s@/'\"]+@[^\s'\"]+")
SQL_TEXT = re.compile(
    r"\b(select\b.*\bfrom|insert\s+into|update\b.*\bset|delete\s+from|drop\s+(table|database)|alter\s+table)\b",
    re.IGNORECASE | re.DOTALL,
)
SQL_CALLS = frozenset({"execute", "executemany", "executescript", "query", "raw", "exec", "queryRaw", "executeRaw", "$queryRawUnsafe", "$executeRawUnsafe"})
MIN_SECRET_LENGTH = 6


def is_test_path(path: str) -> bool:
    lowered = path.lower()
    name = lowered.rsplit("/", 1)[-1]
    return "/test" in "/" + lowered or name.startswith("test_") or ".test." in name or ".spec." in name or "__tests__" in lowered


SAMPLE_FOLDERS = {"example", "examples", "sample", "samples", "demo", "demos", "fixtures", "docs"}


def is_low_priority_path(path: str) -> bool:
    folders = path.lower().split("/")[:-1]
    return is_test_path(path) or any(folder in SAMPLE_FOLDERS for folder in folders)


def _line(node: Node) -> int:
    return node.start_point[0] + 1


def _string_parts(node: Node, source: bytes, language: str) -> Optional[tuple[str, bool]]:
    if language == "python":
        if node.type != "string":
            return None
        has_interpolation = any(c.type == "interpolation" for c in node.children)
        return "".join(text_of(c, source) for c in node.children if c.type == "string_content"), has_interpolation
    if node.type == "string":
        return "".join(text_of(c, source) for c in node.children if c.type == "string_fragment"), False
    if node.type == "template_string":
        has_substitution = any(c.type == "template_substitution" for c in node.children)
        return "".join(text_of(c, source) for c in node.children if c.type == "string_fragment"), has_substitution
    return None


def _target_name(node: Optional[Node], source: bytes, language: str) -> Optional[str]:
    if node is None:
        return None
    if node.type in ("identifier", "property_identifier", "shorthand_property_identifier"):
        return text_of(node, source)
    if node.type == "attribute":
        attribute = node.child_by_field_name("attribute")
        return text_of(attribute, source) if attribute is not None else None
    if node.type == "member_expression":
        prop = node.child_by_field_name("property")
        return text_of(prop, source) if prop is not None else None
    if node.type in ("subscript", "subscript_expression"):
        key = node.child_by_field_name("subscript") or node.child_by_field_name("index")
        parts = _string_parts(key, source, language) if key is not None else None
        return parts[0] if parts is not None and not parts[1] else None
    parts = _string_parts(node, source, language)
    return parts[0] if parts is not None and not parts[1] else None


def _looks_secret(name: str, value: str) -> bool:
    if not SECRET_NAME.search(name) or NOT_A_SECRET.search(name):
        return False
    stripped = value.strip()
    if re.search(r"\s", stripped) or stripped.lower().replace("_", "") == name.lower().replace("_", ""):
        return False
    if re.fullmatch(r"[!_\-]*[a-z][a-z_\-]*", stripped) and re.search(r"password|token|session|reset|field|csrf", stripped):
        return False
    return len(stripped) >= MIN_SECRET_LENGTH and not PLACEHOLDER.search(stripped)


def _secret_hits(node: Node, source: bytes, language: str, severity: str) -> list[RuleHit]:
    pairs: list[tuple[Optional[Node], Optional[Node]]] = []
    if node.type == "assignment" and language == "python":
        pairs.append((node.child_by_field_name("left"), node.child_by_field_name("right")))
    elif node.type == "keyword_argument":
        pairs.append((node.child_by_field_name("name"), node.child_by_field_name("value")))
    elif node.type == "pair":
        pairs.append((node.child_by_field_name("key"), node.child_by_field_name("value")))
    elif node.type == "variable_declarator":
        pairs.append((node.child_by_field_name("name"), node.child_by_field_name("value")))
    elif node.type == "assignment_expression":
        pairs.append((node.child_by_field_name("left"), node.child_by_field_name("right")))
    hits = []
    for target, value in pairs:
        name = _target_name(target, source, language)
        parts = _string_parts(value, source, language) if value is not None else None
        if name and parts is not None and not parts[1] and _looks_secret(name, parts[0]):
            hits.append(
                RuleHit("FC001", _line(node), f"A value for '{name}' is written directly in the code. Use an environment variable or a secret store.", severity)
            )
    return hits


def _token_hit(node: Node, source: bytes, language: str) -> Optional[RuleHit]:
    parts = _string_parts(node, source, language)
    if parts is None or parts[1]:
        return None
    if any(pattern.search(parts[0]) for pattern in TOKEN_PATTERNS):
        return RuleHit("FC001", _line(node), "A text that looks like an API key or private key is written directly in the code.", "high")
    link = URL_WITH_PASSWORD.match(parts[0])
    if link is not None and not PLACEHOLDER.search(link.group(0)):
        return RuleHit("FC001", _line(node), "A web or database address with a user name and password is written directly in the code.", "high")
    return None


def _call_name(node: Node, source: bytes) -> Optional[str]:
    function = node.child_by_field_name("function")
    if function is None:
        return None
    if function.type == "identifier":
        return text_of(function, source)
    if function.type == "attribute":
        attribute = function.child_by_field_name("attribute")
        return text_of(attribute, source) if attribute is not None else None
    if function.type == "member_expression":
        prop = function.child_by_field_name("property")
        return text_of(prop, source) if prop is not None else None
    return None


def _first_argument(node: Node) -> Optional[Node]:
    arguments = node.child_by_field_name("arguments")
    if arguments is None:
        return None
    return next((c for c in arguments.named_children if c.type != "comment"), None)


def _leaves(node: Node, source: bytes) -> list[Node]:
    if node.type in ("binary_operator", "binary_expression"):
        operator = node.child_by_field_name("operator")
        if operator is not None and text_of(operator, source) in ("+", "%"):
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            return (_leaves(left, source) if left else []) + (_leaves(right, source) if right else [])
    if node.type == "parenthesized_expression":
        inner = next(iter(node.named_children), None)
        return _leaves(inner, source) if inner is not None else [node]
    return [node]


def _is_dynamic_sql(argument: Node, source: bytes, language: str) -> bool:
    parts = _string_parts(argument, source, language)
    if parts is not None:
        return parts[1] and SQL_TEXT.search(parts[0]) is not None
    if argument.type == "call" and language == "python":
        function = argument.child_by_field_name("function")
        if function is not None and function.type == "attribute":
            attribute, owner = function.child_by_field_name("attribute"), function.child_by_field_name("object")
            if attribute is not None and text_of(attribute, source) == "format" and owner is not None:
                owner_parts = _string_parts(owner, source, language)
                return owner_parts is not None and SQL_TEXT.search(owner_parts[0]) is not None
        return False
    leaves = _leaves(argument, source)
    if len(leaves) < 2:
        return False
    literal_with_sql = False
    dynamic = False
    for leaf in leaves:
        leaf_parts = _string_parts(leaf, source, language)
        if leaf_parts is None:
            dynamic = True
        elif SQL_TEXT.search(leaf_parts[0]) or leaf_parts[1]:
            literal_with_sql = literal_with_sql or SQL_TEXT.search(leaf_parts[0]) is not None
            dynamic = dynamic or leaf_parts[1]
    return literal_with_sql and dynamic


def _call_hits(node: Node, source: bytes, language: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    name = _call_name(node, source)
    argument = _first_argument(node)
    function = node.child_by_field_name("function")
    is_plain = function is not None and function.type == "identifier"
    if name in ("eval", "exec") and is_plain and (language == "python" or name == "eval"):
        parts = _string_parts(argument, source, language) if argument is not None else None
        literal = parts is not None and not parts[1]
        hits.append(
            RuleHit("FC002", _line(node), f"{name}() runs text as code. Avoid it, or limit the input strictly.", "low" if literal else "high")
        )
    elif language != "python" and name == "Function" and is_plain:
        hits.append(RuleHit("FC002", _line(node), "Function() builds code from text. Avoid it.", "high"))
    elif language != "python" and name in ("setTimeout", "setInterval") and is_plain and argument is not None:
        parts = _string_parts(argument, source, language)
        joined_text = argument.type == "binary_expression" and _contains_string(argument, source, language)
        if parts is not None or joined_text:
            hits.append(RuleHit("FC002", _line(node), f"{name}() with a string runs that text as code. Pass a function instead.", "medium"))
    if name in SQL_CALLS and argument is not None and "quote_name(" not in text_of(argument, source) and _is_dynamic_sql(argument, source, language):
        hits.append(RuleHit("FC003", _line(node), "SQL text is built from strings. Use query parameters instead.", "high"))
    return hits


JWT_UNVERIFIED = re.compile(r"verify_signature['\"]?\s*:\s*False|verify\s*=\s*False|algorithms\s*=\s*\[\s*['\"]none['\"]", re.IGNORECASE)


def _jwt_hits(node: Node, source: bytes, language: str) -> list[RuleHit]:
    function = node.child_by_field_name("function")
    if language != "python" or function is None or not text_of(function, source).endswith("jwt.decode"):
        return []
    if JWT_UNVERIFIED.search(text_of(node, source)):
        return [RuleHit("FC013", _line(node), "The signature of this token is not checked. Anyone can forge a token.", "high")]
    return []


def _contains_string(node: Node, source: bytes, language: str) -> bool:
    stack = [node]
    while stack:
        current = stack.pop()
        if _string_parts(current, source, language) is not None:
            return True
        if current.type in ("binary_expression", "parenthesized_expression"):
            stack.extend(current.children)
    return False


def _autoescape_hits(node: Node, source: bytes, language: str) -> list[RuleHit]:
    if language != "python":
        return []
    arguments = node.child_by_field_name("arguments")
    if arguments is None:
        return []
    for child in arguments.children:
        if child.type != "keyword_argument":
            continue
        name, value = child.child_by_field_name("name"), child.child_by_field_name("value")
        if name is not None and value is not None and text_of(name, source) == "autoescape" and text_of(value, source) == "False":
            return [RuleHit("FC004", _line(child), "Template auto-escaping is turned off. This allows cross-site scripting (XSS).", "high")]
    return []


def _python_setting_hits(node: Node, source: bytes) -> list[RuleHit]:
    hits: list[RuleHit] = []
    if node.type == "string" and any(c.type == "interpolation" for c in node.children) and "{{%" in text_of(node, source):
        hits.append(RuleHit("FC008", _line(node), "A template is built from text with values inserted. This can allow template injection.", "high"))
    if node.type == "assignment" and node.parent is not None and node.parent.type == "expression_statement":
        grandparent = node.parent.parent
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if left is not None and right is not None and text_of(right, source) == "True":
            target = text_of(left, source).replace("'", '"').replace(" ", "")
            at_top = grandparent is not None and grandparent.type == "module"
            if (target == "DEBUG" and at_top) or target.endswith('["DEBUG"]') or target.endswith(".debug"):
                hits.append(RuleHit("FC011", _line(node), "Debug mode is turned on. It shows internal details to attackers. Turn it off in production.", "medium"))
    return hits


TEMPLATE_EXTENSIONS = (".html", ".htm", ".jinja", ".jinja2", ".j2")
SAFE_FILTER = re.compile(r"\{\{\s*([^}|]*?)\s*\|\s*safe\s*\}\}")
AUTOESCAPE_OFF = re.compile(r"\{%-?\s*autoescape\s+(off|false)\s*-?%\}", re.IGNORECASE)
TRUSTED_TEMPLATE_VALUES = re.compile(r"^(csrf_token|form(\.[\w.]+)?|block\.super|\w+\.as_p|\w+\.media)$")
USER_INPUT_NAME = re.compile(r"query|search|term|input|username|user_name|comment|message|msg|response|error|param|payload|text|^q$|^name$", re.IGNORECASE)


def template_hits(content: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    for number, text in enumerate(content.split("\n"), start=1):
        if "&lt;" in text:
            continue
        for match in SAFE_FILTER.finditer(text):
            value = match.group(1).strip()
            if not TRUSTED_TEMPLATE_VALUES.match(value):
                severity = "medium" if USER_INPUT_NAME.search(value) else "low"
                hits.append(RuleHit("FC012", number, "The value is shown with the 'safe' filter, so it is not escaped. This allows cross-site scripting (XSS).", severity))
        if AUTOESCAPE_OFF.search(text):
            hits.append(RuleHit("FC012", number, "Escaping is turned off in this template block. This allows cross-site scripting (XSS).", "low"))
    return hits


YAML_SECRET = re.compile(r"^\s*-?\s*([\w.-]*(pass(word|wd)?|pwd|secret|token|api[_-]?key|private[_-]?key)[\w.-]*)\s*:\s*[\"']?([^\s\"'#]{4,})[\"']?\s*(#.*)?$", re.IGNORECASE)


YAML_NOT_SECRET_VALUES = {"null", "none", "true", "false", "write", "read", "none", "inherit", "required", "optional"}


def yaml_hits(content: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    for number, text in enumerate(content.split("\n"), start=1):
        match = YAML_SECRET.match(text)
        if match is None or NOT_A_SECRET.search(match.group(1)) or PLACEHOLDER.search(match.group(4)):
            continue
        if match.group(4).startswith(("$", "!", "&", "*", "{", "[", "|", ">")) or match.group(4).lower() in YAML_NOT_SECRET_VALUES:
            continue
        hits.append(RuleHit("FC001", number, f"A value for '{match.group(1)}' is written directly in this configuration file. Use an environment variable or a secret store.", "medium"))
    return hits


def scan_rules(path: str, content: str) -> list[RuleHit]:
    if path.lower().endswith(TEMPLATE_EXTENSIONS):
        return template_hits(content)
    if path.lower().endswith((".yaml", ".yml")):
        return [] if "/workflows/" in "/" + path.lower() else yaml_hits(content)
    language = language_of(path)
    if language != "python" and language not in JAVASCRIPT_FAMILY:
        return []
    root, source = parse(language, content)
    secret_severity = "low" if is_low_priority_path(path) else "high"
    hits: list[RuleHit] = []
    stack = [root]
    while stack:
        node = stack.pop()
        hits += _secret_hits(node, source, language, secret_severity)
        token = _token_hit(node, source, language)
        if token is not None:
            hits.append(token)
        if language == "python":
            hits += _python_setting_hits(node, source)
        if node.type in ("call", "call_expression"):
            hits += _call_hits(node, source, language)
            hits += _autoescape_hits(node, source, language)
            hits += _jwt_hits(node, source, language)
        elif node.type == "new_expression":
            constructor = node.child_by_field_name("constructor")
            if constructor is not None and text_of(constructor, source) == "Function" and language != "python":
                hits.append(RuleHit("FC002", _line(node), "Function() builds code from text. Avoid it.", "high"))
        stack.extend(node.children)
    if language == "python":
        hits += taint_hits(content)
    else:
        hits += taint_hits_js(content, language)
    unique ={(hit.rule, hit.line, hit.message): hit for hit in hits}
    return sorted(unique.values(), key=lambda hit: (hit.line, hit.rule, hit.message))
