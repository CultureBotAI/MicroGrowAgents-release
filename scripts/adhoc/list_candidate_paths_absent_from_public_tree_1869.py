"""List the 2026-11-26 record paths a deposit candidate names, and whether a public tree has them.

Purpose: the check behind issue #1869. It walks every string field of a candidate record, finds
repository paths under provenance/, docs/ or scripts/ that name the 2026-11-26 candidate's records
(``2026-11-26`` or ``20261126`` in the path), and reports for each whether it exists in a built
public clean tree, with the fields that name it (list indices collapsed to ``[]``).

Inputs: the candidate record (e.g. provenance/deposit/candidate_2026-12-01.json) and the root of a
public tree built by scripts/adhoc/build_public_clean_tree_20261116.py.
Output: one line per path on stdout: IN TREE or ABSENT, the path, the naming fields.
Run on 2026-12-01 (US Pacific) against a tree built from 98934986, during the review of PR #1868.

Usage: python3 -I scripts/adhoc/list_candidate_paths_absent_from_public_tree_1869.py RECORD TREE
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path

USAGE = "usage: python3 -I scripts/adhoc/list_candidate_paths_absent_from_public_tree_1869.py RECORD TREE"
PATTERN = re.compile(
    r"(?:provenance|docs|scripts)/[A-Za-z0-9_./-]*(?:2026-11-26|20261126)[A-Za-z0-9_./-]*"
)


def string_fields(node: object, path: str = "") -> Iterator[tuple[str, str]]:
    """Yield (field path, value) for every string in a JSON value."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from string_fields(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from string_fields(value, f"{path}[{index}]")
    elif isinstance(node, str):
        yield path, node


def main(argv: list[str]) -> int:
    """Print each matching path, whether the tree has it, and the fields that name it."""
    if len(argv) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    record = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    tree = Path(argv[1])
    named: dict[str, set[str]] = {}
    for field, value in string_fields(record):
        for match in PATTERN.findall(value):
            named.setdefault(match.rstrip("."), set()).add(re.sub(r"\[\d+\]", "[]", field))
    for path, fields in sorted(named.items()):
        state = "IN TREE" if (tree / path).exists() else "ABSENT "
        print(f"{state}  {path}  <- {', '.join(sorted(fields))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
