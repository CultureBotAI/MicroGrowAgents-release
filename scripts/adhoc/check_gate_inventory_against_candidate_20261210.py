"""Check that the list of files recorded before a deposit stage was removed is the whole stage.

Purpose: the recheck of surviving copies (recheck_survivors_of_removed_stages_20261210.py) looks only for the files the gate
         table lists. If the gate missed part of a stage, those files were never checked. A stage is built from a candidate
         record, so its contents are known without the stage: one file per payload entry, and the binding file. This compares
         the gate table with the tracked candidate record the stage's binding file names. Read-only.
Inputs:  --gate FILE.tsv (FILE.tsv:N reads only the first N rows), --candidate FILE.json (the tracked candidate record),
         --binding FILE (the stage's .deposit-binding.json, copied out before removal).
Outputs: a JSON report on stdout. Exit status 1 unless the binding file names the candidate record by sha256, its own sha256
         is the one the gate recorded, every payload entry is in the gate with the same path, sha256 and size, and the gate
         holds nothing else but the binding file.
Serves:  pull request #2056 and its review, issue #2058 (finding 2).
Date:    2026-12-10
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

BINDING = ".deposit-binding.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gate", required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    args = parser.parse_args(argv)
    name, _, first = args.gate.partition(".tsv:")
    with open(name + ".tsv" if first else args.gate, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    rows = rows[:int(first)] if first else rows
    gate = {row["path"]: (row["sha256"], int(row["bytes"])) for row in rows}
    record = args.candidate.read_bytes()
    candidate = json.loads(record)
    payload = {item["deposit_path"]: (item["sha256"], int(item["size_bytes"])) for item in candidate["payload_items"]}
    binding = args.binding.read_bytes()
    bound = json.loads(binding)["binding"]
    report = {
        "candidate_id": candidate["candidate_id"], "payload_entries": len(payload), "gate_rows": len(rows),
        "gate_paths_are_distinct": len(gate) == len(rows),
        "binding_names_this_candidate_record": bound["candidate_sha256"] == hashlib.sha256(record).hexdigest(),
        "binding_file_is_the_one_the_gate_recorded": gate.get(BINDING) == (hashlib.sha256(binding).hexdigest(), len(binding)),
        "payload_entries_missing_from_the_gate": sorted(path for path, identity in payload.items() if gate.get(path) != identity),
        "gate_rows_outside_the_candidate": sorted(path for path in gate if path not in payload),
    }
    print(json.dumps(report, indent=1))
    sound = report["gate_paths_are_distinct"] and report["binding_names_this_candidate_record"] and report["binding_file_is_the_one_the_gate_recorded"] \
        and not report["payload_entries_missing_from_the_gate"] and report["gate_rows_outside_the_candidate"] == [BINDING]
    return 0 if sound else 1


if __name__ == "__main__":
    sys.exit(main())
