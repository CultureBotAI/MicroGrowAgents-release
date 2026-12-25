"""Tests for the public package version API."""

from importlib.metadata import version
from pathlib import Path
import subprocess
import sys

import pytest

import microgrowagents
from microgrowagents._version import _release_tuple


def test_public_version_matches_installed_distribution() -> None:
    """The importable version must agree with installed package metadata."""
    assert microgrowagents.__version__ == version("microgrowagents")
    assert microgrowagents.__version_tuple__ == _release_tuple(version("microgrowagents"))


@pytest.mark.parametrize(
    ("version_string", "expected"),
    [
        ("1.2.0", (1, 2, 0)),
        ("1.2.0.post254", (1, 2, 0)),
        ("1.2.0.post254.dev0+1433849", (1, 2, 0)),
        ("2!3.4", (3, 4)),
    ],
)
def test_release_tuple_uses_only_pep440_release_components(
    version_string: str,
    expected: tuple[int, ...],
) -> None:
    """Post, dev, local, and epoch metadata must not alter the release tuple."""
    assert _release_tuple(version_string) == expected


def test_release_tuple_rejects_a_version_without_a_numeric_release() -> None:
    """Malformed versions must fail rather than silently produce a misleading tuple."""
    with pytest.raises(ValueError, match="Invalid PEP 440 version"):
        _release_tuple("release-current")


def test_source_tree_without_distribution_metadata_uses_fallback() -> None:
    """A genuine, uninstalled source checkout must expose the documented fallback."""
    repo_root = Path(__file__).resolve().parents[1]
    command = (
        "import sys; "
        f"sys.path.insert(0, {str(repo_root / 'src')!r}); "
        "import microgrowagents; "
        "print(microgrowagents.__version__); "
        "print(microgrowagents.__version_tuple__)"
    )

    result = subprocess.run(
        [sys.executable, "-S", "-c", command],
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout.splitlines() == ["0.0.0", "(0, 0, 0)"]
