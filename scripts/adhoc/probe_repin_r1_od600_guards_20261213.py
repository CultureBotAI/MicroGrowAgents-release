#!/usr/bin/env python3
"""Probe the #2112 re-pin wrapper's guards with in-memory mutations.

Purpose: show that scripts/adhoc/check_repin_r1_od600_basis_20261212.py fails, in both its
ordinary and its --negative mode, when
  (a) round 3 alone carries a wrong copy of a field it is expected to change (#2136);
  (b) a new field's value is the #2075 checker's "<absent>" sentinel, which its difference
      reporter cannot see, and the round-1 pin is moved to match (#2137);
  (c) the dump is empty (#2127);
and that it passes, in both modes, on the unmodified build. These are the second Codex
review's scenarios for #2124.

Nothing tracked or cached is written: the manifests are built once in memory under the
checker's read_only_hash_cache, each scenario mutates its own deep copy, and pins are
rebound on the loaded checker module only. The empty dump is a temporary file.

Input:  the base dump written at 6adc33bd (see the wrapper's docstring).
Output: one line per scenario and mode with the wrapper's exit code and the expected one;
        exit 1 if any differs.
Serves: #2124 (#2136, #2137, #2127). Date: 2026-12-13.
Usage:  uv run python scripts/adhoc/probe_repin_r1_od600_guards_20261213.py <base.json>
"""

from __future__ import annotations

from collections.abc import Callable
import contextlib
import copy
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
ROUND1 = "round1_manifest.yaml"

Mutation = Callable[[Any, dict[str, dict[str, Any]]], None]


def _load(name: str) -> Any:
    path = HERE / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _record(checker: Any, manifest: dict[str, Any], record: str) -> dict[str, Any]:
    found: list[tuple[list[Any], int]] = []
    checker._occurrences(manifest, record, found)
    if len(found) != 1:
        raise LookupError(f"{record}: {len(found)} occurrences, expected 1")
    container, index = found[0]
    item: dict[str, Any] = container[index]
    return item


def _unchanged(checker: Any, built: dict[str, dict[str, Any]]) -> None:
    return None


def _wrong_round3_copy(checker: Any, built: dict[str, dict[str, Any]]) -> None:
    """(a) Round 3 alone gets another gap's remediation in an expected field."""
    round3 = built[checker.ROUND3]
    other = _record(checker, round3, "gap:od600_is_a_placeholder_name")["remediation"]
    _record(checker, round3, "gap:missing_instrument_detail")["remediation"] = other


def _absent_sentinel(checker: Any, built: dict[str, dict[str, Any]]) -> None:
    """(b) A new field whose value is the sentinel, with round 1's pin moved to match."""
    _record(checker, built[ROUND1], "ent:r1_raw_workbook")["probe_note"] = checker.ABSENT
    digest = checker._sha(checker._semantic_text(built[ROUND1]))
    checker.SEMANTIC_GOLDEN = {**checker.SEMANTIC_GOLDEN, ROUND1: digest}


def _run(wrapper: Any, pristine: dict[str, dict[str, Any]], mutate: Mutation, dump: Path, negative: bool) -> int:
    def load_checker() -> Any:
        checker = _load("check_repin_instrument_records_20261212")
        built = copy.deepcopy(pristine)
        mutate(checker, built)
        checker._build = lambda: built
        return checker

    wrapper._load_checker = load_checker
    argv = sys.argv
    sys.argv = [str(HERE / "check_repin_r1_od600_basis_20261212.py"), str(dump), *(["--negative"] if negative else [])]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            status: int = wrapper.main()
    finally:
        sys.argv = argv
    return status


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    dump = Path(sys.argv[1])
    pristine = _load("check_repin_instrument_records_20261212")._build()
    wrapper = _load("check_repin_r1_od600_basis_20261212")
    failures = 0
    with tempfile.TemporaryDirectory() as scratch:
        empty = Path(scratch) / "empty.json"
        empty.write_text("{}\n", encoding="utf-8")
        scenarios: list[tuple[str, Mutation, Path, int]] = [
            ("unmodified build", _unchanged, dump, 0),
            ("(a) wrong round-3 copy, #2136", _wrong_round3_copy, dump, 1),
            ("(b) <absent> sentinel and moved pin, #2137", _absent_sentinel, dump, 1),
            ("(c) empty dump, #2127", _unchanged, empty, 1),
        ]
        for label, mutate, source, expected in scenarios:
            for negative in (False, True):
                status = _run(wrapper, pristine, mutate, source, negative)
                ok = status == expected
                failures += not ok
                mode = "--negative" if negative else "ordinary"
                print(f"{'ok  ' if ok else 'FAIL'} {label}, {mode}: exit {status}, expected {expected}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
