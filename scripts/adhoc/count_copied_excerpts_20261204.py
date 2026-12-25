#!/usr/bin/env python3
"""Count the evidence snippets that are copied from papers, and the files that repeat them.

Purpose: the enriched ingredient table has "Evidence Snippet" columns. Say how many of them are text of a
         retained paper, and which files of a folder repeat them. No text is printed, only counts and names.
Inputs:  provenance/prereg/evidence_v1/ingredient_properties.csv; --sources, the folder of retained paper
         texts (.md, local only); --roots, folders to search for the snippets (optional).
Outputs: a JSON report on stdout. Nothing is written.
Limits:  a snippet that is "not found" may come from a paper whose text is not held here, so the number of
         copied snippets is a lower bound. A snippet of fewer than eight words is not classed. A file is
         found by 60 characters from inside each snippet; "copied" counts the snippets classed whole or mostly.
Serves:  the terms of the ingredient tables and of the trial records (#1411). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

TABLE = Path("provenance/prereg/evidence_v1/ingredient_properties.csv")
TEXT_SUFFIXES = {".csv", ".json", ".jsonl", ".md", ".py", ".tsv", ".txt", ".yaml"}
#: Length in words of the runs that are compared with the papers.
RUN = 8


def words(text: str) -> list[str]:
    """The words of a text, in lower case and without punctuation."""
    return re.findall(r"[a-z0-9]+", text.lower())


def copied_share(snippet: str, paper: str) -> float:
    """The share of a snippet's word runs that are in a paper (a string of words between spaces)."""
    parts = words(snippet)
    runs = [" ".join(parts[k : k + RUN]) for k in range(len(parts) - RUN + 1)]
    return sum(f" {run} " in paper for run in runs) / max(1, len(runs))


def classify(share: float) -> str:
    """The class of a snippet by the share of it that is in a paper."""
    return "whole" if share > 0.9 else "mostly" if share > 0.5 else "partly" if share > 0 else "not found"


def repeats(root: Path, snippets: dict[str, bool]) -> dict[str, dict[str, int]]:
    """File -> how many snippets it repeats, and how many of those are copied, for the text files under a folder."""
    keys = [(s[10:70], json.dumps(s[10:70])[1:-1], copied) for s, copied in snippets.items()]
    found = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES):
        text = path.read_text(encoding="utf-8", errors="replace")
        hits = [copied for plain, escaped, copied in keys if plain in text or escaped in text]
        if hits:
            found[str(path.relative_to(root))] = {"any": len(hits), "copied": sum(hits)}
    return found


def main() -> int:
    """Print the report."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--roots", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    with TABLE.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    snippets = [row[column] for row in rows for column in row if "Snippet" in column and row[column]]
    papers = {
        path.name: f" {' '.join(words(path.read_text(encoding='utf-8', errors='replace')))} "
        for path in sorted(args.sources.glob("*.md"))
    }
    classes: Counter[str] = Counter()
    from_paper: Counter[str] = Counter()
    distinct: dict[str, bool] = {}
    for snippet in snippets:
        if len(words(snippet)) < RUN:
            classes["too short to class"] += 1
            continue
        name, share = max(((n, copied_share(snippet, p)) for n, p in papers.items()), key=lambda found: found[1])
        classes[classify(share)] += 1
        distinct[snippet] = share > 0.5
        if share > 0.5:
            from_paper[name] += len(words(snippet))
    print(
        json.dumps(
            {
                "snippets": len(snippets),
                "distinct_snippets": len(set(snippets)),
                "words": sum(len(words(s)) for s in snippets),
                "copied_from_a_retained_paper": dict(classes),
                "papers_copied_from": len(from_paper),
                "most_words_from_one_paper": max(from_paper.values(), default=0),
                "files_that_repeat_them": {str(root): repeats(root, distinct) for root in args.roots},
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
