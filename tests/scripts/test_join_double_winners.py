"""Regression tests for the SAME-WELL double-winner join (#241 / #301 / #302).

The prior version clustered synthetic replicates and computed growth/Nd top-cluster
fractions independently by Condition_ID, so a condition could be a "majority double
winner" with **zero** wells jointly in both top clusters (#301). These tests pin the
corrected behaviour: co-membership is computed **per physical well**, so a condition
whose growth-top and Nd-top wells are disjoint scores joint_fraction = 0.
"""

import pandas as pd
import pytest

from scripts.join_round2_double_winners import join_double_winners


def _wells(rows: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build matching growth + Nd per-well frames from compact rows.

    Each row gives Condition_ID, Well, Replicate, Plate, od (OD600) and nd (Nd remaining);
    all three timepoints are set to the same value so clustering is effectively 1-D.
    """
    g, n = [], []
    for r in rows:
        key = {k: r[k] for k in ("Condition_ID", "Well", "Replicate", "Plate")}
        g.append({**key, **{f"OD600_{t}_absolute": r["od"] for t in ("t1", "t2", "t3")}})
        n.append({**key, **{f"Nd_uM_{t}_absolute": r["nd"] for t in ("t1", "t2", "t3")}})
    return pd.DataFrame(g), pd.DataFrame(n)


def test_per_well_comembership_disjoint_scores_zero():
    """The #301 bug: growth-top and Nd-top wells disjoint → NOT a double winner."""
    rows = [
        # STRICT: both wells high growth + low Nd remaining (double winners)
        {"Condition_ID": "STRICT", "Well": "A1", "Replicate": 1, "Plate": "P1", "od": 1.0, "nd": 0.0},
        {"Condition_ID": "STRICT", "Well": "A2", "Replicate": 2, "Plate": "P1", "od": 1.0, "nd": 0.0},
        # DISJOINT: well1 high growth + HIGH Nd (growth-top only); well2 low growth + low Nd (Nd-top only)
        {"Condition_ID": "DISJOINT", "Well": "B1", "Replicate": 1, "Plate": "P1", "od": 1.0, "nd": 9.0},
        {"Condition_ID": "DISJOINT", "Well": "B2", "Replicate": 2, "Plate": "P1", "od": 0.0, "nd": 0.0},
    ]
    growth, nd = _wells(rows)
    per_cond, meta = join_double_winners(growth, nd, endpoint="t2", n_clusters=2)
    by_id = per_cond.set_index("Condition_ID")

    assert by_id.loc["STRICT", "joint_fraction"] == 1.0
    assert bool(by_id.loc["STRICT", "is_strict_double_winner"])
    # The old per-condition-fraction method scored DISJOINT as a majority winner
    # (growth_fraction 0.5, nd_fraction 0.5); per-well co-membership scores it 0.
    assert by_id.loc["DISJOINT", "n_joint"] == 0
    assert by_id.loc["DISJOINT", "joint_fraction"] == 0.0
    assert not bool(by_id.loc["DISJOINT", "is_majority_double_winner"])


def test_majority_between_half_and_full():
    rows = [
        {"Condition_ID": "MAJ", "Well": "A1", "Replicate": 1, "Plate": "P1", "od": 1.0, "nd": 0.0},  # double
        {"Condition_ID": "MAJ", "Well": "A2", "Replicate": 2, "Plate": "P1", "od": 1.0, "nd": 0.0},  # double
        {"Condition_ID": "MAJ", "Well": "A3", "Replicate": 3, "Plate": "P1", "od": 0.0, "nd": 9.0},  # neither
        # anchors so both clusters are populated
        {"Condition_ID": "LOW", "Well": "C1", "Replicate": 1, "Plate": "P1", "od": 0.0, "nd": 9.0},
    ]
    growth, nd = _wells(rows)
    per_cond, _ = join_double_winners(growth, nd, endpoint="t2", n_clusters=2)
    maj = per_cond.set_index("Condition_ID").loc["MAJ"]
    assert maj["n_joint"] == 2 and maj["n_wells"] == 3
    assert maj["joint_fraction"] == pytest.approx(2 / 3)
    assert bool(maj["is_majority_double_winner"]) and not bool(maj["is_strict_double_winner"])


def test_merge_must_be_one_to_one():
    """A growth well with no matching Nd well must fail loud, not silently drop."""
    rows = [
        {"Condition_ID": "X", "Well": "A1", "Replicate": 1, "Plate": "P1", "od": 1.0, "nd": 0.0},
        {"Condition_ID": "X", "Well": "A2", "Replicate": 2, "Plate": "P1", "od": 1.0, "nd": 0.0},
    ]
    growth, nd = _wells(rows)
    nd = nd.iloc[:1]  # drop a Nd well → 2 growth vs 1 Nd
    with pytest.raises(ValueError):
        join_double_winners(growth, nd, endpoint="t2", n_clusters=2)


def test_nd_endpoint_must_be_measured():
    rows = [
        {"Condition_ID": "X", "Well": "A1", "Replicate": 1, "Plate": "P1", "od": 1.0, "nd": 0.0},
        {"Condition_ID": "X", "Well": "A2", "Replicate": 2, "Plate": "P1", "od": 0.0, "nd": 9.0},
    ]
    growth, nd = _wells(rows)
    nd["Nd_uM_t2_absolute"] = float("nan")  # endpoint unmeasured
    with pytest.raises(ValueError):
        join_double_winners(growth, nd, endpoint="t2", n_clusters=2)
