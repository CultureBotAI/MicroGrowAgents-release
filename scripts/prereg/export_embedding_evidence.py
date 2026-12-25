"""Freeze MGA embedding lookups for every CHEBI identifier in the evidence corpus.

All model arms receive the resulting table. Tool access cannot introduce a
neighbor that was unavailable to the model receiving E directly in its context.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from microgrowagents.analysis.agentic_evidence import digest

INDEX = (
    ROOT
    / "data/cache/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01/combined_ingredients.npz"
)


def main() -> int:
    import duckdb
    from microgrowagents.utils.embedding_index import EmbeddingIndex

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identifiers = set()
    for path in sorted(args.bundle.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.json":
            identifiers.update(re.findall(r"CHEBI:\d+", path.read_text()))
    index = EmbeddingIndex(embedding_path=INDEX, use_faiss=False)
    index.load_filtered_embeddings(node_types=["CHEBI:"])
    available = set(str(value) for value in index.node_ids)
    queried = sorted(identifiers & available)
    neighbors = {identifier: index.find_similar(identifier, top_k=6) for identifier in queried}
    all_ids = sorted(set(queried) | {value for rows in neighbors.values() for value, _ in rows})
    with duckdb.connect(
        str(ROOT / "data/processed/microgrow.duckdb"), read_only=True
    ) as connection:
        placeholders = ",".join("?" for _ in all_ids)
        names = dict(
            connection.execute(
                f"SELECT id, name FROM kg_nodes WHERE id IN ({placeholders}) ORDER BY id", all_ids
            ).fetchall()
        )
    args.output.mkdir(parents=True, exist_ok=False)
    table = args.output / "embedding_neighbors.tsv"
    with table.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(
            ["query_id", "query_name", "neighbor_id", "neighbor_name", "cosine_similarity"]
        )
        for identifier in queried:
            rows = sorted(
                ((nid, score) for nid, score in neighbors[identifier] if nid != identifier),
                key=lambda pair: (-pair[1], pair[0]),
            )[:5]
            for nid, score in rows:
                writer.writerow(
                    [
                        identifier,
                        names.get(identifier, ""),
                        nid,
                        names.get(nid, ""),
                        format(score, ".9g"),
                    ]
                )
    (args.output / "source.json").write_text(
        json.dumps(
            {
                "index": str(INDEX.relative_to(ROOT)),
                "index_sha256": digest(INDEX),
                "queried": queried,
                "missing_ids": sorted(identifiers - available),
                "implementation": "microgrowagents.utils.embedding_index.EmbeddingIndex.find_similar; numpy cosine; top 5 excluding self",
                "table_sha256": digest(table),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(
        f"Frozen embedding lookups: {len(queried)} queried, {len(identifiers - available)} unavailable"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
