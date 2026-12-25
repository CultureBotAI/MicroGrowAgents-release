"""Independently refit the arsenazo absorbance→µM calibration and compare.

`gap:r2_arsenazo_calibration_not_reimplemented` records that the conversion from
660 nm absorbance to Nd µM was computed with collaborator code that is not in this
repository, while every µM figure in the Nd arm depends on it. That is the one step
in the chain nothing checks.

It is checkable, because the inputs were retained: ``master_wide_with_nd_predictions.csv``
carries all 48 row-B standard wells — 4 plates × 4 Nd doses (1.875 / 3.75 / 7.5 /
15 µM) × 3 replicates — with ``abs660`` at every timepoint.

**Why this matters more than it looks.** A systematic calibration error is invisible
in the results we normally read. It shifts every condition by the same factor, so
rankings, Pareto membership and winner sets are all undisturbed; only the absolute
µM magnitudes move — and those are what the manuscript reports. The project's primary
Nd test was deliberately built calibration-free (a within-plate contrast on raw
absorbance, where the per-plate calibration cancels exactly), so the negative result
does not depend on this. The reported magnitudes do.

What this script therefore looks for, in priority order:

1. **A systematic offset** between refitted and delivered µM — the finding that would
   matter. Scatter is expected and uninteresting; a consistent multiplicative or
   additive shift is not.
2. **Per-plate calibration quality** (slope, intercept, R²), since the round-2 README
   flags t1 as unequilibrated with a lower slope. Disagreement at t1 confirms a known
   artifact rather than a new one, and is reported as such.

Run::

    just refit-arsenazo-calibration          # writes outputs/round2_arsenazo_calibration_refit/

Read-only with respect to every existing output: this writes to its own directory and
touches nothing the delivered analysis produced.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = REPO_ROOT / (
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
    "master_wide_with_nd_predictions.csv"
)
DEFAULT_OUT = REPO_ROOT / "outputs/round2_arsenazo_calibration_refit"

STANDARD_RE = re.compile(r"^Nd_[\d.]+uM$")
TIMEPOINTS = ("t1", "t2", "t3")

# The README states t1 is not equilibrated: the colour reaction has not finished, so
# the t1 standards give a shallower slope and worse fit. Disagreement there is a
# CONFIRMED known artifact, not a new finding, and is labelled that way in the report
# so it cannot be mistaken for evidence against the delivered values.
KNOWN_ARTIFACT_TIMEPOINTS = {"t1"}


def load(source: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (standards, samples) from the delivered wide table."""
    d = pd.read_csv(source)
    is_std = d["Condition_ID"].astype(str).str.match(STANDARD_RE)
    return d[is_std].copy(), d[~is_std].copy()


def fit_per_plate(standards: pd.DataFrame, timepoint: str) -> pd.DataFrame:
    """Fit ``abs660 = m*[Nd] + b`` per plate, with outlier rejection, then invert.

    THE FIT DIRECTION IS NOT ARBITRARY and getting it wrong produces a false alarm.
    The round-2 README specifies ``abs660 = m*[Nd] + b`` — absorbance regressed ON
    concentration, the standard analytical-chemistry direction, since concentration is
    the controlled variable and absorbance the measured one — and then back-calculates
    each sample as ``(abs660 - b) / m``.

    A first version of this script regressed the other way (concentration on
    absorbance) and reported a SYSTEMATIC discrepancy at every timepoint. That was an
    artifact of the estimator, not a defect in the delivered values: regressing y on x
    and x on y give lines differing by a factor of R^2, and the observed ratio (0.956
    at t2) matched the t2 R^2 almost exactly. Reversed-regression is a textbook trap
    and it produced exactly the finding one would want to be true.

    Outlier rejection follows the README: drop |studentised residual| > 2.5, at most
    one per concentration triplicate.
    """
    rows = []
    for plate, grp in standards.groupby("Plate"):
        conc = pd.to_numeric(grp["Nd_target_uM"], errors="coerce")
        absb = pd.to_numeric(grp[f"abs660_{timepoint}"], errors="coerce")
        ok = conc.notna() & absb.notna()
        if ok.sum() < 3:
            continue
        x, y = conc[ok], absb[ok]                       # x = concentration, y = absorbance

        keep = pd.Series(True, index=x.index)
        for _ in range(2):                              # one rejection pass, then refit
            m, b = np.polyfit(x[keep], y[keep], 1)
            resid = y[keep] - (m * x[keep] + b)
            sd = resid.std(ddof=2)
            if not sd or np.isnan(sd):
                break
            stud = (resid / sd).abs()
            drop = pd.Series(False, index=keep.index)
            for _c, idx in x[keep].groupby(x[keep]).groups.items():
                sub = stud.loc[[i for i in idx if i in stud.index]]
                worst = sub[sub > 2.5]
                if len(worst):                          # at most one per triplicate
                    drop.loc[worst.idxmax()] = True
            if not drop.any():
                break
            keep &= ~drop

        m, b = np.polyfit(x[keep], y[keep], 1)
        pred = m * x[keep] + b
        ss_res = float(((y[keep] - pred) ** 2).sum())
        ss_tot = float(((y[keep] - y[keep].mean()) ** 2).sum())
        rows.append({
            "timepoint": timepoint,
            "Plate": plate,
            "n_standards": int(keep.sum()),
            "n_dropped": int((~keep).sum()),
            "m_abs_per_uM": float(m),
            "b_abs": float(b),
            "r2": 1.0 - ss_res / ss_tot if ss_tot else float("nan"),
            # Reported in uM so it is comparable to the effects being sought.
            "residual_sd_uM": float(np.sqrt(ss_res / max(keep.sum() - 2, 1)) / m) if m else float("nan"),
        })
    return pd.DataFrame(rows)


def apply_and_compare(
    samples: pd.DataFrame, fits: pd.DataFrame, timepoint: str
) -> pd.DataFrame:
    """Apply the refitted calibration to sample wells and diff against delivered."""
    by_plate = fits.set_index("Plate")
    out = []
    for _, row in samples.iterrows():
        plate = row["Plate"]
        if plate not in by_plate.index:
            continue
        a = pd.to_numeric(pd.Series([row.get(f"abs660_{timepoint}")]), errors="coerce").iloc[0]
        delivered = pd.to_numeric(
            pd.Series([row.get(f"Nd_uM_remaining_{timepoint}")]), errors="coerce"
        ).iloc[0]
        if pd.isna(a) or pd.isna(delivered):
            continue
        f = by_plate.loc[plate]
        # Back-calculate exactly as the README does: (abs660 - b) / m.
        refit = (a - float(f["b_abs"])) / float(f["m_abs_per_uM"])
        out.append({
            "Condition_ID": row["Condition_ID"], "Plate": plate, "timepoint": timepoint,
            "abs660": a, "delivered_uM": delivered, "refit_uM": refit,
            "difference_uM": refit - delivered,
        })
    return pd.DataFrame(out)


def summarise(cmp_df: pd.DataFrame, timepoint: str) -> dict:
    """Distinguish a systematic offset from ordinary scatter."""
    d = cmp_df[cmp_df.timepoint == timepoint]
    if d.empty:
        return {}
    diff = d["difference_uM"]
    # A ratio near 1 with a near-zero intercept means the two calibrations agree up to
    # noise. A consistent ratio away from 1 is the systematic error worth escalating.
    slope, intercept = np.polyfit(d["delivered_uM"], d["refit_uM"], 1)
    return {
        "timepoint": timepoint,
        "n_wells": int(len(d)),
        "mean_difference_uM": float(diff.mean()),
        "median_difference_uM": float(diff.median()),
        "sd_difference_uM": float(diff.std()),
        "max_abs_difference_uM": float(diff.abs().max()),
        "refit_vs_delivered_slope": float(slope),
        "refit_vs_delivered_intercept_uM": float(intercept),
        "systematic": bool(abs(slope - 1.0) > 0.02 or abs(intercept) > 0.10),
        "known_artifact_timepoint": timepoint in KNOWN_ARTIFACT_TIMEPOINTS,
    }


def render(fits: pd.DataFrame, summaries: list[dict]) -> str:
    L = [
        "# Arsenazo calibration — independent refit vs delivered values",
        "",
        "Refits abs660 -> Nd µM per plate and timepoint from the 48 retained row-B",
        "standard wells, applies it to the sample wells, and compares against the",
        "collaborator's delivered `Nd_uM_remaining_*`.",
        "",
        "**What a reader should take from this.** A systematic offset would be the",
        "finding; scatter would not. A calibration error shifts every condition together,",
        "leaving rankings and Pareto membership undisturbed while moving the absolute µM",
        "magnitudes the manuscript reports. The project's primary Nd test is",
        "calibration-free by construction, so the negative result does not rest on this.",
        "",
        "## Per-plate calibration",
        "",
        "| timepoint | plate | n kept | m (abs/µM) | b (abs) | R² | resid SD (µM) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in fits.iterrows():
        L.append(
            f"| {r.timepoint} | {int(r.Plate)} | {int(r.n_standards)} ({int(r.n_dropped)} dropped) | "
            f"{r.m_abs_per_uM:.5f} | {r.b_abs:+.4f} | {r.r2:.4f} | "
            f"{r.residual_sd_uM:.3f} |"
        )
    L += ["", "## Refit vs delivered", "",
          "| timepoint | n | mean Δ (µM) | SD Δ | max |Δ| | slope | intercept | verdict |",
          "|---|---:|---:|---:|---:|---:|---:|---|"]
    for s in summaries:
        if not s:
            continue
        if s["systematic"]:
            verdict = ("**SYSTEMATIC** — known t1 artifact" if s["known_artifact_timepoint"]
                       else "**SYSTEMATIC — investigate**")
        else:
            verdict = "agrees within scatter"
        L.append(
            f"| {s['timepoint']} | {s['n_wells']} | {s['mean_difference_uM']:+.4f} | "
            f"{s['sd_difference_uM']:.4f} | {s['max_abs_difference_uM']:.4f} | "
            f"{s['refit_vs_delivered_slope']:.4f} | "
            f"{s['refit_vs_delivered_intercept_uM']:+.4f} | {verdict} |"
        )
    L += ["", "*Verdict threshold: |slope − 1| > 0.02 or |intercept| > 0.10 µM.*", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    standards, samples = load(args.source)
    print(f"  {len(standards)} standard wells, {len(samples)} sample wells")

    fits = pd.concat([fit_per_plate(standards, t) for t in TIMEPOINTS], ignore_index=True)
    cmp_df = pd.concat(
        [apply_and_compare(samples, fits[fits.timepoint == t], t) for t in TIMEPOINTS],
        ignore_index=True,
    )
    summaries = [summarise(cmp_df, t) for t in TIMEPOINTS]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    fits.to_csv(args.output_dir / "calibration_fits.tsv", sep="\t", index=False)
    cmp_df.to_csv(args.output_dir / "refit_vs_delivered.tsv", sep="\t", index=False)
    (args.output_dir / "CALIBRATION_REFIT_REPORT.md").write_text(render(fits, summaries))

    for s in summaries:
        if not s:
            continue
        tag = "SYSTEMATIC" if s["systematic"] else "agrees"
        note = " (known t1 artifact)" if s["systematic"] and s["known_artifact_timepoint"] else ""
        print(
            f"  {s['timepoint']}: slope {s['refit_vs_delivered_slope']:.4f}, "
            f"intercept {s['refit_vs_delivered_intercept_uM']:+.4f} uM, "
            f"mean diff {s['mean_difference_uM']:+.4f} uM -> {tag}{note}"
        )
    print(f"\n-> {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
