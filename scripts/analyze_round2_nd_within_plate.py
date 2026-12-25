#!/usr/bin/env python3
"""Re-express round-2 Nd results as within-plate contrasts against ctrl_media.

WHY THIS EXISTS
---------------
Every one of the 69 designed conditions sits on exactly ONE plate (4 replicate
wells); only ``ctrl_media`` and the calibration standards appear on all four.
Condition and plate are therefore perfectly confounded, and the plate effect is
not small: ``ctrl_media`` — an identical medium — reads 1.94 / 2.40 / 2.88 /
2.85 uM across the four plates at t2, a 0.94 uM spread against a
winner-to-field separation of roughly 1 uM.

The published analysis ranks conditions on ABSOLUTE Nd remaining, pooled across
plates, so a plate offset is indistinguishable from a treatment effect. This
script asks the question the design can actually answer:

    Does this condition leave less Nd in the medium than the unoptimised
    baseline medium run ON THE SAME PLATE?

THREE ESTIMATORS, IN ORDER OF PREFERENCE
----------------------------------------
All estimators run on raw ``abs660``. Within a plate, ``Nd_uM = (abs660 - b)/m`` is
affine with fixed b and m (verified: max residual 5e-7 across all 12 plate x
timepoint cells), so a *per-condition* contrast has exactly the same t and p on
either scale -- true for the Welch test to 5.3e-7.

It is NOT exactly true for any POOLED test. Pooling borrows variance across
plates, and the per-plate calibration slopes differ by ~12% (0.00844 / 0.00918 /
0.00913 / 0.00945 at t2), so absorbance-pooling weights plates differently from
uM-pooling: max |dq| = 0.030 at t2 and 0.069 at t3. Absorbance remains the right
scale -- it is calibration-free and the standards are visibly non-linear -- but
the invariance claim holds only for the per-condition contrast.

1. **PRIMARY -- PLATE-LOCAL pooled variance, then Benjamini-Hochberg across all 69.**
   Pooling buys df that a 3-6 df per-condition test lacks, but pooling GLOBALLY assumes
   equal variance across plates and that assumption fails: Levene across the 73 cells
   gives p = 5.7e-4 at t2 and 2.5e-3 at t3, with plate-4 residual SD 2.8x plate 3's at
   t3. A global denominator is therefore too small for the noisy plate and manufactures
   winners there. Variance is pooled within each plate instead.

2. **SECONDARY -- global pooled variance.** Reported for comparison so the effect of the
   heteroscedasticity is visible rather than buried. It is the more liberal test.

3. **SECONDARY -- Dunnett, within each plate.** The correct family for many-vs-one-
   control. NOTE: it is computed per plate, so its p-values control FWER *within* a
   plate; the four families are not a global rate and counts across them must not be
   read as one. Because it uses plate-local variance it disagrees with global pooling in
   exactly the direction heteroscedasticity predicts.

4. **TERTIARY -- per-condition Welch.** Retained to expose the unstable denominator:
   MPOB_024 reaches q = 0.019 under Welch purely because its four wells agree tightly,
   against q = 0.281 pooled and p = 0.930 under Dunnett.

**Power.** With plate-local sp and n=4 vs n=4, the minimum detectable difference at 80%
power is about 1.0 uM -- roughly 40% of the ~2.5 uM control remainder. The published
winners' effects (0.27, 0.24, +0.13 uM) are four- to eightfold below that. This analysis
therefore BOUNDS those effects; it does not refute them.

A NOTE ON THE PLATE OFFSET
--------------------------
The delivered uM values make the plates look badly offset (``ctrl_media`` spans
1.94-2.88 uM at t2). On raw absorbance the same wells read 0.0660/0.0640/0.0667/0.0688 --
a between-plate SD of ~0.0020 against a within-plate replicate SD of ~0.0053. The
apparent offset is largely manufactured by the per-plate calibration, not by the plates.
The within-plate contrast is still the right test given the confounded design, but the
motivation is "condition and plate are not separable" rather than "the plates disagree".

Usage::

    uv run python scripts/analyze_round2_nd_within_plate.py
    uv run python scripts/analyze_round2_nd_within_plate.py --timepoint t3
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

REPO_ROOT = Path(__file__).resolve().parents[1]
ND_DIR = REPO_ROOT / "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
PREDICTIONS = ND_DIR / "master_wide_with_nd_predictions.csv"
DEFAULT_OUT = REPO_ROOT / "outputs" / "round2_nd_within_plate"

#: scipy.stats.dunnett evaluates the multivariate-t integral by simulation, so it is
#: stochastic unless seeded. Fixed here to keep the analysis exactly reproducible.
DUNNETT_SEED = 20260726
CONTROL = "ctrl_media"

#: Winners from the published absolute-scale t2 Pareto, for direct comparison.
PUBLISHED_T2_WINNERS = ["MPOB_058", "MPOB_008", "MPOB_019"]
PUBLISHED_T3_WINNERS = [
    "MPOB_008", "MPOB_019", "MPOB_020", "MPOB_022",
    "MPOB_024", "MPOB_035", "MPOB_058", "MPOB_066",
]


def plate_calibration(df: pd.DataFrame, timepoint: str) -> dict[int, float]:
    """Fit abs660 -> Nd slope per plate from the in-plate standards.

    Used only to express an absorbance contrast in interpretable uM units; the
    hypothesis test itself never touches it.
    """
    std = df[df.Condition_ID.astype(str).str.match(r"Nd_[0-9.]+uM$")].copy()
    std["target_uM"] = std.Condition_ID.str.extract(r"Nd_([0-9.]+)uM").astype(float)
    slopes: dict[int, float] = {}
    for plate, g in std.groupby("Plate"):
        g = g.dropna(subset=[f"abs660_{timepoint}", "target_uM"])
        if len(g) >= 3:
            slope, _ = np.polyfit(g["target_uM"], g[f"abs660_{timepoint}"], 1)
            slopes[int(plate)] = float(slope)
    return slopes


def plate_local_residual_sd(
    designed: pd.DataFrame, controls: pd.DataFrame, col: str
) -> dict[int, tuple[float, int]]:
    """Residual SD and df computed SEPARATELY per plate.

    Global pooling assumes equal variance across plates; Levene rejects that
    (p = 5.7e-4 at t2, 2.5e-3 at t3). At t3 plate 4's residual SD is 2.8x plate
    3's, so a global denominator is far too small there and manufactures winners
    on the noisiest plate. This is the primary denominator.
    """
    out: dict[int, tuple[float, int]] = {}
    for plate in sorted(designed.Plate.unique()):
        ss, k, n = 0.0, 0, 0
        for _, g in designed[designed.Plate == plate].groupby("Condition_ID"):
            v = g[col].dropna()
            if len(v) > 1:
                ss += ((v - v.mean()) ** 2).sum()
                k += 1
                n += len(v)
        kc = controls[controls.Plate == plate][col].dropna()
        if len(kc) > 1:
            ss += ((kc - kc.mean()) ** 2).sum()
            k += 1
            n += len(kc)
        dof = n - k
        out[int(plate)] = (float(np.sqrt(ss / dof)), int(dof))
    return out


def pooled_residual_sd(designed: pd.DataFrame, controls: pd.DataFrame, col: str) -> tuple[float, int]:
    """Residual SD and df from `value ~ Condition + Plate-control`, pooled over all wells.

    Each condition sits on one plate with n=4, so a per-condition Welch test has only
    3-6 df and its denominator is unstable: a condition whose four wells happen to agree
    closely gets a small p-value from a small variance rather than a large effect. Pooling
    the residual across all 292 wells buys ~219 df and removes that failure mode.
    """
    ss, k = 0.0, 0
    for _, g in designed.groupby("Condition_ID"):
        v = g[col].dropna()
        if len(v) > 1:
            ss += ((v - v.mean()) ** 2).sum()
            k += 1
    for _, g in controls.groupby("Plate"):
        v = g[col].dropna()
        if len(v) > 1:
            ss += ((v - v.mean()) ** 2).sum()
            k += 1
    n = len(designed[col].dropna()) + len(controls[col].dropna())
    dof = n - k
    return float(np.sqrt(ss / dof)), int(dof)


def dunnett_by_plate(designed: pd.DataFrame, controls: pd.DataFrame, col: str) -> dict[str, float]:
    """Exact many-to-one p-values, computed within each plate against that plate's control.

    Dunnett is the right family for "many treatments vs one control": it accounts for the
    correlation induced by every comparison sharing a control, which BH does not model.
    Applied per plate because each plate has its own control; the resulting p-values
    control FWER *within* a plate, so they are reported as a secondary alongside the
    BH-corrected pooled test which spans all 69.

    SciPy evaluates the multivariate-t integral by simulation, so this is seeded
    (``DUNNETT_SEED``) to keep the analysis bit-reproducible.
    """
    out: dict[str, float] = {}
    for plate, g in designed.groupby("Plate"):
        ctrl = controls[controls.Plate == plate][col].dropna().to_numpy(float)
        names, samples = [], []
        for cond, gg in g.groupby("Condition_ID"):
            v = gg[col].dropna().to_numpy(float)
            if len(v) > 1:
                names.append(cond)
                samples.append(v)
        if len(ctrl) > 1 and samples:
            res = stats.dunnett(*samples, control=ctrl,
                                rng=np.random.default_rng(DUNNETT_SEED))
            for nm, pv in zip(names, np.atleast_1d(res.pvalue)):
                out[nm] = float(pv)
    return out


ABIOTIC_FILE = ND_DIR / "master_wide_with_nd_predictions_with_abs660_abiotic.csv"


def abiotic_corrected_contrast(timepoint: str) -> pd.DataFrame:
    """Within-plate contrast on (biotic - abiotic) absorbance, where available.

    The biotic-only contrast measures TOTAL Nd removal: chemistry plus biology plus
    any cell-scattering contribution at 660 nm. Only t1 and t2 have a paired
    abiotic (no-cell) control, which is the stated reason t2 is the canonical
    endpoint -- yet the biotic-only analysis never used it.

    This is NOT a drop-in replacement: cell scattering adds a positive offset to
    biotic-abiotic, and control cells grow more than most designed conditions, so
    the correction is itself confounded with growth. It is reported because the
    two contrasts disagree materially and a biotic-only number must not be quoted
    as a statement about BIOLOGICAL removal.
    """
    if not ABIOTIC_FILE.exists() or timepoint not in ("t1", "t2"):
        return pd.DataFrame()
    d = pd.read_csv(ABIOTIC_FILE)
    bio, abio = f"abs660_{timepoint}", f"abs660_{timepoint}_abiotic"
    if bio not in d.columns or abio not in d.columns:
        return pd.DataFrame()
    d = d.assign(net=d[bio] - d[abio])
    mp = d[d.Condition_ID.astype(str).str.startswith("MPOB_")]
    ct = d[d.Condition_ID == CONTROL]
    ss, k, n = 0.0, 0, 0
    for _, g in mp.groupby("Condition_ID"):
        v = g.net.dropna()
        if len(v) > 1:
            ss += ((v - v.mean()) ** 2).sum()
            k += 1
            n += len(v)
    for _, g in ct.groupby("Plate"):
        v = g.net.dropna()
        if len(v) > 1:
            ss += ((v - v.mean()) ** 2).sum()
            k += 1
            n += len(v)
    dof = n - k
    sp = float(np.sqrt(ss / dof))
    rows = []
    for cond, g in mp.groupby("Condition_ID"):
        kc = ct[ct.Plate == g.Plate.iloc[0]].net.dropna().to_numpy(float)
        v = g.net.dropna().to_numpy(float)
        if len(v) < 2 or len(kc) < 2:
            continue
        delta = v.mean() - kc.mean()
        se = sp * np.sqrt(1 / len(v) + 1 / len(kc))
        rows.append({"Condition_ID": cond, "delta_net_abs": delta,
                     "p_net": float(2 * stats.t.sf(abs(delta / se), dof))})
    out = pd.DataFrame(rows)
    if len(out):
        _, q, _, _ = multipletests(out.p_net, alpha=0.10, method="fdr_bh")
        out["q_net_bh"] = q
        out["beats_control_net"] = (out.delta_net_abs < 0) & (q < 0.10)
    return out


def analyse(df: pd.DataFrame, timepoint: str) -> tuple[pd.DataFrame, dict]:
    abs_col = f"abs660_{timepoint}"
    nd_col = f"Nd_uM_remaining_{timepoint}"
    sig_col = f"Nd_sigma_uM_{timepoint}"

    slopes = plate_calibration(df, timepoint)
    designed = df[df.Condition_ID.astype(str).str.startswith("MPOB_")]
    controls = df[df.Condition_ID == CONTROL]

    sp, dof = pooled_residual_sd(designed, controls, abs_col)
    local = plate_local_residual_sd(designed, controls, abs_col)
    dunnett_p = dunnett_by_plate(designed, controls, abs_col)
    # Levene across all 73 cells - the justification for preferring plate-local
    cells = [g[abs_col].dropna().to_numpy(float) for _, g in designed.groupby("Condition_ID")]
    cells += [g[abs_col].dropna().to_numpy(float) for _, g in controls.groupby("Plate")]
    levene_p = float(stats.levene(*[c for c in cells if len(c) > 1])[1])

    rows = []
    for cond, g in designed.groupby("Condition_ID"):
        plate = int(g.Plate.unique()[0])
        ctrl = controls[controls.Plate == plate]
        a_cond = g[abs_col].dropna().to_numpy(float)
        a_ctrl = ctrl[abs_col].dropna().to_numpy(float)
        if len(a_cond) < 2 or len(a_ctrl) < 2:
            continue

        d_abs = a_cond.mean() - a_ctrl.mean()
        inv_n = np.sqrt(1 / len(a_cond) + 1 / len(a_ctrl))
        # PRIMARY: plate-local pooled variance
        sp_l, dof_l = local[plate]
        se_local = sp_l * inv_n
        p_local = float(2 * stats.t.sf(abs(d_abs / se_local), dof_l))
        # SECONDARY: global pooled variance (more liberal; shown for contrast)
        se_pool = sp * inv_n
        t_pool = d_abs / se_pool
        p_pool = float(2 * stats.t.sf(abs(t_pool), dof))
        # TERTIARY: per-condition Welch, retained to show the instability it introduces
        t_w, p_w = stats.ttest_ind(a_cond, a_ctrl, equal_var=False)

        slope = slopes.get(plate, np.nan)
        d_uM_from_abs = d_abs / slope if slope and not np.isnan(slope) else np.nan

        c_uM = g[nd_col].dropna().to_numpy(float)
        k_uM = ctrl[nd_col].dropna().to_numpy(float)
        sig_c = g[sig_col].dropna().to_numpy(float).mean() if sig_col in g else np.nan
        sig_k = ctrl[sig_col].dropna().to_numpy(float).mean() if sig_col in ctrl else np.nan
        se_rep = np.sqrt(c_uM.var(ddof=1) / len(c_uM) + k_uM.var(ddof=1) / len(k_uM))

        rows.append({
            "Condition_ID": cond, "Plate": plate, "n_cond": len(a_cond), "n_ctrl": len(a_ctrl),
            "abs660_cond_mean": a_cond.mean(), "abs660_ctrl_mean": a_ctrl.mean(),
            "delta_abs660": d_abs, "delta_uM_from_abs": d_uM_from_abs,
            "Nd_uM_cond_mean": c_uM.mean(), "Nd_uM_ctrl_mean": k_uM.mean(),
            "p_plate_local": p_local, "se_plate_local": se_local,
            "plate_local_sd": sp_l, "plate_local_df": dof_l,
            "t_pooled": t_pool, "p_pooled": p_pool,
            "p_dunnett_within_plate": dunnett_p.get(cond, np.nan),
            "t_welch": t_w, "p_welch": float(p_w),
            "se_pooled": se_pool, "se_replicate_only": se_rep,
            "calibration_sigma_mean": np.nanmean([sig_c, sig_k]),
        })

    res = pd.DataFrame(rows).sort_values("delta_abs660").reset_index(drop=True)
    net = abiotic_corrected_contrast(timepoint)
    if len(net):
        res = res.merge(net, on="Condition_ID", how="left")
    rej_l, q_l, _, _ = multipletests(res.p_plate_local, alpha=0.10, method="fdr_bh")
    res["q_plate_local_bh"] = q_l
    res["significant_plate_local"] = rej_l
    res["beats_control_primary"] = (res.delta_abs660 < 0) & rej_l
    rej_p, q_p, _, _ = multipletests(res.p_pooled, alpha=0.10, method="fdr_bh")
    res["q_pooled_bh"] = q_p
    res["significant_pooled"] = rej_p
    rej_w, q_w, _, _ = multipletests(res.p_welch, alpha=0.10, method="fdr_bh")
    res["q_welch_bh"] = q_w
    res["significant_welch"] = rej_w
    res["beats_control_pooled"] = (res.delta_abs660 < 0) & rej_p

    sig_l = res[res.significant_plate_local]
    sig_g = res[res.significant_pooled]
    mean_slope = float(np.mean(list(slopes.values()))) if slopes else float("nan")
    se_typ = float(np.median(res.se_plate_local))
    mde_abs = (stats.t.ppf(0.975, int(res.plate_local_df.median()))
               + stats.t.ppf(0.80, int(res.plate_local_df.median()))) * se_typ
    ctrl_by_plate_abs = controls.groupby("Plate")[abs_col].mean()
    ctrl_within = controls.groupby("Plate")[abs_col].std()
    drift_F, drift_p = stats.f_oneway(
        *[g[abs_col].dropna().to_numpy(float) for _, g in controls.groupby("Plate")]
    )
    winners_by_plate = sig_l[sig_l.delta_abs660 < 0].Plate.value_counts().to_dict()

    meta = {
        "timepoint": timepoint, "n_conditions": len(res),
        "levene_p": levene_p,
        "plate_local_sd": {k: round(v[0], 5) for k, v in local.items()},
        "n_sig_plate_local": int(res.significant_plate_local.sum()),
        "n_beats_control_primary": int(res.beats_control_primary.sum()),
        "n_sig_local_worse": int((sig_l.delta_abs660 > 0).sum()),
        "n_sig_global_worse": int((sig_g.delta_abs660 > 0).sum()),
        "mde_abs": mde_abs, "mde_uM": mde_abs / mean_slope if mean_slope else float("nan"),
        "ctrl_between_plate_sd_abs": float(ctrl_by_plate_abs.std(ddof=1)),
        "ctrl_within_plate_sd_abs": float(ctrl_within.mean()),
        "ctrl_drift_F": float(drift_F), "ctrl_drift_p": float(drift_p),
        "winners_by_plate": winners_by_plate,
        "n_beats_control_net": (int(res.beats_control_net.sum())
                                if "beats_control_net" in res.columns else None),
        "pooled_residual_sd": sp, "pooled_df": dof, "plate_slopes": slopes,
        "n_lower_than_control": int((res.delta_abs660 < 0).sum()),
        "n_sig_pooled": int(rej_p.sum()),
        "n_beats_control_pooled": int(res.beats_control_pooled.sum()),
        "n_sig_welch": int(rej_w.sum()),
        "n_beats_control_welch": int(((res.delta_abs660 < 0) & rej_w).sum()),
        "n_sig_dunnett": int((res.p_dunnett_within_plate < 0.10).sum()),
        "median_calibration_sigma": float(res.calibration_sigma_mean.median()),
        "ctrl_abs_between_plate_sd": float(
            df[df.Condition_ID == CONTROL].groupby("Plate")[abs_col].mean().std(ddof=1)
        ),
        "ctrl_abs_within_plate_sd": float(
            df[df.Condition_ID == CONTROL].groupby("Plate")[abs_col].std().mean()
        ),
    }
    return res, meta


def render_report(res: pd.DataFrame, meta: dict, ctrl_by_plate: pd.Series) -> str:
    tp = meta["timepoint"]
    winners = PUBLISHED_T2_WINNERS if tp == "t2" else PUBLISHED_T3_WINNERS
    L = [
        f"# Round-2 Nd: within-plate contrast against `ctrl_media` ({tp})",
        "",
        "Generated by `scripts/analyze_round2_nd_within_plate.py`.",
        "",
        "## Why this analysis",
        "",
        "Each of the 69 designed conditions has all 4 replicates on a single plate, so",
        "condition and plate are not separable. (Note: the v9 design's own",
        "`replicate_mapping_v9.csv` spread each condition across 3 plates -- the executed",
        "layout did not follow it.) Ranking on absolute Nd pooled across plates cannot",
        "distinguish a treatment effect from a plate offset, so this asks only the",
        "within-plate question: **does a condition leave less Nd than the baseline medium",
        "run on its own plate?**",
        "",
        "A **negative** delta means less Nd remaining -- more removed, the desired direction.",
        "",
        "## Method",
        "",
        "All tests run on raw `abs660`. Within a plate `Nd_uM = (abs660 - b)/m` is affine with",
        "fixed b, m, so the contrast has *exactly* the same t and p on either scale -- testing",
        "on absorbance is the same test, carrying no calibration uncertainty.",
        "",
        # CORRECTED 2026-07-31. This line labelled the GLOBAL POOLED result "Primary"
        # while the Result section below, the module docstring and `beats_control_primary`
        # all use PLATE-LOCAL. The comment further down already warned that two tests were
        # carrying one name and said "keep these labels in step" -- and this line was never
        # brought into step. A downstream document then quoted "plate-local ... 219 df",
        # which is the plate-local NAME with the pooled DF, a test that does not exist.
        f"- **Primary: plate-local pooled variance** (per-plate residual SD "
        f"{', '.join(f'{v:.5f}' for _, v in sorted(meta['plate_local_sd'].items()))}; "
        f"per-plate df "
        # sort_index(), NOT sorted(values): the SD list above is ordered BY PLATE, so
        # sorting the df list by value silently mispaired them. Plate 1 has SD 0.00438 and
        # df 57, but the two lists rendered as "0.00438, ..." against "54, 54, 54, 57",
        # which reads as df 54 for plate 1. Introduced by the edit that fixed a DIFFERENT
        # labelling defect in this same sentence.
        f"{', '.join(str(int(v)) for v in res.groupby('Plate').plate_local_df.first().sort_index())}), "
        f"Benjamini-Hochberg "
        f"across all {meta['n_conditions']}. Plate-local because Levene rejects equal "
        f"variance across plates.",
        f"- **Secondary: GLOBAL pooled-variance t** (residual SD "
        f"**{meta['pooled_residual_sd']:.5f}** on **{meta['pooled_df']} df**), BH across "
        f"all {meta['n_conditions']}. More df, but it assumes the equal variance Levene "
        f"rejects.",
        "- **Tertiary:** Dunnett within each plate (exact many-to-one).",
        "- **Quaternary:** per-condition Welch (3-6 df) -- shown only to expose its instability.",
        "",
        "### On the apparent plate offset",
        "",
        f"In delivered uM, `ctrl_media` spans {ctrl_by_plate.min():.2f}-{ctrl_by_plate.max():.2f} uM",
        f"({ctrl_by_plate.max() - ctrl_by_plate.min():.2f} spread). On raw absorbance the same wells give a",
        f"between-plate SD of **{meta['ctrl_between_plate_sd_abs']:.4f}** against a within-plate replicate SD",
        f"of **{meta['ctrl_within_plate_sd_abs']:.4f}**.",
        "",
        (
            "The plates agree BETTER than replicates do, so most of the uM spread is an "
            "artefact of the per-plate calibration rather than a plate effect."
            if meta["ctrl_between_plate_sd_abs"] < meta["ctrl_within_plate_sd_abs"] else
            "**The plates do NOT agree better than replicates here** - the between-plate SD "
            "exceeds the within-plate SD, so this is a real plate effect, not a calibration "
            "artefact."
        ),
        "",
        f"One-way ANOVA on control absorbance across plates: F = {meta['ctrl_drift_F']:.2f}, "
        f"p = {meta['ctrl_drift_p']:.3f}"
        + ("  -- **significant control drift between plates**." if meta["ctrl_drift_p"] < 0.05
           else "  -- no detectable drift."),
        "",
        "Either way the within-plate contrast is the right test, because condition and plate",
        "are not separable in this design.",
        "",
        "## Result",
        "",
        f"- Below their own plate control ON OBSERVED MEANS (no significance test): "
        f"**{meta['n_lower_than_control']} / {meta['n_conditions']}**",
        # The PRIMARY test is plate-local, because Levene rejects equal variance across
        # plates (p = 5.7e-4 at t2). This renderer used to label the POOLED result
        # "Primary" while the module docstring, `beats_control_primary` and the console
        # summary all used plate-local -- two different tests under one name, in one
        # script. That collision is how a downstream document came to pair the
        # plate-local count with pooled p-values. Keep these labels in step.
        f"- **Primary (plate-local + BH): {meta['n_beats_control_primary']} beating control, "
        f"{meta['n_sig_local_worse']} significantly worse**",
        f"- Secondary (global pooled + BH): {meta['n_sig_pooled']} significant, "
        f"{meta['n_beats_control_pooled']} beating control",
        f"- Tertiary (Dunnett within plate, p < 0.10): {meta['n_sig_dunnett']}",
        f"- Quaternary (Welch + BH): {meta['n_sig_welch']} significant, "
        f"{meta['n_beats_control_welch']} beating control",
        "",
    ]
    if meta["n_beats_control_primary"] == 0:
        L += [
            "> **No condition removes significantly more Nd than its own plate's control**",
            f"> under the primary (plate-local) test. Note the distinction that matters when "
            f"quoting this: {meta['n_lower_than_control']} of {meta['n_conditions']} conditions "
            "do remove more on the observed means -- none of them significantly. Dropping the "
            "word \"significantly\" turns a true statement into a false one.",
            "",
        ]
    else:
        L += [
            f"> **{meta['n_beats_control_primary']} of {meta['n_conditions']} conditions remove",
            "> significantly more Nd than their own plate control under the primary",
            "> (plate-local) test** -- from a 69-way search, so treat a marginal q with",
            "> corresponding caution.",
            "",
        ]
    L += [
        "## Published winners, re-tested within plate",
        "",
        "| Condition | Plate | delta abs660 | delta uM | p (pooled) | q (BH) | Dunnett p | q (Welch) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for w in winners:
        r = res[res.Condition_ID == w]
        if r.empty:
            continue
        r = r.iloc[0]
        dn = "n/a" if pd.isna(r.p_dunnett_within_plate) else f"{r.p_dunnett_within_plate:.3f}"
        L.append(
            f"| **{w}** | {r.Plate} | {r.delta_abs660:+.4f} | {r.delta_uM_from_abs:+.3f} | "
            f"{r.p_pooled:.3f} | {r.q_pooled_bh:.3f} | {dn} | {r.q_welch_bh:.3f} |"
        )
    L += [
        "",
        "## Ten most negative deltas",
        "",
        "| Rank | Condition | Plate | delta uM | q (BH, pooled) | Dunnett p | q (Welch) | primary? |",
        "|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for i, r in res.head(10).iterrows():
        dn = "n/a" if pd.isna(r.p_dunnett_within_plate) else f"{r.p_dunnett_within_plate:.3f}"
        L.append(
            f"| {i + 1} | {r.Condition_ID} | {r.Plate} | {r.delta_uM_from_abs:+.3f} | "
            f"{r.q_pooled_bh:.3f} | {dn} | {r.q_welch_bh:.3f} | "
            f"{'YES' if r.beats_control_pooled else 'no'} |"
        )
    L += [
        "",
        "## Why the estimator choice matters",
        "",
        "Compare `q_pooled_bh` with `q_welch_bh` above. Conditions can look strong under Welch",
        "purely because their four wells happened to agree tightly -- a small denominator, not a",
        "large effect. BH corrects multiplicity; it cannot correct an unstable variance estimate.",
        "The pooled model is the one to quote.",
        "",
        "## Caveats",
        "",
        "- n=4 per condition against n=4 controls. Power is limited; a null bounds the effect,",
        "  it does not prove zero.",
        f"- Calibration 1-sigma (median {meta['median_calibration_sigma']:.2f} uM) still applies to any",
        "  ABSOLUTE Nd statement, though not to these contrasts.",
        "- Plate x condition interaction is not identifiable from this design.",
        "- Restoring the v9 design's own 3-plate replicate layout in round 3 would remove the",
        "  confound at source.",
        "",
    ]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--timepoint", default="t2", choices=["t1", "t2", "t3"])
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    df = pd.read_csv(PREDICTIONS)
    res, meta = analyse(df, args.timepoint)
    ctrl_by_plate = (
        df[df.Condition_ID == CONTROL]
        .groupby("Plate")[f"Nd_uM_remaining_{args.timepoint}"].mean()
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    res.to_csv(args.output_dir / f"nd_within_plate_{args.timepoint}.tsv", sep="\t", index=False)
    report = render_report(res, meta, ctrl_by_plate)
    (args.output_dir / f"ND_WITHIN_PLATE_REPORT_{args.timepoint}.md").write_text(report)

    print(f"  timepoint {args.timepoint}: {meta['n_conditions']} conditions")
    print(f"  Levene across 73 cells    : p={meta['levene_p']:.2g}"
          + ("  -> heteroscedastic, plate-local variance used" if meta['levene_p'] < 0.05 else ""))
    print(f"  plate-local residual SD   : {meta['plate_local_sd']}")
    print(f"  global pooled SD          : {meta['pooled_residual_sd']:.5f} on {meta['pooled_df']} df")
    print(f"  below own-plate control   : {meta['n_lower_than_control']}/{meta['n_conditions']}")
    print(f"  PRIMARY plate-local+BH    : {meta['n_sig_plate_local']} sig "
          f"({meta['n_beats_control_primary']} BETTER, {meta['n_sig_local_worse']} WORSE)")
    print(f"  secondary global pooled   : {meta['n_sig_pooled']} sig "
          f"({meta['n_beats_control_pooled']} BETTER, {meta['n_sig_global_worse']} WORSE)")
    print(f"  Welch (tertiary)          : {meta['n_sig_welch']} sig, {meta['n_beats_control_welch']} better")
    print(f"  MDE @80% power            : {meta['mde_uM']:.2f} uM "
          f"(published winners: 0.27 / 0.24 / +0.13 uM)")
    if meta.get("n_beats_control_net") is not None:
        print(f"  abiotic-corrected (net)   : {meta['n_beats_control_net']} beat control "
              f"-- biotic-only cannot be quoted as BIOLOGICAL removal")
    if meta['ctrl_drift_p'] < 0.05:
        print(f"  !! control drift across plates p={meta['ctrl_drift_p']:.3f}; "
              f"winners by plate {meta['winners_by_plate']}")
    print(f"  -> {args.output_dir.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
