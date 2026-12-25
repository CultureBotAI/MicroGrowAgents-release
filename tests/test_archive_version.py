"""A Git archive of a tagged commit carries the version a checkout would report (#1617).

The package version comes from Git tags (uv-dynamic-versioning, through dunamai). A GitHub
or Zenodo source archive has no ``.git``, so without help an install reports ``0.0.0``.
``.git_archival.json`` is marked ``export-subst``; ``git archive`` fills in the commit and
``git describe`` output, and dunamai reads that file before falling back.

These tests check Git's side only: dunamai is a build-time dependency and is not
importable here, so the version step itself is checked by the release checklist (install
from the downloaded archive and read the version).

The template is written out below, not read from the repository: inside an archive the
repository's own file has already been filled in, and these tests must pass there too.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
ARCHIVAL = ".git_archival.json"
TEMPLATE = {
    "hash-full": "$Format:%H$",
    "hash-short": "$Format:%h$",
    "timestamp": "$Format:%cI$",
    "describe": "$Format:%(describe:tags=true,match=v[0-9]*)$",
}


def _isolated_env(home: Path) -> dict[str, str]:
    """Git without the developer's global or system configuration or GIT_* overrides."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", HOME=str(home))
    return env


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgSign=false", "-c", "tag.gpgSign=false", "-C", str(repo), *args],
        capture_output=True, text=True, check=True, env=_isolated_env(repo.parent),
    ).stdout.strip()


def _repository(tmp_path: Path, tags: tuple[str, ...]) -> tuple[Path, str]:
    """A fresh repository holding only the template and its attribute, with ``tags``."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ARCHIVAL).write_text(json.dumps(TEMPLATE, indent=2) + "\n", encoding="utf-8")
    (repo / ".gitattributes").write_text(f"{ARCHIVAL} export-subst\n", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "release")
    for tag in tags:
        _git(repo, "tag", "-a", tag, "-m", tag)
    return repo, _git(repo, "rev-parse", "HEAD")


def _archived(repo: Path, ref: str) -> dict[str, str]:
    data = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar", ref, ARCHIVAL],
        capture_output=True, check=True, env=_isolated_env(repo.parent),
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        member = archive.extractfile(ARCHIVAL)
        assert member is not None
        return json.loads(member.read().decode("utf-8"))


def test_the_tracked_file_is_the_template_or_a_filled_in_copy() -> None:
    """In a checkout it holds the placeholders; in an archive Git has filled them in."""
    data = json.loads((REPO_ROOT / ARCHIVAL).read_text(encoding="utf-8"))
    assert set(data) == set(TEMPLATE)
    if "$Format:" in json.dumps(data):
        assert data == TEMPLATE
    else:
        assert re.fullmatch(r"[0-9a-f]{40}", data["hash-full"])


def test_the_file_is_marked_for_substitution() -> None:
    if not (REPO_ROOT / ".git").exists():
        pytest.skip("not a Git checkout")
    done = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "check-attr", "export-subst", ARCHIVAL],
        capture_output=True, text=True, check=True,
    )
    assert done.stdout.strip() == f"{ARCHIVAL}: export-subst: set"


def test_an_archive_of_a_tagged_commit_names_the_tag(tmp_path: Path) -> None:
    """The release case: a fresh repository, one commit, tagged v1.0.0, then archived."""
    repo, head = _repository(tmp_path, ("v1.0.0",))
    archived = _archived(repo, "v1.0.0")
    assert archived["hash-full"] == head
    assert archived["describe"] == "v1.0.0"
    assert "$Format:" not in json.dumps(archived)


def test_an_untagged_archive_carries_no_tag(tmp_path: Path) -> None:
    """Without a tag there is nothing to report, and the install reports 0.0.0."""
    repo, _ = _repository(tmp_path, ())
    assert _archived(repo, "HEAD")["describe"] == ""


def test_the_archive_of_a_tag_does_not_change_when_the_branch_moves(tmp_path: Path) -> None:
    """No branch name is recorded, so the tag's archive stays byte-identical (#1624 review)."""
    repo, _ = _repository(tmp_path, ("v1.0.0",))
    before = _archived(repo, "v1.0.0")
    (repo / "later.txt").write_text("later\n", encoding="utf-8")
    _git(repo, "add", "later.txt")
    _git(repo, "commit", "-q", "-m", "later")
    assert _archived(repo, "v1.0.0") == before
