"""The label of the AI-drafted ingredient tables names every copy and agrees with the review (#1917)."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
LABEL = json.loads((REPO_ROOT / "provenance/deposit/ingredient_tables_label_2026-12-04.json").read_text(encoding="utf-8"))
REVIEW = REPO_ROOT / LABEL["review"]["manifest"]


def digest(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_every_copy_in_the_repository_is_listed() -> None:
    labelled = {table["sha256"] for table in LABEL["tables"]}
    copies = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "provenance").rglob("*.csv")
        if digest(path) in labelled
    }
    assert copies == {path for table in LABEL["tables"] for path in table["repository_copies"]}


def test_the_deposited_tables_are_the_ones_the_candidate_carries() -> None:
    record = REPO_ROOT / LABEL["candidate"]
    if not record.exists():
        pytest.skip("a later candidate has replaced this one in the public tree")
    candidate = json.loads(record.read_text(encoding="utf-8"))
    carried = {item["repository_path"]: item["sha256"] for item in candidate["payload_items"]}
    deposited = {table["deposit_member"]: table["sha256"] for table in LABEL["tables"] if table["deposit_member"]}
    assert len(deposited) == 2
    assert deposited.items() <= carried.items()


def test_the_counts_are_those_of_the_review() -> None:
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    set_aside = {name: count for name, count in review["dispositions"].items() if name.startswith("exclude_")}
    assert LABEL["review"]["statements"] == review["row_count"]
    assert LABEL["review"]["set_aside"] == sum(set_aside.values())
    assert LABEL["review"]["set_aside_by_reason"] == set_aside


def test_the_enriched_table_repeats_the_notes() -> None:
    bundle = REPO_ROOT / "provenance/prereg/evidence_v1"
    with (bundle / "mp_base_with_roles.csv").open(encoding="utf-8-sig", newline="") as handle:
        notes = {v for row in csv.DictReader(handle) for c, v in row.items() if v and "DOI" not in c and len(v.split()) >= 4}
    with (bundle / "ingredient_properties.csv").open(encoding="utf-8-sig", newline="") as handle:
        enriched = {value for row in csv.DictReader(handle) for value in row.values()}
    assert len(notes & enriched) / len(notes) > 0.95
