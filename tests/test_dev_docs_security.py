"""Security regressions for transitive docs/dev dependencies (#1153)."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
import pytest

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 remains supported.
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[1]
# Advisory boundaries from #1153, rather than whichever versions a relock selects.
BOUNDARIES = [
    ("gitpython", "3.1.61", "3.1.62", "3.1.63"),
    ("tornado", "6.5.8", "6.5.9", "6.5.10"),
    ("jupyterlab", "4.6.3", "4.6.4", "4.6.5"),
    ("notebook", "7.6.2", "7.6.3", "7.6.4"),
]


@pytest.fixture(scope="module")
def project_files() -> tuple[dict[str, Any], dict[str, Any]]:
    """Read the actual project and universal lock, never the test environment."""
    return (
        tomllib.loads((ROOT / "pyproject.toml").read_text()),
        tomllib.loads((ROOT / "uv.lock").read_text()),
    )


@pytest.mark.parametrize("name,vulnerable,patched,future", BOUNDARIES)
@pytest.mark.parametrize("python_version", ["3.10", "3.13"])
def test_relocking_cannot_select_vulnerable_dev_docs_versions(
    project_files: tuple[dict[str, Any], dict[str, Any]],
    name: str, vulnerable: str, patched: str, future: str, python_version: str,
) -> None:
    """The durable constraint rejects the affected boundary on supported Python."""
    project, _ = project_files
    environment = {**default_environment(), "python_version": python_version, "python_full_version": python_version + ".0"}
    constraints = [Requirement(value) for value in project["tool"]["uv"]["constraint-dependencies"]]
    applicable = [item for item in constraints if canonicalize_name(item.name) == name and (item.marker is None or item.marker.evaluate(environment))]
    assert applicable, f"No persistent security constraint for {name} on Python {python_version}"
    allowed = SpecifierSet(",".join(str(item.specifier) for item in applicable))
    assert vulnerable not in allowed
    assert patched in allowed
    assert future in allowed, "A security floor must permit later fixes"


@pytest.mark.parametrize("name,vulnerable,patched,future", BOUNDARIES)
def test_every_locked_variant_meets_the_advisory_boundary(
    project_files: tuple[dict[str, Any], dict[str, Any]],
    name: str, vulnerable: str, patched: str, future: str,
) -> None:
    """Check every universal-lock branch, not only an installed host version."""
    _, lock = project_files
    variants = [item for item in lock["package"] if item["name"] == name]
    assert variants
    safe = SpecifierSet(f">={patched}")
    assert all(item["version"] in safe for item in variants)


def test_lock_manifest_keeps_the_persistent_constraints(
    project_files: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """A generated lock must describe the same security policy as the project."""
    project, lock = project_files
    declared = {canonicalize_name(item.name): str(item.specifier) for item in map(Requirement, project["tool"]["uv"]["constraint-dependencies"])}
    recorded = {item["name"]: item["specifier"] for item in lock["manifest"]["constraints"]}
    assert recorded == declared
    assert "3.10" in SpecifierSet(project["project"]["requires-python"])
    assert "3.10" in SpecifierSet(lock["requires-python"])


def test_security_constraints_do_not_add_docs_tools_to_published_capabilities(
    project_files: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    """Walk the real lock graph, conservatively including transitive optional edges."""
    project, lock = project_files
    targets = {row[0] for row in BOUNDARIES}
    records = lock["package"]
    root = next(item for item in records if item["name"] == "microgrowagents")
    graph: dict[str, set[str]] = defaultdict(set)
    for item in records:
        dependencies = list(item.get("dependencies", []))
        for optional in item.get("optional-dependencies", {}).values():
            dependencies.extend(optional)
        graph[item["name"]].update(dependency["name"] for dependency in dependencies)

    def reachable(roots: list[dict[str, Any]]) -> set[str]:
        found: set[str] = set()
        pending = [item["name"] for item in roots]
        while pending:
            name = pending.pop()
            if name not in found:
                found.add(name)
                pending.extend(graph[name] - found)
        return found

    published = [root["dependencies"], *root["optional-dependencies"].values()]
    assert all(targets.isdisjoint(reachable(roots)) for roots in published)
    development = [item for group in root["dev-dependencies"].values() for item in group]
    assert targets <= reachable(development), "Exercise the actual docs/dev dependency paths"
    declarations = [*project["project"]["dependencies"], *[item for group in project["project"]["optional-dependencies"].values() for item in group]]
    assert targets.isdisjoint(canonicalize_name(Requirement(item).name) for item in declarations)
