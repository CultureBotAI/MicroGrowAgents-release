"""A replay never writes the shared checksum log (#2225, #2231, #2233).

The round-1 analysis appends a block for its input directory to the central checksum log
on every run. The log is not one of the step's declared write targets, so each replay
left its block in ``data/checksums.txt``. Restoring the log afterwards would erase blocks
other processes append during the step (#2231). Restoring it also missed the file actually
written when the package is installed elsewhere, because the default destination follows
the installed package, not the checkout (#2233). So the runner names each step's
destination in ``MGA_CHECKSUM_MANIFEST``, a scratch file outside the checkout, and
``append_to_central_manifest`` honours it when no explicit path is given.

The end-to-end tests drive the real appender through a small script. The script refuses
to write unless its destination is the one the runner named, so a fault in the lookup cannot
append to a real checkout's log.
"""

import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from microgrowagents.utils import checksums

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_provenance_replay as harness  # noqa: E402

LOG = "data/checksums.txt"
HEADER = b"=" * 80 + b"\nTimestamp: earlier\n"
APPENDER = """\
import os
import sys
from pathlib import Path

from microgrowagents.utils import checksums

destination = checksums.central_manifest_path()
if str(destination) != os.environ.get(checksums.CHECKSUM_MANIFEST_ENV):
    sys.exit(9)
checksums.append_to_central_manifest(checksums.compute_directory_checksums(Path("inputs")))
"""


@pytest.fixture
def fake_repo(tmp_path, monkeypatch):
    """A scratch repository root with one recorded output, one input and a shared log."""
    (tmp_path / "outputs" / "d").mkdir(parents=True)
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "plate.tsv").write_text("well\tod\nA1\t0.1\n")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "append_block.py").write_text(APPENDER)
    (tmp_path / "data").mkdir()
    (tmp_path / LOG).write_bytes(HEADER)
    monkeypatch.setattr(harness, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(harness, "BACKUP_ROOT", tmp_path / "_backups")
    monkeypatch.delenv(checksums.CHECKSUM_MANIFEST_ENV, raising=False)
    return tmp_path


APPEND = f"{shlex.quote(sys.executable)} scripts/append_block.py"
REWRITE = "printf 'recorded bytes\\n' > outputs/d/expected.txt"


def _step(command: str) -> SimpleNamespace:
    return SimpleNamespace(activity_id="act:test", label="test", command=command,
                           comparison_method="BYTEWISE")


def _run(repo: Path, command: str, timeout: int = 60, dry_run: bool = False):
    path = repo / "outputs/d/expected.txt"
    path.write_bytes(b"recorded bytes\n")
    entities = {"ent:x": {"path": "outputs/d/expected.txt", "sha256": harness.sha256_file(path)}}
    return harness.run_step(_step(command), entities, {"expected_outputs": ["ent:x"]},
                            timeout=timeout, dry_run=dry_run)


def _scratch_logs(repo: Path) -> list[Path]:
    return sorted((repo / "_backups").rglob("checksums.txt"))


def _assert_block_went_to_scratch(repo: Path, before_ns: int) -> None:
    logs = _scratch_logs(repo)
    assert len(logs) == 1, logs
    assert "Data Directory: inputs" in logs[0].read_text()
    assert (repo / LOG).read_bytes() == HEADER
    assert (repo / LOG).stat().st_mtime_ns == before_ns


def test_a_verified_step_sends_its_block_to_a_scratch_log(fake_repo):
    before = (fake_repo / LOG).stat().st_mtime_ns
    result = _run(fake_repo, f"{APPEND} && {REWRITE}")
    assert result.status == "VERIFIED", result
    _assert_block_went_to_scratch(fake_repo, before)


def test_a_failing_step_sends_its_block_to_a_scratch_log(fake_repo):
    before = (fake_repo / LOG).stat().st_mtime_ns
    result = _run(fake_repo, f"{APPEND} && exit 3")
    assert result.status == "ERROR" and "command failed" in result.message, result
    _assert_block_went_to_scratch(fake_repo, before)


def test_a_timed_out_step_sends_its_block_to_a_scratch_log(fake_repo):
    before = (fake_repo / LOG).stat().st_mtime_ns
    result = _run(fake_repo, f"{APPEND} && sleep 30", timeout=10)
    assert result.status == "ERROR" and "timed out" in result.message, result
    _assert_block_went_to_scratch(fake_repo, before)


def test_the_runner_never_rewrites_the_shared_log(fake_repo):
    """A block another writer adds to the shared log during the step is kept (#2231)."""
    result = _run(fake_repo, f"printf 'another writer\\n' >> {LOG} && {REWRITE}")
    assert result.status == "VERIFIED", result
    assert (fake_repo / LOG).read_bytes() == HEADER + b"another writer\n"


def test_a_dry_run_writes_no_log(fake_repo):
    result = _run(fake_repo, APPEND, dry_run=True)
    assert result.status == "SKIPPED"
    assert _scratch_logs(fake_repo) == []
    assert (fake_repo / LOG).read_bytes() == HEADER


def test_an_explicit_path_wins_over_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv(checksums.CHECKSUM_MANIFEST_ENV, str(tmp_path / "named.txt"))
    assert checksums.central_manifest_path(tmp_path / "explicit.txt") == tmp_path / "explicit.txt"
    assert checksums.central_manifest_path() == tmp_path / "named.txt"


def test_an_empty_variable_keeps_the_default(monkeypatch):
    monkeypatch.setenv(checksums.CHECKSUM_MANIFEST_ENV, "")
    default = Path(checksums.__file__).parents[3] / "data" / "checksums.txt"
    assert checksums.central_manifest_path() == default


def test_the_appender_writes_where_the_variable_says(tmp_path, monkeypatch):
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "plate.tsv").write_text("well\tod\nA1\t0.1\n")
    destination = tmp_path / "scratch" / "checksums.txt"
    monkeypatch.setenv(checksums.CHECKSUM_MANIFEST_ENV, str(destination))
    checksums.append_to_central_manifest(
        checksums.compute_directory_checksums(tmp_path / "inputs"))
    assert "plate.tsv" in destination.read_text()
