#!/usr/bin/env python3
"""Lay two survey copies' judgements out as a table and give Cohen's kappa, from a review summary's pair counts.

Purpose: the second fault round's survey went to two people. The owner's addition to the round's declaration,
         recorded on #2019 on 2026-12-08 before the survey was sent, says the second copy is reported beside the
         first "with the agreement between the two". It did not say which figure. On 2026-12-18, after both copies
         were scored, the owner chose the table of the two copies' judgements and Cohen's kappa. This script makes
         both from the pair counts the scoring script already wrote (`copies_side_by_side`), so it reads no
         item's judgement, no key and no returned file. The scoring script is left as it is.
Inputs:  --summary FILE, a summary written by score_returned_surveys_against_keys_20261209.py.
         --pair "A / B", the pair of copies to use; needed only when the summary holds more than one pair.
Outputs: one record as JSON, printed, or written to --out (never over an existing file): the table with the first
         copy in rows and the second in columns, the totals, the number of items with the same judgement, the
         observed and the chance-expected agreement and kappa, each exactly (as a fraction) and to four decimals.
         Kappa is unweighted, over the three judgements yes, no and cannot tell; it is null when chance agreement
         is 1 (every judgement of both copies in one category).
Serves:  #2019. Date: 2026-12-18.
Usage:   uv run python scripts/adhoc/agreement_between_survey_copies_20261218.py \
             --summary provenance/fault_review/round_two_review_summary.json \
             --out provenance/fault_review/round_two_agreement.json
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

JUDGEMENTS = ["yes", "no", "cannot tell"]
SEPARATOR = " / "
WHAT = ("The judgements of two returned copies of one survey, item against item: rows are the first copy of "
        "`copies`, columns the second. Kappa is Cohen's, unweighted, over the three judgements. Made from the pair "
        "counts of the review summary named by `summary_sha256`; no item's judgement is read.")


def agreement(copies: str, pairs: dict[str, Any]) -> dict[str, Any]:
    """The table, its totals and Cohen's kappa for one pair of copies, from counts keyed "judgement / judgement"."""
    names = copies.split(SEPARATOR)
    if len(names) != 2 or not all(names):
        raise SystemExit(f"{copies!r} does not name two copies as 'A / B'")
    table = {row: dict.fromkeys(JUDGEMENTS, 0) for row in JUDGEMENTS}
    for label, count in pairs.items():
        parts = label.split(SEPARATOR)
        if len(parts) != 2:
            raise SystemExit(f"{label!r} is not a pair of judgements")
        for part in parts:
            if part not in JUDGEMENTS:
                raise SystemExit(f"{part!r} in {label!r} is not a judgement")
        if type(count) is not int or count < 0:
            raise SystemExit(f"{count!r} for {label!r} is not a count")
        table[parts[0]][parts[1]] += count
    rows = {row: sum(table[row].values()) for row in JUDGEMENTS}
    columns = {column: sum(table[row][column] for row in JUDGEMENTS) for column in JUDGEMENTS}
    items = sum(rows.values())
    if items == 0:
        raise SystemExit("the pairs hold no item")
    same = sum(table[judgement][judgement] for judgement in JUDGEMENTS)
    observed = Fraction(same, items)
    expected = Fraction(sum(rows[judgement] * columns[judgement] for judgement in JUDGEMENTS), items**2)
    kappa = None if expected == 1 else (observed - expected) / (1 - expected)
    return {
        "what": WHAT,
        "copies": copies,
        "rows": names[0],
        "columns": names[1],
        "judgements": JUDGEMENTS,
        "table": table,
        "row_totals": rows,
        "column_totals": columns,
        "items": items,
        "same_judgement": same,
        "observed_agreement": round(float(observed), 4),
        "observed_agreement_exact": str(observed),
        "expected_agreement": round(float(expected), 4),
        "expected_agreement_exact": str(expected),
        "kappa": None if kappa is None else round(float(kappa), 4),
        "kappa_exact": None if kappa is None else str(kappa),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--pair", help='the pair of copies, as the summary names it ("A / B")')
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.out is not None and args.out.exists():
        raise SystemExit(f"refusing to overwrite {args.out}")
    data = args.summary.read_bytes()
    summary = json.loads(data)
    side_by_side = summary.get("copies_side_by_side")
    if not isinstance(side_by_side, dict) or not side_by_side:
        raise SystemExit(f"{args.summary.name}: no copies_side_by_side")
    if args.pair is None:
        if len(side_by_side) != 1:
            raise SystemExit(f"{args.summary.name} holds {len(side_by_side)} pairs of copies; name one with --pair")
        pair = next(iter(side_by_side))
    elif args.pair in side_by_side:
        pair = args.pair
    else:
        raise SystemExit(f"{args.summary.name}: no pair of copies named {args.pair!r}")
    if not isinstance(side_by_side[pair], dict):
        raise SystemExit(f"{args.summary.name}: the counts of {pair!r} are not a mapping")
    record = agreement(pair, side_by_side[pair])
    if record["items"] != summary.get("items"):
        raise SystemExit(f"the pairs hold {record['items']} item(s); the summary has {summary.get('items')}")
    record = {"summary_sha256": hashlib.sha256(data).hexdigest(), **record}
    text = json.dumps(record, indent=1, ensure_ascii=False) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
