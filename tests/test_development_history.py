"""The history skip applies only to a declared history-free clean tree (#1601).

The skip has a counterpart: in exactly the state where the history tests skip, the
builder must degrade honestly (NOT_RETAINED, no checksum, no package versions, the attempt
named in the missing-artifact list) rather than invent what it cannot read.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

from tests import development_history as history
from tests.development_history import only_without_development_history

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]


def _repo(tmp_path: Path, manifest: object | None) -> tuple[Path, str]:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    (tmp_path / "uv.lock").write_text("version = 1\n")
    if manifest is not None:
        (tmp_path / history.MANIFEST).write_text(json.dumps(manifest))
    subprocess.run([*GIT, "-C", str(tmp_path), "add", "--all"], check=True)
    subprocess.run([*GIT, "-C", str(tmp_path), "commit", "-q", "-m", "one"], check=True)
    head = subprocess.run(
        ["git", "-C", str(tmp_path), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return tmp_path, head


def test_a_clean_tree_without_the_commits_skips(tmp_path: Path) -> None:
    repo, _ = _repo(tmp_path, {"git_history": "none"})
    reason = history.history_skip_reason(repo)
    assert reason is not None and "d416118f" in reason and "#1601" in reason
    assert "a Git repository" in reason


def test_a_clean_tree_that_can_read_the_blobs_does_not_skip(tmp_path: Path) -> None:
    """Both halves of the rule: a declared clean tree that has the history runs the tests."""
    repo, head = _repo(tmp_path, {"git_history": "none"})
    assert history.history_skip_reason(repo, commits=(head,)) is None
    assert history.history_skip_reason(repo, commits=(head, "0" * 40)) is not None


@pytest.mark.parametrize("manifest", [None, {"git_history": "full"}, {}])
def test_any_other_checkout_without_the_commits_does_not_skip(tmp_path: Path, manifest: dict | None) -> None:
    """A shallow or damaged development clone must fail, not skip."""
    repo, _ = _repo(tmp_path, manifest)
    assert history.unreadable_blobs(repo) == list(history.HISTORICAL_COMMITS)
    assert history.history_skip_reason(repo) is None


def test_a_source_archive_says_it_is_not_a_repository(tmp_path: Path) -> None:
    archive = tmp_path / "archive"
    archive.mkdir()
    (archive / history.MANIFEST).write_text(json.dumps({"git_history": "none"}))
    ceiling = subprocess.run(
        ["git", "-C", str(archive), "rev-parse", "--is-inside-work-tree"], capture_output=True, check=False
    )
    if ceiling.returncode == 0:
        pytest.skip("the temporary directory lies inside a Git repository")
    reason = history.history_skip_reason(archive)
    assert reason is not None and "not a Git repository" in reason


def test_git_missing_is_an_error_not_a_skip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, _ = _repo(tmp_path, {"git_history": "none"})
    monkeypatch.setenv("PATH", str(tmp_path / "no-binaries-here"))
    with pytest.raises(RuntimeError, match="git is not available"):
        history.history_skip_reason(repo)


def test_a_non_object_manifest_is_refused(tmp_path: Path) -> None:
    (tmp_path / history.MANIFEST).write_text("[]")
    with pytest.raises(ValueError, match="not a JSON object"):
        history.declares_no_history(tmp_path)


def test_the_commit_list_matches_the_builder() -> None:
    """Every historical commit the builder reads is listed, and nothing else."""
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted((history.REPO_ROOT / "src/microgrowagents/provenance/builder").glob("*.py"))
    )
    read = set(re.findall(
        r'(?:describe_git_blob|historical_locked_package_versions)\(\s*"([0-9a-f]{40})"', source
    ))
    assert read == set(history.HISTORICAL_COMMITS)


def test_this_development_checkout_has_the_commits() -> None:
    """The guard against a silent skip here: the development repository holds both blobs."""
    if history.declares_no_history(history.REPO_ROOT):
        pytest.skip("this checkout is a public clean tree")
    assert history.unreadable_blobs(history.REPO_ROOT) == []


@only_without_development_history
def test_without_history_the_builder_degrades_honestly() -> None:
    """In a history-free tree the lock-file reads say NOT_RETAINED and invent nothing."""
    sys.path.insert(0, str(history.REPO_ROOT / "scripts"))
    import build_provenance_manifest as builder

    for commit in history.HISTORICAL_COMMITS:
        assert builder.describe_git_blob(commit, "uv.lock") == {"availability": "NOT_RETAINED"}
        assert builder.historical_locked_package_versions(commit) == []
    round1 = builder.build_round1(builder.build_round0())
    entity = {e["entity_id"]: e for e in round1["entities"]}["ent:uv_lock_2026_02_20"]
    assert entity["availability"] == "NOT_RETAINED"
    assert not entity.get("sha256")
    environment = {e["environment_id"]: e for e in round1["environments"]}["env:mga_round1_2026_02"]
    assert environment["lockfile_ref"] == "ent:uv_lock_2026_02_20"
    assert environment["package_versions"] == []
