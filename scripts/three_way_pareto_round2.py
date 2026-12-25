"""Three-way Pareto frontier on round-2 DBTL2 data.

Joins three round-2 ``replicate_statistics_absolute.tsv`` files on
``Condition_ID`` and identifies the non-dominated set across:

- **biomass** — cell density, **maximise** (named by resolved wavelength: Abs740 for the
  Biolog file, OD600 for the same-well 600 nm file; #306)
- **Abs590 (Biolog)** — 2nd biomass OD wavelength (590 nm, not redox — #263), **maximise**
- **Nd_uM remaining (arsenazo III)** — supernatant lanthanide, **minimise**
  (lower remaining = more biological uptake)

A condition is Pareto-optimal iff no other condition is ≥ on every objective
and > on at least one. The 3-way frontier is more selective than the 2-way
``analyze_response_surfaces.py`` output and is the right anchor set for
round-3 design.

Usage::

    uv run python scripts/three_way_pareto_round2.py \\
        --od600 outputs/.../v10_..._round2_results_replicate_statistics_absolute.tsv \\
        --abs590 outputs/.../v10_..._round2_results_redox_replicate_statistics_absolute.tsv \\
        --nd outputs/.../v10_..._round2_results_asezuran_replicate_statistics_absolute.tsv \\
        --output-dir outputs/round2_3way_pareto

If invoked with no arguments, the defaults point at the v10 round-2 dirs.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401 — registers 3D projection


def _load_endpoint_mean(
    path: Path,
    measurement: str,
    timepoint: str = "t2",
    fallback: Optional[str] = None,
) -> tuple[pd.DataFrame, str]:
    """Load Condition_ID + endpoint mean; return ``(df, endpoint_colname)``.

    ``timepoint`` is "t1", "t2", or "t3". Defaults to t2 (the canonical
    round-2 endpoint after the abiotic-correction analysis showed t2
    is the cleanest paired measurement; t3 lacks abiotic data, t1 is
    biased by arsenazo equilibration).

    The output column is named by the **actually resolved** wavelength, not the
    requested ``measurement`` (#306 / B6): asking for "OD600" against a Biolog
    growth file that carries ``Abs740_*`` returns an ``Abs740_endpoint`` column,
    so a 740 nm value is never emitted under a 600 nm (OD600) name. The legacy
    ``OD600_*`` placeholder still resolves for files postprocess never renamed.
    """
    df = pd.read_csv(path, sep="\t")
    primary = f"{measurement}_{timepoint}_absolute_mean"
    fb = f"{fallback}_{timepoint}_absolute_mean" if fallback else None
    legacy = f"OD600_{timepoint}_absolute_mean"
    if primary in df.columns:
        col, prefix = primary, measurement
    elif fallback is not None and fb is not None and fallback and fb in df.columns:
        # Separate, explicitly-narrowed assignments (#397): CI's mypy flagged the
        # former tuple assignment `col, prefix = fb, fallback` as str|None -> str
        # while the local run (same mypy 1.19.1) did not; this shape narrows under
        # both. `fallback` keeps its truthiness check so "" still skips.
        col = fb
        prefix = fallback
    elif measurement == "OD600" and f"Abs740_{timepoint}_absolute_mean" in df.columns:
        # BIOMASS-ONLY (#84 / #310): Abs740 is a valid storage for the growth axis
        # (a Biolog file the #84 rename gave Abs740_* names), so it resolves ONLY for the
        # biomass "OD600" request. Name the endpoint Abs740, not OD600 — the value is a
        # 740 nm reading (#306). Nd_uM/Abs590 never resolve to Abs740.
        col, prefix = f"Abs740_{timepoint}_absolute_mean", "Abs740"
    elif legacy in df.columns:
        col, prefix = legacy, "OD600"
    else:
        raise KeyError(f"No {timepoint} mean column in {path} for measurement={measurement}")
    # Dynamic naming is BIOMASS-ONLY (#310). ONLY the biomass "OD600" request may produce an
    # Abs740 output name; every other measurement normalizes to its requested semantic name,
    # even if a caller-supplied fallback resolved the storage column to Abs740. So a Nd/Abs590
    # value is never emitted as Abs740_, and the same-well OD600 biomass stays OD600_.
    out_prefix = "Abs740" if (measurement == "OD600" and prefix == "Abs740") else measurement
    endpoint_col = f"{out_prefix}_endpoint"
    return df[["Condition_ID", col]].rename(columns={col: endpoint_col}), endpoint_col


def three_way_pareto(
    df: pd.DataFrame,
    columns: list[str],
    maximize: list[bool],
) -> pd.DataFrame:
    """Compute the Pareto frontier across three objectives. O(n²) — fine for n≈70."""
    vals = df[columns].to_numpy()
    n = len(vals)
    mask = np.ones(n, dtype=bool)
    for i in range(n):
        for j in range(n):
            if i == j or not mask[i]:
                continue
            # j dominates i if j is at-least-as-good on all, strictly better on ≥1.
            geq = True
            strictly = False
            for k, max_k in enumerate(maximize):
                a = vals[j, k]
                b = vals[i, k]
                if max_k:
                    if a < b:
                        geq = False
                        break
                    if a > b:
                        strictly = True
                else:
                    if a > b:
                        geq = False
                        break
                    if a < b:
                        strictly = True
            if geq and strictly:
                mask[i] = False
    return df[mask].copy()


def plot_3d(df: pd.DataFrame, pareto: pd.DataFrame, out_pdf: Path, out_png: Path,
            bio_col: str = "Abs740_endpoint",
            timepoint: str = "t2", biomass_label: str = "740 nm") -> None:
    fig: Figure = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(111, projection="3d")
    ax.scatter(
        df[bio_col], df["Abs590_endpoint"], df["Nd_uM_endpoint"],
        alpha=0.4, s=22, c="steelblue", label="All conditions",
    )
    ax.scatter(
        pareto[bio_col], pareto["Abs590_endpoint"], pareto["Nd_uM_endpoint"],
        alpha=0.95, s=70, c="crimson", marker="D", label=f"Pareto (n={len(pareto)})",
    )
    for _, r in pareto.iterrows():
        ax.text(
            r[bio_col], r["Abs590_endpoint"], r["Nd_uM_endpoint"],
            f"  {r['Condition_ID']}", fontsize=7,
        )
    ax.set_xlabel(f"{bio_col.replace('_endpoint', '')} {timepoint} ({biomass_label} biomass, max)")
    ax.set_ylabel(f"Abs590 {timepoint} (2nd biomass OD, max)")
    ax.set_zlabel(f"Nd_uM remaining {timepoint} (min)")
    ax.set_title(f"Three-way Pareto frontier — round 2 (DBTL2), endpoint = {timepoint}")
    ax.legend(loc="upper left")
    plt.tight_layout()
    plt.savefig(out_pdf)
    plt.savefig(out_png, dpi=150)
    plt.close(fig)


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
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round2_3way_pareto"))
    p.add_argument(
        "--biomass-label", default=None,
        help="Wavelength/provenance label for the biomass axis. Auto-detected from "
             "--od600 when omitted.",
    )
    p.add_argument(
        "--allow-mismatched-axes", action="store_true",
        help="Permit pairing a non-same-well biomass axis with the arsenazo Nd readout. "
             "This reproduces the RETRACTED round-2 frontier and is refused by default.",
    )
    p.add_argument(
        "--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2",
        help="Replicate-statistics timepoint to treat as the analysis endpoint. "
             "Default t2 (6 h): cleanest paired-control measurement after the "
             "abiotic-correction analysis. t3 (9 h) lacks paired abiotic; t1 "
             "(3 h) is biased by arsenazo equilibration.",
    )
    args = p.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    tp = args.endpoint_timepoint

    # The biomass axis label used to be hardcoded "740 nm" — the Biolog wavelength —
    # so running this on the arsenazo plate's own 600 nm read produced a figure that
    # described its own axis as a measurement from the other plate. Derive it instead.
    samewell = "samewell" in str(args.od600).lower()
    biomass_label = args.biomass_label or ("600 nm, same well as the Nd read" if samewell
                                           else "740 nm")

    # The retracted round-2 frontier paired 24 h Biolog biomass with 6 h arsenazo Nd:
    # two plates, two time bases, describing no culture that ever existed. The --od600
    # DEFAULT is still the Biolog file, so anyone told to "regenerate on the same-well
    # axis" who runs this with defaults silently reproduces the retracted pairing. Refuse
    # rather than warn: a warning scrolls past, and this exact defect has already reached
    # a manuscript figure once.
    nd_is_arsenazo = "asezuran" in str(args.nd).lower() or "arsenazo" in str(args.nd).lower()
    if nd_is_arsenazo and not samewell and not args.allow_mismatched_axes:
        print(
            "REFUSING to pair a non-same-well biomass axis with the arsenazo Nd readout.\n"
            f"  --od600 {args.od600}\n"
            f"  --nd    {args.nd}\n"
            "The Biolog and arsenazo plates are different physical plates on different\n"
            "time bases (Biolog sampled at [3, 24, last] h; arsenazo at [3, 6, 9] h), so\n"
            "joining them per condition describes no culture that ever existed. This is\n"
            "the pairing the project RETRACTED — see outputs/round2_mc_pareto/\n"
            "RETRACTED_PAIRING.md.\n\n"
            "Use the same-well statistics instead:\n"
            "  --od600 outputs/plate_designs_v10_maxprooptblock_long__round2_results_"
            "asezuran_samewell_od600_experimental_analysis_absolute/\n"
            "          v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_"
            "replicate_statistics_absolute.tsv\n\n"
            "To reproduce the retracted figure deliberately, pass --allow-mismatched-axes.",
            file=sys.stderr,
        )
        return 2

    # The biomass endpoint column is named by its RESOLVED wavelength (Abs740 for the
    # Biolog file, OD600 for the same-well 600 nm file) so a 740 nm value is never
    # written under an OD600 name (#306 / B6).
    od600, bio_col = _load_endpoint_mean(args.od600, "OD600", timepoint=tp)
    abs590, _ = _load_endpoint_mean(args.abs590, "Abs590", timepoint=tp, fallback="OD600")
    nd, _ = _load_endpoint_mean(args.nd, "Nd_uM", timepoint=tp, fallback="OD600")
    axes = [bio_col, "Abs590_endpoint", "Nd_uM_endpoint"]
    joined = od600.merge(abs590, on="Condition_ID").merge(nd, on="Condition_ID")
    # Drop conditions where any axis is NaN (e.g., the masked Nd t1 when tp=t1).
    joined = joined.dropna(subset=axes)
    joined.to_csv(args.output_dir / f"joined_{tp}_means.tsv", sep="\t", index=False)

    pareto = three_way_pareto(joined, columns=axes, maximize=[True, True, False])
    pareto = pareto.sort_values(axes, ascending=[False, False, True])
    pareto.to_csv(args.output_dir / "pareto_3way.tsv", sep="\t", index=False)

    plot_3d(
        joined, pareto,
        args.output_dir / "pareto_3way_scatter.pdf",
        args.output_dir / "pareto_3way_scatter.png",
        bio_col=bio_col,
        timepoint=tp,
        biomass_label=biomass_label,
    )

    # Pairwise Pearson correlations between the three axes.
    corr = joined[axes].corr()
    corr.to_csv(args.output_dir / f"pairwise_correlation_{tp}.tsv", sep="\t")

    bio_name = bio_col.replace("_endpoint", "")
    print(f"Total conditions joined: {len(joined)}")
    print(f"Three-way Pareto frontier: {len(pareto)} conditions  (endpoint={tp})")
    print()
    print(f"Pairwise Pearson r ({tp} means):")
    print(corr.round(3).to_string())
    print()
    print(f"Pareto winners (ranked by {bio_name} {tp} desc):")
    for _, r in pareto.iterrows():
        print(
            f"  {r['Condition_ID']:12s}  {bio_name}={r[bio_col]:.3f}  "
            f"Abs590={r['Abs590_endpoint']:.3f}  Nd_remaining={r['Nd_uM_endpoint']:+.3f}"
        )
    print()
    print(f"✓ Outputs in {args.output_dir}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
