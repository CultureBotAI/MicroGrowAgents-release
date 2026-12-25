"""#1109: distinguish pinned report delivery from real adapter-output completeness."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from tests import test_measurement_modality as audit


REPORT_DIRECTORY = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results"
    "_experimental_analysis_absolute"
)
REPORTS = {
    "ent:r2_interpretation": "INTERPRETATION_REPORT.md",
    "ent:r2_interpretation_evidence": "INTERPRETATION_EVIDENCE.md",
}


@pytest.fixture
def report_delivery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Bind two synthetic reports through the same canonical-manifest relationship."""
    directory = tmp_path / REPORT_DIRECTORY
    directory.mkdir(parents=True)
    entities = {}
    for entity_id, name in REPORTS.items():
        payload = f"Synthetic test input: {entity_id}\n".encode()
        (directory / name).write_bytes(payload)
        entities[entity_id] = {
            "path": str(REPORT_DIRECTORY / name),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
    (tmp_path / "frozen_baseline.json").write_text(
        json.dumps({"entities": entities}), encoding="utf-8"
    )
    declarations = tmp_path / "provenance/frozen_distribution"
    declarations.mkdir(parents=True)
    (declarations / "manifest.json").write_text(
        json.dumps({"members": [{"entity_id": key} for key in REPORTS]}),
        encoding="utf-8",
    )
    (declarations / "report_only_directories.json").write_text(
        json.dumps({"schema_version": 1, "directories": [{
            "path": str(REPORT_DIRECTORY), "entity_ids": list(REPORTS),
        }]}), encoding="utf-8",
    )
    # Change only the audit's filesystem root; keep the actual registry/parser.
    monkeypatch.setattr(audit, "REGISTRY_PATH", tmp_path / "schema/a/b/registry.yaml")
    assert audit.REGISTRY_PATH.parents[3] == tmp_path
    return tmp_path


def test_exact_declared_report_delivery_does_not_require_adapter_outputs(report_delivery):
    """The original on-disk audit fails this supported partial delivery (#1109)."""
    audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


@pytest.mark.parametrize("change", [
    "missing", "drifted", "extra_file", "extra_directory", "symlink",
    "directory_symlink", "undeclared",
])
def test_incomplete_or_untrusted_report_directory_still_fails(report_delivery, change):
    directory = report_delivery / REPORT_DIRECTORY
    report = directory / "INTERPRETATION_REPORT.md"
    if change == "missing":
        report.unlink()
    elif change == "drifted":
        report.write_text("Different synthetic bytes\n", encoding="utf-8")
    elif change == "extra_file":
        (directory / "unexpected.txt").write_text("extra\n", encoding="utf-8")
    elif change == "extra_directory":
        (directory / "unexpected").mkdir()
    elif change == "symlink":
        target = report_delivery / "source-report.md"
        report.rename(target)
        report.symlink_to(target)
    elif change == "directory_symlink":
        target = report_delivery / "source-reports"
        directory.rename(target)
        directory.symlink_to(target, target_is_directory=True)
    else:
        directory.rename(directory.with_name("other_round2_experimental_analysis_absolute"))
    with pytest.raises(AssertionError, match="NO measurement_modality.yaml"):
        audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


def test_reports_not_selected_for_distribution_do_not_qualify(report_delivery):
    manifest = report_delivery / "provenance/frozen_distribution/manifest.json"
    manifest.write_text('{"members": []}', encoding="utf-8")
    with pytest.raises(AssertionError, match="NO measurement_modality.yaml"):
        audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


@pytest.fixture
def complete_adapter(report_delivery):
    """Run the real adapter on existing tiny inputs, then audit its actual files."""
    from tests.test_scripts.test_build_round2_replicate_statistics import (
        _run_adapter,
        _write_nd_fixture,
    )

    inputs = report_delivery / "fixture_round2_asezuran"
    _write_nd_fixture(inputs)
    generated = report_delivery / "generated"
    _run_adapter("growth-samewell", inputs, generated)
    source = next(generated.glob("*_experimental_analysis_absolute"))
    target = report_delivery / REPORT_DIRECTORY
    shutil.copytree(source, target, dirs_exist_ok=True)
    return target


def test_complete_real_adapter_at_report_path_still_passes(complete_adapter):
    assert (complete_adapter / "measurement_modality.yaml").is_file()
    assert list(complete_adapter.glob("*replicate_statistics_absolute.tsv"))
    audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


@pytest.mark.parametrize("change, message", [
    ("missing_sidecar", "NO measurement_modality.yaml"),
    ("missing_statistics", "no replicate_statistics to check"),
    ("wrong_prefix", "declares.*but columns are"),
])
def test_real_adapter_completeness_and_prefix_guard_remain(complete_adapter, change, message):
    sidecar = complete_adapter / "measurement_modality.yaml"
    if change == "missing_sidecar":
        sidecar.unlink()
    elif change == "missing_statistics":
        for path in complete_adapter.glob("*replicate_statistics_absolute.tsv"):
            path.unlink()
    else:
        original = sidecar.read_text()
        replacement = original.replace(
            "column_prefix_after_postprocess: OD600", "column_prefix_after_postprocess: Abs740"
        )
        assert replacement != original
        sidecar.write_text(replacement)
    with pytest.raises(AssertionError, match=message):
        audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()
