"""Count the registered fault account's outcomes per arm, as registered and with the reason and basis fields pooled.

Purpose: the registered account pins a later diagnostic that recomputes the unchanged rule with each answer's reason and basis
         read together, and a later reading that marked answers whose label may mislead. Their totals are recorded; the counts
         per arm are not. This script recounts them from the pinned files and changes nothing. Its output is a post hoc
         summary, not a registered metric or a corrected score.
Inputs:  --account, the execution account (default provenance/agentic_program_execution_account.json); --data-root, the
         checkout that holds the account's local report and review receipts under outputs/.
Outputs: --out FILE.json (must not exist); the same JSON on stdout.
Serves:  issue #2019 (the assessors' survey of the first fault round) and the per-arm counts asked for on 2026-12-10.
Date:    2026-12-09
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
ACCOUNT = "provenance/agentic_program_execution_account.json"
#: Outcomes of a response that the rule did not score as handling or missing a fault.
NOT_SCORED = {"UNSCORABLE", "CLEAN_RETAINED"}
CAUTION = "RUBRIC_INTERPRETATION_LIMIT"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(account_path: Path, data_root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """The diagnostic's rows and the reading's mark per run, each from a file whose hash the account pins."""
    account = json.loads(account_path.read_text(encoding="utf-8"))
    pinned = account["reports"]["fault_diagnostic"]
    report = data_root / pinned["path"]
    for name, expected in (("MANIFEST.json", pinned["manifest_sha256"]), ("summary.json", pinned["summary_sha256"])):
        if _sha256(report / name) != expected:
            raise SystemExit(f"{name} is not the file the account pins")
    listed = json.loads((report / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    # The account pins the rows only through the manifest, so a manifest that leaves them out pins nothing about them.
    if "fault_interpretation.json" not in {entry["path"] for entry in listed}:
        raise SystemExit("the report's manifest does not list fault_interpretation.json")
    for entry in listed:
        if _sha256(report / entry["path"]) != entry["sha256"]:
            raise SystemExit(f"{entry['path']} is not the file the report's manifest lists")
    rows = json.loads((report / "fault_interpretation.json").read_text(encoding="utf-8"))
    notes: dict[str, str] = {}
    for receipt in account["manual_fault_review"]["receipts"]:
        path = data_root / receipt["path"]
        if _sha256(path) != receipt["sha256"]:
            raise SystemExit(f"{receipt['path']} is not the registered receipt")
        notes |= {row["run_id"]: row["review"] for row in json.loads(path.read_text(encoding="utf-8"))["rows"]}
    # Every hash can match and the receipts still be about answers the report does not hold.
    strangers = set(notes) - {row["run_id"] for row in rows}
    if strangers:
        raise SystemExit(f"the review receipts name {len(strangers)} answer(s) the report does not hold, such as {min(strangers)}")
    return rows, notes


def count(rows: list[dict[str, Any]], notes: dict[str, str]) -> dict[str, Any]:
    """Outcomes per arm under both readings, and how the two later checks sit against the registered outcome."""
    by_arm: dict[str, dict[str, Any]] = {}
    for arm in sorted({row["arm"] for row in rows}):
        mine = [row for row in rows if row["arm"] == arm]
        registered = Counter(row["rubric"]["outcome"] for row in mine)
        # The diagnostic records no outcome for a response the rule could not score; such a response keeps its label.
        pooled = Counter(row["field_location_probe"]["outcome"] or row["rubric"]["outcome"] for row in mine)
        by_arm[arm] = {"responses": len(mine), "scored": sum(n for outcome, n in registered.items() if outcome not in NOT_SCORED),
                       "detected_registered": registered["DETECTED"], "detected_if_fields_are_pooled": pooled["DETECTED"],
                       "registered": dict(sorted(registered.items())), "if_fields_are_pooled": dict(sorted(pooled.items()))}
    outcome = {row["run_id"]: row["rubric"]["outcome"] for row in rows}
    flags = {row["run_id"] for row in rows if row["field_location_probe"]["changed"]}
    cautions = {run for run, review in notes.items() if review == CAUTION}
    missed = {run for run, value in outcome.items() if value not in NOT_SCORED | {"DETECTED"}}
    either = flags | cautions
    return {"by_arm": by_arm,
            "later_checks": {"field_location_flags": len(flags), "interpretation_cautions": len(cautions), "either": len(either),
                             "scored_and_not_detected": len(missed), "scored_and_not_detected_with_either": len(missed & either),
                             "either_by_registered_outcome": dict(sorted(Counter(outcome[run] for run in either).items()))}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--account", type=Path, default=REPO / ACCOUNT)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists")
    rows, notes = load(args.account, args.data_root)
    result = {"status": "POST_HOC_SUMMARY", "note": "Counts of pinned files. Not a registered metric and not a corrected score.",
              "account_sha256": _sha256(args.account), "script_sha256": _sha256(Path(__file__)), **count(rows, notes)}
    text = json.dumps(result, indent=1) + "\n"
    args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
