"""Schema-layer tests for the DBTL provenance manifest — the FAST half (#230).

Split out of ``test_provenance_manifest.py`` so the inner loop covers the
subsystem this repo edits most: these tests need only the TRACKED LinkML
schema (no built manifests, no subprocess, no local artifacts) and run in
~3 s, so they land in ``just quick``'s tier — the parent module stays in
``tests/slow_modules.txt`` because its instance/semantics layers rebuild and
hash local state.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from microgrowagents.provenance.manifest import (
    BOUNDARY_DETERMINISM_CLASSES,
    REPLAYABLE_DETERMINISM_CLASSES,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = REPO_ROOT / "src" / "microgrowagents" / "schema" / "provenance_manifest.yaml"


@pytest.fixture(scope="module")
def schema_dict() -> dict:
    """Raw parsed schema YAML."""
    return yaml.safe_load(SCHEMA_PATH.read_text())


@pytest.fixture(scope="module")
def schema_view():
    """SchemaView over the provenance manifest schema."""
    from linkml_runtime import SchemaView

    return SchemaView(str(SCHEMA_PATH))


def test_schema_file_exists():
    assert SCHEMA_PATH.exists(), f"missing schema: {SCHEMA_PATH}"


def test_schema_is_valid_linkml(schema_view):
    """Schema loads and declares the expected identity."""
    assert schema_view.schema.name == "provenance-manifest"
    assert schema_view.schema.id == "https://w3id.org/microgrow/provenance-manifest"


@pytest.mark.parametrize(
    "class_name",
    [
        # Root + campaign framing
        "ProvenanceManifest",
        "CampaignIndex",
        "Campaign",
        "Objective",
        "DBTLRound",
        # PROV triad
        "Entity",
        "Activity",
        "Agent",
        # Reproducibility machinery
        "ReplaySpec",
        "ExecutionEnvironment",
        "PackageVersion",
        "RandomSeed",
        "NondeterminismRecord",
        "LanguageModelInvocation",
        "HumanDecisionRecord",
        "ReproducibilitySummary",
        # Domain specializations
        "WetLabExecution",
        "ProtocolDeviation",
        "DataCorrection",
        "MeasurementModality",
        "DesignSpecification",
        "FactorRange",
        "ModelFitMetric",
        # Interpretation
        "InterpretiveClaim",
        "Evidence",
        # Honesty
        "ProvenanceGap",
        "Parameter",
        "EntityUsage",
    ],
)
def test_schema_declares_class(schema_dict, class_name):
    assert class_name in schema_dict["classes"], f"schema missing class {class_name}"


def test_interpretive_claim_supports_expert_priors(schema_dict):
    """Priors that motivated a claim are modelled separately from its evidence."""
    attrs = schema_dict["classes"]["InterpretiveClaim"]["attributes"]
    assert attrs["expert_priors"]["range"] == "HumanDecisionRecord"
    assert attrs["expert_priors"]["multivalued"] is True
    assert attrs["evidence"]["range"] == "Evidence"


@pytest.mark.parametrize(
    "enum_name",
    [
        "DeterminismClassEnum",
        "DBTLPhaseEnum",
        "ActivityTypeEnum",
        "EntityRoleEnum",
        "AgentTypeEnum",
        "AvailabilityEnum",
        "ClaimStatusEnum",
        "ComparisonMethodEnum",
        "ReplayVerificationEnum",
        "GapTypeEnum",
        "SeverityEnum",
        "NondeterminismKindEnum",
        "ActivityStatusEnum",
        "OptimizationDirectionEnum",
        "RetentionTierEnum",
    ],
)
def test_schema_declares_enum(schema_dict, enum_name):
    assert enum_name in schema_dict["enums"], f"schema missing enum {enum_name}"


def test_determinism_classes_match_module_constants(schema_dict):
    """The schema enum and the Python reproducibility model must agree exactly."""
    schema_values = set(schema_dict["enums"]["DeterminismClassEnum"]["permissible_values"])
    module_values = REPLAYABLE_DETERMINISM_CLASSES | BOUNDARY_DETERMINISM_CLASSES
    assert schema_values == module_values


def test_replayable_and_boundary_classes_are_disjoint():
    assert not (REPLAYABLE_DETERMINISM_CLASSES & BOUNDARY_DETERMINISM_CLASSES)


def test_prov_mappings_present(schema_dict):
    """Core classes carry PROV-O class_uris so the manifest is interoperable."""
    assert schema_dict["classes"]["Entity"]["class_uri"] == "prov:Entity"
    assert schema_dict["classes"]["Activity"]["class_uri"] == "prov:Activity"
    assert schema_dict["classes"]["Agent"]["class_uri"] == "prov:Agent"
    assert "prov" in schema_dict["prefixes"]


def test_tree_root_is_provenance_manifest(schema_dict):
    roots = [n for n, c in schema_dict["classes"].items() if c.get("tree_root")]
    assert roots == ["ProvenanceManifest"]


def test_entity_has_content_addressing_slots(schema_dict):
    attrs = schema_dict["classes"]["Entity"]["attributes"]
    for slot in ("sha256", "size_bytes", "path", "availability", "frozen"):
        assert slot in attrs, f"Entity missing {slot}"


def test_activity_has_determinism_and_replay(schema_dict):
    attrs = schema_dict["classes"]["Activity"]["attributes"]
    assert attrs["determinism"]["range"] == "DeterminismClassEnum"
    assert attrs["determinism"]["required"] is True
    assert attrs["replay"]["range"] == "ReplaySpec"
    assert attrs["nondeterminism"]["range"] == "NondeterminismRecord"
