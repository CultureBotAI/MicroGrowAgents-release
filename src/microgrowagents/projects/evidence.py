"""Shared bound-admission rules for every consumer in the project workflow."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from microgrowagents.corpus import CorpusSelection
from microgrowagents.projects.models import (
    Medium, Organism, ProjectError, fields, number, read_yaml, schema_version, text, unit,
)


def local_path(root: Path, relative: str) -> Path:
    """Resolve a portable project-relative path without escaping the case."""
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ProjectError("Expected a nonempty project-relative path")
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ProjectError(f"Input path escapes its directory: {relative}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ProjectError(f"Input path escapes its directory: {relative}")
    return resolved


def read_evidence(directory: Path, *, filename: str = "records.yaml") -> dict[str, dict[str, Any]]:
    """Validate optional located evidence and its inspected local source bytes."""
    path = local_path(directory, filename)
    if not path.exists():
        return {}
    document = read_yaml(path)
    fields(document, {"schema_version", "records"}, {"schema_version", "records"}, "evidence")
    schema_version(document)
    if not isinstance(document["records"], list):
        raise ProjectError("Unsupported evidence schema")
    records: dict[str, dict[str, Any]] = {}
    for record in document["records"]:
        keys = {"id", "ingredient_id", "status", "reviewed_by", "scope", "min", "max",
                "permitted_use", "source"}
        fields(record, keys, keys, "evidence record")
        record_id = text(record["id"], "evidence.id")
        if record_id in records:
            raise ProjectError("Duplicate evidence identity")
        text(record["ingredient_id"], "evidence.ingredient_id")
        text(record["reviewed_by"], "evidence.reviewed_by")
        if record["status"] not in {"approved", "excluded"}:
            raise ProjectError("Evidence status must be approved or excluded")
        if not isinstance(record["scope"], dict):
            raise ProjectError("Evidence scope must be an object")
        low, high = number(record["min"], "evidence.min"), number(record["max"], "evidence.max")
        if low >= high:
            raise ProjectError("Evidence bounds must be ordered")
        source = fields(record["source"], {"id", "extent", "locator", "file", "sha256"},
                        {"id", "extent", "locator", "file", "sha256"}, "evidence source")
        for key in ("id", "extent", "locator", "file", "sha256"):
            text(source[key], "source." + key)
        artifact = local_path(directory, source["file"])
        if not artifact.is_file() or hashlib.sha256(artifact.read_bytes()).hexdigest() != source["sha256"]:
            raise ProjectError(f"Evidence source hash mismatch or missing file: {source['file']}")
        records[record_id] = record
    return records


def bound_report(
    organism: Organism,
    medium: Medium,
    evidence: dict[str, dict[str, Any]],
    corpus: CorpusSelection | None = None,
) -> dict[str, Any]:
    """Admit supplied bounds at an exact case scope, never using historical heuristics."""
    corpus_record = corpus.load().provenance if corpus is not None else None
    components: list[dict[str, Any]] = []
    blockers: list[str] = []
    variable = 0
    for component in medium.components:
        record: dict[str, Any] = {
            "id": component.id, "name": component.name, "unit": component.unit,
            "concentration": component.concentration, "fixed": component.fixed,
            "roles": list(component.roles), "cofactors": list(component.cofactors),
            "bounds": None,
        }
        bound = component.bounds
        reason = None
        if not component.fixed:
            variable += 1
            if bound is None:
                reason = f"{component.id}: missing reviewed bounds"
            elif bound.basis == "corpus":
                # The maintained corpus expressly authorizes no cultivation bounds.
                reason = f"{component.id}: selected corpus does not authorize cultivation bounds"
            elif bound.basis == "evidence":
                source = evidence.get(bound.reference)
                expected_scope = {
                    "organism_id": organism.id, "strain": organism.strain,
                    "conditions": organism.conditions, "endpoint": organism.endpoint,
                    "unit": component.unit, "concentration_basis": "final",
                }
                if source is None:
                    reason = f"{component.id}: missing bound evidence {bound.reference}"
                elif source["status"] != "approved" or source["permitted_use"] != "cultivation_bound":
                    reason = f"{component.id}: evidence is excluded from cultivation bounds"
                elif source["ingredient_id"] != component.id or source["scope"] != expected_scope:
                    reason = f"{component.id}: evidence scope does not match this case"
                elif organism.endpoint is None or source["source"]["extent"] not in {
                    "primary_full_text", "primary_protocol",
                }:
                    reason = f"{component.id}: endpoint or primary source extent is insufficient"
                elif unit(source["scope"]["unit"]) != component.unit:
                    reason = f"{component.id}: evidence unit mismatch"
                elif bound.min < source["min"] or bound.max > source["max"]:
                    reason = f"{component.id}: proposed bounds exceed the reviewed evidence"
            if reason:
                blockers.append(reason)
            elif bound is not None:
                record["bounds"] = {
                    "min": bound.min, "max": bound.max, "basis": bound.basis,
                    "reference": bound.reference, "reviewed_by": bound.reviewed_by,
                }
        record["status"] = "excluded" if reason else "supplied_fixed" if component.fixed else "admitted"
        record["reason"] = reason
        components.append(record)
    if variable == 0:
        blockers.append("No variable components with reviewed bounds")
    return {
        "status": "blocked" if blockers else "ready",
        "success": not blockers,
        "organism_id": organism.id,
        "medium_id": medium.id,
        "purpose": organism.purpose,
        "components": components,
        "blockers": blockers,
        "roles": {
            role: [c.id for c in medium.components if role in c.roles]
            for role in sorted({role for c in medium.components for role in c.roles})
        },
        "cofactors": {
            cofactor: [c.id for c in medium.components if cofactor in c.cofactors]
            for cofactor in sorted({item for c in medium.components for item in c.cofactors})
        },
        "corpus_provenance": corpus_record,
        "interpretation": "Reviewed design domain; no growth optimum or biological requirement inferred",
    }
