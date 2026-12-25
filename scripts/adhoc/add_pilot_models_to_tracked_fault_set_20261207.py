"""Append two models to the tracked trial set of the second fault round's pilot, and say so in its manifest.

Purpose: claude-opus-5-5 refused 5 of its 6 L0 pilot trials through the gateway (2026-12-07). The owner decided the
         same day to run claude-sonnet-5-5 and claude-fable-5-2 as well. The tracked cases file was a byte-for-byte
         copy of candidate c2; this appends the two models to its "models" list and changes nothing else. The set
         manifest keeps the candidate's hash, takes the new tracked hash and states the change. The script first
         checks that the tracked file is still the candidate's, and afterwards that removing the two models gives
         the candidate's bytes back. It makes no model call and reads nothing outside the repository.
Inputs:  provenance/fault_round2/{faults_v2.json, set_manifest.json}.
Outputs: the same two files, rewritten. Refuses to run twice.
Serves:  issue #1962. Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/add_pilot_models_to_tracked_fault_set_20261207.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "provenance/fault_round2"
HARNESS = "claude-code through the institutional gateway"
WHY = ("added by the owner's decision of 2026-12-07, after claude-opus-5-5 refused 5 of its 6 L0 pilot trials on this "
       "route; a current model on the same harness and route as the others; ")
ADDED = [
    {"id": "claude-sonnet-5-5", "harness": HARNESS, "effort_flag": "high", "status": "pending pilot",
     "note": WHY + "not run in the first round, so how often it refuses is not measured; every refusal is a recorded "
                   "outcome"},
    {"id": "claude-fable-5-2", "harness": HARNESS, "effort_flag": "high", "status": "pending pilot",
     "note": WHY + "not run in the first round, where its predecessor claude-fable-5-1 gave 29 valid answers in 128 "
                   "attempts, so refusals are expected; every refusal is a recorded outcome"},
]


def as_assembled(faults: dict) -> bytes:
    """The bytes the candidate's assembly script writes for a cases file."""
    return (json.dumps(faults, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main() -> int:
    """Append the models and update the manifest."""
    path, manifest_path = DATA / "faults_v2.json", DATA / "set_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    row = manifest["files"]["faults_v2.json"]
    before = path.read_bytes()
    if hashlib.sha256(before).hexdigest() != row["candidate_sha256"] or row["tracked_sha256"] != row["candidate_sha256"]:
        raise SystemExit("the tracked cases file is not the candidate's copy; refusing to edit it")
    faults = json.loads(before)
    if as_assembled(faults) != before:
        raise SystemExit("the tracked cases file is not written as the assembly script writes it; refusing to edit it")
    faults["models"] = [*faults["models"], *ADDED]
    after = as_assembled(faults)
    without = {**faults, "models": [model for model in faults["models"] if model not in ADDED]}
    if as_assembled(without) != before:
        raise SystemExit("removing the added models does not give the candidate's file back")
    row["tracked_sha256"] = hashlib.sha256(after).hexdigest()
    row["change"] = ("two models appended to the model list by the owner's decision of 2026-12-07 (claude-sonnet-5-5, "
                     "claude-fable-5-2); nothing else: without them the file is the candidate's, byte for byte")
    manifest["made_by"] = [manifest["made_by"], "scripts/adhoc/add_pilot_models_to_tracked_fault_set_20261207.py"]
    path.write_bytes(after)
    manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"models": [model["id"] for model in faults["models"]], "tracked_sha256": row["tracked_sha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
