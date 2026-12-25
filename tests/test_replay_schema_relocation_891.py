"""A relocated schema reference needs byte-identity proof, not a path waiver (#891)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_provenance_replay as harness  # noqa: E402

SCHEMA = Path("src/microgrowagents/schema/experimental_design_schema.yaml")
ENTITY = "ent:r1_design_validation"


@pytest.fixture
def relocated_reports(tmp_path, monkeypatch):
    """Real files in two distinct checkout directories; no schema reads are mocked."""
    current, original = tmp_path / "current", tmp_path / "original"
    for root in (current, original):
        schema = root / SCHEMA
        schema.parent.mkdir(parents=True)
        schema.write_text("id: https://example.invalid/design\nname: Design\nclasses: {}\n")
    monkeypatch.setattr(harness, "REPO_ROOT", current)
    before = dict(schema_path=str(original / SCHEMA), status="VALID", errors=[], count=3)
    after = {**before, "schema_path": str(current / SCHEMA)}
    return current, original, before, after


def compare(reports, *, entity=ENTITY, method="NUMERIC_TOLERANCE"):
    current, original, before, after = reports
    baseline, observed = original / "report.yaml", current / "report.yaml"
    baseline.write_text(yaml.safe_dump(before))
    observed.write_text(yaml.safe_dump(after))
    old_bytes, new_bytes = baseline.read_bytes(), observed.read_bytes()
    result = harness.compare_output(
        entity, observed, harness.sha256_file(baseline), baseline, method, 1e-9, 1e-12
    )
    assert baseline.read_bytes() == old_bytes and observed.read_bytes() == new_bytes
    return result


def test_relocated_reference_to_identical_schema_is_verified_without_rewriting_reports(relocated_reports):
    result = compare(relocated_reports)
    assert result.status == "MATCH", result.detail
    assert "schema" in result.detail.lower()
    assert harness.sha256_file(relocated_reports[0] / SCHEMA) in result.detail


@pytest.mark.parametrize(
    "damage",
    [
        "changed_schema", "missing_original", "missing_current", "relative_original",
        "relative_current", "foreign_original_path", "foreign_current_root",
        "changed_status", "changed_count", "changed_unrelated_path", "nested_schema_path",
    ],
)
def test_relocation_does_not_hide_unproved_schema_or_report_changes(relocated_reports, damage):
    current, original, before, after = relocated_reports
    if damage == "changed_schema":
        (original / SCHEMA).write_text("id: https://example.invalid/another\nname: Other\n")
    elif damage == "missing_original":
        (original / SCHEMA).unlink()
    elif damage == "missing_current":
        (current / SCHEMA).unlink()
    elif damage == "relative_original":
        before["schema_path"] = str(SCHEMA)
    elif damage == "relative_current":
        after["schema_path"] = str(SCHEMA)
    elif damage == "foreign_original_path":
        alternate = original / "unrelated.yaml"
        alternate.write_bytes((original / SCHEMA).read_bytes())
        before["schema_path"] = str(alternate)
    elif damage == "foreign_current_root":
        alternate = current.parent / "foreign" / SCHEMA
        alternate.parent.mkdir(parents=True)
        alternate.write_bytes((current / SCHEMA).read_bytes())
        after["schema_path"] = str(alternate)
    elif damage == "changed_status":
        after["status"] = "INVALID"
    elif damage == "changed_count":
        after["count"] = 4
    elif damage == "changed_unrelated_path":
        before["input_path"], after["input_path"] = "old.tsv", "new.tsv"
    elif damage == "nested_schema_path":
        before["nested"] = {"schema_path": before["schema_path"]}
        after["nested"] = {"schema_path": after["schema_path"]}
    assert compare(relocated_reports).status == "MISMATCH"


@pytest.mark.parametrize(
    ("entity", "method"),
    [("ent:other_report", "NUMERIC_TOLERANCE"), (ENTITY, "BYTEWISE"), (ENTITY, "SET_EQUALITY")],
)
def test_relocation_proof_is_scoped_to_the_registered_validation_comparison(relocated_reports, entity, method):
    assert compare(relocated_reports, entity=entity, method=method).status == "MISMATCH"
