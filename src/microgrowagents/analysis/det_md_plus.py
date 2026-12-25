"""Deterministic frequency, annotation, and citation rules for the D1 arm (#728)."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from microgrowagents.analysis.agentic_evaluation import canonical_factor, molar_range, quantile

CITATION_FIELDS = (
    "Lower Bound Citation (DOI)",
    "Upper Bound Citation (DOI)",
    "Toxicity Citation (DOI)",
    "Optimal Conc. DOI",
)


def _concentration(text: str) -> tuple[float, str] | None:
    match = re.fullmatch(
        r"\s*([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)\s*(mM|uM|µM|μM|nM|M|g/L|mg/L)\s*", text
    )
    return (float(match[1]), match[2]) if match else None


def _cited_range(row: Mapping[str, str], masses: Mapping[str, float]) -> tuple[float, float] | None:
    if not row.get(CITATION_FIELDS[0], "").strip() or not row.get(CITATION_FIELDS[1], "").strip():
        return None
    low, high = (
        _concentration(row.get("Lower Bound", "")),
        _concentration(row.get("Upper Bound", "")),
    )
    if low is None or high is None:
        return None
    lower = molar_range(
        {"name": row["Component"], "min": low[0], "max": low[0], "unit": low[1]}, masses
    )
    upper = molar_range(
        {"name": row["Component"], "min": high[0], "max": high[0], "unit": high[1]}, masses
    )
    if lower is None or upper is None or not 0 <= lower[0] < upper[1]:
        return None
    return lower[0], upper[1]


def choose_factors(
    ingredients: Sequence[Mapping[str, str]],
    properties: Sequence[Mapping[str, str]],
    products: Sequence[str],
    rules: Mapping[str, Any],
    *,
    n_media: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Select a proposal using only E and independently frozen rule definitions."""
    if n_media <= 0:
        raise ValueError("positive MediaDive denominator required")
    grouped: dict[str, list[Mapping[str, str]]] = defaultdict(list)
    property_rows: dict[str, list[Mapping[str, str]]] = defaultdict(list)
    for row in ingredients:
        grouped[canonical_factor(row["ingredient_name"])].append(row)
    for row in properties:
        property_rows[canonical_factor(row["Component"])].append(row)
    candidates = (
        set(grouped) | set(property_rows) | {canonical_factor(x) for x in rules["fact_candidates"]}
    )
    corpus = "\n".join(products)
    ranking: list[dict[str, Any]] = []
    for name in sorted(candidates):
        normalized = unicodedata.normalize("NFKC", name).lower()
        if name != "phosphate" and any(p in normalized for p in rules["fixed_patterns"]):
            continue
        rows, props = grouped.get(name, []), property_rows.get(name, [])
        frequency = len({r["media_id"] for r in rows}) / n_media
        pattern = rules["genome_patterns"].get(name)
        genome = int(bool(pattern and re.search(pattern, corpus, flags=re.IGNORECASE)))
        literature = int(
            any(row.get(field, "").strip() for row in props for field in CITATION_FIELDS)
        )
        if frequency == 0 and genome == 0:
            continue
        ranking.append(
            {
                "name": name,
                "score_genome": genome,
                "score_literature": literature,
                "score_frequency": frequency,
                "range": _range(name, rows, props, rules["molar_masses"]),
            }
        )
    ranking.sort(
        key=lambda r: (
            -(r["score_genome"] + r["score_literature"]),
            -r["score_frequency"],
            r["name"].casefold(),
        )
    )
    factors: list[dict[str, Any]] = []
    for candidate in ranking:
        interval = candidate["range"]
        if interval["min"] is None or interval["max"] is None or interval["min"] >= interval["max"]:
            candidate["selection_status"] = "NO_VARIABLE_RANGE"
            continue
        if len(factors) >= rules["n_factors"]:
            candidate["selection_status"] = "BELOW_SELECTION_CUTOFF"
            continue
        candidate["selection_status"] = "SELECTED"
        factors.append(
            {
                "name": candidate["name"],
                **interval,
                "objective_rationale": "Fixed frequency/annotation/citation ranking for the two-objective design task.",
            }
        )
    return {
        "factors": factors,
        "excluded": [],
        "objectives_addressed": ["biomass", "nd_depletion"],
        "notes": "D1 deterministic rules; no mechanistic claim is inferred from annotation presence or a DOI alone.",
    }, ranking


def _range(
    name: str,
    rows: Sequence[Mapping[str, str]],
    props: Sequence[Mapping[str, str]],
    masses: Mapping[str, float],
) -> dict[str, Any]:
    cited = [bounds for row in props if (bounds := _cited_range(row, masses)) is not None]
    if cited:
        # Phosphate is a declared composite factor: sum the separate salts.
        low = sum(x[0] for x in cited) if name == "phosphate" else min(x[0] for x in cited)
        high = sum(x[1] for x in cited) if name == "phosphate" else max(x[1] for x in cited)
        return {"min": low, "max": high, "unit": "mM"}
    molar_values, mass_values = [], []
    for row in rows:
        try:
            value = float(row.get("grams_per_liter", ""))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(value) or value < 0:
            continue
        mass_values.append(value)
        converted = molar_range(
            {"name": row["ingredient_name"], "min": value, "max": value, "unit": "g/L"}, masses
        )
        if converted is not None:
            molar_values.append(converted[0])
    values = molar_values if len(molar_values) == len(mass_values) else []
    if values or mass_values:
        usable = values or mass_values
        low, high = quantile(usable, 0.25), quantile(usable, 0.75)
        # A degenerate distribution is recorded in the ranking but cannot
        # supply a varied factor. Selection proceeds to the next ranked entry.
        return {"min": low, "max": high, "unit": "mM" if values else "g/L"}
    return {"min": None, "max": None, "unit": "unavailable"}
