"""The Det-MD / MediaDive ablation must be registered in the round-2 manifest.

The manifest<->manuscript correspondence audit (#552) found the "recovers four of the
six factors" ablation present in the manuscript (Summary + Results + SI Note S6) and on
disk (outputs/ablation_det_md/, script scripts/ablation/det_md_baseline.py) but ABSENT
from the provenance record. It is deterministic and git-clean, so it must appear as a
DETERMINISTIC activity carrying a runnable ReplaySpec, with entities pointing at its
outputs and a SUPPORTED claim recording the four-of-six result.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402
from tests.release_tree import round2_view_dropped  # noqa: E402


@pytest.fixture(scope="module")
def round2() -> dict:
    return builder.build_round2(builder.build_round1(builder.build_round0()))


def _by_id(items, key):
    return {i[key]: i for i in items}


def test_det_md_ablation_is_a_deterministic_activity_with_a_replay(round2):
    acts = _by_id(round2["activities"], "activity_id")
    assert "act:r2_det_md_ablation" in acts, "the Det-MD ablation is not registered as an activity"
    a = acts["act:r2_det_md_ablation"]
    assert a["determinism"] == "DETERMINISTIC"
    assert a["dbtl_phase"] == "LEARN"
    assert a.get("replay"), "a DETERMINISTIC activity must carry a runnable ReplaySpec"
    assert "det_md_baseline.py" in a["replay"]["command"]


def test_det_md_entities_point_at_the_on_disk_outputs(round2):
    ents = _by_id(round2["entities"], "entity_id")
    assert "ent:r2_det_md_results" in ents
    assert ents["ent:r2_det_md_results"]["path"] == "outputs/ablation_det_md/RESULTS.json"
    assert ents["ent:r2_det_md_results"]["generated_by"] == "act:r2_det_md_ablation"
    # the pure-data factor outputs are the bytewise-stable replay targets
    assert "ent:r2_det_md_factor_a" in ents
    assert "ent:r2_det_md_factor_b" in ents


def test_det_md_claim_records_four_of_six_and_jaccard(round2):
    claims = _by_id(round2["claims"], "claim_id")
    assert "claim:r2_det_md_recovers_four" in claims
    c = claims["claim:r2_det_md_recovers_four"]
    assert c["status"] == "SUPPORTED"
    assert c["asserted_by"] == "act:r2_det_md_ablation"
    assert "four of the" in c["claim_text"].lower()
    # the factor-set Jaccard 0.50 must be carried as evidence, not just prose
    jaccards = [e.get("statistic_value") for e in c["evidence"] if e.get("statistic_name") == "factor_jaccard"]
    assert 0.5 in jaccards


def test_det_md_b_is_recorded_by_chemical_identity_alongside_the_archived_run(round2):
    """#718: the archived Det-MD-B "3 shared / Jaccard 0.333" came from NH4Cl being folded
    into (NH4)2SO4 by an ordering accident in factor_canonical(). The corrected run is
    registered ALONGSIDE the archived one (hard constraint: never replace a reported
    artifact), and the claim carries both readings with the bucket reading named as such.
    """
    acts = _by_id(round2["activities"], "activity_id")
    ents = _by_id(round2["entities"], "entity_id")
    claims = _by_id(round2["claims"], "claim_id")

    a = acts["act:r2_det_md_ablation_chemical_identity"]
    assert a["determinism"] == "DETERMINISTIC"
    assert "ablation_det_md_chemical_identity" in a["replay"]["command"]
    assert a["replay"]["expected_outputs"] == ["ent:r2_det_md_chemical_identity_metrics"]
    assert ents["ent:r2_det_md_chemical_identity_metrics"]["path"] == (
        "outputs/ablation_det_md_chemical_identity/METRICS.json"
    )
    # the archived record is left where it was, pointing at the archived directory
    assert ents["ent:r2_det_md_results"]["path"] == "outputs/ablation_det_md/RESULTS.json"

    c = claims["claim:r2_det_md_recovers_four"]
    by_name = {}
    for e in c["evidence"]:
        by_name.setdefault(e.get("statistic_name"), []).append(e)
    identity = [e for e in by_name["factor_jaccard"] if e["statistic_value"] == 0.2]
    assert len(identity) == 1 and identity[0]["entity_ref"] == "ent:r2_det_md_chemical_identity_metrics"
    bucket = by_name["functional_bucket_jaccard"]
    assert len(bucket) == 1 and bucket[0]["statistic_value"] == 0.3333
    assert "ammonium_source" in bucket[0]["description"]
    # the accidental 0.333 must not survive unlabelled as a chemical-identity Jaccard
    assert all(e["statistic_value"] != 0.3333 for e in by_name["factor_jaccard"])
    assert "0.20" in c["claim_text"]


# The other three audit-identified gaps (#552), same registration pattern.


def test_held_out_ml_benchmark_is_registered(round2):
    acts = _by_id(round2["activities"], "activity_id")
    claims = _by_id(round2["claims"], "claim_id")
    ents = _by_id(round2["entities"], "entity_id")
    # #717: REPLAY_NOTE.md beside the artifact has always said tolerance-reproducible
    # (GradientBoosting drifts in the 3rd decimal across scikit-learn versions); the
    # record said SEEDED_STOCHASTIC + BYTEWISE and failed every replay.
    archived = acts["act:r2_held_out_benchmark"]
    assert archived["determinism"] == "TOLERANCE_REPRODUCIBLE"
    assert archived["replay"]["comparison_method"] == "NUMERIC_TOLERANCE"
    assert archived["replay"]["absolute_tolerance"] == 0.003
    # the archived command pins the archived channel and the archived (leaky) naive row
    assert "--target AUC_740_mean" in archived["replay"]["command"]
    assert "--naive global" in archived["replay"]["command"]
    assert "--output-dir outputs/table_s2_benchmark" in archived["replay"]["command"]
    assert ents["ent:r2_benchmark_results"]["path"] == "outputs/table_s2_benchmark/benchmark_results.tsv"
    c = claims["claim:r2_factors_carry_learnable_signal"]
    assert c["status"] == "SUPPORTED"
    r2s = [e["statistic_value"] for e in c["evidence"] if e.get("statistic_name") == "loo_r2_gradient_boosting"]
    assert r2s == [0.5839]


def test_held_out_benchmark_590_is_registered_alongside_the_archived_740_run(round2):
    """#717: the released script targeted AUC_740 while the manuscript-side copy had moved
    to AUC_590 (the primary channel) with a hardcoded laptop path, and the naive baseline
    leaked the held-out condition. The corrected run is registered ALONGSIDE the archived
    one; the claim carries both channels and the held-out naive floor."""
    acts = _by_id(round2["activities"], "activity_id")
    ents = _by_id(round2["entities"], "entity_id")
    claims = _by_id(round2["claims"], "claim_id")

    a = acts["act:r2_held_out_benchmark_590"]
    assert a["determinism"] == "TOLERANCE_REPRODUCIBLE"
    assert "--target AUC_590_mean" in a["replay"]["command"]
    assert "--naive fold" in a["replay"]["command"]
    assert "--output-dir outputs/table_s2_benchmark_590" in a["replay"]["command"]
    assert a["replay"]["expected_outputs"] == ["ent:r2_benchmark_results_590"]
    assert ents["ent:r2_benchmark_results_590"]["path"] == "outputs/table_s2_benchmark_590/benchmark_results.tsv"
    assert ents["ent:r2_benchmark_run_metadata_590"]["path"] == "outputs/table_s2_benchmark_590/RUN_METADATA.json"

    c = claims["claim:r2_factors_carry_learnable_signal"]
    stats = {e["statistic_name"]: e for e in c["evidence"]}
    assert stats["loo_r2_gaussian_process_590"]["statistic_value"] == 0.6075
    assert stats["loo_r2_gaussian_process_590"]["entity_ref"] == "ent:r2_benchmark_results_590"
    assert stats["loo_r2_naive_fold_mean"]["statistic_value"] == -0.0292
    assert "590" in c["claim_text"] and "-0.03" in c["claim_text"]
    assert "act:r2_held_out_benchmark_590" in c["derived_from_activities"]


def test_48well_reproduction_is_registered(round2):
    acts = _by_id(round2["activities"], "activity_id")
    claims = _by_id(round2["claims"], "claim_id")
    ents = _by_id(round2["entities"], "entity_id")
    a = acts["act:r2_48well_reproduction"]
    assert a["determinism"] == "DETERMINISTIC"
    assert a["dbtl_phase"] == "TEST"
    assert ents["ent:r2_48well_validation"]["path"] == "outputs/round2_48well_validation/validation_vs_control.csv"
    c = claims["claim:r2_phase_decomposition"]
    assert c["status"] == "SUPPORTED"
    stats = {e.get("statistic_name"): e.get("statistic_value") for e in c["evidence"]}
    assert stats["mp_plus_over_published_mp_pct"] == 76.7
    assert stats["mpob008_over_mp_plus_pct"] == 23.2


def test_named_response_sobol_is_registered(round2):
    acts = _by_id(round2["activities"], "activity_id")
    claims = _by_id(round2["claims"], "claim_id")
    ents = _by_id(round2["entities"], "entity_id")
    a = acts["act:r2_sobol_named_response"]
    assert a["determinism"] == "SEEDED_STOCHASTIC"
    assert "recompute_sobol_named_response.py" in a["replay"]["command"]
    assert a["replay"]["comparison_method"] == "NUMERIC_TOLERANCE"
    assert "ent:r2_sobol_named_canary" in ents
    c = claims["claim:r2_sobol_response_dependent"]
    assert c["status"] == "SUPPORTED"
    assert "response-dependent" in c["claim_text"].lower()


def test_audit_analysis_input_lineage_avoids_the_conftest_built_duckdb(round2):
    """#565: tests/conftest.py BUILDS data/processed/microgrow.duckdb during the session, so
    registering it as a checksummed entity flips its availability NOT_RETAINED->IN_REPO
    between the nightly's setup build and the staleness preflight — a non-deterministic
    manifest. It must NOT be an entity; the DuckDB input is recorded in the det-md replay
    obstacles instead, and the benchmark reuses the existing ent:r2_condition_rollup rather
    than a duplicate.
    """
    ents = _by_id(round2["entities"], "entity_id")
    acts = _by_id(round2["activities"], "activity_id")
    assert "ent:r2_mediadive_db" not in ents, "the conftest-built DuckDB must not be a manifest entity"
    assert "ent:r2_condition_design_merged" not in ents, "must reuse the existing ent:r2_condition_rollup"
    obstacles = " ".join(acts["act:r2_det_md_ablation"]["replay"].get("known_obstacles", []))
    assert "DuckDB" in obstacles  # the input is still recorded, just not checksummed
    assert "ent:r2_condition_rollup" in acts["act:r2_held_out_benchmark"]["used"]
    # The script read the training-fit table of ART's earlier run, so the record lists that
    # one and not the cross-validated one (#1812). The release view drops both records and
    # prunes the listed one here (#1805).
    used = acts["act:r2_held_out_benchmark"]["used"]
    assert "ent:r2_art_cv_metrics" not in used
    assert ("ent:r2_art_train_metrics" in used) is ("ent:r2_art_train_metrics" not in round2_view_dropped())


def test_phase_decomposition_is_single_valued(round2):
    """#558: the +76.7% / +23.2% figures must agree wherever the manifests assert them.
    round2's structured evidence derives from the module constants; round0's prose (the
    DBTL0 attribution) must quote the same two numbers, so a change to one forces the other.
    """
    import yaml

    import build_provenance_manifest as b

    claims = _by_id(round2["claims"], "claim_id")
    ev = {e["statistic_name"]: e["statistic_value"] for e in claims["claim:r2_phase_decomposition"]["evidence"]}
    assert ev["mp_plus_over_published_mp_pct"] == b.PHASE_MP_PLUS_OVER_PUBLISHED_PCT == 76.7
    assert ev["mpob008_over_mp_plus_pct"] == b.PHASE_DESIGNS_OVER_MP_PLUS_PCT == 23.2
    r0 = yaml.safe_dump(b.build_round0())
    # Exact rendered form ("+76.7%"), not a bare number substring: a bare `str(6.7) in r0`
    # would false-pass on ANY "...6.7..." text nearby (e.g. it IS a substring of "76.7"),
    # defeating the guard. This matches the literal f-string the builder renders.
    assert f"+{b.PHASE_MP_PLUS_OVER_PUBLISHED_PCT}%" in r0
    assert f"+{b.PHASE_DESIGNS_OVER_MP_PLUS_PCT}%" in r0


_R2_48WELL_CSV = (
    REPO_ROOT / "outputs" / "round2_48well_validation" / "validation_vs_control.csv"
)
_NEEDS_48WELL_CSV = pytest.mark.skipif(
    not _R2_48WELL_CSV.exists(),
    reason="round-2 48-well validation output is local-only (gitignored outputs/)",
)


@_NEEDS_48WELL_CSV
def test_phase_decomposition_constants_match_the_source_csv():
    """The +76.7% / +23.2% constants are hardcoded (#558's single-sourcing fixed
    cross-manifest drift, not source drift). If outputs/round2_48well_validation/
    validation_vs_control.csv is ever regenerated with different values, this must fail
    rather than silently keep asserting the old numbers.
    """
    import csv

    import build_provenance_manifest as b

    with open(_R2_48WELL_CSV, newline="") as f:
        rows = list(csv.DictReader(f))
    mp = next(r for r in rows if r["condition"] == "MP" and r["metric"] == "od_peak_robust")
    mpob008 = next(
        r for r in rows if r["condition"] == "MPOB_008" and r["metric"] == "od_peak_robust"
    )
    # MP's percent_change is relative to ctrl_media (MP_plus); invert to get ctrl_media
    # relative to MP, which is what "+76.7% over published MP" reports.
    mp_pct = float(mp["percent_change"])
    derived_mp_plus_over_published = (1.0 / (1.0 + mp_pct / 100.0) - 1.0) * 100.0
    derived_designs_over_mp_plus = float(mpob008["percent_change"])

    assert round(derived_mp_plus_over_published, 1) == b.PHASE_MP_PLUS_OVER_PUBLISHED_PCT
    assert round(derived_designs_over_mp_plus, 1) == b.PHASE_DESIGNS_OVER_MP_PLUS_PCT


def test_det_md_git_commit_prefers_the_live_results_json(tmp_path, monkeypatch):
    """Code-review finding: a bare string-literal git_commit would silently go stale if
    the ablation were re-run at a new commit. It must be read LIVE from RESULTS.json
    when present, falling back to the pinned constant only when the artifact is absent.
    """
    import json

    from microgrowagents.provenance.builder import runtime as b

    # Absent -> pinned fallback.
    monkeypatch.setattr(b, "REPO_ROOT", tmp_path)
    commit, source = b._det_md_git_commit()
    assert commit == b._DET_MD_FALLBACK_COMMIT
    assert "fallback" in source

    # Present with a DIFFERENT commit -> the live value wins, proving drift is caught
    # rather than silently overridden by the pinned literal.
    out = tmp_path / "outputs" / "ablation_det_md"
    out.mkdir(parents=True)
    (out / "RESULTS.json").write_text(json.dumps({"git_commit": "deadbeef" * 5}))
    commit, source = b._det_md_git_commit()
    assert commit == "deadbeef" * 5
    assert source == "RESULTS.json"


def test_det_md_activity_uses_the_live_commit_when_available(round2):
    """The registered activity/claim prose must reflect _det_md_git_commit()'s current
    resolution, not a stale independent literal."""
    import build_provenance_manifest as b

    acts = _by_id(round2["activities"], "activity_id")
    claims = _by_id(round2["claims"], "claim_id")
    commit, _source = b._det_md_git_commit()
    short = commit[:7]

    params = {p["name"]: p["value"] for p in acts["act:r2_det_md_ablation"]["parameters"]}
    assert params["git_commit"] == commit
    assert short in claims["claim:r2_det_md_recovers_four"]["confidence_basis"]
