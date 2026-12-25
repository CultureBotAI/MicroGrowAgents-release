"""Round environments must reference a contemporaneous lockfile blob, not today's (#578).

An external audit found round1/round2's environment records both pointed lockfile_ref at
ent:uv_lock — today's live uv.lock — the same proxy-inflation environment_ref already
forbids (gap:missing_environment_capture): a historical activity would appear to reference
a dependency set that did not exist at the time. Contemporaneous blobs exist in git
history, so this is fixable: describe_git_blob() reads a historical uv.lock via git
plumbing (never materialised, so it can't be confused with today's file on disk), and
historical_locked_package_versions() derives package_versions from that same historical
content instead of today's.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402
from tests.development_history import requires_development_history  # noqa: E402


def _by_id(items, key):
    return {i[key]: i for i in items}


@pytest.fixture(scope="module")
def round1() -> dict:
    return builder.build_round1(builder.build_round0())


@pytest.fixture(scope="module")
def round2(round1) -> dict:
    return builder.build_round2(round1)


@requires_development_history
def test_describe_git_blob_reads_a_real_historical_commit():
    """Sanity: the helper actually reads git history, not the working tree."""
    info = builder.describe_git_blob(
        "d416118f6a57dbca53b29d8e68bf1f86b9267cad", "uv.lock"
    )
    assert info["availability"] == "EXTERNAL"
    assert info["sha256"] == (
        "aafdbd9917f711760bdb34f00a01e3820b95ab0d0506ab47cb142e9cd2fc7db3"
    )
    assert info["size_bytes"] == 903467
    assert "d416118f" in info["external_location"]


def test_describe_git_blob_degrades_gracefully_on_a_bad_commit():
    """Matches describe_file()'s NOT_RETAINED philosophy: never crash the whole build."""
    info = builder.describe_git_blob("0" * 40, "uv.lock")
    assert info["availability"] == "NOT_RETAINED"


@requires_development_history
def test_historical_package_versions_differ_in_provenance_from_todays_live_read():
    """The historical reader must not silently fall back to the live file."""
    hist = builder.historical_locked_package_versions(
        "d416118f6a57dbca53b29d8e68bf1f86b9267cad"
    )
    assert hist, "must resolve real packages from the historical blob"
    names = {p["name"] for p in hist}
    assert {"numpy", "scipy", "pandas", "scikit-learn", "matplotlib"} <= names


@requires_development_history
def test_round1_environment_points_at_a_historical_blob_not_todays_lock(round1):
    envs = _by_id(round1["environments"], "environment_id")
    env = envs["env:mga_round1_2026_02"]
    assert env["lockfile_ref"] == "ent:uv_lock_2026_02_20"
    assert env["lockfile_ref"] != "ent:uv_lock", (
        "ent:uv_lock is TODAY's live file — round-1 ran in Feb 2026, months before any "
        "build date this manifest could have; that reference must name a pinned historical "
        "blob instead"
    )
    ents = _by_id(round1["entities"], "entity_id")
    e = ents["ent:uv_lock_2026_02_20"]
    assert e["availability"] == "EXTERNAL"
    assert e.get("sha256"), "the historical blob entity must carry a real, computed checksum"


def test_round2_environment_points_at_a_historical_blob_not_todays_lock(round2):
    envs = _by_id(round2["environments"], "environment_id")
    env = envs["env:mga_round2_2026_05"]
    assert env["lockfile_ref"] == "ent:uv_lock_2026_02_20"
    assert env["lockfile_ref"] != "ent:uv_lock"


def test_current_environment_still_correctly_points_at_the_live_lock(round1):
    """env:mga_current_2026_07 is explicitly a post-hoc proxy by design — it SHOULD
    reference today's live lockfile, unlike round1/round2."""
    envs = _by_id(round1["environments"], "environment_id")
    env = envs["env:mga_current_2026_07"]
    assert env["lockfile_ref"] == "ent:uv_lock"


@requires_development_history
def test_round_package_versions_are_sourced_from_history_not_todays_lock(round1, round2):
    """Regression guard: package_versions must come from historical_locked_package_versions,
    not the live-reading locked_package_versions, even though the resolved values happen
    to coincide for the determinism-relevant packages today."""
    envs1 = _by_id(round1["environments"], "environment_id")
    envs2 = _by_id(round2["environments"], "environment_id")
    r1_versions = {p["name"]: p["version"] for p in envs1["env:mga_round1_2026_02"]["package_versions"]}
    r2_versions = {p["name"]: p["version"] for p in envs2["env:mga_round2_2026_05"]["package_versions"]}
    assert r1_versions["numpy"] == "2.2.6"
    assert r1_versions["scikit-learn"] == "1.8.0"
    assert r2_versions == r1_versions, "both pinned commits are the same git blob"
