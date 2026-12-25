"""Price PR test selection with and without import reach, using the real selector (#1882).

Purpose: test seconds per merged PR for the tier plus scripts/select_pr_tests.py, over the last 60 PRs and
         over those of the last 500 that edit source outside src/microgrowagents/provenance/.
Inputs:  a table of seconds per test module (module, tests, seconds), as written by
         scripts/adhoc/measure_pr_test_tier_1877.py --modules-tsv from a nightly job log.
Outputs: a summary on stdout. Selections use this checkout's files, not each commit's.
Usage:   uv run --no-sync python scripts/adhoc/price_import_reach_1882.py MODULES.tsv    Date: 2026-12-03.
"""

from __future__ import annotations

import ast
import functools
import statistics
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import build_critical_tier, select_pr_tests as selector  # noqa: E402

rows = [line.split("\t") for line in Path(sys.argv[1]).read_text().splitlines()[1:]]
seconds = {row[0]: float(row[2] or 0) for row in rows}
tier = set(build_critical_tier.read_list())
selector.ast = SimpleNamespace(**{**vars(ast), "parse": functools.lru_cache(None)(ast.parse)})  # type: ignore[attr-defined]
real = selector.Imports.importers


def cost(changed: list[str], imports: bool) -> float:
    selector.Imports.importers = real if imports else lambda self, changed: set()  # type: ignore[method-assign]
    chosen = selector.select(changed)
    return sum(seconds.values()) if chosen is None else sum(seconds.get(m, 0.0) for m in tier | set(chosen))


commits = subprocess.check_output(["git", "rev-list", "--first-parent", "--max-count=500", "origin/main"],
                                  text=True).split()
groups: dict[str, list[list[str]]] = {"last 60 PRs": [], "source-editing PRs of the last 500": []}
for index, sha in enumerate(commits):
    changed = selector.changed_paths(f"{sha}^1", sha)
    if index < 60:
        groups["last 60 PRs"].append(changed)
    if any(c.startswith("src/microgrowagents/") and c.endswith(".py") and "/provenance/" not in c for c in changed):
        groups["source-editing PRs of the last 500"].append(changed)
for name, changes in groups.items():
    for imports in (False, True):
        values = sorted(cost(changed, imports) for changed in changes)
        p90 = values[max(0, -(-9 * len(values) // 10) - 1)]
        print(f"{name} ({len(values)}), import reach {'on ' if imports else 'off'}: "
              f"median {statistics.median(values):.0f} s, p90 {p90:.0f} s, max {values[-1]:.0f} s", flush=True)
