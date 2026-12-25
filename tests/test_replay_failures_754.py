"""The three provenance replays that had failed continuously, and what each turned out to be (#754).

Carried as "3 pre-existing replay failures" across five PRs. Diagnosed, they were three
different things, and only one of them was a replay that should pass:

* act:r2_sobol_named_response -- a self-defeating ReplaySpec: the command wrote to a
  mktemp dir, so the recorded path was never produced and the #403 vacuous-pass guard
  fired every time. Underneath, the bootstrap confidence columns were unseeded by the
  library and never reproducible; the indices were reproducible to the digit.
* act:r2_kinetic_fits -- a reviewed change (#691/#695) added a column to the producer
  and the artifact of record was never re-recorded; every shared value was unchanged.
* act:r1_v14_recommendation -- its inputs were deliberately regenerated (#638) after
  the replay was verified, the February inputs no longer exist, and re-running gives a
  DIFFERENT result. That is not a replay to fix; it is the schema's INPUT_SUPERSEDED
  case, and the record now says so instead of a ReplaySpec that can never pass.

The last section pins the mechanism that let the v14 case happen: a frozen=True entity
that is not in frozen_baseline.json is not actually frozen.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402


@pytest.fixture(scope="module")
def manifests() -> dict:
    r0 = builder.build_round0()
    r1 = builder.build_round1(r0)
    r2 = builder.build_round2(r1)
    return {"round0": r0, "round1": r1, "round2": r2}


def _by_id(items, key):
    return {i[key]: i for i in items}


class TestSobolCanaryReplayTargetsTheRecordedArtifact:
    def test_the_command_writes_where_the_expected_output_lives(self, manifests):
        acts = _by_id(manifests["round2"]["activities"], "activity_id")
        ents = _by_id(manifests["round2"]["entities"], "entity_id")
        replay = acts["act:r2_sobol_named_response"]["replay"]
        assert "mktemp" not in replay["command"], "a mktemp out-dir can never produce the recorded path"
        assert "--force" in replay["command"], "the script refuses an existing cell without it"
        (expected,) = replay["expected_outputs"]
        out_dir = str(Path(ents[expected]["path"]).parent)
        assert f"--out-dir {out_dir}" in replay["command"]

    def test_the_compared_artifact_is_the_indices_not_the_bootstrap_cis(self, manifests):
        acts = _by_id(manifests["round2"]["activities"], "activity_id")
        ents = _by_id(manifests["round2"]["entities"], "entity_id")
        (expected,) = acts["act:r2_sobol_named_response"]["replay"]["expected_outputs"]
        assert expected == "ent:r2_sobol_named_canary_indices"
        assert ents[expected]["path"].endswith("/sobol_indices.csv")
        assert ents[expected]["generated_by"] == "act:r2_sobol_named_response"

    def test_the_indices_file_carries_no_confidence_columns(self):
        path = REPO_ROOT / "outputs/sobol_named_response/CANARY_r2_max740_rerun/sobol_indices.csv"
        if not path.exists():
            pytest.skip("local-only artifact absent on this checkout")
        header = path.read_text().splitlines()[0].split(",")
        assert header == ["ingredient", "S1", "ST"]


class TestKineticFitsWasReRecordedNotReBaselined:
    def test_the_record_says_what_changed_and_that_no_value_moved(self, manifests):
        ents = _by_id(manifests["round2"]["entities"], "entity_id")
        desc = ents["ent:r2_kinetic_fits"]["description"]
        assert "max_slope_od_per_h" in desc
        assert "no value moved" in desc

    def test_the_artifact_of_record_has_the_691_column(self):
        path = REPO_ROOT / "outputs/round2_kinetic_fits/per_well_gompertz_740nm.tsv"
        if not path.exists():
            pytest.skip("local-only artifact absent on this checkout")
        header = path.read_text().splitlines()[0].split("\t")
        assert "max_slope_od_per_h" in header
        assert len(header) == 18


class TestV14IsRecordedAsInputSupersededNotAsAReplay:
    def test_it_is_a_boundary_activity_with_the_schema_kind_for_this_case(self, manifests):
        acts = _by_id(manifests["round1"]["activities"], "activity_id")
        a = acts["act:r1_v14_recommendation"]
        assert a["determinism"] == "NONDETERMINISTIC_COMPUTATIONAL"
        assert "replay" not in a or not a.get("replay"), "a ReplaySpec that can never pass is a lie"
        nd = a["nondeterminism"]
        assert nd["kind"] == "INPUT_SUPERSEDED"
        assert set(nd["frozen_outputs"]) == {
            "ent:r1_v14_recommendations", "ent:r1_v14_table", "ent:r1_v14_provenance",
        }
        assert "2026-08-27" in nd["description"] and "#638" in nd["description"]

    def test_its_outputs_are_frozen_entities(self, manifests):
        ents = _by_id(manifests["round1"]["entities"], "entity_id")
        for eid in ("ent:r1_v14_recommendations", "ent:r1_v14_table", "ent:r1_v14_provenance"):
            assert ents[eid].get("frozen") is True, eid

    def test_the_regenerated_inputs_rationales_describe_the_files_as_they_are(self, manifests):
        """The old rationale said 'measurement column reads OD600, every S1/ST exactly 0.0'
        about a file that now reads Nd_uM with a seventh, response row at ST~1.0."""
        ents = _by_id(manifests["round1"]["entities"], "entity_id")
        sob = ents["ent:r1_nd_sobol"]["freeze_rationale"]
        assert "max_Nd_uM_absolute" in sob and "#643" in sob and "2026-08-27" in sob
        bo = ents["ent:r1_nd_bo_suggestions"]["freeze_rationale"]
        assert "max_Nd_uM_absolute" in bo and "2026-08-27" in bo

    def test_the_refused_regeneration_is_on_the_record(self, manifests):
        """#762: regenerating with the #643-clean producer computed exact zeros and the
        #176 guard refused to write them, so the leaked 2026-08-27 files cannot be
        replaced. That outcome is a fact about the data and belongs on the artifact."""
        ents = _by_id(manifests["round1"]["entities"], "entity_id")
        acts = _by_id(manifests["round1"]["activities"], "activity_id")
        sob = ents["ent:r1_nd_sobol"]["freeze_rationale"]
        assert "2026-09-10" in sob and "#762" in sob and "EXACTLY 0.0" in sob
        assert "assert_sensitivity_is_not_degenerate" in sob
        strategy = acts["act:r1_nd_optimization"]["nondeterminism"]["verification_strategy"]
        assert "DegenerateSensitivityError" in strategy and "2026-09-10" in strategy


class TestFrozenMeansInTheBaseline:
    """#761: frozen=True in the manifest is only enforced for entities the baseline knows.
    12 of 54 were not in it, including the input whose silent overwrite is why v14 could
    not replay. A frozen entity with a path must be in frozen_baseline.json."""

    def test_every_frozen_entity_with_a_path_is_in_the_baseline(self, manifests):
        baseline = json.loads((REPO_ROOT / "frozen_baseline.json").read_text())["entities"]
        missing = []
        for rnd, m in manifests.items():
            for e in m["entities"]:
                if e.get("frozen") and e.get("path") and e["entity_id"] not in baseline:
                    missing.append((rnd, e["entity_id"], e["path"]))
        assert not missing, (
            "frozen=True entities absent from frozen_baseline.json (so not actually frozen):\n"
            + "\n".join(f"  {r} {i} -> {p}" for r, i, p in missing)
        )

    def test_the_baseline_count_matches_what_it_holds(self):
        d = json.loads((REPO_ROOT / "frozen_baseline.json").read_text())
        assert d["n_frozen"] == len(d["entities"])

    def test_the_baseline_gate_still_passes_on_a_checkout_that_holds_the_artifacts(self):
        """Adding entries must not have created drift: each added sha is the file's."""
        r = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts/verify_frozen_baseline.py")],
            cwd=REPO_ROOT, capture_output=True, text=True,
        )
        # Per-entity lines only: the summary ("51 match · 1 DRIFTED …") contains the word too.
        lines = [ln for ln in r.stdout.splitlines() if ln.strip().startswith("DRIFT")]
        # ent:r2_v16_revised_recommendation is a known, separately-tracked local drift.
        unexpected = [ln for ln in lines if "v16_revised_recommendation" not in ln]
        assert not unexpected, "\n".join(unexpected)
