"""Same-well cross-cluster "double-winner" conditions for round 2.

**Axis (decided 2026-08-06, #241): SAME-WELL, on OBSERVED wells.** Both objectives
come from the arsenazo plate's own wells — growth is that plate's **600 nm OD600**
channel, Nd is its arsenazo readout — and they are joined **per physical well** on
``(Condition_ID, Replicate, Plate, Well)``. This matches the adopted same-well
Pareto (Figure 8 / Table 1, 2026-07-29).

Why this rewrite (#301/#302, from the #300 review): the previous version read
**cross-plate** inputs (Biolog 740 nm growth × arsenazo Nd) *and* consumed the
``cluster_heatmap_replicates.py`` outputs, which **synthesize** replicates from
condition means/SDs rather than clustering observed wells — so it never measured
same-well co-membership and could call a condition a "majority double winner" with
zero wells jointly in both top clusters. This module instead clusters the observed
per-well values itself (deterministic Ward linkage, the same method the analysis
pipeline uses) and computes the double-winner fraction from **wells that are in the
top growth cluster AND the top Nd cluster at the same well**.

Terminology (#292): "Nd uptake" / "top-Nd cluster" is shorthand for soluble-Nd
DEPLETION (lowest arsenazo Nd remaining) — NOT confirmed biological uptake, since
precipitation (PQQ-Nd), cell-surface binding, and plate adsorption also lower
soluble Nd. See ``docs/INSTRUMENT_ASSAY_MAP.md`` §Terminology.

NOTE the deeper caveat (repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md §2.1): each
condition occupies exactly one plate, so even same-well co-membership is a
within-plate statement, not a plate-independent one.

Output: ``outputs/round2_double_winners/double_winners.tsv`` + a markdown summary.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.preprocessing import StandardScaler

KEYS = ["Condition_ID", "Replicate", "Plate", "Well"]


def cluster_wells(df: pd.DataFrame, feature_cols: list[str], n_clusters: int = 5) -> np.ndarray:
    """Assign each observed well row to a cluster (deterministic Ward linkage).

    Standardises ``feature_cols`` then clusters with SciPy ``ward`` linkage +
    ``fcluster(maxclust)`` — the same method as the analysis pipeline, and fully
    deterministic (no seed), so the result is replayable.

    >>> import pandas as pd
    >>> df = pd.DataFrame({"a": [0.0, 0.1, 5.0, 5.1], "b": [0.0, 0.1, 5.0, 5.1]})
    >>> labels = cluster_wells(df, ["a", "b"], n_clusters=2)
    >>> bool(labels[0] == labels[1] and labels[2] == labels[3] and labels[0] != labels[2])
    True
    """
    x = StandardScaler().fit_transform(df[feature_cols].to_numpy(dtype=float))
    z = linkage(x, method="ward")
    return fcluster(z, t=n_clusters, criterion="maxclust")


def top_cluster(labels: np.ndarray, values: np.ndarray, *, higher_is_better: bool) -> int:
    """Cluster whose mean of ``values`` is best (highest growth / lowest Nd remaining).

    Raises on an exact tie for the best mean rather than silently picking one cluster
    (``idxmax``/``idxmin`` would take the first), so an ambiguous "top cluster" surfaces.
    """
    means = pd.Series(values).groupby(labels).mean()
    best = means.max() if higher_is_better else means.min()
    winners = means.index[means == best].tolist()
    if len(winners) > 1:
        raise ValueError(f"tie for the top cluster (mean={best}): clusters {winners}")
    return int(winners[0])


def join_double_winners(
    growth_df: pd.DataFrame,
    nd_df: pd.DataFrame,
    *,
    endpoint: str = "t2",
    n_clusters: int = 5,
) -> tuple[pd.DataFrame, dict]:
    """Per-well same-well double-winner analysis.

    Merges growth and Nd on the physical-well key, clusters each modality on its
    observed absolute timecourse, then for **each well** asks whether it is in the
    top growth cluster AND the top Nd cluster. A condition's ``joint_fraction`` is
    the fraction of its wells that are jointly in both; strict = 1.0, majority ≥ 0.5.

    Returns ``(per_condition_df, meta)``.
    """
    g_cand = [f"OD600_{t}_absolute" for t in ("t1", "t2", "t3")]
    n_cand = [f"Nd_uM_{t}_absolute" for t in ("t1", "t2", "t3")]
    g_end = f"OD600_{endpoint}_absolute"
    n_end = f"Nd_uM_{endpoint}_absolute"

    g = growth_df[KEYS + g_cand]
    n = nd_df[KEYS + n_cand]
    wells = g.merge(n, on=KEYS, how="inner", validate="one_to_one")
    if not (len(wells) == len(g) == len(n)):
        raise ValueError(
            f"same-well merge is not 1:1: growth={len(g)}, nd={len(n)}, joined={len(wells)} "
            "— growth and Nd wells must correspond exactly for a same-well join"
        )

    # Cluster on the absolute timepoints that are actually measured. A timepoint that is
    # ENTIRELY NaN is dropped (and reported) — Nd t1 is like this (arsenazo t1 calibration
    # is unequilibrated/biased). A timepoint that is only PARTIALLY NaN is NOT silently
    # dropped: that would discard real wells' information, so it fails loud instead.
    def _select_features(cand: list[str], name: str) -> tuple[list[str], list[str]]:
        keep, dropped = [], []
        for c in cand:
            nn = wells[c].notna().sum()
            if nn == len(wells):
                keep.append(c)
            elif nn == 0:
                dropped.append(c)
            else:
                raise ValueError(
                    f"{name} feature {c} is partially measured ({nn}/{len(wells)} wells) — "
                    "refusing to silently drop it; fix the input or handle explicitly"
                )
        return keep, dropped

    g_feat, g_dropped = _select_features(g_cand, "growth")
    n_feat, n_dropped = _select_features(n_cand, "Nd")
    for name, dropped in (("growth", g_dropped), ("Nd", n_dropped)):
        if dropped:
            print(f"[join] {name}: dropped fully-unmeasured timepoints {dropped}")
    for end, feat, name in ((g_end, g_feat, "growth"), (n_end, n_feat, "Nd")):
        if end not in feat:
            raise ValueError(f"{name} endpoint {end} is not a fully-measured feature: have {feat}")

    g_labels = cluster_wells(wells, g_feat, n_clusters)
    n_labels = cluster_wells(wells, n_feat, n_clusters)
    top_g = top_cluster(g_labels, wells[g_end].to_numpy(), higher_is_better=True)
    top_n = top_cluster(n_labels, wells[n_end].to_numpy(), higher_is_better=False)

    wells = wells.copy()
    wells["in_top_growth"] = g_labels == top_g
    wells["in_top_nd"] = n_labels == top_n
    # co-membership is PER WELL: the same physical well in both top clusters
    wells["in_both"] = wells["in_top_growth"] & wells["in_top_nd"]

    per_cond = (
        wells.groupby("Condition_ID")
        .agg(
            n_wells=("in_both", "size"),
            n_growth_top=("in_top_growth", "sum"),
            n_nd_top=("in_top_nd", "sum"),
            n_joint=("in_both", "sum"),
            growth_endpoint_mean=(g_end, "mean"),
            Nd_uM_endpoint_mean=(n_end, "mean"),
        )
        .reset_index()
    )
    per_cond["joint_fraction"] = per_cond["n_joint"] / per_cond["n_wells"]
    per_cond["is_strict_double_winner"] = per_cond["joint_fraction"] == 1.0
    per_cond["is_majority_double_winner"] = per_cond["joint_fraction"] >= 0.5

    meta = {"top_growth_cluster": top_g, "top_nd_cluster": top_n, "n_wells": len(wells)}
    return per_cond, meta


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    base = "outputs/plate_designs_v10_maxprooptblock_long__round2_results"
    p.add_argument(
        "--growth-data",
        type=Path,
        default=Path(
            f"{base}_asezuran_samewell_od600_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_processed_data_absolute.tsv"
        ),
        help="Per-well OD600 (arsenazo plate's own 600 nm) processed data.",
    )
    p.add_argument(
        "--nd-data",
        type=Path,
        default=Path(
            f"{base}_asezuran_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__round2_results_asezuran_processed_data_absolute.tsv"
        ),
        help="Per-well arsenazo Nd processed data (same plate/wells).",
    )
    p.add_argument(
        "--pareto-membership",
        type=Path,
        default=Path("outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv"),
        help="Same-well MC-Pareto membership; deterministic_pareto column marks winners.",
    )
    p.add_argument("--output-dir", type=Path, default=Path("outputs/round2_double_winners"))
    p.add_argument("--endpoint-timepoint", choices=["t1", "t2", "t3"], default="t2")
    p.add_argument("--n-clusters", type=int, default=5)
    args = p.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    growth_df = pd.read_csv(args.growth_data, sep="\t")
    nd_df = pd.read_csv(args.nd_data, sep="\t")
    per_cond, meta = join_double_winners(
        growth_df, nd_df, endpoint=args.endpoint_timepoint, n_clusters=args.n_clusters
    )

    # Same-well deterministic Pareto winners (NOT the retired cross-plate pareto_3way, #302).
    # Required input — fail loud rather than silently reporting zero overlap if it is absent.
    if not args.pareto_membership.exists():
        raise FileNotFoundError(
            f"same-well Pareto membership not found: {args.pareto_membership} — the overlap "
            "column depends on it; pass --pareto-membership or generate round2_mc_pareto_samewell"
        )
    m = pd.read_csv(args.pareto_membership, sep="\t")
    flag = m["deterministic_pareto"].astype(str).str.lower().isin(["true", "1", "yes"])
    pareto_ids = set(m.loc[flag, "Condition_ID"].astype(str))
    per_cond["is_pareto_winner"] = per_cond["Condition_ID"].isin(pareto_ids)

    per_cond = per_cond.sort_values(
        ["is_strict_double_winner", "is_majority_double_winner", "joint_fraction", "Condition_ID"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)

    out_tsv = args.output_dir / "double_winners.tsv"
    per_cond.to_csv(out_tsv, sep="\t", index=False)

    strict = per_cond[per_cond["is_strict_double_winner"]]["Condition_ID"].tolist()
    majority = per_cond[
        per_cond["is_majority_double_winner"] & ~per_cond["is_strict_double_winner"]
    ]["Condition_ID"].tolist()
    overlap = per_cond[per_cond["is_majority_double_winner"] & per_cond["is_pareto_winner"]][
        "Condition_ID"
    ].tolist()

    lines = [
        "# Round-2 same-well double-winner conditions",
        "",
        f"- Axis: **same-well** — arsenazo plate 600 nm OD600 × its arsenazo Nd, joined per "
        f"well on {KEYS} ({meta['n_wells']} wells) (#241).",
        f"- Top growth cluster {meta['top_growth_cluster']} (highest mean OD600 {args.endpoint_timepoint}); "
        f"top Nd cluster {meta['top_nd_cluster']} (lowest mean Nd remaining {args.endpoint_timepoint}).",
        "- A **strict** double winner has 100% of its wells in BOTH top clusters at the same "
        "well; a **majority** double winner has ≥50%.",
        "",
        f"- Strict double winners: **{len(strict)}** — {', '.join(strict) or 'none'}",
        f"- Majority (excl. strict): **{len(majority)}** — {', '.join(majority) or 'none'}",
        f"- Overlap with same-well deterministic Pareto winners: **{len(overlap)}** — "
        f"{', '.join(overlap) or 'none'}",
        "",
        '"Nd uptake" here = soluble-Nd depletion, not confirmed biological uptake '
        "(docs/INSTRUMENT_ASSAY_MAP.md §Terminology, #292).",
    ]
    (args.output_dir / "DOUBLE_WINNERS_REPORT.md").write_text("\n".join(lines) + "\n")

    print(f"Same-well wells joined: {meta['n_wells']}")
    print(f"Top growth cluster {meta['top_growth_cluster']}, top Nd cluster {meta['top_nd_cluster']}")
    print(f"Strict double winners: {strict}")
    print(f"Majority (excl strict): {majority}")
    print(f"Overlap with same-well deterministic Pareto: {overlap}")
    print(f"Outputs in {args.output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
