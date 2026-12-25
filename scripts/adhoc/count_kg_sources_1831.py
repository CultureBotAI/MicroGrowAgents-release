#!/usr/bin/env python3
"""Count which upstream sources contributed to the KG files in the deposit (#1831).

Purpose: the first step of the review of redistribution terms for the KG-Microbe node and
edge files that the deposit candidate carries (terms profile `kg_and_embeddings`). For each
file it counts the values of the provenance columns, `provided_by` for nodes and
`knowledge_source` and `primary_knowledge_source` for edges, and the CURIE prefixes of node
ids and of edge subjects and objects. Multi-valued cells are split on "|".

Inputs:  one or more KGX TSV files, each given as LABEL=PATH (read only, streamed).
Output:  one JSON document on stdout with the counts per file. It holds counts and source
         labels only: no rows, names or descriptions.
Serves:  #1831. Date: 2026-11-29.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Any

SOURCE_COLUMNS = ("provided_by", "knowledge_source", "primary_knowledge_source")
ID_COLUMNS = ("id", "subject", "object")


def prefix(curie: str) -> str:
    """The CURIE prefix of an identifier, or the whole value when it has none."""
    head, sep, _ = curie.partition(":")
    return head if sep else curie


def split(cell: str) -> list[str]:
    """The values of a possibly multi-valued KGX cell."""
    return [value.strip() for value in cell.split("|") if value.strip()]


def count(path: Path) -> dict[str, Any]:
    """Counts of the provenance columns and id prefixes of one KGX file."""
    # Lines end at "\n" only. The deposited edge files carry a stray "\r" inside their header
    # (after the second agent_type column), which the csv module would treat as a line end.
    with path.open(newline="\n", encoding="utf-8") as handle:
        raw_header = handle.readline()
        header = [name.strip("\r\n") for name in raw_header.split("\t")]
        # the first occurrence of a name wins; the edge files repeat a column name
        index = {name: header.index(name) for name in dict.fromkeys(header)}
        sources: dict[str, Counter[str]] = {c: Counter() for c in SOURCE_COLUMNS if c in index}
        prefixes: dict[str, Counter[str]] = {c: Counter() for c in ID_COLUMNS if c in index}
        rows = 0
        ragged = 0
        for line in handle:
            row = [cell.strip("\r\n") for cell in line.split("\t")]
            if len(row) != len(header):
                ragged += 1
            rows += 1
            for column, counter in sources.items():
                position = index[column]
                if position < len(row):
                    counter.update(split(row[position]) or ["(empty)"])
            for column, counter in prefixes.items():
                position = index[column]
                if position < len(row) and row[position]:
                    counter[prefix(row[position])] += 1
    return {
        "rows": rows,
        "rows_with_another_field_count": ragged,
        "header_has_carriage_return": "\r" in raw_header.rstrip("\n"),
        "columns": header,
        "sources": {c: dict(v.most_common()) for c, v in sources.items()},
        "prefixes": {c: dict(v.most_common()) for c, v in prefixes.items()},
    }


def main() -> None:
    """Count every file given and print one JSON document."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", help="LABEL=PATH of a KGX TSV file")
    args = parser.parse_args()
    result = {}
    for item in args.files:
        label, _, path = item.partition("=")
        result[label] = count(Path(path))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
