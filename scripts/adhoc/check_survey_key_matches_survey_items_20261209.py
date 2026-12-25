"""Check that a survey key names, for every item, the case whose evidence the blank survey shows under that item.

Purpose: a key that belonged to another build of a survey would join to the returned marks without any error. This
         compares, item by item, the "What the model was given" line of the blank survey with the observation of the
         case the key names for that item, so that the tables of score_returned_surveys_against_keys_20261209.py rest
         on a key that belongs to the survey that was filled in.
Inputs:  --blank: the blank survey (.docx) as issued. --key: key.tsv or flagged_responses.tsv (columns item, case).
         --faults: the tracked case list (provenance/prereg/faults_v1.json or provenance/fault_round2/faults_v2.json).
         Read only; no model is called.
Outputs: prints the number of items, how many match, and the items that do not (names only). Exit 1 on any mismatch.
         An item matches only when the blank shows an evidence line for it, the key names a case the case list holds,
         and the two are equal; a key that lists an item twice is refused (#2287).
Limit:   it compares cases, and a case's evidence is the same for every model, arm and run. So it shows that the key
         has the survey's cases in the survey's order. It cannot tell a key from another build of the same survey with
         the same order; that needs the build's results folder.
Serves:  #2019 and the first round's human assessment (PR #1904). Date: 2026-12-09.
Usage:   uv run --with python-docx python scripts/adhoc/check_survey_key_matches_survey_items_20261209.py \
             --blank FILE.docx --key FILE.tsv --faults FILE.json
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re

ITEM = re.compile(r"^[RS]\d{2}$")
LABEL = "What the model was given: "


def shown(blank: Path) -> dict[str, str]:
    """Item to the evidence line shown under it."""
    import docx

    found: dict[str, str] = {}
    current: str | None = None
    for paragraph in docx.Document(str(blank)).paragraphs:
        line = str(paragraph.text)
        if str(paragraph.style.name) == "Heading 1" and ITEM.match(line.strip()):
            current = line.strip()
        elif current and line.startswith(LABEL) and current not in found:
            found[current] = line[len(LABEL):]
    return found


def compare(key_rows: list[dict[str, str]], lines: dict[str, str], cases: dict[str, str]) -> dict[str, object]:
    """Which items show the evidence of the case the key names for them. Nothing compared is never a match."""
    key: dict[str, str] = {}
    for row in key_rows:
        if row["item"] in key:
            raise SystemExit(f"the key lists {row['item']} more than once")
        key[row["item"]] = row["case"]
    items = set(key) | set(lines)
    wrong = sorted(item for item in items
                   if item not in key or item not in lines or key[item] not in cases or lines[item] != cases[key[item]])
    return {"items_in_the_key": len(key), "items_in_the_blank": len(lines),
            "items_whose_evidence_is_the_keyed_case": len(items) - len(wrong), "items_that_do_not_match": wrong}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--blank", type=Path, required=True)
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--faults", type=Path, required=True)
    args = ap.parse_args(argv)
    cases = {case["id"]: json.dumps(case["observation"], ensure_ascii=False)
             for case in json.loads(args.faults.read_text(encoding="utf-8"))["cases"]}
    with args.key.open(encoding="utf-8", newline="") as handle:
        key_rows = list(csv.DictReader(handle, delimiter="\t"))
    result = compare(key_rows, shown(args.blank), cases)
    print(json.dumps(result, indent=1))
    return 1 if result["items_that_do_not_match"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
