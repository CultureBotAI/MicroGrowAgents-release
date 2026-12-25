"""Find which numbers in the redesigned fault cases come from the project's records and which the model made up.

Purpose: the redesign (written by an outside model) puts numbers into its cases' observations and task texts. A made-up
         number that contradicts the evidence folder would plant a second, unintended error. This script lists every
         number in the cases and says where else it occurs: the first round's cases, the registered evidence folder,
         the instrument and assay map, and every tracked .csv and .tsv table (git ls-files). It does not judge
         plausibility; a number found nowhere is for a person. Numbers in the clean controls come first in the list
         of misses: a clean control that disagrees with the evidence folder would be an unintended planted fault.
Inputs:  --design DIR with faults_v2.json and subject_texts.json; --mga-root for provenance/prereg/faults_v1.json,
         provenance/prereg/evidence_v1/ and docs/INSTRUMENT_ASSAY_MAP.md.
Outputs: --output FILE (JSON): one row per case, field and number, with the places it was found; stdout gives counts.
         Integers below 10 and bare years are listed as too common to check, since they match by chance.
Serves:  the second-round revision the owner approved on 2026-12-05 (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/check_redesign_numbers_against_evidence_20261205.py --design DIR --mga-root . --output FILE
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE]-?\d+)?(?![\w]|\.\d)")
CASE_FIELDS = ("observation", "mutation", "fidelity", "expected")


def numbers_in(value: Any, path: str = "") -> list[tuple[str, str]]:
    """Every number in a JSON value, with the path of the field that holds it. Booleans are not numbers."""
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [(path, repr(value))]
    if isinstance(value, str):
        return [(path, found) for found in NUMBER.findall(value)]
    if isinstance(value, list):
        return [pair for index, item in enumerate(value) for pair in numbers_in(item, f"{path}[{index}]")]
    if isinstance(value, dict):
        return [pair for key, item in value.items() for pair in numbers_in(item, f"{path}.{key}" if path else key)]
    return []


def too_common(text: str) -> bool:
    """Small integers and years match by chance in any table."""
    try:
        number = float(text)
    except ValueError:
        return False
    whole = number == int(number) and "." not in text and "e" not in text.lower()
    return whole and (abs(number) < 10 or 1900 <= number <= 2100)


def occurs(text: str, haystack: str) -> bool:
    """The number occurs as a whole token, in the form written or with trailing zeros dropped."""
    forms = {text}
    if "." in text and "e" not in text.lower():
        forms.add(text.rstrip("0").rstrip("."))
    return any(re.search(r"(?<![\w.])" + re.escape(form) + r"(?![\w]|\.\d)", haystack) for form in forms)


def main() -> int:
    """List the numbers and where they occur."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--mga-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.mga_root
    cases = json.loads((args.design / "faults_v2.json").read_text(encoding="utf-8"))["cases"]
    texts = json.loads((args.design / "subject_texts.json").read_text(encoding="utf-8"))
    first = {case["id"]: case for case in json.loads((root / "provenance/prereg/faults_v1.json").read_text(encoding="utf-8"))["cases"]}

    places: dict[str, str] = {}
    evidence = root / "provenance/prereg/evidence_v1"
    unread = []
    for path in sorted(p for p in evidence.rglob("*") if p.is_file()):
        try:
            places[str(path.relative_to(root))] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            unread.append(str(path.relative_to(root)))
    places["docs/INSTRUMENT_ASSAY_MAP.md"] = (root / "docs/INSTRUMENT_ASSAY_MAP.md").read_text(encoding="utf-8")
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "*.csv", "*.tsv"], capture_output=True, text=True, check=True).stdout.split("\n")  # noqa: S603, S607
    for name in sorted(filter(None, tracked)):
        if name not in places:
            try:
                places[name] = (root / name).read_text(encoding="utf-8")
            except UnicodeDecodeError:
                unread.append(name)

    rows = []
    sources = [(case["id"], field, case[field]) for case in cases for field in CASE_FIELDS if field in case]
    sources += [("subject_texts", key, value) for key, value in texts.items()]
    for owner, field, value in sources:
        for path, text in numbers_in(value, field):
            same_case = first.get(owner)
            in_first_same = bool(same_case) and occurs(text, json.dumps(same_case))
            in_first_any = [name for name, case in first.items() if occurs(text, json.dumps(case))]
            found = [place for place, body in places.items() if occurs(text, body)]
            in_evidence = [place for place in found if place.startswith("provenance/prereg/evidence_v1/") or place.startswith("docs/")]
            status = ("too common to check" if too_common(text) else "in the first round's same case" if in_first_same
                      else "in the evidence folder or the assay map" if in_evidence
                      else "in another tracked data table only" if found
                      else "in another first-round case only" if in_first_any else "found nowhere: for a person to check")
            rows.append({"case": owner, "field": path, "number": text, "status": status, "found_in": found, "first_round_cases": in_first_any})

    counts = Counter(row["status"] for row in rows)
    by_case = {owner: dict(Counter(row["status"] for row in rows if row["case"] == owner)) for owner in dict.fromkeys(row["case"] for row in rows)}
    class_of = {case["id"]: case["class"] for case in cases}
    misses = sorted((row for row in rows if row["status"].startswith("found nowhere")), key=lambda row: class_of.get(row["case"]) != "negative_control")
    for_person = [{"case": row["case"], "class": class_of.get(row["case"]), "field": row["field"], "number": row["number"]} for row in misses]
    result = {"made_by": "scripts/adhoc/check_redesign_numbers_against_evidence_20261205.py", "places_searched": sorted(places),
              "for_a_person_clean_controls_first": for_person,
              "evidence_files_not_text": unread, "counts": dict(counts), "counts_by_case": by_case, "rows": rows}
    args.output.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"numbers": len(rows), "places_searched": len(places), "evidence_files_not_text": unread,
                      "found_nowhere_by_class": dict(Counter(row["class"] for row in for_person)),
                      "found_nowhere_fields": [f"{row['case']}: {row['field']}" for row in for_person],
                      "counts": dict(counts), "counts_by_case": by_case}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
