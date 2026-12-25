"""The replay harness must fail a command that never writes its expected paths (#403).

Demonstrated live by PR #402's review: `act:r2_clustering_nd`'s recorded command
wrote `unknown_experiment_*` names, left the recorded `v10_*` artifact untouched,
and the harness hashed the untouched file → VERIFIED/BYTEWISE, vacuously. The
post-run restore then deleted the stray files, destroying the evidence. Two
replay commands (both clustering activities) were corrected by manual scratch-dir
canaries; this guard makes the harness itself catch the class.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_provenance_replay as harness  # noqa: E402


@pytest.fixture
def fake_repo(tmp_path, monkeypatch):
    """A scratch repo root the harness operates on, with backups isolated."""
    (tmp_path / "outputs" / "d").mkdir(parents=True)
    monkeypatch.setattr(harness, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(harness, "BACKUP_ROOT", tmp_path / "_backups")
    return tmp_path


def _step(command):
    return SimpleNamespace(
        activity_id="act:test",
        label="test",
        command=command,
        comparison_method="BYTEWISE",
    )


def _entities(repo, content=b"recorded bytes\n"):
    path = repo / "outputs/d/expected.txt"
    path.write_bytes(content)
    return {
        "ent:x": {
            "path": "outputs/d/expected.txt",
            "sha256": harness.sha256_file(path),
        }
    }


def test_untouched_expected_output_fails_the_step(fake_repo):
    """The #403 case: command exits 0, writes a DIFFERENT file, never touches
    the expected path — the old harness hashed the untouched recorded file and
    stamped VERIFIED. Must now FAIL, naming the vacuous pass."""
    entities = _entities(fake_repo)
    result = harness.run_step(
        _step("echo hi > outputs/d/other.txt"),
        entities,
        {"expected_outputs": ["ent:x"]},
        timeout=30,
        dry_run=False,
    )
    assert result.status == "FAILED", result
    assert any("did not write" in o.detail for o in result.outputs), result.outputs


def test_genuinely_rewritten_output_still_verifies(fake_repo):
    """A command that rewrites the expected path with the recorded bytes must
    keep passing — the guard must not break every honest replay."""
    entities = _entities(fake_repo, b"recorded bytes\n")
    result = harness.run_step(
        _step("printf 'recorded bytes\\n' > outputs/d/expected.txt"),
        entities,
        {"expected_outputs": ["ent:x"]},
        timeout=30,
        dry_run=False,
    )
    assert result.status == "VERIFIED", result


def test_rewritten_with_wrong_bytes_still_mismatches(fake_repo):
    entities = _entities(fake_repo, b"recorded bytes\n")
    result = harness.run_step(
        _step("printf 'different bytes\\n' > outputs/d/expected.txt"),
        entities,
        {"expected_outputs": ["ent:x"]},
        timeout=30,
        dry_run=False,
    )
    assert result.status == "FAILED", result
    assert any(o.status == "MISMATCH" for o in result.outputs), result.outputs


def test_created_from_absent_verifies(fake_repo):
    """Expected output absent pre-run (fresh regeneration) and produced by the
    command with the recorded bytes: the guard must treat creation as writing."""
    entities = _entities(fake_repo, b"recorded bytes\n")
    (fake_repo / "outputs/d/expected.txt").unlink()
    result = harness.run_step(
        _step("printf 'recorded bytes\\n' > outputs/d/expected.txt"),
        entities,
        {"expected_outputs": ["ent:x"]},
        timeout=30,
        dry_run=False,
    )
    assert result.status == "VERIFIED", result
