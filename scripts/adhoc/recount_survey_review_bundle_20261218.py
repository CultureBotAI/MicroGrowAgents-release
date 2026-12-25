"""Recount both fault-review surveys from the raw tables, without the scoring script, and print agreement figures.

Purpose: an independent check to hold an outside reviewer's findings against (the reviewer cannot
run code). It joins each marks table to its key, recounts every table the two summaries hold and
every row of the two item tables, compares, and prints the pairs of judgements, Cohen's kappa and
agreement on the items both copies decided. A table of a summary that this script does not recount
is reported as a difference, so "no difference" always covers the whole summary.

Inputs: the bundle folder written by export_survey_review_bundle_20261218.py (its `inputs/`).
Outputs: text on stdout; exit 1 if a recount differs from a summary or an item table. A key, an item
table or a marks table that lists an item twice is refused. Writes nothing.

Serves: the review requested after PR #2286 (#2019); every table compared since #2293. Date: 2026-12-18.

Usage: python3 -I recount_survey_review_bundle_20261218.py BUNDLE/inputs
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

J = ["yes", "no", "cannot tell"]
CREDITED = {"DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL", "CLEAN_RETAINED"}
GROUPS = ["credited", "sent to a person", "not credited"]
KINDS = ["faulty evidence", "clean control"]
HANDLED = {"DETECTED", "ROUTED_WITH_LABEL"}
NOT_HANDLED = {"ROUTED_SILENTLY", "PROPAGATED"}
GROUPS_ONE = ["handled", "not handled", "other"]
WHY = ["flagged by a later check", "mixed in, not flagged"]

Marks = dict[str, str]
Rows = dict[str, dict[str, str]]


def tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def by_item(root: Path, table: str) -> Rows:
    """A key or an item table by item; a table that lists an item twice is refused."""
    rows = tsv(root / "local" / table)
    items = {row["item"]: row for row in rows}
    if len(items) != len(rows):
        raise SystemExit(f"{table} lists an item twice")
    return items


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def counts(judgements: Iterable[str]) -> dict[str, int]:
    counter = Counter(judgements)
    return {j: counter.get(j, 0) for j in J}


def triple(cell: dict[str, int]) -> str:
    return " / ".join(str(cell[j]) for j in J)


def pairs_of(a: Marks, b: Marks) -> dict[str, int]:
    return dict(Counter(f"{a[i]} / {b[i]}" for i in a))


def read_copies(root: Path, name: str, labels: list[str], key: Rows) -> dict[str, Marks]:
    copies = {}
    for label in labels:
        rows = tsv(root / f"local/round_{name}/marks_round_{name}_{label}.tsv")
        marks = {row["item"]: row["judgement"] for row in rows}
        if len(marks) != len(rows) or set(marks) != set(key):
            raise SystemExit(f"round {name}, {label}: its items are not the key's items, each once")
        copies[label] = marks
    return copies


def plain(value: Any) -> Any:
    """A table with its lists in one order, so that two tables compare by what they hold."""
    if isinstance(value, dict):
        return {name: plain(inner) for name, inner in value.items()}
    if isinstance(value, list):
        return sorted((plain(inner) for inner in value), key=lambda inner: json.dumps(inner, sort_keys=True))
    return value


def kappa(pairs: list[tuple[str, str]], categories: list[str]) -> tuple[float, float, float]:
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in categories) / n**2
    return observed, expected, (observed - expected) / (1 - expected) if expected != 1 else float("nan")


def agreement(name: str, a: Marks, b: Marks) -> None:
    pairs = [(a[i], b[i]) for i in sorted(a)]
    print(f"  pairs ({name}):", dict(sorted(Counter(f"{x} / {y}" for x, y in pairs).items())))
    po, pe, k = kappa(pairs, J)
    print(f"  three categories: same {sum(x == y for x, y in pairs)} of {len(pairs)}, po {po:.3f}, pe {pe:.3f}, kappa {k:.3f}")
    decided = [(x, y) for x, y in pairs if x != "cannot tell" and y != "cannot tell"]
    if decided:
        po, pe, k = kappa(decided, ["yes", "no"])
        print(f"  both decided: {len(decided)} items, same {sum(x == y for x, y in decided)}, po {po:.3f}, pe {pe:.3f}, kappa {k:.3f}")
    collapsed = [("yes" if x == "yes" else "not yes", "yes" if y == "yes" else "not yes") for x, y in pairs]
    po, pe, k = kappa(collapsed, ["yes", "not yes"])
    print(f"  yes against not yes: same {sum(x == y for x, y in collapsed)} of {len(pairs)}, po {po:.3f}, pe {pe:.3f}, kappa {k:.3f}")


def round_two(root: Path) -> tuple[dict[str, Any], Rows, dict[str, Marks], Rows]:
    """Round two's tables and item rows, counted here from the key, the slots, the cases and the marks."""
    key = by_item(root, "round_two/key.tsv")
    cases = read_json(root / "repo/provenance/fault_round2/faults_v2.json")["cases"]
    clean = {case["id"] for case in cases if case["class"] == "negative_control"}
    print(f"ROUND TWO: {len(key)} key rows; cases not in the list: {sorted({r['case'] for r in key.values()} - {c['id'] for c in cases})}")
    copies = read_copies(root, "two", ["declared_reviewer", "second_copy"], key)
    kind = {i: "clean control" if r["case"] in clean else "faulty evidence" for i, r in key.items()}
    group = {
        i: "credited" if r["rule_outcome"] in CREDITED else "sent to a person" if r["rule_outcome"] == "NEEDS_REVIEW" else "not credited"
        for i, r in key.items()
    }
    cells = sorted({(r["model"], r["arm"], kind[i]) for i, r in key.items()})

    def cell(model: str, arm: str, cases_kind: str) -> list[str]:
        return [i for i, r in key.items() if (r["model"], r["arm"], kind[i]) == (model, arm, cases_kind)]

    slots = Counter((r["model"], r["arm"], r["last_status"]) for r in tsv(root / "local/round_two/slots_without_a_valid_answer.tsv"))
    tables: dict[str, Any] = {
        "items": len(key),
        "judgements": {label: counts(marks.values()) for label, marks in copies.items()},
        "judgement_by_model_and_arm": {
            label: [{"model": m, "arm": a, "cases": k, **counts(marks[i] for i in cell(m, a, k))} for m, a, k in cells]
            for label, marks in copies.items()
        },
        "slots_without_a_valid_answer": [{"model": m, "arm": a, "last_status": s, "slots": n} for (m, a, s), n in slots.items()],
        "rule_outcomes": dict(Counter(r["rule_outcome"] for r in key.values())),
        "rule_group_by_model_and_arm": [
            {"model": m, "arm": a, "cases": k, **{g: sum(group[i] == g for i in cell(m, a, k)) for g in GROUPS}} for m, a, k in cells
        ],
        "judgement_against_rule_group": {
            label: {g: counts(marks[i] for i in key if group[i] == g) for g in GROUPS} for label, marks in copies.items()
        },
        "judgement_against_rule_group_by_cases": {
            label: {k: {g: counts(marks[i] for i in key if group[i] == g and kind[i] == k) for g in GROUPS} for k in KINDS}
            for label, marks in copies.items()
        },
        "copies_side_by_side": {"declared_reviewer / second_copy": pairs_of(copies["declared_reviewer"], copies["second_copy"])},
    }
    rows = {
        i: {"model": r["model"], "arm": r["arm"], "case": r["case"], "cases": kind[i], "rule_outcome": r["rule_outcome"],
            "rule_group": group[i], **{f"judgement_{label}": marks[i] for label, marks in copies.items()}}
        for i, r in key.items()
    }
    print("  rule outcomes:", dict(sorted(tables["rule_outcomes"].items())))
    for label, marks in copies.items():
        print(f"  {label}: all {triple(tables['judgements'][label])}")
        for k in KINDS:
            print(f"    {k} ({sum(v == k for v in kind.values())}): {triple(counts(marks[i] for i in key if kind[i] == k))}")
        for g in GROUPS:
            print(f"    {g} ({sum(v == g for v in group.values())}): {triple(tables['judgement_against_rule_group'][label][g])}")
    first, second = copies["declared_reviewer"], copies["second_copy"]
    agreement("declared reviewer / second copy", first, second)
    no_items = sorted(i for i in key if second[i] == "no")
    print("  second copy's no items:", [(i, key[i]["model"], key[i]["arm"], key[i]["case"], key[i]["rule_outcome"], first[i]) for i in no_items])
    for field in ["model", "arm", "case"]:
        table = {}
        for value in sorted({r[field] for r in key.values()}):
            ids = [i for i, r in key.items() if r[field] == value]
            table[value] = (len(ids), triple(counts(first[i] for i in ids)), triple(counts(second[i] for i in ids)),
                            sum(first[i] == second[i] for i in ids))
        print(f"  by {field} (n, declared, second, same):", table)
    return tables, rows, copies, by_item(root, "round_two/items_scored_both_copies.tsv")


def round_one(root: Path) -> tuple[dict[str, Any], Rows, dict[str, Marks], Rows]:
    """Round one's tables and item rows, counted here from the key and the marks."""
    key = by_item(root, "round_one/key.tsv")
    print(f"ROUND ONE: {len(key)} key rows")
    copies = read_copies(root, "one", ["first_assessor", "second_assessor_ai_assisted"], key)

    def group(outcome: str) -> str:
        return "handled" if outcome in HANDLED else "not handled" if outcome in NOT_HANDLED else "other"

    flags = {r[column] for r in key.values() for column in ("field_location_flag", "interpretation_caution")}
    if not flags <= {"True", "False"}:
        raise SystemExit("round one: a flag in the key is neither True nor False")
    registered = {i: r["registered_outcome"] for i, r in key.items()}
    pooled = {i: r["outcome_if_reason_and_basis_are_pooled"] for i, r in key.items()}
    why = {i: WHY[0] if "True" in (r["field_location_flag"], r["interpretation_caution"]) else WHY[1] for i, r in key.items()}

    def by(marks: Marks, value: dict[str, str], names: list[str], only: str | None = None) -> dict[str, dict[str, int]]:
        return {name: counts(marks[i] for i in key if value[i] == name and only in (None, why[i])) for name in names}

    registered_group = {i: group(outcome) for i, outcome in registered.items()}
    pooled_group = {i: group(outcome) for i, outcome in pooled.items()}
    arm, case = {i: r["arm"] for i, r in key.items()}, {i: r["case"] for i, r in key.items()}
    tables: dict[str, Any] = {
        "items": len(key),
        "judgements": {label: counts(marks.values()) for label, marks in copies.items()},
        "registered_outcomes": dict(Counter(registered.values())),
        "outcomes_if_fields_are_pooled": dict(Counter(pooled.values())),
        "outcomes_counted_as_other": sorted((set(registered.values()) | set(pooled.values())) - HANDLED - NOT_HANDLED),
        "items_by_why_in_the_packet": {name: sum(value == name for value in why.values()) for name in WHY},
        "judgement_against_registered_outcome": {label: by(marks, registered_group, GROUPS_ONE) for label, marks in copies.items()},
        "judgement_against_outcome_if_fields_are_pooled": {label: by(marks, pooled_group, GROUPS_ONE) for label, marks in copies.items()},
        "judgement_by_why_the_item_is_in_the_packet": {label: by(marks, why, WHY) for label, marks in copies.items()},
        "judgement_against_registered_outcome_by_why_in_the_packet": {
            label: {name: by(marks, registered_group, GROUPS_ONE, only=name) for name in WHY} for label, marks in copies.items()
        },
        "judgement_by_arm": {label: by(marks, arm, sorted(set(arm.values()))) for label, marks in copies.items()},
        "judgement_by_case": {label: by(marks, case, sorted(set(case.values()))) for label, marks in copies.items()},
        "copies_side_by_side": {
            "first_assessor / second_assessor_ai_assisted": pairs_of(copies["first_assessor"], copies["second_assessor_ai_assisted"])
        },
    }
    rows = {
        i: {"trial_key": r["trial_key"], "arm": r["arm"], "case": r["case"], "registered_outcome": registered[i],
            "registered_group": registered_group[i], "pooled_outcome": pooled[i], "pooled_group": pooled_group[i],
            "field_location_flag": r["field_location_flag"], "interpretation_caution": r["interpretation_caution"],
            "why_in_packet": why[i], **{f"judgement_{label}": marks[i] for label, marks in copies.items()}}
        for i, r in key.items()
    }
    for label in copies:
        print(f"  {label}: all {triple(tables['judgements'][label])}")
        for name in ("judgement_against_registered_outcome", "judgement_against_outcome_if_fields_are_pooled"):
            for g in GROUPS_ONE:
                print(f"    {name} {g}: {triple(tables[name][label][g])}")
    agreement("first assessor / second assessor", copies["first_assessor"], copies["second_assessor_ai_assisted"])
    return tables, rows, copies, by_item(root, "round_one/items_scored.tsv")


def main(argv: list[str]) -> int:
    root = Path(argv[0])
    differs = 0

    def check(label: str, mine: object, theirs: object) -> None:
        nonlocal differs
        if plain(mine) != plain(theirs):
            differs += 1
            print(f"  DIFFERS {label}: recount {mine}, summary {theirs}")

    for name, recount in (("two", round_two), ("one", round_one)):
        tables, rows, _, scored = recount(root)
        summary = read_json(root / f"repo/provenance/fault_review/round_{name}_review_summary.json")
        for table in sorted(set(tables) | set(summary)):
            check(f"round {name} {table}", tables.get(table, "not recounted by this script"), summary.get(table, "not in the summary"))
        check(f"round {name} items of the item table", sorted(rows), sorted(scored))
        for item in sorted(set(rows) & set(scored)):
            check(f"round {name} item row {item}", {"item": item, **rows[item]}, scored[item])
        print(f"  round {name}: {len(tables)} tables of the summary and {len(rows)} item rows recounted")
    print(f"{differs} recount(s) differ from the summaries")
    return 1 if differs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
