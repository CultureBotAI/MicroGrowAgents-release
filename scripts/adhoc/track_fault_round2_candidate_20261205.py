"""Copy the second fault round's candidate trial set into the repository, for the pilot runner.

Purpose: candidate c2 was assembled outside the repository (assemble_fault_round_candidate_20261205.py). The pilot
         runner (scripts/fault_round2/) needs the set tracked. This copies the cases, subject texts, made-up control
         answers and the scoring rule byte for byte, and the answer schema without its "$schema" key, which the pinned
         Claude Code rejects before calling any model (found by the first real trial on 2026-12-05). It writes a
         manifest with the source and tracked hashes and the controls the rule sends to review.
Inputs:  --candidate DIR (faults_v2.json, subject_texts.json, answer_schema.json, scorer_controls.json,
         fault_outcome_v2.py, checks.json).
Outputs: provenance/fault_round2/{faults_v2.json, subject_texts.json, answer_schema.json, scorer_controls.json,
         set_manifest.json} and scripts/fault_round2/fault_outcome_v2.py. Refuses to overwrite a file that differs.
Serves:  issue #1962. Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/track_fault_round2_candidate_20261205.py --candidate DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "provenance/fault_round2"
RULE = ROOT / "scripts/fault_round2/fault_outcome_v2.py"
COPIED = ("faults_v2.json", "subject_texts.json", "scorer_controls.json")


def sha256(data: bytes) -> str:
    """Hex digest of some bytes."""
    return hashlib.sha256(data).hexdigest()


def place(target: Path, data: bytes) -> None:
    """Write a file, refusing to replace one that differs."""
    if target.exists() and target.read_bytes() != data:
        raise SystemExit(f"{target} exists and differs; refusing to overwrite")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def main() -> int:
    """Copy the set and write its manifest."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    source = args.candidate.resolve()
    hashes = {}
    for name in COPIED:
        data = (source / name).read_bytes()
        place(DATA / name, data)
        hashes[name] = {"candidate_sha256": sha256(data), "tracked_sha256": sha256(data)}
    rule = (source / "fault_outcome_v2.py").read_bytes()
    place(RULE, rule)
    hashes["fault_outcome_v2.py"] = {"candidate_sha256": sha256(rule), "tracked_sha256": sha256(rule),
                                     "tracked_at": str(RULE.relative_to(ROOT))}
    raw = (source / "answer_schema.json").read_bytes()
    schema = json.loads(raw)
    schema.pop("$schema", None)
    sent = (json.dumps(schema, indent=2) + "\n").encode("utf-8")
    place(DATA / "answer_schema.json", sent)
    hashes["answer_schema.json"] = {"candidate_sha256": sha256(raw), "tracked_sha256": sha256(sent),
                                    "change": 'the "$schema" key is removed; nothing else'}
    checks = json.loads((source / "checks.json").read_text(encoding="utf-8"))
    manifest = {
        "status": "candidate for a pilot; nothing registered, nothing tagged",
        "candidate": source.name,
        "made_by": "scripts/adhoc/track_fault_round2_candidate_20261205.py",
        "files": hashes,
        "controls_sent_to_review": sorted(row["id"] for row in checks["controls_sent_to_review"]),
    }
    place(DATA / "set_manifest.json", (json.dumps(manifest, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"files": sorted(hashes), "controls_sent_to_review": len(manifest["controls_sent_to_review"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
