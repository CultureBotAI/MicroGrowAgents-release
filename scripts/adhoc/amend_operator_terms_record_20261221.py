#!/usr/bin/env python3
"""Amend the operator-terms record: a regenerated table (#2318), the model objects (#1852).

Purpose: the record of the terms stated on 2026-11-30 lists ten cited result files that carry
    those terms by inference, each with its identity. One of them,
    outputs/round2_metric_sensitivity/metric_definitions.tsv, was regenerated after the caption
    phrase for an attested wavelength changed (#2161), and the 2026-12-21 deposit candidate
    carries the new bytes. This script puts the new identity in that row, keeps the earlier one
    beside it with the reason, and adds a dated amendment to the record. A second amendment
    says that the deposit leaves out the 590 nm run's three model objects since the
    2026-12-22 candidate; the record's note of 2026-11-30, which gives the earlier decision,
    is not changed. The operator's statements and every other row stay as they were.
Inputs:  --record, the record (default provenance/deposit/operator_terms_2026-11-30.json).
Outputs: the record, rewritten once. A record that is already amended is refused. With --check
    nothing is written: the tracked record must equal the amendment of its earlier state.
Serves:  #2318, #2054, #2161, #1852, #2316. Date: 2026-12-21; the second amendment 2026-12-22.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
RECORD = "provenance/deposit/operator_terms_2026-11-30.json"
TABLE = "outputs/round2_metric_sensitivity/metric_definitions.tsv"
#: The identity the record had, which the candidates up to 2026-12-04 carry.
BEFORE = ("3858d42b700f64af561230dfb0e5aa088dab2574a961305cd2a96bf4fd2caf5e", 7559)
#: The regenerated file's, which the 2026-12-21 candidate carries.
AFTER = ("2985424ba56516a3e09193fcf27dfb9b1c92b6430cedb193d94ec6186446adb8", 7484)
REGENERATED = {
    "after": "#2161",
    "difference": "the caption phrase for an attested wavelength, in three places",
    "earlier_sha256": BEFORE[0],
    "earlier_size_bytes": BEFORE[1],
}
AMENDMENT = {
    "on": "2026-12-21",
    "issue": "#2318",
    "what": (
        f"The row of {TABLE} among the inherited cited results gives the identity of the "
        "regenerated file, which the deposit candidate of 2026-12-21 carries. The row keeps the "
        "earlier identity. The inference that the file carries the collection's terms is the "
        "same for both. The operator's statements and every other row are unchanged."
    ),
}
#: The owner's decision of 2026-12-22, which takes back the one the record's note gives.
MODELS_AMENDMENT = {
    "on": "2026-12-22",
    "issue": "#1852",
    "what": (
        "The 590 nm run's three model objects (art.cpkl, art_exploitation.cpkl and "
        "art_exploration.cpkl) are left out of the deposit candidates from the one of 2026-12-22 "
        "on, by the owner's decision of 2026-12-22. The note under art_files gives the earlier "
        "decision of 2026-11-30 to deposit them, which the candidates of 2026-12-01 to "
        "2026-12-21 follow; it stands as it was recorded. The operator named the three files "
        "among those that may also be left out and has stated no terms for them. The operator's "
        "statements and every row are unchanged."
    ),
}
AMENDMENTS = (AMENDMENT, MODELS_AMENDMENT)


def _row(record: dict[str, Any]) -> dict[str, Any]:
    """The table's one row, which is among the inherited files and nowhere else."""
    stated = [e for g in record["covered"] for e in g["files"] if e["repository_path"] == TABLE]
    rows = [e for g in record["inherited"] for e in g["files"] if e["repository_path"] == TABLE]
    if stated or len(rows) != 1:
        raise ValueError(f"expected one inherited row for {TABLE}")
    return rows[0]


def amend(record: dict[str, Any]) -> dict[str, Any]:
    """The record with the regenerated identity in the table's row and both amendments listed."""
    if "amendments" in record:
        raise ValueError("the record is already amended")
    out = copy.deepcopy(record)
    row = _row(out)
    if (row["sha256"], row["size_bytes"]) != BEFORE or "regenerated" in row:
        raise ValueError(f"the row of {TABLE} does not have the earlier identity")
    row["sha256"], row["size_bytes"] = AFTER
    row["regenerated"] = dict(REGENERATED)
    out["amendments"] = [dict(amendment) for amendment in AMENDMENTS]
    return out


def earlier(record: dict[str, Any]) -> dict[str, Any]:
    """The record as it was before the amendments; refuses a record without exactly these."""
    if record.get("amendments") != list(AMENDMENTS):
        raise ValueError("the record does not carry these amendments and no other")
    out = copy.deepcopy(record)
    row = _row(out)
    if (row["sha256"], row["size_bytes"]) != AFTER or row.get("regenerated") != REGENERATED:
        raise ValueError(f"the row of {TABLE} does not have the regenerated identity")
    row["sha256"], row["size_bytes"] = BEFORE
    del row["regenerated"], out["amendments"]
    return out


def serialise(record: dict[str, Any]) -> str:
    """The record's text, as the record's builder wrote it."""
    return json.dumps(record, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--record", type=Path, default=REPO / RECORD)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = args.record.read_text(encoding="utf-8")
    record = json.loads(text)
    if args.check:
        if serialise(amend(earlier(record))) != text:
            raise SystemExit("the record is not the amendment of its earlier state")
        print(json.dumps({"check": "identical"}))
        return 0
    args.record.write_text(serialise(amend(record)), encoding="utf-8")
    print(json.dumps({"amended": TABLE}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
