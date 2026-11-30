# Follows request data and page-address data to dangerous JavaScript calls (XSS, commands, files, redirects) inside one file.
from __future__ import annotations

import re

from tree_sitter import Node

from .parsing import parse, text_of
from .rules_model import RuleHit

SERVER_SOURCE = re.compile(r"\b(req|request)\.(query|body|params|headers|cookies)\b")
BROWSER_SOURCE = re.compile(r"\b(location\.(hash|search|href)|document\.(URL|referrer|cookie)|window\.name)\b")
CLEANED = re.compile(r"^\s*(Number|parseInt|parseFloat|encodeURIComponent|encodeURI|escape|escapeHtml|DOMPurify\.sanitize|\w+\.sanitize|path\.basename)\(")
COMMAND_CALLS = {"exec", "execSync", "child_process.exec", "child_process.execSync", "cp.exec", "cp.execSync"}
FILE_CALLS = {
    "fs.readFile", "fs.readFileSync", "fs.createReadStream", "fs.writeFile", "fs.writeFileSync", "fs.unlink", "fs.unlinkSync",
    "fs.promises.readFile", "res.sendFile", "res.download",
}  # fmt: skip
HTML_PROPERTIES = {"innerHTML", "outerHTML"}


def _ordered(root: Node) -> list[Node]:
    result: list[Node] = []
    stack = [root]
    while stack:
        node = stack.pop()
        result.append(node)
        stack.extend(reversed(node.children))
    return result


STRING_LITERAL = re.compile(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"")
TEMPLATE_LITERAL = re.compile(r"`((?:[^`\\]|\\.)*)`", re.DOTALL)
LOCAL_PATH_START = re.compile(r"^\s*(['\"`])/(?!/)")
ROOT_OPTION = re.compile(r"\broot\s*:")


def _code_only(text: str) -> str:
    def template(match: re.Match[str]) -> str:
        return " ".join(re.findall(r"\$\{(.*?)\}", match.group(1)))

    return STRING_LITERAL.sub('""', TEMPLATE_LITERAL.sub(template, text))


class _Names:
    def __init__(self) -> None:
        self.server: set[str] = set()
        self.browser: set[str] = set()

    def kinds(self, text: str) -> tuple[bool, bool]:
        if CLEANED.match(text):
            return False, False
        code = _code_only(text)
        server = bool(SERVER_SOURCE.search(code)) or any(re.search(rf"\b{re.escape(name)}\b", code) for name in self.server)
        browser = bool(BROWSER_SOURCE.search(code)) or any(re.search(rf"\b{re.escape(name)}\b", code) for name in self.browser)
        return server, browser

    def remember(self, name: str, text: str) -> None:
        server, browser = self.kinds(text)
        (self.server.add if server else self.server.discard)(name)
        (self.browser.add if browser else self.browser.discard)(name)


def taint_hits_js(content: str, language: str) -> list[RuleHit]:
    root, source = parse(language, content)
    names = _Names()
    hits: list[RuleHit] = []

    def text(node: Node) -> str:
        return text_of(node, source)

    def add(rule: str, node: Node, message: str, severity: str) -> None:
        hits.append(RuleHit(rule, node.start_point[0] + 1, message, severity))

    for node in _ordered(root):
        if node.type == "variable_declarator":
            name, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if name is not None and value is not None and name.type == "identifier":
                names.remember(text(name), text(value))
        elif node.type == "assignment_expression":
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            if left is None or right is None:
                continue
            if left.type == "identifier":
                names.remember(text(left), text(right))
            elif left.type == "member_expression":
                prop = left.child_by_field_name("property")
                if prop is not None and text(prop) in HTML_PROPERTIES and any(names.kinds(text(right))):
                    add("FC014", node, "Data from the page address or a request is written into the page as HTML (cross-site scripting).", "medium")
        elif node.type == "call_expression":
            function = node.child_by_field_name("function")
            arguments = node.child_by_field_name("arguments")
            if function is None or arguments is None:
                continue
            values = list(arguments.named_children)
            name = text(function)
            first = values[0] if values else None
            first_server = first is not None and names.kinds(text(first))[0]
            if name in COMMAND_CALLS and first_server:
                add("FC009", node, "A system command is built from request data. Attackers can run their own commands (command injection).", "high")
            elif name in FILE_CALLS and first_server and not ROOT_OPTION.search(text(arguments)):
                add("FC006", node, "A file path from the request is used to read or change a file. Attackers can reach other files (path traversal).", "high")
            elif name.endswith(".redirect") and first_server and not LOCAL_PATH_START.match(text(first)):
                add("FC007", node, "The user is redirected to an address from the request. This can send people to attacker sites (open redirect).", "medium")
            elif name in ("document.write", "document.writeln") and first is not None and any(names.kinds(text(first))):
                add("FC014", node, "Data from the page address or a request is written into the page as HTML (cross-site scripting).", "medium")
            elif name.endswith("insertAdjacentHTML") and len(values) > 1 and any(names.kinds(text(values[1]))):
                add("FC014", node, "Data from the page address or a request is written into the page as HTML (cross-site scripting).", "medium")
    return hits
