"""Canonical project URLs and exact source/distribution identity."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
import re
import subprocess

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib


PROJECT_NAME = "microgrowagents"
_SOURCE_ROOT = Path(__file__).resolve().parents[2]
_DESCRIBE_PATTERN = re.compile(
    r"^v?(?P<base>[0-9]+(?:\.[0-9]+)+(?:[a-zA-Z0-9.-]*)?)-"
    r"(?P<distance>[0-9]+)-g(?P<commit>[a-f0-9]+)$"
)


@dataclass(frozen=True)
class ProjectIdentity:
    """Version-control and packaging identity used by generated provenance."""

    version: str
    repository_url: str
    git_commit: str | None
    git_dirty: bool | None
    version_source: str


def _pyproject_urls(repo_root: Path) -> dict[str, str]:
    pyproject = repo_root / "pyproject.toml"
    if not pyproject.is_file():
        return {}
    project = tomllib.loads(pyproject.read_text()).get("project", {})
    return {str(key): str(value) for key, value in project.get("urls", {}).items()}


def _distribution_urls() -> dict[str, str]:
    try:
        project_metadata = metadata.metadata(PROJECT_NAME)
    except metadata.PackageNotFoundError:
        return {}
    urls = {}
    for item in project_metadata.get_all("Project-URL") or []:
        label, separator, url = item.partition(",")
        if separator:
            urls[label.strip()] = url.strip()
    return urls


def canonical_project_url(label: str, repo_root: Path | None = None) -> str:
    """Resolve a URL owned by ``[project.urls]`` in source or installed metadata."""
    root = repo_root or _SOURCE_ROOT
    urls = _pyproject_urls(root) or _distribution_urls()
    try:
        return urls[label]
    except KeyError as error:
        raise RuntimeError(f"canonical project URL {label!r} is unavailable") from error


def _git(repo_root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def _is_own_git_checkout(repo_root: Path) -> bool:
    """Verify `repo_root` resolves to a MicroGrowAgents checkout, not a foreign ancestor.

    `git -C <path> ...` walks UP to the nearest enclosing `.git` (including a linked
    worktree's own top-level, which it resolves transparently). If an installed wheel's
    package files happen to live under an unrelated host project's own Git checkout (e.g.
    `.venv/lib/python3.13/site-packages/microgrowagents/` nested inside the host's repo),
    that walk-up finds the HOST's `.git` and would attribute the host's tag/commit to this
    package (#624) unless the discovered checkout is confirmed to actually be this project.
    """
    toplevel = _git(repo_root, "rev-parse", "--show-toplevel")
    if toplevel is None:
        return False
    pyproject = Path(toplevel) / "pyproject.toml"
    if not pyproject.is_file():
        return False
    try:
        project = tomllib.loads(pyproject.read_text()).get("project", {})
    except tomllib.TOMLDecodeError:
        return False
    return str(project.get("name", "")).strip().lower() == PROJECT_NAME.lower()


def _git_version(repo_root: Path) -> tuple[str, str, bool] | None:
    """Return the uv-dynamic-versioning-compatible version, commit, and dirty flag."""
    if not _is_own_git_checkout(repo_root):
        return None
    commit = _git(repo_root, "rev-parse", "HEAD")
    described = _git(
        repo_root,
        "describe",
        "--tags",
        "--long",
        "--match",
        "v[0-9]*",
        "HEAD",
    )
    if commit is None or described is None:
        return None
    match = _DESCRIBE_PATTERN.fullmatch(described)
    if match is None:
        return None
    base = match.group("base")
    distance = int(match.group("distance"))
    short_commit = match.group("commit")
    version = base if distance == 0 else f"{base}.post{distance}.dev0+{short_commit}"
    tracked_changes = _git(repo_root, "status", "--porcelain", "--untracked-files=no")
    return version, commit, bool(tracked_changes)


def resolve_project_identity(
    repo_root: Path | None = None,
    *,
    repository_url: str | None = None,
    version_provider: Callable[[str], str] = metadata.version,
) -> ProjectIdentity:
    """Resolve exact code identity, failing rather than inventing a fallback version.

    A Git checkout is authoritative, including when the package is not installed. Its
    PEP 440 version names ``HEAD`` exactly as the configured dynamic version provider does.
    Tracked worktree/index changes do not mutate that version; ``git_dirty`` records that
    the executed source is not fully represented by the commit. Untracked/ignored files do
    not make the source identity dirty because they are outside the repository revision.

    An installed wheel without Git falls back to its distribution metadata. If neither
    authority exists, provenance generation fails closed instead of recording ``0.0.0``.
    """
    root = (repo_root or _SOURCE_ROOT).resolve()
    url = repository_url or canonical_project_url("Repository", root)
    if git_identity := _git_version(root):
        version, commit, dirty = git_identity
        return ProjectIdentity(version, url, commit, dirty, "git/uv-dynamic-versioning")

    try:
        version = version_provider(PROJECT_NAME)
    except metadata.PackageNotFoundError as error:
        raise RuntimeError(
            "cannot determine MicroGrowAgents version: no tagged Git checkout or installed metadata"
        ) from error
    return ProjectIdentity(version, url, None, None, "installed-distribution-metadata")
