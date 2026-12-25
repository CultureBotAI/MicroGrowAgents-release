"""#1787: the Round-2 builder records the delivered 590 nm ART run.

Owner decision of 2026-11-24: the 590 nm run replaces the 740 nm run as ART's reported
result. The builder holds the 590 nm record, and one sentence of one claim cites it. The
740 nm run's records stay in the development record and are dropped from the release
(#1805). Every figure the 590 nm record states is checked here against the tracked results
it comes from.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from microgrowagents.provenance import builder
from scripts import summarize_art_590_prediction_errors as art590
from tests.release_tree import declared_manifest, round2_view_dropped

REPO_ROOT = Path(__file__).resolve().parents[1]
FOLDER = REPO_ROOT / "provenance/art_590_prediction_errors"
RUN = "act:r2_art_590_run"
FILES = {"ent:r2_art_590_training_table": "art_training_590.csv",
         "ent:r2_art_590_cv_metrics": "art_cv_590.csv"}
CLAIM = "claim:r2_factors_carry_learnable_signal"
#: #1847: the run's own state record is tracked under provenance/art_590_run/ and ships, so it
#: is recorded as an output beside the two tables.
STATE_RECORD = "ent:r2_art_590_state_record"
OUTPUTS = sorted([*FILES, STATE_RECORD])
#: #1847: the five run files under provenance/art_590_run/, each with a record.
RUN_FILES = ("ent:r2_art_590_config", STATE_RECORD, "ent:r2_art_590_excluded_wells",
             "ent:r2_art_590_package_list", "ent:r2_art_590_decision_record")


@pytest.fixture(scope="module")
def round2() -> dict:
    return dict(builder.build_all())["round2_manifest.yaml"]


def _one(records: list[dict], key: str, value: str) -> dict:
    found = [record for record in records if record.get(key) == value]
    assert len(found) == 1, (value, len(found))
    return found[0]


def test_the_run_generates_only_tracked_files(round2: dict) -> None:
    run = _one(round2["activities"], "activity_id", RUN)
    assert sorted(run["generated"]) == OUTPUTS
    pins = json.loads((FOLDER / "sources.json").read_text())["inputs"]
    for entity_id, name in FILES.items():
        entity = _one(round2["entities"], "entity_id", entity_id)
        assert entity["path"] == f"provenance/art_590_prediction_errors/inputs/{name}"
        assert entity["generated_by"] == RUN and entity["frozen"] is True
        assert entity["sha256"] == pins[name]["sha256"]
        assert entity["size_bytes"] == pins[name]["size_bytes"]


def test_no_record_is_made_for_a_file_that_does_not_ship(round2: dict) -> None:
    """The delivered archive also holds recommendations and model files (#1670)."""
    made = [e for e in round2["entities"] if e.get("generated_by") == RUN]
    assert sorted(e["entity_id"] for e in made) == OUTPUTS
    assert {e["entity_role"] for e in made} == {"PROCESSED_DATA", "MODEL_METRIC", "LOG"}
    # each recorded output is a file its folder's own inventory lists as kept here, so it ships
    inputs = json.loads((FOLDER / "sources.json").read_text())["inputs"]
    run_files = json.loads(
        (REPO_ROOT / "provenance/art_590_run/sources.json").read_text())["files"]
    shipped = {f"provenance/art_590_prediction_errors/inputs/{name}" for name in inputs}
    shipped |= {f"provenance/art_590_run/{name}" for name in run_files}
    assert all(e["path"] in shipped and (REPO_ROOT / e["path"]).is_file() for e in made)


def test_the_inputs_are_the_ones_a_check_here_establishes(round2: dict) -> None:
    run = _one(round2["activities"], "activity_id", RUN)
    assert run["used"] == [*(f"ent:r2_biolog_raw_{i}" for i in (1, 2, 3, 4)),
                           "ent:r2_well_assignment", "ent:r2_art_590_config"]
    known = {e["entity_id"] for e in round2["entities"]}
    assert set(run["used"]) <= known
    # what is established is that the delivered table equals a recalculation from the raw reads
    # and the well assignment (the delivery check), and (#1847) that the configuration gives
    # the fingerprint the run's own state record holds (the decision-record check)
    description = " ".join(run["description"].split())
    assert "an equivalence, not an observation of what the run read" in description
    assert "the configuration gives the fingerprint the run's state record holds" in description


def test_the_run_is_attributed_to_the_person_who_ran_it(round2: dict) -> None:
    """#1832 (owner's sign-off of 2026-11-29): the named operator, no longer a placeholder."""
    run = _one(round2["activities"], "activity_id", RUN)
    assert run["was_associated_with"] == ["agent:art", "agent:expert_naseem"]
    assert {a["agent_id"] for a in round2["agents"]} >= set(run["was_associated_with"])
    assert run["activity_type"] == "MODELING"


def test_the_stated_score_is_the_recalculated_ensemble_score(round2: dict) -> None:
    run = _one(round2["activities"], "activity_id", RUN)
    assert len(run["model_fit"]) == 1
    fit = run["model_fit"][0]
    assert (fit["metric_name"], fit["target_variable"], fit["is_optimistic"]) == (
        "R2", "AUC_590", False)
    assert fit["evaluation_scheme"] == "10-fold CV"
    # 2026-11-28 (#1787): the person who ran ART answered that model selection was nested.
    # The note gives that as their statement, says what this repository cannot check, and
    # points to the gap record that holds the answers.
    assert "not known here" not in fit["note"]
    assert "states that it did" in fit["note"] and "not checked here" in fit["note"]
    assert "gap:r2_art_590_run_not_held" in fit["note"]
    dataset, _ = art590.load(FOLDER)
    summary = art590.summarize(dataset, iterations=20, seed=0)
    row = next(r for r in summary["metrics"] if r["model"] == art590.ENSEMBLE)
    assert fit["value"] == pytest.approx(row["r2"], abs=5e-4)
    assert len(dataset.y) == 288 and "288 wells" in fit["note"]
    metrics = _one(round2["entities"], "entity_id", "ent:r2_art_590_cv_metrics")
    assert "0.616" in metrics["description"] and "288 wells" in metrics["description"]
    # owner, 2026-11-24: wherever the score is given, the run date and the excluded design
    assert "November 2026" in metrics["description"] and "MPOB_001" in metrics["description"]
    table = _one(round2["entities"], "entity_id", "ent:r2_art_590_training_table")
    assert table["measurement_modality"] == "mod:r2_od_590"


def test_the_record_says_when_the_run_was_made_and_what_it_left_out(round2: dict) -> None:
    run = _one(round2["activities"], "activity_id", RUN)
    # #1849: the dates as the tracked decision record and state record give them (UTC)
    assert ("Its settings were decided on 2026-11-22 and it ran from 06:57 to 10:43 UTC on "
            "2026-11-23, as its decision record and its state record give") in run["description"]
    assert "MPOB_001" in run["description"] and "288 wells of 69 designs" in run["description"]
    # 2026-11-30 (#1787): the run's configuration, state record and decision record are
    # tracked, so the parameters cite them; that the run used them is still its own statement
    description = " ".join(run["description"].split())
    assert ("Nothing here checks that the run used the partition count and the seed its "
            "configuration gives, or the dates its state record gives") in description
    assert "since 2026-11-30" in description and "provenance/art_590_run/" in description
    assert "those files are not in this repository" not in description
    # #1849: only the coefficient of variation is checked, not the curves behind the exclusion
    assert "The reason for the exclusion is checked" not in description
    assert "the shape of their growth curves is not checked" in description
    assert "agent:expert_naseem" in run["description"] and "#1832" in run["description"]
    assert "placeholder" not in run["description"]
    (gap,) = [g for g in round2["gaps"] if g["gap_id"] == "gap:missing_operator_attribution"]
    assert gap["status"] == "CLOSED"
    sources = {p["name"]: p["source"] for p in run["parameters"]}
    config_path = "provenance/art_590_run/config_used.json"
    assert sources == {**dict.fromkeys(("response", "num_sklearn_models", "num_tpot_models",
                                        "cross_val_partitions", "seed"), config_path),
                       "excluded_design": "provenance/art_590_run/DECISION_RECORD.md"}
    assert all((REPO_ROOT / source).is_file() for source in sources.values())
    parameters = {p["name"]: p["value"] for p in run["parameters"]}
    assert parameters == {"response": "AUC_590", "num_sklearn_models": "7",
                          "num_tpot_models": "8", "cross_val_partitions": "10", "seed": "10",
                          "excluded_design": art590.EXCLUDED}
    config = json.loads((REPO_ROOT / config_path).read_text())
    assert parameters["response"] == config["response"]
    for name in ("num_sklearn_models", "num_tpot_models", "cross_val_partitions", "seed"):
        assert parameters[name] == str(config["model"][name]), name
    assert art590.EXCLUDED in (REPO_ROOT / sources["excluded_design"]).read_text()
    dataset, _ = art590.load(FOLDER)
    assert len(dataset.predictions) == 7 + 8 + 1, "seven and eight models, and the ensemble"


def test_the_run_is_a_boundary_step_with_its_own_reason(round2: dict) -> None:
    run = _one(round2["activities"], "activity_id", RUN)
    assert run["determinism"] == "NONDETERMINISTIC_COMPUTATIONAL"
    record = run["nondeterminism"]
    assert record["kind"] == "EXTERNAL_EXECUTION"
    assert sorted(record["frozen_outputs"]) == OUTPUTS
    assert "seed 10" in record["description"] and "not tested" in record["description"]
    assert "will not reproduce the result to the last digit" in record["description"]
    nondeterminism = " ".join(record["description"].split())
    assert ("its model files, its software image, its decision log and its intermediate files "
            "are not held here") in nondeterminism.lower()
    # #1849: the package list is the operator's identification of the image, not the run's record
    assert ("its configuration, its state record and a package list written afterwards from "
            "the art image that the person who ran it identifies as the run's are tracked under "
            "provenance/art_590_run/") in nondeterminism.lower()
    assert "The fit itself is not checked." in record["verification_strategy"]
    # nothing is carried over from the 740 nm record's account of an unseeded, resumed run
    text = json.dumps(run).lower()
    assert "unseeded" not in text and "crash" not in text and "resum" not in text
    schema = yaml.safe_load(
        (REPO_ROOT / "src/microgrowagents/schema/provenance_manifest.yaml").read_text())
    assert "EXTERNAL_EXECUTION" in schema["enums"]["NondeterminismKindEnum"]["permissible_values"]


def test_the_record_does_not_speak_of_recommendations_or_a_third_round(round2: dict) -> None:
    """ART's recommendations are not in the release (#1670, #1677)."""
    records = [_one(round2["activities"], "activity_id", RUN),
               *(_one(round2["entities"], "entity_id", e) for e in (*FILES, *RUN_FILES))]
    text = json.dumps(records).lower().replace("automated recommendation tool", "art")
    for word in ("recommend", "dbtl3", "round 3", "round-3", "exploit", "explor"):
        assert word not in text, word


def test_the_release_drops_the_earlier_art_run(round2: dict) -> None:
    """The development record keeps the earlier ART run (owner decision of 2026-11-25, #1805);
    the release view drops the run and its metrics record. So the public copy of the builder,
    which is stripped of them, builds neither (#1809). What the development record holds of
    the run is pinned in a module the public tree leaves out.
    """
    dropped = round2_view_dropped()
    activities = {a["activity_id"] for a in round2["activities"]}
    entities = {e["entity_id"] for e in round2["entities"]}
    if declared_manifest() is not None:
        assert {"act:r2_art_run", "ent:r2_art_cv_metrics"} <= dropped
        assert "act:r2_art_run" not in activities and "ent:r2_art_cv_metrics" not in entities
        return
    assert not dropped
    assert "act:r2_art_run" in activities and "ent:r2_art_cv_metrics" in entities


def test_the_claim_cites_the_590_run_and_names_no_best_model(round2: dict) -> None:
    claim = _one(round2["claims"], "claim_id", CLAIM)
    basis = claim["confidence_basis"]
    assert "best fit" not in basis
    assert "claim:r2_art_narrowing" not in basis, "a claim the release view drops"
    assert RUN in basis and "MPOB_001" in basis and "November 2026" in basis
    assert "no model is claimed to predict better than another" in basis
    art_part = basis[: basis.index("Data-driven surrogates")]
    assert not re.search(r"outperform|best|beats|better than (?!another)|superior|wins|"
                         r"excludes zero|includes zero|significan", art_part, re.I), art_part
    assert "recorded outside this manifest" in basis
    # status, confidence, evidence and lineage are unchanged
    assert (claim["status"], claim["confidence"]) == ("SUPPORTED", "HIGH")
    assert claim["derived_from_activities"] == ["act:r2_held_out_benchmark",
                                                "act:r2_held_out_benchmark_590"]
    assert len(claim["evidence"]) == 4


def test_the_claims_art_sentences_are_exactly_these(round2: dict) -> None:
    """Built from the recorded numbers and compared whole, so that no clause can be added
    (a ranking, a threshold result) without failing here (#1809)."""
    basis = _one(round2["claims"], "claim_id", CLAIM)["confidence_basis"]
    recorded = json.loads((FOLDER / "results/summary.json").read_text())
    wells = next(r for r in recorded["metrics"] if r["model"] == art590.ENSEMBLE)
    block = recorded["condition_level"]
    rows = {row["model"]: row["r2"] for row in block["metrics"]}
    others = [value for model, value in rows.items() if model != art590.ART_LABEL]
    expected = (
        f"ART, fitted separately at 590 nm in November 2026 without design {art590.EXCLUDED} "
        f"({RUN}), reaches a 10-fold cross-validated R2 of {wells['r2']:.3f} over "
        f"{recorded['coverage'][0]['n']} wells; on the {block['n']} condition means it shares "
        f"with this benchmark its R2 is {rows[art590.ART_LABEL]:.3f} beside "
        f"{min(others):.2f}-{max(others):.2f} for the three models, and the differences in "
        "error lie within or at the edge of their resampling uncertainty. That comparison and "
        "the paired differences are recorded outside this manifest, in "
        "provenance/art_590_prediction_errors/results. It agrees that the factors carry "
        "signal; no model is claimed to predict better than another. "
    )
    start, end = basis.index("ART, fitted separately"), basis.index("Data-driven surrogates")
    assert basis[start:end] == expected
    assert basis[:start] == ("All three estimators seeded (random_state=0) over a fixed "
                             "leave-one-condition-out split. ")
    # "within or at the edge": every percentile interval includes zero, and at least one
    # basic interval does not
    assert all(d["interval_includes_zero"] for d in block["differences"])
    assert not all(d["basic_interval_includes_zero"] for d in block["differences"])


GAP = "gap:r2_art_590_run_not_held"


def test_the_gap_records_the_answers_as_the_runners_statements(round2: dict) -> None:
    """#1787: the four questions of 2026-11-25 were answered on 2026-11-28.

    The owner had the answers recorded on 2026-11-29. They are the statements of the person
    who ran ART; the record says what was checked against the delivered files and what
    cannot be checked here, and the gap stays open for what is still not held.
    """
    gap = _one(round2["gaps"], "gap_id", GAP)
    assert gap["status"] == "OPEN" and gap["severity"] == "MAJOR"
    remediation = " ".join(gap["remediation"].split())
    assert "The answers came back by the same route on 2026-11-28" in remediation
    assert "As that person states them:" in remediation
    assert "are recorded here when they arrive" not in remediation
    for answer in ("(1) model selection was nested", "(2) wells were assigned to partitions by design",
                   "(3) the configuration file may be kept", "(4) the run used ART at commit"):
        assert answer in remediation, answer
    assert "scripts/adhoc/check_art590_operator_answers_20261129.py" in remediation
    assert (REPO_ROOT / "scripts/adhoc/check_art590_operator_answers_20261129.py").is_file()
    assert "Not checkable here:" in remediation and "Still open:" in remediation
    # 2026-11-30: the decision record and the terms arrived; the reply is recorded the same way
    assert "On 2026-11-30, by the same route," in remediation
    assert "the decision record has not arrived" not in remediation
    assert "provenance/deposit/operator_terms_2026-11-30.json" in remediation
    assert (REPO_ROOT / "provenance/deposit/operator_terms_2026-11-30.json").is_file()
    assert "scripts/adhoc/check_art590_decision_record_20261130.py" in remediation
    assert (REPO_ROOT / "scripts/adhoc/check_art590_decision_record_20261130.py").is_file()
    assert "(patent pending)" in remediation and "left out" in remediation
    assert "3.50 on plate SN1_3c" in remediation and "about 10 % low" in remediation
    # #1846: the second reply named the ART files; the names live in the terms record
    # #1853: the whole clause, with the archive excluded only "as it is"
    assert ("asked which, they named in a second reply that day (US Pacific) the local "
            "change, and the run's archive as it is, since it holds a copy of that change, "
            "and added that the saved model objects may also be left out") in remediation
    assert "without saying which folder or which files" not in remediation
    assert ".cpkl" not in remediation and "740" not in remediation
    description = " ".join(gap["description"].split())
    assert "found no statement on whether model selection was nested" not in description
    assert "the answers of the person who ran it" in description
    assert "provenance/art_590_run/" in description
    assert "no tracked file holds them" not in description
    # no identity of the delivered archive, and no name or address, enters the record
    text = json.dumps(gap)
    assert not re.findall(r"\b[0-9a-f]{40,}\b", text), "a full-length hash"
    assert not re.findall(r"[\w.+-]+@[\w-]+\.\w+", text), "an address"
    # the only repository named is ART's public one, where the run's commit was looked up;
    # the collaborator's repository, which holds the delivered archive, is not named
    named = {m.rstrip(".") for m in re.findall(r"github\.com/[\w.-]+(?:/[\w.-]+)?", text)}
    assert named <= {"github.com/JBEI/ART"}, named
