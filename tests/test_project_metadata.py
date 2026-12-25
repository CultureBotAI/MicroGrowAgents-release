"""Canonical project and provenance identity tests (#601)."""

from importlib.metadata import PackageNotFoundError
from pathlib import Path
import re
import subprocess
import sys

import pytest
import yaml

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib

from microgrowagents.project_metadata import ProjectIdentity, resolve_project_identity
from scripts import build_provenance_manifest as bpm


REPO = Path(__file__).resolve().parents[1]
CANONICAL_REPOSITORY = "https://github.com/CultureBotAI/MicroGrowAgents"
OLD_REPOSITORY = "https://github.com/monarch-initiative/MicroGrowAgents"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _tagged_repo(
    tmp_path: Path,
    *,
    project_name: str = "microgrowagents",
    tag: str = "v1.2.0",
) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "metadata-test@example.invalid")
    _git(repo, "config", "user.name", "Metadata Test")
    (repo / "tracked.txt").write_text("one\n")
    (repo / "pyproject.toml").write_text(
        f'[project]\nname = "{project_name}"\nversion = "0.0.0"\n'
    )
    _git(repo, "add", "tracked.txt", "pyproject.toml")
    _git(repo, "commit", "-qm", "seed")
    _git(repo, "tag", tag)
    return repo


def test_pyproject_owns_canonical_urls() -> None:
    project = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]

    assert project["urls"]["Repository"] == CANONICAL_REPOSITORY
    assert project["urls"]["Documentation"] == "https://CultureBotAI.github.io/MicroGrowAgents"
    assert project["urls"]["Issues"] == f"{CANONICAL_REPOSITORY}/issues"


def test_uninstalled_git_tree_resolves_clean_and_dirty_identity(tmp_path: Path) -> None:
    repo = _tagged_repo(tmp_path)

    clean = resolve_project_identity(repo_root=repo, repository_url=CANONICAL_REPOSITORY)
    assert clean.version == "1.2.0"
    assert clean.git_commit == _git(repo, "rev-parse", "HEAD")
    assert clean.git_dirty is False

    (repo / "tracked.txt").write_text("two\n")
    dirty = resolve_project_identity(repo_root=repo, repository_url=CANONICAL_REPOSITORY)
    assert dirty.version == clean.version
    assert dirty.git_commit == clean.git_commit
    assert dirty.git_dirty is True


def test_git_version_matches_dynamic_versioning_pep440_shape(tmp_path: Path) -> None:
    repo = _tagged_repo(tmp_path)
    (repo / "tracked.txt").write_text("two\n")
    _git(repo, "add", "tracked.txt")
    _git(repo, "commit", "-qm", "second")
    short_commit = _git(repo, "rev-parse", "--short=7", "HEAD")

    identity = resolve_project_identity(repo_root=repo, repository_url=CANONICAL_REPOSITORY)

    assert identity.version == f"1.2.0.post1.dev0+{short_commit}"
    assert identity.git_dirty is False


@pytest.fixture
def no_git_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep non-Git installation fixtures independent of their parent checkout (#1050)."""
    parent_repo = _tagged_repo(tmp_path)
    root = parent_repo / "installed-without-git"
    root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(parent_repo))
    probe = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, check=False,
    )
    assert probe.returncode != 0, "fixture must represent an installation without Git"
    return root


def test_no_git_and_no_distribution_metadata_fails_closed(no_git_root: Path) -> None:
    def missing_distribution(_name: str) -> str:
        raise PackageNotFoundError

    with pytest.raises(RuntimeError, match="cannot determine"):
        resolve_project_identity(
            repo_root=no_git_root,
            repository_url=CANONICAL_REPOSITORY,
            version_provider=missing_distribution,
        )


def test_installed_tree_uses_distribution_metadata(no_git_root: Path) -> None:
    identity = resolve_project_identity(
        repo_root=no_git_root,
        repository_url=CANONICAL_REPOSITORY,
        version_provider=lambda _name: "1.2.3",
    )

    assert identity.version == "1.2.3"
    assert identity.git_commit is None
    assert identity.git_dirty is None
    assert identity.version_source == "installed-distribution-metadata"


def test_installed_tree_nested_in_unrelated_git_repo_uses_distribution_metadata(
    tmp_path: Path,
) -> None:
    """A host application's own tags must not be attributed to an installed MGA wheel (#624).

    Simulates `pip install microgrowagents` inside a HOST project that is itself a tagged
    Git repository (e.g. `.venv/lib/python3.13/site-packages/microgrowagents/` nested under
    the host's checkout). `git -C <nested path> describe` walks UP to the host's .git and
    would happily return the HOST's tag/commit if not guarded against.
    """
    host_repo = _tagged_repo(tmp_path, project_name="host-application", tag="v8.7.6")
    installed_root = host_repo / ".venv" / "lib" / "python3.13"
    installed_root.mkdir(parents=True)

    identity = resolve_project_identity(
        repo_root=installed_root,
        repository_url=CANONICAL_REPOSITORY,
        version_provider=lambda _name: "4.5.6",
    )

    assert identity.version == "4.5.6"
    assert identity.git_commit is None
    assert identity.git_dirty is None
    assert identity.version_source == "installed-distribution-metadata"


def test_generated_agent_uses_resolved_identity() -> None:
    identity = ProjectIdentity(
        version="1.2.0.post9.dev0+abc1234",
        repository_url=CANONICAL_REPOSITORY,
        git_commit="abc1234",
        git_dirty=True,
        version_source="git",
    )

    agent = next(item for item in bpm.common_agents(identity) if item["agent_id"] == "agent:mga")

    assert agent["repository_url"] == CANONICAL_REPOSITORY
    assert agent["version"] == identity.version
    assert agent["git_commit"] == identity.git_commit
    assert "git_dirty=true" in agent["description"]


def test_built_manifests_embed_the_current_project_identity(tmp_path: Path) -> None:
    subprocess.run(
        [sys.executable, "scripts/build_provenance_manifest.py", "--output-dir", str(tmp_path)],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    )
    expected = resolve_project_identity(REPO)

    for name in ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml"):
        manifest = yaml.safe_load((tmp_path / name).read_text())
        agent = next(item for item in manifest["agents"] if item["agent_id"] == "agent:mga")
        assert agent["repository_url"] == CANONICAL_REPOSITORY
        assert agent["version"] == expected.version
        assert agent["git_commit"] == expected.git_commit
        assert OLD_REPOSITORY not in (tmp_path / name).read_text()


MAINTAINED_CITATION_TEMPLATES = (
    REPO / ".claude" / "skills" / "ingredient-report.md",
    REPO / ".claude" / "skills" / "predict-concentration.md",
    REPO / ".claude" / "skills" / "recommend-media.md",
    REPO / ".claude" / "skills" / "search-ingredients-hierarchical.md",
)


def test_maintained_surfaces_do_not_emit_old_repository_url() -> None:
    paths = [
        REPO / "scripts" / "build_provenance_manifest.py",
        REPO / "src" / "microgrowagents" / "skills" / "core" / "knowledge" / "sheet_query.py",
        REPO / "docs" / "SHEET_QUERY_SYSTEM.md",
        REPO / "docs" / "ENSEMBLE_OPTIMIZATION.md",
        REPO / "docs" / "COFACTOR_REFERENCE.md",
        REPO / "docs" / "EXPERIMENTAL_ANALYSIS_PIPELINE.md",
        *MAINTAINED_CITATION_TEMPLATES,
    ]

    # Case-insensitive (#624): the citation templates spell it "microgrowagents", the
    # constant above spells it "MicroGrowAgents" — both name the same obsolete repository.
    assert all(OLD_REPOSITORY.lower() not in path.read_text().lower() for path in paths)


def test_maintained_skill_citations_use_canonical_non_versioned_identity() -> None:
    """Citation templates must not freeze an obsolete URL or a static package version (#624).

    The version numbers these citations quoted (all "1.0.0") were never derived from the
    packaged version and would drift the moment the project tagged anything else — the
    fix removes them rather than hardcoding a second, different stale value.
    """
    for path in MAINTAINED_CITATION_TEMPLATES:
        citation = path.read_text().split("## Citation", maxsplit=1)[1].split("\n---", maxsplit=1)[0]
        assert CANONICAL_REPOSITORY in citation, path
        assert OLD_REPOSITORY.lower() not in citation.lower(), path
        assert re.search(r"\b(?:v|Version\s+)1\.0\.0\b", citation) is None, path
