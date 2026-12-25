"""Tests for the round-2 primary-data checksum manifest — `gap:r2_primary_data_no_recovery_path`.

Round-2 primary data is ~3 MB and irreplaceable: it is what the wet lab delivered, and
no code can regenerate it. Until now nothing recorded its bytes, so silent corruption or
a partial re-copy would be invisible, and nothing recorded where a reader could obtain
it.

Checking that on 2026-07-29 turned up a distinction the gap did not make, and it is the
substance of these tests:

- The **Biolog raw reads** and the **48-well validation** ARE recoverable. They live in a
  public repository under CC-BY-4.0 with a CITATION.cff, and the 48-well copy is already
  pinned locally by a `.source_commit`.
- The **arsenazo plate** — `master_wide_with_nd_predictions.csv`, the entire primary data
  of the neodymium arm — is NOT in that repository. It exists only as a direct delivery.

So "round-2 primary data has no recovery path" was half wrong and half worse than
stated: the half with no recovery path is the Nd arm, which is also the arm whose claims
were retracted. A manifest that recorded only checksums would have hidden that
asymmetry, which is why each entry carries its recovery status and every path must be
classified rather than defaulted.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "round2_primary_data_manifest.json"
SCRIPT = REPO_ROOT / "scripts" / "hash_input_data.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import hash_input_data as hid  # noqa: E402


# --------------------------------------------------------------------------
# The dataset is declared, and declared separately from the curated inputs
# --------------------------------------------------------------------------


def test_round2_dataset_is_declared():
    assert "round2-primary" in hid.DATASETS


def test_round2_is_separate_from_the_curated_inputs():
    """Different provenance class: one we curated, one we were given.

    Merging them would put a delivered artifact and a human-curated one behind a single
    combined fingerprint, so a change in either would read as a change in "the inputs".
    """
    curated = hid.DATASETS["curated"]
    r2 = hid.DATASETS["round2-primary"]
    assert curated.manifest != r2.manifest
    assert set(curated.patterns).isdisjoint(set(r2.patterns))


def test_manifest_lives_outside_the_gitignored_data_directory():
    """data/ is excluded wholesale, and git cannot re-include a file beneath it."""
    assert "data/" not in hid.DATASETS["round2-primary"].manifest.as_posix()


# --------------------------------------------------------------------------
# Recovery status — the part a bare checksum would have hidden
# --------------------------------------------------------------------------


def test_every_path_group_declares_a_recovery_status():
    """An unclassified group would silently inherit whatever the reader assumes."""
    for group in hid.DATASETS["round2-primary"].recovery:
        assert group["status"] in {"PUBLIC_REPOSITORY", "DELIVERY_ONLY"}, group
        assert group["detail"].strip(), group


def test_biolog_and_48well_are_marked_recoverable():
    rec = {g["name"]: g for g in hid.DATASETS["round2-primary"].recovery}
    assert rec["biolog_raw"]["status"] == "PUBLIC_REPOSITORY"
    assert rec["validation_48well"]["status"] == "PUBLIC_REPOSITORY"


def test_arsenazo_is_marked_delivery_only():
    """The Nd arm's primary data is not in the public repository. This is the finding."""
    rec = {g["name"]: g for g in hid.DATASETS["round2-primary"].recovery}
    assert rec["arsenazo"]["status"] == "DELIVERY_ONLY"


def test_recoverable_groups_cite_where_from():
    """A recovery claim with no locator is not a recovery path."""
    for group in hid.DATASETS["round2-primary"].recovery:
        if group["status"] == "PUBLIC_REPOSITORY":
            assert group.get("source_url"), group


# --------------------------------------------------------------------------
# The manifest itself
# --------------------------------------------------------------------------


@pytest.mark.skipif(
    not (REPO_ROOT / "data" / "experimental").exists(),
    reason="round-2 experimental data is local-only; nothing to hash on a fresh checkout",
)
def test_manifest_is_current_against_the_files_on_disk():
    """Regenerate with `just hash-round2-data` if this fails after an intentional change."""
    if not MANIFEST.exists():
        pytest.skip("run `just hash-round2-data`")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--dataset", "round2-primary", "--verify"],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(not MANIFEST.exists(), reason="run `just hash-round2-data`")
def test_manifest_records_a_combined_fingerprint():
    """One value a methods section can cite for the whole delivery."""
    doc = json.loads(MANIFEST.read_text())
    assert doc["combined_sha256"]
    assert doc["total_files"] > 0


@pytest.mark.skipif(not MANIFEST.exists(), reason="run `just hash-round2-data`")
def test_manifest_carries_the_recovery_block():
    """The checksums and the recovery status must travel together.

    Separating them is how someone ends up verifying bytes they cannot re-obtain and
    concluding the data is safe.
    """
    doc = json.loads(MANIFEST.read_text())
    assert doc["recovery"], "manifest must state where each group can be re-obtained"
    statuses = {g["status"] for g in doc["recovery"]}
    assert "DELIVERY_ONLY" in statuses, "the arsenazo asymmetry must survive into the file"


# --------------------------------------------------------------------------
# Issue #93: the manifest must contain only what was RECEIVED
# --------------------------------------------------------------------------

#: Marker files this repository writes into `data/`. Derived by reading the write sites,
#: not by guessing from filenames — see test_the_exclusion_list_matches_the_write_sites.
_REPO_WRITTEN_MARKERS = {".measurement_type"}


def _manifest_paths() -> list[str]:
    if not MANIFEST.exists():
        pytest.skip("round2_primary_data_manifest.json not built; run `just hash-input-data`")
    return list(json.loads(MANIFEST.read_text())["checksums"])


def test_no_manifest_entry_is_written_by_this_repo():
    """The manifest's whole claim is that it lists immutable delivery.

    It contained `.measurement_type`, which build_round2_replicate_statistics.py writes
    into the DATA directory so postprocess can find it later. That made `combined_sha256`
    — the value offered for a methods section to cite — move whenever our own adapter
    changed, for reasons unrelated to the data received.
    """
    offenders = [p for p in _manifest_paths() if Path(p).name in _REPO_WRITTEN_MARKERS]
    assert not offenders, (
        "manifest contains files this repository writes, so its combined_sha256 is not a "
        f"fingerprint of the delivery: {offenders}"
    )


def test_the_exclusion_list_matches_the_write_sites():
    """Keeps the deny-list honest against the code, so it cannot silently go stale.

    A hand-maintained list of "files we generate" rots the moment someone adds another
    marker. This scans scripts/ for writes of dot-prefixed markers into a directory and
    requires every one of them to be covered by ROUND2_PRIMARY_EXCLUDES.
    """
    import re

    written: set[str] = set()
    for source in (REPO_ROOT / "scripts").rglob("*.py"):
        for match in re.finditer(r'/\s*"(\.[A-Za-z0-9_.-]+)"\s*\)\s*\.write_text', source.read_text()):
            written.add(match.group(1))

    assert written, "found no marker write sites — the scan pattern has probably drifted"
    excluded_names = {Path(p).name for p in hid.ROUND2_PRIMARY_EXCLUDES}
    missing = written - excluded_names
    assert not missing, (
        f"these markers are written by scripts/ but not excluded from the primary-data "
        f"manifest: {sorted(missing)}. Add them to ROUND2_PRIMARY_EXCLUDES."
    )


def test_source_commit_is_deliberately_kept():
    """The exclusion bar is 'our code writes it', not 'it looks like metadata'.

    `.source_commit` pins the upstream revision the 48-well copy came from, and nothing in
    this repository writes it. It is part of what identifies the delivery, so excluding it
    would remove information rather than noise.
    """
    assert ".source_commit" not in {Path(p).name for p in hid.ROUND2_PRIMARY_EXCLUDES}
    paths = _manifest_paths()
    assert any(Path(p).name == ".source_commit" for p in paths), (
        "the 48-well upstream pin should still be hashed as part of the delivery"
    )


def test_excludes_are_threaded_into_the_dataset():
    assert hid.DATASETS["round2-primary"].excludes == hid.ROUND2_PRIMARY_EXCLUDES
    assert hid.DATASETS["curated"].excludes == [], (
        "the curated set names its files explicitly, so it needs no exclusions"
    )
