"""Build the manuscript table: media ranking under every available growth measure.

Closes the SENSITIVITY PANEL half of `gap:metric_heterogeneity_across_layers`, and
supplies the DISCLOSURE half with a table in which no number appears without its
wavelength, its evidence class and its elapsed time.

The problem this exists to expose: four layers of the analysis rank media on different
summaries of the same kinetic data, and the manuscript never says which one it used.
The Pareto/Monte-Carlo layers take a single read; the v16 recommendation layer uses
full-kinetic peak, integral and rate; ART trains on AUC_740 alone; the 48-well check
uses peak and endpoint of a 600 nm trace. MPOB_058 is 2nd by AUC_740, +7.5% on 48-well
peak, and −36% on 48-well endpoint. "Which medium won" has had an unstated answer.

Every wavelength and elapsed time in the output is read from the tracked modality
registry (`schema/measurement_modalities.yaml`), never hardcoded here — so if the bench
corrects round 1, this table corrects with it.

Run::

    just metric-sensitivity
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from microgrowagents.analysis.metric_sensitivity import (  # noqa: E402
    CRITERION_WEIGHTS,
    concordance_by_universe,
    tier_robustness,
    MetricSpec,
    principledness,
    rank_concordance,
    rank_conditions,
    top_k_overlap,
    within_plate_contrast,
    PRIMARY_ENDPOINT,
    PRIMARY_ALPHA,
    dunnett_vs_control,
    variance_homogeneity,
)
from microgrowagents.provenance.modality import load_registry  # noqa: E402

CONTROL = "ctrl_media"

PER_WELL_BIOLOG = REPO_ROOT / "outputs/round2_kinetic_fits/per_well_gompertz_740nm.tsv"
PER_WELL_SECONDARY = REPO_ROOT / "outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv"
CONDITION_ART = REPO_ROOT / "outputs/round3_recommendations/art_dbtl3/input1.csv"
SAME_WELL = (
    REPO_ROOT
    / "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
    "_experimental_analysis_absolute"
    / "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_processed_data_absolute.tsv"
)
VALIDATION_48 = REPO_ROOT / "outputs/round2_48well_validation/validation_vs_control.csv"

#: A TRACKED record of the headline values, at the repo root because outputs/ is
#: gitignored. Issue #91: the table is manuscript-facing but nothing versioned verified
#: it, so a fresh checkout could not tell whether the quoted numbers were still the
#: numbers, and a silent change would look like no change.
#:
#: The ReplaySpec on act:r2_metric_sensitivity proves the table REGENERATES bytewise from
#: recorded inputs, which is stronger — but it needs the local data. This file needs
#: nothing, so it is what a reviewer on a clean clone can actually check a manuscript
#: claim against.
BASELINE = REPO_ROOT / "metric_sensitivity_baseline.json"

#: The sibling module that holds the report's author-facing section (#1778). The public
#: tree leaves that file out, so nothing here may depend on it being present.
AUTHOR_NOTES_MODULE = "metric_sensitivity_author_notes"
AUTHOR_NOTES_FILE = Path(__file__).with_name(f"{AUTHOR_NOTES_MODULE}.py")

#: Every measure available for ranking round-2 media, with the facts the rubric scores.
#: `plate_controlled` records whether we can compute a within-plate contrast for it —
#: which depends on whether per-well data survives, not on the metric's merit.
SPECS: list[MetricSpec] = [
    MetricSpec(
        key="auc_740", label="AUC above baseline (integral)",
        source="per_well_gompertz_740nm.tsv",
        column="AUC_above_baseline", higher_is_better=True,
        modality_id="mod:r2_growth_740",
        elapsed_time="full kinetic, 0–47.7 h", kinetic_coverage="full",
        plate_controlled=True, has_replicate_sigma=True, endpoint_free=True,
        note="Within-well baseline-subtracted integral — each well minus its OWN FIRST "
             "READ — and the same quantity the ART model trains on. It is NOT blank "
             "correction: no blank-well trace is subtracted anywhere. Earlier drafts of "
             "this table called it blank-corrected, which was wrong. "
             "CORRECTED after review of PR #88, which found this ranking on the RAW `AUC` "
             "column: that integrates unblanked OD and is dominated by the starting "
             "baseline. The raw version found 3 significant conditions and 0 positive; "
             "this finds 32 and 18, matching the counts already recorded in the "
             "manuscript notes, and MPOB_008/MPOB_058 swap 1st and 2nd.",
    ),
    MetricSpec(
        key="max_slope_740", label="max slope (OD/h)",
        source="per_well_gompertz_740nm.tsv",
        column="mu_max", higher_is_better=True, modality_id="mod:r2_growth_740",
        elapsed_time="full kinetic, 0–47.7 h", kinetic_coverage="full",
        plate_controlled=True, has_replicate_sigma=True, endpoint_free=True,
        requires_good_fit=True,
        note="Maximum ABSOLUTE slope of the Gompertz fit, units OD/h. Previously labelled "
             "'mu_max (rate)' / 'maximum specific growth rate', which was false: a "
             "specific rate is this divided by the biomass at which it was measured, and "
             "this column sits ~40x below the collaborator's own estimate for the same "
             "wells. Renamed rather than dropped — the quantity is real, only its name "
             "was wrong.",
    ),
    MetricSpec(
        key="amplitude_740", label="amplitude (fitted peak)",
        source="per_well_gompertz_740nm.tsv", column="A", higher_is_better=True,
        modality_id="mod:r2_growth_740", elapsed_time="full kinetic, 0–47.7 h",
        kinetic_coverage="peak", plate_controlled=True, has_replicate_sigma=True,
        endpoint_free=True, requires_good_fit=True,
        note="Gompertz asymptotic increase — the fitted peak. A FITTED parameter, so "
             "wells whose fit does not describe the data are excluded (see "
             "requires_good_fit).",
    ),
    MetricSpec(
        key="auc_740_art", label="AUC (integral, ART input)", source="art_dbtl3/input1.csv",
        column="AUC_740_mean", higher_is_better=True, modality_id="mod:r2_growth_740",
        elapsed_time="full kinetic, 0–47.7 h", kinetic_coverage="full",
        plate_controlled=False, has_replicate_sigma=True, endpoint_free=True,
        note="The condition-level number the ART model trains on. RETRACTED CLAIM: this "
             "entry previously said it 'disagrees on the winner' with the per-well "
             "integral above — two quantities both called AUC_740 ranking MPOB_058 2nd "
             "and 1st. That was not heterogeneity, it was our own error: the per-well "
             "column being compared was the RAW integral. Against the within-well baseline-subtracted "
             "one, this column agrees to 5e-4 with Spearman 1.0. It is kept in the table "
             "because it is genuinely a distinct artifact — condition-level, so no "
             "within-plate contrast is possible — not because the two disagree.",
    ),
    MetricSpec(
        key="max_delta_740", label="max delta (raw peak)", source="art_dbtl3/input1.csv",
        column="max_delta_740_mean", higher_is_better=True,
        modality_id="mod:r2_growth_740", elapsed_time="full kinetic, 0–47.7 h",
        kinetic_coverage="peak", plate_controlled=False, has_replicate_sigma=True,
        endpoint_free=True,
        note="Condition-level only — no per-well values survive, so no within-plate "
             "contrast is possible. One of the metrics the v16 layer ranks on.",
    ),
    MetricSpec(
        key="auc_590", label="AUC 590 (2nd biomass wavelength)", source="art_dbtl3/input1.csv",
        column="AUC_590_mean", higher_is_better=True, modality_id="mod:r2_od_590",
        elapsed_time="full kinetic, 0–47.7 h", kinetic_coverage="full",
        plate_controlled=False, has_replicate_sigma=True, endpoint_free=True,
        note="A SECOND biomass OD wavelength (590 nm), NOT a redox/metabolic-activity "
             "readout — the owner confirmed standard plates with no tetrazolium dye (#263). "
             "Included to show how the growth-wavelength choice (590 vs 740 nm) shifts "
             "the ranking.",
    ),
    MetricSpec(
        key="od600_t2", label="OD600 single read @ 6 h", source="samewell processed",
        column="OD600_t2_absolute", higher_is_better=True,
        modality_id="mod:r2_arsenazo_od600", elapsed_time="single read, 6 h",
        kinetic_coverage="single_read", plate_controlled=True, has_replicate_sigma=True,
        endpoint_free=False,
        note="THE MANUSCRIPT'S REPORTED ENDPOINT after the 2026-07-29 decision.",
    ),
    MetricSpec(
        key="od600_t3", label="OD600 single read @ 9 h", source="samewell processed",
        column="OD600_t3_absolute", higher_is_better=True,
        modality_id="mod:r2_arsenazo_od600", elapsed_time="single read, 9 h",
        kinetic_coverage="single_read", plate_controlled=True, has_replicate_sigma=True,
        endpoint_free=False,
        note="No paired abiotic control exists at t3, which is why t2 is the convention.",
    ),
    MetricSpec(
        key="od600_incr", label="OD600 increment 3→6 h", source="samewell processed",
        column="__increment__", higher_is_better=True,
        modality_id="mod:r2_arsenazo_od600", elapsed_time="two reads, 3 h and 6 h",
        kinetic_coverage="increment", plate_controlled=True, has_replicate_sigma=True,
        endpoint_free=False,
        note="The definition the round-2 data README recommends. No condition is "
             "MC-stable under it.",
    ),
]

#: 48-well orthogonal-format check. Only ~6 conditions, so it cannot rank the field —
#: but it is where the disagreement is sharpest, and three different "peak" estimators
#: on the same source culture (split into two preparations) do not even agree on the
#: sign for MPOB_058.
VALIDATION_METRICS = [
    ("v48_peak_robust", "48-well peak (robust)", "od_peak_robust", "peak"),
    ("v48_peak_raw", "48-well peak (raw)", "od_peak_raw", "peak"),
    # ADDED after review of PR #88. Omitting this was a selective omission: the original
    # validation analysis states that the raw control peak contains an offending spike
    # and computes this correction for exactly that reason. Leaving it out let the raw
    # estimator's -8.0% stand unopposed and made the peak-estimator "sign disagreement"
    # look larger than the evidence supports.
    ("v48_peak_outlier_dropped", "48-well peak (outlier dropped)",
     "od_peak_raw_outlier_dropped", "peak"),
    ("v48_endpoint", "48-well endpoint", "od_final", "single_read"),
    ("v48_auc", "48-well AUC", "auc", "full"),
]


def per_well_conditions(per_well: pd.DataFrame) -> list[str]:
    """The designed field — every condition except the control."""
    return sorted(set(per_well["Condition_ID"]) - {CONTROL})


def load_per_well() -> pd.DataFrame:
    return pd.read_csv(PER_WELL_BIOLOG, sep="\t")


def fitted_parameter_inputs(per_well: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Apply the well gate and count losses at the two-replicate condition gate.

    These counts describe the fit filter, before the contrast checks usable values
    and controls on each plate. The surface generator instead needs only one well.
    """
    before = per_well.groupby("Condition_ID").size()
    fitted = per_well[per_well["fit_quality_ok"].astype(bool)]
    after = fitted.groupby("Condition_ID").size()
    lost = set(before[before >= 2].index) - set(after[after >= 2].index)
    return fitted, len(per_well) - len(fitted), len(lost)


def fit_quality_report(table: pd.DataFrame, fit_tables: dict[float, pd.DataFrame]) -> list[str]:
    """Describe each channel's fit coverage separately from the ranked measures."""
    lines = [
        "**Fit-quality coverage, by wavelength.** Fitted parameters use only wells",
        "with `fit_quality_ok`; measured integrals retain every well. A surface mean",
        "needs at least one accepted well. The sensitivity contrast needs at least two",
        "condition wells and two usable control wells on the same plate.",
        "",
        "The channel diagnostics below count conditions falling below two accepted",
        "wells. They do not introduce additional fitted-parameter rankings; the",
        "condition-level ART-input AUC remains ungated.",
        "",
        "| Wavelength (nm) | Rejected / total wells | Conditions below replicate gate |",
        "|---:|---:|---:|",
    ]
    details = []
    for wavelength, wells in sorted(fit_tables.items()):
        fitted, dropped_wells, dropped_conditions = fitted_parameter_inputs(wells)
        lines.append(f"| {wavelength:g} | {dropped_wells} / {len(wells)} | {dropped_conditions} |")
        total = wells.groupby("Condition_ID").size()
        retained = fitted.groupby("Condition_ID").size().reindex(total.index, fill_value=0)
        rejected = total - retained
        counts = "; ".join(
            f"{condition}: {int(rejected[condition])} / {int(total[condition])}"
            for condition in total.index if rejected[condition] > 0
        )
        details.append(f"- {wavelength:g} nm, rejected / total by condition: {counts or 'none'}.")
    lines.extend(["", *details, "", "Exclusions in the measures actually ranked:", "",
                  "| Measure | Wavelength (nm) | Fitted parameter? | Wells dropped | Conditions dropped |",
                  "|---|---:|---|---:|---:|"])
    for _, row in table.iterrows():
        if not row["requires_good_fit"] and row["wells_dropped_poor_fit"] == 0:
            continue
        lines.append(
            f"| {row['label']} | {row['wavelength_nm']:g} | "
            f"{'yes' if row['requires_good_fit'] else 'no'} | "
            f"{int(row['wells_dropped_poor_fit'])} | {int(row['conditions_dropped_poor_fit'])} |"
        )
    return [*lines, ""]


def load_same_well() -> pd.DataFrame:
    d = pd.read_csv(SAME_WELL, sep="\t")
    d["__increment__"] = d["OD600_t2_absolute"] - d["OD600_t1_absolute"]
    return d


def load_condition_level() -> pd.DataFrame:
    d = pd.read_csv(CONDITION_ART)
    return d.rename(columns={"condition": "Condition_ID"})


def build(out_dir: Path, top_k: int, write_baseline: bool = False) -> None:
    registry = load_registry()
    # Local copy: the 48-well specs are appended below, and mutating the module-level
    # SPECS would make a second call in the same process duplicate every one of them.
    specs = list(SPECS)
    per_well = load_per_well()
    fit_tables: dict[float, pd.DataFrame] = {}
    for modality_id, wells in (
        ("mod:r2_growth_740", per_well),
        ("mod:r2_od_590", pd.read_csv(PER_WELL_SECONDARY, sep="\t")),
    ):
        wavelength = registry.get(modality_id).wavelength_nm
        if wavelength is None:
            raise ValueError(f"Fit coverage requires a wavelength for {modality_id}")
        fit_tables[wavelength] = wells
    same_well = load_same_well()
    cond_level = load_condition_level()

    n_field = len(set(per_well_conditions(per_well)))
    values: dict[str, pd.Series] = {}
    contrasts: list[pd.DataFrame] = []
    rows: list[dict] = []

    for spec in specs:
        mod = registry.get(spec.modality_id)
        ev = mod.wavelength_evidence
        ev_class = ev.evidence_class if ev else None

        dropped_wells = dropped_conditions = 0
        if spec.source.startswith("per_well"):
            wells = per_well
            if spec.requires_good_fit:
                wells, dropped_wells, dropped_conditions = fitted_parameter_inputs(wells)
        elif spec.source.startswith("samewell"):
            wells = same_well
        else:
            wells = None

        if wells is not None:
            ct = within_plate_contrast(wells, value_col=spec.column, control_id=CONTROL)
            ct.insert(0, "metric", spec.key)
            contrasts.append(ct)
            # Rank on the PLATE-CONTROLLED statistic — the only unconfounded one.
            series = ct.set_index("Condition_ID")["delta_vs_plate_control"]
            n_sig = int((ct["q_value"] < 0.10).sum())
            n_sig_up = int(((ct["q_value"] < 0.10) & (ct["delta_vs_plate_control"] > 0)).sum())
        else:
            d = cond_level[cond_level["Condition_ID"] != CONTROL]
            series = d.set_index("Condition_ID")[spec.column]
            n_sig = n_sig_up = -1  # not computable without per-well data

        values[spec.key] = series
        coverage = float(series.notna().sum()) / n_field if n_field else 0.0
        p = principledness(spec, ev_class, field_coverage=coverage)
        rows.append({
            "metric": spec.key,
            "label": spec.label,
            "quantity": mod.quantity,
            "wavelength_nm": mod.wavelength_nm,
            "wavelength_evidence": ev_class or "—",
            "wavelength_phrase": mod.describe_wavelength(),
            "elapsed_time": spec.elapsed_time,
            "kinetic_coverage": spec.kinetic_coverage,
            "plate_controlled": spec.plate_controlled,
            "endpoint_free": spec.endpoint_free,
            "n_conditions": int(series.notna().sum()),
            "field_coverage": round(coverage, 3),
            "redundant_with": spec.redundant_with or "",
            "requires_good_fit": spec.requires_good_fit,
            "wells_dropped_poor_fit": dropped_wells,
            "conditions_dropped_poor_fit": dropped_conditions,
            "role": "PRIMARY" if spec.key == PRIMARY_ENDPOINT else "exploratory",
            "n_sig_q10": n_sig,
            "n_sig_q10_positive": n_sig_up,
            "principledness_score": round(p.score, 2),
            "tier": p.tier,
            "source": spec.source,
            "note": spec.note,
            **{f"crit_{k}": round(v, 2) for k, v in p.criteria.items()},
        })

    # The 48-well orthogonal check. A different cultivation format (shaken, 48-well)
    # measured on ~6 conditions, so it ranks a subset — included because it is where the
    # layers disagree hardest and because its own three peak estimators disagree.
    v48 = pd.read_csv(VALIDATION_48)
    for key, label, metric_name, kinetic_kind in VALIDATION_METRICS:
        sub = v48[v48["metric"] == metric_name]
        if sub.empty:
            continue
        series = sub.set_index("condition")["percent_change"]
        values[key] = series
        spec = MetricSpec(
            key=key, label=label, source="validation_vs_control.csv",
            column=metric_name, higher_is_better=True,
            modality_id="mod:r2_validation_48well",
            elapsed_time="full kinetic, 145 reads over ~48 h (20-min cycle, 30 C)",
            kinetic_coverage=kinetic_kind, plate_controlled=True,
            has_replicate_sigma=True, endpoint_free=(kinetic_kind == "full"),
            note="Percent change vs control, already plate-internal. Covers only "
                 f"{series.notna().sum()} conditions, so it validates rather than ranks.",
        )
        mod = registry.get(spec.modality_id)
        ev = mod.wavelength_evidence
        cov48 = float(series.notna().sum()) / n_field if n_field else 0.0
        p = principledness(spec, ev.evidence_class if ev else None, field_coverage=cov48)
        rows.append({
            "metric": key, "label": label, "quantity": mod.quantity,
            "wavelength_nm": mod.wavelength_nm,
            "wavelength_evidence": (ev.evidence_class if ev else "—"),
            "wavelength_phrase": mod.describe_wavelength(),
            "elapsed_time": spec.elapsed_time, "kinetic_coverage": kinetic_kind,
            "plate_controlled": True, "endpoint_free": spec.endpoint_free,
            "n_conditions": int(series.notna().sum()),
            "field_coverage": round(cov48, 3),
            "redundant_with": "", "role": "exploratory", "n_sig_q10": -1,
            "n_sig_q10_positive": -1,
            # Explicit zeros, not absent keys. Leaving them out made these rows read NaN,
            # which is indistinguishable from "not measured" when the true answer is
            # "no Gompertz fit is involved, so nothing could be dropped".
            "requires_good_fit": False,
            "wells_dropped_poor_fit": 0,
            "conditions_dropped_poor_fit": 0,
            "principledness_score": round(p.score, 2), "tier": p.tier,
            "source": spec.source, "note": spec.note,
            **{f"crit_{k}": round(v, 2) for k, v in p.criteria.items()},
        })
        specs.append(spec)

    # An uncontrolled version of the strongest metric. Uses AUC_above_baseline, the SAME
    # quantity the controlled metric uses, so the only thing that differs is the plate
    # contrast. It grouped raw `AUC` until a review of PR #95 pointed out that this varied
    # the metric definition as well, which meant it could not demonstrate what dropping the
    # plate control does — the one thing it exists to show., to evidence the rubric's heaviest
    # weight rather than merely assert it.
    pooled = (
        per_well[per_well.Condition_ID != CONTROL]
        .groupby("Condition_ID")["AUC_above_baseline"].mean()
    )
    values["auc_740_POOLED"] = pooled

    ranks = pd.DataFrame(
        {k: rank_conditions(v, next((sp.higher_is_better for sp in specs if sp.key == k), True))
         for k, v in values.items()}
    )

    tau = rank_concordance(ranks)
    jac = top_k_overlap(ranks, k=top_k)
    table = pd.DataFrame(rows).sort_values("principledness_score", ascending=False)

    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_dir / "metric_definitions.tsv", sep="\t", index=False)
    ranks.to_csv(out_dir / "condition_ranks_by_metric.tsv", sep="\t")
    tau.to_csv(out_dir / "kendall_concordance.tsv", sep="\t")
    jac.to_csv(out_dir / f"top{top_k}_jaccard.tsv", sep="\t")
    if contrasts:
        pd.concat(contrasts, ignore_index=True).to_csv(
            out_dir / "within_plate_contrasts.tsv", sep="\t", index=False
        )

    if write_baseline:
        # Opt-in, because this is the one write outside `out_dir` — a TRACKED file at the
        # repo root. The replay command omits the flag, so a replay cannot leave a tracked
        # file modified while reporting the working tree restored.
        _write_baseline(table, tau, jac, ranks, uni_summary=concordance_by_universe(ranks))
    _plot(tau, ranks, out_dir, top_k)
    _report(table, tau, jac, ranks, out_dir, top_k, values, same_well=same_well,
            fit_tables=fit_tables)
    print(f"  {len(table)} measures ranked over {ranks.shape[0]} conditions")
    print(f"  -> {out_dir}")


def _write_baseline(table, tau, jac, ranks, uni_summary) -> None:
    """Write the tracked headline record. Drift shows up as a diff in a committed file."""
    import json

    def med(m):
        v = [m.iat[i, j] for i in range(len(m)) for j in range(i + 1, len(m))
             if pd.notna(m.iat[i, j])]
        return round(float(pd.Series(v).median()), 6) if v else None

    doc = {
        "_comment": (
            "Tracked headline values for outputs/round2_metric_sensitivity/. Regenerate "
            "with `just metric-sensitivity`; a diff here means a manuscript-facing number "
            "moved. See issue #91."
        ),
        "n_measures": int(len(table)),
        "n_conditions_ranked": int(ranks.shape[0]),
        "median_kendall_tau_pooled": med(tau),
        "median_top5_jaccard_pooled": med(jac),
        # Rounded to 6 dp. A tracked baseline holding 17 significant digits produces
        # diffs from last-bit floating-point differences between platforms, which trains
        # a reviewer to ignore the diff — the opposite of what this file is for.
        "concordance_by_universe": {
            name: {
                k: (round(v, 6) if isinstance(v, float) else v) for k, v in vals.items()
            }
            for name, vals in uni_summary.items()
        },
        "tiers": {r["metric"]: r["tier"].split(" — ")[0] for _, r in table.iterrows()},
        "principledness_score": {
            r["metric"]: float(r["principledness_score"]) for _, r in table.iterrows()
        },
        "wells_dropped_poor_fit": {
            r["metric"]: int(r["wells_dropped_poor_fit"]) for _, r in table.iterrows()
        },
        "mpob_058_rank": {
            m: (None if pd.isna(ranks[m].get("MPOB_058")) else int(ranks[m]["MPOB_058"]))
            for m in ranks.columns
        },
        "top5_by_metric": {
            m: sorted(ranks[m].dropna().nsmallest(5).index) for m in ranks.columns
        },
    }
    BASELINE.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")


def _plot(tau: pd.DataFrame, ranks: pd.DataFrame, out_dir: Path, top_k: int) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.5))
    im = axes[0].imshow(tau.to_numpy(), vmin=-1, vmax=1, cmap="RdBu_r")
    axes[0].set_xticks(range(len(tau)), tau.columns, rotation=90, fontsize=7)
    axes[0].set_yticks(range(len(tau)), tau.index, fontsize=7)
    axes[0].set_title("Rank concordance (Kendall tau)\nblue = agree, red = disagree", fontsize=9)
    for i in range(len(tau)):
        for j in range(len(tau)):
            v = tau.iat[i, j]
            if pd.notna(v):
                axes[0].text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=5.5)
    fig.colorbar(im, ax=axes[0], fraction=0.046)

    sub = ranks.loc[ranks.min(axis=1).nsmallest(12).index]
    axes[1].imshow(sub.to_numpy(), cmap="viridis_r", aspect="auto")
    axes[1].set_xticks(range(sub.shape[1]), sub.columns, rotation=90, fontsize=7)
    axes[1].set_yticks(range(sub.shape[0]), sub.index, fontsize=7)
    axes[1].set_title(
        f"Rank of the 12 conditions reaching any measure's top {top_k}\n"
        "a horizontal band = agreement; a scattered row = metric-dependent",
        fontsize=9,
    )
    for i in range(sub.shape[0]):
        for j in range(sub.shape[1]):
            v = sub.iat[i, j]
            if pd.notna(v):
                axes[1].text(j, i, f"{int(v)}", ha="center", va="center",
                             fontsize=5.5, color="white")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"metric_sensitivity.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def author_notes_lines() -> list[str] | None:
    """Return the report's author-facing section, or None when its file is not in this tree."""
    # Loaded here, when a report is written, and not at the top of the file: the public
    # tree leaves the module out (#1778), and this script must still load and run there.
    # Absence means that the sibling file is absent, and nothing else (#1811).
    if not AUTHOR_NOTES_FILE.is_file():
        print("  author-facing section left out of the report: "
              f"{AUTHOR_NOTES_MODULE} is not part of this tree")
        return None
    # The module's name is bare when this file runs as a script and carries the package
    # when this file is imported as `scripts.<name>`.
    name = f"{__package__}.{AUTHOR_NOTES_MODULE}" if __package__ else AUTHOR_NOTES_MODULE
    try:
        module = importlib.import_module(name)
    except ModuleNotFoundError as missing:
        # A missing dependency inside the module, or any other failure, must stop the run.
        if missing.name != name:
            raise
        # The file is here but has no importable name, as when this script was loaded by
        # its path. Load the sibling by its path too; the section is not dropped.
        spec = importlib.util.spec_from_file_location(AUTHOR_NOTES_MODULE, AUTHOR_NOTES_FILE)
        if spec is None or spec.loader is None:
            raise
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    lines: list[str] = module.author_notes_lines()
    return lines


def _report(
    table: pd.DataFrame, tau: pd.DataFrame, jac: pd.DataFrame,
    ranks: pd.DataFrame, out_dir: Path, top_k: int,
    values: dict[str, pd.Series] | None = None,
    same_well: pd.DataFrame | None = None,
    *, fit_tables: dict[float, pd.DataFrame],
) -> None:
    lines: list[str] = []
    A = lines.append
    A("# Media ranking under every available growth measure")
    A("")
    A("Generated by `scripts/build_metric_sensitivity_table.py`. Wavelengths, evidence")
    A("classes and elapsed times are read from the tracked modality registry")
    A("(`src/microgrowagents/schema/measurement_modalities.yaml`) — none is hardcoded")
    A("here, so a bench correction propagates into this table without editing it.")
    A("")
    # ---- Primary endpoint (issue #90) -------------------------------------------
    # Named BEFORE the table, because a reader who meets fourteen measures first will
    # have formed an impression by the time they are told which one carries weight.
    primary_spec = next((sp for sp in SPECS if sp.key == PRIMARY_ENDPOINT), None)
    A("## The primary endpoint, and why the rest are exploratory")
    A("")
    A(f"**Confirmatory claims are made on `{PRIMARY_ENDPOINT}` and on nothing else.** "
      "Confirmed by the authors 2026-07-31.")
    A("")
    A("**Why this one.** t1 and t2 both carry paired abiotic controls; t2 is chosen "
      "because t1 is unequilibrated. (Corrected 2026-08-03 — this said t2 was the only "
      "paired timepoint.) It is")
    A("the only one where chemistry and biology can be separated on the Nd axis. That is a")
    A("chemistry-attribution argument, and it is the whole of the argument.")
    A("")
    A("**What it is not — and this matters more than the choice itself.** It is *not* a")
    A("growth endpoint. On the only dataset that is both a cell-density wavelength and long")
    A("enough to reach stationary phase (the 48-well check, 145 points over 48.3 h) the")
    A("median condition peaks at **31.0 h** and has completed **25%** of its growth by 6 h.")
    A("On the reported axis itself, **69 of 70 conditions are still rising at the last")
    A("timepoint taken**. So `od600_t2` must never be described as a final OD, a maximum, or")
    A("a growth endpoint; it is an early-exponential read chosen for what it lets us")
    A("attribute, not for where it sits on the curve. Evidence: `just endpoint-evidence`.")
    A("")
    A("A consequence worth carrying: at 6 h the ranking has not settled. In the 48-well")
    A("data `ctrl_media` ranks 6th of 7 at 6 h and 3rd at peak. With seven conditions that")
    A("is underpowered (Spearman rho = +0.643, p = 0.119), so it does not show the early")
    A("ranking is wrong — it shows the data does not establish that it is right.")
    A("")

    if primary_spec is not None and same_well is not None:
        lev_plate = variance_homogeneity(
            same_well[same_well["Condition_ID"] == CONTROL],
            value_col=primary_spec.column, group_col="Plate")
        lev_cond = variance_homogeneity(same_well, value_col=primary_spec.column)
        dun = dunnett_vs_control(same_well, value_col=primary_spec.column, control_id=CONTROL,
                                 alpha=PRIMARY_ALPHA)
        n_rej = int(dun["reject_at_alpha"].sum())
        n_up = int((dun["reject_at_alpha"] & (dun["delta_vs_control"] > 0)).sum())
        dun.to_csv(out_dir / "primary_endpoint_dunnett.tsv", sep="\t", index=False)

        A("### Confirmatory test on the primary endpoint: Dunnett, not BH")
        A("")
        A("Benjamini-Hochberg controls the false discovery rate, which is the right")
        A("instrument for scanning many endpoints and the wrong one for a confirmatory")
        A("claim. This design is exactly many-to-one — every condition against one shared")
        A("control — which is what **Dunnett** controls the family-wise error rate for.")
        A("")
        A("**It is PLATE-LOCAL.** Each plate is its own Dunnett family, compared against its")
        A("own control wells, with p-values Bonferroni-adjusted across the four plates so the")
        A("reported figure is family-wise over the whole design. The first version pooled all")
        A("16 control wells into one comparator, which reintroduced the confound this project")
        A("avoids everywhere else — control means run 0.09615 / 0.09803 / 0.09968 / 0.10525,")
        A("a 0.0091 spread against a largest treatment effect of 0.0192. Correcting it moved")
        A("the count from 37/2-upward to 33/4-upward.")
        A("")
        A("**Its assumption was checked, not assumed.** Dunnett presumes a common variance:")
        A(f"- across plates, control wells only: Levene p = **{lev_plate['p_value']:.3f}**")
        A(f"- across all {lev_cond['k_groups']} conditions: Levene p = **{lev_cond['p_value']:.3f}**")
        A("")
        A("Neither rejects, so Dunnett is defensible here. It is **not** adopted on the Nd")
        A("axis, where the same test does reject (p = 0.039 across plates, p = 0.0069 across")
        A("conditions); that axis keeps plate-local variance and BH. Using one test")
        A("everywhere for symmetry would have meant applying it where its assumption fails.")
        A("")
        A(f"**Result at FWER alpha = {PRIMARY_ALPHA}: {n_rej} of {len(dun)} conditions differ "
          f"from their OWN PLATE's control, and only {n_up} of them upward.** "
          f"{int((dun['reject_at_alpha'] & (dun['delta_vs_control'] < 0)).sum())} are "
          f"significantly WORSE than the baseline medium and "
          f"{int((~dun['reject_at_alpha']).sum())} are not distinguishable from it. "
          "Full table: `primary_endpoint_dunnett.tsv`.")
        A("")
        winners_up = list(dun.loc[dun["reject_at_alpha"] & (dun["delta_vs_control"] > 0),
                                  "Condition_ID"])
        A(f"The conditions that beat the control: **{', '.join(winners_up) or 'none'}**.")
        A("")
        # How the PUBLISHED Pareto set fares under the confirmatory test. This is the
        # reason for having a primary endpoint at all — an exploratory frontier and a
        # confirmatory test can disagree, and if they do, the reader should be told by us.
        published = ["MPOB_008", "MPOB_019", "MPOB_020", "MPOB_022",
                     "MPOB_024", "MPOB_035", "MPOB_058", "MPOB_066"]
        idx = dun.set_index("Condition_ID")
        rows = [(c, idx.loc[c]) for c in published if c in idx.index]
        if rows:
            A("**The eight published Pareto winners, under the confirmatory test.** The")
            A("frontier is a deterministic geometric construction on condition means; this")
            A("is a test against the shared control with family-wise error control. They")
            A("answer different questions and here they disagree, which is worth stating")
            A("plainly rather than leaving for a reader to discover:")
            A("")
            A("| Condition | delta vs control | Dunnett p (FWER) | verdict |")
            A("|---|---:|---:|---|")
            for c, r in rows:
                if r["reject_at_alpha"]:
                    verdict = "**above control**" if r["delta_vs_control"] > 0 else "**WORSE than control**"
                else:
                    verdict = "not distinguishable"
                A(f"| {c} | {r['delta_vs_control']:+.4f} | {r['dunnett_p_fwer']:.3f} | {verdict} |")
            A("")
            n_worse = sum(1 for _, r in rows if r["reject_at_alpha"] and r["delta_vs_control"] < 0)
            n_ok = sum(1 for _, r in rows if r["reject_at_alpha"] and r["delta_vs_control"] > 0)
            A(f"So of the eight, **{n_ok} beat the control and {n_worse} are significantly "
              f"worse than it** on the endpoint the authors nominated for confirmatory use. "
              "That does not retract the frontier — a Pareto set trades growth against Nd and "
              "is not a claim that each member out-grows the baseline. It does mean the "
              "frontier must not be described as a set of media that grow better.")
            A("")

    A("**Every other measure below is exploratory.** Their `q < 0.10` counts are BH-")
    A("corrected within each measure and are not corrected across measures, so a reader")
    A("scanning fourteen columns for significance is running an uncontrolled procedure by")
    A("construction. Those counts are hypothesis-generating; they are not claims.")
    A("")
    A("## Table — the measures, and how far each can be trusted")
    A("")
    A("| Measure | Role | Quantity | Wavelength (evidence) | Elapsed time | Kinetic use | "
      "Plate-ctrl | Conditions | Score | Tier |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for _, r in table.iterrows():
        red = f" *(= {r['redundant_with']})*" if r.get("redundant_with") else ""
        role = "**PRIMARY**" if r["role"] == "PRIMARY" else "exploratory"
        A(f"| {r['label']}{red} | {role} | {r['quantity']} | {r['wavelength_phrase']} | "
          f"{r['elapsed_time']} | {r['kinetic_coverage']} | "
          f"{'yes' if r['plate_controlled'] else 'NO'} | {int(r['n_conditions'])} | "
          f"{r['principledness_score']} | {r['tier'].split(' — ')[0]} |")
    A("")
    if table["redundant_with"].astype(str).str.strip().any():
        A("*(= x)* marks a measure that is a monotone transform of another and therefore")
        A("re-presents its evidence rather than adding any — it must not be cited as a")
        A("second, independent confirmation.")
        A("")
    lines.extend(fit_quality_report(table, fit_tables))
    A("**Two metrics were removed from this table on 2026-07-29** after a review of PR #88.")
    A("`doubling_740` was `ln(2)/mu_max`, which is not a doubling time — in the Zwietering")
    A("parameterisation `mu_max` is a maximum slope in OD/h, so the quotient has units of")
    A("h/OD. Its median was 164 h against the collaborator's 4.19 h for the same wells. The")
    A("raw `AUC` integral was replaced by `AUC_above_baseline` for the same class of reason:")
    A("it integrated unblanked OD and so measured the starting inoculum as much as growth.")
    A("")
    A(f"Rubric weights: {CRITERION_WEIGHTS}. The score is the sum of its criteria; the")
    A("per-criterion breakdown is in `metric_definitions.tsv`, so the weighting can be")
    A("argued with rather than taken on trust.")
    A("")
    A("## Does the tiering depend on my choice of weights?")
    A("")
    fracs = {
        r["metric"]: {
            c[5:]: (r[c] / CRITERION_WEIGHTS[c[5:]] if CRITERION_WEIGHTS[c[5:]] else 0.0)
            for c in table.columns if c.startswith("crit_")
        }
        for _, r in table.iterrows()
    }
    weights_only = tier_robustness(fracs)
    rob = tier_robustness(fracs, vary_threshold=(0.70, 0.95), vary_partials=0.20)
    A("> **An earlier version of this section was vacuous**, and a review of PR #88 said so")
    A("> correctly. It varied only the weights. A measure scoring 1.0 on every criterion")
    A("> has score/total = 1.0 under *any* nonnegative weighting, so it cannot fall below")
    A("> a 0.80 threshold even in principle — \"zero drops\" was an algebraic identity")
    A("> reported as evidence, and it applied to exactly the measures being recommended.")
    A("")
    A(f"Weights only (the vacuous test, shown for contrast): "
      f"{len(weights_only['ever_dropped'])} of "
      f"{len(weights_only['baseline_primary'])} baseline members ever drop.")
    A("")
    A(f"Varying all three arbitrary constants — weights in "
      f"[{rob['weight_range'][0]}x, {rob['weight_range'][1]}x], tier threshold in "
      f"[{rob['threshold_range'][0]}, {rob['threshold_range'][1]}], and criterion partial "
      f"scores by +/-{rob['partial_jitter']} — over {rob['draws']} draws:")
    A("")
    A(f"- Baseline PRIMARY set: **{', '.join(rob['baseline_primary']) or 'none'}**")
    A(f"- Of those, ever losing the tier: **{len(rob['ever_dropped'])}** "
      f"({', '.join(rob['ever_dropped']) or 'none'})")
    A(f"- Measures that can JOIN: {', '.join(rob['can_join']) or 'none'}")
    A(f"- The exact set differs from baseline in {rob['changed_draws']} of "
      f"{rob['draws']} draws.")
    A("")
    A("Read the tier as **a direction of preference, not a certified set**: controlled,")
    A("full-kinetic, well-evidenced measures score higher than single reads at an")
    A("attested wavelength, and that ordering is stable. Exactly which measures clear the")
    A("bar depends on constants I chose, so the boundary is not a finding.")
    A("")
    A("## How much do the measures disagree?")
    A("")
    uni = concordance_by_universe(ranks)
    # Counts DERIVED, not asserted. This sentence hardcoded "Eleven measures rank 69
    # conditions and five rank six" — which totalled 16 against an actual 14, and became
    # further wrong once the R2 gate reduced two fitted measures to 66. A review found the
    # manuscript notes corrected while this generator still emitted the old sentence.
    _cov = ranks.drop(
        columns=[c for c in ("auc_740_POOLED",) if c in ranks.columns]
    ).notna().sum()
    _full = sorted({int(v) for v in _cov if v >= 60}, reverse=True)
    _part = sorted({int(v) for v in _cov if v < 60}, reverse=True)
    _desc = ", ".join(
        f"{int((_cov == n).sum())} rank {n}" for n in _full + _part
    )
    A(f"Reported **by candidate universe**, never pooled ({_desc}). Pooling deflates Kendall tau")
    A("(cross-platform pairs have almost nothing to agree on) while inflating top-k")
    A("Jaccard (a six-condition measure's top five is most of its field). The two summary")
    A("numbers move in OPPOSITE directions under mixing, so a single median over all")
    A("pairs cannot support one claim about agreement.")
    A("")
    # Labels DERIVED, not asserted. These read "full field (69 conditions)" and "48-well
    # only (6 conditions)" while the R2 gate had already cut two fitted measures to 66, so
    # the full-field row spans two support sizes. A review found this generator and the
    # provenance activity still claiming one common universe after the manuscript caption
    # had been corrected — the third time on this branch that a coverage repair reached the
    # prose and not the code that generates it.
    _lo, _hi = (min(_full), max(_full)) if _full else (0, 0)
    _full_lbl = (f"full field ({_hi} conditions)" if _lo == _hi
                 else f"full field ({_lo}-{_hi} conditions, mixed support)")
    _part_lbl = f"48-well only ({max(_part)} conditions)" if _part else "48-well only"
    A("| Universe | Pairs | Median Kendall tau | Median top-5 Jaccard |")
    A("|---|---:|---:|---:|")
    for name, label in (("full_field", _full_lbl),
                        ("partial_field", _part_lbl),
                        ("cross_universe", "cross-universe")):
        d = uni[name]
        A(f"| {label} | {d['n_pairs']} | {d['median_tau']:.3f} | "
          f"{d['median_jaccard']:.3f} |")
    A("")
    A("**The full-field row is the one to quote** — it is the only row whose pairs are all")
    A("Biolog-field measures, so a disagreement is about the measures rather than about")
    A("which wells each happened to see.")
    if _lo != _hi:
        A("")
        A(f"It is NOT a single common universe, though: support ranges {_lo}-{_hi}, because the")
        A("R2 >= 0.9 gate drops three conditions from the fitted measures. Kendall tau is")
        A("computed pairwise-complete, which is the right treatment, but the median therefore")
        A("mixes same-support and mixed-support pairs and is not a statement about one fixed")
        A("set of conditions. Same-support alternatives follow below.")
    A("")
    A("`auc_740_POOLED` is a DELIBERATELY CONFOUNDED reference, not a candidate analysis —")
    A("it exists to show what dropping the plate contrast does, and it is EXCLUDED from the")
    A("figures above. Read it as a reference line, not as one of the measures.")
    A("")
    A("It now compares like with like. Until a review of PR #95 it grouped the RAW `AUC`")
    A("column while the controlled metric used `AUC_above_baseline`, so it varied the metric")
    A("definition as well as the plate contrast and could not isolate either. Corrected, the")
    A("result is smaller and more honest: holding the metric fixed, dropping the plate")
    A("contrast gives Kendall tau 0.81 against the controlled ranking and **the same top")
    A("five**. Most of the apparent effect in the earlier version was the raw-versus-")
    A("baseline-subtracted change, not the plate contrast.")
    A("")
    A("That is not an argument for dropping the contrast. Every condition still sits on")
    A("exactly one plate, so the pooled ranking remains confounded by construction; it")
    A("happens to agree here, on this axis, at this endpoint. It did not agree on the Nd")
    A("axis, where the same confound inverted the published result.")
    A("")
    A("### A note on the two non-variation rows")
    A("")
    A("`ctrl_media` is excluded throughout — it is the control every contrast is taken")
    A("against. `MP` is NOT excluded: it is the unmodified base medium, a real comparator")
    A("that the 48-well check measured, and it lands 43% BELOW the control on peak. It")
    A("appears only in the 48-well columns because only that experiment included it.")
    A("")
    A("## Worked example — MPOB_058")
    A("")
    A("The condition where the layers disagree hardest.")
    A("")
    A("Rank alone understates it — among only 6 conditions the 48-well ranks are all 4,")
    A("while the underlying values run from +7.5% to −35.7% on the same wells. The value")
    A("column is therefore the one to read.")
    A("")
    A("| Measure | Rank | Value | of N ranked |")
    A("|---|---|---|---|")
    for m in ranks.columns:
        v = ranks[m].get("MPOB_058")
        raw = (values or {}).get(m, pd.Series(dtype=float)).get("MPOB_058")
        n = int(ranks[m].notna().sum())
        rv = "—" if raw is None or pd.isna(raw) else f"{raw:+.3f}"
        A(f"| {m} | {'—' if pd.isna(v) else int(v)} | {rv} | {n} |")
    A("")
    def _r(metric: str) -> str:
        v = ranks[metric].get("MPOB_058") if metric in ranks else None
        return "—" if v is None or pd.isna(v) else str(int(v))

    A(f"`auc_740` ranks it **{_r('auc_740')}** of 69 while `od600_t2` — the endpoint the")
    A(f"manuscript reports — ranks it **{_r('od600_t2')}**. That contrast is the finding,")
    A("and it survives.")
    A("")
    A("**One earlier claim here is withdrawn.** This section previously said the 48-well")
    A("peak estimators \"disagree on the sign\", citing +7.5% robust against −8.0% raw. With")
    A("the prespecified outlier correction included (+7.9%), two of the three peak")
    A("estimators are positive and the negative one is the estimator the original")
    A("validation analysis flagged as containing a control spike. The real heterogeneity")
    A("here is **peak versus endpoint** (+7.9% against −35.7%), not disagreement among")
    A("peak estimators — and endpoint OD is not a peak estimator, which the earlier")
    A("phrasing implied.")
    notes = author_notes_lines()
    if notes is not None:
        lines.extend(notes)
    (out_dir / "METRIC_SENSITIVITY_REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--output-dir", type=Path,
                    default=REPO_ROOT / "outputs" / "round2_metric_sensitivity")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument(
        "--write-baseline", action="store_true",
        help="Also refresh the tracked metric_sensitivity_baseline.json at the repo root. "
             "Off by default so a provenance replay writes only under --output-dir.",
    )
    args = ap.parse_args()
    build(args.output_dir, args.top_k, write_baseline=args.write_baseline)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
