"""Explicit case constraints with units and atom accounting, without medium-name rules."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from microgrowagents.projects.models import (
    Medium, ProjectError, convert, fields, number, read_yaml, schema_version, text, unit,
)


def read_constraints(path: Path, medium: Medium) -> list[dict[str, Any]]:
    """Validate linear concentration and elemental-ratio constraints before execution."""
    document = read_yaml(path)
    fields(document, {"schema_version", "constraints"}, {"schema_version", "constraints"}, "constraints")
    schema_version(document)
    if not isinstance(document["constraints"], list):
        raise ProjectError("Unsupported constraint schema")
    components = {component.id: component for component in medium.components}
    seen: set[str] = set()
    for rule in document["constraints"]:
        common = {"id", "kind", "min", "max", "reference", "reviewed_by"}
        if not isinstance(rule, dict):
            raise ProjectError("Constraint must be an object")
        kind = rule.get("kind")
        specific = {"coefficients", "unit"} if kind == "linear" else {"numerator", "denominator"}
        fields(rule, common | specific, common | specific, "constraint")
        if kind not in {"linear", "element_ratio"}:
            raise ProjectError("Constraint kind must be linear or element_ratio")
        rule_id = text(rule["id"], "constraint.id")
        if rule_id in seen:
            raise ProjectError("Duplicate constraint ID")
        seen.add(rule_id)
        text(rule["reference"], "constraint.reference")
        text(rule["reviewed_by"], "constraint.reviewed_by")
        low = number(rule["min"], "constraint.min", minimum=None)
        high = number(rule["max"], "constraint.max", minimum=None)
        if low > high:
            raise ProjectError("Constraint bounds are inverted")
        if kind == "linear":
            coefficients = rule["coefficients"]
            if not isinstance(coefficients, dict) or not coefficients or coefficients.keys() - components.keys():
                raise ProjectError("Linear coefficients require exact ingredient IDs in the submitted medium")
            target_unit = unit(rule["unit"])
            for name, coefficient in coefficients.items():
                number(coefficient, "constraint coefficient", minimum=None)
                component = components[name]
                convert(component.concentration, component.unit, target_unit, component.molecular_weight)
        else:
            for key in ("numerator", "denominator"):
                text(rule[key], key)
            if rule["numerator"] == rule["denominator"] or low < 0:
                raise ProjectError("Element ratios require distinct elements and nonnegative limits")
            for component in medium.components:
                if component.elements is None:
                    raise ProjectError("Every ingredient needs declared element counts for atom accounting")
                component.molar(component.concentration)
    return document["constraints"]


def admissible_candidates(path: Path, medium: Medium, variable_values: Any) -> Any:
    """Evaluate every declared constraint on complete recipes including fixed components."""
    import numpy as np

    rules = read_constraints(path, medium)
    values: dict[str, Any] = {}
    column = 0
    for component in medium.components:
        if component.fixed:
            values[component.id] = np.full(len(variable_values), component.concentration)
        else:
            values[component.id] = variable_values[:, column]
            column += 1
    accepted = np.ones(len(variable_values), dtype=bool)
    by_id = {c.id: c for c in medium.components}
    for rule in rules:
        if rule["kind"] == "linear":
            calculated = np.zeros(len(variable_values))
            for ingredient, coefficient in rule["coefficients"].items():
                component = by_id[ingredient]
                multiplier = convert(1.0, component.unit, rule["unit"], component.molecular_weight)
                calculated += values[ingredient] * coefficient * multiplier
        else:
            numerator = np.zeros(len(variable_values))
            denominator = np.zeros(len(variable_values))
            for component in medium.components:
                atoms = component.elements
                assert atoms is not None  # read_constraints checks every ingredient.
                molar = values[component.id] * component.molar(1.0)
                numerator += molar * atoms.get(rule["numerator"], 0)
                denominator += molar * atoms.get(rule["denominator"], 0)
            calculated = np.full(len(variable_values), np.nan)
            np.divide(numerator, denominator, out=calculated, where=denominator > 0)
        accepted &= np.isfinite(calculated) & (calculated >= rule["min"]) & (calculated <= rule["max"])
    return accepted
