#!/usr/bin/env python3
"""Round-2 screen: each designed medium against its own-plate control, 590 nm AUC.

Purpose: produce the Round-2 own-plate screen table and chart from the raw Round-2 plate
reads. Ported on 2026-11-16 from the generator that first made them, with the arithmetic
unchanged so the table can be compared byte for byte.
``provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json`` records the
comparison and names the display item; this file's bytes are pinned there, so the display
item's number is deliberately not repeated here.

Method:
- Wells: the 292 wells assigned to ``ctrl_media`` or a designed medium. The 48 ``Nd_``
  calibration wells of the 340 assigned wells are not used.
- Per well: trapezoidal area of the 590 nm reading minus that well's first reading, over
  all 144 reads (0 to 47.67 h). The time base is the recorded read timestamps, not a
  nominal 20-minute grid.
- Per designed medium: a two-sided Welch test of its four wells against the four
  ``ctrl_media`` wells on the same plate, with the 95% Welch interval of the difference.
- Holm correction across the 69 designed media.
- Percentages divide the difference and its interval by that plate's control mean.
- The chart ranks the media from the highest change (1) to the lowest (69), as the ranked
  tables do; the written table keeps its ascending order, so its bytes are unchanged
  (review of 2026-12-04; ``provenance/reproduction/round2_screen_own_plate_590_2026-12-04.json``).
- A non-finite AUC or p-value, a control mean that is not positive, or two groups with zero
  variance stop the run: none occurs in the Round-2 reads, and none may pass silently.

The per-well quantity is the ``AUC_above_baseline`` of ``scripts/fit_kinetic_curves.py``
(``screen-kinetics-590`` in ``REPRODUCIBILITY.md``), recomputed here so the port stays
byte-comparable with the original.

Inputs (read only), under ``--data-root``:
``data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/`` with
``well_assignment.xlsx`` and the four ``*_RawReads.csv`` files.

Outputs, written to ``--output-dir`` (each must not exist yet):
``round2_own_plate_contrasts_590.tsv`` (69 rows), ``figure_round2_screen.png`` and
``.pdf``, and ``summary.json`` (this script's hash, input hashes, table and PNG hashes,
counts). The PDF is not hashed: it embeds its creation time.

Serves: release work package 4 (#1554). Date: 2026-11-16.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

R2_REL = "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results"
PLATE_TOKENS = {1: "_SN1_1c_14a_", 2: "_SN1_2c_14b_", 3: "_SN1_3c_13a_", 4: "_SN1_4c_13b_"}
N_READS = 144
WAVELENGTH = 590
N_MEDIA = 69
TABLE_NAME = "round2_own_plate_contrasts_590.tsv"
FIGURE_NAME = "figure_round2_screen.png"
SUMMARY_NAME = "summary.json"

INK, TEAL, ORANGE, MUTED = "#0F1E33", "#0D7A72", "#B85C00", "#8C96A3"


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_raw(folder: Path, token: str) -> Path:
    """Return the single raw-reads file whose name carries the plate token."""
    hits = sorted(p for p in folder.glob("*_RawReads.csv") if token.lower() in p.name.lower())
    if len(hits) != 1:
        raise SystemExit(f"expected one raw-reads file for {token!r}, found {len(hits)}")
    return hits[0]


def load_biolog(csv_path: Path, wavelength: int) -> pd.DataFrame:
    """Load one plate's reads at one wavelength, ordered by read time."""
    df = pd.read_csv(csv_path)
    df.columns = [c.lstrip("﻿") for c in df.columns]
    df = df[df["Wavelength"] == wavelength].copy()
    df["Read At"] = pd.to_datetime(df["Read At"])
    return df.sort_values("Read At").reset_index(drop=True)


def well_aucs(data_root: Path) -> tuple[pd.DataFrame, dict[str, str]]:
    """Return per-well AUC above the first read, and the SHA-256 of every input file."""
    folder = data_root / R2_REL
    wa = pd.read_excel(folder / "well_assignment.xlsx")
    wa["Well_norm"] = wa["Well"].astype(str).str.replace(r"^([A-H])(\d)$", r"\g<1>0\g<2>", regex=True)
    wa = wa[~wa["Condition_ID"].astype(str).str.startswith("Nd_")]
    trapezoid = getattr(np, "trapezoid", None) or np.trapz  # type: ignore[attr-defined]
    rows = []
    inputs = {"well_assignment.xlsx": sha256_file(folder / "well_assignment.xlsx")}
    for plate, token in PLATE_TOKENS.items():
        raw = one_raw(folder, token)
        inputs[raw.name] = sha256_file(raw)
        df = load_biolog(raw, WAVELENGTH)
        if len(df) != N_READS:
            raise SystemExit(f"{raw.name}: {len(df)} reads at {WAVELENGTH} nm, expected {N_READS}")
        t = (df["Read At"] - df["Read At"].iloc[0]).dt.total_seconds().values / 3600.0
        for _, r in wa[wa["Plate"] == plate].iterrows():
            v = df[r["Well_norm"]].astype(float).values
            rows.append({"Plate": plate, "Well": r["Well_norm"], "Condition_ID": str(r["Condition_ID"]),
                         "AUC_590": float(trapezoid(v - v[0], t)), "window_end_h": float(t[-1])})
    return pd.DataFrame(rows), inputs


def holm(p: np.ndarray) -> np.ndarray:
    """Holm step-down adjusted p-values, in the input order."""
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def contrasts(wells: pd.DataFrame) -> pd.DataFrame:
    """Welch contrast of each designed medium against its own plate's control wells."""
    out = []
    ctrl = wells[wells["Condition_ID"] == "ctrl_media"]
    for cond, g in wells[wells["Condition_ID"].str.match(r"^MPOB_\d+$")].groupby("Condition_ID"):
        plates = g["Plate"].unique()
        if len(plates) != 1 or len(g) != 4:
            raise SystemExit(f"{cond}: expected four wells on one plate")
        c = ctrl[ctrl["Plate"] == plates[0]]["AUC_590"].values
        d = g["AUC_590"].values
        if len(c) != 4:
            raise SystemExit(f"plate {plates[0]}: expected four control wells")
        if not (np.isfinite(d).all() and np.isfinite(c).all()):
            raise SystemExit(f"{cond}: non-finite AUC in the medium or its control wells")
        if not c.mean() > 0:
            raise SystemExit(f"plate {plates[0]}: control mean is not positive")
        vd, vc = d.var(ddof=1) / len(d), c.var(ddof=1) / len(c)
        se = float(np.sqrt(vd + vc))
        if not se > 0:
            raise SystemExit(f"{cond}: zero variance in both groups; the Welch test is undefined")
        df = float((vd + vc) ** 2 / (vd ** 2 / (len(d) - 1) + vc ** 2 / (len(c) - 1)))
        diff = float(d.mean() - c.mean())
        tcrit = float(stats.t.ppf(0.975, df))
        t_stat = diff / se
        out.append({"Condition_ID": cond, "Plate": int(plates[0]), "n": len(d), "mean": float(d.mean()),
                    "sd": float(d.std(ddof=1)), "ctrl_n": len(c), "ctrl_mean": float(c.mean()),
                    "ctrl_sd": float(c.std(ddof=1)), "diff": diff, "se_welch": se, "df": df, "t_stat": t_stat,
                    "p_val": float(2 * stats.t.sf(abs(t_stat), df)),
                    "ci_low": diff - tcrit * se, "ci_high": diff + tcrit * se})
    table = pd.DataFrame(out)
    if not np.isfinite(table["p_val"].values).all():
        raise SystemExit("non-finite p-value; Holm adjustment would misrank it")
    table["p_holm"] = holm(table["p_val"].values)
    for src, dst in (("diff", "percent_change"), ("ci_low", "percent_ci_low"), ("ci_high", "percent_ci_high")):
        table[dst] = 100 * table[src] / table["ctrl_mean"]
    return table.sort_values("percent_change").reset_index(drop=True)


def summarize(wells: pd.DataFrame, table: pd.DataFrame) -> dict[str, Any]:
    """Counts and ranges of the contrast table, for the run summary and the record."""
    holm_sig = table[table["p_holm"] < 0.05]
    plate_means = wells[wells["Condition_ID"] == "ctrl_media"].groupby("Plate")["AUC_590"].mean()
    return {
        "media": int(len(table)),
        "wells": int(len(wells)),
        "window_end_h": sorted({round(float(x), 4) for x in wells["window_end_h"]}),
        "mean_above_control": int((table["diff"] > 0).sum()),
        "mean_below_control": int((table["diff"] < 0).sum()),
        "interval_above_zero": int((table["ci_low"] > 0).sum()),
        "interval_below_zero": int((table["ci_high"] < 0).sum()),
        "holm_lt_0.05": int(len(holm_sig)),
        "holm_higher": int((holm_sig["diff"] > 0).sum()),
        "holm_lower": int((holm_sig["diff"] < 0).sum()),
        "holm_higher_ids": holm_sig[holm_sig["diff"] > 0]
        .sort_values("percent_change", ascending=False)["Condition_ID"].tolist(),
        "holm_lower_ids": holm_sig[holm_sig["diff"] < 0].sort_values("percent_change")["Condition_ID"].tolist(),
        "percent_range": [round(float(table["percent_change"].min()), 1),
                          round(float(table["percent_change"].max()), 1)],
        "plate_control_means": {str(int(k)): round(float(v), 4) for k, v in plate_means.items()},
        "media_per_plate": {str(int(k)): int(v) for k, v in table.groupby("Plate").size().items()},
    }


def chart_order(table: pd.DataFrame) -> pd.DataFrame:
    """The media in the chart's order: rank 1 is the largest percent change."""
    return table.sort_values("percent_change", ascending=False, kind="stable").reset_index(drop=True)


def build_chart(table: pd.DataFrame) -> Any:
    """The ranked percent-change chart as a matplotlib figure (rank 1 = highest)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.edgecolor": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK, "axes.linewidth": 0.6,
                         "xtick.major.width": 0.6, "ytick.major.width": 0.6, "pdf.fonttype": 42})
    fig, ax = plt.subplots(figsize=(6.5, 3.45))
    fig.patch.set_facecolor("white")
    up = int((table["percent_ci_low"] > 0).sum())
    down = int((table["percent_ci_high"] < 0).sum())
    sig = int((table["p_holm"] < 0.05).sum())
    for j, r in enumerate(chart_order(table).itertuples(), 1):
        clear = r.percent_ci_low > 0 or r.percent_ci_high < 0
        c = TEAL if r.percent_ci_low > 0 else (ORANGE if r.percent_ci_high < 0 else MUTED)
        ax.plot([j, j], [r.percent_ci_low, r.percent_ci_high], c=c, lw=1.0 if clear else 0.6,
                alpha=0.85 if clear else 0.5, solid_capstyle="butt")
        ax.scatter(j, r.percent_change, s=11, c=c, zorder=3, linewidths=0)
        if r.p_holm < 0.05:
            ax.scatter(j, r.percent_change, s=52, facecolors="none", edgecolors=INK, linewidths=0.9, zorder=4)
    ax.axhline(0, c=INK, lw=0.6, ls="--")
    ax.text(0.6, -2.5, "MP_plus (own-plate control)", ha="left", va="top", fontsize=7.5, color=INK)
    low = float(table["percent_ci_low"].min())
    ax.set_xlim(0, 70)
    ax.set_ylim(low - 14, float(table["percent_ci_high"].max()) + 36)
    ax.set_xticks([1, 10, 20, 30, 40, 50, 60, 69])
    ax.set_xlabel("69 designed media, ranked by change relative to MP_plus (1 = highest)", fontsize=8.5)
    ax.set_ylabel("590 nm AUC relative to\nown-plate MP_plus (%)", fontsize=8.5)
    ax.spines[["top", "right"]].set_visible(False)
    key = [Line2D([], [], marker="o", color=TEAL, lw=1.0, mfc=TEAL, mec="none", ms=4.5,
                  label=f"Higher; 95% interval above zero ({up})"),
           Line2D([], [], marker="o", color=ORANGE, lw=1.0, mfc=ORANGE, mec="none", ms=4.5,
                  label=f"Lower; 95% interval below zero ({down})"),
           Line2D([], [], marker="o", color=MUTED, lw=0.6, mfc=MUTED, mec="none", ms=4.5,
                  label=f"Interval includes zero ({len(table) - up - down})"),
           Line2D([], [], marker="o", ls="", mfc="none", mec=INK, mew=0.9, ms=6.5,
                  label=f"Holm-adjusted p < 0.05 ({sig})")]
    ax.legend(handles=key, loc="upper right", frameon=False, fontsize=7.5, handletextpad=0.5, borderaxespad=0.2)
    fig.tight_layout()
    return fig


def draw(table: pd.DataFrame, out: Path) -> None:
    """Draw the ranked percent-change chart as PNG (600 dpi) and PDF."""
    import matplotlib.pyplot as plt

    fig = build_chart(table)
    fig.savefig(out, dpi=600, facecolor="white")
    fig.savefig(out.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)


def run(data_root: Path, output_dir: Path, *, figure: bool = True) -> dict[str, Any]:
    """Compute the table, write the outputs to absent paths, and return the summary."""
    wells, inputs = well_aucs(data_root)
    table = contrasts(wells)
    if len(table) != N_MEDIA:
        raise SystemExit(f"expected {N_MEDIA} designed media, got {len(table)}")
    names = [TABLE_NAME, SUMMARY_NAME] + ([FIGURE_NAME, FIGURE_NAME.replace(".png", ".pdf")] if figure else [])
    existing = [name for name in names if (output_dir / name).exists()]
    if existing:
        raise SystemExit(f"refusing to overwrite existing outputs: {existing}")
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / TABLE_NAME, sep="\t", index=False)
    if figure:
        draw(table, output_dir / FIGURE_NAME)
    summary: dict[str, Any] = {
        "generator_sha256": sha256_file(Path(__file__)),
        "inputs_sha256": inputs,
        "counts": summarize(wells, table),
        # The PDF embeds its creation time, so its hash would make this file unrepeatable.
        "outputs_sha256": {
            name: sha256_file(output_dir / name) for name in names if name.endswith((".tsv", ".png"))
        },
    }
    with (output_dir / SUMMARY_NAME).open("x", encoding="utf-8") as destination:
        destination.write(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--data-root", type=Path, required=True,
                        help="Checkout that holds data/experimental/ (read only)")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--no-figure", action="store_true", help="Write the table and summary only")
    args = parser.parse_args(argv)
    print(json.dumps(run(args.data_root, args.output_dir, figure=not args.no_figure), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
