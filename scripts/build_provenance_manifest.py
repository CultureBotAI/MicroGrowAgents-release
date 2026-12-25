#!/usr/bin/env python3
"""Build schema-validated DBTL provenance manifests.

The versioned round definitions and assembly implementation live under
``microgrowagents.provenance.builder``. This file intentionally remains only a
CLI and compatibility adapter for existing automation.
"""

from __future__ import annotations

from microgrowagents.provenance.builder import (
    DEFAULT_OUTPUT_DIR,
    MANIFEST_VERSION,
    PHASE_DESIGNS_OVER_MP_PLUS_PCT,
    PHASE_MP_PLUS_OVER_PUBLISHED_PCT,
    REPO_ROOT,
    SCHEMA_VERSION,
    _check_on_disk,
    _det_md_git_commit,
    _repin_predecessor,
    activity,
    build_all,
    build_campaign_index,
    build_round0,
    build_round1,
    build_round2,
    canonical_manifest_sha256,
    common_agents,
    describe_file,
    describe_git_blob,
    entity,
    environments,
    historical_locked_package_versions,
    load_gap_records,
    main,
    render_yaml,
    replay,
    write_yaml,
)

__all__ = [
    "DEFAULT_OUTPUT_DIR",
    "MANIFEST_VERSION",
    "PHASE_DESIGNS_OVER_MP_PLUS_PCT",
    "PHASE_MP_PLUS_OVER_PUBLISHED_PCT",
    "REPO_ROOT",
    "SCHEMA_VERSION",
    "_check_on_disk",
    "_det_md_git_commit",
    "_repin_predecessor",
    "activity",
    "build_all",
    "build_campaign_index",
    "build_round0",
    "build_round1",
    "build_round2",
    "canonical_manifest_sha256",
    "common_agents",
    "describe_file",
    "describe_git_blob",
    "entity",
    "environments",
    "historical_locked_package_versions",
    "load_gap_records",
    "main",
    "render_yaml",
    "replay",
    "write_yaml",
]


if __name__ == "__main__":
    raise SystemExit(main())
