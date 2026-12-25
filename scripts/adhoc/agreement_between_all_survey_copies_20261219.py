#!/usr/bin/env python3
"""Give the table of judgements and Cohen's kappa for every pair of copies of one survey, from a review summary.

Purpose: the addition recorded on #2019 on 2026-12-19, before any model saw a survey, says that for each pair of
         copies of a survey, human or model, the table of judgements and Cohen's kappa (unweighted, over yes, no
         and cannot tell) are reported. This script makes them for every pair a scoring summary holds, with the
         arithmetic of agreement_between_survey_copies_20261218.py, which stays as it is and which this script
         loads from the file beside it. It reads the summary's pair counts only: no item's judgement, no key and
         no returned or filled file.
Inputs:  --summary FILE, a summary written by score_returned_surveys_against_keys_20261209.py for two or more copies.
Outputs: one record as JSON, printed, or written to --out (never over an existing file): the summary's hash, the
         copies in the summary's order, and for each pair the table (first copy of the pair in rows, second in
         columns), the totals, the items with the same judgement, the observed and the chance-expected agreement
         and kappa. Kappa is null when chance agreement is 1 (both copies give one and the same judgement to
         every item), and 0 whenever one of the two copies gives the same judgement to every item.
Serves:  #2019. Date: 2026-12-19.
Usage:   uv run python scripts/adhoc/agreement_between_all_survey_copies_20261219.py --summary SUMMARY.json --out FILE.json
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

WHAT = ("For every pair of copies of one survey, the judgements item against item: rows are the first copy of the pair, "
        "columns the second. Kappa is Cohen's, unweighted, over the three judgements; it is null when chance agreement "
        "is 1, and 0 whenever one copy of the pair gives the same judgement to every item. Made from the pair counts of the review summary named by `summary_sha256`; no item's judgement is read. "
        "A copy made by a model is named by the model. The tables describe how far two copies agree, not whether "
        "either is right.")


def one_pair() -> Any:
    """The script that does the arithmetic for one pair, loaded from the file beside this one."""
    path = Path(__file__).with_name("agreement_between_survey_copies_20261218.py")
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.out is not None and args.out.exists():
        raise SystemExit(f"refusing to overwrite {args.out}")
    data = args.summary.read_bytes()
    summary = json.loads(data)
    side_by_side = summary.get("copies_side_by_side")
    if not isinstance(side_by_side, dict) or not side_by_side:
        raise SystemExit(f"{args.summary.name}: no copies_side_by_side")
    arithmetic = one_pair()
    pairs, copies = [], []
    for label, counts in side_by_side.items():
        if not isinstance(counts, dict):
            raise SystemExit(f"{args.summary.name}: the counts of {label!r} are not a mapping")
        record = arithmetic.agreement(label, counts)
        if record["items"] != summary.get("items"):
            raise SystemExit(f"the pair {label!r} holds {record['items']} item(s); the summary has {summary.get('items')}")
        pairs.append({key: value for key, value in record.items() if key != "what"})
        copies += [name for name in (record["rows"], record["columns"]) if name not in copies]
    result = {"summary_sha256": hashlib.sha256(data).hexdigest(), "what": WHAT, "items": summary.get("items"), "copies": copies,
              "pairs": pairs}
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
