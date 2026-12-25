#!/usr/bin/env python3
"""Check the deposit's KG and embedding members against the candidate record (#1831).

Purpose: evidence for the terms review's statement that the files it counted are the
deposit's members. It reads the members of terms profile kg_and_embeddings from the
candidate record, hashes each local file under the data root, and compares its size and
SHA-256 with the record.

Inputs:  --candidate  provenance/deposit/candidate_2026-11-26.json
         --root       the checkout whose data/ holds the members (read only)
Output:  one JSON document on stdout: path, recorded and observed size and SHA-256, match.
Serves:  #1831. Date: 2026-11-29.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def members(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    """The candidate's kg_and_embeddings entries."""
    found: list[dict[str, Any]] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if node.get("terms_profile") == "kg_and_embeddings" and "repository_path" in node:
                found.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(candidate)
    return sorted(found, key=lambda item: item["repository_path"])


def sha256(path: Path) -> str:
    """SHA-256 of a file, read in blocks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 22), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    """Hash every member and print the comparison."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for entry in members(json.loads(args.candidate.read_text(encoding="utf-8"))):
        path = args.root / entry["repository_path"]
        observed = {"size_bytes": path.stat().st_size, "sha256": sha256(path)}
        rows.append(
            {
                "repository_path": entry["repository_path"],
                "size_bytes": entry.get("size_bytes"),
                "sha256": entry.get("sha256"),
                "matches": observed
                == {"size_bytes": entry.get("size_bytes"), "sha256": entry.get("sha256")},
            }
        )
    print(json.dumps({"members": rows, "all_match": all(r["matches"] for r in rows)}, indent=1))


if __name__ == "__main__":
    main()
