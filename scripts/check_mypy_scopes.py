#!/usr/bin/env python3
"""Enforce zero mypy debt in shipped source and split shrinking debt ledgers."""

from __future__ import annotations

import argparse
import os
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from check_mypy_baseline import check_ran, mypy_env, signatures

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "config"
DOCS = REPO / "docs"
MAINTAINED_MANIFEST = CONFIG / "mypy_maintained_scripts.txt"
HISTORICAL_MANIFEST = CONFIG / "mypy_historical_scripts.txt"


@dataclass(frozen=True)
class Scope:
    """One independently enforced mypy ownership scope."""

    name: str
    targets: tuple[str, ...]
    baseline: Path | None
    extra_args: tuple[str, ...] = ()


def read_manifest(path: Path) -> tuple[str, ...]:
    """Read a sorted path manifest, ignoring comments and blank lines."""
    return tuple(
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )


def scopes() -> tuple[Scope, ...]:
    """Return the source, test, and maintained-script enforcement scopes."""
    return (
        Scope("source", ("src/microgrowagents",), None),
        Scope(
            "tests",
            ("tests",),
            DOCS / "mypy_tests_baseline.txt",
            ("--follow-imports=skip",),
        ),
        Scope(
            "maintained-scripts",
            read_manifest(MAINTAINED_MANIFEST),
            DOCS / "mypy_maintained_scripts_baseline.txt",
            ("--explicit-package-bases",),
        ),
    )


def scope_by_name(name: str) -> Scope:
    """Resolve a configured scope by its stable CLI name."""
    return next(scope for scope in scopes() if scope.name == name)


def classification_errors() -> list[str]:
    """Return script ownership omissions, overlaps, stale paths, and ordering errors."""
    maintained = read_manifest(MAINTAINED_MANIFEST)
    historical = read_manifest(HISTORICAL_MANIFEST)
    tracked = {
        str(path.relative_to(REPO))
        for path in (REPO / "scripts").rglob("*.py")
    }
    maintained_set = set(maintained)
    historical_set = set(historical)
    errors: list[str] = []
    if list(maintained) != sorted(maintained):
        errors.append(f"{MAINTAINED_MANIFEST.name} is not sorted")
    if list(historical) != sorted(historical):
        errors.append(f"{HISTORICAL_MANIFEST.name} is not sorted")
    for path in sorted(maintained_set & historical_set):
        errors.append(f"classified twice: {path}")
    for path in sorted(tracked - maintained_set - historical_set):
        errors.append(f"unclassified: {path}")
    for path in sorted((maintained_set | historical_set) - tracked):
        errors.append(f"classified path does not exist: {path}")
    return errors


def run_scope(scope: Scope) -> subprocess.CompletedProcess:
    """Run one scope with stable, uncolored output for parsing."""
    command = (
        "uv",
        "run",
        "mypy",
        "--no-color-output",
        *scope.extra_args,
        *scope.targets,
    )
    return subprocess.run(
        command,
        cwd=REPO,
        capture_output=True,
        text=True,
        env=mypy_env(dict(os.environ)),
    )


def _load_baseline(path: Path) -> list[str]:
    if not path.exists():
        return []
    return sorted(
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )


def _write_baseline(path: Path, scope: Scope, current: list[str]) -> None:
    path.write_text(
        "# Accepted mypy debt for the " + scope.name + " scope (#607).\n"
        "# This file may only shrink; check_mypy_scopes.py --update refuses new entries.\n"
        + "".join(signature + "\n" for signature in current),
        encoding="utf-8",
    )


def check_scope(scope: Scope, *, update: bool) -> int:
    """Check one scope, optionally banking only reductions in its baseline."""
    result = run_scope(scope)
    current = signatures(result.stdout)
    if (why := check_ran(result, current)) is not None:
        print(f"{scope.name}: REFUSING to report a result: {why}")
        return 1

    if scope.baseline is None:
        if current:
            print(f"{scope.name}: {len(current)} error(s); this scope has no baseline")
            for signature in current:
                print(f"  ERROR: {signature}")
            return 1
        print(f"{scope.name}: clean (plain mypy, no baseline)")
        return 0

    baseline = _load_baseline(scope.baseline)
    new = sorted((Counter(current) - Counter(baseline)).elements())
    fixed = sorted((Counter(baseline) - Counter(current)).elements())
    if new:
        print(f"{scope.name}: {len(new)} error(s) are not in {scope.baseline.name}")
        for signature in new:
            print(f"  NEW: {signature}")
        return 1
    if update:
        _write_baseline(scope.baseline, scope, current)
        print(f"{scope.name}: baseline updated to {len(current)} error(s)")
    else:
        print(
            f"{scope.name}: {len(current)} error(s), {len(baseline)} baselined"
        )
        if fixed:
            print(
                f"  {len(fixed)} fixed error(s); run with --update to bank progress"
            )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scope",
        choices=("all", "source", "tests", "maintained-scripts"),
        default="all",
    )
    parser.add_argument(
        "--update", action="store_true", help="bank baseline reductions only"
    )
    args = parser.parse_args()

    ownership_errors = classification_errors()
    if ownership_errors:
        print("Script typing classification is invalid:")
        for error in ownership_errors:
            print(f"  {error}")
        return 1

    selected = scopes() if args.scope == "all" else (scope_by_name(args.scope),)
    results = [check_scope(scope, update=args.update) for scope in selected]
    return int(any(results))


if __name__ == "__main__":
    raise SystemExit(main())
