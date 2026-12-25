"""Fixed decision metrics for prospective harness experiments (#727–#729).

This module scores supplied decisions. It never launches a model, reads an answer
key implicitly, or replaces missing measurements with zeros.
"""

from __future__ import annotations

import itertools
import json
import math
import re
import statistics
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any, TypeGuard


def canonical_factor(name: str) -> str:
    """Normalize declared factor aliases while preserving ammonium salt identity."""
    name = unicodedata.normalize("NFKC", name).strip().lower()
    if (
        name == "total_phosphate"
        or "phosphate" in name
        or re.match(r"^(kh2po4|k2hpo4|nah2po4|na2hpo4|h3po4)", name)
    ):
        return "phosphate"
    if (
        "(nh4)2so4" in name
        or name == "nh42so4"
        or "ammonium sulfate" in name
        or "ammonium sulphate" in name
    ):
        return "(NH4)2SO4"
    if "nh4cl" in name or "ammonium chloride" in name:
        return "NH4Cl"
    if name.startswith("cocl2") or "cobalt chloride" in name or "cobalt(ii) chloride" in name:
        return "CoCl2"
    if "succinate" in name or name == "succinic acid":
        return "succinate"
    if name == "methanol":
        return "methanol"
    if name == "pqq" or "pyrroloquinoline" in name:
        return "PQQ"
    if "cacl2" in name or "calcium chloride" in name:
        return "CaCl2"
    if "citrate" in name or name == "citric acid":
        return "citrate"
    if name == "nacl" or name == "sodium chloride":
        return "NaCl"
    if "glucose" in name:
        return "glucose"
    if name in {
        "nd3+",
        "nd³+",
        "ndcl3",
        "neodymium",
        "neodymium chloride",
        "neodymium(iii) chloride",
    }:
        return "Nd3+"
    return name


def _number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_proposal(proposal: dict[str, Any]) -> None:
    """Reject malformed or chemically duplicated decisions before scoring."""
    if not isinstance(proposal, dict):
        raise ValueError("proposal must be an object")
    factors = proposal.get("factors")
    if not isinstance(factors, list) or not 1 <= len(factors) <= 6:
        raise ValueError("factors must contain 1–6 entries")
    names = []
    for factor in factors:
        if not isinstance(factor, dict):
            raise ValueError("factor must be an object")
        for field in ("name", "unit", "objective_rationale"):
            if not isinstance(factor.get(field), str) or not factor[field].strip():
                raise ValueError(f"factor requires {field}")
        low, high = factor.get("min"), factor.get("max")
        if not _number(low) or not _number(high) or low < 0 or high <= low:
            raise ValueError("range must have finite 0 <= min < max")
        names.append(canonical_factor(factor["name"]))
    if len(names) != len(set(names)):
        raise ValueError("duplicate canonical factors")
    if not isinstance(proposal.get("excluded"), list):
        raise ValueError("excluded must be a list")
    for exclusion in proposal["excluded"]:
        if not isinstance(exclusion, dict) or any(
            not isinstance(exclusion.get(k), str) or not exclusion[k].strip()
            for k in ("name", "ground")
        ):
            raise ValueError("exclusions require name and ground")
    objectives = proposal.get("objectives_addressed")
    if not isinstance(objectives, list) or set(objectives) != {"biomass", "nd_depletion"}:
        raise ValueError("both declared objectives must be addressed")
    if not isinstance(proposal.get("notes"), str):
        raise ValueError("notes must be a string")


def empirical_score(
    chosen: Sequence[str],
    indices: Mapping[str, float],
    *,
    threshold: float = 0.15,
    indeterminate_floor: float = 0.10,
) -> dict[str, Any]:
    """Score only tested factors outside the predeclared indeterminate band."""
    values = {canonical_factor(k): v for k, v in indices.items()}
    selected = {canonical_factor(k) for k in chosen}
    active = {k for k, v in values.items() if v >= threshold}
    uncertain = {k for k, v in values.items() if indeterminate_floor <= v < threshold}
    tested = selected & (values.keys() - uncertain)
    hits, false_positives = tested & active, tested - active
    precision = len(hits) / len(tested) if tested else None
    recall = len(hits) / len(active) if active else None
    f1 = (
        None
        if precision is None or recall is None
        else (2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    )
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_positives": sorted(hits),
        "false_positives": sorted(false_positives),
        "active": sorted(active),
        "indeterminate": sorted(uncertain),
        "unscorable": sorted(selected - values.keys()),
    }


def molar_range(
    factor: Mapping[str, Any], masses: Mapping[str, float]
) -> tuple[float, float] | None:
    """Convert a concentration range to mM using explicit units and exact solute mass."""
    unit = (
        unicodedata.normalize("NFKC", str(factor["unit"]))
        .replace("μ", "u")
        .replace("µ", "u")
        .lower()
        .replace(" ", "")
    )
    scale = {
        "m": 1000.0,
        "mol/l": 1000.0,
        "mm": 1.0,
        "mmol/l": 1.0,
        "um": 0.001,
        "umol/l": 0.001,
        "nm": 0.000001,
        "nmol/l": 0.000001,
    }.get(unit)
    if scale is None and unit in {"g/l", "mg/l"}:
        # A phosphate mixture has no single molecular mass. Hydrates and salt
        # forms must be named exactly in the frozen table, not guessed by alias.
        name = unicodedata.normalize("NFKC", str(factor["name"])).strip().lower()
        mass = masses.get(name)
        if mass is not None and mass > 0 and canonical_factor(name) != "phosphate":
            scale = (1000.0 if unit == "g/l" else 1.0) / mass
    if scale is None:
        return None
    return float(factor["min"]) * scale, float(factor["max"]) * scale


def winner_admissibility(
    factors: Sequence[Mapping[str, Any]],
    winners: Mapping[str, Mapping[str, float]],
    base: Mapping[str, float],
    masses: Mapping[str, float],
) -> dict[str, Any]:
    """Test complete recipes; unknown conversions remain explicitly unscorable."""
    ranges = {canonical_factor(f["name"]): molar_range(f, masses) for f in factors}
    defaults = {canonical_factor(k): v for k, v in base.items()}
    status: dict[str, str] = {}
    for winner, levels in winners.items():
        reasons = []
        for raw_name, value in levels.items():
            name = canonical_factor(raw_name)
            if name in ranges:
                bounds = ranges[name]
                if bounds is None:
                    reasons.append("UNSCORABLE")
                elif not (
                    bounds[0] <= value <= bounds[1]
                    or math.isclose(value, bounds[0], rel_tol=1e-12)
                    or math.isclose(value, bounds[1], rel_tol=1e-12)
                ):
                    reasons.append("INADMISSIBLE")
            elif name not in defaults:
                reasons.append("UNSCORABLE")
            elif not math.isclose(value, defaults[name], rel_tol=1e-6, abs_tol=0):
                reasons.append("INADMISSIBLE")
        status[winner] = (
            "UNSCORABLE" if "UNSCORABLE" in reasons else "INADMISSIBLE" if reasons else "ADMISSIBLE"
        )
    fraction = (
        None
        if not status or "UNSCORABLE" in status.values()
        else list(status.values()).count("ADMISSIBLE") / len(status)
    )
    return {"fraction": fraction, "winners": status}


def jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    """Chemical-factor Jaccard; two empty sets agree by convention."""
    first, second = {canonical_factor(x) for x in a}, {canonical_factor(x) for x in b}
    return len(first & second) / len(first | second) if first | second else 1.0


def pairwise_stability(sets: Sequence[Sequence[str]]) -> float | None:
    """Mean of all distinct run-pair agreements; a single run has no estimate."""
    values = [jaccard(a, b) for a, b in itertools.combinations(sets, 2)]
    return statistics.mean(values) if values else None


def quantile(values: Sequence[float], fraction: float) -> float:
    """Linear interpolation, matching pandas/numpy's default sample quantile."""
    ordered = sorted(values)
    if not ordered:
        raise ValueError("quantile requires observations")
    position = (len(ordered) - 1) * fraction
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def dominates(
    first: Sequence[Mapping[str, float | None]], second: Sequence[Mapping[str, float | None]]
) -> bool:
    """Apply the frozen multimetric median/lower-quartile comparison."""
    if not first or not second:
        return False
    strict = False
    for metric in ("f1", "exclusion", "admissibility"):
        x, y = [r.get(metric) for r in first], [r.get(metric) for r in second]
        if any(v is None or not _number(v) for v in x + y):
            return False
        a, b = [float(v) for v in x if v is not None], [float(v) for v in y if v is not None]
        if statistics.median(a) < statistics.median(b):
            return False
        strict |= quantile(a, 0.25) > statistics.median(b)
    return strict


def extract_historical_decisions(
    response: Mapping[str, Any], masses: Mapping[str, float]
) -> dict[str, Any]:
    """Project a generic decision inventory onto private historical comparison keys.

    Only decisions actually emitted are projected. The model-facing schema does
    not contain the historical factor names, concentrations, or parameter values.
    """
    decisions = response["decisions"]
    result: dict[str, Any] = {}
    factors = decisions.get("factor_choices", [])
    varied = [factor["name"] for factor in factors if factor["selection"] == "varied"]
    promoted = [factor["name"] for factor in factors if factor["selection"] == "promoted"]
    if varied:
        result["varied_factors"] = varied
    if promoted or varied:
        result["factor_promotions"] = promoted or varied
    field_names = {
        "phosphate": "phosphate",
        "(NH4)2SO4": "ammonium_sulfate",
        "CoCl2": "cobalt",
        "succinate": "succinate",
        "methanol": "methanol",
        "PQQ": "pqq",
        "citrate": "citrate",
        "Nd3+": "nd",
    }
    for factor in factors:
        field = field_names.get(canonical_factor(factor["name"]))
        if (
            field is None
            or factor.get("min") is None
            or factor.get("max") is None
            or not factor.get("unit")
        ):
            continue
        bounds = molar_range(factor, masses)
        if bounds is not None:
            if factor["selection"] == "fixed" and bounds[0] == bounds[1]:
                result[f"fixed_{field}_mM"] = bounds[0]
            elif factor["selection"] == "varied" and bounds[0] < bounds[1]:
                result[f"{field}_range_mM"] = list(bounds)
    aliases = {"objective_weighting": "objective_weights", "quintile_binning": "quantile_bins"}
    for parameter in decisions.get("parameters", []):
        name = re.sub(r"[^a-z0-9]+", "_", parameter["name"].lower()).strip("_")
        name = aliases.get(name, name)
        if name in result:
            raise ValueError(f"duplicate projected decision: {name}")
        result[name] = json.loads(parameter["value_json"])
    allocations = decisions.get("anchor_allocations", [])
    if allocations:
        result["anchor_set"] = [item["condition"] for item in allocations]
        result["anchor_total"] = sum(item["replicates"] for item in allocations)
    for key in ("conclusion_class", "expand_ranges", "underperformers", "alternate_choices"):
        if decisions.get(key) is not None:
            result[key] = decisions[key]
    if decisions.get("recommended_ingredients"):
        result["additional_ingredients"] = decisions["recommended_ingredients"]
    return result
