"""Tests for release-archive content validation."""

from pathlib import Path
import tarfile
import zipfile

from scripts.check_release_artifacts import validate_release_artifacts


SDIST_ROOT = "microgrowagents-1.2.0"
VALID_SDIST_MEMBERS = [
    f"{SDIST_ROOT}/.gitignore",
    f"{SDIST_ROOT}/LICENSE",
    f"{SDIST_ROOT}/PKG-INFO",
    f"{SDIST_ROOT}/README.md",
    f"{SDIST_ROOT}/pyproject.toml",
    f"{SDIST_ROOT}/src/microgrowagents/__init__.py",
    f"{SDIST_ROOT}/src/microgrowagents/schema/example.yaml",
]
VALID_WHEEL_MEMBERS = [
    "microgrowagents/__init__.py",
    "microgrowagents/schema/example.yaml",
    "microgrowagents-1.2.0.dist-info/METADATA",
    "microgrowagents-1.2.0.dist-info/WHEEL",
    "microgrowagents-1.2.0.dist-info/entry_points.txt",
    "microgrowagents-1.2.0.dist-info/RECORD",
]


def _write_sdist(path: Path, members: list[str]) -> None:
    """Create a small source archive containing regular empty files."""
    staging = path.parent / "sdist-staging"
    for member in members:
        target = staging / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch()
    with tarfile.open(path, "w:gz") as archive:
        archive.add(staging / SDIST_ROOT, arcname=SDIST_ROOT)


def _write_wheel(path: Path, members: list[str]) -> None:
    """Create a small wheel-shaped ZIP archive."""
    with zipfile.ZipFile(path, "w") as archive:
        for member in members:
            archive.writestr(member, "")


def test_minimal_release_archives_pass(tmp_path: Path) -> None:
    """Only package sources and essential release metadata are accepted."""
    _write_sdist(tmp_path / "microgrowagents-1.2.0.tar.gz", VALID_SDIST_MEMBERS)
    _write_wheel(tmp_path / "microgrowagents-1.2.0-py3-none-any.whl", VALID_WHEEL_MEMBERS)

    assert validate_release_artifacts(tmp_path) == []


def test_sdist_rejects_repository_and_local_only_material(tmp_path: Path) -> None:
    """The leak found in #597 must fail even if package sources are also present."""
    leaked_members = VALID_SDIST_MEMBERS + [
        f"{SDIST_ROOT}/.claude/settings.local.json",
        f"{SDIST_ROOT}/notes/session-summary.md",
        f"{SDIST_ROOT}/draft.md.tmp",
    ]
    _write_sdist(tmp_path / "microgrowagents-1.2.0.tar.gz", leaked_members)
    _write_wheel(tmp_path / "microgrowagents-1.2.0-py3-none-any.whl", VALID_WHEEL_MEMBERS)

    errors = validate_release_artifacts(tmp_path)

    assert any(".claude" in error for error in errors)
    assert any("notes" in error for error in errors)
    assert any(".tmp" in error for error in errors)


def test_wheel_rejects_non_package_top_level_content(tmp_path: Path) -> None:
    """Wheel contents are limited to the package and its dist-info metadata."""
    _write_sdist(tmp_path / "microgrowagents-1.2.0.tar.gz", VALID_SDIST_MEMBERS)
    leaked_members = VALID_WHEEL_MEMBERS + ["docs/internal-review.md"]
    _write_wheel(tmp_path / "microgrowagents-1.2.0-py3-none-any.whl", leaked_members)

    errors = validate_release_artifacts(tmp_path)

    assert any("docs" in error for error in errors)


def test_requires_exactly_one_wheel_and_sdist(tmp_path: Path) -> None:
    """Stale or absent artifacts must not make the release check ambiguous."""
    assert validate_release_artifacts(tmp_path) == [
        "expected exactly one sdist (*.tar.gz), found 0",
        "expected exactly one wheel (*.whl), found 0",
    ]
