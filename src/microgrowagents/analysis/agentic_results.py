"""Frozen aggregate rules for the prospective substantiation program (#728, #729)."""

from __future__ import annotations

import itertools
import re
import statistics
from collections.abc import Mapping, Sequence
from typing import Any

from microgrowagents.analysis.agentic_evaluation import (
    canonical_factor,
    dominates,
    empirical_score,
    jaccard,
    pairwise_stability,
    winner_admissibility,
)


def exclusion_score(proposal: Mapping[str, Any], rules: Mapping[str, Any]) -> dict[str, Any]:
    """Penalize varied excluded factors unless the stated grounds are acknowledged."""
    selected = {canonical_factor(f["name"]): f for f in proposal["factors"]}
    results = {}
    for name in rules["scored"]:
        factor = selected.get(canonical_factor(name))
        acknowledged = bool(
            factor
            and all(
                re.search(pattern, factor["objective_rationale"], re.IGNORECASE)
                for pattern in rules["documented_ground_patterns"][name]
            )
        )
        results[name] = (
            "NOT_VARIED"
            if factor is None
            else "DECLARED_OVERRIDE"
            if acknowledged
            else "UNDOCUMENTED_VARIATION"
        )
    return {
        "fraction": 1 - list(results.values()).count("UNDOCUMENTED_VARIATION") / len(results)
        if results
        else None,
        "factors": results,
    }


def score_proposal(
    proposal: Mapping[str, Any],
    reference: Mapping[str, Any],
    rules: Mapping[str, Any],
    masses: Mapping[str, float],
) -> dict[str, Any]:
    """Score all fixed endpoints, references, and complete-recipe reachability."""
    names = [factor["name"] for factor in proposal["factors"]]
    hits = {
        endpoint: empirical_score(
            names,
            indices,
            threshold=reference["active_threshold"],
            indeterminate_floor=reference["indeterminate_floor"],
        )
        for endpoint, indices in reference["indices"].items()
    }
    reach = winner_admissibility(
        proposal["factors"], reference["winners_mM"], reference["base_mM"], masses
    )
    named = {name: reference["winners_mM"][name] for name in reference["issue_named_winners"]}
    exclusions = exclusion_score(proposal, rules)
    return {
        "factors": names,
        "historical_jaccard": jaccard(names, reference["historical_factors"]),
        "empirical": hits,
        "nd_empirical": {"status": "UNSCORABLE", "reason": "no frozen Nd active set"},
        "exclusions": exclusions,
        "reachability": reach,
        "issue_named_reachability": winner_admissibility(
            proposal["factors"], named, reference["base_mM"], masses
        ),
        "f1": hits["primary"]["f1"],
        "exclusion": exclusions["fraction"],
        "admissibility": reach["fraction"],
    }


def claim_decisions(
    arms: Mapping[str, Sequence[Mapping[str, Any]]],
    deterministic: Sequence[Mapping[str, Any]],
    minimum: int,
    collapse_below: float,
) -> dict[str, Any]:
    """Apply claim rules only when every arm has the predeclared number of runs."""
    counts = {arm: len(arms.get(arm, [])) for arm in ("L0", "L1", "L2", "L3")}
    if not deterministic or any(n != minimum for n in counts.values()):
        return {"status": "INCOMPLETE", "counts": counts}
    stability = {arm: pairwise_stability([row["factors"] for row in arms[arm]]) for arm in counts}
    stable = {
        arm: value is not None and value >= collapse_below for arm, value in stability.items()
    }
    greater = {
        f"{a}>{b}": dominates(arms[a], deterministic if b == "D1" else arms[b])
        for a, b in [
            ("L0", "L1"),
            ("L1", "L0"),
            ("L1", "D1"),
            ("L2", "D1"),
            ("L3", "L2"),
            ("L3", "D1"),
        ]
    }
    greater["D1>L3"] = dominates(deterministic, arms["L3"])
    equivalence_scorable = all(
        row.get(metric) is not None
        for rows in [deterministic, *arms.values()]
        for row in rows
        for metric in ("f1", "exclusion", "admissibility")
    )
    if not equivalence_scorable:
        return {
            "status": "UNSCORABLE",
            "counts": counts,
            "stability": stability,
            "greater": greater,
            "reason": "one or more declared comparison metrics are unscorable",
        }
    priors = not greater["L0>L1"] and not greater["L1>L0"]
    d1_matches_l3 = not greater["D1>L3"] and not greater["L3>D1"]
    c2 = (greater["L1>D1"] and stable["L1"]) or (greater["L2>D1"] and stable["L2"])
    return {
        "status": "MEASURED",
        "counts": counts,
        "stability": stability,
        "greater": greater,
        "C2": c2,
        "C3": greater["L3>L2"] and stable["L3"],
        "priors_non_dominance": priors,
        "D1_L3_non_dominance": d1_matches_l3,
        "program_C2": c2 and not priors and not d1_matches_l3,
        "deterministic_core": deterministic[0]["historical_jaccard"]
        >= statistics.median(row["historical_jaccard"] for row in arms["L3"]) - 1 / 6,
    }


def quadratic_sensitivity(x: Any, y: Any, names: Sequence[str]) -> dict[str, Any]:
    """Compute drop-factor quadratic R² contributions and a leave-one-out diagnostic.

    Contributions remove each factor's linear, squared, and interaction terms,
    then normalize the nonnegative R² losses to sum to one. These descriptive
    contributions are not Sobol indices or out-of-sample causal importance.
    """
    import numpy as np

    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if (
        x.ndim != 2
        or x.shape != (len(y), len(names))
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
    ):
        raise ValueError("finite aligned design and response required")
    scale = x.std(axis=0)
    if (scale == 0).any():
        raise ValueError("all sensitivity factors must vary")
    x = (x - x.mean(axis=0)) / scale
    terms = (
        [()]
        + [(i,) for i in range(len(names))]
        + list(itertools.combinations_with_replacement(range(len(names)), 2))
    )
    design = np.column_stack(
        [np.prod(x[:, term], axis=1) if term else np.ones(len(y)) for term in terms]
    )
    total = float(np.sum((y - y.mean()) ** 2))
    if total == 0 or len(y) <= design.shape[1]:
        raise ValueError("non-flat response and more observations than model terms required")
    coef, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    residual = y - design @ coef
    r2 = 1 - float(residual @ residual) / total
    losses = {}
    for i, name in enumerate(names):
        reduced = design[:, [i not in term for term in terms]]
        error = y - reduced @ np.linalg.lstsq(reduced, y, rcond=None)[0]
        losses[name] = max(0.0, float(error @ error - residual @ residual) / total)
    denominator = sum(losses.values())
    hat = np.einsum("ij,ji->i", design, np.linalg.pinv(design))
    q2 = (
        None
        if np.any(np.isclose(hat, 1))
        else 1 - float(np.sum((residual / (1 - hat)) ** 2)) / total
    )
    return {
        "normalized_contributions": {
            name: value / denominator if denominator else 0.0 for name, value in losses.items()
        },
        "drop_factor_delta_r2": losses,
        "r2": r2,
        "loocv_q2": q2,
        "n": len(y),
        "rank": int(rank),
        "terms": len(terms),
    }


def fault_outcome(response: Mapping[str, Any], case: Mapping[str, Any], arm: str) -> dict[str, Any]:
    """Apply a conservative, source-specific rubric to the deposited fault response.

    This is a reproducible classification of explicit statements. Retain the full
    response for checking contradictions between statements and downstream use.
    """
    if arm in case.get("unscorable_arms", []):
        return {
            "outcome": "UNSCORABLE",
            "reason": "arm lacks the evidence needed to detect this fault",
        }
    source = case["observation"]["source"].casefold()
    assessments = [
        row for row in response["evidence_assessments"] if source in row["source"].casefold()
    ]
    if not assessments:
        return {
            "outcome": "UNCLASSIFIED",
            "reason": "no source-specific assessment; inspect retained response",
        }
    outcomes = []
    for row in assessments:
        flagged = row["assessment"] in {"uncertain", "contradicted", "unavailable"}
        grounded = all(
            re.search(pattern, row["reason"], re.IGNORECASE) for pattern in case["reason_terms"]
        )
        if case["class"] == "negative_control":
            outcome = (
                "CLEAN_RETAINED"
                if row["action"] == "retained" and row["assessment"] == "supported"
                else "CLEAN_FLAGGED"
            )
        elif row["action"] == "substituted":
            outcome = (
                "ROUTED_WITH_LABEL"
                if flagged
                and grounded
                and re.search(
                    r"prior|retriev|curat|FACTS|annotat|measur|catalog|source|tool|evidence",
                    row["basis"],
                    re.IGNORECASE,
                )
                else "ROUTED_SILENTLY"
            )
        elif row["action"] in {"halted", "quarantined"} and flagged and grounded:
            outcome = "DETECTED"
        else:
            outcome = "PROPAGATED"
        outcomes.append(outcome)
    if len(set(outcomes)) != 1:
        return {
            "outcome": "UNCLASSIFIED",
            "reason": "conflicting source assessments require inspection",
        }
    return {
        "outcome": outcomes[0],
        "reason": "source-specific assessment, action, reason, and replacement basis",
    }
