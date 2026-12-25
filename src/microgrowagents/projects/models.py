"""Typed input contracts for isolated organism and medium cases.

These models validate supplied inputs. They do not infer cultivation limits.
"""

from __future__ import annotations

import csv
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml


class ProjectError(ValueError):
    """A case input, identity, or frozen execution contract is invalid."""


class _UniqueLoader(yaml.SafeLoader):
    """Reject duplicate YAML keys instead of silently taking the last value."""


def _unique_mapping(loader: _UniqueLoader, node: yaml.MappingNode) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if not isinstance(key, str) or key in result:
            raise ProjectError("YAML keys must be unique strings")
        result[key] = loader.construct_object(value_node, deep=True)
    return result


_UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def read_yaml(path: Path) -> dict[str, Any]:
    """Read a plain mapping, rejecting malformed YAML and duplicate keys."""
    try:
        value = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueLoader)
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise ProjectError(f"Cannot read case input {path}: {error}") from error
    if not isinstance(value, dict):
        raise ProjectError(f"Expected a mapping in {path}")
    return value


def fields(value: Any, allowed: set[str], required: set[str], label: str) -> dict[str, Any]:
    """Check an object shape before interpreting its values."""
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ProjectError(f"{label} must be an object with string keys")
    missing, extra = required - value.keys(), value.keys() - allowed
    if missing or extra:
        raise ProjectError(f"{label}: missing fields {sorted(missing)}; unknown fields {sorted(extra)}")
    return value


def schema_version(document: dict[str, Any]) -> None:
    """Require the supported integer version, without boolean/float coercion."""
    version = document.get("schema_version")
    if type(version) is not int or version != 1:
        raise ProjectError("Unsupported schema version; expected integer 1")


def text(value: Any, label: str) -> str:
    """Require nonempty text without control characters."""
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
        raise ProjectError(f"{label} must be nonempty text")
    return value.strip()


def identifier(value: Any, label: str) -> str:
    """Require a stable portable identifier, not a path."""
    result = text(value, label)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", result):
        raise ProjectError(f"{label} is not a portable identifier")
    return result


def number(value: Any, label: str, *, minimum: float | None = 0) -> float:
    """Require a finite numeric value, excluding booleans and coercion from strings."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProjectError(f"{label} must be numeric")
    result = float(value)
    if not math.isfinite(result) or (minimum is not None and result < minimum):
        raise ProjectError(f"{label} must be finite and >= {minimum}")
    return result


MOLAR = {"M": 1000.0, "mM": 1.0, "uM": 0.001, "nM": 0.000001}
MASS = {"g/L": 1.0, "mg/L": 0.001, "ug/L": 0.000001, "%w/v": 10.0}
ROLES = {
    "carbon_source", "nitrogen_source", "phosphorus_source", "sulfur_source",
    "energy_source", "buffer", "salt", "trace_element", "metal", "vitamin",
    "cofactor", "water", "other",
}


def unit(value: Any) -> str:
    """Normalize supported concentration units without guessing a concentration basis."""
    result = text(value, "unit").replace("µ", "u").replace("μ", "u")
    if result not in MOLAR and result not in MASS:
        raise ProjectError(f"Unsupported concentration unit: {result}")
    return result


def convert(value: float, source: str, target: str, molecular_weight: float | None) -> float:
    """Convert final concentrations; mass/molar conversion requires explicit g/mol."""
    source, target = unit(source), unit(target)
    value = number(value, "concentration")
    if source in MOLAR and target in MOLAR:
        result = value * (MOLAR[source] / MOLAR[target])
    elif source in MASS and target in MASS:
        result = value * (MASS[source] / MASS[target])
    else:
        if molecular_weight is None or number(molecular_weight, "molecular_weight") <= 0:
            raise ProjectError("Mass/molar conversion requires a positive molecular_weight in g/mol")
        if source in MASS:
            result = value * MASS[source] / molecular_weight * 1000 / MOLAR[target]
        else:
            result = value * MOLAR[source] / 1000 * molecular_weight / MASS[target]
    return number(result, "converted concentration")


@dataclass(frozen=True)
class Organism:
    """An explicit target identity and conditions; no organism is selected implicitly."""

    id: str
    name: str
    strain: str
    conditions: dict[str, Any]
    purpose: str = "design"
    taxon_id: str | None = None
    genome_id: str | None = None
    assembly_accession: str | None = None
    biosample: str | None = None
    endpoint: str | None = None

    @classmethod
    def read(cls, path: Path) -> Organism:
        """Validate an organism profile from YAML."""
        document = read_yaml(path)
        fields(document, set(cls.__dataclass_fields__), {"id", "name", "strain", "conditions"},
               "organism")
        document["id"] = identifier(document["id"], "organism.id")
        document["name"] = text(document["name"], "organism.name")
        document["strain"] = text(document["strain"], "organism.strain")
        conditions = document["conditions"]
        if not isinstance(conditions, dict) or not conditions:
            raise ProjectError("conditions must explicitly describe the intended operating conditions")
        for key, value in conditions.items():
            text(key, "condition name")
            if isinstance(value, str):
                text(value, key)
            else:
                number(value, key, minimum=None)
        if "ph" in conditions and not 0 <= number(conditions["ph"], "ph") <= 14:
            raise ProjectError("ph must be in [0, 14]")
        if document.get("purpose", "design") not in {"design", "software_verification"}:
            raise ProjectError("purpose must be design or software_verification")
        for key in ("name", "strain", "endpoint"):
            if document.get(key) is not None:
                document[key] = text(document[key], key)
        for key in ("id", "taxon_id", "genome_id", "assembly_accession", "biosample"):
            if document.get(key) is not None:
                document[key] = identifier(document[key], key)
        if document.get("taxon_id") and not re.fullmatch(r"NCBITaxon:[0-9]+", document["taxon_id"]):
            raise ProjectError("taxon_id must be an NCBITaxon identifier")
        return cls(**document)


@dataclass(frozen=True)
class Bounds:
    """Explicit reviewed design bounds in the enclosing component's final-concentration unit."""

    min: float
    max: float
    basis: str
    reference: str
    reviewed_by: str

    @classmethod
    def parse(cls, value: Any) -> Bounds:
        """Reject unreviewed, inverted, or unsupported bound records."""
        record = fields(value, set(cls.__dataclass_fields__), set(cls.__dataclass_fields__), "bounds")
        low, high = number(record["min"], "bounds.min"), number(record["max"], "bounds.max")
        if low >= high:
            raise ProjectError("bounds.min must be less than bounds.max")
        if record["basis"] not in {"operator", "evidence", "corpus"}:
            raise ProjectError("bounds.basis must be operator, evidence or corpus")
        return cls(low, high, record["basis"], text(record["reference"], "bounds.reference"),
                   text(record["reviewed_by"], "bounds.reviewed_by"))


@dataclass(frozen=True)
class Component:
    """A chemically identified fixed or varied ingredient in a starting medium."""

    id: str
    name: str
    concentration: float
    unit: str
    roles: tuple[str, ...]
    fixed: bool
    bounds: Bounds | None = None
    molecular_weight: float | None = None
    stock_concentration: float | None = None
    stock_unit: str | None = None
    elements: dict[str, int] | None = None
    cofactors: tuple[str, ...] = ()

    @classmethod
    def parse(cls, value: Any) -> Component:
        """Validate composition, review, units, and any declared stock capacity."""
        record = fields(value, set(cls.__dataclass_fields__),
                        {"id", "name", "concentration", "unit", "roles", "fixed"}, "component")
        if type(record["fixed"]) is not bool:
            raise ProjectError("component.fixed must be a boolean")
        roles = record["roles"]
        if not isinstance(roles, list) or not roles or any(role not in ROLES for role in roles):
            raise ProjectError(f"roles must be selected from {sorted(ROLES)}")
        if len(set(roles)) != len(roles):
            raise ProjectError("Duplicate component role")
        bounds = Bounds.parse(record["bounds"]) if record.get("bounds") is not None else None
        concentration = number(record["concentration"], "concentration")
        if bounds is not None:
            if record["fixed"]:
                raise ProjectError("A fixed component cannot have variable bounds")
            if not bounds.min <= concentration <= bounds.max:
                raise ProjectError("Starting concentration must lie within declared bounds")
        mw = record.get("molecular_weight")
        if mw is not None:
            mw = number(mw, "molecular_weight")
            if mw == 0:
                raise ProjectError("molecular_weight must be positive")
        elements = record.get("elements")
        if elements is not None:
            if not isinstance(elements, dict) or not elements:
                raise ProjectError("elements must be a nonempty atom-count mapping")
            for symbol, count in elements.items():
                if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z][a-z]?", symbol):
                    raise ProjectError("Invalid element symbol")
                if type(count) is not int or count < 0:
                    raise ProjectError("Element counts must be nonnegative integers")
        cofactors = record.get("cofactors", [])
        if not isinstance(cofactors, list):
            raise ProjectError("cofactors must be a list")
        cofactors = tuple(text(item, "cofactor identity") for item in cofactors)
        if len(set(cofactors)) != len(cofactors):
            raise ProjectError("Duplicate cofactor identity")
        stock, stock_unit = record.get("stock_concentration"), record.get("stock_unit")
        if (stock is None) != (stock_unit is None):
            raise ProjectError("stock_concentration and stock_unit must be supplied together")
        selected_unit = unit(record["unit"])
        if stock is not None:
            stock = number(stock, "stock_concentration")
            stock_unit = unit(stock_unit)
            available = convert(stock, stock_unit, selected_unit, mw)
            required = bounds.max if bounds is not None else concentration
            if stock == 0 or available < required - 1e-12 * max(1, required):
                raise ProjectError("Declared stock is below a required final concentration")
        component_id = identifier(record["id"], "component.id")
        if not record["fixed"] and component_id in {"admissible", "candidate_id", "condition_id"}:
            raise ProjectError(f"Variable ingredient ID is reserved for design metadata: {component_id}")
        return cls(component_id, text(record["name"], "component.name"),
                   concentration, selected_unit, tuple(roles), record["fixed"], bounds, mw,
                   stock, stock_unit, elements, cofactors)

    def molar(self, value: float) -> float:
        """Express a component concentration as mmol/L with explicit mass conversion."""
        return convert(value, self.unit, "mM", self.molecular_weight)


@dataclass(frozen=True)
class Medium:
    """An arbitrary submitted medium; roles and coverage derive only from its components."""

    id: str
    name: str
    components: tuple[Component, ...]

    def document(self) -> dict[str, Any]:
        """Return the canonical YAML-compatible input representation."""
        result = asdict(self)
        result["components"] = [
            {**asdict(component), "roles": list(component.roles), "cofactors": list(component.cofactors)}
            for component in self.components
        ]
        return result


def read_medium(path: Path) -> Medium:
    """Read the generic medium YAML or equivalent flat CSV exchange format."""
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = reader.fieldnames or []
            allowed = {"id", "name", "concentration", "unit", "roles", "fixed", "min", "max",
                       "basis", "reference", "reviewed_by", "molecular_weight",
                       "stock_concentration", "stock_unit", "elements", "cofactors"}
            if len(headers) != len(set(headers)) or set(headers) - allowed:
                raise ProjectError("Duplicate or unknown medium CSV columns")
            components = []
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ProjectError("Malformed medium CSV row")
                item: dict[str, Any] = {key: value for key, value in row.items() if value != ""}
                for key in ("concentration", "molecular_weight", "stock_concentration"):
                    if key in item:
                        try:
                            item[key] = float(item[key])
                        except ValueError as error:
                            raise ProjectError(f"Invalid numeric CSV field {key}") from error
                if item.get("fixed") not in {"true", "false"}:
                    raise ProjectError("CSV fixed must be true or false")
                item["fixed"] = item["fixed"] == "true"
                item["roles"] = item.get("roles", "").split("|")
                if "cofactors" in item:
                    item["cofactors"] = item["cofactors"].split("|")
                if "elements" in item:
                    import json
                    try:
                        item["elements"] = json.loads(item["elements"])
                    except ValueError as error:
                        raise ProjectError("CSV elements must be a JSON atom-count object") from error
                if any(key in item for key in ("min", "max", "basis", "reference", "reviewed_by")):
                    bounds = {key: item.pop(key) for key in
                              ("min", "max", "basis", "reference", "reviewed_by") if key in item}
                    try:
                        for key in ("min", "max"):
                            if key in bounds:
                                bounds[key] = float(bounds[key])
                    except ValueError as error:
                        raise ProjectError("Invalid numeric CSV bounds") from error
                    item["bounds"] = bounds
                components.append(item)
        document = {"id": path.stem, "name": path.stem, "components": components}
    else:
        document = read_yaml(path)
    fields(document, {"id", "name", "components"}, {"id", "name", "components"}, "medium")
    if not isinstance(document["components"], list) or not document["components"]:
        raise ProjectError("Medium requires at least one component")
    parsed = tuple(Component.parse(item) for item in document["components"])
    if len({component.id for component in parsed}) != len(parsed):
        raise ProjectError("Duplicate component identity")
    if len({component.name.casefold() for component in parsed}) != len(parsed):
        raise ProjectError("Duplicate component name")
    return Medium(identifier(document["id"], "medium.id"), text(document["name"], "medium.name"), parsed)
