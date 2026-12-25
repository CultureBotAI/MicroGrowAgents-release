#!/usr/bin/env python3
"""Reject bare or broad handlers that silently return a success-like fallback."""

from __future__ import annotations

import argparse
import ast
from pathlib import Path
from typing import Iterable, NamedTuple


class Violation(NamedTuple):
    path: Path
    line: int
    function: str
    behavior: str


def _is_broad(handler: ast.ExceptHandler) -> bool:
    return handler.type is None or (
        isinstance(handler.type, ast.Name)
        and handler.type.id in {"Exception", "BaseException"}
    )


def _unconditional_violation(handler: ast.ExceptHandler) -> str | None:
    if handler.type is None:
        return "bare-except"
    if isinstance(handler.type, ast.Name) and handler.type.id == "BaseException":
        return "base-exception"
    return None


def _is_empty_return(node: ast.Return) -> bool:
    value = node.value
    if value is None:
        return True
    if isinstance(value, ast.Constant):
        return value.value in {None, False, 0, ""}
    if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
        return not value.elts
    if isinstance(value, ast.Dict):
        return not value.keys
    return False


def _call_name(call: ast.Call) -> str:
    target = call.func
    parts: list[str] = []
    while isinstance(target, ast.Attribute):
        parts.append(target.attr)
        target = target.value
    if isinstance(target, ast.Name):
        parts.append(target.id)
    return ".".join(reversed(parts))


OBSERVABLE_CALLS = {
    "report_degraded_operation",
    "print",
    "logger.warning",
    "logger.error",
    "logging.warning",
    "logging.error",
    "warnings.warn",
    "self.log",
}

# Loop bodies get walked for fallback statements (a bare `pass`/`continue`/empty `return`
# reachable from the handler is still the handler silently swallowing the exception), but a
# `continue` found INSIDE one of these refers to the nested loop, not the handler's own
# control flow, so it is not itself evidence of a silent handler fallback.
_LOOP_TYPES = (ast.For, ast.AsyncFor, ast.While)
# `try` and `with` bodies are still straight-line handler control flow.
_TRANSPARENT_TYPES = (ast.Try, ast.With, ast.AsyncWith)


def _walk_block(
    block: list[ast.stmt], observed: bool, in_loop: bool
) -> tuple[bool, list[ast.stmt]]:
    """Scan a straight-line list of statements for unobserved silent fallbacks.

    `observed` is whether an unconditional report/raise has already happened earlier in
    this same block (or an enclosing scope that reaches this point unconditionally).
    Returns (does this block guarantee observation for what follows it, violating stmts).

    Deliberately does NOT descend into nested FunctionDef/AsyncFunctionDef/ClassDef/Lambda
    bodies (#625) — a report or raise there does not run on the enclosing handler's own
    control-flow path, and a `return`/`pass` there belongs to the nested scope, not this one.
    """
    violations: list[ast.stmt] = []
    for stmt in block:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue  # nested scope: neither observes nor is scanned for fallbacks
        if isinstance(stmt, ast.Raise):
            observed = True
            continue
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Call)
            and _call_name(stmt.value) in OBSERVABLE_CALLS
        ):
            observed = True
            continue
        if isinstance(stmt, ast.Pass):
            if not observed:
                violations.append(stmt)
            continue
        if isinstance(stmt, ast.Continue):
            if not observed and not in_loop:
                violations.append(stmt)
            continue
        if isinstance(stmt, ast.Return):
            if _is_empty_return(stmt) and not observed:
                violations.append(stmt)
            continue
        if isinstance(stmt, ast.If):
            body_observed, body_violations = _walk_block(stmt.body, observed, in_loop)
            violations.extend(body_violations)
            if stmt.orelse:
                else_observed, else_violations = _walk_block(stmt.orelse, observed, in_loop)
                violations.extend(else_violations)
                observed = observed or (body_observed and else_observed)
            continue
        if isinstance(stmt, _LOOP_TYPES):
            _, body_violations = _walk_block(stmt.body, observed, in_loop=True)
            violations.extend(body_violations)
            continue
        if isinstance(stmt, _TRANSPARENT_TYPES):
            for sub_block in (
                stmt.body,
                *(handler.body for handler in getattr(stmt, "handlers", ())),
                getattr(stmt, "orelse", []),
                getattr(stmt, "finalbody", []),
            ):
                _, sub_violations = _walk_block(sub_block, observed, in_loop)
                violations.extend(sub_violations)
            continue
    return observed, violations


def _fallback_violations(handler: ast.ExceptHandler) -> list[ast.stmt]:
    _, violations = _walk_block(handler.body, observed=False, in_loop=False)
    return violations


def _has_any_fallback(handler: ast.ExceptHandler) -> bool:
    """Whether the handler contains a pass/continue/empty-return anywhere reachable from
    its own control flow (observed or not) — same scoping rules as `_walk_block`, just
    without caring whether it is preceded by an observation."""
    return _contains_fallback_stmt(handler.body)


def _contains_fallback_stmt(block: list[ast.stmt]) -> bool:
    for stmt in block:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(stmt, (ast.Pass, ast.Continue)):
            return True
        if isinstance(stmt, ast.Return) and _is_empty_return(stmt):
            return True
        if isinstance(stmt, ast.If) and (
            _contains_fallback_stmt(stmt.body) or _contains_fallback_stmt(stmt.orelse)
        ):
            return True
        if isinstance(stmt, _LOOP_TYPES) and _contains_fallback_stmt(stmt.body):
            return True
        if isinstance(stmt, _TRANSPARENT_TYPES):
            blocks = (
                stmt.body,
                *(h.body for h in getattr(stmt, "handlers", ())),
                getattr(stmt, "orelse", []),
                getattr(stmt, "finalbody", []),
            )
            if any(_contains_fallback_stmt(b) for b in blocks):
                return True
    return False


def _violation_behavior(stmt: ast.stmt) -> str:
    if isinstance(stmt, ast.Pass):
        return "pass"
    if isinstance(stmt, ast.Continue):
        return "continue"
    return "empty-return"


def _qualified_names(tree: ast.AST) -> dict[ast.AST, str]:
    names: dict[ast.AST, str] = {}

    def visit(node: ast.AST, parents: tuple[str, ...] = ()) -> None:
        next_parents = parents
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            next_parents = (*parents, node.name)
        names[node] = ".".join(next_parents) or "<module>"
        for child in ast.iter_child_nodes(node):
            visit(child, next_parents)

    visit(tree)
    return names


def find_violations(root: Path) -> list[Violation]:
    """Return all silent broad fallback handlers below ``root``."""
    violations: list[Violation] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        names = _qualified_names(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler) or not _is_broad(node):
                continue
            unconditional = _unconditional_violation(node)
            if unconditional:
                violations.append(
                    Violation(path, node.lineno, names[node], unconditional)
                )
                continue
            for stmt in _fallback_violations(node):
                violations.append(
                    Violation(path, stmt.lineno, names[node], _violation_behavior(stmt))
                )
    return violations


def inventory(root: Path) -> dict[str, int]:
    """Classify broad handlers by the behavior visible in their handler body."""
    counts = {
        "boundary-translation": 0,
        "observable-fallback": 0,
        "optional-capability-probe": 0,
        "silent-failure": 0,
    }
    probe_terms = {"discover", "detect", "find", "optional", "probe", "search"}
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        names = _qualified_names(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler) or not _is_broad(node):
                continue
            unconditional = _unconditional_violation(node)
            if unconditional:
                counts["silent-failure"] += 1
                continue
            has_fallback = _has_any_fallback(node)
            if has_fallback and _fallback_violations(node):
                counts["silent-failure"] += 1
            elif any(term in names[node].lower() for term in probe_terms):
                counts["optional-capability-probe"] += 1
            elif has_fallback:
                counts["observable-fallback"] += 1
            else:
                counts["boundary-translation"] += 1
    return counts


def format_violations(violations: Iterable[Violation]) -> str:
    lines = [
        f"{item.path}:{item.line}: {item.function}: silent broad {item.behavior}"
        for item in violations
    ]
    if not lines:
        return ""
    return "\n".join(
        [
            "Silent broad exception fallbacks are forbidden.",
            *lines,
            "Catch expected exceptions and propagate them, or call "
            "report_degraded_operation() before an intentional fallback.",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", nargs="?", type=Path, default=Path("src/microgrowagents")
    )
    parser.add_argument(
        "--inventory", action="store_true",
        help="print the current broad-handler classification",
    )
    args = parser.parse_args()
    violations = find_violations(args.root)
    if violations:
        print(format_violations(violations))
        return 1
    if args.inventory:
        for category, count in inventory(args.root).items():
            print(f"{category}: {count}")
    print(f"Exception policy passed: no silent broad fallbacks under {args.root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
