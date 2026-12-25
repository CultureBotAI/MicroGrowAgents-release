"""Privacy derivatives preserve pinned source data and input boundaries (#966)."""

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from scripts import redact_nd_pqq_reference as redaction
from scripts.hash_input_data import INPUT_PATTERNS


def _source_text() -> str:
    """Use invented metadata; the real private source is never a test fixture."""
    return (
        "# Invented contributor identity and private correspondence metadata\n"
        "# Another private header line\n\n"
        "reference_id: synthetic_reference\n"
        "doi: 10.0000/example\n"
        "abstract_excerpt: |-\n"
        '  "A scientific quotation that must remain exactly unchanged."\n'
        "  Private correspondence annotation to remove.\n"
        "relevance: retained scientific context\n"
        "provenance:\n"
        "  entered_project_via: >-\n"
        "    Invented email subject and date\n"
        "  raised_by: Invented collaborator and affiliation\n"
        "  supports_manifest_entity: ent:synthetic\n"
        "  supports_claim: retained claim identifier\n"
        "  note: >-\n"
        "    Invented private note\n"
        "caveats:\n"
        "  - retained scientific limitation\n"
    )


def _pinned_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    source = tmp_path / "private-source.yaml"
    source.write_text(_source_text())
    monkeypatch.setattr(redaction, "ORIGINAL_SHA256", hashlib.sha256(source.read_bytes()).hexdigest())
    return source


def test_derivative_stays_outside_input_patterns_and_frozen_paths(tmp_path: Path) -> None:
    """A sibling YAML would be hashed; the dedicated subdirectory is excluded."""
    root = Path(__file__).resolve().parents[2]
    frozen = json.loads((root / "frozen_baseline.json").read_text())
    frozen_paths = {entry.get("path") for entry in frozen["entities"].values()}
    for relative in (redaction.DERIVATIVE_PATH, redaction.RECORD_PATH,
                     Path("data/references/NOTICE.md"), Path("data/references/ERRATA.json")):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("synthetic artifact")
        assert str(relative) not in frozen_paths
    assert not {p for pattern in INPUT_PATTERNS for p in tmp_path.glob(pattern)}
    sibling = tmp_path / "data/references/nd_pqq_precipitation_reference.redacted.yaml"
    sibling.write_text("a sibling would change the fingerprint")
    assert sibling in {p for pattern in INPUT_PATTERNS for p in tmp_path.glob(pattern)}


def test_redaction_metadata_agrees_with_the_distribution_policy() -> None:
    root = Path(__file__).resolve().parents[2]
    policy = json.loads((root / "provenance/input_availability.json").read_text())
    private = policy["files"][str(redaction.ORIGINAL_PATH)]
    assert private["sha256"] == redaction.ORIGINAL_SHA256
    assert private["status"] == "withheld"
    assert private["derivative"]["path"] == str(redaction.DERIVATIVE_PATH)
    assert private["derivative"]["record_path"] == str(redaction.RECORD_PATH)
    assert str(redaction.ORIGINAL_PATH) not in policy["public_originals"]


def test_redaction_preserves_scientific_quotation_and_other_fields() -> None:
    source = _source_text()
    before = yaml.safe_load(source)
    text = redaction.redact_document(source)
    after = yaml.safe_load(text)
    assert after["abstract_excerpt"].splitlines()[0] == before["abstract_excerpt"].splitlines()[0]
    assert "Private correspondence annotation" not in text
    assert "Invented" not in text
    assert source.split("reference_id:", 1)[0] not in text
    for key in ("entered_project_via", "raised_by", "note"):
        before["provenance"].pop(key)
        after["provenance"].pop(key)
    before.pop("abstract_excerpt")
    after.pop("abstract_excerpt")
    assert after == before


def test_wrong_source_pin_refuses_before_creating_outputs(tmp_path: Path) -> None:
    source = tmp_path / "source.yaml"
    source.write_text(_source_text())
    root = tmp_path / "installation"
    with pytest.raises(ValueError, match="pinned"):
        redaction.prepare_derivative(source, root)
    assert source.read_text() == _source_text()
    assert not root.exists()


def test_prepare_records_hashes_and_field_keys_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _pinned_source(tmp_path, monkeypatch)
    before = source.read_bytes()
    root = tmp_path / "installation"
    record = redaction.prepare_derivative(source, root)
    derivative = root / redaction.DERIVATIVE_PATH
    assert record == json.loads((root / redaction.RECORD_PATH).read_text())
    assert record["original_sha256"] == hashlib.sha256(before).hexdigest()
    assert record["derivative_sha256"] == hashlib.sha256(derivative.read_bytes()).hexdigest()
    assert record["redacted_fields"] == [
        "header_comments", "abstract_excerpt.annotation", "provenance.entered_project_via",
        "provenance.raised_by", "provenance.note",
    ]
    assert "Invented" not in json.dumps(record)
    assert source.read_bytes() == before
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()) == sorted([
        str(redaction.DERIVATIVE_PATH), str(redaction.RECORD_PATH),
    ])


def test_existing_record_preserves_both_source_and_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _pinned_source(tmp_path, monkeypatch)
    root = tmp_path / "installation"
    record = root / redaction.RECORD_PATH
    record.parent.mkdir(parents=True)
    record.write_text("retained existing record")
    with pytest.raises(FileExistsError):
        redaction.prepare_derivative(source, root)
    assert record.read_text() == "retained existing record"
    assert not (root / redaction.DERIVATIVE_PATH).exists()
    assert source.read_text() == _source_text()


def test_symlinked_output_directory_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _pinned_source(tmp_path, monkeypatch)
    root = tmp_path / "installation"
    outside = tmp_path / "retained"
    outside.mkdir()
    parent = root / redaction.DERIVATIVE_PATH.parent
    parent.parent.mkdir(parents=True)
    parent.symlink_to(outside, target_is_directory=True)
    with pytest.raises(FileExistsError, match="symlink"):
        redaction.prepare_derivative(source, root)
    assert list(outside.iterdir()) == []


def test_existing_derivative_is_never_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _pinned_source(tmp_path, monkeypatch)
    root = tmp_path / "installation"
    derivative = root / redaction.DERIVATIVE_PATH
    derivative.parent.mkdir(parents=True)
    derivative.write_text("retained differing derivative")
    with pytest.raises(FileExistsError):
        redaction.prepare_derivative(source, root)
    assert derivative.read_text() == "retained differing derivative"
    assert not (root / redaction.RECORD_PATH).exists()
