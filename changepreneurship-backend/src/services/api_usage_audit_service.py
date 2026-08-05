"""Deterministic registered-route to concrete HTTP-caller inventory."""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


TEXT_SUFFIXES = {
    ".cjs",
    ".js",
    ".jsx",
    ".mjs",
    ".ps1",
    ".py",
    ".ts",
    ".tsx",
}
EXCLUDED_PARTS = {
    ".git",
    "__tests__",
    "__pycache__",
    "dist",
    "graphify-out",
    "node_modules",
}
HTTP_METHODS = {"DELETE", "GET", "PATCH", "POST", "PUT"}
RETENTION_MANIFEST = Path("docs/API_RETENTION_MANIFEST.json")
RETIRED_ENDPOINTS = {
    "/api/ai/health",
    "/api/analytics/dashboard/recommendations",
    "/api/dashboard/insights",
    "/api/dashboard/metrics",
    "/api/mvp/mentor-sources/sources",
    "/api/v1/growth-strategy/evaluate",
    "/api/v1/llm/status",
    "/api/v1/progress/dashboard",
}

_DYNAMIC = "<dynamic>"
_PYTHON_HTTP_MODULES = {"httpx", "requests"}
_STRING_TOKEN = r"(?:`(?:\\.|[^`])*`|'(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\")"
_JS_CALL = re.compile(
    rf"(?P<callee>\bfetch|\b(?P<object>[A-Za-z_$][\w$]*)\."
    rf"(?P<operation>request|get|post|put|patch|delete))"
    rf"\s*\(\s*(?P<target>{_STRING_TOKEN})",
    re.IGNORECASE,
)
_CONVERTER_PATTERNS = {
    "float": rf"(?:{re.escape(_DYNAMIC)}|\d+\.\d+)",
    "int": rf"(?:{re.escape(_DYNAMIC)}|\d+)",
    "path": rf"(?:{re.escape(_DYNAMIC)}|[^/][^?#]*)",
    "string": rf"(?:{re.escape(_DYNAMIC)}|[^/?#]+)",
    "uuid": (
        rf"(?:{re.escape(_DYNAMIC)}|"
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
    ),
}


@dataclass(frozen=True)
class CallSite:
    method: str
    target: str
    category: str
    path: str
    line: int


def _scan_roots(repository_root: Path) -> tuple[tuple[str, Path], ...]:
    backend_root = repository_root / "changepreneurship-backend"
    return (
        ("frontend", repository_root / "changepreneurship-enhanced" / "src"),
        ("operator_script", repository_root / "scripts"),
        ("backend_service_or_worker", backend_root / "src"),
    )


def _iter_caller_files(category: str, root: Path):
    if not root.exists():
        return
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if EXCLUDED_PARTS.intersection(path.parts):
            continue
        if re.search(r"\.(?:spec|test)\.[^.]+$", path.name, re.IGNORECASE):
            continue
        if category == "backend_service_or_worker" and "routes" in path.parts:
            continue
        if path == root / "main.py":
            continue
        yield path


def _blank_js_comments(source: str) -> str:
    """Blank JavaScript comments without changing offsets or line numbers."""
    chars = list(source)
    state = "code"
    index = 0
    while index < len(chars):
        current = chars[index]
        following = chars[index + 1] if index + 1 < len(chars) else ""
        if state == "line_comment":
            if current == "\n":
                state = "code"
            else:
                chars[index] = " "
        elif state == "block_comment":
            if current == "*" and following == "/":
                chars[index] = chars[index + 1] = " "
                state = "code"
                index += 1
            elif current != "\n":
                chars[index] = " "
        elif state in {"single", "double", "template"}:
            delimiter = {"single": "'", "double": '"', "template": "`"}[state]
            if current == "\\":
                index += 1
            elif current == delimiter:
                state = "code"
        elif current == "/" and following == "/":
            chars[index] = chars[index + 1] = " "
            state = "line_comment"
            index += 1
        elif current == "/" and following == "*":
            chars[index] = chars[index + 1] = " "
            state = "block_comment"
            index += 1
        elif current == "'":
            state = "single"
        elif current == '"':
            state = "double"
        elif current == "`":
            state = "template"
        index += 1
    return "".join(chars)


def _normalize_target(raw_target: str) -> str | None:
    target = raw_target.strip()
    if len(target) >= 2 and target[0] == target[-1] and target[0] in "'\"`":
        target = target[1:-1]
    target = target.replace("\\/", "/")
    target = re.sub(
        r"\$\{(?:API_BASE_URL|apiService\.getApiBaseUrl\(\))\}",
        "",
        target,
    )
    if target.startswith(("http://", "https://")):
        target = urlsplit(target).path
    if not target.startswith("/"):
        return None
    target = target.split("?", 1)[0].split("#", 1)[0]
    target = re.sub(r"(?<=[^/])\$\{[^}]+\}", "", target)
    target = re.sub(r"\$\{[^}]+\}", _DYNAMIC, target)
    return target or None


def _extract_javascript_calls(
    source: str,
    *,
    category: str,
    relative_path: str,
) -> list[CallSite]:
    cleaned = _blank_js_comments(source)
    code_positions = _javascript_code_positions(cleaned)
    http_receivers = _javascript_http_receivers(
        cleaned,
        relative_path,
        code_positions,
    )
    fetch_is_global = not _javascript_code_match_exists(
        re.compile(
            r"\b(?:class|const|function|let|var)\s+fetch\b|"
            r"\bimport\s+(?:\*\s+as\s+)?fetch\b|"
            r"\bimport\s*\{[^}]*?(?:\bfetch\b(?!\s+as\b)|\bas\s+fetch\b)"
            r"[^}]*\}\s*from|"
            r"\b(?:const|let|var)\s*\{[^}]*\bfetch\b[^}]*\}",
        ),
        cleaned,
        code_positions,
    )
    calls = []
    for match in _JS_CALL.finditer(cleaned):
        if not code_positions[match.start()]:
            continue
        object_name = match.group("object")
        if object_name and object_name not in http_receivers:
            continue
        if not object_name and not fetch_is_global:
            continue
        target = _normalize_target(match.group("target"))
        if target is None:
            continue
        suffix = (match.group("operation") or "fetch").lower()
        if suffix in {method.lower() for method in HTTP_METHODS}:
            methods = {suffix.upper()}
        else:
            tail = _javascript_call_tail(cleaned, match.end())
            has_options, method = _javascript_top_level_method(tail)
            if has_options and method is None:
                continue
            methods = {method or "GET"}
        line = cleaned.count("\n", 0, match.start()) + 1
        for method in sorted(methods):
            calls.append(CallSite(method, target, category, relative_path, line))
    return calls


def _javascript_code_match_exists(
    pattern: re.Pattern[str],
    source: str,
    code_positions: list[bool],
) -> bool:
    return any(code_positions[match.start()] for match in pattern.finditer(source))


def _javascript_http_receivers(
    source: str,
    relative_path: str,
    code_positions: list[bool],
) -> set[str]:
    """Return JavaScript clients proven by an API-service or axios import."""
    receivers = set()
    axios_receivers = set()
    imports = re.compile(
        r"\bimport\s+(?P<binding>[A-Za-z_$][\w$]*)"
        r"(?:\s*,\s*\{[^}]*\})?\s+from\s+"
        r"['\"](?P<module>[^'\"]+)['\"]",
    )
    namespace_imports = re.compile(
        r"\bimport\s+\*\s+as\s+(?P<binding>[A-Za-z_$][\w$]*)\s+"
        r"from\s+['\"](?P<module>[^'\"]+)['\"]",
    )
    for match in (*imports.finditer(source), *namespace_imports.finditer(source)):
        if not code_positions[match.start()]:
            continue
        module = match.group("module")
        if module == "axios" or re.search(
            r"(?:^|/)services/api(?:\.js)?$",
            module,
        ):
            binding = match.group("binding")
            receivers.add(binding)
            if module == "axios":
                axios_receivers.add(binding)
    requires = re.compile(
        r"\b(?:const|let|var)\s+(?P<binding>[A-Za-z_$][\w$]*)\s*=\s*"
        r"require\(\s*['\"]axios['\"]\s*\)",
    )
    for match in requires.finditer(source):
        if code_positions[match.start()]:
            binding = match.group("binding")
            receivers.add(binding)
            axios_receivers.add(binding)

    aliases = re.compile(
        r"\b(?:const|let|var)\s+(?P<binding>[A-Za-z_$][\w$]*)\s*=\s*"
        r"(?P<source>[A-Za-z_$][\w$]*)\s*(?:;|$)",
        re.MULTILINE,
    )
    factories = re.compile(
        r"\b(?:const|let|var)\s+(?P<binding>[A-Za-z_$][\w$]*)\s*=\s*"
        r"(?P<source>[A-Za-z_$][\w$]*)\.create\s*\(",
    )
    changed = True
    while changed:
        changed = False
        for match in aliases.finditer(source):
            if not code_positions[match.start()] or match.group("source") not in receivers:
                continue
            binding = match.group("binding")
            if binding not in receivers:
                receivers.add(binding)
                changed = True
            if match.group("source") in axios_receivers:
                axios_receivers.add(binding)
        for match in factories.finditer(source):
            if (
                not code_positions[match.start()]
                or match.group("source") not in axios_receivers
            ):
                continue
            binding = match.group("binding")
            if binding not in receivers:
                receivers.add(binding)
                changed = True
    if relative_path.replace("\\", "/").endswith(
        "changepreneurship-enhanced/src/services/api.js"
    ) and _javascript_code_match_exists(
        re.compile(r"\bclass\s+ApiService\b"),
        source,
        code_positions,
    ):
        receivers.add("this")
    return receivers


def _javascript_code_positions(source: str) -> list[bool]:
    """Mark positions that are JavaScript code rather than string contents."""
    positions = [True] * len(source)
    state = "code"
    index = 0
    while index < len(source):
        current = source[index]
        if state in {"single", "double", "template"}:
            positions[index] = False
            delimiter = {"single": "'", "double": '"', "template": "`"}[state]
            if current == "\\" and index + 1 < len(source):
                positions[index + 1] = False
                index += 1
            elif current == delimiter:
                state = "code"
        elif current == "'":
            positions[index] = False
            state = "single"
        elif current == '"':
            positions[index] = False
            state = "double"
        elif current == "`":
            positions[index] = False
            state = "template"
        index += 1
    return positions


def _javascript_call_tail(source: str, start: int) -> str:
    """Return only the remainder of the current JavaScript call expression."""
    depth = 1
    state = "code"
    index = start
    while index < len(source):
        current = source[index]
        if state in {"single", "double", "template"}:
            delimiter = {"single": "'", "double": '"', "template": "`"}[state]
            if current == "\\":
                index += 1
            elif current == delimiter:
                state = "code"
        elif current == "'":
            state = "single"
        elif current == '"':
            state = "double"
        elif current == "`":
            state = "template"
        elif current == "(":
            depth += 1
        elif current == ")":
            depth -= 1
            if depth == 0:
                return source[start:index]
        index += 1
    return source[start:]


def _javascript_top_level_method(tail: str) -> tuple[bool, str | None]:
    """Resolve only a top-level method option from a literal options object."""
    index = 0
    while index < len(tail) and tail[index].isspace():
        index += 1
    if index >= len(tail) or tail[index] != ",":
        return False, None
    index += 1
    while index < len(tail) and tail[index].isspace():
        index += 1
    if index >= len(tail) or tail[index] != "{":
        return True, None

    brace_depth = 0
    bracket_depth = 0
    paren_depth = 0
    state = "code"
    entry_start = False
    method = "GET"
    while index < len(tail):
        current = tail[index]
        if state in {"single", "double", "template"}:
            delimiter = {"single": "'", "double": '"', "template": "`"}[state]
            if current == "\\":
                index += 1
            elif current == delimiter:
                state = "code"
        else:
            at_top_level = (
                brace_depth == 1 and bracket_depth == 0 and paren_depth == 0
            )
            if at_top_level and entry_start:
                if current.isspace():
                    index += 1
                    continue
                if tail.startswith("...", index):
                    method = None
                    entry_start = False
                    index += 2
                elif current == "[":
                    method = None
                    entry_start = False
                else:
                    method_match = re.match(
                        r"(?:method\b|['\"]method['\"])\s*(?P<colon>:)?",
                        tail[index:],
                    )
                    accessor_match = re.match(
                        r"(?:async|get|set)\s+method\b",
                        tail[index:],
                    )
                    if method_match:
                        if method_match.group("colon"):
                            value_start = index + method_match.end()
                            value_match = re.match(
                                r"\s*['\"](DELETE|GET|PATCH|POST|PUT)['\"]",
                                tail[value_start:],
                                re.IGNORECASE,
                            )
                            method = (
                                value_match.group(1).upper() if value_match else None
                            )
                        else:
                            method = None
                        entry_start = False
                    elif accessor_match:
                        method = None
                        entry_start = False
                    else:
                        entry_start = False

            if current == "'":
                state = "single"
            elif current == '"':
                state = "double"
            elif current == "`":
                state = "template"
            elif current == "{":
                brace_depth += 1
                if brace_depth == 1:
                    entry_start = True
            elif current == "}":
                if brace_depth == 1 and bracket_depth == 0 and paren_depth == 0:
                    return True, method
                brace_depth -= 1
            elif current == "[":
                bracket_depth += 1
            elif current == "]":
                bracket_depth -= 1
            elif current == "(":
                paren_depth += 1
            elif current == ")":
                paren_depth -= 1
            elif (
                current == ","
                and brace_depth == 1
                and bracket_depth == 0
                and paren_depth == 0
            ):
                entry_start = True
        index += 1
    return True, None


def _python_bindings(tree: ast.AST) -> dict[str, str]:
    bindings = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        value = _resolve_python_target(node.value, bindings)
        if value is None:
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                bindings[target.id] = value
    return bindings


def _resolve_python_target(node: ast.AST | None, bindings: dict[str, str]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return bindings.get(node.id)
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                parts.append(value.value)
            else:
                parts.append(_DYNAMIC)
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _resolve_python_target(node.left, bindings)
        right = _resolve_python_target(node.right, bindings)
        if left is not None and right is not None:
            return left + right
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "format"
    ):
        template = _resolve_python_target(node.func.value, bindings)
        if template is not None:
            return re.sub(r"\{[^}]*\}", _DYNAMIC, template)
    return None


def _extract_python_calls(
    source: str,
    *,
    category: str,
    relative_path: str,
) -> list[CallSite]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    bindings = _python_bindings(tree)
    http_receivers = _python_http_receivers(tree)
    calls = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        receiver = _python_receiver_name(node.func.value)
        if not receiver or not (
            receiver in http_receivers
            or receiver.split(".", 1)[0] in http_receivers
        ):
            continue
        method = node.func.attr.upper()
        target_node = node.args[0] if node.args else None
        if method == "OPEN":
            method_node = next(
                (keyword.value for keyword in node.keywords if keyword.arg == "method"),
                None,
            )
            resolved_method = _resolve_python_target(method_node, bindings)
            method = (resolved_method or "").upper()
        if method not in HTTP_METHODS:
            continue
        target = _normalize_target(_resolve_python_target(target_node, bindings) or "")
        if target is None:
            continue
        calls.append(CallSite(method, target, category, relative_path, node.lineno))
    return calls


def _python_http_receivers(tree: ast.AST) -> set[str]:
    """Return imported HTTP modules and clients created from those modules."""
    receivers = set()
    constructors = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                if root in _PYTHON_HTTP_MODULES:
                    receivers.add(alias.asname or root)
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".", 1)[0]
            if root in _PYTHON_HTTP_MODULES:
                for alias in node.names:
                    if alias.name in {"Client", "AsyncClient", "Session"}:
                        constructors.add(alias.asname or alias.name)

    for node in ast.walk(tree):
        value = None
        targets = []
        if isinstance(node, ast.Assign):
            value = node.value
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            value = node.value
            targets = [node.target]
        elif isinstance(node, ast.withitem):
            value = node.context_expr
            targets = [node.optional_vars] if node.optional_vars is not None else []
        if not isinstance(value, ast.Call):
            continue
        if isinstance(value.func, ast.Attribute):
            constructor_receiver = _python_receiver_name(value.func.value)
            is_http_constructor = (
                value.func.attr in {"Client", "AsyncClient", "Session"}
                and constructor_receiver is not None
                and constructor_receiver.split(".", 1)[0] in receivers
            )
        elif isinstance(value.func, ast.Name):
            is_http_constructor = value.func.id in constructors
        else:
            is_http_constructor = False
        if not is_http_constructor:
            continue
        for target in targets:
            target_name = _python_receiver_name(target)
            if target_name:
                receivers.add(target_name)
    return receivers | constructors


def _python_receiver_name(node: ast.AST) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return _python_receiver_name(node.func.value)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _extract_powershell_calls(
    source: str,
    *,
    category: str,
    relative_path: str,
) -> list[CallSite]:
    cleaned = _blank_powershell_comments(source)
    code_positions = _powershell_code_positions(cleaned)
    calls = []
    command = re.compile(r"Invoke-(?:RestMethod|WebRequest)\b[^\r\n]{0,1200}", re.IGNORECASE)
    target_option = re.compile(
        rf"(?:-Uri|-Url)\s+(?P<target>{_STRING_TOKEN})",
        re.IGNORECASE,
    )
    for match in command.finditer(cleaned):
        if not code_positions[match.start()]:
            continue
        target_match = target_option.search(match.group(0))
        if target_match is None:
            continue
        method_match = re.search(
            r"-Method\s+(DELETE|GET|PATCH|POST|PUT)",
            match.group(0),
            re.IGNORECASE,
        )
        target = _normalize_target(target_match.group("target"))
        if target is None:
            continue
        method = method_match.group(1).upper() if method_match else "GET"
        line = cleaned.count("\n", 0, match.start()) + 1
        calls.append(CallSite(method, target, category, relative_path, line))
    return calls


def _powershell_code_positions(source: str) -> list[bool]:
    """Mark executable PowerShell positions, excluding strings and here-strings."""
    positions = [True] * len(source)
    state = "code"
    index = 0
    while index < len(source):
        current = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if state in {"single", "double"}:
            positions[index] = False
            delimiter = {"single": "'", "double": '"'}[state]
            if current == "`" and index + 1 < len(source):
                positions[index + 1] = False
                index += 1
            elif current == delimiter:
                state = "code"
        elif state in {"here_single", "here_double"}:
            positions[index] = False
            delimiter = "'" if state == "here_single" else '"'
            line_start = source.rfind("\n", 0, index) + 1
            after_marker = source[index + 2 : index + 3]
            if (
                current == delimiter
                and following == "@"
                and source[line_start:index].strip() == ""
                and after_marker in {"", "\r", "\n"}
            ):
                positions[index + 1] = False
                state = "code"
                index += 1
        elif current == "@" and following in {"'", '"'}:
            positions[index] = positions[index + 1] = False
            state = "here_single" if following == "'" else "here_double"
            index += 1
        elif current == "'":
            positions[index] = False
            state = "single"
        elif current == '"':
            positions[index] = False
            state = "double"
        index += 1
    return positions


def _blank_powershell_comments(source: str) -> str:
    """Blank PowerShell line and block comments while preserving offsets."""
    chars = list(source)
    state = "code"
    index = 0
    while index < len(chars):
        current = chars[index]
        following = chars[index + 1] if index + 1 < len(chars) else ""
        if state == "line_comment":
            if current == "\n":
                state = "code"
            else:
                chars[index] = " "
        elif state == "block_comment":
            if current == "#" and following == ">":
                chars[index] = chars[index + 1] = " "
                state = "code"
                index += 1
            elif current != "\n":
                chars[index] = " "
        elif state in {"single", "double"}:
            delimiter = {"single": "'", "double": '"'}[state]
            if current == "`":
                index += 1
            elif current == delimiter:
                state = "code"
        elif current == "<" and following == "#":
            chars[index] = chars[index + 1] = " "
            state = "block_comment"
            index += 1
        elif current == "#":
            chars[index] = " "
            state = "line_comment"
        elif current == "'":
            state = "single"
        elif current == '"':
            state = "double"
        index += 1
    return "".join(chars)


def _extract_call_sites(
    source: str,
    *,
    suffix: str,
    category: str,
    relative_path: str,
) -> list[CallSite]:
    if suffix == ".py":
        return _extract_python_calls(
            source,
            category=category,
            relative_path=relative_path,
        )
    if suffix == ".ps1":
        return _extract_powershell_calls(
            source,
            category=category,
            relative_path=relative_path,
        )
    return _extract_javascript_calls(
        source,
        category=category,
        relative_path=relative_path,
    )


def _route_pattern(rule: str) -> re.Pattern[str]:
    parts = re.split(r"(<[^>]+>)", rule)
    pattern = []
    for part in parts:
        if not part:
            continue
        if not part.startswith("<"):
            pattern.append(re.escape(part))
            continue
        descriptor = part[1:-1]
        converter = descriptor.split(":", 1)[0] if ":" in descriptor else "string"
        pattern.append(_CONVERTER_PATTERNS.get(converter, _CONVERTER_PATTERNS["string"]))
    full = "".join(pattern)
    without_api_prefix = full.removeprefix(re.escape("/api"))
    return re.compile(rf"^(?:{full}|{without_api_prefix})$")


def _manifest_line(source: str, method: str, path: str) -> int:
    method_offset = source.find(f'"method": "{method}"')
    path_offset = source.find(f'"path": "{path}"', max(method_offset, 0))
    offset = path_offset if path_offset >= 0 else max(method_offset, 0)
    return source.count("\n", 0, offset) + 1


def _python_selector_exists(source: str, selector: str) -> bool:
    """Require a selector to resolve to a real Python test function."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    nodes = list(tree.body)
    parts = selector.split("::")
    for index, part in enumerate(parts):
        match = next(
            (
                node
                for node in nodes
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == part
            ),
            None,
        )
        if match is None:
            return False
        if index == len(parts) - 1:
            return isinstance(match, (ast.FunctionDef, ast.AsyncFunctionDef))
        if not isinstance(match, ast.ClassDef):
            return False
        nodes = list(match.body)
    return False


def _load_retention_manifest(repository_root: Path) -> tuple[dict, list[str]]:
    manifest_path = repository_root / RETENTION_MANIFEST
    if not manifest_path.exists():
        return {}, [f"Missing retention manifest: {RETENTION_MANIFEST.as_posix()}"]
    source = manifest_path.read_text(encoding="utf-8")
    try:
        payload = json.loads(source)
    except json.JSONDecodeError as exc:
        return {}, [
            "Invalid retention manifest JSON at "
            f"line {exc.lineno}, column {exc.colno}."
        ]
    if not isinstance(payload, dict):
        return {}, ["Retention manifest root must be an object."]
    errors = []
    if payload.get("schema_version") != 1:
        errors.append("Retention manifest schema_version must be 1.")
    contracts = payload.get("contracts")
    if not isinstance(contracts, list):
        return {}, errors + ["Retention manifest contracts must be a list."]
    entries = {}
    for index, entry in enumerate(contracts):
        if not isinstance(entry, dict):
            errors.append(f"Retention manifest contract {index} must be an object.")
            continue
        method = str(entry.get("method", "")).upper()
        path = str(entry.get("path", ""))
        key = (method, path)
        if method not in HTTP_METHODS or not path.startswith("/api"):
            errors.append(f"Invalid retention key: {method} {path}")
            continue
        if key in entries:
            errors.append(f"Duplicate retention key: {method} {path}")
            continue
        required_strings = (
            "consumer",
            "endpoint",
            "owner",
            "retention_reason",
            "retirement_condition",
            "usage_class",
        )
        missing = [
            field
            for field in required_strings
            if not isinstance(entry.get(field), str) or not entry[field].strip()
        ]
        if missing:
            errors.append(f"{method} {path} is missing: {', '.join(missing)}")
            continue
        if entry["usage_class"] not in {
            "acceptance_only",
            "external_boundary",
            "test_only",
        }:
            errors.append(f"{method} {path} has invalid usage_class.")
            continue
        acceptance = entry.get("acceptance")
        if not isinstance(acceptance, dict):
            errors.append(f"{method} {path} acceptance must be an object.")
            continue
        expected = acceptance.get("expected_statuses", [])
        concrete_path = acceptance.get("concrete_path")
        test_value = acceptance.get("test")
        test_reference = test_value if isinstance(test_value, str) else ""
        test_path, _, test_selector = test_reference.partition("::")
        if (
            not isinstance(concrete_path, str)
            or not concrete_path.startswith("/api")
            or not test_reference
            or not expected
            or any(not isinstance(status, int) or not 100 <= status <= 599 for status in expected)
        ):
            errors.append(f"{method} {path} has invalid acceptance evidence.")
            continue
        test_file = (repository_root / test_path).resolve()
        if not test_file.is_relative_to(repository_root) or not test_file.is_file():
            errors.append(f"{method} {path} acceptance test does not exist: {test_path}")
            continue
        if test_selector:
            test_source = test_file.read_text(encoding="utf-8")
            if not _python_selector_exists(test_source, test_selector):
                errors.append(
                    f"{method} {path} acceptance selector does not exist: "
                    f"{test_reference}"
                )
                continue
        entry = dict(entry)
        entry["manifest_line"] = _manifest_line(source, method, path)
        entries[key] = entry
    return entries, errors


def _runtime_usage_class(categories: set[str]) -> tuple[str, str]:
    if "frontend" in categories:
        return "frontend", "Called by a parsed first-party frontend HTTP call."
    if "backend_service_or_worker" in categories:
        return "internal", "Called by a parsed backend service or worker HTTP call."
    return "operator", "Called by parsed repository operator automation."


def build_api_usage_inventory(app, repository_root: Path) -> dict:
    """Return a deterministic method-aware inventory of every registered API route."""
    repository_root = repository_root.resolve()
    runtime_calls = []
    for category, root in _scan_roots(repository_root):
        for path in _iter_caller_files(category, root):
            relative_path = path.relative_to(repository_root).as_posix()
            source = path.read_text(encoding="utf-8", errors="ignore")
            runtime_calls.extend(
                _extract_call_sites(
                    source,
                    suffix=path.suffix.lower(),
                    category=category,
                    relative_path=relative_path,
                )
            )

    manifest, manifest_errors = _load_retention_manifest(repository_root)
    routes = []
    unresolved_orphans = []
    registered_paths = set()
    registered_keys = set()
    used_manifest_keys = set()
    route_group_count = 0
    for rule in sorted(app.url_map.iter_rules(), key=lambda item: (item.rule, item.endpoint)):
        methods = sorted(set(rule.methods) - {"HEAD", "OPTIONS"})
        if not rule.rule.startswith("/api") or not methods:
            continue
        route_group_count += 1
        registered_paths.add(rule.rule)
        matcher = _route_pattern(rule.rule)
        for method in methods:
            key = (method, rule.rule)
            registered_keys.add(key)
            matching_calls = [
                call
                for call in runtime_calls
                if call.method == method and matcher.fullmatch(call.target)
            ]
            reference_counts = Counter()
            references = []
            for call in sorted(
                matching_calls,
                key=lambda item: (item.category, item.path, item.line),
            ):
                if reference_counts[call.category] >= 3:
                    continue
                references.append(
                    {
                        "category": call.category,
                        "path": call.path,
                        "line": call.line,
                    }
                )
                reference_counts[call.category] += 1

            categories = {reference["category"] for reference in references}
            retention = None
            if references:
                usage_class, retention_reason = _runtime_usage_class(categories)
            else:
                entry = manifest.get(key)
                if entry is None:
                    unresolved_orphans.append(
                        {"endpoint": rule.endpoint, "method": method, "path": rule.rule}
                    )
                    usage_class = "unresolved"
                    retention_reason = ""
                else:
                    used_manifest_keys.add(key)
                    if entry.get("endpoint") != rule.endpoint:
                        manifest_errors.append(
                            f"{method} {rule.rule} endpoint mismatch: "
                            f"{entry.get('endpoint')} != {rule.endpoint}"
                        )
                    concrete_path = entry["acceptance"]["concrete_path"]
                    if not matcher.fullmatch(concrete_path):
                        manifest_errors.append(
                            f"{method} {rule.rule} acceptance path does not match: {concrete_path}"
                        )
                    usage_class = entry["usage_class"]
                    retention_reason = entry["retention_reason"]
                    retention = {
                        "owner": entry["owner"],
                        "consumer": entry["consumer"],
                        "retirement_condition": entry["retirement_condition"],
                        "acceptance": entry["acceptance"],
                    }
                    references.append(
                        {
                            "category": "retention_manifest",
                            "path": RETENTION_MANIFEST.as_posix(),
                            "line": entry["manifest_line"],
                        }
                    )
                    categories.add("retention_manifest")

            routes.append(
                {
                    "endpoint": rule.endpoint,
                    "method": method,
                    "path": rule.rule,
                    "usage_class": usage_class,
                    "caller_categories": sorted(categories),
                    "retention_reason": retention_reason,
                    "retention": retention,
                    "references": references,
                }
            )

    unregistered_manifest_entries = [
        {"method": method, "path": path}
        for method, path in sorted(set(manifest) - registered_keys)
        if manifest[(method, path)]["usage_class"] != "test_only"
    ]
    redundant_manifest_entries = [
        {"method": method, "path": path}
        for method, path in sorted((set(manifest) & registered_keys) - used_manifest_keys)
    ]
    class_counts = Counter(route["usage_class"] for route in routes)
    return {
        "schema_version": 2,
        "route_group_count": route_group_count,
        "route_method_count": len(routes),
        "usage_class_counts": dict(sorted(class_counts.items())),
        "retention_manifest_entry_count": len(manifest),
        "manifest_errors": sorted(set(manifest_errors)),
        "unregistered_manifest_entries": unregistered_manifest_entries,
        "redundant_manifest_entries": redundant_manifest_entries,
        "retired_endpoints": sorted(RETIRED_ENDPOINTS),
        "retired_endpoints_still_registered": sorted(
            RETIRED_ENDPOINTS.intersection(registered_paths)
        ),
        "unresolved_orphans": unresolved_orphans,
        "routes": routes,
    }
