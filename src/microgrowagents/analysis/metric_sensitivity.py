"""Rank media variations under several growth measures, and say which measure to trust.

`gap:metric_heterogeneity_across_layers`. Four layers of this project's analysis
consume different aspects of the same kinetic data, and none of them says so:

- the Pareto and Monte-Carlo layers take a SINGLE READ at one endpoint;
- the v16 recommendation layer ranks on FULL-KINETIC summaries (peak, integral, rate);
- the ART model trains on AUC_740 alone;
- the 48-well validation uses peak and endpoint of a 600 nm trace.

A medium that peaks early and then declines scores well on peak and integral and badly
on a late single read. MPOB_058 is exactly that: 2nd by AUC_740, −36% against control on
the 48-well endpoint, +7.5% on the 48-well peak. So "which medium won" has been, until
now, a question whose answer depended on an unstated choice.

This module makes the choice explicit and then argues one. It does three things:

1. **Ranks every condition under every available measure**, direction-aware — doubling
   time is better when smaller, and silently inverting that column would be a bad place
   to be wrong, since it is one of the columns that disagrees.
2. **Measures the disagreement** rather than asserting it: Kendall τ between rankings,
   and Jaccard overlap of the top-k winner sets.
3. **Scores each measure against an explicit rubric**, so a reader can dispute the
   weighting instead of an unexplained verdict.

On the rubric's one non-obvious weighting: an uncontrolled plate confound costs more
than a weakly-evidenced wavelength. In round 2 every condition sits on exactly one
plate, so a pooled ranking confounds condition with plate — and that is precisely what
sank the Nd arm, where `ctrl_media` alone spans 0.943 µM across the four plates. A
measure read at an uncertain wavelength still orders conditions correctly relative to
one another; a measure pooled across plates may not. Uncertainty about the *label* is
recoverable later; a confounded *comparison* is not.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from scipy import stats

#: Rubric weights. Kept as data so the table can print them beside the scores.
CRITERION_WEIGHTS = {
    # An uncontrolled plate confound can invert a result. Weighted highest for that
    # reason, not because it is the hardest to satisfy.
    "plate_controlled": 3.0,
    # A full kinetic uses the whole trace; a single read discards almost all of it and
    # is hostage to when the read happened to be taken.
    "kinetic_coverage": 2.5,
    # An instrument record beats an attestation beats our own inference.
    "wavelength_evidence": 2.0,
    # Independence from an arbitrary endpoint choice.
    "endpoint_free": 1.5,
    # Replicate sigma, without which no uncertainty statement is possible.
    "replicate_sigma": 1.0,
    # What fraction of the designed field the measure can actually rank. Added after a
    # first pass scored the 48-well AUC as PRIMARY on 6 of 69 conditions: it satisfies
    # every other criterion and still cannot be a headline ranking, because it does not
    # rank most of the field. A measure that covers a tenth of the design validates a
    # result; it cannot produce one.
    "field_coverage": 2.0,
}

_EVIDENCE_FRACTION = {
    "RECORDED_BY_INSTRUMENT": 1.0,
    "ATTESTED_BY_PARTICIPANT": 0.5,
    "INFERRED_NOT_OBSERVED": 0.0,
}

_COVERAGE_FRACTION = {
    "full": 1.0,       # integral or rate over the whole trace
    "peak": 0.8,       # uses the whole trace but reduces it to one extremum
    "increment": 0.4,  # two reads — better than one, still nearly all data discarded
    "single_read": 0.0,
}


@dataclass(frozen=True)
class MetricSpec:
    """One way of summarising growth, and where it comes from."""

    key: str
    label: str
    source: str
    column: str
    higher_is_better: bool
    modality_id: str
    elapsed_time: str
    kinetic_coverage: str
    plate_controlled: bool
    has_replicate_sigma: bool
    endpoint_free: bool
    note: str = ""
    #: Key of a measure this one is a monotone transform of. Doubling time is 1/mu_max,
    #: so it re-presents evidence rather than adding any; the report says so instead of
    #: the rubric counting it twice.
    redundant_with: str = ""
    #: True when the value is a FITTED PARAMETER (mu_max, amplitude, lag) rather than a
    #: quantity integrated from the measured curve (AUC). Fitted parameters are only
    #: meaningful where the fit describes the data, so wells failing `fit_quality_ok` are
    #: dropped for these and kept for the others.
    #:
    #: The distinction is not pedantic. On round-2 data, ten wells sit below R2 0.9 and
    #: they concentrate in three conditions — MPOB_009 (4 of 4 replicates), MPOB_001 and
    #: MPOB_024 (3 of 4 each). Excluding them leaves `AUC_above_baseline`'s top five
    #: completely unchanged, and changes THREE OF FIVE places in the max-slope ranking,
    #: because badly-fitted curves produce spuriously steep slopes. Applying one blanket
    #: rule would either keep that artifact or discard sound measurements.
    requires_good_fit: bool = False


@dataclass(frozen=True)
class Principledness:
    """A score, the criteria behind it, and the tier it lands in."""

    score: float
    criteria: dict[str, float] = field(default_factory=dict)
    tier: str = ""


def principledness(
    spec: MetricSpec,
    evidence_class: Optional[str],
    field_coverage: float = 1.0,
) -> Principledness:
    """Score a measure against the rubric. Every component is visible to the caller.

    `field_coverage` is the fraction of designed conditions the measure ranks. It is
    passed in rather than stored on the spec because it is a property of the data that
    survived, not of the measure's design.
    """
    criteria = {
        "plate_controlled": CRITERION_WEIGHTS["plate_controlled"]
        * (1.0 if spec.plate_controlled else 0.0),
        "kinetic_coverage": CRITERION_WEIGHTS["kinetic_coverage"]
        * _COVERAGE_FRACTION.get(spec.kinetic_coverage, 0.0),
        "wavelength_evidence": CRITERION_WEIGHTS["wavelength_evidence"]
        * _EVIDENCE_FRACTION.get(evidence_class or "", 0.0),
        "endpoint_free": CRITERION_WEIGHTS["endpoint_free"]
        * (1.0 if spec.endpoint_free else 0.0),
        "replicate_sigma": CRITERION_WEIGHTS["replicate_sigma"]
        * (1.0 if spec.has_replicate_sigma else 0.0),
        "field_coverage": CRITERION_WEIGHTS["field_coverage"]
        * max(0.0, min(1.0, float(field_coverage))),
    }
    score = float(sum(criteria.values()))
    total = float(sum(CRITERION_WEIGHTS.values()))
    frac = score / total if total else 0.0
    if frac >= 0.80 and field_coverage >= 0.90:
        tier = "PRIMARY — defensible as the headline ranking"

    elif frac >= 0.55:
        tier = "SUPPORTING — report alongside, not instead of, a primary measure"
    else:
        tier = "DESCRIPTIVE ONLY — do not rank on this"
    return Principledness(score=score, criteria=criteria, tier=tier)


def rank_conditions(values: pd.Series, higher_is_better: bool) -> pd.Series:
    """Competition-rank conditions, 1 = best, ties sharing the better rank.

    Missing values stay missing. Ranking an unmeasured condition last would invent a
    result, and several measures here cover only a subset of conditions.
    """
    ascending = not higher_is_better
    return values.rank(method="min", ascending=ascending, na_option="keep")


def rank_concordance(ranks: pd.DataFrame) -> pd.DataFrame:
    """Kendall τ-b between every pair of ranking columns, pairwise-complete.

    Pairwise rather than listwise because the 48-well measures cover ~10 conditions
    while the Biolog measures cover 69; dropping to the intersection everywhere would
    discard most of the evidence to accommodate the smallest column.
    """
    cols = list(ranks.columns)
    out = pd.DataFrame(np.nan, index=cols, columns=cols, dtype=float)
    for i, a in enumerate(cols):
        out.loc[a, a] = 1.0
        for b in cols[i + 1:]:
            pair = ranks[[a, b]].dropna()
            if len(pair) < 3:
                continue
            tau = stats.kendalltau(pair[a], pair[b]).statistic
            out.loc[a, b] = out.loc[b, a] = float(tau)
    return out


def top_k_overlap(ranks: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Jaccard overlap of the top-k sets each measure selects.

    Concordance over all 69 conditions can look healthy while the WINNER SETS barely
    intersect — and the winner set is what a manuscript reports.
    """
    cols = list(ranks.columns)
    sets = {c: set(ranks[c].dropna().nsmallest(k).index) for c in cols}
    out = pd.DataFrame(np.nan, index=cols, columns=cols, dtype=float)
    for i, a in enumerate(cols):
        out.loc[a, a] = 1.0
        for b in cols[i + 1:]:
            union = sets[a] | sets[b]
            j = len(sets[a] & sets[b]) / len(union) if union else np.nan
            out.loc[a, b] = out.loc[b, a] = j
    return out


def within_plate_contrast(
    wells: pd.DataFrame,
    value_col: str,
    control_id: str = "ctrl_media",
    plate_col: str = "Plate",
    condition_col: str = "Condition_ID",
) -> pd.DataFrame:
    """Test each condition against the control wells ON ITS OWN PLATE, BH-corrected.

    Round-2 conditions are perfectly confounded with plate — each sits on exactly one —
    so any pooled between-condition comparison also compares plates. `ctrl_media`, an
    identical medium, spans 0.943 µM across the four plates on the Nd axis, about the
    size of the entire winner-to-field separation.

    WHAT THIS DOES AND DOES NOT REMOVE. Subtracting each plate's own control removes an
    ADDITIVE plate offset. It does not remove multiplicative plate effects,
    scale-dependent noise, or condition-by-plate interactions, and it cannot separate
    condition from plate at all, because each condition appears on exactly one plate.
    "Within-plate controlled" is accurate; "removes the confound" is not, and an earlier
    version of this docstring claimed the latter.

    Returns one row per non-control condition with its own plate's control mean, the
    delta, Welch t-test p, and a Benjamini-Hochberg q across all conditions tested.
    """
    rows = []
    for (plate, cond), grp in wells[wells[condition_col] != control_id].groupby(
        [plate_col, condition_col]
    ):
        ctrl = wells[(wells[plate_col] == plate) & (wells[condition_col] == control_id)][
            value_col
        ].dropna()
        vals = grp[value_col].dropna()
        if len(ctrl) < 2 or len(vals) < 2:
            continue
        t, p = stats.ttest_ind(vals, ctrl, equal_var=False)
        rows.append(
            {
                condition_col: cond,
                "plate": plate,
                "n": len(vals),
                "mean": float(vals.mean()),
                "control_mean": float(ctrl.mean()),
                "control_n": len(ctrl),
                "delta_vs_plate_control": float(vals.mean() - ctrl.mean()),
                "fold_vs_plate_control": (
                    float(vals.mean() / ctrl.mean()) if ctrl.mean() else np.nan
                ),
                "t": float(t),
                "p_value": float(p),
            }
        )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["q_value"] = _benjamini_hochberg(out["p_value"].to_numpy())
    return out.sort_values("delta_vs_plate_control", ascending=False).reset_index(drop=True)


def _benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    """BH step-up. Enforces monotonicity so q is never below its own p."""
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n, dtype=float)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


#: Columns present in the rank matrix that are NOT candidate measures. `auc_740_POOLED`
#: is a deliberately plate-confounded reference, included to show what dropping the
#: within-plate contrast does — so including it in a headline "agreement among the
#: measures" figure is a category error. It was in the headline until a review of PR #95
#: caught it: 45 pairs and tau 0.395 with it, 36 pairs and tau 0.388 without.
NON_CANDIDATE_COLUMNS = ("auc_740_POOLED",)


def concordance_by_universe(
    ranks: pd.DataFrame,
    full_field_min: int = 60,
    exclude_non_candidates: bool = True,
) -> dict[str, dict[str, float]]:
    """Summarise agreement WITHIN and ACROSS candidate universes, never pooled.

    A single median over all metric pairs is not interpretable here. Eleven measures rank
    69 conditions and four rank six, and only five conditions are shared — so mixing them
    deflates Kendall tau (cross-platform pairs have almost no overlap to agree on) while
    inflating top-k Jaccard (each metric picks its top five from its own universe, and a
    six-condition metric's top five is most of it).

    Reported separately after a review of PR #88 observed that the pooled medians move in
    OPPOSITE directions under mixing, so they cannot jointly support one "the measures
    disagree" claim.
    """
    if exclude_non_candidates:
        ranks = ranks.drop(
            columns=[c for c in NON_CANDIDATE_COLUMNS if c in ranks.columns]
        )
    tau = rank_concordance(ranks)
    jac = top_k_overlap(ranks, k=5)
    coverage = ranks.notna().sum()
    full = [c for c in ranks.columns if coverage[c] >= full_field_min]
    part = [c for c in ranks.columns if coverage[c] < full_field_min]

    def summarise(pairs: list[tuple[str, str]]) -> dict[str, float]:
        t = [tau.loc[a, b] for a, b in pairs if pd.notna(tau.loc[a, b])]
        j = [jac.loc[a, b] for a, b in pairs if pd.notna(jac.loc[a, b])]
        return {
            "n_pairs": len(pairs),
            "median_tau": float(pd.Series(t).median()) if t else float("nan"),
            "median_jaccard": float(pd.Series(j).median()) if j else float("nan"),
        }

    def within(cols: list[str]) -> list[tuple[str, str]]:
        return [(a, b) for i, a in enumerate(cols) for b in cols[i + 1:]]

    return {
        "full_field": summarise(within(full)),
        "partial_field": summarise(within(part)),
        "cross_universe": summarise([(a, b) for a in full for b in part]),
    }


def tier_robustness(
    criteria_fractions: dict[str, dict[str, float]],
    draws: int = 5000,
    low: float = 0.5,
    high: float = 2.0,
    seed: int = 1,
    vary_threshold: tuple[float, float] | None = None,
    vary_partials: float = 0.0,
) -> dict:
    """Does the PRIMARY set survive perturbation, or does it depend on my constants?

    A rubric whose conclusion moves when you jiggle its constants is numerology with a
    table around it.

    THE FIRST VERSION OF THIS FUNCTION WAS VACUOUS, and a review of PR #88 said so
    correctly. It varied only the WEIGHTS. A metric scoring 1.0 on every criterion has
    score/total = 1.0 under any nonnegative weighting whatsoever, so it can never fall
    below a 0.80 threshold — "zero drops" was an algebraic identity restated as evidence,
    and it applied to exactly the metrics the table was recommending.

    Three things are now varied, because all three are my choices:

    * the weights, uniformly in [low x, high x];
    * the tier THRESHOLD, when `vary_threshold` is given — the 0.80 cut is arbitrary and
      it is what "PRIMARY" means;
    * the criterion PARTIAL scores, when `vary_partials` > 0 — the 0.8 assigned to peak
      coverage and the 0.5 to an attested wavelength are judgement calls, jittered by
      +/- that amount and clipped to [0, 1].

    `criteria_fractions` maps metric key -> criterion -> fraction satisfied (0..1).
    """
    import random

    rng = random.Random(seed)

    def primary_set(
        weights: dict[str, float],
        threshold: float = 0.80,
        fracs: dict[str, dict[str, float]] | None = None,
    ) -> set[str]:
        total = sum(weights.values()) or 1.0
        source = fracs if fracs is not None else criteria_fractions
        return {
            m
            for m, frac in source.items()
            if sum(frac.get(k, 0.0) * w for k, w in weights.items()) / total >= threshold
            and frac.get("field_coverage", 0.0) >= 0.90
        }

    baseline = primary_set(CRITERION_WEIGHTS)
    dropped: set[str] = set()
    joined: set[str] = set()
    changed = 0
    for _ in range(draws):
        w = {k: v * rng.uniform(low, high) for k, v in CRITERION_WEIGHTS.items()}
        thr = rng.uniform(*vary_threshold) if vary_threshold else 0.80
        if vary_partials > 0:
            fr = {
                m: {
                    k: (
                        v
                        if k == "field_coverage"
                        else min(1.0, max(0.0, v + rng.uniform(-vary_partials, vary_partials)))
                    )
                    for k, v in frac.items()
                }
                for m, frac in criteria_fractions.items()
            }
        else:
            fr = None
        p = primary_set(w, thr, fr)
        if p != baseline:
            changed += 1
        dropped |= baseline - p
        joined |= p - baseline
    return {
        "baseline_primary": sorted(baseline),
        "ever_dropped": sorted(dropped),
        "can_join": sorted(joined),
        "changed_draws": changed,
        "draws": draws,
        "weight_range": [low, high],
        "threshold_range": list(vary_threshold) if vary_threshold else [0.80, 0.80],
        "partial_jitter": vary_partials,
        # True when only weights moved, i.e. when a full-scoring metric could not drop
        # even in principle. Recorded so a reader can tell a real stability result from
        # the identity that the first version of this function reported.
        "weights_only": vary_threshold is None and vary_partials == 0.0,
    }


# --------------------------------------------------------------------------
# Primary endpoint and confirmatory testing — issue #90
# --------------------------------------------------------------------------

#: The one endpoint confirmatory claims may be made on. Confirmed by the authors
#: 2026-07-31.
#:
#: WHY THIS ONE: t1's arsenazo calibration is recorded as unequilibrated and biased, so t2
#: is the earliest timepoint whose absolute values are defensible.
#:
#: CORRECTED 2026-08-04 (#177). This read "t2 is the only timepoint with a paired abiotic
#: control, so it is the only one where chemistry and biology can be separated on the Nd
#: axis." That is false: t1 and t2 BOTH carry paired controls (340/340 non-null each) and
#: only t3 lacks one, so pairing cannot single out t2. Pairing is still worth knowing —
#: it is why t3 is excluded — but it is not the reason t2 was chosen.
#:
#: WHAT IT IS NOT: a growth endpoint. `just endpoint-evidence` shows the median condition
#: reaches its peak at 31 h and has completed ~25% of its growth by 6 h, and 69 of 70
#: conditions are still rising at the last timepoint taken. Do not describe od600_t2 as a
#: final OD, a maximum, or a growth endpoint — it is an early-exponential read chosen for
#: what it lets us attribute, not for where it sits on the curve.
PRIMARY_ENDPOINT = "od600_t2"

#: Family-wise alpha for the confirmatory test on the primary endpoint.
PRIMARY_ALPHA = 0.05

#: Seed for Dunnett's Monte-Carlo integration of the multivariate-t null. Fixed so the
#: confirmatory p-values are reproducible; see dunnett_vs_control.
DUNNETT_SEED = 20260731


def dunnett_vs_control(
    wells: pd.DataFrame,
    value_col: str,
    control_id: str = "ctrl_media",
    condition_col: str = "Condition_ID",
    alpha: float = PRIMARY_ALPHA,
    plate_col: str | None = "Plate",
) -> pd.DataFrame:
    """Dunnett's many-to-one test of every condition against the shared control.

    Used for the PRIMARY endpoint only. Dunnett controls the FAMILY-WISE error rate for
    exactly this design — k conditions each compared to one common control — whereas
    Benjamini-Hochberg controls the false discovery rate, which is the right instrument
    for exploratory scanning and the wrong one for a confirmatory claim.

    ITS ASSUMPTION IS CHECKED, NOT ASSUMED. Dunnett presumes a common variance. On
    `od600_t2` that holds (Levene across plates on control wells p = 0.99; across all 70
    conditions p = 0.40). On the Nd axis it does NOT (p = 0.039 and p = 0.0069), which is
    why the Nd contrast keeps plate-local variance and BH rather than adopting Dunnett for
    symmetry. Using one test everywhere would have meant applying it where its assumption
    is rejected.

    Returns one row per condition with the Dunnett statistic, its FWER-adjusted p, and the
    reject decision at ``alpha``.
    """
    from scipy.stats import dunnett as _dunnett

    # PLATE-LOCAL BY DEFAULT, corrected 2026-07-31. The first version pooled all 16 control
    # wells across the four plates into one comparator. Every condition sits on exactly one
    # plate, so that reintroduces the confound the whole analysis is built to avoid: control
    # means run 0.09615 / 0.09803 / 0.09968 / 0.10525 on od600_t2, a 0.0091 spread against a
    # largest treatment effect of 0.0192. A review caught that the "confirmatory" result was
    # not the plate-controlled estimand this project requires everywhere else.
    #
    # Each plate is its own Dunnett family (exact many-to-one against ITS OWN controls), and
    # the p-values are then Bonferroni-adjusted by the number of plates so the reported
    # figure is family-wise over the whole design rather than within one plate.
    if plate_col is not None and plate_col in wells.columns:
        plates = sorted(wells[plate_col].dropna().unique())
        if len(plates) > 1:
            frames = []
            for plate in plates:
                sub = wells[wells[plate_col] == plate]
                if sub[sub[condition_col] == control_id][value_col].dropna().size < 2:
                    continue
                part = dunnett_vs_control(sub, value_col, control_id, condition_col,
                                          alpha, plate_col=None)
                part[plate_col] = plate
                part["dunnett_p_within_plate"] = part["dunnett_p_fwer"]
                part["dunnett_p_fwer"] = (part["dunnett_p_fwer"] * len(plates)).clip(upper=1.0)
                part["reject_at_alpha"] = part["dunnett_p_fwer"] < alpha
                frames.append(part)
            out = pd.concat(frames, ignore_index=True)
            return out.sort_values("dunnett_p_fwer").reset_index(drop=True)

    control = wells.loc[wells[condition_col] == control_id, value_col].dropna().to_numpy(float)
    if control.size < 2:
        raise ValueError(f"control {control_id!r} has < 2 usable wells in {value_col}")

    names, samples = [], []
    for cond, grp in wells[wells[condition_col] != control_id].groupby(condition_col):
        vals = grp[value_col].dropna().to_numpy(float)
        if vals.size >= 2:
            names.append(cond)
            samples.append(vals)

    # SEEDED. scipy's dunnett integrates the multivariate-t null by Monte Carlo, so an
    # unseeded call returns a slightly different p on every run — MPOB_019 moved between
    # 0.001 and 0.002 across consecutive runs, which broke the BYTEWISE replay of the
    # report and would have put a confirmatory p-value in the manuscript that nobody could
    # reproduce. A confirmatory test has to be replayable; this makes the activity
    # SEEDED_STOCHASTIC rather than genuinely nondeterministic.
    res = _dunnett(*samples, control=control, alternative="two-sided",
                   rng=np.random.default_rng(DUNNETT_SEED))
    return pd.DataFrame(
        {
            "Condition_ID": names,
            "n": [s.size for s in samples],
            "mean": [float(s.mean()) for s in samples],
            "delta_vs_control": [float(s.mean() - control.mean()) for s in samples],
            "dunnett_statistic": res.statistic,
            "dunnett_p_fwer": res.pvalue,
            "reject_at_alpha": res.pvalue < alpha,
        }
    ).sort_values("dunnett_p_fwer").reset_index(drop=True)


def variance_homogeneity(
    wells: pd.DataFrame,
    value_col: str,
    group_col: str = "Condition_ID",
    min_n: int = 3,
) -> dict[str, float]:
    """Levene's test — the assumption Dunnett rests on, reported rather than presumed."""
    from scipy.stats import levene

    groups = [
        g[value_col].dropna().to_numpy(float)
        for _, g in wells.groupby(group_col)
        if g[value_col].notna().sum() >= min_n
    ]
    if len(groups) < 2:
        return {"statistic": float("nan"), "p_value": float("nan"), "k_groups": len(groups)}
    stat, p = levene(*groups)
    return {"statistic": float(stat), "p_value": float(p), "k_groups": len(groups)}
