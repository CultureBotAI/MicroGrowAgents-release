#!/usr/bin/env python3
"""Say what the ingredient-roles table takes from where, for the proposal of its licence terms.

Purpose: compare the table with its raw parent (a project sheet export), and report what it holds that
         could carry someone else's terms: identifiers, quotation marks, links that are not DOIs, and long
         texts. With --sources, also look for runs of words that the table shares with retained papers.
Inputs:  provenance/prereg/evidence_v1/mp_base_with_roles.csv (the same bytes as the deposit's
         data/processed/mp_medium_ingredient_properties_with_roles.csv); --raw, the parent table;
         --sources, folders of retained source texts (.md or .txt), optional.
Outputs: a JSON report on stdout. Nothing is written. No text of a paper is printed.
Serves:  the terms of the ingredient-roles table in mga-deposit-2026-12-04 (#1411). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

TABLE = Path("provenance/prereg/evidence_v1/mp_base_with_roles.csv")
DOI = re.compile(r"10\.\d{4,9}/[^\s,;\"]+")
CAS_NUMBER = re.compile(r"\b\d{2,7}-\d{2}-\d\b")


def read(path: Path) -> list[dict[str, str]]:
    """The rows of a CSV table."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def words(text: str) -> list[str]:
    """The words of a text, in lower case and without punctuation."""
    return re.findall(r"[a-z0-9]+", text.lower())


def compare(table: list[dict[str, str]], raw: list[dict[str, str]]) -> dict[str, object]:
    """Which columns and values of the table are in its parent."""
    renamed = {"Cellular Role": "Metabolic Role", "Cellular Role DOI": "Metabolic Role DOI"}
    parent = {row["Component"]: row for row in raw}
    changed: Counter[str] = Counter()
    same = 0
    for row in table:
        old = parent.get(row["Component"], {})
        for column, value in row.items():
            source = column if column in old else renamed.get(column, column)
            if source not in old:
                continue
            if (old[source] or "").strip() == (value or "").strip():
                same += 1
            else:
                changed[column] += 1
    return {
        "rows": [len(table), len(raw)],
        "components_not_in_the_parent": [r["Component"] for r in table if r["Component"] not in parent],
        "values_the_same": same,
        "values_that_differ_by_column": dict(changed.most_common()),
        "columns_not_in_the_parent": [c for c in table[0] if c not in raw[0] and renamed.get(c) not in raw[0]],
    }


def main() -> int:
    """Print the report."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--sources", type=Path, nargs="*", default=[])
    parser.add_argument("--run", type=int, default=7, help="length in words of a shared run that is reported")
    args = parser.parse_args()
    table = read(TABLE)
    cells = [(r["Component"], c, v) for r in table for c, v in r.items() if v]
    texts = [(i, c, v) for i, c, v in cells if "DOI" not in c]
    cited = {m.rstrip(").").lower() for _, _, v in cells for m in DOI.findall(v)}
    report: dict[str, object] = {
        "parent": compare(table, read(args.raw)),
        "database_identifiers": dict(Counter(r["Database_ID"].split(":")[0] for r in table)),
        "cas_numbers": [(i, c, v) for i, c, v in cells if "DOI" not in c and CAS_NUMBER.search(v)],
        "quotation_marks": [(i, c, v) for i, c, v in texts if re.search(r"[\"“”]", v)],
        "links_that_are_not_dois": [(i, c, v) for i, c, v in cells if re.search(r"https?://(?!(dx\.)?doi)", v)],
        "papers_cited": len(cited),
        "words_in_the_longest_texts": sorted((len(v.split()) for _, _, v in texts), reverse=True)[:5],
        "longest_texts": sorted({v for _, _, v in texts}, key=len, reverse=True)[:5],
    }
    files = sorted(p for folder in args.sources for p in folder.rglob("*") if p.suffix in {".md", ".txt"})
    names = ["".join(words(path.stem)) for path in files]
    report["papers_cited_with_a_retained_text"] = sum(any("".join(words(d)) in n for n in names) for d in cited)
    runs = {
        " ".join(w[k : k + args.run]): (i, c)
        for i, c, v in texts
        for w in [words(v)]
        for k in range(len(w) - args.run + 1)
    }
    shared = []
    for path in files:
        source = " ".join(words(path.read_text(encoding="utf-8", errors="replace")))
        shared += [(path.name, *where) for run, where in runs.items() if f" {run} " in f" {source} "]
    report["shared_runs"] = {"files_read": len(files), "run_length": args.run, "runs_tested": len(runs), "found": shared}
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
