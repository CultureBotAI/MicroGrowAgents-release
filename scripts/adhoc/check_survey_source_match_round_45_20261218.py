"""Check, for the 44 surveyed answers of the round of 45, how the survey builder and the rule matched the tested source.

Purpose: an outside review (2026-12-18) noted that `build_review_survey.py` picks the assessment to
show in full by an exact match of `source`, and shows every assessment when none matches, while
`fault_outcome_v2.py` matches after strip and casefold. This counts, per item, the assessments each
way of matching finds, so that the items where the two differ, or where the survey fell back to
showing every assessment, are known. The builder looks in the answer after masking it (model ids,
the run id, makers' names and rule labels replaced), so this check masks the answer with the
builder's own function and hidden list before it looks (#2297). An answer file whose hash is not
the key's is refused.

Inputs: the round's key (item, model, arm, case, run_id, rule_outcome, answer_sha256), the round's
results folder (sessions/<run_id>/answer.json) and the declared list of models and cases.
Outputs: text on stdout. Writes nothing.

Serves: the review after PR #2286 (#2019). Date: 2026-12-18.

Usage: uv run python scripts/adhoc/check_survey_source_match_round_45_20261218.py KEY.tsv RESULTS_DIR FAULTS.json
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fault_round2"))

import build_review_survey  # noqa: E402


def main(argv: list[str]) -> int:
    key_path, results, faults_path = Path(argv[0]), Path(argv[1]), Path(argv[2])
    faults = json.loads(faults_path.read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in faults["cases"]}
    models = [model["id"] for model in faults["models"]]
    with key_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    kinds: Counter[str] = Counter()
    for row in rows:
        answer_bytes = (results / "sessions" / row["run_id"] / "answer.json").read_bytes()
        if hashlib.sha256(answer_bytes).hexdigest() != row["answer_sha256"]:
            raise SystemExit(f"{row['item']}: the answer file is not the one the key names")
        answer = json.loads(answer_bytes)
        target = cases[row["case"]]["observation"].get("source")
        shown, _ = build_review_survey.masked_answer(answer, [*models, row["run_id"]])  # what the builder looked in
        exact = sum(entry["source"] == target for entry in shown["evidence_assessments"])
        entries = answer["evidence_assessments"]  # what the rule looked in
        folded = sum(entry["source"].strip().casefold() == str(target).strip().casefold() for entry in entries)
        kind = ("one exact match" if exact == 1 and folded == 1
                else f"as the builder matched {exact}, after strip and casefold {folded}, of {len(entries)}")
        kinds[kind] += 1
        if kind != "one exact match":
            print(f"{row['item']}\t{row['model']}\t{row['arm']}\t{row['case']}\t{row['rule_outcome']}\t{kind}")
    print(dict(kinds))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
