"""Version and schema contracts enforced at builder module boundaries."""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TypeVar

from pydantic.warnings import PydanticDeprecatedSince211

with warnings.catch_warnings():
    # LinkML 1.9.3 emits this while importing its Pydantic generator. Keep the
    # suppression local to the upstream import; all builder warnings remain visible.
    warnings.filterwarnings("ignore", category=PydanticDeprecatedSince211)
    from linkml.validator import Validator
    from linkml.validator.plugins import JsonschemaValidationPlugin

REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = REPO_ROOT / "src/microgrowagents/schema/provenance_manifest.yaml"


@dataclass(frozen=True)
class BuilderVersions:
    """Versioned contracts shared by every round definition."""

    schema: str
    manifest: str


VERSIONS = BuilderVersions(schema="1.9.0", manifest="1.1.0")
SCHEMA_VERSION = VERSIONS.schema
MANIFEST_VERSION = VERSIONS.manifest

Manifest = TypeVar("Manifest", bound=dict)


@lru_cache(maxsize=1)
def _validator() -> Validator:
    """Compile the LinkML validation pipeline once per builder process."""
    return Validator(
        SCHEMA_PATH,
        validation_plugins=[JsonschemaValidationPlugin(closed=True)],
    )


def validate_manifest(instance: Manifest, *, target_class: str) -> Manifest:
    """Validate a round or campaign object without changing its bytes or ordering."""
    with warnings.catch_warnings():
        # LinkML 1.9.3 reads Pydantic instance.model_fields while compiling its
        # generated validator. This is upstream compatibility noise, not a property
        # of the manifest instance; keep every other validation warning visible.
        warnings.filterwarnings(
            "ignore",
            category=PydanticDeprecatedSince211,
        )
        report = _validator().validate(instance, target_class=target_class)
    if report.results:
        details = "; ".join(
            f"{result.severity}: {result.message}" for result in report.results[:8]
        )
        raise ValueError(f"{target_class} boundary validation failed: {details}")
    return instance
