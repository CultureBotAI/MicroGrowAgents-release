"""Tests for the multi-metric media ranking — gap:metric_heterogeneity_across_layers.

Four layers of this analysis consume different aspects of the same kinetic data and
none of them says so. The Pareto and Monte-Carlo layers take a SINGLE READ at one
endpoint; the v16 recommendation layer ranks on FULL-KINETIC summaries; the ART model
trains on AUC_740 alone; the 48-well validation uses peak and endpoint of a 600 nm
trace. A medium that peaks early and then declines scores well on peak and AUC and
badly on a late single read — so a condition can rank differently at every layer with
no disagreement ever becoming visible.

MPOB_058 is that case in the flesh: 2nd by AUC_740, −36% against control on the 48-well
endpoint, +7.5% on the 48-well peak. Whether it looks like a winner depends entirely on
which summary you pick, and the manuscript does not currently say which it picked.

These tests defend the properties that make the resulting table trustworthy:

1. **Ranking is direction-aware.** Doubling time is better when SMALLER. A ranking
   helper that assumes bigger-is-better silently inverts one column, and inverting the
   metric that disagrees most is the worst possible place to be wrong.
2. **Concordance is measured, not asserted.** The claim "the layers disagree" has to be
   a number.
3. **The plate confound is handled.** Every condition sits on exactly one plate, so a
   pooled ranking confounds condition with plate. The within-plate contrast is the fix
   and it must be tested against its own plate's controls, not the global mean.
4. **Principledness is a rubric, not an opinion.** The criteria are explicit and scored
   from declared facts, so a reader can disagree with the weighting rather than with an
   unexplained verdict.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from pathlib import Path


from microgrowagents.analysis.metric_sensitivity import (
    CRITERION_WEIGHTS,
    PRIMARY_ENDPOINT,
    dunnett_vs_control,
    variance_homogeneity,
    concordance_by_universe,
    tier_robustness,
    MetricSpec,
    principledness,
    rank_concordance,
    rank_conditions,
    top_k_overlap,
    within_plate_contrast,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

# --------------------------------------------------------------------------
# Direction-aware ranking
# --------------------------------------------------------------------------


def test_higher_is_better_metric_ranks_largest_first():
    s = pd.Series({"A": 1.0, "B": 3.0, "C": 2.0})
    r = rank_conditions(s, higher_is_better=True)
    assert r["B"] == 1 and r["C"] == 2 and r["A"] == 3


def test_lower_is_better_metric_ranks_smallest_first():
    """Doubling time. Getting this backwards would invert a whole column."""
    s = pd.Series({"A": 1.0, "B": 3.0, "C": 2.0})
    r = rank_conditions(s, higher_is_better=False)
    assert r["A"] == 1 and r["C"] == 2 and r["B"] == 3


def test_ties_share_the_better_rank_and_do_not_shift_the_next():
    """Competition ranking: 1,1,3 — not 1,2,3, which would fabricate a distinction."""
    s = pd.Series({"A": 5.0, "B": 5.0, "C": 1.0})
    r = rank_conditions(s, higher_is_better=True)
    assert r["A"] == 1 and r["B"] == 1 and r["C"] == 3


def test_missing_values_are_excluded_not_ranked_last():
    """A condition with no measurement is unranked; ranking it last invents a result."""
    s = pd.Series({"A": 1.0, "B": np.nan, "C": 2.0})
    r = rank_conditions(s, higher_is_better=True)
    assert "B" not in r.dropna().index or pd.isna(r["B"])
    assert r["C"] == 1 and r["A"] == 2


# --------------------------------------------------------------------------
# Concordance between metrics
# --------------------------------------------------------------------------


def test_identical_rankings_are_perfectly_concordant():
    df = pd.DataFrame({"m1": [1, 2, 3, 4], "m2": [1, 2, 3, 4]}, index=list("ABCD"))
    tau = rank_concordance(df)
    assert tau.loc["m1", "m2"] == pytest.approx(1.0)


def test_reversed_rankings_are_perfectly_discordant():
    df = pd.DataFrame({"m1": [1, 2, 3, 4], "m2": [4, 3, 2, 1]}, index=list("ABCD"))
    assert rank_concordance(df).loc["m1", "m2"] == pytest.approx(-1.0)


def test_concordance_matrix_is_symmetric_with_unit_diagonal():
    df = pd.DataFrame({"m1": [1, 2, 3, 4], "m2": [2, 1, 4, 3]}, index=list("ABCD"))
    tau = rank_concordance(df)
    assert tau.loc["m1", "m2"] == pytest.approx(tau.loc["m2", "m1"])
    assert tau.loc["m1", "m1"] == pytest.approx(1.0)


def test_concordance_uses_only_conditions_both_metrics_rank():
    """Otherwise a metric covering a subset drags the correlation toward nonsense.

    m2 covers 3 of 5 conditions and agrees with m1 on all of them. The pair must score
    +1 on the shared conditions rather than being penalised for the two it lacks — the
    48-well measures cover ~10 conditions against the Biolog's 69, so this is the real
    situation, not a hypothetical.
    """
    df = pd.DataFrame(
        {"m1": [1, 2, 3, 4, 5], "m2": [1, 2, 3, np.nan, np.nan]}, index=list("ABCDE")
    )
    assert rank_concordance(df).loc["m1", "m2"] == pytest.approx(1.0)


def test_concordance_is_undefined_below_three_shared_conditions():
    """Kendall tau on two points is +/-1 by construction and means nothing.

    Reporting it would put a spurious perfect correlation into the table.
    """
    df = pd.DataFrame(
        {"m1": [1, 2, 3, 4], "m2": [1, 2, np.nan, np.nan]}, index=list("ABCD")
    )
    assert pd.isna(rank_concordance(df).loc["m1", "m2"])


# --------------------------------------------------------------------------
# Winner-set overlap
# --------------------------------------------------------------------------


def test_identical_top_sets_overlap_fully():
    df = pd.DataFrame({"m1": [1, 2, 3, 4], "m2": [1, 2, 3, 4]}, index=list("ABCD"))
    assert top_k_overlap(df, k=2).loc["m1", "m2"] == pytest.approx(1.0)


def test_disjoint_top_sets_overlap_not_at_all():
    df = pd.DataFrame({"m1": [1, 2, 3, 4], "m2": [3, 4, 1, 2]}, index=list("ABCD"))
    assert top_k_overlap(df, k=2).loc["m1", "m2"] == pytest.approx(0.0)


def test_partial_overlap_is_jaccard():
    """{A,B} vs {B,C} -> 1 shared of 3 distinct."""
    df = pd.DataFrame({"m1": [1, 2, 3, 4], "m2": [3, 1, 2, 4]}, index=list("ABCD"))
    assert top_k_overlap(df, k=2).loc["m1", "m2"] == pytest.approx(1 / 3)


# --------------------------------------------------------------------------
# The plate confound
# --------------------------------------------------------------------------


def _wells() -> pd.DataFrame:
    """Two plates with a deliberate plate offset of +1.0 on plate 2.

    Condition X on plate 1 and Y on plate 2 have identical values RELATIVE to their own
    controls. Pooled, Y looks better purely because its plate reads high — which is the
    round-2 situation exactly, since every condition sits on one plate.
    """
    rows = []
    for well, val in zip("abcd", [1.0, 1.1, 0.9, 1.0]):
        rows.append({"Plate": 1, "Condition_ID": "ctrl_media", "value": val})
    for well, val in zip("abcd", [2.0, 2.1, 1.9, 2.0]):
        rows.append({"Plate": 2, "Condition_ID": "ctrl_media", "value": val})
    for val in [1.5, 1.6, 1.4]:
        rows.append({"Plate": 1, "Condition_ID": "X", "value": val})
    for val in [2.5, 2.6, 2.4]:
        rows.append({"Plate": 2, "Condition_ID": "Y", "value": val})
    return pd.DataFrame(rows)


def test_within_plate_contrast_removes_a_pure_plate_offset():
    """X and Y are identical against their own controls despite differing by 1.0 raw."""
    out = within_plate_contrast(_wells(), value_col="value", control_id="ctrl_media")
    x = out.set_index("Condition_ID").loc["X"]
    y = out.set_index("Condition_ID").loc["Y"]
    assert x["delta_vs_plate_control"] == pytest.approx(y["delta_vs_plate_control"])


def test_pooled_comparison_would_have_ranked_them_apart():
    """States the counterfactual the contrast exists to prevent."""
    w = _wells()
    pooled = w[w.Condition_ID.isin(["X", "Y"])].groupby("Condition_ID")["value"].mean()
    assert pooled["Y"] > pooled["X"], "the confound must be present in the fixture"


def test_contrast_is_tested_against_its_own_plate_control_only():
    out = within_plate_contrast(_wells(), value_col="value", control_id="ctrl_media")
    x = out.set_index("Condition_ID").loc["X"]
    assert x["plate"] == 1
    assert x["control_mean"] == pytest.approx(1.0)


def test_contrast_reports_bh_adjusted_q_values():
    out = within_plate_contrast(_wells(), value_col="value", control_id="ctrl_media")
    assert "q_value" in out.columns
    assert ((out["q_value"] >= 0) & (out["q_value"] <= 1)).all()


def test_q_values_are_never_smaller_than_their_p_values():
    out = within_plate_contrast(_wells(), value_col="value", control_id="ctrl_media")
    assert (out["q_value"] >= out["p_value"] - 1e-12).all()


def test_control_itself_is_not_reported_as_a_condition():
    out = within_plate_contrast(_wells(), value_col="value", control_id="ctrl_media")
    assert "ctrl_media" not in set(out["Condition_ID"])


# --------------------------------------------------------------------------
# The principledness rubric
# --------------------------------------------------------------------------


def _spec(**kw) -> MetricSpec:
    base = dict(
        key="m",
        label="M",
        source="f.tsv",
        column="c",
        higher_is_better=True,
        modality_id="mod:r2_growth_740",
        elapsed_time="full kinetic, 47.7 h",
        kinetic_coverage="full",
        plate_controlled=True,
        has_replicate_sigma=True,
        endpoint_free=True,
    )
    base.update(kw)
    return MetricSpec(**base)


def test_instrument_recorded_beats_inferred_wavelength():
    strong = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT")
    weak = principledness(_spec(), evidence_class="INFERRED_NOT_OBSERVED")
    assert strong.score > weak.score


def test_full_kinetic_beats_a_single_read():
    full = principledness(_spec(kinetic_coverage="full"), evidence_class="RECORDED_BY_INSTRUMENT")
    single = principledness(
        _spec(kinetic_coverage="single_read", endpoint_free=False),
        evidence_class="RECORDED_BY_INSTRUMENT",
    )
    assert full.score > single.score


def test_uncontrolled_plate_confound_costs_more_than_a_weak_wavelength():
    """Deliberate weighting: the confound can invert a result; the wavelength label cannot.

    Round 2 has condition perfectly confounded with plate, and that is what sank the Nd
    arm. A metric read at an uncertain wavelength still ranks conditions correctly
    relative to each other; a metric pooled across plates may not.
    """
    weak_lambda = principledness(_spec(), evidence_class="INFERRED_NOT_OBSERVED")
    no_control = principledness(
        _spec(plate_controlled=False), evidence_class="RECORDED_BY_INSTRUMENT"
    )
    assert no_control.score < weak_lambda.score


def test_rubric_reports_its_criteria_so_the_verdict_can_be_argued_with():
    p = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT")
    assert p.criteria, "an unexplained score is an opinion, not a rubric"
    assert all(isinstance(v, (int, float)) for v in p.criteria.values())


def test_score_is_the_sum_of_its_criteria():
    p = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT")
    assert p.score == pytest.approx(sum(p.criteria.values()))


def test_tier_is_derived_from_the_score_not_set_by_hand():
    best = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT")
    worst = principledness(
        _spec(
            kinetic_coverage="single_read",
            plate_controlled=False,
            has_replicate_sigma=False,
            endpoint_free=False,
        ),
        evidence_class="INFERRED_NOT_OBSERVED",
    )
    assert best.tier != worst.tier


# --------------------------------------------------------------------------
# Field coverage — a measure that ranks a tenth of the design cannot be primary
# --------------------------------------------------------------------------


def test_partial_coverage_cannot_reach_primary_tier():
    """Caught in the first real run: 48-well AUC satisfied every other criterion.

    It is plate-internal, full-kinetic, endpoint-free and has replicate sigma — and it
    ranks 6 of 69 conditions. On the original rubric that scored PRIMARY, which would
    have told the manuscript to headline a ranking that does not rank most of the field.
    A measure with this coverage validates a result; it cannot produce one.
    """
    p = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT",
                       field_coverage=6 / 69)
    assert not p.tier.startswith("PRIMARY"), p.tier


def test_full_coverage_still_reaches_primary():
    p = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT",
                       field_coverage=1.0)
    assert p.tier.startswith("PRIMARY"), p.tier


# --------------------------------------------------------------------------
# Corrections from the PR #88 review
# --------------------------------------------------------------------------


def test_weights_only_robustness_is_flagged_as_such():
    """The vacuous test must announce itself, so its result cannot be quoted as evidence."""
    r = tier_robustness(_fracs(), draws=50)
    assert r["weights_only"] is True


def test_varying_threshold_and_partials_is_not_flagged_weights_only():
    r = tier_robustness(_fracs(), draws=50, vary_threshold=(0.7, 0.95), vary_partials=0.2)
    assert r["weights_only"] is False


def test_a_full_scoring_metric_can_drop_once_partial_scores_move():
    """The substance of the fix, and which knob actually does the work.

    A measure scoring 1.0 on every criterion has score/total = 1.0 under ANY nonnegative
    weighting, so weight variation cannot unseat it — that was the vacuity. Threshold
    variation alone cannot either, since no threshold at or below 1.0 excludes a perfect
    score. What can is jittering the CRITERION SCORES themselves, which are judgement
    calls (0.8 for peak coverage, 0.5 for an attested wavelength) and were never varied.
    """
    weights_only = tier_robustness(_fracs(), draws=400)
    threshold_only = tier_robustness(_fracs(), draws=400, vary_threshold=(0.7, 0.99))
    honest = tier_robustness(_fracs(), draws=400, vary_threshold=(0.7, 0.99),
                             vary_partials=0.25)
    assert weights_only["ever_dropped"] == [], "weights alone cannot unseat a 1.0 scorer"
    assert threshold_only["ever_dropped"] == [], "nor can a threshold <= 1.0"
    assert "strong" in honest["ever_dropped"], "jittering the partial scores can"


def test_field_coverage_gate_survives_threshold_variation():
    """A 6-of-69 measure must stay out however the other constants move."""
    partial = {k: 1.0 for k in CRITERION_WEIGHTS}
    partial["field_coverage"] = 0.1
    r = tier_robustness(_fracs(partial=partial), draws=400,
                        vary_threshold=(0.5, 0.99), vary_partials=0.3)
    assert "partial" not in r["baseline_primary"] + r["can_join"]


def test_tracked_baseline_exists_outside_the_gitignored_outputs():
    """#91. The table is manuscript-facing but its outputs are gitignored.

    Without a versioned record, a fresh checkout cannot tell whether a quoted number is
    still the number, and a silent change looks identical to no change. The ReplaySpec on
    act:r2_metric_sensitivity is the stronger check — it proves bytewise regeneration —
    but it needs the local data, so this file is what a reviewer on a clean clone can
    actually check a manuscript claim against.
    """
    from pathlib import Path as P

    baseline = P(__file__).resolve().parents[1] / "metric_sensitivity_baseline.json"
    assert baseline.exists(), "run `just metric-sensitivity`"
    assert "outputs/" not in baseline.as_posix()


def _baseline_problems(doc: dict, ranks: pd.DataFrame) -> list[str]:
    """Compare a recorded baseline against a rank matrix; return human-readable drifts.

    Extracted so the on-disk test and its guard exercise the SAME comparison. Previously
    the comparison was inline and its guard was arithmetic on a float, so deleting the
    comparison would have left both tests green.
    """
    problems: list[str] = []
    for universe, vals in concordance_by_universe(ranks).items():
        stored = doc.get("concordance_by_universe", {}).get(universe)
        if stored is None:
            problems.append(f"{universe}: absent from the baseline")
            continue
        if stored.get("n_pairs") != vals["n_pairs"]:
            problems.append(
                f"{universe}: n_pairs {stored.get('n_pairs')} recorded, {vals['n_pairs']} now"
            )
        # A universe with too few pairwise-complete pairs yields NaN, and a baseline may
        # legitimately record null for it. NaN != NaN, so compare that case explicitly
        # rather than reporting every null as a drift.
        rec, now = stored.get("median_tau"), vals["median_tau"]
        rec_null = rec is None or (isinstance(rec, float) and pd.isna(rec))
        now_null = now is None or (isinstance(now, float) and pd.isna(now))
        if rec_null != now_null or (
            not rec_null and rec != pytest.approx(now, abs=1e-6)
        ):
            problems.append(f"{universe}: median_tau {rec} recorded, {now} now")
    for metric, rank in (doc.get("mpob_058_rank") or {}).items():
        if rank is None or metric not in ranks.columns:
            continue
        actual = ranks[metric].get("MPOB_058")
        if actual is None or pd.isna(actual):
            problems.append(f"mpob_058_rank[{metric}]: recorded {rank}, absent now")
        elif int(actual) != int(rank):
            problems.append(f"mpob_058_rank[{metric}]: recorded {rank}, {int(actual)} now")
    return problems


def test_tracked_baseline_records_the_values_the_manuscript_quotes():
    """Binds the baseline to RECOMPUTED values, not merely to non-emptiness.

    The first version of this test checked that five keys were non-empty and that
    median_tau was not null — so replacing 0.387722 with any arbitrary number would have
    passed. A review pointed out that the baseline is also deliberately excluded from
    provenance replay, so nothing else bound it to current outputs either: the file that
    exists to catch a drifted number was itself unguarded.
    """
    import json
    from pathlib import Path as P

    import pandas as pd

    root = P(__file__).resolve().parents[1]
    doc = json.loads((root / "metric_sensitivity_baseline.json").read_text())
    for key in ("concordance_by_universe", "mpob_058_rank", "tiers",
                "wells_dropped_poor_fit", "top5_by_metric"):
        assert doc.get(key), key

    ranks_path = root / "outputs/round2_metric_sensitivity/condition_ranks_by_metric.tsv"
    if not ranks_path.exists():
        # Unavoidable: the rank matrix lives under gitignored outputs/, so on a clean clone
        # there is nothing to compare against. A review noted this means the test does not
        # defend the baseline in CI — true, and why test_baseline_comparison_flags_a_drifted
        # _number below exercises the same comparison on a synthetic frame, which does run.
        pytest.skip("condition_ranks_by_metric.tsv is local-only; run `just metric-sensitivity`")
    ranks = pd.read_csv(ranks_path, sep="\t", index_col=0)

    problems = _baseline_problems(doc, ranks)
    assert not problems, (
        "metric_sensitivity_baseline.json disagrees with the current outputs:\n  "
        + "\n  ".join(problems)
    )


def test_baseline_comparison_flags_a_drifted_number():
    """A guard on the guard — and this time it invokes the comparison.

    The previous version added 0.1 to a value and asserted the result differed from the
    original. That is arithmetic: it would have passed with `_baseline_problems` deleted.
    A review made the point, which is the second time on this branch that a test written to
    prove a test could fail could not itself fail.

    This builds a synthetic rank matrix, derives a CORRECT baseline from it, confirms the
    comparison is silent, then perturbs one recorded number and requires it to complain.
    It needs no local outputs, so unlike the on-disk test above it runs in CI.
    """
    ranks = pd.DataFrame(
        {"m1": [1, 2, 3, 4, 5], "m2": [2, 1, 4, 3, 5], "m3": [5, 4, 3, 2, 1]},
        index=["MPOB_058", "B", "C", "D", "E"],
    )
    good = {
        "concordance_by_universe": {
            k: {"n_pairs": v["n_pairs"], "median_tau": v["median_tau"]}
            for k, v in concordance_by_universe(ranks).items()
        },
        "mpob_058_rank": {"m1": 1},
    }
    assert _baseline_problems(good, ranks) == []

    for mutate in (
        lambda d: d["concordance_by_universe"]["full_field"].update(median_tau=0.9),
        lambda d: d["concordance_by_universe"]["full_field"].update(n_pairs=999),
        lambda d: d["mpob_058_rank"].update(m1=4),
    ):
        import copy

        bad = copy.deepcopy(good)
        mutate(bad)
        assert _baseline_problems(bad, ranks), f"comparison missed a drift: {bad}"


def test_tracked_baseline_floats_are_rounded_for_stable_diffs():
    """17 significant digits diff on last-bit platform differences, training reviewers
    to ignore the file that exists to be noticed."""
    import json
    from pathlib import Path as P

    raw = (P(__file__).resolve().parents[1] / "metric_sensitivity_baseline.json").read_text()
    doc = json.loads(raw)
    for vals in doc["concordance_by_universe"].values():
        for v in vals.values():
            if isinstance(v, float):
                assert len(str(v).split(".")[-1]) <= 6, v


def test_fitted_parameters_and_data_integrals_are_gated_differently():
    """#89. A bad fit invalidates its PARAMETERS, not the measured curve underneath.

    Ten of 292 round-2 wells fall below R2 0.9 and concentrate in three conditions.
    Excluding them leaves the AUC top-five untouched and changes three of five places on
    max slope, because a curve that fits badly produces a spuriously steep slope. One
    blanket rule would therefore be wrong in both directions — discarding sound
    measurements or laundering bad parameters — so the spec records which it is.
    """
    integral = _spec(key="auc", requires_good_fit=False)
    fitted = _spec(key="slope", requires_good_fit=True)
    assert integral.requires_good_fit is False
    assert fitted.requires_good_fit is True


def test_requires_good_fit_defaults_to_false():
    """A metric must opt IN to fit gating; defaulting to gating would silently drop data."""
    assert _spec().requires_good_fit is False


def test_concordance_is_split_by_candidate_universe():
    """Pooling deflates tau while inflating Jaccard, so the two must not be pooled."""
    ranks = pd.DataFrame(
        {
            "full_a": list(range(1, 11)),
            "full_b": list(range(1, 11)),
            "part_a": [1, 2, 3] + [np.nan] * 7,
            "part_b": [3, 2, 1] + [np.nan] * 7,
        },
        index=[f"c{i}" for i in range(10)],
    )
    out = concordance_by_universe(ranks, full_field_min=5)
    assert out["full_field"]["n_pairs"] == 1
    assert out["partial_field"]["n_pairs"] == 1
    assert out["cross_universe"]["n_pairs"] == 4
    assert out["full_field"]["median_tau"] == pytest.approx(1.0)
    assert out["partial_field"]["median_tau"] == pytest.approx(-1.0)


def test_coverage_contributes_to_the_score_proportionally():
    full = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT",
                          field_coverage=1.0)
    half = principledness(_spec(), evidence_class="RECORDED_BY_INSTRUMENT",
                          field_coverage=0.5)
    assert full.criteria["field_coverage"] == pytest.approx(
        2 * half.criteria["field_coverage"]
    )


def test_redundant_measure_declares_what_it_duplicates():
    """Doubling time is 1/mu_max — it re-presents evidence rather than adding it."""
    spec = _spec(redundant_with="mu_max_740")
    assert spec.redundant_with == "mu_max_740"


# --------------------------------------------------------------------------
# Is the rubric numerology? — tier robustness under reweighting
# --------------------------------------------------------------------------


def _fracs(**overrides) -> dict:
    """Two measures: one satisfying everything, one satisfying almost nothing."""
    full = {k: 1.0 for k in CRITERION_WEIGHTS}
    weak = {k: 0.0 for k in CRITERION_WEIGHTS}
    weak["field_coverage"] = 1.0
    base = {"strong": full, "weak": weak}
    base.update(overrides)
    return base


def test_a_measure_satisfying_everything_never_loses_primary():
    """If reweighting could unseat it, the rubric would be meaningless."""
    rob = tier_robustness(_fracs(), draws=500)
    assert "strong" in rob["baseline_primary"]
    assert "strong" not in rob["ever_dropped"]


def test_a_measure_satisfying_nothing_never_gains_primary():
    rob = tier_robustness(_fracs(), draws=500)
    assert "weak" not in rob["baseline_primary"]
    assert "weak" not in rob["can_join"]


def test_partial_coverage_measure_cannot_join_however_weights_move():
    """field_coverage is a hard gate, not a weighted term, and must stay one."""
    partial = {k: 1.0 for k in CRITERION_WEIGHTS}
    partial["field_coverage"] = 0.1
    rob = tier_robustness(_fracs(partial=partial), draws=500)
    assert "partial" not in rob["baseline_primary"] + rob["can_join"]


def test_robustness_is_deterministic_for_a_given_seed():
    """The report quotes these numbers, so they must not move between runs."""
    a = tier_robustness(_fracs(), draws=200, seed=7)
    b = tier_robustness(_fracs(), draws=200, seed=7)
    assert a == b


def test_report_distinguishes_dropping_from_joining():
    """Reporting only "the set changed in N draws" would hide which direction.

    A core that never drops out means the recommendation is weight-independent even
    though the exact membership is not; collapsing both into one percentage loses
    exactly the distinction a reader needs.
    """
    rob = tier_robustness(_fracs(), draws=200)
    assert "ever_dropped" in rob and "can_join" in rob


# --------------------------------------------------------------------------
# Primary endpoint and confirmatory testing — issue #90
# --------------------------------------------------------------------------


def _control_and_conditions(effect: float, sigma: float = 0.01, n: int = 4, k: int = 8):
    """One control (n=16) and k conditions; the FIRST condition carries `effect`."""
    rng = np.random.default_rng(20260731)
    rows = [{"Condition_ID": "ctrl_media", "v": v}
            for v in rng.normal(0.10, sigma, 16)]
    for i in range(k):
        shift = effect if i == 0 else 0.0
        rows += [{"Condition_ID": f"C{i:02d}", "v": v}
                 for v in rng.normal(0.10 + shift, sigma, n)]
    return pd.DataFrame(rows)


def test_dunnett_finds_a_real_effect_against_the_shared_control():
    out = dunnett_vs_control(_control_and_conditions(effect=0.05), value_col="v")
    top = out.iloc[0]
    assert top["Condition_ID"] == "C00", out
    assert top["reject_at_alpha"], top
    assert top["delta_vs_control"] > 0


def test_dunnett_rejects_nothing_when_no_condition_differs():
    """FWER control means a null family should almost never produce a rejection."""
    out = dunnett_vs_control(_control_and_conditions(effect=0.0), value_col="v")
    assert not out["reject_at_alpha"].any(), out[out["reject_at_alpha"]]


def test_dunnett_is_more_conservative_than_uncorrected_comparison():
    """The point of using it: the adjusted p must exceed the naive per-test p.

    If this ever failed, the 'confirmatory' claim would be resting on a correction that
    is not correcting.
    """
    from scipy.stats import ttest_ind

    wells = _control_and_conditions(effect=0.02)
    out = dunnett_vs_control(wells, value_col="v")
    ctrl = wells.loc[wells.Condition_ID == "ctrl_media", "v"]
    for _, r in out.iterrows():
        vals = wells.loc[wells.Condition_ID == r["Condition_ID"], "v"]
        naive = ttest_ind(vals, ctrl, equal_var=True).pvalue
        assert r["dunnett_p_fwer"] >= naive - 1e-12, (r["Condition_ID"], r["dunnett_p_fwer"], naive)


def test_dunnett_needs_a_usable_control():
    wells = pd.DataFrame({"Condition_ID": ["ctrl_media", "C00", "C00"], "v": [0.1, 0.2, 0.2]})
    with pytest.raises(ValueError, match="control"):
        dunnett_vs_control(wells, value_col="v")


def test_variance_homogeneity_detects_unequal_variance():
    rng = np.random.default_rng(7)
    tight = pd.DataFrame({"g": ["a"] * 30, "v": rng.normal(0, 0.01, 30)})
    wide = pd.DataFrame({"g": ["b"] * 30, "v": rng.normal(0, 0.50, 30)})
    hit = variance_homogeneity(pd.concat([tight, wide]), value_col="v", group_col="g")
    assert hit["p_value"] < 0.01, hit

    same = pd.concat([
        pd.DataFrame({"g": ["a"] * 30, "v": rng.normal(0, 0.10, 30)}),
        pd.DataFrame({"g": ["b"] * 30, "v": rng.normal(0, 0.10, 30)}),
    ])
    assert variance_homogeneity(same, value_col="v", group_col="g")["p_value"] > 0.05


def test_primary_endpoint_is_declared_and_is_a_real_metric():
    """The constant must name a measure the table actually ranks, not a hopeful string."""
    assert PRIMARY_ENDPOINT == "od600_t2"
    ranks = REPO_ROOT / "outputs/round2_metric_sensitivity/condition_ranks_by_metric.tsv"
    if not ranks.exists():
        pytest.skip("run `just metric-sensitivity`")
    assert PRIMARY_ENDPOINT in pd.read_csv(ranks, sep="\t", index_col=0).columns


def test_dunnett_is_reproducible_across_calls():
    """A confirmatory p-value that moves between runs cannot go in a manuscript.

    scipy's dunnett integrates the multivariate-t null by Monte Carlo. Unseeded, MPOB_019's
    p moved between 0.001 and 0.002 on consecutive runs of the report, which broke its
    BYTEWISE replay — caught by the replay harness, not by any test here, because every
    test compared a single call against expectations rather than two calls against each
    other.
    """
    wells = _control_and_conditions(effect=0.03)
    first = dunnett_vs_control(wells, value_col="v")
    second = dunnett_vs_control(wells, value_col="v")
    pd.testing.assert_frame_equal(first, second)


def test_dunnett_is_plate_local_when_a_plate_column_exists():
    """Pooling controls across plates reintroduces the confound the design forces on us."""
    rng = np.random.default_rng(4)
    rows = []
    for plate, offset in enumerate([0.0, 0.05, 0.10, 0.15], start=1):
        for v in rng.normal(0.10 + offset, 0.005, 4):
            rows.append({"Plate": plate, "Condition_ID": "ctrl_media", "v": v})
        for c in range(3):
            for v in rng.normal(0.10 + offset, 0.005, 4):
                rows.append({"Plate": plate, "Condition_ID": f"P{plate}C{c}", "v": v})
    wells = pd.DataFrame(rows)

    # Every condition matches its OWN plate's control, so nothing should be significant.
    local = dunnett_vs_control(wells, value_col="v")
    assert not local["reject_at_alpha"].any(), local[local["reject_at_alpha"]]

    # Pooling the controls turns the plate offset into apparent treatment effects.
    pooled = dunnett_vs_control(wells, value_col="v", plate_col=None)
    assert pooled["reject_at_alpha"].any(), (
        "the pooled comparator should be fooled by a pure plate offset — if it is not, "
        "this test no longer demonstrates why plate-local matters"
    )
