"""Round-1 vs round-2 reproducibility check.

Both DBTL rounds executed the same v10 MaxPro+OptBlock design (with "minor
recipe adjustments" in round 2). This script answers the core question:
**did the round-2 results reproduce round-1 findings?**

Pipeline:

1. Load both round-1 and round-2 ``replicate_statistics_absolute.tsv`` files
   for growth (OD600) and Nd uptake (Nd_uM).
2. Inner-join on ``Condition_ID`` (typically 69 MPOB conditions + ctrl_media).
3. Compute, per condition: Δ(t3 mean), the absolute z-score
   ``|Δ| / sqrt(σ1² + σ2²)``, and flag conditions with z > 2.
4. Spearman rank correlation between round-1 and round-2 t3 means
   (the central reproducibility metric).
5. Plot round-1 vs round-2 with the y=x diagonal and σ error bars.
6. Write a markdown summary.

Outputs land under ``outputs/round1_vs_round2/``.
"""

from __future__ import annotations

import argparse
import math
import os
import stat
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from microgrowagents.provenance.modality import (
    ModalityRegistry,
    WavelengthMismatchError,
    load_registry,
)

#: Declared wavelengths, read once. See schema/measurement_modalities.yaml.
_MODALITIES = load_registry()

#: The (column, context) each side of the growth comparison actually measures. Round 2's
#: side is the Abs740 endpoint read that main() loads (mod:r2_growth_740_endpoint), not the
#: kinetic integral AUC_740 the guard used to resolve (#2178).
GROWTH_AXES = (("OD600_t2", "round1_growth"), ("Abs740_t2", "round2_biolog_endpoint"))
from scipy.stats import spearmanr

import matplotlib.pyplot as plt


def _load_replicate_stats(path: Path, measurement: str, timepoint: str = "t2") -> pd.DataFrame:
    """Load a replicate_statistics_absolute.tsv keyed to the endpoint mean / std.

    Defaults to t2 (the canonical round-2 endpoint after the abiotic-correction
    analysis). Both ``{measurement}_{tp}_absolute_mean`` and the round-1 legacy
    ``OD600_{tp}_absolute_mean`` (when postprocess never renamed them) are
    accepted so the comparison runs across mixed-state directories.
    """
    df = pd.read_csv(path, sep="\t")
    mean_col = f"{measurement}_{timepoint}_absolute_mean"
    std_col = f"{measurement}_{timepoint}_absolute_std"
    if mean_col not in df.columns:
        legacy_mean = f"OD600_{timepoint}_absolute_mean"
        legacy_std = f"OD600_{timepoint}_absolute_std"
        if legacy_mean in df.columns:
            mean_col = legacy_mean
            std_col = legacy_std
        else:
            raise KeyError(
                f"No matching {timepoint}-mean column in {path}. "
                f"Expected '{measurement}_{timepoint}_absolute_mean' or '{legacy_mean}'."
            )
    return df[["Condition_ID", mean_col, std_col, "Replicate_count"]].rename(
        columns={mean_col: "endpoint_mean", std_col: "endpoint_std", "Replicate_count": "n"}
    )


def compare(
    r1_path: Path,
    r2_path: Path,
    measurement: str,
    label: str,
    timepoint: str = "t2",
    r2_measurement: str | None = None,
    axes: tuple[tuple[str, str], tuple[str, str]] | None = None,
    allow_cross_wavelength: bool = False,
) -> pd.DataFrame:
    """Inner-join round-1 and round-2 stats at the given timepoint, compute Δ and z-score.

    `axes` names the (column, context) each side actually measures, so the join is
    checked against the DECLARED wavelengths rather than the column names. This script
    is where the placeholder did its real damage: round-1 600 nm was joined to round-2
    740 nm because the adapter writes Biolog turbidity into a column called `OD600`.
    Nothing in the names said otherwise, and nothing objected.

    The guard reads `schema/measurement_modalities.yaml`, so renaming a column cannot
    defeat it. A genuine cross-wavelength comparison is still possible — this script has
    a legitimate reason to want one — but it must now be asked for explicitly, and the
    caveats are printed either way.
    """
    if axes is not None:
        left, right = axes
        try:
            _MODALITIES.assert_join_comparable(left, right)
        except WavelengthMismatchError as exc:
            if not allow_cross_wavelength:
                raise SystemExit(
                    f"\nREFUSING TO JOIN: {exc}\n\n"
                    f"  This is the defect that produced the retracted round-1/round-2 "
                    f"growth comparison.\n"
                    f"  If the comparison is intended anyway, pass "
                    f"--allow-cross-wavelength; rank-based\n"
                    f"  statistics (Spearman) remain defensible where absolute deltas "
                    f"do not.\n"
                ) from exc
            print(f"  [CROSS-WAVELENGTH JOIN, explicitly allowed] {exc}")
        for note in _MODALITIES.join_caveats(left, right):
            print(f"  [caveat] {note}")

    r1 = _load_replicate_stats(r1_path, measurement, timepoint=timepoint).add_suffix("_r1").rename(
        columns={"Condition_ID_r1": "Condition_ID"}
    )
    r2 = _load_replicate_stats(
        r2_path, r2_measurement or measurement, timepoint=timepoint
    ).add_suffix("_r2").rename(
        columns={"Condition_ID_r2": "Condition_ID"}
    )
    joined = r1.merge(r2, on="Condition_ID", how="inner")
    joined["delta"] = joined["endpoint_mean_r2"] - joined["endpoint_mean_r1"]
    # Combined uncertainty assumes independence — adequate for cross-round comparison.
    joined["combined_sigma"] = np.sqrt(
        joined["endpoint_std_r1"].fillna(0) ** 2 + joined["endpoint_std_r2"].fillna(0) ** 2
    )
    joined["abs_z"] = (joined["delta"].abs() / joined["combined_sigma"]).replace(
        [np.inf, -np.inf], np.nan
    )
    joined["measurement"] = label
    return joined


def summarise(df: pd.DataFrame) -> dict:
    """Compute Spearman ρ, mean |Δ|, fraction inconsistent (z > 2)."""
    paired = df.dropna(subset=["endpoint_mean_r1", "endpoint_mean_r2"])
    if len(paired) < 3:
        return {"n": len(paired), "spearman_rho": float("nan"), "spearman_p": float("nan")}
    rho, p = spearmanr(paired["endpoint_mean_r1"], paired["endpoint_mean_r2"])
    z_flagged = paired[paired["abs_z"] > 2.0]
    return {
        "n": int(len(paired)),
        "spearman_rho": float(rho),
        "spearman_p": float(p),
        "mean_abs_delta": float(paired["delta"].abs().mean()),
        "median_abs_z": float(paired["abs_z"].median()),
        "n_inconsistent_2sigma": int(len(z_flagged)),
        "frac_inconsistent": float(len(z_flagged) / len(paired)),
        "inconsistent_conditions": z_flagged.sort_values("abs_z", ascending=False)
        .head(10)["Condition_ID"]
        .tolist(),
    }


def plot_round1_vs_round2(df: pd.DataFrame, out_pdf: Path, out_png: Path, label: str,
                            timepoint: str = "t2") -> None:
    """Scatter round-1 vs round-2 with y=x diagonal and σ error bars."""
    paired = df.dropna(subset=["endpoint_mean_r1", "endpoint_mean_r2"])
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.errorbar(
        paired["endpoint_mean_r1"],
        paired["endpoint_mean_r2"],
        xerr=paired["endpoint_std_r1"],
        yerr=paired["endpoint_std_r2"],
        fmt="o",
        color="steelblue",
        ecolor="lightgray",
        alpha=0.7,
        markersize=4,
    )
    lo = float(min(paired["endpoint_mean_r1"].min(), paired["endpoint_mean_r2"].min()))
    hi = float(max(paired["endpoint_mean_r1"].max(), paired["endpoint_mean_r2"].max()))
    ax.plot([lo, hi], [lo, hi], "k--", alpha=0.5, label="y = x (reproducible)")

    # Highlight z > 2 conditions
    flagged = paired[paired["abs_z"] > 2.0]
    if len(flagged):
        ax.scatter(
            flagged["endpoint_mean_r1"],
            flagged["endpoint_mean_r2"],
            color="crimson",
            s=40,
            zorder=5,
            label=f"|Δ| > 2σ (n={len(flagged)})",
        )
        # Annotate the top 5 most inconsistent conditions
        for _, row in flagged.sort_values("abs_z", ascending=False).head(5).iterrows():
            ax.annotate(
                row["Condition_ID"],
                (row["endpoint_mean_r1"], row["endpoint_mean_r2"]),
                fontsize=7,
                alpha=0.7,
            )

    ax.set_xlabel(f"Round 1 {label} ({timepoint} mean)")
    ax.set_ylabel(f"Round 2 {label} ({timepoint} mean)")
    ax.set_title(f"Round 1 vs Round 2 — {label} reproducibility")
    ax.legend()
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_pdf)
    plt.savefig(out_png, dpi=150)
    plt.close()


def write_markdown(
    growth_summary: dict,
    nd_summary: dict,
    out_md: Path,
    growth_df: pd.DataFrame,
    nd_df: pd.DataFrame,
    timepoint: str = "t2",
    overwrite: bool = False,
) -> Path:
    """Write the human-readable comparison summary; return the path written."""

    def _fmt(x, dp=3):
        return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{dp}f}"

    lines = [
        "# Round 1 vs Round 2 Reproducibility",
        "",
        f"Same v10 Condition_IDs, two executions ({growth_summary['n']} matched IDs) — but NOT "
        f"the same design: zero designed conditions share even one of the six factor "
f"levels across rounds. Only ctrl_media is replicated identically.",
        "",
        "## Headline reproducibility",
        "",
        "| Measurement | Spearman ρ | p | n | mean &#124;Δ&#124; | conditions with &#124;Δ&#124; > 2σ |",
        "|---|---|---|---|---|---|",
        f"| OD600 (growth, {timepoint}) | {_fmt(growth_summary['spearman_rho'])} | {_fmt(growth_summary.get('spearman_p'), 4)} "
        f"| {growth_summary['n']} | {_fmt(growth_summary.get('mean_abs_delta'))} "
        f"| {growth_summary.get('n_inconsistent_2sigma', 0)} ({_fmt(growth_summary.get('frac_inconsistent', 0.0))}) |",
        f"| Nd_uM (uptake, {timepoint}) | {_fmt(nd_summary['spearman_rho'])} | {_fmt(nd_summary.get('spearman_p'), 4)} "
        f"| {nd_summary['n']} | {_fmt(nd_summary.get('mean_abs_delta'))} "
        f"| {nd_summary.get('n_inconsistent_2sigma', 0)} ({_fmt(nd_summary.get('frac_inconsistent', 0.0))}) |",
        "",
        "## Interpretation",
        "",
    ]

    g_rho = growth_summary["spearman_rho"]
    n_rho = nd_summary["spearman_rho"]
    if g_rho > 0.7 and n_rho > 0.7:
        verdict = (
            "Both axes reproduce strongly (ρ > 0.7). Round-1 conclusions are "
            "robust; safe to commit reagents to round-3 design around the cross-"
            "round winners."
        )
    elif g_rho > 0.5 or n_rho > 0.5:
        verdict = (
            "Moderate reproducibility (ρ in 0.5-0.7 on at least one axis). The "
            "minor recipe adjustments shifted the response surface enough that "
            "round-3 design should anchor on **cross-round consensus** winners, "
            "not single-round Pareto leaders."
        )
    else:
        verdict = (
            "Low reproducibility (ρ < 0.5). Either inter-round drift, organism "
            "physiology, or measurement bias dominates over treatment effects "
            "in this design space. Investigate the inconsistent conditions "
            "before further design iteration."
        )
    lines.append(verdict)
    lines.append("")
    lines.append("### ⚠️ Measurement-modality caveat")
    lines.append("")
    lines.append(
        "Round 1 and round 2 are **not measured on the same instrument**:\n"
        # Quoted as declared, with its evidence (#2132).
        "- Round-1 OD600 = single-channel plate-reader OD at "
        f"{_MODALITIES.get('mod:r1_od600').describe_wavelength()}, 3 manual timepoints.\n"
        "- Round-2 \"OD600\" = Biolog PM08 turbidity at 740 nm, sampled at "
        "~3 h / ~24 h / ~48 h from a 144-timepoint kinetic.\n"
        "- Round-1 \"Nd_uM\" columns hold **uncalibrated arsenazo absorbance** "
        "(values frequently negative, no upstream inverse calibration); round-2 holds "
        "**properly calibrated Nd µM** from the collaborator's per-(plate, timepoint) Miller §5.10 fit.\n"
        "\n"
        "Low ρ CANNOT be attributed to modality alone - CONTESTED 2026-08-02. Round 2 also "
        "changed the MEDIA: zero of the 69 designed conditions match round 1 on even one "
        "of six factors, so the comparison is confounded at the design level and neither "
        "modality nor biology can be isolated. ctrl_media IS replicated identically and "
        "is the one cross-round comparison these data support. "
        "A clean reproduction would re-run round 2's data through round-1's instrument & "
        "pipeline (or vice versa) — that is a separate engineering exercise."
    )
    lines.append("")

    for label, summ, df in (("OD600", growth_summary, growth_df), ("Nd_uM", nd_summary, nd_df)):
        lines.append(f"## {label} — most inconsistent conditions (top 10 by |z|)")
        lines.append("")
        if not summ.get("inconsistent_conditions"):
            lines.append("None — all matched conditions agree within 2σ.")
            lines.append("")
            continue
        flagged = df[df["Condition_ID"].isin(summ["inconsistent_conditions"])]
        flagged = flagged.sort_values("abs_z", ascending=False)
        lines.append(f"| Condition | r1 {timepoint} ± σ | r2 {timepoint} ± σ | Δ | |z| |")
        lines.append("|---|---|---|---|---|")
        for _, r in flagged.iterrows():
            lines.append(
                f"| {r['Condition_ID']} "
                f"| {r['endpoint_mean_r1']:.3f} ± {r['endpoint_std_r1']:.3f} "
                f"| {r['endpoint_mean_r2']:.3f} ± {r['endpoint_std_r2']:.3f} "
                f"| {r['delta']:+.3f} | {r['abs_z']:.2f} |"
            )
        lines.append("")

    return _write_report(out_md, "\n".join(lines), overwrite=overwrite)


def _write_report(out_md: Path, text: str, overwrite: bool) -> Path:
    """Write the report, but not over an existing one it would change (#2157, #2176).

    The report on disk is the historical one whose sha256 two prereg inventories pin
    (provenance/prereg/historical_activities_*.json). A rerun after a template change
    writes `<name>.regenerated.md` beside it instead and says so, unless
    `--overwrite-report` is given. The replay harness restores the directory afterwards,
    so the extra file does not outlive a replay. The comparison is by bytes, and a report
    that is already identical is not written at all, so its bytes cannot change.
    """
    data = text.encode("utf-8")
    if out_md.exists() and out_md.read_bytes() == data:
        return out_md  # identical: nothing to write, with or without --overwrite-report
    if out_md.exists() and not overwrite:
        beside = out_md.with_name(f"{out_md.stem}.regenerated{out_md.suffix}")
        _replace_file(beside, data)
        print(
            f"  [report kept] {out_md} differs from this run's report, which was written "
            f"to {beside} instead; pass --overwrite-report to replace it."
        )
        return beside
    _replace_file(out_md, data)
    return out_md


def _replace_file(path: Path, data: bytes) -> None:
    """Write `data` to a new file and rename it onto `path`.

    A symlink or hard link already at `path` is replaced, never written through, so a
    link to the pinned report cannot carry this run's text into it (#2176). The new file
    keeps the permission bits of the file it replaces, or gets the process's default
    mode (#2187), and the temporary file is one this call created, so nothing else is
    ever removed (#2186).
    """
    if path.exists():
        mode = stat.S_IMODE(path.stat().st_mode)
    else:
        umask = os.umask(0)
        os.umask(umask)
        mode = 0o666 & ~umask
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        tmp.chmod(mode)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def build_parser(registry: ModalityRegistry = _MODALITIES) -> argparse.ArgumentParser:
    """The command line; the cross-wavelength help quotes each round's declaration (#2164)."""
    r1_growth = registry.resolve(*GROWTH_AXES[0]).describe_wavelength()
    r2_growth = registry.resolve(*GROWTH_AXES[1]).describe_wavelength()
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--r1-growth",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument(
        "--r1-nd",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument(
        "--r2-growth",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument(
        "--r2-nd",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv"
        ),
    )
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round1_vs_round2"))
    p.add_argument(
        "--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2",
        help="Endpoint timepoint to compare. Default t2 (6 h) — canonical "
             "after the round-2 abiotic-correction analysis.",
    )
    p.add_argument(
        "--allow-cross-wavelength",
        action="store_true",
        help="Proceed even when the two sides have different declared wavelengths "
             f"(declared now: round-1 growth {r1_growth}, round-2 Biolog growth "
             f"{r2_growth}). A cross-wavelength join's absolute deltas are not "
             "meaningful; quote only rank statistics from it.",
    )
    p.add_argument(
        "--overwrite-report",
        action="store_true",
        help="Replace an existing REPRODUCIBILITY_REPORT.md that this run would change; "
             "by default the new report is written beside it (#2157).",
    )
    return p


def main() -> int:
    args = build_parser().parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    tp = args.endpoint_timepoint

    # The (column, context) pairs each side ACTUALLY measures — not what its column is
    # called. Round-2 growth statistics carry a column named `OD600` that holds Biolog
    # 740 nm turbidity, which is the whole reason this guard exists.
    # measurement is resolved per side now: round-1 growth keeps the generic OD600_*
    # (its 600 nm is attested by the operator, not instrument-recorded, and was
    # inferred until 2026-12-14, #2234, so the name stays deliberately non-committal), while
    # round-2 Biolog growth is Abs740_* since 2026-07-29 — issue #84. _load_replicate_stats
    # falls back to OD600_* so directories built before the rename still load.
    growth = compare(
        args.r1_growth, args.r2_growth, "OD600", "OD600", timepoint=tp,
        r2_measurement="Abs740",
        axes=GROWTH_AXES,
        allow_cross_wavelength=args.allow_cross_wavelength,
    )
    nd = compare(
        args.r1_nd, args.r2_nd, "Nd_uM", "Nd_uM", timepoint=tp,
        axes=(("Nd_uM", "round1_nd"), ("Nd_uM_remaining_t2", "round2_arsenazo")),
        allow_cross_wavelength=args.allow_cross_wavelength,
    )

    growth.to_csv(args.output_dir / "growth_compare.tsv", sep="\t", index=False)
    nd.to_csv(args.output_dir / "nd_compare.tsv", sep="\t", index=False)

    plot_round1_vs_round2(
        growth,
        args.output_dir / "scatter_OD600_round1_vs_round2.pdf",
        args.output_dir / "scatter_OD600_round1_vs_round2.png",
        f"OD600 ({tp})",
        timepoint=tp,
    )
    plot_round1_vs_round2(
        nd,
        args.output_dir / "scatter_Nd_uM_round1_vs_round2.pdf",
        args.output_dir / "scatter_Nd_uM_round1_vs_round2.png",
        f"Nd_uM remaining ({tp})",
        timepoint=tp,
    )

    g_summary = summarise(growth)
    n_summary = summarise(nd)
    write_markdown(
        g_summary, n_summary, args.output_dir / "REPRODUCIBILITY_REPORT.md", growth, nd,
        timepoint=tp, overwrite=args.overwrite_report,
    )

    print(f"Growth: ρ={g_summary['spearman_rho']:.3f} (n={g_summary['n']}), "
          f"{g_summary['n_inconsistent_2sigma']} conditions >2σ")
    print(f"Nd:     ρ={n_summary['spearman_rho']:.3f} (n={n_summary['n']}), "
          f"{n_summary['n_inconsistent_2sigma']} conditions >2σ")
    print(f"\n✓ Reports in {args.output_dir}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
