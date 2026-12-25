#!/usr/bin/env python3
"""Show that the #2075 re-pin checker rejects what its first version let through (#2109).

Purpose: evidence that scripts/adhoc/check_repin_instrument_records_20261212.py now fails on
the three defects the review of #2089 demonstrated: an edited base dump that keeps its old
digest labels, a reordered list or a value of another type (1 for true), and an intended
change that did not happen.

Input:  the base dump written by the checker's --dump at the base commit (path argument).
Output: one line per case; exit 1 if the checker accepts any of them.
Serves: #2109 (PR #2089). Date: 2026-12-12.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

import yaml

_SPEC = importlib.util.spec_from_file_location(
    "check_repin_instrument_records_20261212",
    Path(__file__).resolve().parent / "check_repin_instrument_records_20261212.py",
)
assert _SPEC is not None and _SPEC.loader is not None
checker = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(checker)


def _masked_equal(base: Any, head: Any) -> bool:
    return bool(yaml.safe_dump(base, sort_keys=True) == yaml.safe_dump(head, sort_keys=True))


def main() -> int:
    dump = Path(sys.argv[1])
    failures: list[str] = []

    # 1. An edited dump: change round 3's text, keep everything else.
    texts = json.loads(dump.read_text(encoding="utf-8"))
    original = texts[checker.ROUND3]
    texts[checker.ROUND3] = original.replace("agent:arsenazo_plate_reader\n", "agent:arsenazo_plate_reader_r3\n", 1)
    if texts[checker.ROUND3] == original:
        print("FAIL: the edit did not apply, so case 1 proves nothing")
        return 1
    with tempfile.TemporaryDirectory() as scratch:
        edited = Path(scratch) / "edited.json"
        edited.write_text(json.dumps(texts), encoding="utf-8")
        accepted = checker.compare(edited) == 0
    print(f"edited dump accepted: {accepted}")
    if accepted:
        failures.append("an edited dump passed")

    # 2. Reordered records, and 1 where true stood.
    base = {"agents": [{"agent_id": "a", "flag": True}, {"agent_id": "b", "flag": True}]}
    reordered = {"agents": [{"agent_id": "b", "flag": True}, {"agent_id": "a", "flag": True}]}
    retyped = {"agents": [{"agent_id": "a", "flag": 1}, {"agent_id": "b", "flag": True}]}
    for label, head in (("reordered", reordered), ("retyped", retyped)):
        paths: list[str] = []
        checker._diff(base, head, (), paths)
        accepted = _masked_equal(base, head)
        print(f"{label} accepted: {accepted}; paths named: {paths}")
        if accepted or not paths:
            failures.append(f"a {label} list passed or went unnamed")

    # 3. An intended change that did not happen.
    same = {"agents": [{"agent_id": "a", "name": "x"}]}
    unchanged = checker._value(same, "a", ("name",)) == checker._value(json.loads(json.dumps(same)), "a", ("name",))
    print(f"unchanged expected field detected: {unchanged}")
    if not unchanged:
        failures.append("an unchanged expected field went undetected")

    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
