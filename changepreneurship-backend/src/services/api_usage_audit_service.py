"""Deterministic registered-route to concrete HTTP-caller inventory."""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from tree_sitter import Language, Node, Parser
import tree_sitter_javascript
import tree_sitter_typescript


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
TEST_PATH_PARTS = {"test", "tests"}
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
_PS_STRING_TOKEN = r"(?:'(?:''|[^'])*'|\"(?:`.|[^\"])*\")"
_LOCAL_API_HOSTS = {
    "127.0.0.1",
    "::1",
    "backend",
    "backend-e2e",
    "changepreneurship-backend",
    "localhost",
}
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
        if TEST_PATH_PARTS.intersection(part.lower() for part in path.parts):
            continue
        if re.search(r"\.(?:spec|test)\.[^.]+$", path.name, re.IGNORECASE):
            continue
        if path.suffix.lower() == ".py" and re.match(
            r"(?:test_.+|.+_test)\.py$", path.name, re.IGNORECASE
        ):
            continue
        if category == "backend_service_or_worker" and "routes" in path.parts:
            continue
        if path == root / "main.py":
            continue
        yield path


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
        absolute = urlsplit(target)
        if absolute.hostname not in _LOCAL_API_HOSTS:
            return None
        target = absolute.path
    if not target.startswith("/"):
        return None
    target = target.split("?", 1)[0].split("#", 1)[0]
    target = re.sub(r"(?<=[^/])\$\{[^}]+\}", "", target)
    target = re.sub(r"\$\{[^}]+\}", _DYNAMIC, target)
    return target or None


def _base_origin_is_local(raw_base: str) -> bool:
    base = raw_base.strip()
    if len(base) >= 2 and base[0] == base[-1] and base[0] in "'\"`":
        base = base[1:-1]
    base = base.replace("\\/", "/")
    if base.startswith(("http://", "https://")):
        return urlsplit(base).hostname in _LOCAL_API_HOSTS
    base = re.sub(
        r"\$\{(?:API_BASE_URL|apiService\.getApiBaseUrl\(\))\}",
        "",
        base,
    )
    return base == "" or base.startswith("/")


@dataclass
class _JavascriptScope:
    start: int
    end: int
    kind: str
    parent: _JavascriptScope | None = None
    name: str | None = None
    declared: set[str] | None = None
    events: dict[str, list[tuple[int, str]]] | None = None

    def __post_init__(self):
        self.declared = set() if self.declared is None else self.declared
        self.events = {} if self.events is None else self.events


_JS_FUNCTION_TYPES = {
    "arrow_function",
    "function_declaration",
    "function_expression",
    "generator_function",
    "generator_function_declaration",
    "method_definition",
}
_JS_AMBIGUOUS_CONTROL_TYPES = {
    "binary_expression",
    "do_statement",
    "for_in_statement",
    "for_statement",
    "if_statement",
    "switch_statement",
    "ternary_expression",
    "try_statement",
    "while_statement",
}
_JS_IMPLICIT_GLOBALS = {"fetch", "require"}
_JS_ABRUPT_STATEMENT_TYPES = {
    "break_statement",
    "continue_statement",
    "return_statement",
    "throw_statement",
}
_JS_STATEMENT_LIST_TYPES = {
    "program",
    "statement_block",
    "switch_case",
    "switch_default",
}


@lru_cache(maxsize=3)
def _javascript_parser(suffix: str) -> Parser:
    if suffix == ".ts":
        language = Language(tree_sitter_typescript.language_typescript())
    elif suffix == ".tsx":
        language = Language(tree_sitter_typescript.language_tsx())
    else:
        language = Language(tree_sitter_javascript.language())
    return Parser(language)


def _javascript_text(source: bytes, node: Node | None) -> str:
    if node is None:
        return ""
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")


def _javascript_static_boolean(source: bytes, node: Node | None) -> bool | None:
    while node is not None and node.type == "parenthesized_expression":
        node = next(iter(node.named_children), None)
    if node is None:
        return None
    if node.type == "true":
        return True
    if node.type == "false":
        return False
    return None


def _javascript_statement_statically_terminates(node: Node, source: bytes) -> bool:
    if node.type in _JS_ABRUPT_STATEMENT_TYPES:
        return True
    if node.type in _JS_STATEMENT_LIST_TYPES:
        return any(
            _javascript_statement_statically_terminates(child, source)
            for child in node.named_children
        )
    if node.type == "if_statement":
        condition = _javascript_static_boolean(
            source, node.child_by_field_name("condition")
        )
        consequence = node.child_by_field_name("consequence")
        alternative = node.child_by_field_name("alternative")
        if condition is True:
            return bool(
                consequence
                and _javascript_statement_statically_terminates(
                    consequence, source
                )
            )
        if condition is False:
            return bool(
                alternative
                and _javascript_statement_statically_terminates(
                    alternative, source
                )
            )
        return bool(
            consequence
            and alternative
            and _javascript_statement_statically_terminates(consequence, source)
            and _javascript_statement_statically_terminates(alternative, source)
        )
    if node.type == "else_clause":
        branch = next(iter(node.named_children), None)
        return bool(
            branch and _javascript_statement_statically_terminates(branch, source)
        )
    if node.type in {"catch_clause", "finally_clause"}:
        body = node.child_by_field_name("body") or next(
            (
                child
                for child in node.named_children
                if child.type == "statement_block"
            ),
            None,
        )
        return bool(
            body and _javascript_statement_statically_terminates(body, source)
        )
    if node.type == "try_statement":
        finalizer = node.child_by_field_name("finalizer")
        if finalizer is not None and _javascript_statement_statically_terminates(
            finalizer, source
        ):
            return True
        body = node.child_by_field_name("body")
        if body is None or not _javascript_statement_statically_terminates(
            body, source
        ):
            return False
        handler = node.child_by_field_name("handler")
        return handler is None or _javascript_statement_statically_terminates(
            handler, source
        )
    return False


def _javascript_statement_statically_exits_function(node: Node, source: bytes) -> bool:
    if node.type in {"return_statement", "throw_statement"}:
        return True
    if node.type in {"break_statement", "continue_statement"}:
        return False
    if node.type in _JS_STATEMENT_LIST_TYPES:
        for child in node.named_children:
            if _javascript_statement_statically_terminates(child, source):
                return _javascript_statement_statically_exits_function(child, source)
        return False
    if node.type == "if_statement":
        condition = _javascript_static_boolean(
            source, node.child_by_field_name("condition")
        )
        consequence = node.child_by_field_name("consequence")
        alternative = node.child_by_field_name("alternative")
        if condition is True:
            return bool(
                consequence
                and _javascript_statement_statically_exits_function(
                    consequence, source
                )
            )
        if condition is False:
            return bool(
                alternative
                and _javascript_statement_statically_exits_function(
                    alternative, source
                )
            )
        return bool(
            consequence
            and alternative
            and _javascript_statement_statically_exits_function(consequence, source)
            and _javascript_statement_statically_exits_function(alternative, source)
        )
    if node.type == "else_clause":
        branch = next(iter(node.named_children), None)
        return bool(
            branch and _javascript_statement_statically_exits_function(branch, source)
        )
    if node.type in {"catch_clause", "finally_clause"}:
        body = node.child_by_field_name("body") or next(
            (
                child
                for child in node.named_children
                if child.type == "statement_block"
            ),
            None,
        )
        return bool(
            body and _javascript_statement_statically_exits_function(body, source)
        )
    if node.type == "try_statement":
        finalizer = node.child_by_field_name("finalizer")
        if finalizer is not None and _javascript_statement_statically_terminates(
            finalizer, source
        ):
            return _javascript_statement_statically_exits_function(finalizer, source)
        body = node.child_by_field_name("body")
        if body is None or not _javascript_statement_statically_exits_function(
            body, source
        ):
            return False
        handler = node.child_by_field_name("handler")
        return handler is None or _javascript_statement_statically_exits_function(
            handler, source
        )
    return False


def _javascript_is_statically_unreachable(node: Node, source: bytes) -> bool:
    current = node
    crossed_function_boundary = False
    while current.parent is not None:
        parent = current.parent
        if parent.type in _JS_FUNCTION_TYPES:
            crossed_function_boundary = True

        if not crossed_function_boundary and parent.type in _JS_STATEMENT_LIST_TYPES:
            for sibling in parent.named_children:
                if sibling == current:
                    break
                if _javascript_statement_statically_terminates(sibling, source):
                    return True

        if parent.type == "if_statement":
            condition = _javascript_static_boolean(
                source, parent.child_by_field_name("condition")
            )
            consequence = parent.child_by_field_name("consequence")
            alternative = parent.child_by_field_name("alternative")
            if condition is False and _javascript_contains(consequence, current):
                return True
            if condition is True and _javascript_contains(alternative, current):
                return True
        elif parent.type == "while_statement":
            condition = _javascript_static_boolean(
                source, parent.child_by_field_name("condition")
            )
            if condition is False and _javascript_contains(
                parent.child_by_field_name("body"), current
            ):
                return True
        elif parent.type == "for_statement":
            condition = _javascript_static_boolean(
                source, parent.child_by_field_name("condition")
            )
            if condition is False:
                if _javascript_contains(parent.child_by_field_name("body"), current):
                    return True
                if _javascript_contains(
                    parent.child_by_field_name("increment"), current
                ):
                    return True
        elif parent.type == "ternary_expression":
            condition = _javascript_static_boolean(
                source, parent.child_by_field_name("condition")
            )
            consequence = parent.child_by_field_name("consequence")
            alternative = parent.child_by_field_name("alternative")
            if condition is False and _javascript_contains(consequence, current):
                return True
            if condition is True and _javascript_contains(alternative, current):
                return True
        elif parent.type == "binary_expression" and _javascript_contains(
            parent.child_by_field_name("right"), current
        ):
            left = _javascript_static_boolean(
                source, parent.child_by_field_name("left")
            )
            operator = _javascript_text(
                source, parent.child_by_field_name("operator")
            )
            if (operator == "&&" and left is False) or (
                operator == "||" and left is True
            ):
                return True
        current = parent
    return False


def _javascript_nodes(node: Node):
    if node.is_error or node.is_missing:
        return
    yield node
    for child in node.named_children:
        yield from _javascript_nodes(child)


def _javascript_scope_at(scopes: list[_JavascriptScope], position: int):
    candidates = [scope for scope in scopes if scope.start <= position < scope.end]
    return min(candidates, key=lambda scope: (scope.end - scope.start, -scope.start))


def _javascript_root_scope(scope: _JavascriptScope) -> _JavascriptScope:
    while scope.parent is not None:
        scope = scope.parent
    return scope


def _javascript_scope_name(source: bytes, node: Node) -> str | None:
    return _javascript_text(source, node.child_by_field_name("name")) or None


def _javascript_scopes(root: Node, source: bytes) -> list[_JavascriptScope]:
    root_scope = _JavascriptScope(root.start_byte, root.end_byte + 1, "program")
    scopes = [root_scope]

    def visit(node: Node, scope: _JavascriptScope):
        for child in node.named_children:
            child_scope = scope
            if child.type in _JS_FUNCTION_TYPES:
                child_scope = _JavascriptScope(
                    child.start_byte,
                    child.end_byte,
                    "function",
                    scope,
                    _javascript_scope_name(source, child),
                )
                scopes.append(child_scope)
            elif child.type in {"class_declaration", "class"}:
                child_scope = _JavascriptScope(
                    child.start_byte,
                    child.end_byte,
                    "class",
                    scope,
                    _javascript_scope_name(source, child),
                )
                scopes.append(child_scope)
            elif child.type == "catch_clause":
                child_scope = _JavascriptScope(
                    child.start_byte, child.end_byte, "block", scope
                )
                scopes.append(child_scope)
            elif child.type in {"for_statement", "for_in_statement", "switch_body"}:
                child_scope = _JavascriptScope(
                    child.start_byte, child.end_byte, "block", scope
                )
                scopes.append(child_scope)
            elif child.type == "statement_block" and node.type not in (
                _JS_FUNCTION_TYPES | {"catch_clause", "class_declaration", "class"}
            ):
                child_scope = _JavascriptScope(
                    child.start_byte, child.end_byte, "block", scope
                )
                scopes.append(child_scope)
            visit(child, child_scope)

    visit(root, root_scope)
    return scopes


def _javascript_pattern_names(node: Node | None, source: bytes) -> set[str]:
    if node is None:
        return set()
    if node.type in {
        "identifier",
        "shorthand_property_identifier_pattern",
    }:
        return {_javascript_text(source, node)}
    names = set()
    for child in node.named_children:
        if child.type in {"property_identifier", "string"}:
            continue
        names.update(_javascript_pattern_names(child, source))
    return names


def _javascript_import_bindings(node: Node, source: bytes) -> list[tuple[str, bool]]:
    clause = next(
        (child for child in node.named_children if child.type == "import_clause"),
        None,
    )
    if clause is None:
        return []
    bindings = []
    for child in clause.named_children:
        if child.type == "identifier":
            bindings.append((_javascript_text(source, child), True))
        elif child.type == "namespace_import":
            identifier = next(
                (item for item in child.named_children if item.type == "identifier"),
                None,
            )
            if identifier is not None:
                bindings.append((_javascript_text(source, identifier), True))
        elif child.type == "named_imports":
            for specifier in child.named_children:
                local = specifier.child_by_field_name("alias") or specifier.child_by_field_name(
                    "name"
                )
                if local is not None:
                    bindings.append((_javascript_text(source, local), False))
    return bindings


def _javascript_variable_scope(
    node: Node,
    scopes: list[_JavascriptScope],
    source: bytes,
) -> _JavascriptScope:
    scope = _javascript_scope_at(scopes, node.start_byte)
    declaration = node.parent
    if declaration is not None and declaration.type == "variable_declaration":
        prefix = _javascript_text(source, declaration).lstrip()
        if prefix.startswith("var "):
            while scope.parent is not None and scope.kind not in {"function", "program"}:
                scope = scope.parent
    return scope


def _javascript_for_bindings(
    node: Node,
    scopes: list[_JavascriptScope],
    source: bytes,
) -> list[tuple[_JavascriptScope, str, bool]]:
    if node.type != "for_in_statement":
        return []
    target = node.child_by_field_name("left")
    names = _javascript_pattern_names(target, source)
    if not names or target is None:
        return []
    prefix = source[node.start_byte : target.start_byte].decode(
        "utf-8", errors="ignore"
    )
    declaration = re.search(r"\b(?P<kind>const|let|var)\s*$", prefix)
    scope = _javascript_scope_at(scopes, node.start_byte)
    if declaration:
        if declaration.group("kind") == "var":
            while scope.parent is not None and scope.kind not in {"function", "program"}:
                scope = scope.parent
        return [(scope, name, True) for name in names]

    bindings = []
    for name in names:
        declaring_scope = _javascript_declaring_scope(scope, name)
        if declaring_scope is not None:
            bindings.append((declaring_scope, name, False))
        elif name in _JS_IMPLICIT_GLOBALS:
            bindings.append((_javascript_root_scope(scope), name, False))
    return bindings


def _javascript_add_event(
    scope: _JavascriptScope,
    name: str,
    position: int,
    kind: str,
):
    scope.events.setdefault(name, []).append((position, kind))


def _javascript_resolve_binding(
    scope: _JavascriptScope,
    name: str,
    position: int,
) -> str | None:
    current = scope
    root = scope
    deferred_boundary: _JavascriptScope | None = None
    while current is not None:
        root = current
        if name in current.declared:
            all_events = current.events.get(name, [])
            if deferred_boundary is not None:
                local_events = [
                    event
                    for event in all_events
                    if deferred_boundary.start <= event[0] <= position
                ]
                if local_events:
                    return max(
                        reversed(local_events), key=lambda event: event[0]
                    )[1]
                prior_events = [
                    event for event in all_events if event[0] < deferred_boundary.start
                ]
                if not prior_events:
                    return "unknown"
                kind = max(reversed(prior_events), key=lambda event: event[0])[1]
                if any(
                    event[0] >= deferred_boundary.start and event[1] != kind
                    for event in all_events
                ):
                    return "unknown"
                return kind
            events = [event for event in all_events if event[0] <= position]
            return max(
                reversed(events),
                default=(0, "unknown"),
                key=lambda event: event[0],
            )[1]
        if current.kind == "function" and deferred_boundary is None:
            deferred_boundary = current
        current = current.parent
    events = [event for event in root.events.get(name, []) if event[0] <= position]
    if deferred_boundary is not None and any(
        event[0] >= deferred_boundary.start
        for event in root.events.get(name, [])
    ):
        return "unknown"
    if events:
        return max(reversed(events), key=lambda event: event[0])[1]
    return None


def _javascript_declaring_scope(
    scope: _JavascriptScope,
    name: str,
) -> _JavascriptScope | None:
    current = scope
    while current is not None:
        if name in current.declared:
            return current
        current = current.parent
    return None


def _javascript_ambiguous_boundary(
    node: Node,
    binding_scope: _JavascriptScope,
) -> Node | None:
    current = node.parent
    while current is not None:
        if (
            current.start_byte == binding_scope.start
            and current.end_byte == binding_scope.end
        ):
            return None
        if current.type in (_JS_AMBIGUOUS_CONTROL_TYPES | _JS_FUNCTION_TYPES):
            return current
        current = current.parent
    return None


def _javascript_contains(container: Node | None, node: Node) -> bool:
    return bool(
        container is not None
        and container.start_byte <= node.start_byte
        and node.end_byte <= container.end_byte
    )


def _javascript_ambiguous_reset_positions(
    node: Node,
    binding_scope: _JavascriptScope,
) -> set[int]:
    positions = set()
    current = node.parent
    while current is not None:
        if (
            current.start_byte == binding_scope.start
            and current.end_byte == binding_scope.end
        ):
            break
        if current.type in _JS_FUNCTION_TYPES:
            positions.add(current.start_byte)
        elif current.type in {"if_statement", "ternary_expression"}:
            consequence = current.child_by_field_name("consequence")
            alternative = current.child_by_field_name("alternative")
            if alternative is not None and _javascript_contains(consequence, node):
                positions.add(alternative.start_byte)
        elif current.type == "do_statement":
            body = current.child_by_field_name("body")
            positions.add(current.start_byte)
            if body is not None:
                positions.add(body.start_byte)
        elif current.type == "while_statement":
            body = current.child_by_field_name("body")
            positions.add(current.start_byte)
            if body is not None and _javascript_contains(body, node):
                positions.add(body.start_byte)
        elif current.type == "for_statement":
            body = current.child_by_field_name("body")
            initializer = current.child_by_field_name("initializer")
            increment = current.child_by_field_name("increment")
            if not _javascript_contains(initializer, node):
                positions.add(current.start_byte)
            if body is not None and (
                _javascript_contains(body, node) or _javascript_contains(increment, node)
            ):
                positions.add(body.start_byte)
        elif current.type == "for_in_statement":
            body = current.child_by_field_name("body")
            if body is not None and _javascript_contains(body, node):
                positions.add(body.start_byte)
        elif current.type == "try_statement":
            body = current.child_by_field_name("body")
            handler = current.child_by_field_name("handler")
            finalizer = current.child_by_field_name("finalizer")
            if _javascript_contains(body, node):
                if handler is not None:
                    positions.add(handler.start_byte)
                if finalizer is not None:
                    positions.add(finalizer.start_byte)
            elif finalizer is not None and _javascript_contains(handler, node):
                positions.add(finalizer.start_byte)
        elif current.type == "switch_statement":
            body = next(
                (child for child in current.named_children if child.type == "switch_body"),
                None,
            )
            clauses = list(body.named_children) if body is not None else []
            for index, clause in enumerate(clauses):
                if _javascript_contains(clause, node):
                    positions.update(item.start_byte for item in clauses[index + 1 :])
                    break
        current = current.parent
    return positions


def _javascript_add_ambiguity_events(
    scope: _JavascriptScope,
    name: str,
    node: Node,
):
    for position in _javascript_ambiguous_reset_positions(node, scope):
        _javascript_add_event(scope, name, position, "unknown")
    boundary = _javascript_ambiguous_boundary(node, scope)
    if boundary is not None:
        _javascript_add_event(scope, name, boundary.end_byte, "unknown")


def _javascript_terminating_branch_restore_position(
    node: Node,
    binding_scope: _JavascriptScope,
    source: bytes,
) -> int | None:
    boundary = _javascript_ambiguous_boundary(node, binding_scope)
    if boundary is None or boundary.type != "if_statement":
        return None
    consequence = boundary.child_by_field_name("consequence")
    if boundary.child_by_field_name("alternative") is not None:
        return None
    if not _javascript_contains(consequence, node):
        return None
    return (
        boundary.end_byte
        if consequence is not None
        and _javascript_statement_statically_exits_function(consequence, source)
        else None
    )


def _javascript_call_arguments(node: Node) -> list[Node]:
    arguments = node.child_by_field_name("arguments")
    return list(arguments.named_children) if arguments is not None else []


def _javascript_string_value(source: bytes, node: Node | None) -> str | None:
    if node is None or node.type not in {"string", "template_string"}:
        return None
    return _javascript_text(source, node)


def _javascript_client_base_is_local(source: bytes, node: Node) -> bool:
    arguments = _javascript_call_arguments(node)
    if not arguments:
        return True
    config = arguments[0]
    if config.type != "object":
        return False
    local: bool | None = True
    for child in config.named_children:
        if child.type == "spread_element":
            local = None
            continue
        if child.type in {
            "shorthand_property_identifier",
            "shorthand_property_identifier_pattern",
        }:
            if _javascript_text(source, child) == "baseURL":
                local = False
            continue
        if child.type == "method_definition":
            if _javascript_text(source, child.child_by_field_name("name")) == "baseURL":
                local = False
            continue
        if child.type != "pair":
            continue
        key = child.child_by_field_name("key")
        if key is None:
            continue
        if key.type == "computed_property_name":
            local = None
            continue
        if _javascript_text(source, key).strip("'\"") != "baseURL":
            continue
        raw_base = _javascript_string_value(source, child.child_by_field_name("value"))
        if raw_base is None:
            local = False
            continue
        local = _base_origin_is_local(raw_base)
    return local is True


def _javascript_value_kind(
    node: Node | None,
    source: bytes,
    scope: _JavascriptScope,
) -> str:
    if node is None:
        return "unknown"
    if node.type == "identifier":
        return _javascript_resolve_binding(
            scope, _javascript_text(source, node), node.start_byte
        ) or "unknown"
    if node.type != "call_expression":
        return "unknown"
    function = node.child_by_field_name("function")
    if function is not None and function.type == "identifier":
        if _javascript_text(source, function) == "require":
            if _javascript_resolve_binding(scope, "require", node.start_byte) is not None:
                return "unknown"
            arguments = _javascript_call_arguments(node)
            if arguments and _javascript_text(source, arguments[0]).strip("'\"") == "axios":
                return "axios"
    if function is None or function.type != "member_expression":
        return "unknown"
    object_node = function.child_by_field_name("object")
    property_node = function.child_by_field_name("property")
    if object_node is None or object_node.type != "identifier":
        return "unknown"
    if _javascript_text(source, property_node) != "create":
        return "unknown"
    object_kind = _javascript_resolve_binding(
        scope, _javascript_text(source, object_node), object_node.start_byte
    )
    return (
        "http"
        if object_kind == "axios" and _javascript_client_base_is_local(source, node)
        else "unknown"
    )


def _javascript_prepare_bindings(
    root: Node,
    source: bytes,
    scopes: list[_JavascriptScope],
):
    nodes = sorted(_javascript_nodes(root), key=lambda node: (node.start_byte, -node.end_byte))

    for node in nodes:
        scope = _javascript_scope_at(scopes, node.start_byte)
        if node.type == "import_statement":
            for name, _ in _javascript_import_bindings(node, source):
                scope.declared.add(name)
        elif node.type == "variable_declarator":
            target = node.child_by_field_name("name")
            variable_scope = _javascript_variable_scope(node, scopes, source)
            variable_scope.declared.update(_javascript_pattern_names(target, source))
        elif node.type == "for_in_statement":
            for binding_scope, name, should_declare in _javascript_for_bindings(
                node, scopes, source
            ):
                if should_declare:
                    binding_scope.declared.add(name)
        elif node.type in {"function_declaration", "generator_function_declaration"}:
            name = _javascript_scope_name(source, node)
            function_scope = _javascript_scope_at(scopes, node.start_byte)
            if name and function_scope.parent is not None:
                function_scope.parent.declared.add(name)
        elif node.type in {"function_expression", "generator_function"}:
            name = _javascript_scope_name(source, node)
            if name:
                _javascript_scope_at(scopes, node.start_byte).declared.add(name)
        elif node.type == "class_declaration":
            name = _javascript_scope_name(source, node)
            class_scope = _javascript_scope_at(scopes, node.start_byte)
            if name and class_scope.parent is not None:
                class_scope.parent.declared.add(name)

        if node.type in _JS_FUNCTION_TYPES:
            function_scope = _javascript_scope_at(scopes, node.start_byte)
            parameters = node.child_by_field_name("parameters") or node.child_by_field_name(
                "parameter"
            )
            function_scope.declared.update(_javascript_pattern_names(parameters, source))
        elif node.type == "catch_clause":
            parameter = node.child_by_field_name("parameter")
            scope.declared.update(_javascript_pattern_names(parameter, source))

    for node in nodes:
        scope = _javascript_scope_at(scopes, node.start_byte)
        if node.type in {
            "assignment_expression",
            "augmented_assignment_expression",
            "for_in_statement",
            "update_expression",
            "variable_declarator",
        } and _javascript_is_statically_unreachable(node, source):
            continue
        if node.type == "import_statement":
            module = _javascript_text(source, node.child_by_field_name("source")).strip(
                "'\""
            )
            approved = module == "axios" or bool(
                re.search(r"(?:^|/)services/api(?:\.js)?$", module)
            )
            kind = "axios" if module == "axios" else "http"
            for name, supports_http in _javascript_import_bindings(node, source):
                _javascript_add_event(
                    scope,
                    name,
                    scope.start,
                    kind if approved and supports_http else "unknown",
                )
        elif node.type == "variable_declarator":
            target = node.child_by_field_name("name")
            value = node.child_by_field_name("value")
            variable_scope = _javascript_variable_scope(node, scopes, source)
            kind = (
                _javascript_value_kind(value, source, scope)
                if target is not None and target.type == "identifier"
                else "unknown"
            )
            for name in _javascript_pattern_names(target, source):
                _javascript_add_event(variable_scope, name, node.end_byte, kind)
                _javascript_add_ambiguity_events(variable_scope, name, node)
        elif node.type == "for_in_statement":
            for binding_scope, name, _ in _javascript_for_bindings(node, scopes, source):
                _javascript_add_event(binding_scope, name, node.start_byte, "unknown")
        elif node.type in {"assignment_expression", "augmented_assignment_expression"}:
            left = node.child_by_field_name("left")
            for name in _javascript_pattern_names(left, source):
                binding_scope = _javascript_declaring_scope(scope, name)
                if binding_scope is None:
                    if name not in _JS_IMPLICIT_GLOBALS:
                        continue
                    binding_scope = _javascript_root_scope(scope)
                previous_kind = (
                    _javascript_resolve_binding(binding_scope, name, node.start_byte)
                    or "unknown"
                )
                kind = (
                    _javascript_value_kind(
                        node.child_by_field_name("right"), source, scope
                    )
                    if node.type == "assignment_expression"
                    and left is not None
                    and left.type == "identifier"
                    else "unknown"
                )
                _javascript_add_event(binding_scope, name, node.end_byte, kind)
                _javascript_add_ambiguity_events(binding_scope, name, node)
                restore_position = _javascript_terminating_branch_restore_position(
                    node, binding_scope, source
                )
                if restore_position is not None:
                    _javascript_add_event(
                        binding_scope, name, restore_position, previous_kind
                    )
        elif node.type == "update_expression":
            target = next(iter(node.named_children), None)
            for name in _javascript_pattern_names(target, source):
                binding_scope = _javascript_declaring_scope(scope, name)
                if binding_scope is None:
                    if name not in _JS_IMPLICIT_GLOBALS:
                        continue
                    binding_scope = _javascript_root_scope(scope)
                _javascript_add_event(
                    binding_scope, name, node.end_byte, "unknown"
                )
                _javascript_add_ambiguity_events(binding_scope, name, node)
        elif node.type in {
            "function_declaration",
            "generator_function_declaration",
            "class_declaration",
        }:
            name = _javascript_scope_name(source, node)
            own_scope = _javascript_scope_at(scopes, node.start_byte)
            if name and own_scope.parent is not None:
                _javascript_add_event(own_scope.parent, name, own_scope.parent.start, "unknown")

        if node.type in _JS_FUNCTION_TYPES:
            function_scope = _javascript_scope_at(scopes, node.start_byte)
            parameters = node.child_by_field_name("parameters") or node.child_by_field_name(
                "parameter"
            )
            for name in _javascript_pattern_names(parameters, source):
                _javascript_add_event(function_scope, name, function_scope.start, "unknown")
        elif node.type == "catch_clause":
            for name in _javascript_pattern_names(
                node.child_by_field_name("parameter"), source
            ):
                _javascript_add_event(scope, name, scope.start, "unknown")


def _javascript_this_is_api_service(
    scope: _JavascriptScope,
    relative_path: str,
) -> bool:
    if not relative_path.replace("\\", "/").endswith(
        "changepreneurship-enhanced/src/services/api.js"
    ):
        return False
    current = scope
    while current is not None:
        if current.kind == "class" and current.name == "ApiService":
            return True
        current = current.parent
    return False


def _javascript_object_method(
    source: bytes,
    node: Node,
) -> tuple[Node | None, str | None]:
    if node.type != "member_expression":
        return None, None
    object_node = node.child_by_field_name("object")
    property_node = node.child_by_field_name("property")
    if property_node is None or property_node.type not in {
        "identifier",
        "property_identifier",
    }:
        return None, None
    return object_node, _javascript_text(source, property_node)


def _javascript_method_from_options(source: bytes, node: Node | None) -> str | None:
    if node is None:
        return "GET"
    if node.type != "object":
        return None
    method: str | None = "GET"
    for child in node.named_children:
        if child.type == "spread_element":
            method = None
            continue
        if child.type in {
            "shorthand_property_identifier",
            "shorthand_property_identifier_pattern",
        }:
            if _javascript_text(source, child) == "method":
                method = None
            continue
        if child.type == "method_definition":
            if _javascript_text(source, child.child_by_field_name("name")) == "method":
                method = None
            continue
        if child.type != "pair":
            continue
        key = child.child_by_field_name("key")
        if key is None:
            continue
        if key.type == "computed_property_name":
            method = None
            continue
        key_text = _javascript_text(source, key).strip("'\"")
        if key_text != "method":
            continue
        value = _javascript_string_value(source, child.child_by_field_name("value"))
        resolved = value.strip("'\"`").upper() if value is not None else ""
        method = resolved if resolved in HTTP_METHODS else None
    return method


def _extract_javascript_calls(
    source: str,
    *,
    suffix: str,
    category: str,
    relative_path: str,
) -> list[CallSite]:
    source_bytes = source.encode("utf-8")
    tree = _javascript_parser(suffix).parse(source_bytes)
    scopes = _javascript_scopes(tree.root_node, source_bytes)
    _javascript_prepare_bindings(tree.root_node, source_bytes, scopes)
    calls = []
    for node in _javascript_nodes(tree.root_node):
        if node.type != "call_expression":
            continue
        if _javascript_is_statically_unreachable(node, source_bytes):
            continue
        function = node.child_by_field_name("function")
        if function is None:
            continue
        scope = _javascript_scope_at(scopes, node.start_byte)
        operation = None
        if function.type == "identifier" and _javascript_text(
            source_bytes, function
        ) == "fetch":
            if _javascript_resolve_binding(scope, "fetch", node.start_byte) is not None:
                continue
            operation = "fetch"
        else:
            object_node, operation = _javascript_object_method(source_bytes, function)
            if object_node is None or operation not in {
                "delete",
                "get",
                "patch",
                "post",
                "put",
                "request",
            }:
                continue
            if object_node.type == "this":
                if not _javascript_this_is_api_service(scope, relative_path):
                    continue
            elif object_node.type == "identifier":
                kind = _javascript_resolve_binding(
                    scope,
                    _javascript_text(source_bytes, object_node),
                    node.start_byte,
                )
                if kind not in {"axios", "http"}:
                    continue
            else:
                continue
        arguments = _javascript_call_arguments(node)
        target_value = _javascript_string_value(
            source_bytes, arguments[0] if arguments else None
        )
        if target_value is None:
            continue
        target = _normalize_target(target_value)
        if target is None:
            continue
        if operation in {method.lower() for method in HTTP_METHODS}:
            method = operation.upper()
        else:
            method = _javascript_method_from_options(
                source_bytes, arguments[1] if len(arguments) > 1 else None
            )
            if method is None:
                continue
        calls.append(
            CallSite(method, target, category, relative_path, node.start_point[0] + 1)
        )
    return calls


@dataclass(frozen=True)
class _PythonBinding:
    kind: str
    value: str | None = None


@dataclass
class _PythonScope:
    parent: _PythonScope | None = None
    local_names: set[str] | None = None
    values: dict[str, _PythonBinding] | None = None
    kind: str = "module"
    global_names: set[str] | None = None
    nonlocal_names: set[str] | None = None
    write_lines: dict[str, list[int]] | None = None
    capture_line: int | None = None

    def __post_init__(self):
        self.local_names = set() if self.local_names is None else self.local_names
        self.values = {} if self.values is None else self.values
        self.global_names = set() if self.global_names is None else self.global_names
        self.nonlocal_names = set() if self.nonlocal_names is None else self.nonlocal_names
        self.write_lines = {} if self.write_lines is None else self.write_lines

    def _root(self) -> _PythonScope:
        current = self
        while current.parent is not None:
            current = current.parent
        return current

    def _nonlocal_scope(self, name: str) -> _PythonScope | None:
        current = self.parent
        while current is not None:
            if current.kind == "function" and name in current.local_names:
                return current
            current = current.parent
        return None

    def binding_scope(self, name: str) -> _PythonScope:
        return self

    def _resolve_captured(self, name: str, boundary: int) -> _PythonBinding | None:
        if name in self.global_names:
            if name in self.write_lines:
                return None
            root = self._root()
            root_boundary = self.capture_line if self.capture_line is not None else boundary
            return root._resolve_captured(name, root_boundary)
        if name in self.nonlocal_names:
            if name in self.write_lines:
                return None
            if self.parent is None:
                return None
            parent_boundary = self.capture_line if self.capture_line is not None else boundary
            return self.parent._resolve_captured(name, parent_boundary)
        if name in self.values:
            if any(line >= boundary for line in self.write_lines.get(name, [])):
                return None
            return self.values[name]
        if name in self.local_names:
            return None
        if self.parent is None:
            return None
        parent_boundary = self.capture_line if self.capture_line is not None else boundary
        return self.parent._resolve_captured(name, parent_boundary)

    def resolve(self, name: str) -> _PythonBinding | None:
        if name in self.global_names:
            if name in self.values:
                return self.values[name]
            root = self._root()
            return root.values.get(name)
        if name in self.nonlocal_names:
            if name in self.values:
                return self.values[name]
            target = self._nonlocal_scope(name)
            return target.resolve(name) if target is not None else None
        if name in self.values:
            return self.values[name]
        if name in self.local_names:
            return None
        if self.parent is None:
            return None
        if self.capture_line is not None:
            return self.parent._resolve_captured(name, self.capture_line)
        return self.parent.resolve(name)


class _PythonLocalCollector(ast.NodeVisitor):
    def __init__(self, root: ast.AST):
        self.root = root
        self.names = set()
        self.global_names = set()
        self.nonlocal_names = set()

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if node is self.root:
            for statement in node.body:
                self.visit(statement)
        else:
            self.names.add(node.name)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self.visit_FunctionDef(node)

    def visit_Lambda(self, node: ast.Lambda):
        if node is self.root:
            self.visit(node.body)

    def visit_ClassDef(self, node: ast.ClassDef):
        self.names.add(node.name)

    def visit_Name(self, node: ast.Name):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.names.add(node.id)

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self.names.add(alias.asname or alias.name.split(".", 1)[0])

    def visit_ImportFrom(self, node: ast.ImportFrom):
        for alias in node.names:
            self.names.add(alias.asname or alias.name)

    def visit_Global(self, node: ast.Global):
        self.global_names.update(node.names)

    def visit_Nonlocal(self, node: ast.Nonlocal):
        self.nonlocal_names.update(node.names)

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if isinstance(node.name, str):
            self.names.add(node.name)
        if node.type is not None:
            self.visit(node.type)
        for statement in node.body:
            self.visit(statement)

    def visit_Match(self, node: ast.Match):
        self.visit(node.subject)
        for case in node.cases:
            self.names.update(_python_match_pattern_names(case.pattern))
            if case.guard is not None:
                self.visit(case.guard)
            for statement in case.body:
                self.visit(statement)

    def _visit_comprehension(self, node: ast.AST, values: list[ast.AST]):
        for generator in node.generators:
            self.visit(generator.iter)
            for condition in generator.ifs:
                self.visit(condition)
        for value in values:
            self.visit(value)

    def visit_ListComp(self, node: ast.ListComp):
        self._visit_comprehension(node, [node.elt])

    def visit_SetComp(self, node: ast.SetComp):
        self._visit_comprehension(node, [node.elt])

    def visit_GeneratorExp(self, node: ast.GeneratorExp):
        self._visit_comprehension(node, [node.elt])

    def visit_DictComp(self, node: ast.DictComp):
        self._visit_comprehension(node, [node.key, node.value])


def _python_argument_names(arguments: ast.arguments) -> set[str]:
    values = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
    names = {argument.arg for argument in values}
    if arguments.vararg is not None:
        names.add(arguments.vararg.arg)
    if arguments.kwarg is not None:
        names.add(arguments.kwarg.arg)
    return names


def _python_function_scope(
    node: ast.AST,
) -> tuple[set[str], set[str], set[str]]:
    collector = _PythonLocalCollector(node)
    collector.visit(node)
    arguments = node.args if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else None
    names = collector.names | (_python_argument_names(arguments) if arguments else set())
    return (
        names - collector.global_names - collector.nonlocal_names,
        collector.global_names,
        collector.nonlocal_names,
    )


def _python_target_name(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return f"{node.value.id}.{node.attr}"
    return None


def _python_target_names(node: ast.AST | None) -> set[str]:
    if isinstance(node, ast.Name):
        return {node.id}
    if isinstance(node, ast.Starred):
        return _python_target_names(node.value)
    if isinstance(node, (ast.Tuple, ast.List)):
        names = set()
        for item in node.elts:
            names.update(_python_target_names(item))
        return names
    return set()


def _python_match_pattern_names(pattern: ast.pattern) -> set[str]:
    names = set()
    for node in ast.walk(pattern):
        if isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            names.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            names.add(node.rest)
    return names


class _PythonScopeWriteCollector(ast.NodeVisitor):
    def __init__(self, root: ast.AST):
        self.root = root
        self.lines: dict[str, list[int]] = {}

    def _add(self, name: str, node: ast.AST):
        self.lines.setdefault(name, []).append(getattr(node, "lineno", 0))

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if node is self.root:
            for statement in node.body:
                self.visit(statement)
        else:
            self._add(node.name, node)
            for decorator in node.decorator_list:
                self.visit(decorator)
            for default in [*node.args.defaults, *node.args.kw_defaults]:
                if default is not None:
                    self.visit(default)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self.visit_FunctionDef(node)

    def visit_Lambda(self, node: ast.Lambda):
        if node is self.root:
            self.visit(node.body)
        else:
            for default in [*node.args.defaults, *node.args.kw_defaults]:
                if default is not None:
                    self.visit(default)

    def visit_ClassDef(self, node: ast.ClassDef):
        self._add(node.name, node)
        if node is not self.root:
            for item in [*node.decorator_list, *node.bases, *node.keywords]:
                self.visit(item.value if isinstance(item, ast.keyword) else item)

    def visit_Name(self, node: ast.Name):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self._add(node.id, node)

    def visit_Attribute(self, node: ast.Attribute):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            name = _python_target_name(node)
            if name:
                self._add(name, node)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self._add(alias.asname or alias.name.split(".", 1)[0], node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        for alias in node.names:
            self._add(alias.asname or alias.name, node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if isinstance(node.name, str):
            self._add(node.name, node)
        if node.type is not None:
            self.visit(node.type)
        for statement in node.body:
            self.visit(statement)

    def visit_Match(self, node: ast.Match):
        self.visit(node.subject)
        for case in node.cases:
            for name in _python_match_pattern_names(case.pattern):
                self._add(name, case.pattern)
            if case.guard is not None:
                self.visit(case.guard)
            for statement in case.body:
                self.visit(statement)

    def _visit_comprehension(self, node: ast.AST, values: list[ast.AST]):
        for generator in node.generators:
            self.visit(generator.iter)
            for condition in generator.ifs:
                self.visit(condition)
        for value in values:
            self.visit(value)

    def visit_ListComp(self, node: ast.ListComp):
        self._visit_comprehension(node, [node.elt])

    def visit_SetComp(self, node: ast.SetComp):
        self._visit_comprehension(node, [node.elt])

    def visit_GeneratorExp(self, node: ast.GeneratorExp):
        self._visit_comprehension(node, [node.elt])

    def visit_DictComp(self, node: ast.DictComp):
        self._visit_comprehension(node, [node.key, node.value])


def _python_scope_write_lines(root: ast.AST) -> dict[str, list[int]]:
    collector = _PythonScopeWriteCollector(root)
    collector.visit(root)
    return collector.lines


def _python_static_boolean(node: ast.AST) -> bool | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return node.value
    return None


def _python_statements_statically_terminate(statements: list[ast.stmt]) -> bool:
    return any(_python_statement_statically_terminates(item) for item in statements)


def _python_statement_statically_terminates(node: ast.stmt) -> bool:
    if isinstance(node, (ast.Break, ast.Continue, ast.Raise, ast.Return)):
        return True
    if isinstance(node, ast.If):
        condition = _python_static_boolean(node.test)
        if condition is True:
            return _python_statements_statically_terminate(node.body)
        if condition is False:
            return _python_statements_statically_terminate(node.orelse)
        return bool(
            node.orelse
            and _python_statements_statically_terminate(node.body)
            and _python_statements_statically_terminate(node.orelse)
        )
    if isinstance(node, (ast.Try, ast.TryStar)):
        if _python_statements_statically_terminate(node.finalbody):
            return True
        if not _python_statements_statically_terminate(node.body):
            return False
        return not node.handlers or all(
            _python_statements_statically_terminate(handler.body)
            for handler in node.handlers
        )
    return False


def _python_statically_unreachable_call_ids(root: ast.AST) -> set[int]:
    unreachable = set()

    def mark_calls(node: ast.AST):
        unreachable.update(id(item) for item in ast.walk(node) if isinstance(item, ast.Call))

    def visit_node(node: ast.AST):
        if isinstance(node, ast.If):
            visit_node(node.test)
            condition = _python_static_boolean(node.test)
            if condition is True:
                visit_statements(node.body)
                for statement in node.orelse:
                    mark_calls(statement)
            elif condition is False:
                for statement in node.body:
                    mark_calls(statement)
                visit_statements(node.orelse)
            else:
                visit_statements(node.body)
                visit_statements(node.orelse)
            return
        if isinstance(node, ast.While):
            visit_node(node.test)
            condition = _python_static_boolean(node.test)
            if condition is False:
                for statement in node.body:
                    mark_calls(statement)
            else:
                visit_statements(node.body)
            if condition is True:
                for statement in node.orelse:
                    mark_calls(statement)
            else:
                visit_statements(node.orelse)
            return
        if isinstance(node, ast.IfExp):
            visit_node(node.test)
            condition = _python_static_boolean(node.test)
            if condition is True:
                visit_node(node.body)
                mark_calls(node.orelse)
            elif condition is False:
                mark_calls(node.body)
                visit_node(node.orelse)
            else:
                visit_node(node.body)
                visit_node(node.orelse)
            return
        if isinstance(node, ast.BoolOp):
            for index, value in enumerate(node.values):
                visit_node(value)
                condition = _python_static_boolean(value)
                decisive = (
                    isinstance(node.op, ast.And) and condition is False
                ) or (isinstance(node.op, ast.Or) and condition is True)
                if decisive:
                    for remaining in node.values[index + 1 :]:
                        mark_calls(remaining)
                    break
            return
        for _, value in ast.iter_fields(node):
            if isinstance(value, list):
                if value and all(isinstance(item, ast.stmt) for item in value):
                    visit_statements(value)
                else:
                    for item in value:
                        if isinstance(item, ast.AST):
                            visit_node(item)
            elif isinstance(value, ast.AST):
                visit_node(value)

    def visit_statements(statements: list[ast.stmt]):
        terminated = False
        for statement in statements:
            if terminated:
                mark_calls(statement)
                continue
            visit_node(statement)
            if _python_statement_statically_terminates(statement):
                terminated = True

    visit_node(root)
    return unreachable


class _PythonCallExtractor(ast.NodeVisitor):
    def __init__(
        self,
        category: str,
        relative_path: str,
        unreachable_call_ids: set[int],
    ):
        self.category = category
        self.relative_path = relative_path
        self.unreachable_call_ids = unreachable_call_ids
        self.scope = _PythonScope()
        self.calls: list[CallSite] = []
        self._exception_state_traces: list[
            tuple[
                _PythonScope,
                list[tuple[set[str], dict[str, _PythonBinding]]],
            ]
        ] = []
        self._loop_control_state_traces: list[
            tuple[
                _PythonScope,
                list[tuple[set[str], dict[str, _PythonBinding]]],
                list[tuple[set[str], dict[str, _PythonBinding]]],
            ]
        ] = []

    def _record_exception_state(self, target_scope: _PythonScope):
        state = (set(target_scope.local_names), dict(target_scope.values))
        for traced_scope, states in self._exception_state_traces:
            if traced_scope is target_scope:
                states.append(state)

    def _record_loop_control_state(self, *, is_break: bool):
        if not self._loop_control_state_traces:
            return
        traced_scope, break_states, continue_states = self._loop_control_state_traces[-1]
        if traced_scope is not self.scope:
            return
        (break_states if is_break else continue_states).append(self._scope_state())

    def _bind_name(self, name: str, binding: _PythonBinding):
        target_scope = self.scope.binding_scope(name)
        target_scope.local_names.add(name)
        target_scope.values[name] = binding
        self._record_exception_state(target_scope)

    def _delete_name(self, name: str):
        target_scope = self.scope.binding_scope(name)
        target_scope.local_names.add(name)
        target_scope.values[name] = _PythonBinding("unknown")
        self._record_exception_state(target_scope)

    def _scope_state(self) -> tuple[set[str], dict[str, _PythonBinding]]:
        return set(self.scope.local_names), dict(self.scope.values)

    def _restore_scope_state(
        self,
        state: tuple[set[str], dict[str, _PythonBinding]],
    ):
        self.scope.local_names = set(state[0])
        self.scope.values = dict(state[1])

    def _visit_branch(
        self,
        state: tuple[set[str], dict[str, _PythonBinding]],
        statements: list[ast.stmt],
    ) -> tuple[set[str], dict[str, _PythonBinding]]:
        self._restore_scope_state(state)
        for statement in statements:
            self.visit(statement)
        return self._scope_state()

    def _merge_scope_states(
        self,
        states: list[tuple[set[str], dict[str, _PythonBinding]]],
    ) -> tuple[set[str], dict[str, _PythonBinding]]:
        missing = object()
        local_names = set().union(*(state[0] for state in states))
        names = set().union(*(state[1] for state in states))
        values = {}
        for name in names:
            bindings = [state[1].get(name, missing) for state in states]
            if all(binding == bindings[0] for binding in bindings):
                if bindings[0] is not missing:
                    values[name] = bindings[0]
            else:
                values[name] = _PythonBinding("unknown")
        return local_names, values

    def _resolve_string(self, node: ast.AST | None) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            binding = self.scope.resolve(node.id)
            return binding.value if binding and binding.kind == "string" else None
        if isinstance(node, ast.JoinedStr):
            parts = []
            for value in node.values:
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    parts.append(value.value)
                else:
                    parts.append(_DYNAMIC)
            return "".join(parts)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left = self._resolve_string(node.left)
            right = self._resolve_string(node.right)
            if left is not None and right is not None:
                return left + right
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "format"
        ):
            template = self._resolve_string(node.func.value)
            if template is not None:
                return re.sub(r"\{[^}]*\}", _DYNAMIC, template)
        return None

    def _value_binding(self, node: ast.AST | None) -> _PythonBinding:
        string_value = self._resolve_string(node)
        if string_value is not None:
            return _PythonBinding("string", string_value)
        if isinstance(node, ast.Name):
            return self.scope.resolve(node.id) or _PythonBinding("unknown")
        if not isinstance(node, ast.Call):
            return _PythonBinding("unknown")
        if isinstance(node.func, ast.Name):
            binding = self.scope.resolve(node.func.id)
            if binding and binding.kind == "http_constructor":
                return (
                    _PythonBinding("http_client")
                    if self._python_client_base_is_local(node)
                    else _PythonBinding("unknown")
                )
            return _PythonBinding("unknown")
        if not isinstance(node.func, ast.Attribute):
            return _PythonBinding("unknown")
        if node.func.attr not in {"AsyncClient", "Client", "Session"}:
            return _PythonBinding("unknown")
        receiver = self._receiver_binding(node.func.value)
        return (
            _PythonBinding("http_client")
            if receiver
            and receiver.kind == "http_module"
            and self._python_client_base_is_local(node)
            else _PythonBinding("unknown")
        )

    def _python_client_base_is_local(self, node: ast.Call) -> bool:
        base_node = self._keyword(node, "base_url")
        if base_node is None:
            return True
        raw_base = self._resolve_string(base_node)
        if raw_base is None:
            return False
        return _base_origin_is_local(raw_base)

    def _receiver_binding(self, node: ast.AST) -> _PythonBinding | None:
        if isinstance(node, ast.Name):
            return self.scope.resolve(node.id)
        if isinstance(node, ast.Attribute):
            name = _python_target_name(node)
            return self.scope.resolve(name) if name else None
        if isinstance(node, ast.Call):
            binding = self._value_binding(node)
            return binding if binding.kind == "http_client" else None
        return None

    def _bind_target(self, target: ast.AST | None, binding: _PythonBinding):
        name = _python_target_name(target)
        if name:
            if "." in name:
                self.scope.local_names.add(name)
                self.scope.values[name] = binding
                self._record_exception_state(self.scope)
            else:
                self._bind_name(name, binding)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for item in target.elts:
                self._bind_target(item, _PythonBinding("unknown"))

    @staticmethod
    def _keyword(node: ast.Call, name: str) -> ast.AST | None:
        return next(
            (keyword.value for keyword in node.keywords if keyword.arg == name),
            None,
        )

    def _record_http_call(self, node: ast.Call):
        if not isinstance(node.func, ast.Attribute):
            return
        receiver = self._receiver_binding(node.func.value)
        if receiver is None or receiver.kind not in {"http_client", "http_module"}:
            return
        operation = node.func.attr.lower()
        if operation == "request":
            method_node = node.args[0] if node.args else self._keyword(node, "method")
            target_node = (
                node.args[1]
                if len(node.args) > 1
                else self._keyword(node, "url")
            )
            method = (self._resolve_string(method_node) or "").upper()
        elif operation in {method.lower() for method in HTTP_METHODS}:
            method = operation.upper()
            target_node = node.args[0] if node.args else self._keyword(node, "url")
        else:
            return
        if method not in HTTP_METHODS:
            return
        target = _normalize_target(self._resolve_string(target_node) or "")
        if target is not None:
            self.calls.append(
                CallSite(method, target, self.category, self.relative_path, node.lineno)
            )

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            name = alias.asname or alias.name.split(".", 1)[0]
            root = alias.name.split(".", 1)[0]
            self._bind_name(
                name,
                _PythonBinding(
                "http_module" if root in _PYTHON_HTTP_MODULES else "unknown"
                ),
            )

    def visit_ImportFrom(self, node: ast.ImportFrom):
        root = (node.module or "").split(".", 1)[0]
        for alias in node.names:
            name = alias.asname or alias.name
            kind = (
                "http_constructor"
                if root in _PYTHON_HTTP_MODULES
                and alias.name in {"AsyncClient", "Client", "Session"}
                else "unknown"
            )
            self._bind_name(name, _PythonBinding(kind))

    def visit_Assign(self, node: ast.Assign):
        self.visit(node.value)
        binding = self._value_binding(node.value)
        for target in node.targets:
            self._bind_target(target, binding)

    def visit_AnnAssign(self, node: ast.AnnAssign):
        if node.value is not None:
            self.visit(node.value)
        self._bind_target(node.target, self._value_binding(node.value))

    def visit_NamedExpr(self, node: ast.NamedExpr):
        self.visit(node.value)
        self._bind_target(node.target, self._value_binding(node.value))

    def visit_AugAssign(self, node: ast.AugAssign):
        self.visit(node.value)
        self._bind_target(node.target, _PythonBinding("unknown"))

    def visit_Delete(self, node: ast.Delete):
        for target in node.targets:
            name = _python_target_name(target)
            if not name:
                continue
            if "." in name:
                self.scope.local_names.add(name)
                self.scope.values[name] = _PythonBinding("unknown")
                self._record_exception_state(self.scope)
            else:
                self._delete_name(name)

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if node.type is not None:
            self.visit(node.type)
        if isinstance(node.name, str):
            self._bind_name(node.name, _PythonBinding("unknown"))
        for statement in node.body:
            self.visit(statement)
        if isinstance(node.name, str):
            self._delete_name(node.name)

    def visit_If(self, node: ast.If):
        self.visit(node.test)
        base_state = self._scope_state()
        condition = _python_static_boolean(node.test)
        if condition is True:
            self._restore_scope_state(self._visit_branch(base_state, node.body))
            return
        if condition is False:
            self._restore_scope_state(self._visit_branch(base_state, node.orelse))
            return
        body_state = self._visit_branch(base_state, node.body)
        else_state = self._visit_branch(base_state, node.orelse)
        continuing_states = []
        if not _python_statements_statically_terminate(node.body):
            continuing_states.append(body_state)
        if not _python_statements_statically_terminate(node.orelse):
            continuing_states.append(else_state)
        self._restore_scope_state(
            self._merge_scope_states(continuing_states or [body_state, else_state])
        )

    def visit_IfExp(self, node: ast.IfExp):
        self.visit(node.test)
        base_state = self._scope_state()
        condition = _python_static_boolean(node.test)
        if condition is True:
            self._restore_scope_state(base_state)
            self.visit(node.body)
            return
        if condition is False:
            self._restore_scope_state(base_state)
            self.visit(node.orelse)
            return
        self._restore_scope_state(base_state)
        self.visit(node.body)
        body_state = self._scope_state()
        self._restore_scope_state(base_state)
        self.visit(node.orelse)
        self._restore_scope_state(
            self._merge_scope_states([body_state, self._scope_state()])
        )

    def visit_BoolOp(self, node: ast.BoolOp):
        if not node.values:
            return
        self.visit(node.values[0])
        state = self._scope_state()
        previous = node.values[0]
        for value in node.values[1:]:
            condition = _python_static_boolean(previous)
            decisive = (
                isinstance(node.op, ast.And) and condition is False
            ) or (isinstance(node.op, ast.Or) and condition is True)
            if decisive:
                break
            self._restore_scope_state(state)
            self.visit(value)
            value_state = self._scope_state()
            forced = (
                isinstance(node.op, ast.And) and condition is True
            ) or (isinstance(node.op, ast.Or) and condition is False)
            state = value_state if forced else self._merge_scope_states([state, value_state])
            previous = value
        self._restore_scope_state(state)

    def _visit_loop(
        self,
        node: ast.For | ast.AsyncFor | ast.While,
        *,
        target: ast.AST | None = None,
    ):
        is_while = isinstance(node, ast.While)
        static_while = _python_static_boolean(node.test) if is_while else None
        if static_while is False:
            self.visit(node.test)
            for statement in node.orelse:
                self.visit(statement)
            return
        pre_test_state = self._scope_state() if is_while else None
        test_call_count = len(self.calls)
        self.visit(node.iter if isinstance(node, (ast.For, ast.AsyncFor)) else node.test)
        base_state = self._scope_state()

        def visit_body(
            entry_state: tuple[set[str], dict[str, _PythonBinding]],
            *,
            keep_calls: bool,
        ) -> tuple[
            tuple[set[str], dict[str, _PythonBinding]],
            list[tuple[set[str], dict[str, _PythonBinding]]],
            list[tuple[set[str], dict[str, _PythonBinding]]],
        ]:
            self._restore_scope_state(entry_state)
            call_count = len(self.calls)
            break_states: list[tuple[set[str], dict[str, _PythonBinding]]] = []
            continue_states: list[tuple[set[str], dict[str, _PythonBinding]]] = []
            trace = (self.scope, break_states, continue_states)
            self._loop_control_state_traces.append(trace)
            try:
                if target is not None:
                    self._bind_target(target, _PythonBinding("unknown"))
                for statement in node.body:
                    self.visit(statement)
                state = self._scope_state()
            finally:
                self._loop_control_state_traces.pop()
            if not keep_calls:
                del self.calls[call_count:]
            return state, break_states, continue_states

        first_iteration, first_break_states, first_continue_states = visit_body(
            base_state, keep_calls=False
        )
        if first_continue_states:
            first_iteration = self._merge_scope_states(
                [first_iteration, *first_continue_states]
            )
        if is_while:
            del self.calls[test_call_count:]
            self._restore_scope_state(
                self._merge_scope_states([pre_test_state, first_iteration])
            )
            self.visit(node.test)
            loop_entry = self._merge_scope_states([base_state, self._scope_state()])
        else:
            loop_entry = self._merge_scope_states([base_state, first_iteration])
        repeated_iteration, repeated_break_states, repeated_continue_states = visit_body(
            loop_entry, keep_calls=True
        )
        if repeated_continue_states:
            repeated_iteration = self._merge_scope_states(
                [repeated_iteration, *repeated_continue_states]
            )
        loop_state = self._merge_scope_states(
            [
                base_state,
                repeated_iteration,
                *first_break_states,
                *repeated_break_states,
            ]
        )
        self._restore_scope_state(loop_state)
        if static_while is not True:
            for statement in node.orelse:
                self.visit(statement)
            self._restore_scope_state(
                self._merge_scope_states([loop_state, self._scope_state()])
            )

    def visit_Break(self, node: ast.Break):
        self._record_loop_control_state(is_break=True)

    def visit_Continue(self, node: ast.Continue):
        self._record_loop_control_state(is_break=False)

    def _visit_branch_with_exception_state(
        self,
        state: tuple[set[str], dict[str, _PythonBinding]],
        statements: list[ast.stmt],
    ) -> tuple[
        tuple[set[str], dict[str, _PythonBinding]],
        tuple[set[str], dict[str, _PythonBinding]],
    ]:
        exception_states = [state]
        trace = (self.scope, exception_states)
        self._exception_state_traces.append(trace)
        try:
            final_state = self._visit_branch(state, statements)
        finally:
            self._exception_state_traces.pop()
        return final_state, self._merge_scope_states(exception_states)

    def _visit_node_with_exception_state(
        self,
        state: tuple[set[str], dict[str, _PythonBinding]],
        node: ast.AST,
    ) -> tuple[
        tuple[set[str], dict[str, _PythonBinding]],
        tuple[set[str], dict[str, _PythonBinding]],
    ]:
        self._restore_scope_state(state)
        exception_states = [state]
        trace = (self.scope, exception_states)
        self._exception_state_traces.append(trace)
        try:
            self.visit(node)
        finally:
            self._exception_state_traces.pop()
        return self._scope_state(), self._merge_scope_states(exception_states)

    def _visit_try_body(
        self,
        node: ast.Try | ast.TryStar,
    ) -> tuple[
        tuple[set[str], dict[str, _PythonBinding]],
        tuple[set[str], dict[str, _PythonBinding]],
        tuple[set[str], dict[str, _PythonBinding]],
    ]:
        base_state = self._scope_state()
        body_state, handler_entry = self._visit_branch_with_exception_state(
            base_state, node.body
        )
        success_state, else_exception_entry = self._visit_branch_with_exception_state(
            body_state, node.orelse
        )
        return (
            success_state,
            handler_entry,
            self._merge_scope_states([handler_entry, else_exception_entry]),
        )

    def _visit_finally(
        self,
        continuation_state: tuple[set[str], dict[str, _PythonBinding]],
        exceptional_states: list[tuple[set[str], dict[str, _PythonBinding]]],
        statements: list[ast.stmt],
    ):
        if not statements:
            self._restore_scope_state(continuation_state)
            return

        call_count = len(self.calls)
        self._restore_scope_state(
            self._merge_scope_states([continuation_state, *exceptional_states])
        )
        for statement in statements:
            self.visit(statement)
        final_calls = self.calls[call_count:]
        del self.calls[call_count:]

        self._restore_scope_state(continuation_state)
        for statement in statements:
            self.visit(statement)
        del self.calls[call_count:]
        self.calls.extend(final_calls)

    def visit_Try(self, node: ast.Try):
        success_state, handler_entry, finally_exception_entry = self._visit_try_body(node)
        states = [success_state]
        finally_exception_states = [finally_exception_entry]
        for handler in node.handlers:
            handler_state, handler_exception_entry = self._visit_node_with_exception_state(
                handler_entry, handler
            )
            states.append(handler_state)
            finally_exception_states.append(handler_exception_entry)
        continuation_state = self._merge_scope_states(states)
        self._visit_finally(
            continuation_state, finally_exception_states, node.finalbody
        )

    def visit_TryStar(self, node: ast.TryStar):
        success_state, handler_state, finally_exception_entry = self._visit_try_body(node)
        finally_exception_states = [finally_exception_entry]
        for handler in node.handlers:
            handler_result, handler_exception_entry = self._visit_node_with_exception_state(
                handler_state, handler
            )
            finally_exception_states.append(handler_exception_entry)
            handler_state = self._merge_scope_states(
                [handler_state, handler_result]
            )
        continuation_state = self._merge_scope_states([success_state, handler_state])
        self._visit_finally(
            continuation_state, finally_exception_states, node.finalbody
        )

    def visit_Match(self, node: ast.Match):
        self.visit(node.subject)
        base_state = self._scope_state()
        case_entry = base_state
        states = []
        for case in node.cases:
            self._restore_scope_state(case_entry)
            for name in _python_match_pattern_names(case.pattern):
                self._bind_name(name, _PythonBinding("unknown"))
            if case.guard is not None:
                self.visit(case.guard)
            fallthrough_state = self._scope_state()
            for statement in case.body:
                self.visit(statement)
            states.append(self._scope_state())
            case_entry = self._merge_scope_states([case_entry, fallthrough_state])
        states.append(case_entry)
        self._restore_scope_state(self._merge_scope_states(states))

    def _visit_comprehension(
        self,
        node: ast.AST,
        values: list[ast.AST],
        *,
        deferred: bool = False,
    ):
        if not node.generators:
            for value in values:
                self.visit(value)
            return
        first, *remaining = node.generators
        self.visit(first.iter)
        previous = self.scope
        local_names = set()
        for generator in node.generators:
            local_names.update(_python_target_names(generator.target))
        self.scope = _PythonScope(
            parent=previous,
            local_names=local_names,
            kind="function",
            capture_line=node.lineno if deferred else None,
        )
        try:
            self._bind_target(first.target, _PythonBinding("unknown"))
            for condition in first.ifs:
                self.visit(condition)
            for generator in remaining:
                self.visit(generator.iter)
                self._bind_target(generator.target, _PythonBinding("unknown"))
                for condition in generator.ifs:
                    self.visit(condition)
            for value in values:
                self.visit(value)
        finally:
            self.scope = previous

    def visit_ListComp(self, node: ast.ListComp):
        self._visit_comprehension(node, [node.elt])

    def visit_SetComp(self, node: ast.SetComp):
        self._visit_comprehension(node, [node.elt])

    def visit_GeneratorExp(self, node: ast.GeneratorExp):
        self._visit_comprehension(node, [node.elt], deferred=True)

    def visit_DictComp(self, node: ast.DictComp):
        self._visit_comprehension(node, [node.key, node.value])

    def visit_With(self, node: ast.With):
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars is not None:
                self._bind_target(
                    item.optional_vars, self._value_binding(item.context_expr)
                )
        for statement in node.body:
            self.visit(statement)

    visit_AsyncWith = visit_With

    def visit_For(self, node: ast.For):
        self._visit_loop(node, target=node.target)

    visit_AsyncFor = visit_For

    def visit_While(self, node: ast.While):
        self._visit_loop(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef):
        for decorator in node.decorator_list:
            self.visit(decorator)
        for default in [*node.args.defaults, *node.args.kw_defaults]:
            if default is not None:
                self.visit(default)
        self._bind_name(node.name, _PythonBinding("unknown"))
        previous = self.scope
        parent = previous.parent if previous.kind == "class" else previous
        local_names, global_names, nonlocal_names = _python_function_scope(node)
        self.scope = _PythonScope(
            parent=parent,
            local_names=local_names,
            kind="function",
            global_names=global_names,
            nonlocal_names=nonlocal_names,
            write_lines=_python_scope_write_lines(node),
            capture_line=node.lineno,
        )
        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.scope = previous

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._visit_function(node)

    def visit_Lambda(self, node: ast.Lambda):
        previous = self.scope
        parent = previous.parent if previous.kind == "class" else previous
        local_names, global_names, nonlocal_names = _python_function_scope(node)
        self.scope = _PythonScope(
            parent=parent,
            local_names=local_names,
            kind="function",
            global_names=global_names,
            nonlocal_names=nonlocal_names,
            write_lines=_python_scope_write_lines(node),
            capture_line=node.lineno,
        )
        try:
            self.visit(node.body)
        finally:
            self.scope = previous

    def visit_ClassDef(self, node: ast.ClassDef):
        self._bind_name(node.name, _PythonBinding("unknown"))
        for item in [*node.decorator_list, *node.bases, *node.keywords]:
            self.visit(item.value if isinstance(item, ast.keyword) else item)
        previous = self.scope
        self.scope = _PythonScope(parent=previous, kind="class")
        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.scope = previous

    def visit_Call(self, node: ast.Call):
        if id(node) not in self.unreachable_call_ids:
            self._record_http_call(node)
        self.generic_visit(node)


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
    extractor = _PythonCallExtractor(
        category,
        relative_path,
        _python_statically_unreachable_call_ids(tree),
    )
    extractor.scope.write_lines = _python_scope_write_lines(tree)
    extractor.visit(tree)
    return extractor.calls


def _extract_powershell_calls(
    source: str,
    *,
    category: str,
    relative_path: str,
) -> list[CallSite]:
    code_positions = _powershell_code_positions(source)
    calls = []
    target_option = re.compile(
        rf"(?:-Uri|-Url)\s+(?P<target>{_PS_STRING_TOKEN})",
        re.IGNORECASE,
    )
    method_option = re.compile(
        rf"-Method\s+(?P<method>{_PS_STRING_TOKEN}|[^\s;|)]+)",
        re.IGNORECASE,
    )
    for start, end in _powershell_command_spans(source, code_positions):
        command = source[start:end]
        target_matches = [
            match
            for match in target_option.finditer(command)
            if code_positions[start + match.start()]
        ]
        if len(target_matches) != 1:
            continue
        target_match = target_matches[0]
        method_matches = [
            match
            for match in method_option.finditer(command)
            if code_positions[start + match.start()]
        ]
        if len(method_matches) > 1:
            continue
        if method_matches:
            method_value = method_matches[0].group("method")
            if method_value[:1] in {"'", '"'} and method_value[-1:] == method_value[:1]:
                method_value = method_value[1:-1]
            method = method_value.upper()
            if method not in HTTP_METHODS:
                continue
        else:
            method = "GET"
        target = _normalize_target(target_match.group("target"))
        if target is None:
            continue
        line = source.count("\n", 0, start) + 1
        calls.append(CallSite(method, target, category, relative_path, line))
    return calls


def _powershell_command_spans(source: str, code_positions: list[bool]):
    command = re.compile(r"Invoke-(?:RestMethod|WebRequest)\b", re.IGNORECASE)
    for match in command.finditer(source):
        if not code_positions[match.start()]:
            continue
        index = match.end()
        while index < len(source):
            if code_positions[index] and source[index] in ";|":
                break
            if source[index] not in "\r\n":
                index += 1
                continue
            newline_end = index + 1
            if (
                source[index] == "\r"
                and newline_end < len(source)
                and source[newline_end] == "\n"
            ):
                newline_end += 1
            previous = index - 1
            while previous >= match.start() and source[previous] in " \t":
                previous -= 1
            if (
                previous >= match.start()
                and source[previous] == "`"
                and code_positions[previous]
            ):
                index = newline_end
                continue
            break
        yield match.start(), index


def _powershell_code_positions(source: str) -> list[bool]:
    """Mark executable PowerShell positions with one comment/string lexer."""
    positions = [True] * len(source)
    state = "code"
    index = 0
    while index < len(source):
        current = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if state == "line_comment":
            positions[index] = False
            if current == "\n":
                state = "code"
        elif state == "block_comment":
            positions[index] = False
            if current == "#" and following == ">":
                positions[index + 1] = False
                state = "code"
                index += 1
        elif state in {"single", "double"}:
            positions[index] = False
            delimiter = {"single": "'", "double": '"'}[state]
            if state == "double" and current == "`" and index + 1 < len(source):
                positions[index + 1] = False
                index += 1
            elif state == "single" and current == "'" and following == "'":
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
        elif current == "<" and following == "#":
            positions[index] = positions[index + 1] = False
            state = "block_comment"
            index += 1
        elif current == "#":
            positions[index] = False
            state = "line_comment"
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
        suffix=suffix,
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
        if entry["usage_class"] == "test_only" and {404, 405}.intersection(expected):
            errors.append(
                f"{method} {path} test_only acceptance may not use 404 or 405."
            )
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


def _api_route_map(app) -> dict[tuple[str, str], str]:
    return {
        (method, rule.rule): rule.endpoint
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith("/api")
        for method in sorted(set(rule.methods) - {"HEAD", "OPTIONS"})
    }


def _test_only_route_map_errors(
    manifest: dict[tuple[str, str], dict],
    production_routes: dict[tuple[str, str], str],
    helper_routes: dict[tuple[str, str], str],
) -> list[str]:
    errors = []
    test_entries = {
        key: entry
        for key, entry in manifest.items()
        if entry["usage_class"] == "test_only"
    }
    for (method, path), entry in sorted(test_entries.items()):
        key = (method, path)
        if key in production_routes:
            errors.append(
                f"{method} {path} test_only route is present in the "
                "production-like route map."
            )
        helper_endpoint = helper_routes.get(key)
        if helper_endpoint is None:
            errors.append(
                f"{method} {path} test_only route is absent from the "
                "helper-enabled route map."
            )
        elif helper_endpoint != entry["endpoint"]:
            errors.append(
                f"{method} {path} helper-enabled endpoint mismatch: "
                f"{helper_endpoint} != {entry['endpoint']}"
            )

    helper_only_keys = set(helper_routes) - set(production_routes)
    for method, path in sorted(helper_only_keys - set(test_entries)):
        errors.append(
            f"{method} {path} helper-only route is missing a test_only manifest entry."
        )
    return errors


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
    api_rules = []
    for rule in sorted(app.url_map.iter_rules(), key=lambda item: (item.rule, item.endpoint)):
        methods = sorted(set(rule.methods) - {"HEAD", "OPTIONS"})
        if rule.rule.startswith("/api") and methods:
            api_rules.append((rule, methods))
    routes = []
    unresolved_orphans = []
    registered_paths = set()
    registered_keys = set()
    used_manifest_keys = set()
    route_group_count = 0
    for rule, methods in api_rules:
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
