"""Approved CMM sheet files and read-only tracked-source validation (#1039).

Sixteen tabs live in the frozen evaluation bundle. The publications tab's
bibliographic metadata is tracked separately, because that bundle must stay
byte-identical; publication full texts are never part of either source.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

#: The sixteen tabs pinned in the frozen bundle ``provenance/prereg/evidence_v1/sheets``.
SHEET_FILES = tuple(f"BER_CMM_Data_for_AI_{name}_extended.tsv" for name in (
    "assays", "bioprocesses", "biosamples", "chemicals", "datasets",
    "genes_and_proteins", "growth_media", "growth_preferences",
    "macromolecular_structures", "media_ingredients", "pathways", "protocols",
    "screening_results", "strains", "taxa_and_genomes", "transcriptomics",
))

#: The publications tab (bibliographic metadata only), tracked outside the frozen bundle.
PUBLICATIONS_TAB = "BER_CMM_Data_for_AI_publications_extended.tsv"
PUBLICATIONS_TAB_DIRECTORY = "provenance/sheets_cmm"

#: Every tab a fallback build loads and the snapshot distributes, in loader (file-name) order.
DISTRIBUTED_SHEET_FILES = tuple(sorted((*SHEET_FILES, PUBLICATIONS_TAB)))


def frozen_cmm_sheets(root: Path) -> Path:
    """Return exactly the approved TSV source after checking its existing pins.

    The unchanged loader reads every TSV and any publications directory, so this
    source must contain exactly the approved TSV names and no publications path.
    Source files, manifests and local exports are never written or refreshed.
    """
    evidence = root / "provenance/prereg/evidence_v1"
    sheets = evidence / "sheets"
    if {path.name for path in sheets.glob("*.tsv")} != set(SHEET_FILES):
        raise ValueError("Frozen CMM sheet set is incomplete or contains unapproved TSV files")
    publications = sheets / "publications"
    if publications.exists() or publications.is_symlink():
        raise ValueError("Frozen CMM sheet fallback must not contain a publications path")
    manifest = json.loads((evidence / "MANIFEST.json").read_text())
    records = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(records, list):
        raise ValueError("Frozen CMM sheet pin manifest must contain a files list")
    expected = {"sheets/" + name for name in SHEET_FILES}
    pins = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("path"), str):
            raise ValueError("Invalid record in frozen CMM sheet pin manifest")
        path = record["path"]
        if path in expected:
            if path in pins:
                raise ValueError("Duplicate frozen CMM sheet pin: " + path)
            pins[path] = record
    if set(pins) != expected:
        raise ValueError("Frozen CMM sheet pin manifest is incomplete")
    for name in SHEET_FILES:
        source = sheets / name
        if not source.is_file() or source.is_symlink():
            raise ValueError("Frozen CMM sheet must be a regular file: " + name)
        pin = pins["sheets/" + name]
        data = source.read_bytes()
        if len(data) != pin.get("size_bytes") or hashlib.sha256(data).hexdigest() != pin.get("sha256"):
            raise ValueError("Frozen CMM sheet pin mismatch: " + name)
    return sheets


def tracked_publications_tab(root: Path) -> Path:
    """Return the tracked publications-tab TSV after checking its manifest pin.

    The directory must hold exactly this one TSV and no publications path, so no
    loader can pick up publisher full texts from it. Nothing is written.
    """
    directory = root / PUBLICATIONS_TAB_DIRECTORY
    if {path.name for path in directory.glob("*.tsv")} != {PUBLICATIONS_TAB}:
        raise ValueError("Tracked publications tab is missing or has unapproved TSV neighbours")
    publications = directory / "publications"
    if publications.exists() or publications.is_symlink():
        raise ValueError("Tracked publications tab must not sit beside a publications path")
    manifest = json.loads((directory / "MANIFEST.json").read_text())
    records = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(records, list):
        raise ValueError("Tracked publications tab manifest must contain a files list")
    pins = [record for record in records
            if isinstance(record, dict) and record.get("path") == PUBLICATIONS_TAB]
    if len(pins) != 1 or len(records) != 1:
        raise ValueError("Tracked publications tab manifest must pin exactly that one file")
    source = directory / PUBLICATIONS_TAB
    if not source.is_file() or source.is_symlink():
        raise ValueError("Tracked publications tab must be a regular file")
    data = source.read_bytes()
    if len(data) != pins[0].get("size_bytes") or hashlib.sha256(data).hexdigest() != pins[0].get("sha256"):
        raise ValueError("Tracked publications tab pin mismatch: " + PUBLICATIONS_TAB)
    return source
