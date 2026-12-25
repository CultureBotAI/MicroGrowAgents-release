"""Distribution exclusions must not conceal changed or unlisted inputs (#966)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from microgrowagents.utils.checksums import compute_paths_checksums, load_input_availability, verify_paths_checksums
from scripts import hash_input_data as inputs
from scripts import verify_frozen_baseline as frozen


def _fixture(root: Path) -> tuple[dict, dict]:
    """Record real public/private files before simulating a public installation."""
    (root / "public.tsv").write_text("public pinned bytes\n")
    (root / "private.yaml").write_text("private pinned bytes\n")
    manifest = compute_paths_checksums(["*.tsv", "*.yaml"], root=root)
    availability = {"private.yaml": {
        "sha256": manifest["checksums"]["private.yaml"]["sha256"],
        "status": "unavailable", "reason": "Not distributed: KEGG licence restrictions.",
    }}
    return manifest, availability


def _redacted(root: Path, availability: dict) -> None:
    folder = root / "redacted"
    folder.mkdir()
    derivative, record = folder / "reference.yaml", folder / "redaction.json"
    derivative.write_text("public derivative\n")
    record.write_text('{"redacted_fields": ["provenance.note"]}\n')
    availability["private.yaml"].update({
        "status": "withheld", "reason": "Withheld (privacy).",
        "derivative": {
            "path": "redacted/reference.yaml", "sha256": hashlib.sha256(derivative.read_bytes()).hexdigest(),
            "record_path": "redacted/redaction.json", "record_sha256": hashlib.sha256(record.read_bytes()).hexdigest(),
        },
    })


def test_unlisted_pattern_match_fails_even_when_recorded_files_match(tmp_path: Path) -> None:
    manifest, _ = _fixture(tmp_path)
    (tmp_path / "unreviewed.tsv").write_text("new material\n")
    result = verify_paths_checksums(manifest, root=tmp_path)
    assert result["valid"] is False
    assert result["unlisted"] == ["unreviewed.tsv"]


def test_withheld_license_is_reported_without_claiming_a_fingerprint(tmp_path: Path) -> None:
    manifest, availability = _fixture(tmp_path)
    (tmp_path / "private.yaml").unlink()
    result = verify_paths_checksums(manifest, root=tmp_path, availability=availability)
    assert result["valid"] is True
    assert result["missing"] == []
    assert result["unavailable"]["private.yaml"]["status"] == "unavailable"
    assert "KEGG" in result["unavailable"]["private.yaml"]["reason"]
    assert result["combined_sha256_matches"] is None


def test_present_excluded_file_is_still_checked_for_drift(tmp_path: Path) -> None:
    manifest, availability = _fixture(tmp_path)
    (tmp_path / "private.yaml").write_text("drifted bytes\n")
    result = verify_paths_checksums(manifest, root=tmp_path, availability=availability)
    assert result["valid"] is False
    assert result["mismatched"] == ["private.yaml"]
    assert result["unavailable"] == {}


@pytest.mark.parametrize("change", [None, "derivative", "record"])
def test_redacted_derivative_is_separately_pinned(tmp_path: Path, change: str | None) -> None:
    manifest, availability = _fixture(tmp_path)
    _redacted(tmp_path, availability)
    (tmp_path / "private.yaml").unlink()
    if change:
        name = "reference.yaml" if change == "derivative" else "redaction.json"
        (tmp_path / "redacted" / name).write_text("drift\n")
    before = json.dumps(manifest, sort_keys=True)
    result = verify_paths_checksums(manifest, root=tmp_path, availability=availability)
    assert result["valid"] is (change is None)
    status = result["unavailable"]["private.yaml"]
    assert status["status"] == "withheld"
    assert status["derivative_state"] == ("available" if change is None else "drifted")
    assert result["combined_sha256_matches"] is None
    assert json.dumps(manifest, sort_keys=True) == before


def test_missing_public_file_is_not_an_approved_exclusion(tmp_path: Path) -> None:
    manifest, availability = _fixture(tmp_path)
    (tmp_path / "public.tsv").unlink()
    result = verify_paths_checksums(manifest, root=tmp_path, availability=availability)
    assert result["valid"] is False
    assert result["missing"] == ["public.tsv"]
    assert result["combined_sha256_matches"] is None


def test_availability_cannot_bless_a_different_original_pin(tmp_path: Path) -> None:
    manifest, availability = _fixture(tmp_path)
    availability["private.yaml"]["sha256"] = "0" * 64
    (tmp_path / "private.yaml").unlink()
    with pytest.raises(ValueError, match="pin"):
        verify_paths_checksums(manifest, root=tmp_path, availability=availability)


def test_malformed_availability_metadata_has_an_explicit_validation_error(tmp_path: Path) -> None:
    path = tmp_path / "availability.json"
    valid = {"sha256": "0" * 64, "status": "withheld", "reason": "privacy"}
    malformed: list[object] = [
        [], None, "text", {"schema_version": 1, "files": []},
        {"schema_version": 1, "files": {"private.yaml": None}},
        {"schema_version": 1, "files": {"private.yaml": {**valid, "sha256": None}}},
        {"schema_version": 1, "files": {"private.yaml": {**valid, "reason": []}}},
        {"schema_version": 1, "files": {"private.yaml": {**valid, "derivative": []}}},
        {"schema_version": 1, "files": {"private.yaml": {**valid, "derivative": {}}}},
        {"schema_version": 1, "files": {"private.yaml": {**valid, "derivative": {"path": 17}}}},
    ]
    for document in malformed:
        path.write_text(json.dumps(document))
        with pytest.raises(ValueError, match="[Aa]vailability"):
            load_input_availability(path)


def test_unlisted_file_still_fails_when_original_fingerprint_is_not_checkable(tmp_path: Path) -> None:
    manifest, availability = _fixture(tmp_path)
    (tmp_path / "private.yaml").unlink()
    (tmp_path / "extra.tsv").write_text("unreviewed\n")
    result = verify_paths_checksums(manifest, root=tmp_path, availability=availability)
    assert result["valid"] is False
    assert result["combined_sha256_matches"] is None
    assert result["unlisted"] == ["extra.tsv"]


def test_missing_redacted_distribution_cannot_pass_curated_verification(tmp_path: Path) -> None:
    manifest, availability = _fixture(tmp_path)
    _redacted(tmp_path, availability)
    (tmp_path / "private.yaml").unlink()
    (tmp_path / "redacted/reference.yaml").unlink()
    result = verify_paths_checksums(manifest, root=tmp_path, availability=availability)
    assert result["valid"] is False
    assert result["unavailable"]["private.yaml"]["derivative_state"] == "missing"
    assert result["missing"] == ["redacted/reference.yaml"]


def test_tracked_availability_preserves_the_manifest_scope(tmp_path: Path) -> None:
    """Public derivatives and notices must never become new curated glob matches."""
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "input_data_manifest.json").read_text())
    baseline = json.loads((root / "frozen_baseline.json").read_text())
    metadata = json.loads((root / "provenance/input_availability.json").read_text())
    assert len(metadata["public_originals"]) == 16
    assert len(metadata["files"]) == 5
    assert set(metadata["public_originals"]) <= set(manifest["checksums"])
    assert set(metadata["public_originals"]).isdisjoint(metadata["files"])
    for path, entry in metadata["files"].items():
        assert entry["sha256"] == manifest["checksums"][path]["sha256"]
    private = metadata["files"]["data/references/nd_pqq_precipitation_reference.yaml"]
    assert private["sha256"] == baseline["entities"]["ent:r2_nd_pqq_reference"]["sha256"]
    for rel in (private["derivative"]["path"], private["derivative"]["record_path"],
                "data/references/NOTICE.md", "data/references/ERRATA.json"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic public distribution metadata\n")
    assert not [path for pattern in inputs.INPUT_PATTERNS for path in tmp_path.glob(pattern)]


def test_curated_compute_refuses_to_repin(tmp_path: Path, monkeypatch, capsys) -> None:
    manifest, _ = _fixture(tmp_path)
    target = tmp_path / "manifest.json"
    target.write_text(json.dumps(manifest))
    before = target.read_bytes()
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    assert inputs.cmd_compute(target, "curated") != 0
    assert target.read_bytes() == before
    assert "frozen" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("destination", ["direct", "normalized", "symlink", "hardlink"])
def test_round2_compute_cannot_replace_frozen_curated_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys, destination: str,
) -> None:
    """A dataset override must not bypass the frozen destination guard (#1066)."""
    frozen_path = tmp_path / "input_data_manifest.json"
    original = b'{"frozen": "retained curated pin record"}\n'
    frozen_path.write_bytes(original)
    before = frozen_path.stat().st_mtime_ns
    target = frozen_path
    if destination == "normalized":
        (tmp_path / "subdir").mkdir()
        target = tmp_path / "subdir/../input_data_manifest.json"
    elif destination in {"symlink", "hardlink"}:
        target = tmp_path / "alias.json"
        if destination == "symlink":
            target.symlink_to(frozen_path)
        else:
            os.link(frozen_path, target)
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DEFAULT_MANIFEST", frozen_path)
    assert inputs.cmd_compute(target, "round2-primary") != 0
    assert frozen_path.read_bytes() == original
    assert frozen_path.stat().st_mtime_ns == before
    assert "frozen" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("existing", [False, True])
def test_round2_compute_still_writes_its_separate_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, existing: bool,
) -> None:
    """Protecting curated pins must preserve the separate round-2 command (#1066)."""
    frozen_path = tmp_path / "input_data_manifest.json"
    frozen_path.write_bytes(b'{"frozen": "retained curated pin record"}\n')
    before = frozen_path.read_bytes()
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DEFAULT_MANIFEST", frozen_path)
    target = tmp_path / "round2_primary_data_manifest.json"
    if existing:
        target.write_text('{"previous": "separate round-2 record"}')
    assert inputs.cmd_compute(target, "round2-primary") == 0
    assert json.loads(target.read_text())["patterns"] == inputs.DATASETS["round2-primary"].patterns
    assert frozen_path.read_bytes() == before


@pytest.mark.parametrize("alias", ["symlink", "hardlink"])
def test_round2_compute_refuses_alias_created_during_hashing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, alias: str,
) -> None:
    """A late output alias must not bypass frozen-manifest protection (#1066)."""
    frozen_path = tmp_path / "input_data_manifest.json"
    original = b'{"frozen": "retained curated pin record"}\n'
    frozen_path.write_bytes(original)
    before = frozen_path.stat().st_mtime_ns
    target = tmp_path / "round2_primary_data_manifest.json"
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DEFAULT_MANIFEST", frozen_path)
    compute = inputs.compute_paths_checksums

    def create_alias(*args, **kwargs):
        result = compute(*args, **kwargs)
        if alias == "symlink":
            target.symlink_to(frozen_path)
        else:
            os.link(frozen_path, target)
        return result

    monkeypatch.setattr(inputs, "compute_paths_checksums", create_alias)
    assert inputs.cmd_compute(target, "round2-primary") != 0
    assert frozen_path.read_bytes() == original
    assert frozen_path.stat().st_mtime_ns == before
    assert not list(tmp_path.glob(".input-manifest-*"))


@pytest.mark.parametrize("alias", ["symlink", "hardlink"])
def test_round2_publication_never_truncates_a_late_frozen_alias(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, alias: str,
) -> None:
    """Exclusive staging avoids following a leaf alias after the last check (#1066)."""
    frozen_path = tmp_path / "input_data_manifest.json"
    original = b'{"frozen": "retained curated pin record"}\n'
    frozen_path.write_bytes(original)
    before = frozen_path.stat().st_mtime_ns
    target = tmp_path / "round2_primary_data_manifest.json"
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DEFAULT_MANIFEST", frozen_path)
    replace = os.replace
    published: list[Path] = []

    def create_alias_then_publish(source, destination):
        destination = Path(destination)
        if alias == "symlink":
            destination.symlink_to(frozen_path)
        else:
            os.link(frozen_path, destination)
        replace(source, destination)
        published.append(destination)

    monkeypatch.setattr(os, "replace", create_alias_then_publish)
    assert inputs.cmd_compute(target, "round2-primary") == 0
    assert published == [target]
    assert frozen_path.read_bytes() == original
    assert frozen_path.stat().st_mtime_ns == before
    assert json.loads(target.read_text())["patterns"] == inputs.DATASETS["round2-primary"].patterns
    assert not list(tmp_path.glob(".input-manifest-*"))


def test_cli_reports_partial_verification_without_rewriting_manifest(tmp_path: Path, monkeypatch, capsys) -> None:
    manifest, availability = _fixture(tmp_path)
    target = tmp_path / "manifest.json"
    target.write_text(json.dumps(manifest))
    policy = tmp_path / "availability.json"
    policy.write_text(json.dumps({"schema_version": 1, "public_originals": ["public.tsv"], "files": availability}))
    (tmp_path / "private.yaml").unlink()
    before = target.read_bytes()
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "AVAILABILITY", policy, raising=False)
    assert inputs.cmd_verify(target) == 0
    output = capsys.readouterr().out
    assert "unavailable" in output.lower() and "KEGG" in output
    assert "not checkable" in output
    assert "All input files match" not in output
    assert target.read_bytes() == before


def test_frozen_baseline_reports_withheld_original_and_derivative(tmp_path: Path, monkeypatch, capsys) -> None:
    manifest, availability = _fixture(tmp_path)
    _redacted(tmp_path, availability)
    baseline = tmp_path / "frozen.json"
    baseline.write_text(json.dumps({"entities": {"ent:private": {
        "path": "private.yaml", "sha256": manifest["checksums"]["private.yaml"]["sha256"],
    }}}))
    policy = tmp_path / "availability.json"
    policy.write_text(json.dumps({"schema_version": 1, "public_originals": [], "files": availability}))
    (tmp_path / "private.yaml").unlink()
    monkeypatch.setattr(frozen, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(frozen, "BASELINE", baseline)
    monkeypatch.setattr(frozen, "AVAILABILITY", policy, raising=False)
    before = baseline.read_bytes()
    assert frozen.main([]) == 0
    output = capsys.readouterr().out
    assert "WITHHELD" in output and "privacy" in output
    assert "redacted derivative available" in output
    assert "MISSING  ent:private" not in output
    assert baseline.read_bytes() == before
    (tmp_path / "redacted/reference.yaml").write_text("changed derivative\n")
    assert frozen.main([]) == 1


@pytest.mark.parametrize("provided", [(), ("yaml",), ("tsv",), ("yaml", "tsv")])
def test_kegg_gates_keep_bakta_tests_running(tmp_path: Path, provided: tuple[str, ...]) -> None:
    """A shipped Bakta pair does not enable tests of withheld KEGG maps."""
    import yaml

    repo = tmp_path / "clone"
    refs, tests = repo / "data/references", repo / "tests/scripts"
    refs.mkdir(parents=True)
    tests.mkdir(parents=True)
    module = Path(__file__).parent / "scripts/test_generate_ko_to_go_maps.py"
    target = tests / module.name
    target.write_bytes(module.read_bytes())
    data = {"metadata": {"source": "KEGG", "genomes_analyzed": 1, "total_ko_entries": 1,
                         "total_go_terms": 1, "date_generated": "fixture", "api_endpoint": "fixture",
                         "ko_entries_queried": 1, "successful_mappings": 1},
            "ko_to_go": {"K00001": {"total_go_terms": 1, "go_terms": [
                {"go_id": "GO:0004022", "support_genes": ["gene"], "go_aspect": "molecular_function"}]}}}
    (refs / "ko_to_go_map_bakta.yaml").write_text(yaml.safe_dump(data))
    tsv = "ko_id\tgo_terms\tgo_count\tsupport_genes\nK00001\tGO:0004022\t1\tgene\n"
    (refs / "ko_to_go_map_bakta.tsv").write_text(tsv)
    for suffix in provided:
        (refs / f"ko_to_go_map_uniprot.{suffix}").write_text(yaml.safe_dump(data) if suffix == "yaml" else tsv)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTEST_ADDOPTS="",
               FORCE_COLOR="1", PY_COLORS="1")
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "--color=no", "--noconftest", "-p", "no:cacheprovider",
                          str(target)], cwd=repo, env=env, capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stdout + run.stderr
    assert ("19 passed" if len(provided) == 2 else "7 passed, 12 skipped") in run.stdout
