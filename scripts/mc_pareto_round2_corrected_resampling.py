#!/usr/bin/env python3
"""Round-2 Monte-Carlo Pareto, with a corrected resampling noise model (#733).

`mc_pareto_round2.py`'s stability analysis samples each condition's (biomass,
Nd) from **independent normals scaled by the replicate SD**:

    sample = means + rng.normal(size=means.shape) * sigmas   # sigmas = SD, not SD/sqrt(n)

Two problems with that, addressed here as two separate, independently
runnable analyses -- neither touches the original script's own frozen output
(`outputs/round2_mc_pareto/`), per STATUS.md's hard constraint:

1. **SD, not SE** (``--mode se-corrected``). The docstring frames this as
   asking "how reliable is this MEAN?" -- the textbook standard-error
   question -- but samples at the SD scale, overstating uncertainty by
   sqrt(n) (~2x at n=4). This mode re-runs the ORIGINAL analysis, from the
   same summary files, with sigma divided by sqrt(Replicate_count). It is a
   one-line correction to an otherwise-identical procedure, so any change in
   the reported stability frequencies is attributable to that fix alone.

2. **Independent axes** (``--mode paired-bootstrap``). Already self-disclosed
   in the original script's own Caveats section as conservative, not silently
   wrong. Where biomass and Nd genuinely share the same physical wells --
   true only for the same-well OD600 + Nd design recorded together in
   `data/experimental/.../master_wide_with_nd_predictions.csv`, NOT for the
   published analysis's default Biolog-Abs740-biomass file, which is a
   different plate run entirely -- a nonparametric well-paired bootstrap
   removes the independence assumption altogether: resampling actual wells
   with replacement preserves whatever correlation between biomass and Nd
   truly exists, and a bootstrap of a sample mean is already SE-scaled, so
   this mode fixes both problems at once for the one dataset where doing so
   is scientifically valid. It is NOT a drop-in replacement for the published
   (Biolog-biomass) Pareto -- the biomass axis itself is a different
   measurement made on different plates, so the deterministic Pareto set can
   differ from the published one for that reason alone, independent of the
   resampling method.

Usage::

    uv run python scripts/mc_pareto_round2_corrected_resampling.py --mode se-corrected
    uv run python scripts/mc_pareto_round2_corrected_resampling.py --mode paired-bootstrap
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import mc_pareto_round2 as mc  # noqa: E402

RAW_MASTER = (
    REPO_ROOT / "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
    / "master_wide_with_nd_predictions.csv"
)
DEFAULT_OUT = REPO_ROOT / "outputs" / "round2_mc_pareto_corrected_resampling"

#: The PUBLISHED biomass axis (#737): act:r2_mc_pareto_samewell superseded
#: act:r2_mc_pareto on 2026-07-27 (claim:r2_mc_stability -> SUPERSEDED by
#: claim:r2_mc_stability_samewell) because the superseded run paired 24 h
#: Biolog biomass with 6 h arsenazo Nd from two different plates -- "it
#: describes no culture that ever existed" (outputs/round2_mc_pareto/
#: RETRACTED_PAIRING.md). This is the ONLY biomass source se-corrected mode
#: should default to; the retracted directory below is deliberately NOT the
#: default, only a --od600 override away.
PUBLISHED_SAMEWELL_OD600 = REPO_ROOT / (
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_"
    "experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_asezuran_samewell_"
    "od600_replicate_statistics_absolute.tsv"
)


def _relative_to_repo(path: Path) -> Path:
    try:
        return path.resolve().relative_to(REPO_ROOT)
    except ValueError:
        return path


def _reject_mismatched_plate_pairing(od600_path: Path, nd_path: Path) -> None:
    """Refuse to pair a biomass file from a DIFFERENT plate run than the Nd
    file without the caller overriding both explicitly (#737: this exact
    mistake shipped once already). There is no per-file "retracted" flag to
    check -- neither input summary file is wrong on its own; the retracted
    ``outputs/round2_mc_pareto/`` analysis is what you get from PAIRING the
    Biolog Abs740 biomass file with the arsenazo-plate Nd file as if they
    were one culture. ``--nd`` always resolves to the asezuran/arsenazo
    plate's own summary file, so any biomass file whose path is not ALSO
    rooted in that same "asezuran" plate run is the identical mismatch,
    regardless of exactly which Biolog file it is.
    """
    if "asezuran" not in nd_path.as_posix():
        return  # --nd itself overridden away from the arsenazo plate; not this check's business
    if "asezuran" not in od600_path.as_posix():
        raise ValueError(
            f"--od600 ({od600_path}) is not from the same 'asezuran' plate run as --nd "
            f"({nd_path}). Pairing biomass and Nd from two different physical plates is "
            "exactly the mistake outputs/round2_mc_pareto/RETRACTED_PAIRING.md documents -- "
            "it describes no culture that ever existed. Use PUBLISHED_SAMEWELL_OD600 "
            "(the default) or another asezuran-rooted biomass file."
        )


# ---------------------------------------------------------------------------
# Mode 1: SD -> SE, same summary files, same objectives as the original.
# ---------------------------------------------------------------------------

def load_joined_with_se(od600: Path, abs590: Path | None, nd: Path, timepoint: str,
                         use_abs590: bool) -> tuple[pd.DataFrame, list[str], list[bool], str]:
    """Reproduce mc_pareto_round2.main()'s data assembly, but attach a
    Replicate_count-derived SE alongside the original SD for every objective."""
    _reject_mismatched_plate_pairing(od600, nd)
    od600_df, bio = mc._load_endpoint(od600, "OD600", timepoint=timepoint)
    nd_df, _ = mc._load_endpoint(nd, "Nd_uM", timepoint=timepoint, fallback="OD600")
    if use_abs590:
        assert abs590 is not None
        abs590_df, _ = mc._load_endpoint(abs590, "Abs590", timepoint=timepoint, fallback="OD600")
        joined = od600_df.merge(abs590_df, on="Condition_ID").merge(nd_df, on="Condition_ID")
        obj_cols = [bio, "Abs590", "Nd_uM"]
        maximize = [True, True, False]
    else:
        joined = od600_df.merge(nd_df, on="Condition_ID")
        obj_cols = [bio, "Nd_uM"]
        maximize = [True, False]

    # Replicate_count lives in the same summary TSVs _load_endpoint reads but
    # doesn't carry through; read it from --od600. Verified empirically equal
    # to the Nd/Abs590 files' own counts for every condition in the current
    # data (all n=4, one n=16), but that's a fact about the data, not a
    # guarantee -- assert it rather than silently using the wrong file's n
    # for an objective whose own replicate count happens to differ.
    counts = pd.read_csv(od600, sep="\t")[["Condition_ID", "Replicate_count"]]
    for other_path in (p for p in (nd, abs590) if p is not None):
        other_counts = pd.read_csv(other_path, sep="\t")[["Condition_ID", "Replicate_count"]]
        merged_check = counts.merge(other_counts, on="Condition_ID", suffixes=("_od600", "_other"))
        mismatched = merged_check[
            merged_check.Replicate_count_od600 != merged_check.Replicate_count_other
        ]
        if len(mismatched):
            raise ValueError(
                f"Replicate_count differs between --od600 and {other_path} for "
                f"{len(mismatched)} condition(s); reusing --od600's count for the SE "
                f"correction would be wrong for those. Conditions: "
                f"{mismatched.Condition_ID.tolist()}"
            )
    joined = joined.merge(counts, on="Condition_ID", how="left")

    mean_cols = [f"{c}_mean" for c in obj_cols]
    std_cols = [f"{c}_std" for c in obj_cols]
    joined = joined.dropna(subset=mean_cols).reset_index(drop=True)
    for c in std_cols:
        joined[c] = joined[c].fillna(0.0).clip(lower=0.0)
    joined["Replicate_count"] = joined["Replicate_count"].fillna(4).clip(lower=1)
    return joined, obj_cols, maximize, bio


def run_se_corrected(joined: pd.DataFrame, obj_cols: list[str], maximize: list[bool],
                      n_samples: int, seed: int) -> pd.DataFrame:
    mean_cols = [f"{c}_mean" for c in obj_cols]
    sd_cols = [f"{c}_std" for c in obj_cols]
    means = joined[mean_cols].to_numpy(dtype=float)
    sds = joined[sd_cols].to_numpy(dtype=float)
    se = sds / np.sqrt(joined["Replicate_count"].to_numpy(dtype=float))[:, None]

    rng = np.random.default_rng(seed)
    n_cond = len(joined)
    counts_sd = np.zeros(n_cond, dtype=int)
    counts_se = np.zeros(n_cond, dtype=int)
    for _ in range(n_samples):
        noise = rng.normal(size=means.shape)
        counts_sd += mc.is_pareto_optimal(means + noise * sds, maximize=maximize)
        counts_se += mc.is_pareto_optimal(means + noise * se, maximize=maximize)
    joined = joined.copy()
    joined["pareto_frequency_original_sd"] = counts_sd / n_samples
    joined["pareto_frequency_se_corrected"] = counts_se / n_samples
    return joined


# ---------------------------------------------------------------------------
# Mode 2: well-paired nonparametric bootstrap, same-well biomass + Nd.
# ---------------------------------------------------------------------------

def load_paired_wells(timepoint: str) -> pd.DataFrame:
    """MPOB_* designed conditions' raw wells, biomass and Nd both read from
    the SAME row -- i.e. the same physical well -- so any correlation
    between them in the resampled data is real, not assumed.

    Biomass is ``OD600_net`` (biotic - abiotic), not ``OD600_biotic`` (#737):
    the published same-well analysis's growth axis is the abiotic-subtracted
    read (``act:r2_mc_pareto_samewell``'s replay ``growth_axis`` parameter is
    "same-well OD600_net (600 nm)"). Using the raw biotic column instead
    changes MPOB_020's biomass mean from the published 0.119 to 0.161 -- same
    well, wrong channel.
    """
    df = pd.read_csv(RAW_MASTER)
    designed = df[df.Condition_ID.astype(str).str.startswith("MPOB_")].copy()
    bio_col, nd_col = f"OD600_net_{timepoint}", f"Nd_uM_remaining_{timepoint}"
    designed = designed.dropna(subset=[bio_col, nd_col])
    return designed[["Condition_ID", "Plate", "Well", bio_col, nd_col]].rename(
        columns={bio_col: "biomass", nd_col: "nd_uM"}
    )


def run_paired_bootstrap(wells: pd.DataFrame, n_samples: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    conditions = sorted(wells.Condition_ID.unique())
    groups = {c: wells.loc[wells.Condition_ID == c, ["biomass", "nd_uM"]].to_numpy(dtype=float)
              for c in conditions}
    n_cond = len(conditions)
    means = np.array([groups[c].mean(axis=0) for c in conditions])
    maximize = [True, False]  # max biomass, min Nd remaining

    pareto_counts = np.zeros(n_cond, dtype=int)
    for _ in range(n_samples):
        sample = np.empty((n_cond, 2))
        for i, c in enumerate(conditions):
            g = groups[c]
            idx = rng.integers(0, len(g), size=len(g))
            sample[i] = g[idx].mean(axis=0)
        pareto_counts += mc.is_pareto_optimal(sample, maximize=maximize)

    det_mask = mc.is_pareto_optimal(means, maximize=maximize)
    return pd.DataFrame({
        "Condition_ID": conditions,
        "biomass_mean": means[:, 0],
        "nd_uM_mean": means[:, 1],
        "n_wells": [len(groups[c]) for c in conditions],
        "pareto_frequency_paired_bootstrap": pareto_counts / n_samples,
        "deterministic_pareto": det_mask,
    }).sort_values("pareto_frequency_paired_bootstrap", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------

def render_se_report(result: pd.DataFrame, obj_cols: list[str], timepoint: str,
                      od600_path: Path, nd_path: Path) -> str:
    moved = result[
        (result.pareto_frequency_original_sd >= 0.8) != (result.pareto_frequency_se_corrected >= 0.8)
    ]
    rows = "\n".join(
        f"| {r.Condition_ID} | {r.pareto_frequency_original_sd:.3f} | "
        f"{r.pareto_frequency_se_corrected:.3f} |"
        for r in moved.itertuples()
    )
    return "\n".join([
        f"# Round-2 MC Pareto: SD vs SE resampling scale ({timepoint}) — #733",
        "",
        "Generated by `scripts/mc_pareto_round2_corrected_resampling.py --mode se-corrected`. "
        "Same objectives, same summary files, same seed and sample count as whatever "
        "analysis those files carry -- only the resampling noise scale differs: replicate "
        "SD (original) vs SD/sqrt(Replicate_count) (SE, the textbook scale for uncertainty "
        "in an estimated MEAN, which is the original docstring's stated question).",
        "",
        f"- `--od600` = `{_relative_to_repo(od600_path)}`" + (
            " (the PUBLISHED same-well axis, the default)"
            if od600_path == PUBLISHED_SAMEWELL_OD600 else " (explicit override)"
        ),
        f"- `--nd` = `{_relative_to_repo(nd_path)}`",
        f"- Objectives: {', '.join(obj_cols)}.",
        "",
        f"- Conditions whose stable/not-stable (freq ≥ 0.8) classification changes "
        f"between the two scales: **{len(moved)} / {len(result)}**",
        "",
        ("| Condition | freq (original SD) | freq (SE-corrected) |\n|---|---|---|\n" + rows
         if len(moved) else "No condition's stable/not-stable classification changes."),
        "",
        "## Caveat",
        "",
        "The SE correction makes the noise model narrower (SD/sqrt(n) < SD for n>1), so "
        "SE-corrected frequencies are generally more extreme (closer to 0 or 1) than the "
        "original -- less resampling noise means the deterministic ranking dominates more "
        "of the draws. This is the intended fix, not an artefact: the original scale "
        "systematically overstated instability.",
        "",
    ])


def render_paired_report(result: pd.DataFrame, timepoint: str) -> str:
    stable = result[result.pareto_frequency_paired_bootstrap >= 0.8]
    return "\n".join([
        f"# Round-2 MC Pareto: well-paired nonparametric bootstrap ({timepoint}) — #733",
        "",
        "Generated by `scripts/mc_pareto_round2_corrected_resampling.py --mode "
        "paired-bootstrap`, alongside (not replacing) `outputs/round2_mc_pareto_samewell/`. "
        "Objectives: max same-well OD600_net biomass, min same-well Nd_uM remaining -- both "
        "read from the SAME row of `master_wide_with_nd_predictions.csv`, i.e. the same "
        "physical well, for every one of the 69 designed conditions.",
        "",
        "**This IS the published axis** (#737): `act:r2_mc_pareto_samewell` (which "
        "SUPERSEDED the Biolog-Abs740-paired `act:r2_mc_pareto` on 2026-07-27 -- see "
        "`outputs/round2_mc_pareto/RETRACTED_PAIRING.md`) is exactly max same-well OD600_net "
        "+ min Nd_uM. The deterministic winner set below should therefore match "
        "`outputs/round2_mc_pareto_samewell/`'s 4 winners; only the RESAMPLING METHOD "
        "differs (nonparametric well-paired bootstrap here vs that report's independent-"
        "per-axis normal draw) -- see the Caveats sub-analyses in "
        "`docs/ROUND2_PARETO_ROBUSTNESS_CHECKS.md` for the frequency comparison.",
        "",
        "Each MC draw resamples every condition's own wells with replacement and "
        "recomputes both metrics from the SAME resampled wells -- no independence "
        "assumption (real correlation, if any, is preserved) and no normality assumption "
        "(the bootstrap draws from the actual replicate distribution, not a fitted normal).",
        "",
        f"- Designed conditions: **{len(result)}**",
        f"- Deterministic Pareto winners (true means): **{int(result.deterministic_pareto.sum())}**",
        f"- Stable under the paired bootstrap (freq ≥ 0.8): **{len(stable)}**",
        "",
        "## Stable winners",
        "",
        "| Condition | biomass mean | Nd mean (µM) | n wells | freq | on deterministic? |",
        "|---|---|---|---|---|---|",
        "\n".join(
            f"| {r.Condition_ID} | {r.biomass_mean:.4f} | {r.nd_uM_mean:.3f} | {r.n_wells} | "
            f"{r.pareto_frequency_paired_bootstrap:.3f} | "
            f"{'YES' if r.deterministic_pareto else 'no'} |"
            for r in stable.itertuples()
        ),
        "",
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["se-corrected", "paired-bootstrap"], required=True)
    ap.add_argument("--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2")
    ap.add_argument("--n-samples", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--with-abs590", action="store_true",
                     help="se-corrected mode only: opt INTO the legacy 3-objective run "
                          "(+ Abs590). Default is 2-objective (biomass + Nd), matching the "
                          "PUBLISHED same-well analysis's own replay command, which always "
                          "passes --no-abs590 to mc_pareto_round2.py. The redox Abs590 file "
                          "this flag pulls in was never re-paired for the same-well axis.")
    ap.add_argument("--od600", type=Path, default=PUBLISHED_SAMEWELL_OD600,
                     help="Default is the PUBLISHED same-well axis (#737). The original "
                          "mc_pareto_round2.py default (Biolog Abs740, "
                          "outputs/plate_designs_..._experimental_analysis_absolute/) is "
                          "RETRACTED as a biomass-Nd pairing and refused unless passed "
                          "explicitly with --od600.")
    ap.add_argument("--abs590", type=Path, default=Path(
        "outputs/plate_designs_v10_maxprooptblock_long__round2_results_redox_experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_redox_replicate_statistics_absolute.tsv"))
    ap.add_argument("--nd", type=Path, default=Path(
        "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv"))
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    tp = args.endpoint_timepoint

    if args.mode == "se-corrected":
        use_abs590 = args.with_abs590
        joined, obj_cols, maximize, bio = load_joined_with_se(
            args.od600, args.abs590 if use_abs590 else None, args.nd, tp, use_abs590
        )
        result = run_se_corrected(joined, obj_cols, maximize, args.n_samples, args.seed)
        result.to_csv(args.output_dir / f"se_corrected_{tp}.tsv", sep="\t", index=False)
        report = render_se_report(result, obj_cols, tp, args.od600, args.nd)
        (args.output_dir / f"SE_CORRECTED_REPORT_{tp}.md").write_text(report)
        n_moved = int(
            ((result.pareto_frequency_original_sd >= 0.8)
             != (result.pareto_frequency_se_corrected >= 0.8)).sum()
        )
        print(f"  se-corrected {tp}: {n_moved}/{len(result)} conditions change "
              f"stable/not-stable classification")
    else:
        wells = load_paired_wells(tp)
        result = run_paired_bootstrap(wells, args.n_samples, args.seed)
        result.to_csv(args.output_dir / f"paired_bootstrap_{tp}.tsv", sep="\t", index=False)
        report = render_paired_report(result, tp)
        (args.output_dir / f"PAIRED_BOOTSTRAP_REPORT_{tp}.md").write_text(report)
        n_stable = int((result.pareto_frequency_paired_bootstrap >= 0.8).sum())
        print(f"  paired-bootstrap {tp}: {n_stable}/{len(result)} stable "
              f"(deterministic: {int(result.deterministic_pareto.sum())})")

    print(f"  -> {args.output_dir.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
