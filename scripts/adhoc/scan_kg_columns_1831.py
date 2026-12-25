#!/usr/bin/env python3
"""Attribute unsourced KG edges and find restricted identifiers in every column (#1831).

Purpose: the second inventory step of the review of redistribution terms for the deposit's
KG-Microbe files. It answers two questions that the provenance columns alone cannot:
    1. edges with an empty primary_knowledge_source: which subject prefix, predicate and
       object prefix do they have, so their source can be inferred;
    2. which identifier prefixes appear in the columns other than id/subject/object (node
       xref, synonym, same_as; edge relation, meta and the rest), with a separate tally for
       prefixes whose sources restrict redistribution (KEGG, CAS, Reaxys, Beilstein,
       Gmelin, LPSN, UniProt and others), complete and by the kind of node carrying them.
Lines end at "\\n" only and fields are split on tabs, as in count_kg_sources_1831.py.

Inputs:  KGX TSV files as LABEL=PATH (nodes or edges, detected from the header).
Output:  one JSON document on stdout with counts only.
Serves:  #1831. Date: 2026-11-29.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from typing import Any

CURIE = re.compile(r"\b([A-Za-z][A-Za-z0-9_.\-]*):[A-Za-z0-9_.\-/]+")
# Prefixes of issuers whose terms restrict their identifiers or data, matched at the start
# and without regard to case, so that KEGG_REACTION, kegg.compound and the like all count.
WATCH = re.compile(
    r"^(kegg|ko$|cas|reaxys|beilstein|gmelin|lpsn|uniprot|gtdb|genbank|ctd|metacyc|hmdb)", re.I
)
SKIP_SCAN = {"id", "subject", "object", "predicate", "category", "name", "description"}


def prefix(curie: str) -> str:
    """The CURIE prefix of an identifier, or the whole value when it has none."""
    head, sep, _ = curie.partition(":")
    return head if sep else curie


def scan(path: Path) -> dict[str, Any]:
    """Counts for one KGX file."""
    with path.open(newline="\n", encoding="utf-8") as handle:
        header = [name.strip("\r\n") for name in handle.readline().split("\t")]
        index = {name: header.index(name) for name in dict.fromkeys(header)}
        is_edges = "subject" in index and "object" in index
        unsourced: Counter[str] = Counter()
        column_prefixes: dict[str, Counter[str]] = {
            name: Counter() for name in index if name not in SKIP_SCAN
        }
        watched: dict[str, Counter[str]] = {name: Counter() for name in column_prefixes}
        # watched identifiers by the prefix of the node or subject that carries them
        carriers: dict[str, Counter[str]] = {name: Counter() for name in column_prefixes}
        owner_column = "subject" if is_edges else "id"
        for line in handle:
            row = [cell.strip("\r\n") for cell in line.split("\t")]
            if is_edges:
                source = (
                    row[index["primary_knowledge_source"]]
                    if "primary_knowledge_source" in index
                    else ""
                )
                if not source.strip():
                    key = " ".join(
                        (
                            prefix(row[index["subject"]]),
                            row[index["predicate"]],
                            prefix(row[index["object"]]),
                        )
                    )
                    unsourced[key] += 1
            for name, counter in column_prefixes.items():
                position = index[name]
                if position >= len(row) or not row[position]:
                    continue
                for match in CURIE.finditer(row[position]):
                    found = match.group(1)
                    counter[found] += 1
                    if WATCH.match(found):
                        watched[name][found] += 1
                        carriers[name][f"{found} on {prefix(row[index[owner_column]])}"] += 1
    return {
        "kind": "edges" if is_edges else "nodes",
        "unsourced_edges_by_subject_predicate_object": dict(unsourced.most_common(60)),
        "unsourced_edges_total": sum(unsourced.values()),
        "prefixes_in_other_columns": {
            n: dict(c.most_common(40)) for n, c in column_prefixes.items()
        },
        "watched_prefixes": {n: dict(c.most_common()) for n, c in watched.items() if c},
        "watched_prefixes_by_carrier": {n: dict(c.most_common()) for n, c in carriers.items() if c},
    }


def main() -> None:
    """Scan every file given and print one JSON document."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", help="LABEL=PATH of a KGX TSV file")
    args = parser.parse_args()
    print(
        json.dumps(
            {
                label: scan(Path(path))
                for label, _, path in (item.partition("=") for item in args.files)
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
