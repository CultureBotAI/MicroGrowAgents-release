#!/usr/bin/env python3
"""Recompute the Round-2 590 nm own-plate Holm tests on fitted peak and fitted slope.

Purpose: find out whether the own-plate tests on the Gompertz fitted peak and fitted slope
    form a Holm family of 69 or 68 designed media, and what MPOB_008's Holm-adjusted p is
    under each candidate family. No script or stored output found in this repository, in
    the main checkout's outputs/ or tmp/handoffs/, produces these tests (searches ran with
    ignored files included), so this recomputes them under each plausible family and does
    not claim to know which one was used.
Method: per designed medium, a two-sided Welch test of its wells against the ctrl_media
    wells on the same plate, with the arithmetic of
    scripts/figures/round2_screen_own_plate_590.py, then Holm with that script's holm().
    Fitted peak is column A (Gompertz asymptotic increase; the "fitted peak" of
    scripts/build_metric_sensitivity_table.py); K = y0 + A is shown as an alternative.
    Fitted slope is mu_max (maximum absolute slope, OD/h; equal to max_slope_od_per_h).
    Families:
      all_wells   no quality filter: every medium on its four wells.
      gated_min2  wells failing fit_quality_ok dropped; a medium needs at least two wells,
                  the rule of microgrowagents.analysis.metric_sensitivity.within_plate_contrast
                  (whose p values are checked against these).
      gated_m69   gated_min2's p values, Holm with m = 69 (untestable media counted).
      gated_all4  a medium needs all four wells passing.
    Positive control: the area test, run through the generator's own well_aucs() and
    contrasts() on the raw reads, must reproduce the tracked record's counts.
Inputs (read only, under --root, the main checkout):
    outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv (SHA-256 checked against
    provenance/reproduction/round2_fit_quality_2026-12-03.json);
    data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/ (raw reads and
    well_assignment.xlsx, for the positive control only).
Outputs: a summary on stdout; with --output, the record JSON
    (provenance/reproduction/round2_fitted_peak_slope_holm_590_2026-12-04.json), written only
    to an absent path. The inputs are read only.
Usage: uv run --all-extras --group dev python \
    scripts/adhoc/recompute_round2_fitted_peak_slope_holm_590_20261204.py --root <checkout> \
    [--output <record.json>]
Serves: reviewer question on the Holm family size. Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

REPO = Path(__file__).resolve().parents[2]
PER_WELL = "outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv"
FIT_RECORD = REPO / "provenance/reproduction/round2_fit_quality_2026-12-03.json"
AREA_RECORD = REPO / "provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json"
GENERATOR = REPO / "scripts/figures/round2_screen_own_plate_590.py"
CONTROL = "ctrl_media"
FOCUS = "MPOB_008"
N_DESIGNED = 69
#: The measures, as named in the per-well table. "A" is the fitted increase above the initial OD
#: (the fitted peak); "K" = y0 + A is the alternative reading of "peak", kept as a check.
MEASURES = {
    "fitted_peak_A": ("A", "Gompertz A, fitted increase above the initial OD"),
    "fitted_peak_K_alternative": ("K", "Gompertz K = y0 + A, the fitted upper level; not the reported measure"),
    "fitted_slope_mu_max": ("mu_max", "Gompertz maximum slope, OD/h (equal to max_slope_od_per_h)"),
}
FAMILIES = {
    "all_wells_m69": "no fit-quality filter: every medium on its four wells; Holm over 69",
    "gated_min2_m68": (
        "wells failing fit_quality_ok dropped; a medium needs two wells, the rule of "
        "metric_sensitivity.within_plate_contrast; MPOB_009 has none, so Holm over 68"
    ),
    "gated_min2_m69": "the same 68 p values, Holm with m = 69 (MPOB_009 counted though untestable)",
    "gated_all4_m66": "a medium needs all four wells passing; MPOB_001, MPOB_009, MPOB_024 drop out; Holm over 66",
}


def load_generator() -> ModuleType:
    """Import the area generator so its Holm and Welch code is reused, not copied."""
    spec = importlib.util.spec_from_file_location("round2_screen_own_plate_590", GENERATOR)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {GENERATOR}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def welch(d: np.ndarray, c: np.ndarray) -> tuple[float, float, float]:
    """Two-sided Welch p, the generator's arithmetic; returns (diff, df, p)."""
    vd, vc = d.var(ddof=1) / len(d), c.var(ddof=1) / len(c)
    se = float(np.sqrt(vd + vc))
    if not se > 0:
        raise SystemExit("zero variance in both groups")
    df = float((vd + vc) ** 2 / (vd**2 / (len(d) - 1) + vc**2 / (len(c) - 1)))
    t = float(d.mean() - c.mean()) / se
    p = float(2 * stats.t.sf(abs(t), df))
    check = stats.ttest_ind(d, c, equal_var=False).pvalue
    if not np.isclose(p, check, rtol=1e-10, atol=0):
        raise SystemExit("Welch p disagrees with scipy.stats.ttest_ind")
    return float(d.mean() - c.mean()), df, p


def holm_m(p: np.ndarray, m: int) -> np.ndarray:
    """Holm step-down with an explicit family size m >= len(p) (untestable members counted)."""
    order = np.argsort(p)
    adj = np.empty(len(p))
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def family(
    wells: pd.DataFrame,
    column: str,
    min_n: int,
    holm: Callable[[np.ndarray], np.ndarray],
    designed: list[str],
) -> pd.DataFrame:
    """Welch per designed medium vs own-plate control on `column`, Holm across those tested.

    Every one of `designed` gets a row; one with fewer than `min_n` wells keeps NaN p.
    """
    rows = []
    for cond in designed:
        g = wells[wells["Condition_ID"] == cond]
        if g.empty:
            rows.append({"Condition_ID": cond, "Plate": np.nan, "n": 0, "ctrl_n": 0,
                         "diff": np.nan, "df": np.nan, "p": np.nan})
            continue
        plate = int(g["Plate"].iloc[0])
        d = g[column].dropna().to_numpy(float)
        c = wells[(wells["Plate"] == plate) & (wells["Condition_ID"] == CONTROL)][column]
        c = c.dropna().to_numpy(float)
        if len(d) < min_n or len(c) < 2:
            rows.append({"Condition_ID": cond, "Plate": plate, "n": len(d), "ctrl_n": len(c),
                         "diff": np.nan, "df": np.nan, "p": np.nan})
            continue
        diff, df, p = welch(d, c)
        rows.append({"Condition_ID": cond, "Plate": plate, "n": len(d), "ctrl_n": len(c),
                     "diff": diff, "df": df, "p": p})
    table = pd.DataFrame(rows)
    tested = table["p"].notna()
    table["p_holm"] = np.nan
    table.loc[tested, "p_holm"] = holm(table.loc[tested, "p"].to_numpy())
    sm = multipletests(table.loc[tested, "p"].to_numpy(), method="holm")[1]
    if not np.allclose(sm, table.loc[tested, "p_holm"].to_numpy(), rtol=1e-12, atol=0):
        raise SystemExit("generator holm() disagrees with statsmodels")
    return table


def describe(name: str, table: pd.DataFrame, m: int | None = None) -> dict[str, Any]:
    """Print and return family size, short media, and MPOB_008's raw p, rank and adjusted p."""
    tested = table[table["p"].notna()]
    short = tested[tested["n"] < 4][["Condition_ID", "n"]].values.tolist()
    untested = table[table["p"].isna()]["Condition_ID"].tolist()
    p_holm = table.set_index("Condition_ID")["p_holm"]
    if m is not None:
        p_holm = pd.Series(holm_m(tested["p"].to_numpy(), m), index=tested["Condition_ID"])
    row = tested.set_index("Condition_ID").loc[FOCUS]
    rank = int((tested["p"] < row["p"]).sum()) + 1
    adj = float(p_holm[FOCUS])
    print(f"  {name:11s} Holm m={m if m is not None else len(tested):2d}  rows with adjusted p="
          f"{int(p_holm.notna().sum()):2d}  untested={untested}  tested on <4 wells={short}")
    print(f"  {'':11s} {FOCUS}: n={int(row['n'])} ctrl_n={int(row['ctrl_n'])} diff={row['diff']:+.6g} "
          f"raw p={row['p']:.6g} rank={rank}  p_holm={adj:.6g}  (3 dp {adj:.3f}; 1 sf {adj:.1g}; "
          f"2 sf {adj:.2g})  Holm<0.05: {int((p_holm < 0.05).sum())}")
    return {
        "holm_m": m if m is not None else len(tested),
        "media_with_adjusted_p": int(p_holm.notna().sum()),
        "untested": untested,
        "tested_on_fewer_than_4_wells": {c: int(n) for c, n in short},
        "holm_lt_0.05": int((p_holm < 0.05).sum()),
        FOCUS: {
            "n": int(row["n"]),
            "control_n": int(row["ctrl_n"]),
            "difference": round(float(row["diff"]), 8),
            "p": float(f"{row['p']:.6g}"),
            "rank_by_p": rank,
            "p_holm": float(f"{adj:.6g}"),
            "p_holm_3dp": round(adj, 3),
        },
    }


def main() -> None:
    """Run the positive control, then each metric under each family; write the record if asked."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", type=Path, required=True, help="checkout holding outputs/ and data/")
    parser.add_argument("--output", type=Path, help="write the record JSON here (must not exist)")
    args = parser.parse_args()
    root = args.root.resolve()
    gen = load_generator()

    # Positive control: the tracked area record.
    record = json.loads(AREA_RECORD.read_text())["counts"]
    aucs, _ = gen.well_aucs(root)
    area = gen.contrasts(aucs).set_index("Condition_ID")
    sig = area[area["p_holm"] < 0.05]
    got = {"media": len(area), "holm_lt_0.05": len(sig), "holm_higher": int((sig["diff"] > 0).sum()),
           "holm_lower": int((sig["diff"] < 0).sum())}
    want = {k: record[k] for k in got}
    print(f"area positive control: {got}  record: {want}  match={got == want}")
    print(f"  area {FOCUS}: raw p={area.loc[FOCUS, 'p_val']:.6g} p_holm={area.loc[FOCUS, 'p_holm']:.6g}")
    if got != want:
        sys.exit("positive control failed; stop")

    path = root / PER_WELL
    pinned = json.loads(FIT_RECORD.read_text())["stored_tables"]["590"]["sha256"]
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"per-well table sha256 {actual[:12]}... pinned {pinned[:12]}... match={actual == pinned}")
    if actual != pinned:
        sys.exit("per-well table differs from the pinned copy; stop")
    wells = pd.read_csv(path, sep="\t")
    wells = wells[(wells["Condition_ID"] == CONTROL) | wells["Condition_ID"].str.match(r"^MPOB_\d+$")]
    if not np.array_equal(wells["mu_max"].to_numpy(), wells["max_slope_od_per_h"].to_numpy()):
        sys.exit("mu_max and max_slope_od_per_h differ")
    if not np.allclose(wells["K"], wells["y0"] + wells["A"]):
        sys.exit("K is not y0 + A")
    fails = wells[~wells["fit_quality_ok"].astype(bool)]
    print(f"wells={len(wells)} designed={wells['Condition_ID'].ne(CONTROL).groupby(wells['Condition_ID']).any().sum()}"
          f" failing fit_quality_ok: {fails.groupby('Condition_ID').size().to_dict()}"
          f" (controls failing: {int((fails['Condition_ID'] == CONTROL).sum())})")
    gated = wells[wells["fit_quality_ok"].astype(bool)]
    designed = sorted(c for c in wells["Condition_ID"].unique() if c != CONTROL)
    if len(designed) != N_DESIGNED:
        sys.exit(f"expected {N_DESIGNED} designed media, found {len(designed)}")

    from microgrowagents.analysis.metric_sensitivity import within_plate_contrast

    measures: dict[str, Any] = {}
    for key, (column, meaning) in MEASURES.items():
        print(f"\n{key} ({column})")
        results = {"all_wells_m69": describe("all_wells", family(wells, column, 2, gen.holm, designed))}
        min2 = family(gated, column, 2, gen.holm, designed)
        lib = within_plate_contrast(gated, value_col=column).set_index("Condition_ID")["p_value"]
        mine = min2.dropna(subset=["p"]).set_index("Condition_ID")["p"]
        agree = len(lib) == len(mine) and bool(np.allclose(lib.loc[mine.index], mine, rtol=1e-10, atol=0))
        if not agree:
            sys.exit(f"{column}: p values differ from metric_sensitivity.within_plate_contrast")
        results["gated_min2_m68"] = describe("gated_min2", min2)
        print(f"  {'':11s} metric_sensitivity.within_plate_contrast rows={len(lib)} same p values={agree}")
        results["gated_min2_m69"] = describe("gated_m69", min2, m=N_DESIGNED)
        results["gated_all4_m66"] = describe("gated_all4", family(gated, column, 4, gen.holm, designed))
        measures[key] = {"column": column, "meaning": meaning, "families": results}

    if args.output is None:
        return
    record = {
        "schema_version": 1,
        "record_date": "2026-12-04",
        "question": (
            "Holm family size of the Round-2 590 nm own-plate tests on fitted peak and fitted slope "
            "(69 or 68 designed media), and MPOB_008's Holm-adjusted p under each"
        ),
        "finding": (
            "No script or stored output in this repository or the manuscript repository produces "
            "these tests, so the family that was used is not on record. Recomputed, MPOB_008's "
            "adjusted p is 0.002 (fitted peak A) and 0.013 (fitted slope) at three decimals under "
            "Holm over 69 media without a fit-quality filter, over the 68 quality-gated media, and "
            "over 69 with the untestable MPOB_009 counted; only the all-four-wells rule (66 media) "
            "gives a different slope value, 0.012. K = y0 + A gives 0.04, so the reported peak is A."
        ),
        "generator": {
            "path": "scripts/adhoc/recompute_round2_fitted_peak_slope_holm_590_20261204.py",
            "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        "method": (
            "two-sided Welch test of each designed medium's wells against the ctrl_media wells on the "
            "same plate, with the Welch and Holm code of scripts/figures/round2_screen_own_plate_590.py; "
            "Holm checked against statsmodels and the gated p values against "
            "metric_sensitivity.within_plate_contrast"
        ),
        "inputs": {
            PER_WELL: actual,
            "area_positive_control": "provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json",
        },
        "fit_quality_failures": {k: int(v) for k, v in fails.groupby("Condition_ID").size().items()},
        "area_positive_control": {
            **got,
            "matches_record": True,
            FOCUS: {"p": float(f"{area.loc[FOCUS, 'p_val']:.6g}"), "p_holm": float(f"{area.loc[FOCUS, 'p_holm']:.6g}")},
        },
        "families": FAMILIES,
        "measures": measures,
    }
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
