"""The citation updates of the two ingredient tables rebuild from tracked inputs and keep candidates as candidates."""

from __future__ import annotations

import collections
import csv
import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "adhoc"))

import build_ingredient_citation_updates_20261204 as build  # noqa: E402

OUT = build.OUT
LOOKUPS = json.loads(build.LOOKUPS.read_text(encoding="utf-8"))
LEDGER = json.loads(build.LEDGER.read_text(encoding="utf-8"))
LABEL = json.loads((REPO_ROOT / "provenance/deposit/ingredient_tables_label_2026-12-04.json").read_text(encoding="utf-8"))
LICENCE = json.loads((REPO_ROOT / "provenance/deposit/ingredient_tables_licence_2026-12-04.json").read_text(encoding="utf-8"))


def rows(name: str) -> list[dict[str, str]]:
    with (OUT / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def data_root() -> Path | None:
    """The checkout holding the original sheet, when it is present with its pinned bytes."""
    root = Path(os.environ.get("MGA_DATA_ROOT", REPO_ROOT))
    path = root / build.ORIGINAL
    return root if path.exists() and build.sha256(path) == build.ORIGINAL_SHA256 else None


def test_the_roles_table_updates_rebuild_from_tracked_inputs() -> None:
    files = build.build(None)
    assert files["roles_table_citation_updates.tsv"] == (OUT / "roles_table_citation_updates.tsv").read_text(encoding="utf-8")


def test_the_original_sheet_updates_and_summary_rebuild() -> None:
    root = data_root()
    if root is None:
        pytest.skip("the original ingredient sheet is not present (set MGA_DATA_ROOT)")
    for name, text in build.build(root).items():
        assert text == (OUT / name).read_text(encoding="utf-8"), name


@pytest.mark.parametrize("name", ["roles_table_citation_updates.tsv", "original_sheet_citation_updates.tsv"])
def test_every_candidate_awaits_a_person_and_nothing_else_does(name: str) -> None:
    for row in rows(name):
        assert (row["checked_by_person"] == "no") == row["citation_update"].startswith("candidate")
        if row["citation_update"].startswith("candidate"):
            assert row["other_supporting_doi"]


@pytest.mark.parametrize("name", ["roles_table_citation_updates.tsv", "original_sheet_citation_updates.tsv"])
def test_a_kept_citation_names_what_the_review_did_to_the_statement(name: str) -> None:
    """#1934: the citation of a narrowed or background-only statement supports the review's version, not the table's."""
    for row in rows(name):
        if row["review_disposition"]:
            assert row["statement_in_review"] == build.STATEMENT[row["review_disposition"]]
    kept = [row for row in rows(name) if row["citation_update"] == "keep the cited paper"]
    assert {row["review_disposition"] for row in kept} == {"retain_scoped", "revise_scoped", "secondary_context"}


def test_the_roles_table_counts_are_those_reported() -> None:
    table = rows("roles_table_citation_updates.tsv")
    assert len(table) == len(LEDGER["rows"]) == 403
    kinds = collections.Counter(row["citation_update"].split(":")[0] for row in table)
    assert kinds == {"keep the cited paper": 137, "candidate": 92, "none proposed": 174}
    kept = collections.Counter(row["review_disposition"] for row in table if row["citation_update"] == "keep the cited paper")
    assert kept == {"retain_scoped": 11, "revise_scoped": 108, "secondary_context": 18}
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    assert summary["roles_table"]["by_citation_update"] == dict(collections.Counter(r["citation_update"] for r in table))
    assert summary["roles_table"]["by_statement_in_review"] == dict(collections.Counter(r["statement_in_review"] for r in table))


def test_the_original_sheet_count_names_the_statements_it_counts() -> None:
    """#1936: 400 is the number of statements that have a citation column, not of all the sheet's statements."""
    sheet = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))["original_sheet"]
    assert "statements" not in sheet
    assert sheet["statements_with_a_citation_column"] == sheet["cited_statements"] + sheet["statements_citing_no_doi"]
    assert sheet["columns_without_a_citation_column"] == ["Concentration", "Solubility"]


def test_a_doi_is_absent_only_when_crossref_and_doi_org_both_say_so() -> None:
    records = LOOKUPS["records"]
    assert all(build.Lookups(records).found(doi) in (True, False) for doi in records)
    absent = {doi for doi, record in records.items() if record["crossref"] != 200}
    assert all(records[doi]["doi_org"] == 404 for doi in absent)
    unconfirmed = {s["doi"].lower() for s in LEDGER["sources"] if s["identity_confirmed"] is False}
    assert absent == unconfirmed


def test_the_retraction_controls_are_caught_and_no_cited_paper_is_retracted() -> None:
    records = LOOKUPS["records"]
    for control in LOOKUPS["controls"]:
        assert "retraction" in {u["type"] for u in records[control]["updated_by"]}
    cited = {d for name in ("roles_table_citation_updates.tsv",) for row in rows(name) for d in row["cited_doi"].split("; ") if d}
    assert not [d for d in cited if "retraction" in {u["type"] for u in records[d].get("updated_by") or []}]


def test_the_licence_names_the_two_labelled_tables_and_leaves_the_enriched_one_out() -> None:
    labelled = {t["deposit_member"]: t["sha256"] for t in LABEL["tables"] if t["deposit_member"]}
    licensed = {t["deposit_member"]: t["sha256"] for t in LICENCE["applies_to"] if t["deposit_member"]}
    assert licensed == labelled
    enriched = {t["sha256"] for t in LABEL["tables"] if not t["deposit_member"]}
    assert {t["sha256"] for t in LICENCE["not_covered"]} == enriched
    assert LICENCE["licence"] == "CC-BY-4.0" and LICENCE["decided_by"] == "owner"


def test_the_licence_says_which_pinned_notice_it_overrides_and_leaves_it_unchanged() -> None:
    """#1935: the candidate takes the original sheet's terms from NOTICE.md, which is pinned and says CC BY 4.0 is only planned."""
    availability = json.loads((REPO_ROOT / "provenance/input_availability.json").read_text(encoding="utf-8"))
    pinned = {n["source_path"]: n["sha256"] for n in availability["notices"].values()}
    overrides = LICENCE["overrides"]
    assert overrides["notice"] == "provenance/curated_inputs/NOTICE.md"
    assert build.sha256(REPO_ROOT / overrides["notice"]) == pinned[overrides["notice"]] == overrides["notice_sha256"]
    assert "other data" not in json.dumps(LICENCE)
