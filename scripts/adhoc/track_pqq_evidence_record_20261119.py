#!/usr/bin/env python3
"""Make tracked copies of the PQQ evidence record and a tracked excerpt of the AM1 Bakta table.

Purpose: release work package 7. The record behind main-text Figure 4 lives in the gitignored
``data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/``, and the AM1 Bakta annotation table in
the gitignored ``data/processed/``. Neither reaches the public clean tree. This script writes
byte-identical copies of the record's files, an excerpt of the Bakta rows that mention PQQ,
and ``record_hashes.json`` naming every original path, size and SHA-256, to
``provenance/reproduction/pqq_evidence_record/``.

- Copied: ``evidence_sources_pqq.tsv`` and ``pqq_evidence_details.json``, the two files the
  generator reads. The script runs the #1636 locator scan on the written files and removes
  everything it wrote if any class, links to the private repository included, is found.
- Left out, with size and hash recorded: ``provenance.md``, which carries absolute
  home-directory paths, and ``README.md``, ``SUMMARY.md`` and ``FILE_MANIFEST.md``, historical
  narrative whose counts and file references disagree with the TSV, the JSON and the clean
  tree (#1653). The locator scan finds nothing in those three, but a public reader would be
  misled by them.
- Bakta excerpt: the five header comment lines and the column header, verbatim, then every data
  row whose Product column contains ``pqq`` (case-insensitive), in file order.
- The FACTS sheet is not copied: ``provenance/prereg/evidence_sources_v1.json`` pins it in place.
  Its hash is checked and recorded.

Inputs (read only): ``--source-root``, a checkout holding the gitignored ``data/`` files.
Outputs: the directory above, which must not exist yet, inside ``--repository``.

Serves: release work package 7 (Figure 4 record and generator). Date: 2026-11-19.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
from typing import Any

RECORD_SOURCE = "data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/"
DESTINATION = "provenance/reproduction/pqq_evidence_record/"
BAKTA_SOURCE = "data/processed/bakta_annotations/SAMN02604258/SAMN02604258.tsv"
EXCERPT_NAME = "SAMN02604258_bakta_pqq_rows.tsv"
FACTS = "notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md"
FACTS_PIN = "provenance/prereg/evidence_sources_v1.json"
SCANNER = "scripts/adhoc/scan_clean_tree_private_locators_20261117.py"

# name -> (size in bytes, SHA-256), as observed on 2026-11-19
COPIED = {
    "evidence_sources_pqq.tsv": (265, "d5a7b802526cdcbb3db3ba0fb9fb319eb67c796b97696cf5a427bccf4a6df239"),
    "pqq_evidence_details.json": (11415, "f39c3820734aea0ec69d4f277db18c0502c59bdcdc5f2fb3bc3f753d350d1afa"),
}
NARRATIVE = (
    "historical narrative whose counts and file references disagree with the TSV, the JSON and the "
    "clean tree; not copied (#1653). The locator scan of this file is in locator_scan.left_out"
)
# name -> (size in bytes, SHA-256, reason), as observed on 2026-11-19
LEFT_OUT = {
    "provenance.md": (15495, "59311e66ef964ae89487d7bb420ab3769f651129b0471b6b93a4b3b1a80d58eb",
                      "carries absolute home-directory paths; no redacted copy is added"),
    "README.md": (4715, "ff3fa35492c598027594183dcbf4686f33e8c249c3ee841138ddcd7a71c8c5e3", NARRATIVE),
    "SUMMARY.md": (16808, "01dc144ec342fc520a94bcf55f92abbd0b9d51b77d7cbf67a33bd43284a9cb7b", NARRATIVE),
    "FILE_MANIFEST.md": (8707, "dbb7443b60e7b84bf118c5b0e053e0d49600140121b9c63acb1ff42a90b5f0ef", NARRATIVE),
}
NARRATIVE_FILES = ("README.md", "SUMMARY.md", "FILE_MANIFEST.md")
BAKTA_PIN = (683814, "f49868b493183cd46a2fce6b7cfc9d1162e0052dc95b19a4a4c32cc2fb75b0b6")
FACTS_SHA256 = "aefc112173f582e3306a155341b5540f47e85bc4d92ecdd6d2f37a3c8dc9dd8b"
EXPECTED_EXCERPT_ROWS = 7
BAKTA_HEADER_LINES = 6  # five "# " comment lines and the "#Sequence Id" column header
PRODUCT_COLUMN = 7


def sha256_bytes(data: bytes) -> str:
    """Return the SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


def bakta_excerpt(full: bytes) -> tuple[bytes, dict[str, Any]]:
    """Return the excerpt bytes and its description, from the full Bakta table's bytes."""
    lines = full.decode("utf-8").splitlines(keepends=True)
    header = lines[:BAKTA_HEADER_LINES]
    if not header[-1].startswith("#Sequence Id\t") or not all(h.startswith("# ") for h in header[:-1]):
        raise SystemExit("the Bakta table's header is not the expected five comment lines and column header")
    versions = {h[2:].split(":", 1)[0]: h.split(":", 1)[1].strip() for h in header[:-1] if ":" in h}
    rows = [
        line for line in lines[BAKTA_HEADER_LINES:]
        if "pqq" in line.rstrip("\n").split("\t")[PRODUCT_COLUMN].lower()
    ]
    if len(rows) != EXPECTED_EXCERPT_ROWS:
        raise SystemExit(f"expected {EXPECTED_EXCERPT_ROWS} Bakta rows mentioning PQQ, found {len(rows)}")
    whole_line_hits = sum("pqq" in line.lower() for line in lines[BAKTA_HEADER_LINES:])
    if whole_line_hits != len(rows):
        raise SystemExit("a Bakta row mentions PQQ outside its Product column; review the selection")
    data = "".join(header + rows).encode("utf-8")
    return data, {
        "software": versions.get("Software"),
        "database": versions.get("Database"),
        "rows_kept": len(rows),
        "selection": (
            "the five header comment lines and the column header verbatim, then every data row whose "
            "Product column contains 'pqq' (case-insensitive), in file order"
        ),
        "locus_tags": [row.split("\t")[5] for row in rows],
    }


def _load_scanner(repository: Path) -> Any:
    """Import the #1636 locator scanner from its file."""
    spec = importlib.util.spec_from_file_location("locator_scan", repository / SCANNER)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {SCANNER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(source_root: Path, repository: Path) -> dict[str, Any]:
    """Write the copies, the excerpt and the hash record; return the hash record."""
    destination = repository / DESTINATION
    if destination.exists():
        raise SystemExit(f"refusing to overwrite existing {DESTINATION}")
    source = source_root / RECORD_SOURCE
    facts_sha = sha256_bytes((repository / FACTS).read_bytes())
    if facts_sha != FACTS_SHA256:
        raise SystemExit(f"{FACTS} changed: {facts_sha}")
    if FACTS_SHA256 not in (repository / FACTS_PIN).read_text(encoding="utf-8"):
        raise SystemExit(f"{FACTS_PIN} no longer pins {FACTS}")
    full = (source_root / BAKTA_SOURCE).read_bytes()
    if (len(full), sha256_bytes(full)) != BAKTA_PIN:
        raise SystemExit(f"{BAKTA_SOURCE} changed")
    excerpt, excerpt_info = bakta_excerpt(full)

    copies: dict[str, Any] = {}
    payload: dict[str, bytes] = {}
    for name, (size, digest) in COPIED.items():
        data = (source / name).read_bytes()
        if len(data) != size or sha256_bytes(data) != digest:
            raise SystemExit(f"{RECORD_SOURCE}{name} changed")
        payload[name] = data
        copies[name] = {"original_path": RECORD_SOURCE + name, "size_bytes": size, "sha256": sha256_bytes(data)}
    scanner = _load_scanner(repository)
    left_out = {}
    left_out_scan: dict[str, dict[str, int]] = {}
    for name, (size, digest, reason) in LEFT_OUT.items():
        data = (source / name).read_bytes()
        if len(data) != size or sha256_bytes(data) != digest:
            raise SystemExit(f"{RECORD_SOURCE}{name} changed")
        left_out[name] = {
            "original_path": RECORD_SOURCE + name, "size_bytes": size, "sha256": digest, "reason": reason,
        }
        if name in NARRATIVE_FILES:  # their reason asserts a clean scan, so enforce it (#1662)
            text = data.decode("utf-8")
            counts = {}
            for cls, pattern in scanner.CLASSES.items():
                hits = pattern.findall(text)
                if cls == "email":
                    hits = [h for h in hits if not scanner.PLACEHOLDER_EMAIL.search(h)]
                counts[cls] = len(hits)
            if any(counts.values()):
                raise SystemExit(f"{name}: the locator scan found {counts}")
            left_out_scan[name] = counts

    destination.mkdir(parents=True)
    try:
        for name, data in payload.items():
            (destination / name).write_bytes(data)
        (destination / EXCERPT_NAME).write_bytes(excerpt)
        scan = scanner.scan(destination)
        blocking = {k: v["files"] for k, v in scan.items() if v["files"]}
        if blocking:
            raise SystemExit(f"the locator scan found private locators in the copies: {blocking}")
        for name in payload:
            if sha256_bytes((destination / name).read_bytes()) != copies[name]["sha256"]:
                raise SystemExit(f"{name}: the written copy is not byte-identical")
        record = {
            "schema_version": 1,
            "record_date": "2026-11-19",
            "purpose": (
                "Tracked, byte-identical copies of the PQQ evidence record behind main-text Figure 4, "
                "and a tracked excerpt of the AM1 Bakta annotation table, so that the figure's generator "
                "runs from the public clean tree. The originals stay gitignored."
            ),
            "copies": copies,
            "left_out": left_out,
            "locator_scan": {
                "scanner": SCANNER,
                "files_per_class": {k: v["files"] for k, v in scan.items()},
                "left_out": left_out_scan,
            },
            "bakta": {
                "full_table": {
                    "path": BAKTA_SOURCE, "size_bytes": BAKTA_PIN[0], "sha256": BAKTA_PIN[1], "tracked": False,
                },
                "excerpt": {
                    "path": DESTINATION + EXCERPT_NAME, "size_bytes": len(excerpt),
                    "sha256": sha256_bytes(excerpt), **excerpt_info,
                },
            },
            "facts_sheet": {"path": FACTS, "sha256": FACTS_SHA256, "pinned_by": FACTS_PIN, "copied": False},
        }
        with (destination / "record_hashes.json").open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    except BaseException:
        shutil.rmtree(destination)
        raise
    return record


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--source-root", type=Path, required=True,
                        help="Checkout that holds the gitignored data/ files (read only)")
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    print(json.dumps(build(args.source_root, args.repository), indent=2, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
