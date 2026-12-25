"""#1847: the five tracked files of the 590 nm ART run have records in the Round-2 manifest.

Since #1848 the run's configuration, state record, excluded wells, package list and decision
record are tracked under provenance/art_590_run/, under the terms the person who ran it
stated. Each now has a frozen entity pinned to the hash sources.json records. The state
record is an output of the run. The configuration is one of its inputs, on the same footing
as the others, an equivalence established here: its canonical JSON gives the fingerprint the
run's state record holds. The excluded wells are not listed as an input, since the state
record does not fingerprint them; their record says how they relate to the run. The package
list (written after the run) and the decision record (sent on 2026-11-30) have no generating
activity here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from microgrowagents.provenance import builder
from scripts.adhoc import round2_release_view_1805 as release
from tests.release_tree import declared_manifest

REPO = Path(__file__).resolve().parents[1]
FOLDER = "provenance/art_590_run"
RUN = "act:r2_art_590_run"
#: file -> (entity, role, its relation to the run)
EXPECTED = {
    "config_used.json": ("ent:r2_art_590_config", "CONFIG", "used"),
    "state.json": ("ent:r2_art_590_state_record", "LOG", "generated"),
    "excluded_wells.csv": ("ent:r2_art_590_excluded_wells", "CURATED_INPUT", None),
    "environment_freeze.txt": ("ent:r2_art_590_package_list", "LOG", None),
    "DECISION_RECORD.md": ("ent:r2_art_590_decision_record", "REPORT", None),
}


@pytest.fixture(scope="module")
def round2() -> dict:
    return dict(builder.build_all())["round2_manifest.yaml"]


def _pins() -> dict:
    return json.loads((REPO / FOLDER / "sources.json").read_text(encoding="utf-8"))["files"]


def _entity(manifest: dict, entity_id: str) -> dict:
    (found,) = [e for e in manifest["entities"] if e["entity_id"] == entity_id]
    return found


def _run(manifest: dict) -> dict:
    (found,) = [a for a in manifest["activities"] if a["activity_id"] == RUN]
    return found


def test_each_tracked_file_has_one_frozen_record_pinned_to_its_source(round2: dict) -> None:
    pins = _pins()
    assert sorted(pins) == sorted(EXPECTED)
    for name, (entity_id, role, _) in EXPECTED.items():
        (entity,) = [e for e in round2["entities"] if e.get("path") == f"{FOLDER}/{name}"]
        assert entity["entity_id"] == entity_id
        assert entity["entity_role"] == role
        assert entity["frozen"] is True and entity["freeze_rationale"]
        assert entity["sha256"] == pins[name]["sha256"], name
        assert entity["size_bytes"] == pins[name]["size_bytes"], name


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_only_the_state_record_is_an_output_and_the_configuration_an_input(
    round2: dict, name: str
) -> None:
    entity_id, _, relation = EXPECTED[name]
    entity, run = _entity(round2, entity_id), _run(round2)
    frozen_outputs = run["nondeterminism"]["frozen_outputs"]
    if relation == "generated":
        assert entity["generated_by"] == RUN
        assert entity_id in run["generated"] and entity_id in frozen_outputs
    else:
        assert "generated_by" not in entity
        assert entity_id not in run["generated"] and entity_id not in frozen_outputs
    assert (entity_id in run["used"]) == (relation == "used")


def test_the_records_of_the_two_inputs_say_how_they_relate_to_the_run(round2: dict) -> None:
    config = _entity(round2, "ent:r2_art_590_config")["description"]
    assert "state record" in config and "same fingerprint" in config
    run = " ".join(_run(round2)["description"].split())
    assert (
        "the canonical JSON of the configuration gives the fingerprint the run's state record "
        "holds for the configuration it loaded"
    ) in run
    excluded = _entity(round2, "ent:r2_art_590_excluded_wells")["description"]
    assert "MPOB_001" in excluded and "does not fingerprint this file" in excluded


def test_the_files_written_after_the_run_say_when(round2: dict) -> None:
    package = _entity(round2, "ent:r2_art_590_package_list")["description"]
    assert "2026-11-28" in package and "after the run" in package
    decision = _entity(round2, "ent:r2_art_590_decision_record")["description"]
    assert "2026-11-30" in decision and "after the run" in decision


def test_the_release_keeps_the_five_records(round2: dict) -> None:
    # in the public tree the shipped builder is already stripped: the build is the view (#1805)
    view = round2 if declared_manifest() is not None else release.release_view(round2)[0]
    kept = {e["entity_id"] for e in view["entities"]}
    assert {entity_id for entity_id, _, _ in EXPECTED.values()} <= kept


def test_the_frozen_baseline_pins_the_five_files() -> None:
    baseline = json.loads((REPO / "frozen_baseline.json").read_text(encoding="utf-8"))["entities"]
    pins = _pins()
    for name, (entity_id, _, _) in EXPECTED.items():
        assert baseline[entity_id]["path"] == f"{FOLDER}/{name}"
        assert baseline[entity_id]["sha256"] == pins[name]["sha256"]
        assert baseline[entity_id]["round"] == "round2"
