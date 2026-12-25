#!/usr/bin/env python3
"""Record the pinned headline figures into the committed baseline (#109).

The pinned-figure gate reads its sources under ``outputs/``, which is local-only
by policy — so in CI, and on any fresh clone, it used to check NOTHING while
printing "every pinned figure matches its source". This writes the derived facts
(value + SHA256 of the source artifact) to ``docs/pinned_figures_baseline.json``,
which IS tracked, so the gate has evidence everywhere.

Run this ONLY when a pinned figure has legitimately changed — the gate fails
loudly on live-vs-baseline drift precisely so that re-baselining is a deliberate,
reviewed act (`just check-phrasings` will point here when it is needed). Refuses
to run unless every source artifact is present: a partial baseline would record
silence as fact. Every CHANGED value is printed as ``old -> new`` (#384) — the
one thing a reviewer must see is a value that moved; a freshness check beyond
that is the recorded residual (#385): nothing here can prove the local artifact
itself is not stale.

The artifact path comes from each figure's own ``source_path`` field — the same
field its value-computing callable reads — so the recorded sha cannot belong to
a different file than the value came from (#384; an earlier version kept a
separate path dict whose entries could silently point elsewhere).

Usage::

    just pin-figures
"""

from __future__ import annotations

import datetime
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.analysis.pinned_figures import (  # noqa: E402
    BASELINE_RELPATH,
    PINNED,
    load_baseline,
)


def main() -> int:
    previous, _problems = load_baseline(REPO)

    figures: dict[str, dict] = {}
    changes: list[str] = []
    for figure in PINNED:
        source = REPO / figure.source_path
        if not source.exists():
            print(f"REFUSING: {source} is absent — a partial baseline records silence "
                  "as fact. Build the analysis outputs first.")
            return 1
        value = figure.source(REPO)
        sha = hashlib.sha256(source.read_bytes()).hexdigest()
        prev = previous.get(figure.name)
        unchanged = (
            prev is not None
            and int(prev["value"]) == value
            and prev.get("source_sha256") == sha
        )
        figures[figure.name] = {
            "value": value,
            "source": figure.source_path,
            "source_sha256": sha,
            # recorded_at answers "how old is this FACT": it moves only when the
            # value or the evidence bytes do, so a no-op re-pin is a no-op diff (#385).
            "recorded_at": (prev["recorded_at"] if unchanged
                            else datetime.date.today().isoformat()),
        }
        if prev is not None and int(prev["value"]) != value:
            changes.append(f"  {figure.name}: {prev['value']} -> {value}  REVIEW every "
                           "document quoting this figure")

    out = REPO / BASELINE_RELPATH
    out.write_text(json.dumps({
        "_comment": (
            "Committed derived facts for the pinned-figure gate (#109): the values prose "
            "may quote, recorded from their local-only source artifacts so CI has "
            "evidence. Regenerate ONLY via `just pin-figures`, and only when a figure "
            "legitimately changed — the gate fails on live-vs-baseline drift."
        ),
        "figures": figures,
    }, indent=2) + "\n")
    for name, rec in figures.items():
        print(f"  {name}: {rec['value']}  ({rec['source']}, recorded {rec['recorded_at']})")
    if changes:
        print("\nCHANGED values — the part that needs a reviewer:")
        for line in changes:
            print(line)
    else:
        print("\nNo value changed.")
    print(f"wrote {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
