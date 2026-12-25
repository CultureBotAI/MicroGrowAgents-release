"""Local artifact checks distinguish a partial install from broken lineage (#1202)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests import test_provenance_manifest as checks


CLUSTERING_DIR = (
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results"
    "_experimental_analysis_clustering_absolute"
)
PRIVATE_WORKBOOK = (
    "data/experimental/round2_validation/48well/05222026_top5_media_dbtl1.xlsx"
)


@pytest.fixture
def partial_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project download supplies experimental data without every private output."""
    (tmp_path / "data/experimental").mkdir(parents=True)
    policy = tmp_path / "provenance/input_availability.json"
    policy.parent.mkdir()
    policy.write_text(json.dumps({"schema_version": 1, "files": {}}))
    monkeypatch.setattr(checks, "REPO_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _boundary_manifest(*entities: dict) -> dict:
    return {
        "entities": list(entities),
        "activities": [{
            "activity_id": "act:measurement",
            "determinism": "PHYSICAL_EXECUTION",
            "generated": [entity["entity_id"] for entity in entities],
        }],
    }


def _boundary_entity(path: str, **changes: object) -> dict:
    return {
        "entity_id": f"ent:{path}", "path": path,
        "availability": "NOT_RETAINED", "frozen": True,
        **changes,
    }


def _withhold_workbook(root: Path) -> None:
    """Use the real approved policy, including its binding to the frozen original."""
    for name in (
        "provenance/frozen_distribution/availability.json", "frozen_baseline.json",
    ):
        source = Path(__file__).resolve().parents[1] / name
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(json.loads(source.read_text())))


def test_missing_round2_clustering_skips_only_its_local_sweep(partial_install: Path) -> None:
    with pytest.raises(pytest.skip.Exception, match="no round-2 clustering directories"):
        checks.test_no_round2_clustering_dir_on_disk_lacks_a_generating_activity(
            {"entities": [], "activities": []},
        )


@pytest.mark.parametrize("broken", ["entity", "generated_by", "activity", "generated"])
def test_present_clustering_requires_a_complete_generation_edge(
    partial_install: Path, broken: str,
) -> None:
    (partial_install / CLUSTERING_DIR).mkdir(parents=True)
    entity = {"entity_id": "ent:cluster", "path": f"{CLUSTERING_DIR}/clusters.tsv",
              "generated_by": "act:cluster"}
    activity = {"activity_id": "act:cluster", "generated": ["ent:cluster"]}
    manifest = {"entities": [entity], "activities": [activity]}
    if broken == "entity":
        manifest["entities"] = []
    elif broken == "activity":
        manifest["activities"] = []
    else:
        (entity if broken == "generated_by" else activity).pop(broken)
    with pytest.raises(AssertionError, match="no .*generating activity"):
        checks.test_no_round2_clustering_dir_on_disk_lacks_a_generating_activity(manifest)


def test_present_clustering_with_generation_edge_passes(partial_install: Path) -> None:
    (partial_install / CLUSTERING_DIR).mkdir(parents=True)
    checks.test_no_round2_clustering_dir_on_disk_lacks_a_generating_activity({
        "entities": [{"entity_id": "ent:cluster", "path": f"{CLUSTERING_DIR}/clusters.tsv",
                      "generated_by": "act:cluster"}],
        "activities": [{"activity_id": "act:cluster", "generated": ["ent:cluster"]}],
    })


@pytest.mark.parametrize("withheld", [False, True])
def test_absent_boundary_output_reports_local_verification_limit(
    partial_install: Path, withheld: bool,
) -> None:
    if withheld:
        _withhold_workbook(partial_install)
    entity = _boundary_entity(PRIVATE_WORKBOOK)
    with pytest.raises(pytest.skip.Exception, match="withheld" if withheld else "NOT_RETAINED"):
        checks.test_every_boundary_activity_freezes_its_outputs(_boundary_manifest(entity))


@pytest.mark.parametrize("availability", ["NOT_RETAINED", "IN_REPO"])
@pytest.mark.parametrize("frozen", [False, True])
def test_present_boundary_output_still_requires_frozen_checksum(
    partial_install: Path, availability: str, frozen: bool,
) -> None:
    _withhold_workbook(partial_install)
    target = partial_install / PRIVATE_WORKBOOK
    target.parent.mkdir(parents=True)
    target.write_bytes(b"private original fixture")
    entity = _boundary_entity(PRIVATE_WORKBOOK, availability=availability, frozen=frozen)
    with pytest.raises(AssertionError, match="not frozen|lacks a sha256"):
        checks.test_every_boundary_activity_freezes_its_outputs(_boundary_manifest(entity))


def test_absence_does_not_hide_unfrozen_boundary_record(partial_install: Path) -> None:
    entity = _boundary_entity("missing.csv", frozen=False)
    with pytest.raises(AssertionError, match="not frozen"):
        checks.test_every_boundary_activity_freezes_its_outputs(_boundary_manifest(entity))


def test_claimed_available_boundary_requires_a_checksum_even_when_absent(
    partial_install: Path,
) -> None:
    entity = _boundary_entity("missing.csv", availability="IN_REPO")
    with pytest.raises(AssertionError, match="lacks a sha256"):
        checks.test_every_boundary_activity_freezes_its_outputs(_boundary_manifest(entity))


@pytest.mark.parametrize("absent_first", [False, True])
def test_missing_boundary_does_not_skip_another_broken_present_output(
    partial_install: Path, absent_first: bool,
) -> None:
    (partial_install / "present.csv").write_text("value\n1\n")
    present = _boundary_entity("present.csv", availability="IN_REPO")
    absent = _boundary_entity("missing.csv")
    entities = [absent, present] if absent_first else [present, absent]
    with pytest.raises(AssertionError, match="lacks a sha256"):
        checks.test_every_boundary_activity_freezes_its_outputs(_boundary_manifest(*entities))


def test_available_frozen_boundary_with_checksum_passes(partial_install: Path) -> None:
    (partial_install / "present.csv").write_text("value\n1\n")
    entity = _boundary_entity("present.csv", availability="IN_REPO", sha256="a" * 64)
    checks.test_every_boundary_activity_freezes_its_outputs(_boundary_manifest(entity))
