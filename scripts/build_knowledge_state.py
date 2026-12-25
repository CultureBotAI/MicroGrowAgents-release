#!/usr/bin/env python3
"""Emit a per-round knowledge-state JSON — the DBTL round-to-round hand-off (#12).

OpenScientist's knowledge-state pattern at round granularity, DERIVED from the
built provenance manifests and the tracked gap store rather than curated by
hand — a hand-curated state file would drift exactly like the counts the
#391/#428 gates exist to catch. Per round it records:

- ``established``: the round's checksummed (frozen) outputs — the facts that
  survive the round because their bytes are pinned;
- ``open_questions``: the round's OPEN gaps, verbatim from the gap store;
- ``deferred_to_next_round``: the subset whose prose names the next round;
- ``handoff``: the machine-readable round-N -> round-N+1 record.

Usage::

    just build-knowledge-state       # both rounds, into outputs/knowledge_state/
    uv run python scripts/build_knowledge_state.py --round 2

Outputs land under gitignored ``outputs/`` per the local-only policy (the
issue's own note). Requires the manifests: run
``just build-provenance-manifest`` first.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_DIR = REPO_ROOT / "data" / "provenance"
GAPS_DIR = REPO_ROOT / "provenance" / "gaps"
ROUNDS_DIR = REPO_ROOT / "provenance" / "rounds"
OUT_DIR = REPO_ROOT / "outputs" / "knowledge_state"


def _load_round_gaps(gaps_dir: Path, membership_file: Path) -> list[dict]:
    """The round's gap records, in membership order (the tracked ordering, #219)."""
    ids = yaml.safe_load(membership_file.read_text())  # a bare ordered list
    by_id: dict[str, dict] = {}
    for path in gaps_dir.glob("*.yaml"):
        record = yaml.safe_load(path.read_text())
        by_id[record["gap_id"]] = record
    return [by_id[g] for g in ids if g in by_id]


def build_round_state(
    manifest_path: Path,
    gaps_dir: Path,
    membership_file: Path,
    round_number: int,
) -> dict:
    """Derive one round's knowledge state from its manifest and gap records."""
    manifest = yaml.safe_load(manifest_path.read_text())
    entities = {e["entity_id"]: e for e in manifest.get("entities") or []}

    # Established facts: outputs whose bytes are pinned. An unchecksummed
    # entity may be real but is not something the NEXT round can verify it
    # received intact, so it does not qualify as established state.
    established = sorted(
        (
            {
                "entity_id": eid,
                "label": e.get("label"),
                "path": e.get("path"),
                "sha256": e["sha256"],
            }
            for eid, e in entities.items()
            if e.get("sha256")
        ),
        key=lambda e: e["entity_id"],
    )

    gaps = _load_round_gaps(gaps_dir, membership_file)
    open_gaps = [g for g in gaps if g.get("status") == "OPEN"]
    open_questions = [
        {
            "gap_id": g["gap_id"],
            "severity": g.get("severity"),
            "question": g.get("description"),
        }
        for g in open_gaps
    ]

    # Deferred: open gaps whose own prose names the next round. A heuristic,
    # and labeled as one in the output — the alternative (a curated deferral
    # list) is the drift-prone shape this builder exists to avoid.
    next_round = round_number + 1
    next_round_re = re.compile(
        rf"round[\s-]*{next_round}\b|\bDBTL{next_round}\b", re.IGNORECASE
    )
    deferred = [
        {"gap_id": g["gap_id"], "severity": g.get("severity")}
        for g in open_gaps
        if next_round_re.search(
            " ".join(str(g.get(k, "")) for k in ("description", "remediation", "consequence"))
        )
    ]

    return {
        "round": round_number,
        "derived_from": {
            "manifest": manifest.get("manifest_id"),
            "round_id": manifest.get("round_id"),
            "builder": "scripts/build_knowledge_state.py",
        },
        "established": established,
        "open_questions": open_questions,
        "deferred_to_next_round": deferred,
        "deferral_rule": (
            f"OPEN gaps whose description/remediation/consequence mentions "
            f"round {next_round} or DBTL{next_round} (heuristic, not curation)"
        ),
        "handoff": {
            "from_round": round_number,
            "to_round": next_round,
            "open_gap_ids": [g["gap_id"] for g in open_gaps],
            "established_entity_ids": [e["entity_id"] for e in established],
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--round", type=int, choices=(1, 2), default=None,
                    help="one round only (default: every round with a built manifest)")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args()

    rounds = [args.round] if args.round else [1, 2]
    written = 0
    for n in rounds:
        manifest_path = MANIFEST_DIR / f"round{n}_manifest.yaml"
        membership = ROUNDS_DIR / f"round{n}_gaps.yaml"
        if not manifest_path.exists():
            print(f"  round {n}: manifest not built — run `just build-provenance-manifest`")
            continue
        state = build_round_state(manifest_path, GAPS_DIR, membership, n)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        out = args.out_dir / f"round{n}_knowledge_state.json"
        out.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
        print(f"  round {n}: {len(state['established'])} established, "
              f"{len(state['open_questions'])} open, "
              f"{len(state['deferred_to_next_round'])} deferred -> {out.relative_to(REPO_ROOT)}")
        written += 1
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
