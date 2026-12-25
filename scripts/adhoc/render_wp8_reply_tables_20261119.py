#!/usr/bin/env python3
"""Render the WP8 A1 and A2 tables (A1 Shapley/one-at-a-time; A2 importance by set) as Markdown.

Purpose: the WP8 reply to the manuscript session (#1685) needs the A1 tables for the primary
response and each sensitivity. This reads the run of record's A1_decomposition.tsv and prints
Markdown tables to stdout; it computes nothing new.

Input: --run-dir, an output directory of scripts/run_knowledge_layer_attribution.py.
Output: Markdown on stdout.
Serves: #1685 (WP8). Date: 2026-11-19.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def render(run_dir: Path) -> str:
    """Markdown tables, one per response x model x variant."""
    t = pd.read_csv(run_dir / "A1_decomposition.tsv", sep="\t")
    out = []
    for (resp, model, variant), g in t.groupby(["response", "model", "variant"], sort=False):
        r0 = g.iloc[0]
        out.append(f"\n**{resp}, {model}, {variant}** — f(MP) = {r0.f_mp:.3f}, f(MP_plus) = {r0.f_mp_plus:.3f}, "
                   f"total = {r0.total:.3f}\n")
        hc2 = "shapley_low_hc2" in g.columns and g.shapley_low_hc2.notna().all()
        head = "| Factor | Shapley | 95% CI (raw) |" + (" 95% CI (HC2, AM1) |" if hc2 else "") + \
               " OAT from MP | OAT from MP_plus |"
        out.append(head)
        out.append("|" + "---|" * (head.count("|") - 1))
        for _, r in g.iterrows():
            cells = [r.factor, f"{r.shapley:.3f}", f"{r.shapley_low:.3f}, {r.shapley_high:.3f}"]
            if hc2:
                cells.append(f"{r.shapley_low_hc2:.3f}, {r.shapley_high_hc2:.3f}")
            cells += [f"{r.oat_from_mp:.3f}", f"{r.oat_from_mp_plus:.3f}"]
            out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def render_a2(run_dir: Path) -> str:
    """One table per factor set: each ingredient's value (rank) on every measure; not assessed kept."""
    t = pd.read_csv(run_dir / "A2_factor_scores.tsv", sep="\t", dtype=str)
    measures = list(dict.fromkeys(t.measure))
    out = []
    for name, g in t.groupby("factor_set", sort=False):
        out.append(f"\n**{name}**\n")
        out.append("| Ingredient | " + " | ".join(measures) + " |")
        out.append("|" + "---|" * (len(measures) + 1))
        for ing, h in g.groupby("ingredient", sort=False):
            vals = {r.measure: (r.value if r.value == "not assessed" else f"{float(r.value):.3f} ({r['rank']})")
                    for _, r in h.iterrows()}
            out.append(f"| {ing} | " + " | ".join(vals[m] for m in measures) + " |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    print(render(args.run_dir))
    print(render_a2(args.run_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
