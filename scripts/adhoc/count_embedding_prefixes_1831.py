#!/usr/bin/env python3
"""Count the identifier prefixes of the node embeddings in the deposit (#1831).

Purpose: part of the review of redistribution terms for the deposit's KG and embedding
members. An embedding file holds one row per node of the graph it was trained on, keyed by
the node's identifier, so its prefixes show which sources' identifiers it carries. They
can differ from the deposited core graph, if the embedding was trained on a larger graph.

Inputs:  one or more gzipped TSV embedding files (first column = node id), as LABEL=PATH,
         read as a stream; and optionally an .npz cache, whose arrays' names are listed.
Output:  one JSON document on stdout: rows and prefix counts per file. Counts only.
Serves:  #1831. Date: 2026-11-29.
"""

from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from typing import Any


def prefix(curie: str) -> str:
    """The CURIE prefix of an identifier, or the whole value when it has none."""
    head, sep, _ = curie.partition(":")
    return head if sep else curie


def count(path: Path) -> dict[str, Any]:
    """Rows and identifier prefixes of one gzipped embedding TSV."""
    prefixes: Counter[str] = Counter()
    rows = 0
    with gzip.open(path, "rt", encoding="utf-8", newline="\n") as handle:
        handle.readline()  # the header row holds the dimension numbers
        for line in handle:
            node, _, _ = line.partition("\t")
            prefixes[prefix(node)] += 1
            rows += 1
    return {"rows": rows, "prefixes": dict(prefixes.most_common())}


def count_npz(path: Path) -> dict[str, Any]:
    """Rows and identifier prefixes of an embedding cache (.npz with a node_ids array)."""
    import numpy as np  # lazy: only the cache needs numpy

    with np.load(path, allow_pickle=False) as archive:
        node_ids = archive["node_ids"]
        rows = int(node_ids.shape[0])
        prefixes: Counter[str] = Counter(prefix(str(node)) for node in node_ids)
        arrays = {name: list(archive[name].shape) for name in archive.files}
    return {"rows": rows, "arrays": arrays, "prefixes": dict(prefixes.most_common())}


def main() -> None:
    """Count every file given and print one JSON document."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "files", nargs="+", help="LABEL=PATH of a gzipped embedding TSV or an .npz cache"
    )
    args = parser.parse_args()
    result = {}
    for item in args.files:
        label, _, path = item.partition("=")
        result[label] = count_npz(Path(path)) if path.endswith(".npz") else count(Path(path))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
