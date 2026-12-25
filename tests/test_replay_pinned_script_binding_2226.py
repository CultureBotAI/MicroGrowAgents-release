"""A replay command that runs a script from a pinned commit is bound by that file's bytes (#2226).

``act:r2_design_coverage_delivered`` runs
``git show <full hash>:scripts/regenerate_v10_scatterplot_matrix.py | uv run python -``.
The code binding read ``<hash>:scripts/...py`` as a file in the checkout, found none, and
recorded no digest, so the stamp could never read VERIFIED. These tests use a real git
repository: the pinned file is read with ``git cat-file`` at the named commit, so the
digest does not depend on the working tree, and a spelling that git could resolve
differently later (an abbreviated hash, a branch or tag name, a path relative to the
working directory) is refused.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from microgrowagents.provenance import replay_code
from microgrowagents.provenance.replay_code import (
    CODE_HASH_SCHEME,
    command_code_sha256,
    verify_code_binding,
)

ENTITIES = {"ent:output": "outputs/result.txt"}


def git_environment(ceiling: Path) -> dict[str, str]:
    """This environment without ``GIT_*`` variables, and git kept below ``ceiling`` (#2228).

    A hook exports ``GIT_DIR`` and its kin; passed on, they would send these fixture
    commands to the hook's repository (#1872).
    """
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(ceiling)
    return env


def git(repo: Path, *args: str) -> str:
    """Run git in ``repo`` with a fixed identity and no user hooks, signing or GIT_* leaks."""
    return subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
         "-c", "core.hooksPath=/dev/null", *args],
        cwd=repo, env=git_environment(repo.parent), check=True, capture_output=True, text=True,
    ).stdout.strip()


def commit_file(repo: Path, relative: str, content: bytes, message: str) -> str:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    git(repo, "add", relative)
    git(repo, "commit", "-qm", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    return root


def pinned(revision: str, path: str = "scripts/plot.py") -> str:
    return f"bash -o pipefail -c 'git show {revision}:{path} | uv run python - --quiet'"


def recorded(digest: str | None) -> dict:
    return {"code_sha256": digest, "code_hash_scheme": CODE_HASH_SCHEME}


def test_a_pinned_script_is_bound_and_verifies(repo):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    digest = command_code_sha256(pinned(revision), repo)
    assert digest is not None
    binding = verify_code_binding(pinned(revision), repo, recorded(digest), ENTITIES)
    assert binding.status == "MATCH", binding


def test_the_digest_is_the_same_in_another_clone(repo, tmp_path):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(repo), str(clone)], check=True,
                   env=git_environment(tmp_path))
    digest = command_code_sha256(pinned(revision), repo)
    assert digest is not None
    assert command_code_sha256(pinned(revision), clone) == digest


def test_editing_the_working_tree_copy_leaves_the_pinned_digest_unchanged(repo):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    before = command_code_sha256(pinned(revision), repo)
    assert before is not None
    (repo / "scripts/plot.py").write_bytes(b"print('edited')\n")
    assert command_code_sha256(pinned(revision), repo) == before


def test_pinning_another_commit_changes_the_digest(repo):
    first = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    second = commit_file(repo, "scripts/plot.py", b"print('second')\n", "second")
    assert command_code_sha256(pinned(first), repo) != command_code_sha256(pinned(second), repo)


def test_a_pinned_script_and_a_checkout_script_are_both_bound(repo):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    (repo / "scripts/check.py").write_bytes(b"print('check')\n")
    command = pinned(revision) + " && uv run python scripts/check.py"
    digest = command_code_sha256(command, repo)
    assert digest is not None
    (repo / "scripts/check.py").write_bytes(b"print('changed')\n")
    binding = verify_code_binding(command, repo, recorded(digest), ENTITIES)
    assert binding.status == "STALE", binding


def test_a_checkout_without_the_commit_reads_unverifiable(repo, tmp_path):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    digest = command_code_sha256(pinned(revision), repo)
    assert digest is not None
    plain = tmp_path / "plain"
    shutil.copytree(repo, plain, ignore=shutil.ignore_patterns(".git"))
    assert command_code_sha256(pinned(revision), plain) is None
    binding = verify_code_binding(pinned(revision), plain, recorded(digest), ENTITIES)
    assert binding.status == "UNVERIFIABLE", binding


def test_a_copy_without_git_inside_a_checkout_does_not_read_the_enclosing_repository(repo):
    """Git must not search above the replayed root (#2229)."""
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    nested = repo / ".temp" / "plain"
    shutil.copytree(repo, nested, ignore=shutil.ignore_patterns(".git", ".temp"))
    assert command_code_sha256(pinned(revision), nested) is None


def test_a_stray_git_dir_is_ignored(repo, tmp_path, monkeypatch):
    """A hook's GIT_DIR must not point the binding at another repository (#2229)."""
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    plain = tmp_path / "plain"
    shutil.copytree(repo, plain, ignore=shutil.ignore_patterns(".git"))
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    assert command_code_sha256(pinned(revision), plain) is None


def test_a_replace_ref_does_not_change_the_bound_bytes(repo):
    """The commit's own bytes are bound, whatever refs/replace/ says (#2229)."""
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    before = command_code_sha256(pinned(revision), repo)
    assert before is not None
    original = git(repo, "rev-parse", f"{revision}:scripts/plot.py")
    (repo / "other.py").write_bytes(b"print('swapped')\n")
    swapped = git(repo, "hash-object", "-w", "other.py")
    git(repo, "replace", original, swapped)
    assert command_code_sha256(pinned(revision), repo) == before


def test_a_full_hash_that_names_no_commit_is_refused(repo):
    commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    assert command_code_sha256(pinned("0" * 40), repo) is None


def test_a_path_absent_at_the_commit_is_refused(repo):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    assert command_code_sha256(pinned(revision, "scripts/absent.py"), repo) is None


def test_a_tag_object_hash_is_refused(repo):
    """The pin must name a commit; an annotated tag's own hash resolves to another object."""
    commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    git(repo, "tag", "-a", "v1", "-m", "v1")
    tag_object = git(repo, "rev-parse", "v1")
    assert command_code_sha256(pinned(tag_object), repo) is None


@pytest.mark.parametrize("spelling", [
    "abbreviated", "HEAD", "branch", "dot-relative", "parent", "absolute", "empty-path",
    "single-dot", "double-slash",
])
def test_spellings_that_git_could_resolve_differently_are_refused(repo, spelling):
    revision = commit_file(repo, "scripts/plot.py", b"print('first')\n", "first")
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    token = {
        "abbreviated": f"{revision[:12]}:scripts/plot.py",
        "HEAD": "HEAD:scripts/plot.py",
        "branch": f"{branch}:scripts/plot.py",
        "dot-relative": f"{revision}:./scripts/plot.py",
        "parent": f"{revision}:scripts/../scripts/plot.py",
        "absolute": f"{revision}:/scripts/plot.py",
        "empty-path": f"{revision}:",
        "single-dot": f"{revision}:.",
        "double-slash": f"{revision}:scripts//plot.py",
    }[spelling]
    command = f"bash -o pipefail -c 'git show {token} | uv run python -'"
    assert command_code_sha256(command, repo) is None


def test_the_recorded_coverage_command_parses_to_one_pinned_script(tmp_path):
    """The spelling recorded for act:r2_design_coverage_delivered, read without git."""
    command = ("bash -o pipefail -c 'git show e4fc73ce0651bd583d92080064210fc744e857d4:"
               "scripts/regenerate_v10_scatterplot_matrix.py | uv run python - "
               "--coordinates delivered --quiet'")
    assert replay_code._script_paths(command, tmp_path) == [replay_code.PinnedScript(
        "e4fc73ce0651bd583d92080064210fc744e857d4",
        "scripts/regenerate_v10_scatterplot_matrix.py")]
