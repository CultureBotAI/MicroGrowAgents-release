"""Stable API for building the campaign's versioned provenance manifests."""

from typing import Any

from microgrowagents.provenance.manifest import canonical_manifest_sha256

from .contracts import MANIFEST_VERSION, SCHEMA_VERSION, VERSIONS, validate_manifest
from .orchestrator import (
    _check_on_disk,
    _repin_predecessor,
    build_all,
    build_campaign_index,
    main,
    render_yaml,
    write_yaml,
)
from .round0 import build_round0
from .round1 import build_round1
from .round2 import build_round2

try:
    from .round3 import build_round3
except ModuleNotFoundError as _round3_missing:
    # The public clean tree leaves the Round-3 builder out: Round 3 belongs to the follow-up
    # paper (#1670). Anything else that fails to import must still fail here.
    if _round3_missing.name != f"{__name__}.round3":
        raise

    def build_round3(round2: dict[str, Any] | None = None) -> dict[str, Any]:
        """Refuse: this copy of the package does not carry the Round-3 manifest builder."""
        raise RuntimeError(
            "The Round-3 provenance-manifest builder is not part of this release; Round 3 belongs "
            "to the follow-up paper (#1670)."
        )
from .runtime import (
    DEFAULT_OUTPUT_DIR,
    GAP_ROUND_LISTS,
    GAP_STORE_DIR,
    PHASE_DESIGNS_OVER_MP_PLUS_PCT,
    PHASE_MP_PLUS_OVER_PUBLISHED_PCT,
    REPO_ROOT,
    _HASH_CACHE_MIN_BYTES,
    _HASH_CACHE_PATH,
    _MISSING_ARTIFACTS,
    _cached_sha256,
    _det_md_git_commit,
    _hash_cache,
    _load_cache,
    _write_cache,
    activity,
    common_agents,
    describe_file,
    describe_git_blob,
    entity,
    environments,
    historical_locked_package_versions,
    load_gap_records,
    locked_package_versions,
    replay,
)

__all__ = [
    "DEFAULT_OUTPUT_DIR",
    "GAP_ROUND_LISTS",
    "GAP_STORE_DIR",
    "MANIFEST_VERSION",
    "PHASE_DESIGNS_OVER_MP_PLUS_PCT",
    "PHASE_MP_PLUS_OVER_PUBLISHED_PCT",
    "REPO_ROOT",
    "SCHEMA_VERSION",
    "VERSIONS",
    "_HASH_CACHE_MIN_BYTES",
    "_HASH_CACHE_PATH",
    "_MISSING_ARTIFACTS",
    "_cached_sha256",
    "_check_on_disk",
    "_det_md_git_commit",
    "_hash_cache",
    "_load_cache",
    "_repin_predecessor",
    "_write_cache",
    "activity",
    "build_all",
    "build_campaign_index",
    "build_round0",
    "build_round1",
    "build_round2",
    "build_round3",
    "canonical_manifest_sha256",
    "common_agents",
    "describe_file",
    "describe_git_blob",
    "entity",
    "environments",
    "historical_locked_package_versions",
    "load_gap_records",
    "locked_package_versions",
    "main",
    "render_yaml",
    "replay",
    "validate_manifest",
    "write_yaml",
]
