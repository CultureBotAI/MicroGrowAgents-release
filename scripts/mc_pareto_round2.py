"""Monte-Carlo uncertainty-aware Pareto frontier on round-2 cultivation results.

Objectives:
  - **2-objective (manuscript-canonical, pass `--no-abs590`)**: biomass (Abs740
    @ 740 nm for the Biolog file, or OD600 @ 600 nm for the paired-culture file; #306)
    + residual soluble Nd (minimise). This is the corrected analysis
    — the 590 nm channel (a 2nd biomass OD wavelength, not redox — #263) tracks
    740 nm biomass (r≈0.98) and was dropped as a redundant objective.
  - **3-objective (legacy default)**: biomass × Abs590 × Nd_uM.

The deterministic Pareto on the round-2 means treats each condition's value as
a point estimate, ignoring that some conditions have wide replicate spread
(unstable signal) while others are tight. This script samples each condition's
(mean ± σ) on every retained objective from independent normals N times
(default 1000) and counts how often each ends up on the Pareto front.
Membership frequency describes sensitivity to these replicate-SD perturbations,
not confidence in a biological winner. Lower soluble Nd does not establish
cellular uptake. The objective directions are computational specifications.

Output (under ``outputs/round2_mc_pareto/``):

- ``mc_pareto_membership.tsv`` — one row per condition with selected endpoint values,
  σ on each axis, and the Pareto-membership frequency across N samples.
- ``MC_PARETO_REPORT.md`` — perturbation sensitivity summary with computational
  frequency tiers (≥ 0.8, 0.5–0.8, 0.1–0.5 and < 0.1).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# The legacy "samewell" path identifies the paired-culture analysis. The assay
# records establish a common source culture/timepoint, with separate untreated
# biomass and processed/dye-added Nd preparations (see provenance/assay_types/arsenazo_nd.yaml).
PAIRED_BIOMASS_LABEL = "600 nm, same source culture, separate preparations"


def _load_endpoint(
    path: Path,
    measurement: str,
    timepoint: str = "t2",
    fallback: str | None = None,
) -> tuple[pd.DataFrame, str]:
    """Pull Condition_ID + endpoint mean + std; return ``(df, prefix)``.

    ``timepoint`` defaults to t2 (the canonical round-2 endpoint after the
    abiotic-correction analysis showed t2 is the cleanest paired measurement).

    The output ``{prefix}_mean`` / ``{prefix}_std`` columns are named by the
    **actually resolved** wavelength, not the requested ``measurement`` (#306 /
    B6): a Biolog growth file carrying ``Abs740_*`` yields ``Abs740_mean``/``_std``,
    so a 740 nm value is never emitted under a 600 nm (OD600) name.
    """
    df = pd.read_csv(path, sep="\t")
    prefix = measurement
    mean_col = f"{measurement}_{timepoint}_absolute_mean"
    std_col = f"{measurement}_{timepoint}_absolute_std"
    if mean_col not in df.columns:
        # `Abs740` is tried before the legacy `OD600` placeholder because the round-2
        # Biolog growth output was renamed on 2026-07-29 (issue #84) — it held 740 nm
        # under a 600 nm name. Directories built before that still carry OD600_*, so both
        # resolve. Without this, asking for "OD600" against a renamed file raised
        # "No t2 mean column" and took the whole Pareto path down with it.
        # Abs740 is a BIOMASS-ONLY storage fallback (#310): only the biomass "OD600" request
        # may resolve to Abs740, so a Nd_uM/Abs590 file never gets an Abs740_ output name.
        candidates = [c for c in (fallback, ("Abs740" if measurement == "OD600" else None), "OD600") if c]
        for cand in candidates:
            if f"{cand}_{timepoint}_absolute_mean" in df.columns:
                prefix = cand
                mean_col = f"{cand}_{timepoint}_absolute_mean"
                std_col = f"{cand}_{timepoint}_absolute_std"
                break
        else:
            raise KeyError(
                f"No {timepoint} mean column in {path}. Tried "
                f"{[measurement] + candidates}; present: "
                f"{sorted(c for c in df.columns if timepoint in c)}"
            )
    # Dynamic naming is BIOMASS-ONLY (#310). ONLY the biomass "OD600" request may produce an
    # Abs740 output name; every other measurement normalizes to its requested semantic name,
    # even if a caller-supplied fallback resolved the storage column to Abs740. So a Nd/Abs590
    # value is never emitted as Abs740_, and the same-well OD600 biomass stays OD600_.
    out_prefix = "Abs740" if (measurement == "OD600" and prefix == "Abs740") else measurement
    out = df[["Condition_ID", mean_col, std_col]].rename(
        columns={mean_col: f"{out_prefix}_mean", std_col: f"{out_prefix}_std"}
    )
    return out, out_prefix


TIER_COLORS = {  # used in the MC frequency figure
    "stable":      "#1b9e77",  # green
    "borderline":  "#d95f02",  # orange
    "rare":        "#fdc086",  # light orange
    "off-frontier": "#bdbdbd",  # grey
}


def _tier_for(freq: float) -> str:
    if freq >= 0.8:
        return "stable"
    if freq >= 0.5:
        return "borderline"
    if freq >= 0.1:
        return "rare"
    return "off-frontier"


def _draw_histogram(ax, joined: pd.DataFrame, timepoint: str) -> None:
    """Histogram of Pareto frequencies, coloured by tier."""
    bins = np.linspace(0, 1, 21)
    counts, edges = np.histogram(joined["pareto_frequency"], bins=bins)
    for left, right, n in zip(edges[:-1], edges[1:], counts):
        center = (left + right) / 2
        ax.bar(center, n, width=(right - left) * 0.95,
               color=TIER_COLORS[_tier_for(center)], edgecolor="black", linewidth=0.4)
    ax.set_xlabel("MC Pareto-frontier membership frequency", fontsize=10)
    ax.set_ylabel("# conditions", fontsize=10)
    ax.set_title(f"MC Pareto stability distribution ({timepoint} endpoint)", fontsize=11)
    ax.axvline(0.8, color="green", linestyle="--", alpha=0.6, label="stable threshold (0.8)")
    ax.axvline(0.5, color="orange", linestyle="--", alpha=0.6, label="borderline threshold (0.5)")
    ax.legend(loc="upper center", fontsize=8)
    ax.grid(axis="y", alpha=0.3)


def _draw_scatter(
    fig, ax, joined: pd.DataFrame, timepoint: str, biomass_label: str = "740 nm",
    bio: str = "Abs740",
) -> None:
    """Biomass vs Nd_uM scatter with σ bars; label frequency >= 0.5 conditions."""
    bio_mean, bio_std = f"{bio}_mean", f"{bio}_std"
    ax.errorbar(
        joined[bio_mean], joined["Nd_uM_mean"],
        xerr=joined[bio_std], yerr=joined["Nd_uM_std"],
        fmt="none", ecolor="lightgray", alpha=0.5, zorder=1,
    )
    sc = ax.scatter(
        joined[bio_mean], joined["Nd_uM_mean"],
        c=joined["pareto_frequency"], cmap="viridis", vmin=0, vmax=1,
        s=55, edgecolors="black", linewidths=0.4, zorder=3,
    )
    flagged = joined[joined["pareto_frequency"] >= 0.5]
    # #709: labels were placed 5 pt to the RIGHT of every point unconditionally, so they ran past
    # the axes and were clipped -- the published render showed "MPOB_0" and "MPOB_00". That
    # is structural rather than unlucky: this axis MAXIMISES biomass, so the flagged winners
    # are by definition at the right edge and their labels always overflow. Flip the label
    # inward for points in the right quarter of the data range.
    x_lo, x_hi = joined[bio_mean].min(), joined[bio_mean].max()
    span = (x_hi - x_lo) or 1.0
    for _, r in flagged.iterrows():
        near_right = (r[bio_mean] - x_lo) > 0.75 * span
        ax.annotate(
            r["Condition_ID"],
            (r[bio_mean], r["Nd_uM_mean"]),
            xytext=(-6, 5) if near_right else (6, 5),
            textcoords="offset points",
            ha="right" if near_right else "left",
            fontsize=8, fontweight="bold",
            # Keep the text readable where it now overlaps the point cloud.
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75),
        )
    if biomass_label == PAIRED_BIOMASS_LABEL:
        xlabel = (f"{bio} (600 nm) at {timepoint} — maximise\n"
                  "same source culture; separate preparations")
    else:
        # Preserve caller-supplied labels, including explicit historical replays.
        xlabel = f"{bio} ({biomass_label}) at {timepoint} — maximise"
    ax.set_xlabel(xlabel, fontsize=10)
    ax.set_ylabel(f"Nd_uM remaining at {timepoint} — minimise", fontsize=10)
    ax.set_title(f"Conditions in {bio} × Nd space, coloured by MC freq", fontsize=11)
    ax.grid(alpha=0.3)
    cbar = fig.colorbar(sc, ax=ax)
    cbar.set_label("MC Pareto frequency", fontsize=9)


def _save(fig, output_dir: Path, stem: str) -> None:
    """Save PDF + PNG with the same stem."""
    pdf = output_dir / f"{stem}.pdf"
    png = output_dir / f"{stem}.png"
    fig.savefig(pdf)
    fig.savefig(png, dpi=180)
    plt.close(fig)
    print(f"✓ Wrote: {pdf}")
    print(f"✓ Wrote: {png}")


def plot_mc_pareto(
    joined: pd.DataFrame,
    output_dir: Path,
    timepoint: str = "t2",
    biomass_label: str = "740 nm",
    bio: str = "Abs740",
) -> None:
    """Emit three figures (each as both PDF and PNG):

    - ``mc_pareto_histogram.{pdf,png}`` — single-panel frequency histogram.
    - ``mc_pareto_scatter.{pdf,png}`` — single-panel biomass×Nd scatter with σ
      error bars, coloured by MC frequency.
    - ``mc_pareto_figure.{pdf,png}`` — the two panels side-by-side
      (backward-compatible with the previous single combined figure).
    """
    # Single-panel histogram
    fig, ax = plt.subplots(figsize=(6.5, 5))
    _draw_histogram(ax, joined, timepoint)
    fig.tight_layout()
    _save(fig, output_dir, "mc_pareto_histogram")

    # Single-panel scatter
    fig, ax = plt.subplots(figsize=(7, 5.5))
    _draw_scatter(fig, ax, joined, timepoint, biomass_label, bio=bio)
    fig.tight_layout()
    _save(fig, output_dir, "mc_pareto_scatter")

    # Combined two-panel
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    _draw_histogram(axes[0], joined, timepoint)
    _draw_scatter(fig, axes[1], joined, timepoint, biomass_label, bio=bio)
    fig.tight_layout()
    _save(fig, output_dir, "mc_pareto_figure")


def is_pareto_optimal(values: np.ndarray, maximize: list[bool]) -> np.ndarray:
    """O(n²) Pareto: returns boolean mask over rows of ``values``.

    A row i is Pareto-optimal iff no other row j dominates it (≥ on every
    objective and > on at least one).
    """
    n = len(values)
    mask = np.ones(n, dtype=bool)
    sign = np.array([1.0 if m else -1.0 for m in maximize])
    v = values * sign  # transform to all-maximize so domination = element-wise ≥
    for i in range(n):
        if not mask[i]:
            continue
        diff = v - v[i]
        # j dominates i if all(diff[j] >= 0) and any(diff[j] > 0)
        dominated_by = (diff >= 0).all(axis=1) & (diff > 0).any(axis=1)
        if dominated_by.any():
            mask[i] = False
    return mask


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--od600",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument(
        "--abs590",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_redox_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_redox_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument(
        "--nd",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument(
        "--biomass-label", default=None,
        help="Wavelength/provenance label for the biomass axis. Defaults to "
             "'600 nm, same source culture, separate preparations' for the legacy "
             "'samewell' --od600 path and '740 nm' otherwise. Biomass is read without "
             "processing/dye; the paired Nd read uses a separate processed preparation. "
             "An explicit label is preserved for historical replays.",
    )
    p.add_argument("--n-samples", type=int, default=1000)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round2_mc_pareto"))
    p.add_argument(
        "--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2",
        help="Endpoint timepoint to evaluate. Default t2 (6 h) — cleanest "
             "paired-control measurement after the abiotic-correction analysis.",
    )
    p.add_argument(
        "--no-abs590", action="store_true",
        help="Drop Abs590 (the 590 nm 2nd biomass OD channel, not redox — #263) as a "
             "Pareto objective and run the 2-objective analysis (biomass + "
             "residual soluble Nd). This is the manuscript-canonical mode: 590 nm tracks "
             "740 nm biomass (r approx 0.98) and was removed as a redundant objective. "
             "Default (without this flag) is the legacy 3-objective run.",
    )
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    tp = args.endpoint_timepoint
    use_abs590 = not args.no_abs590

    # biomass column is named by its RESOLVED wavelength (Abs740 for the Biolog file,
    # OD600 for the same-well 600 nm file) so a 740 nm value is never under an OD600 name
    # (#306 / B6).
    od600, bio = _load_endpoint(args.od600, "OD600", timepoint=tp)
    nd, _ = _load_endpoint(args.nd, "Nd_uM", timepoint=tp, fallback="OD600")
    if use_abs590:
        abs590, _ = _load_endpoint(args.abs590, "Abs590", timepoint=tp, fallback="OD600")
        joined = od600.merge(abs590, on="Condition_ID").merge(nd, on="Condition_ID")
        obj_cols = [bio, "Abs590", "Nd_uM"]
        maximize = [True, True, False]  # max biomass, max Abs590, min Nd remaining
    else:
        joined = od600.merge(nd, on="Condition_ID")
        obj_cols = [bio, "Nd_uM"]
        maximize = [True, False]  # max biomass, min residual soluble Nd

    mean_cols = [f"{c}_mean" for c in obj_cols]
    std_cols = [f"{c}_std" for c in obj_cols]
    joined = joined.dropna(subset=mean_cols).reset_index(drop=True)
    # Replace any NaN std with 0 — if no replicate spread is reported, treat
    # the condition as a point estimate (will always vote the same way).
    for c in std_cols:
        joined[c] = joined[c].fillna(0.0).clip(lower=0.0)

    n_cond = len(joined)
    rng = np.random.default_rng(args.seed)

    means = joined[mean_cols].to_numpy(dtype=float)
    sigmas = joined[std_cols].to_numpy(dtype=float)

    pareto_counts = np.zeros(n_cond, dtype=int)
    for _ in range(args.n_samples):
        sample = means + rng.normal(size=means.shape) * sigmas
        mask = is_pareto_optimal(sample, maximize=maximize)
        pareto_counts += mask
    freq = pareto_counts / args.n_samples
    joined["pareto_frequency"] = freq

    # Deterministic Pareto for reference
    det_mask = is_pareto_optimal(means, maximize=maximize)
    joined["deterministic_pareto"] = det_mask

    # Classification
    def _cls(f):
        if f >= 0.8:
            return "stable"
        if f >= 0.5:
            return "borderline"
        if f >= 0.1:
            return "rare"
        return "off-frontier"

    joined["stability"] = joined["pareto_frequency"].apply(_cls)
    joined = joined.sort_values("pareto_frequency", ascending=False).reset_index(drop=True)

    out_tsv = args.output_dir / "mc_pareto_membership.tsv"
    joined.to_csv(out_tsv, sep="\t", index=False)
    print(f"✓ Wrote: {out_tsv}")

    # Retain the legacy path convention without conflating source-culture pairing
    # with the physical read preparation; explicit historical labels still win.
    biomass_label = args.biomass_label or (
        PAIRED_BIOMASS_LABEL if "samewell" in str(args.od600).lower() else "740 nm"
    )
    plot_mc_pareto(joined, args.output_dir, timepoint=tp, biomass_label=biomass_label, bio=bio)

    # Report
    n_det = int(det_mask.sum())
    n_stable = int((joined["pareto_frequency"] >= 0.8).sum())
    n_borderline = int(((joined["pareto_frequency"] >= 0.5) & (joined["pareto_frequency"] < 0.8)).sum())
    n_rare = int(((joined["pareto_frequency"] >= 0.1) & (joined["pareto_frequency"] < 0.5)).sum())

    # Report fragments — Abs590 column/sentence only present in 3-objective mode.
    _abs_hdr = f"Abs590 {tp} ± σ | " if use_abs590 else ""
    _abs_sep = "---|" if use_abs590 else ""

    def _abs_cell(r):
        return (f"| {r['Abs590_mean']:.3f} ± {r['Abs590_std']:.3f} " if use_abs590 else "")

    _sample_terms = (f"({bio} ± σ, Abs590 ± σ, Nd_uM ± σ)" if use_abs590
                     else f"({bio} ± σ, Nd_uM ± σ)")
    _obj_line = (
        f"Objectives: max {bio} biomass ({biomass_label}), max Abs590 (2nd biomass OD), "
        "min Nd_uM remaining (residual soluble Nd)."
        if use_abs590 else
        f"Objectives: max {bio} biomass ({biomass_label}), "
        "min Nd_uM remaining (residual soluble Nd)."
    )

    md = [
        f"# Round-2 Monte-Carlo Pareto (n={args.n_samples} resamples, endpoint={tp})",
        "",
        f"For each condition, sample {_sample_terms} at the "
        f"**{tp}** timepoint from independent normals using the replicate std. "
        f"Count Pareto-front membership across {args.n_samples} samples.",
        "",
        _obj_line,
        "",
        "This is a perturbation sensitivity analysis, not confidence in a biological winner. "
        "The directions above are computational specifications. Lower residual soluble Nd "
        "does not establish cellular uptake; precipitation, complexation, adsorption and "
        "other assay effects remain possible. Frequency tiers describe this perturbation "
        "model, not statistical significance or a validated biological preference.",
        "",
        "## Headline",
        "",
        "| Population | Count |",
        "|---|---|",
        f"| Total round-2 conditions | {n_cond} |",
        f"| Deterministic Pareto-front members | {n_det} |",
        f"| **High-frequency members (freq ≥ 0.8)** | **{n_stable}** |",
        f"| Borderline (0.5 ≤ freq < 0.8) | {n_borderline} |",
        f"| Rare appearers (0.1 ≤ freq < 0.5) | {n_rare} |",
        "",
        "## High-frequency members (MC frequency at or above threshold)",
        "",
        f"| Condition | {bio} {tp} ± σ | {_abs_hdr}Nd remaining {tp} ± σ (µM) | Pareto freq | On deterministic? |",
        f"|---|---|{_abs_sep}---|---|---|",
    ]
    stable = joined[joined["pareto_frequency"] >= 0.8]
    for _, r in stable.iterrows():
        md.append(
            f"| {r['Condition_ID']} | {r[f'{bio}_mean']:.3f} ± {r[f'{bio}_std']:.3f} "
            f"{_abs_cell(r)}"
            f"| {r['Nd_uM_mean']:.2f} ± {r['Nd_uM_std']:.2f} "
            f"| **{r['pareto_frequency']:.2f}** | {'✓' if r['deterministic_pareto'] else '—'} |"
        )

    md += [
        "",
        "## Intermediate-frequency members (0.5 ≤ frequency < 0.8)",
        "",
        f"| Condition | {bio} {tp} ± σ | {_abs_hdr}Nd remaining {tp} ± σ (µM) | Pareto freq |",
        f"|---|---|{_abs_sep}---|---|",
    ]
    border = joined[(joined["pareto_frequency"] >= 0.5) & (joined["pareto_frequency"] < 0.8)]
    if border.empty:
        md.append("| _none_ |" + " |" * (4 if use_abs590 else 3))
    else:
        for _, r in border.iterrows():
            md.append(
                f"| {r['Condition_ID']} | {r[f'{bio}_mean']:.3f} ± {r[f'{bio}_std']:.3f} "
                f"{_abs_cell(r)}"
                f"| {r['Nd_uM_mean']:.2f} ± {r['Nd_uM_std']:.2f} "
                f"| {r['pareto_frequency']:.2f} |"
            )

    md += [
        "",
        "## Deterministic frontier members with frequency below 0.5",
        "",
        "These are on the deterministic Pareto front but slip below the 0.5 "
        "frequency cutoff under MC perturbation. Their frontier membership is sensitive "
        "to the specified replicate-SD perturbation model.",
        "",
        "| Condition | freq | Reason (look at σ) |",
        "|---|---|---|",
    ]
    fragile = joined[joined["deterministic_pareto"] & (joined["pareto_frequency"] < 0.5)]
    if fragile.empty:
        md.append("| _none — all deterministic members have frequency ≥ 0.5_ | | |")
    else:
        for _, r in fragile.iterrows():
            biggest_axis = max(
                ((c, r[f"{c}_std"] / max(abs(r[f"{c}_mean"]), 1e-9)) for c in obj_cols),
                key=lambda x: x[1],
            )
            md.append(
                f"| {r['Condition_ID']} | {r['pareto_frequency']:.2f} "
                f"| Largest relative σ on {biggest_axis[0]} (CV = {biggest_axis[1]:.2f}) |"
            )

    md += [
        "",
        "## Recommendation",
        "",
        f"**{n_stable} condition(s) clear the stability threshold on this axis and "
        "endpoint.** That is a result about Monte-Carlo frontier membership and NOT, by "
        "itself, a well allocation.",
        "",
        "WORDING CORRECTED 2026-07-29. This section said \"anchor round-3 design on the "
        "stable winners\" and titled the table above \"the round-3 anchor set\". An "
        "open-ended review flagged both as unsupported, for two reasons. FIRST, nothing "
        "deployed is inverted: the v16 pipetting protocol carries 280 MPOB rows, 70 unique "
        "conditions at 4 replicates each, and ZERO anchor-labelled cells — there is no "
        "4-versus-1 split in any executed design. SECOND, the historical proposal that did "
        "assign MPOB_058 four wells rested on MC rank PLUS kinetic performance PLUS "
        "chemistry/ICP-MS confirmation; there was never a frequency-to-wells rule, so a "
        "change in frequency does not mechanically invert an allocation.",
        "",
        "Use these frequencies to identify sensitivity to the perturbation model. "
        "They do not determine replicate allocation or priority. Biological follow-up "
        "requires an assay-appropriate design and a common, justified comparison set.",
        "",
        "## Figure",
        "",
        "![MC Pareto figure](mc_pareto_figure.png)",
        "",
        "Two panels: (left) histogram of Pareto-membership frequencies across "
        f"the {n_cond} round-2 conditions, coloured by computational tier (green = stable "
        "≥0.8, orange = borderline 0.5-0.8, light = rare 0.1-0.5, grey = "
        f"off-frontier); (right) {bio} vs Nd_uM_remaining scatter at the "
        "endpoint, with replicate σ as error bars, colour-coded by MC "
        "frequency on a viridis scale. Conditions with frequency ≥ 0.5 are labelled. "
        "The retained 'stable'/'borderline' tier names are computational categories.",
        "",
        "## Files",
        "",
        "- `mc_pareto_membership.tsv` — full table per condition",
        "- `mc_pareto_histogram.{pdf,png}` — single-panel: frequency histogram",
        f"- `mc_pareto_scatter.{{pdf,png}}` — single-panel: {bio}×Nd scatter with σ bars",
        "- `mc_pareto_figure.{pdf,png}` — two-panel composite (histogram + scatter)",
        "- `MC_PARETO_REPORT.md` — this document",
        "",
        "## Caveats",
        "",
        "- Each axis is perturbed independently at replicate-SD scale, not at the "
        "  standard error of a mean. Correlation between paired responses is not "
        "  represented; its effect on membership frequency is not established here.",
        "- Sampling distribution is normal; for very low Nd_uM values near 0 "
        "  this can produce physically impossible negative samples. The effect on "
        "  membership frequency is not quantified by this calculation.",
        "- t1 Nd values are masked by the round-2 adapter (see "
        "  `scripts/build_round2_replicate_statistics.py:build_nd`); this "
        f"  analysis uses {tp} means/σ only.",
    ]
    (args.output_dir / "MC_PARETO_REPORT.md").write_text("\n".join(md) + "\n")
    print(f"✓ Wrote: {args.output_dir / 'MC_PARETO_REPORT.md'}")
    print()
    print(f"High-frequency members (freq ≥ 0.8): {n_stable}")
    print(f"Borderline (0.5–0.8):        {n_borderline}")
    print(f"Deterministic Pareto count:  {n_det}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
