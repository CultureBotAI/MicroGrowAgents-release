"""Regression tests for the published installation capability contract."""

from __future__ import annotations

from pathlib import Path
import tomllib

from packaging.requirements import Requirement
import pytest

from microgrowagents._optional import OptionalDependencyError, import_optional
from tests.release_tree import unless_shipped


REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"

CAPABILITY_PACKAGES = {
    "analysis": {
        "matplotlib",
        "numba",
        "pymoo",
        "salib",
        "scikit-learn",
        "scikit-optimize",
        "scipy",
        "seaborn",
        "statsmodels",
    },
    "kg": {"grape"},
    "metabolic": {"cobra", "gemsembler", "python-libsbml"},
    "grodon": {"rpy2"},
    "documents": {
        "beautifulsoup4",
        "lxml",
        "markitdown",
        "pypdf",
        "python-pptx",
    },
    "gdoc": {
        "google-api-python-client",
        "google-auth",
        "google-auth-oauthlib",
        "oauthlib",
    },
    "download": {"kghub-downloader"},
}


def _pyproject() -> dict:
    return tomllib.loads(PYPROJECT.read_text())


def _names(requirements: list[str]) -> set[str]:
    return {Requirement(requirement).name.lower() for requirement in requirements}


def test_base_install_excludes_capability_specific_stacks():
    """Compiled, R, Google, and document stacks must be opt-in."""
    base = _names(_pyproject()["project"]["dependencies"])
    assert base.isdisjoint(set().union(*CAPABILITY_PACKAGES.values()))


def test_every_advertised_capability_has_a_published_extra():
    """Each documented capability maps to complete wheel metadata."""
    extras = _pyproject()["project"]["optional-dependencies"]
    for extra, expected in CAPABILITY_PACKAGES.items():
        assert _names(extras[extra]) == expected

    assert _names(extras["full"]) == set().union(*CAPABILITY_PACKAGES.values())


def test_local_groups_separate_tests_and_documentation():
    """Docs deployments and test tooling must not require the full dev group."""
    groups = _pyproject()["dependency-groups"]
    assert {"pytest", "pytest-cov"} <= _names(groups["test"])
    assert "mkdocs-material" in _names(groups["docs"])
    includes = {
        item["include-group"] for item in groups["dev"] if isinstance(item, dict)
    }
    assert {"test", "docs"} <= includes


@unless_shipped(".github/workflows/main.yaml")
def test_ci_verifies_minimum_and_primary_python_and_each_extra():
    """Keep support metadata tied to clean-install CI, not maintainer machines."""
    workflow = (REPO_ROOT / ".github/workflows/main.yaml").read_text()
    assert 'python-version: ["3.10", "3.13"]' in workflow
    assert "install-smoke" in workflow
    assert "scripts/smoke_test_install.py base" in workflow
    for extra in [*CAPABILITY_PACKAGES, "full"]:
        assert f"- {extra}" in workflow


def test_setup_surfaces_request_intentional_dependency_sets():
    """Development and container installs must opt into capabilities explicitly."""
    readme = (REPO_ROOT / "README.md").read_text()
    dockerfile = (REPO_ROOT / "Dockerfile").read_text()
    assert "uv sync --all-extras --group dev" in readme
    assert "--extra analysis" in dockerfile


def test_missing_capability_error_names_the_installable_extra():
    """An optional feature must fail with a command users can act on."""
    with pytest.raises(OptionalDependencyError, match=r"microgrowagents\[analysis\]"):
        import_optional("microgrowagents_definitely_missing_dependency", "analysis")
