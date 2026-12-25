"""Whether this checkout holds the development history the provenance builder reads (#1601).

The round manifests describe each round's environment from a historical ``uv.lock`` blob,
read with ``git show <commit>:uv.lock``. A public clean tree is built without history by
design (``RELEASE_MANIFEST.json`` says ``"git_history": "none"``), so those reads degrade
and the manifests differ from the pinned digests.

Tests that need those blobs use :data:`requires_development_history`. They skip only in a
clean tree whose manifest declares no history AND in which the blobs cannot be read.
Anywhere else, including a shallow clone of the development repository, they run and fail
loudly, so a lost or rewritten history cannot hide behind the skip. Tests marked
:data:`only_without_development_history` check the other side: that, in exactly that
state, the builder degrades honestly instead of inventing what it cannot read.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "RELEASE_MANIFEST.json"
LOCK = "uv.lock"

#: The commits whose ``uv.lock`` the builder reads (runtime.environments, round1, round2).
#: ``tests/test_development_history.py`` checks this list against the builder's source.
HISTORICAL_COMMITS = (
    "d416118f6a57dbca53b29d8e68bf1f86b9267cad",  # 2026-02-20, round-1 environment
    "ee8dffa80c4e52bb631c935b7d9bebc75bce2642",  # 2026-04-30, round-2 environment
)


def unreadable_blobs(repo: Path, commits: tuple[str, ...] = HISTORICAL_COMMITS) -> list[str]:
    """The commits whose ``uv.lock`` ``git`` cannot read in ``repo``, the way the builder reads it.

    Raises ``RuntimeError`` when ``git`` itself cannot run, which is a broken environment,
    not a history-free tree.
    """
    unreadable = []
    for commit in commits:
        try:
            done = subprocess.run(
                ["git", "-C", str(repo), "cat-file", "-e", f"{commit}:{LOCK}"],
                capture_output=True, check=False,
            )
        except FileNotFoundError as error:
            raise RuntimeError("git is not available on PATH; cannot tell whether history is present") from error
        if done.returncode != 0:
            unreadable.append(commit)
    return unreadable


def declares_no_history(repo: Path) -> bool:
    """True only for a public clean tree whose release manifest says it carries no history."""
    manifest = repo / MANIFEST
    if not manifest.is_file():
        return False
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{MANIFEST} is not a JSON object")
    return data.get("git_history") == "none"


def _is_git_repository(repo: Path) -> bool:
    done = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
        capture_output=True, text=True, check=False,
    )
    return done.returncode == 0 and done.stdout.strip() == "true"


def history_skip_reason(repo: Path = REPO_ROOT, commits: tuple[str, ...] = HISTORICAL_COMMITS) -> str | None:
    """A skip reason in a history-free clean tree that cannot read the blobs; otherwise None."""
    if not declares_no_history(repo):
        return None
    unreadable = unreadable_blobs(repo, commits)
    if not unreadable:
        return None
    where = "a Git repository" if _is_git_repository(repo) else "not a Git repository (a source archive)"
    return (
        f"public clean tree without development history ({MANIFEST}; {where}): "
        f"{LOCK} of historical commit(s) {', '.join(c[:8] for c in unreadable)} cannot be read (#1601)"
    )


_REASON = history_skip_reason()
requires_development_history = pytest.mark.skipif(_REASON is not None, reason=_REASON or "")
only_without_development_history = pytest.mark.skipif(
    _REASON is None, reason="runs only in a history-free public clean tree (#1601)"
)
