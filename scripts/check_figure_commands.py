#!/usr/bin/env python3
"""Verify every figure command recorded in REPRODUCIBILITY.md can actually reach its script.

Catches the failure mode that motivated it (#175): a command that SUCCEEDS while silently
ignoring its flags, so a reader following the manuscript regenerates a different figure and
gets no error. Static only — nothing is executed, because running figure generation would
rewrite published artifacts.

    uv run python scripts/check_figure_commands.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

from microgrowagents.analysis.figure_commands import check_reproducibility

REPO = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--doc", type=Path, default=REPO / "REPRODUCIBILITY.md")
    args = ap.parse_args()

    problems = check_reproducibility(args.doc, REPO)
    if not problems:
        print(f"✓ every figure command in {args.doc.name} resolves against its script")
        return 0
    print(f"✗ {len(problems)} recorded figure command(s) cannot work:\n")
    for p in problems:
        print(f"  {p.render()}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
