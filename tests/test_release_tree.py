"""Tests skip only for paths a declared clean tree left out and that are absent (#1607, #1620)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests import release_tree

CLEAN = {"git_history": "none", "tree_sha256": "a" * 64}


def _manifest(repo: Path, left_out: list[dict[str, str]], **extra: object) -> None:
    (repo / release_tree.MANIFEST).write_text(json.dumps({**CLEAN, **extra, "left_out": left_out}))


def test_no_manifest_means_nothing_is_left_out(tmp_path: Path) -> None:
    assert release_tree.left_out(tmp_path) == {}
    assert release_tree.skip_reason((".github/workflows/main.yaml",), tmp_path) is None


def test_left_out_paths_carry_their_decision(tmp_path: Path) -> None:
    _manifest(tmp_path, [
        {"path": ".github/workflows/main.yaml", "rule": ".github/", "reason": "publication", "decision": "#1607"},
        {"path": "tests/test_x.py", "rule": "tests/test_x.py", "reason": "dependent"},
    ])
    assert release_tree.left_out(tmp_path) == {
        ".github/workflows/main.yaml": "#1607",
        "tests/test_x.py": "dependent",
    }
    reason = release_tree.skip_reason((".github/workflows/main.yaml",), tmp_path)
    assert reason is not None and "#1607" in reason


def test_a_file_added_back_runs_again(tmp_path: Path) -> None:
    """A public repository that adds its own workflow later must test it."""
    _manifest(tmp_path, [{"path": ".github/workflows/main.yaml", "reason": "publication", "decision": "#1607"}])
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    (tmp_path / ".github" / "workflows" / "main.yaml").write_text("on: push\n")
    assert release_tree.skip_reason((".github/workflows/main.yaml",), tmp_path) is None


@pytest.mark.parametrize("extra", [{"git_history": "full"}, {"tree_sha256": "short"}, {"tree_sha256": None}])
def test_a_manifest_that_does_not_declare_a_clean_tree_is_ignored(tmp_path: Path, extra: dict) -> None:
    _manifest(tmp_path, [{"path": ".github/workflows/main.yaml", "reason": "publication"}], **extra)
    assert release_tree.left_out(tmp_path) == {}


def test_a_non_object_manifest_is_refused(tmp_path: Path) -> None:
    (tmp_path / release_tree.MANIFEST).write_text("[]")
    with pytest.raises(ValueError, match="not a JSON object"):
        release_tree.left_out(tmp_path)


STRIPPED = {
    "art_other_identities": {
        "stripped_members": {"path": "manifest.json", "removed": 3},
        "stripped_entries": [{"path": "views.json", "removed": 1}, {"path": "policy.json", "removed": 1}],
    }
}


def test_stripped_counts_come_from_a_declared_clean_tree(tmp_path: Path) -> None:
    """#1759: a test that counts entries subtracts what the public tree's builder removed."""
    assert release_tree.declared_manifest(tmp_path) is None
    assert release_tree.stripped_count("manifest.json", tmp_path) == 0
    _manifest(tmp_path, [], **STRIPPED)
    assert release_tree.declared_manifest(tmp_path) is not None
    assert release_tree.stripped_count("manifest.json", tmp_path) == 3
    assert release_tree.stripped_count("views.json", tmp_path) == 1
    assert release_tree.stripped_count("policy.json", tmp_path) == 1
    assert release_tree.stripped_count("other.json", tmp_path) == 0


@pytest.mark.parametrize("extra", [{"git_history": "full"}, {"tree_sha256": "short"}])
def test_a_stray_manifest_gives_no_stripped_count(tmp_path: Path, extra: dict) -> None:
    _manifest(tmp_path, [], **STRIPPED, **extra)
    assert release_tree.declared_manifest(tmp_path) is None
    assert release_tree.stripped_count("manifest.json", tmp_path) == 0


def test_this_repository_skips_nothing() -> None:
    """Here every marked test runs: there is no declared clean-tree manifest."""
    if release_tree.left_out():
        pytest.skip("this checkout is a public clean tree")
    assert release_tree.skip_reason((".github/workflows/main.yaml", ".claude/settings.json")) is None
