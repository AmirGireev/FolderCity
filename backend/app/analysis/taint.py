# Follows data from web requests to dangerous calls inside one Python function (SSRF, path traversal, redirects, templates, commands, XSS).
from __future__ import annotations

import re
from typing import Optional

from tree_sitter import Node

from .parsing import parse, text_of
from .rules_model import RuleHit

SOURCE = re.compile(r"^(flask\.)?request\.(args|form|values|json|data|cookies|headers|files|GET|POST|COOKIES|META|body|query_params|get_json|get_data)\b")
CLEANERS = {"int", "float", "bool", "len", "basename", "secure_filename", "quote", "quote_plus", "escape", "abs", "round", "uuid4", "hash"}
PROPAGATING_METHODS = {"strip", "lstrip", "rstrip", "lower", "upper", "title", "capitalize", "format", "replace", "split", "join", "decode", "encode", "get", "read", "getlist", "casefold", "removeprefix", "removesuffix"}
PROPAGATING_FUNCTIONS = {"str", "bytes", "list", "tuple", "os.path.join", "join", "Path", "pathlib.Path", "PurePath", "os.path.abspath", "os.path.normpath"}
HTTP_CALLS = re.compile(r"^(requests|httpx)\.(get|post|put|delete|head|patch|request)$|^(urllib\.request\.)?urlopen$")
FILE_CALLS = {"open", "send_file", "os.remove", "os.unlink", "os.rename", "shutil.rmtree", "shutil.copy", "shutil.move"}
REDIRECT_CALLS = {"redirect", "HttpResponseRedirect", "HttpResponsePermanentRedirect"}
TEMPLATE_CALLS = {"render_template_string", "Template", "jinja2.Template"}
COMMAND_CALLS = {"os.system", "os.popen", "subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output", "subprocess.check_call", "subprocess.getoutput"}
LOCAL_PATH_START = re.compile(r"""^\(?\s*[rbuf]*['"]{1,3}/(?!/)""", re.IGNORECASE)
PATH_METHODS = {"read_text", "read_bytes", "write_text", "write_bytes", "unlink"}
HTML_WRAPPERS = {"Markup", "mark_safe", "HttpResponse", "make_response"}
PATH_TRAVERSAL_MESSAGE = "A file path from the request is used to read or change a file. Attackers can reach other files (path traversal)."


class _Scan:
    def __init__(self, source: bytes) -> None:
        self.source = source
        self.tainted: set[str] = set()
        self.hits: list[RuleHit] = []

    def text(self, node: Node) -> str:
        return text_of(node, self.source)

    # Tracks request data
    def is_tainted(self, node: Optional[Node]) -> bool:
        if node is None:
            return False
        kind = node.type
        if kind in ("attribute", "subscript", "call", "identifier") and SOURCE.match(self.text(node)):
            return True
        if kind == "identifier":
            return self.text(node) in self.tainted
        if kind == "attribute":
            return self.is_tainted(node.child_by_field_name("object"))
        if kind == "subscript":
            return self.is_tainted(node.child_by_field_name("value"))
        if kind == "binary_operator":
            return self.is_tainted(node.child_by_field_name("left")) or self.is_tainted(node.child_by_field_name("right"))
        if kind in ("parenthesized_expression", "concatenated_string", "conditional_expression", "list", "tuple"):
            return any(self.is_tainted(child) for child in node.named_children)
        if kind == "string":
            return any(self.is_tainted(child.child_by_field_name("expression")) for child in node.children if child.type == "interpolation")
        if kind == "call":
            return self._call_is_tainted(node)
        return False

    def _call_is_tainted(self, node: Node) -> bool:
        function = node.child_by_field_name("function")
        arguments = self._arguments(node)
        if function is None:
            return False
        name = self.text(function)
        last = name.rsplit(".", 1)[-1]
        if last in CLEANERS:
            return False
        any_argument = any(self.is_tainted(argument) for argument in arguments)
        if name in PROPAGATING_FUNCTIONS or last in ("str", "bytes"):
            return any_argument
        if function.type == "attribute" and last in PROPAGATING_METHODS:
            return self.is_tainted(function.child_by_field_name("object")) or (last in ("format", "join") and any_argument)
        return False

    def _arguments(self, call: Node) -> list[Node]:
        arguments = call.child_by_field_name("arguments")
        if arguments is None:
            return []
        values: list[Node] = []
        for child in arguments.named_children:
            if child.type == "keyword_argument":
                value = child.child_by_field_name("value")
                if value is not None:
                    values.append(value)
            else:
                values.append(child)
        return values

    def _argument(self, call: Node, keyword: str, position: int = 0) -> Optional[Node]:
        arguments = call.child_by_field_name("arguments")
        if arguments is None:
            return None
        positional = [child for child in arguments.named_children if child.type != "keyword_argument"]
        for child in arguments.named_children:
            if child.type == "keyword_argument":
                name = child.child_by_field_name("name")
                if name is not None and self.text(name) == keyword:
                    return child.child_by_field_name("value")
        return positional[position] if position < len(positional) else None

    def add(self, rule: str, node: Node, message: str, severity: str) -> None:
        self.hits.append(RuleHit(rule, node.start_point[0] + 1, message, severity))

    # Dangerous call sinks
    def check_call(self, node: Node) -> None:
        function = node.child_by_field_name("function")
        if function is None:
            return
        name = self.text(function)
        last = name.rsplit(".", 1)[-1]
        if function.type == "attribute" and last in PATH_METHODS and self.is_tainted(function.child_by_field_name("object")):
            self.add("FC006", node, PATH_TRAVERSAL_MESSAGE, "high")
        if HTTP_CALLS.match(name):
            position = 1 if name.endswith(".request") else 0
            if self.is_tainted(self._argument(node, "url", position)):
                self.add("FC005", node, "The server fetches a web address that comes from the request. Attackers can reach internal systems (SSRF).", "high")
        elif name in FILE_CALLS:
            if self.is_tainted(self._argument(node, "file" if name == "open" else "path")):
                self.add("FC006", node, PATH_TRAVERSAL_MESSAGE, "high")
        elif name in REDIRECT_CALLS:
            target = self._argument(node, "url")
            if self.is_tainted(target) and not LOCAL_PATH_START.match(self.text(target)):
                self.add("FC007", node, "The user is redirected to an address from the request. This can send people to attacker sites (open redirect).", "medium")
        elif name in TEMPLATE_CALLS or last == "from_string":
            if self.is_tainted(self._argument(node, "source")):
                self.add("FC008", node, "A template is built from request data. Attackers can run code in the template (template injection).", "high")
        elif name in COMMAND_CALLS:
            command = self._argument(node, "args")
            as_list = name.startswith("subprocess.") and command is not None and command.type in ("list", "tuple")
            if not as_list and self.is_tainted(command):
                self.add("FC009", node, "A system command is built from request data. Attackers can run their own commands (command injection).", "high")
        elif last in HTML_WRAPPERS:
            if self.is_tainted(self._argument(node, "content")):
                self.add("FC010", node, "Request data is sent back as HTML without escaping (cross-site scripting).", "medium")

    def visit(self, node: Node, root: bool = False) -> None:
        kind = node.type
        if not root and kind in ("function_definition", "lambda", "class_definition"):
            return
        if kind in ("assignment", "augmented_assignment"):
            right = node.child_by_field_name("right")
            left = node.child_by_field_name("left")
            if right is not None:
                self.visit(right)
            if left is not None and left.type == "identifier":
                name = self.text(left)
                if self.is_tainted(right):
                    self.tainted.add(name)
                elif kind == "assignment":
                    self.tainted.discard(name)
            return
        if kind == "for_statement":
            right = node.child_by_field_name("right")
            left = node.child_by_field_name("left")
            if right is not None:
                self.visit(right)
                if left is not None and left.type == "identifier" and self.is_tainted(right):
                    self.tainted.add(self.text(left))
            body = node.child_by_field_name("body")
            if body is not None:
                self.visit(body)
            return
        for child in node.children:
            self.visit(child)
        if kind == "call":
            self.check_call(node)
        elif kind == "return_statement":
            value = node.named_children[0] if node.named_children else None
            if value is not None and value.type in ("string", "binary_operator", "call") and "<" in self.text(value) and self.is_tainted(value):
                self.add("FC010", node, "Request data is put into HTML without escaping (cross-site scripting).", "medium")


# Scan each function
def taint_hits(content: str) -> list[RuleHit]:
    root, source = parse("python", content)
    hits: list[RuleHit] = []
    scopes: list[Node] = [root]
    stack: list[Node] = [root]
    while stack:
        node = stack.pop()
        if node.type == "function_definition":
            scopes.append(node)
        stack.extend(node.children)
    for scope in scopes:
        scan = _Scan(source)
        scan.visit(scope, root=True)
        hits += scan.hits
    return hits
