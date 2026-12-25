"""#1605/#1717: LICENSE is the signed licence for LBL IPO 2027-011, and stays so.

The signed originals (PDF and DOCX, received 2026-10-30) are kept outside the repository; the
tracked record names their hashes and the hash of the LICENSE text derived from them. A change to
LICENSE must update that record, so a reverted software name or a stray page artefact fails here.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RECORD = REPO / "provenance" / "licensing" / "signed_licence_ipo_2027-011.json"
SIGNED_NAME = "MicroGrowAgents — Agentic AI System for Microbial Cultivation Engineering (MGA)"


def test_license_matches_the_recorded_signed_text() -> None:
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    raw = (REPO / "LICENSE").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == record["license_sha256"]
    text = raw.decode("utf-8")
    assert text.count(SIGNED_NAME + " Copyright (c) 2026") == 2   # licence line and copyright notice
    assert "MicroGrowAgents (MGA) Copyright" not in text


def test_license_carries_no_page_footer_artefact() -> None:
    """The PDF prints a template marker in its page footers; the DOCX body has none (#1717)."""
    assert "102025 v2.0" not in (REPO / "LICENSE").read_text(encoding="utf-8")


def test_record_names_its_sources_without_personal_addresses() -> None:
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    assert "@" not in RECORD.read_text(encoding="utf-8")
    assert record["licensed_title_source"]
    assert {o["file"].rsplit(".", 1)[1] for o in record["originals"]} == {"pdf", "docx"}


VERSIONED_NAME = re.compile(
    r"licen[cs]e[\s,(:\-]{0,3}(?:v|version\s*)\d+(?:\.\d+)+", re.IGNORECASE
)


def test_the_docs_name_no_version_of_the_licence() -> None:
    """#1782 (owner, 2026-11-29, option 2): LICENSE names no version, so the docs give none.

    The two documents that called the licence "v2.0" no longer do, in any spelling. The
    "v2.0" was the template marker of the signed PDF's page footers (#1717). The identifier
    in the package metadata keeps its suffix. The curated-inputs notice is not checked here:
    its SHA-256 and size are pinned elsewhere.
    """
    for name in ("docs/LICENSING_MODEL.md", "docs/PUBLIC_RELEASE_CLEAN_TREE.md"):
        text = " ".join((REPO / name).read_text(encoding="utf-8").split())
        assert not VERSIONED_NAME.findall(text), (name, VERSIONED_NAME.findall(text))
    assert "LicenseRef-LBNL-NonCommercial-2.0" in (REPO / "pyproject.toml").read_text(encoding="utf-8")


def test_the_versioned_name_pattern_catches_each_spelling() -> None:
    for spelling in ("License v2.0", "Licence v2.0", "license (v2.0)", "License version 2.0",
                     "Licence, v2.0"):
        assert VERSIONED_NAME.search(spelling), spelling
    for unrelated in ("LicenseRef-LBNL-NonCommercial-2.0", "the licence. v1.3.0 is the tag",
                      'still says "v2.0"'):
        assert not VERSIONED_NAME.search(unrelated), unrelated
