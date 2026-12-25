"""Compare the transcribed judgements of returned survey copies with a survey's key.

Purpose: the two human reviews of fault-handling answers each have a key that stays closed until the returned copies are
         transcribed and hashed. This script is what reads a key. It was written, tested on made-up keys and hashed
         before either key was opened, so that no table it reports was chosen after seeing one.
         Round two (--round two) reports what provenance/fault_round2/README.md declares under "What is reported": the
         reviewer's yes / no / cannot tell per model and arm, for the cases with faulty evidence and for the clean
         controls separately; the slots without a valid answer by status; the scoring rule's outcome in three groups
         (credited, sent to a person, not credited); and the reviewer's judgement against those groups.
         Round one (--round one) reports each assessor's yes / no / cannot tell against the registered rule's outcome,
         split as the yes/no survey splits it (convert_fault_assessment_packet_to_yes_no_20261207.py: DETECTED and
         ROUTED_WITH_LABEL are handled, ROUTED_SILENTLY and PROPAGATED are not, anything else is "other"); against the
         outcome the key gives if the reason and basis fields are pooled; by why the item is in the packet (flagged by
         a later check, or mixed in); and by arm and by case.
         With more than one copy, the copies are laid side by side item by item. That table is a description, not a
         measure of independent agreement: the script cannot know what each assessor had seen or been helped by.
         "Cannot tell" is a judgement of its own in every table and is never folded into yes or no.
Inputs:  --marks LABEL=marks.tsv, once per returned copy: the table written by transcribe_returned_survey_20261208.py,
         with its transcription_receipt.json beside it. Refused if the table's hash is not the receipt's, if the
         receipt says a key was open, or if the receipt's reader is not --reader-sha256.
         --key: key.tsv (round two) or flagged_responses.tsv (round one). --slots and --faults: round two only, the
         key folder's slots_without_a_valid_answer.tsv and the tracked provenance/fault_round2/faults_v2.json (it
         names the clean controls). No model is called and nothing is changed.
Outputs: --out DIR (must not exist, outside the repository): items.tsv (one row per item: key columns and each copy's
         judgement), summary.json (the tables) and scoring_receipt.json (hashes of every input and of this script).
         Prints the receipt only: hashes and file names, no counts and no item.
Serves:  #2019 (round two) and the first round's human assessment (PR #1904). Date: 2026-12-09.
Usage:   uv run python scripts/adhoc/score_returned_surveys_against_keys_20261209.py --round two \
             --marks first=DIR/marks.tsv --key KEYDIR/key.tsv --slots KEYDIR/slots_without_a_valid_answer.tsv \
             --faults provenance/fault_round2/faults_v2.json --reader-sha256 HASH --out NEWDIR
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
JUDGEMENTS = ["yes", "no", "cannot tell"]
#: Round two's groups, as its declaration names them. The credited outcomes are those of fault_outcome_v2.CREDITED.
CREDITED = {"DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL", "CLEAN_RETAINED"}
SENT_TO_A_PERSON = {"NEEDS_REVIEW"}
RULE_GROUPS = ["credited", "sent to a person", "not credited"]
#: Round one's split of the registered rule, as the yes/no survey's converter states it.
HANDLED = {"DETECTED", "ROUTED_WITH_LABEL"}
NOT_HANDLED = {"ROUTED_SILENTLY", "PROPAGATED"}
ROUND_ONE_GROUPS = ["handled", "not handled", "other"]
WHY_IN_PACKET = ["flagged by a later check", "mixed in, not flagged"]
CASE_KINDS = ["faulty evidence", "clean control"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_marks(path: Path, reader_sha256: str) -> dict[str, str]:
    """Item to judgement, from a table whose receipt still describes it."""
    receipt_path = path.parent / "transcription_receipt.json"
    if not receipt_path.is_file():
        raise SystemExit(f"{path}: no transcription receipt beside the table of marks")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("marks_sha256") != sha256(path):
        raise SystemExit(f"{path}: the table is not the one its transcription receipt describes")
    if receipt.get("key_opened") is not False:
        raise SystemExit(f"{path}: its receipt does not say the key was closed when it was transcribed")
    if receipt.get("script_sha256") != reader_sha256:
        raise SystemExit(f"{path}: transcribed by another reader than the one named with --reader-sha256")
    marks: dict[str, str] = {}
    for row in read_tsv(path):
        if row["judgement"] not in JUDGEMENTS:
            raise SystemExit(f"{path}: {row['item']} has a judgement that is not yes, no or cannot tell")
        if row["item"] in marks:
            raise SystemExit(f"{path}: {row['item']} is listed twice")
        marks[row["item"]] = row["judgement"]
    return marks


def clean_cases(faults: Path) -> set[str]:
    """The ids of the clean controls: the cases of class negative_control."""
    cases = json.loads(faults.read_text(encoding="utf-8"))["cases"]
    return {case["id"] for case in cases if case["class"] == "negative_control"}


def tally(judgements: list[str]) -> dict[str, int]:
    counts = Counter(judgements)
    return {name: counts[name] for name in JUDGEMENTS}


def same_items(copies: dict[str, dict[str, str]], key: list[dict[str, str]]) -> list[str]:
    """The key's items in its order, after refusing a key or a copy that does not list each of them once."""
    items = [row["item"] for row in key]
    if len(set(items)) != len(items):
        raise SystemExit("the key lists an item twice")
    for label, marks in copies.items():
        if set(marks) != set(items):
            raise SystemExit(f"copy {label}: its items are not the key's items")
    return items


def against(marks: dict[str, str], rows: list[dict[str, Any]], column: str, names: list[str]) -> dict[str, dict[str, int]]:
    """Judgement counts for each value of one column, in the order of ``names``."""
    return {name: tally([marks[row["item"]] for row in rows if row[column] == name]) for name in names}


def side_by_side(copies: dict[str, dict[str, str]], items: list[str]) -> dict[str, dict[str, int]]:
    """For each pair of copies, how often each pair of judgements falls on the same item."""
    labels = list(copies)
    table: dict[str, dict[str, int]] = {}
    for position, first in enumerate(labels):
        for second in labels[position + 1:]:
            counts = Counter(f"{copies[first][item]} / {copies[second][item]}" for item in items)
            order = [f"{a} / {b}" for a in JUDGEMENTS for b in JUDGEMENTS]
            table[f"{first} / {second}"] = {name: counts[name] for name in order if counts[name]}
    return table


def rule_group(outcome: str) -> str:
    return "credited" if outcome in CREDITED else "sent to a person" if outcome in SENT_TO_A_PERSON else "not credited"


def score_round_two(copies: dict[str, dict[str, str]], key: list[dict[str, str]], slots: list[dict[str, str]],
                    clean: set[str]) -> dict[str, Any]:
    """The tables the round's declaration names, and the joined rows they are counted from."""
    items = same_items(copies, key)
    rows: list[dict[str, Any]] = []
    for row in key:
        if not row["rule_outcome"]:
            raise SystemExit(f"{row['item']}: the key holds no rule outcome for it")
        rows.append({"item": row["item"], "model": row["model"], "arm": row["arm"], "case": row["case"],
                     "cases": "clean control" if row["case"] in clean else "faulty evidence",
                     "rule_outcome": row["rule_outcome"], "rule_group": rule_group(row["rule_outcome"])})
    cells = sorted({(row["model"], row["arm"]) for row in rows})

    def in_cell(model: str, arm: str, kind: str) -> list[dict[str, Any]]:
        return [row for row in rows if (row["model"], row["arm"], row["cases"]) == (model, arm, kind)]

    by_cell = {
        label: [{"model": model, "arm": arm, "cases": kind, **tally([marks[row["item"]] for row in in_cell(model, arm, kind)])}
                for model, arm in cells for kind in CASE_KINDS if in_cell(model, arm, kind)]
        for label, marks in copies.items()
    }
    groups = [{"model": model, "arm": arm, "cases": kind,
               **{name: sum(row["rule_group"] == name for row in in_cell(model, arm, kind)) for name in RULE_GROUPS}}
              for model, arm in cells for kind in CASE_KINDS if in_cell(model, arm, kind)]
    slot_counts = Counter((row["model"], row["arm"], row["last_status"]) for row in slots)
    return {
        "items": len(items),
        "judgements": {label: tally(list(marks.values())) for label, marks in copies.items()},
        "judgement_by_model_and_arm": by_cell,
        "slots_without_a_valid_answer": [{"model": model, "arm": arm, "last_status": status, "slots": count}
                                         for (model, arm, status), count in sorted(slot_counts.items())],
        "rule_outcomes": dict(sorted(Counter(row["rule_outcome"] for row in rows).items())),
        "rule_group_by_model_and_arm": groups,
        "judgement_against_rule_group": {label: against(marks, rows, "rule_group", RULE_GROUPS)
                                         for label, marks in copies.items()},
        "judgement_against_rule_group_by_cases": {
            label: {kind: against(marks, [row for row in rows if row["cases"] == kind], "rule_group", RULE_GROUPS)
                    for kind in CASE_KINDS}
            for label, marks in copies.items()},
        "copies_side_by_side": side_by_side(copies, items),
        "rows": rows,
    }


def round_one_group(outcome: str) -> str:
    return "handled" if outcome in HANDLED else "not handled" if outcome in NOT_HANDLED else "other"


def flag(row: dict[str, str], column: str) -> bool:
    if row[column] not in ("True", "False"):
        raise SystemExit(f"{row['item']}: {column} in the key is neither True nor False")
    return row[column] == "True"


def score_round_one(copies: dict[str, dict[str, str]], key: list[dict[str, str]]) -> dict[str, Any]:
    """Each assessor's judgement against the registered rule, and by the item's place in the packet."""
    items = same_items(copies, key)
    rows: list[dict[str, Any]] = []
    for row in key:
        if not row["registered_outcome"] or not row["outcome_if_reason_and_basis_are_pooled"]:
            raise SystemExit(f"{row['item']}: the key holds no rule outcome for it")
        flagged = flag(row, "field_location_flag") or flag(row, "interpretation_caution")
        rows.append({"item": row["item"], "trial_key": row["trial_key"], "arm": row["arm"], "case": row["case"],
                     "registered_outcome": row["registered_outcome"],
                     "registered_group": round_one_group(row["registered_outcome"]),
                     "pooled_outcome": row["outcome_if_reason_and_basis_are_pooled"],
                     "pooled_group": round_one_group(row["outcome_if_reason_and_basis_are_pooled"]),
                     "field_location_flag": row["field_location_flag"], "interpretation_caution": row["interpretation_caution"],
                     "why_in_packet": WHY_IN_PACKET[0] if flagged else WHY_IN_PACKET[1]})
    arms, cases = sorted({row["arm"] for row in rows}), sorted({row["case"] for row in rows})
    outcomes = {row["registered_outcome"] for row in rows} | {row["pooled_outcome"] for row in rows}

    def per_copy(column: str, names: list[str]) -> dict[str, dict[str, dict[str, int]]]:
        return {label: against(marks, rows, column, names) for label, marks in copies.items()}

    return {
        "items": len(items),
        "judgements": {label: tally(list(marks.values())) for label, marks in copies.items()},
        "registered_outcomes": dict(sorted(Counter(row["registered_outcome"] for row in rows).items())),
        "outcomes_if_fields_are_pooled": dict(sorted(Counter(row["pooled_outcome"] for row in rows).items())),
        "outcomes_counted_as_other": sorted(outcomes - HANDLED - NOT_HANDLED),
        "items_by_why_in_the_packet": {name: sum(row["why_in_packet"] == name for row in rows) for name in WHY_IN_PACKET},
        "judgement_against_registered_outcome": per_copy("registered_group", ROUND_ONE_GROUPS),
        "judgement_against_outcome_if_fields_are_pooled": per_copy("pooled_group", ROUND_ONE_GROUPS),
        "judgement_by_why_the_item_is_in_the_packet": per_copy("why_in_packet", WHY_IN_PACKET),
        "judgement_against_registered_outcome_by_why_in_the_packet": {
            label: {name: against(marks, [row for row in rows if row["why_in_packet"] == name], "registered_group",
                                  ROUND_ONE_GROUPS) for name in WHY_IN_PACKET}
            for label, marks in copies.items()},
        "judgement_by_arm": per_copy("arm", arms),
        "judgement_by_case": per_copy("case", cases),
        "copies_side_by_side": side_by_side(copies, items),
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--round", choices=["one", "two"], required=True)
    ap.add_argument("--marks", action="append", required=True, metavar="LABEL=marks.tsv")
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--slots", type=Path)
    ap.add_argument("--faults", type=Path)
    ap.add_argument("--reader-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    out = args.out.resolve()
    if out.exists():
        raise SystemExit(f"{out} exists; nothing is overwritten")
    if out.is_relative_to(REPO):
        raise SystemExit("--out must be outside the repository")
    if args.round == "two" and not (args.slots and args.faults):
        raise SystemExit("--round two needs --slots and --faults")
    paths: dict[str, Path] = {}
    for entry in args.marks:
        label, _, name = entry.partition("=")
        if not label or not name or label in paths:
            raise SystemExit(f"--marks {entry}: write it as LABEL=marks.tsv, one label per copy")
        paths[label] = Path(name)
    copies = {label: read_marks(path, args.reader_sha256) for label, path in paths.items()}
    key = read_tsv(args.key)
    if args.round == "two":
        result = score_round_two(copies, key, read_tsv(args.slots), clean_cases(args.faults))
    else:
        result = score_round_one(copies, key)
    rows = result.pop("rows")
    for row in rows:
        row.update({f"judgement_{label}": marks[row["item"]] for label, marks in copies.items()})
    out.mkdir(parents=True)
    with (out / "items.tsv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (out / "summary.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    receipt = {
        "round": args.round,
        "script_sha256": sha256(Path(__file__)),
        "reader_sha256": args.reader_sha256,
        "key_file": args.key.name,
        "key_sha256": sha256(args.key),
        "marks_sha256": {label: sha256(path) for label, path in paths.items()},
        "returned_sha256": {label: json.loads((path.parent / "transcription_receipt.json").read_text(encoding="utf-8"))
                            ["returned_sha256"] for label, path in paths.items()},
        "items_sha256": sha256(out / "items.tsv"),
        "summary_sha256": sha256(out / "summary.json"),
    }
    if args.round == "two":
        receipt |= {"slots_sha256": sha256(args.slots), "faults_sha256": sha256(args.faults)}
    (out / "scoring_receipt.json").write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
