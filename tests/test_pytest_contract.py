"""Regression tests for explicit test tooling and a zero-warning pytest gate."""

from __future__ import annotations

import ast
from pathlib import Path
import tomllib

from microgrowagents.skills.meta.test_skill import TestSkillSkill
from packaging.requirements import Requirement


REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"


def _pyproject() -> dict:
    return tomllib.loads(PYPROJECT.read_text())


def _dependency_names(group: str = "dev") -> set[str]:
    """Resolve a [dependency-groups] entry to its full package-name set.

    #618 split the flat `dev` group into `test`/`docs` sub-groups pulled in via PEP 735
    `{include-group = "..."}` entries — a first-class, deterministic uv construct (part of
    the same lockfile's dependency-groups resolution), not a fragile transitive PyPI
    dependency of the kind this test was written to guard against. Resolving the include
    recursively keeps the actual guarantee (pytest/pytest-cov are always in a `uv sync
    --group dev`) intact under that restructuring.
    """
    groups = _pyproject()["dependency-groups"]
    names: set[str] = set()
    for entry in groups[group]:
        if isinstance(entry, dict):
            names |= _dependency_names(entry["include-group"])
        else:
            names.add(Requirement(entry).name.lower())
    return names


def test_pytest_and_coverage_are_direct_dev_dependencies():
    """A fresh dev install must not rely on transitive (PyPI-level) test tooling — an
    explicit uv dependency-group include (#618's test/docs split) is the guaranteed,
    deterministic kind this test allows; an accidental pull-in via some unrelated
    package's own test extra is what it exists to catch."""
    assert {"pytest", "pytest-cov"} <= _dependency_names()


def test_pytest_has_one_authoritative_configuration():
    """Pytest must not ignore a duplicate pyproject configuration table."""
    assert not (REPO_ROOT / "pytest.ini").exists()
    config = _pyproject()["tool"]["pytest"]["ini_options"]
    assert config["testpaths"] == ["tests"]
    assert config["pythonpath"] == ["src", "."]


def test_pytest_configuration_is_strict_with_a_zero_warning_budget():
    """New warnings, unknown markers, and unknown options must fail immediately."""
    config = _pyproject()["tool"]["pytest"]["ini_options"]
    addopts = config["addopts"]
    assert "--strict-config" in addopts
    assert "--strict-markers" in addopts
    assert config["filterwarnings"][0] == "error"
    assert not any("ConvergenceWarning" in rule for rule in config["filterwarnings"])
    assert any(
        "Attribute s is deprecated and will be removed in Python 3.14" in rule
        for rule in config["filterwarnings"]
    )
    assert any(
        "load_module\\(\\) method is deprecated" in rule
        for rule in config["filterwarnings"]
    )


def test_production_test_skill_is_explicitly_not_a_pytest_test():
    """The public class name is intentional, but pytest must not collect it."""
    assert TestSkillSkill.__test__ is False


def test_cleanup_tolerates_failed_partial_agent_initialization():
    """A constructor failure must not turn cleanup into an unraisable warning."""
    from microgrowagents.agents.analogy_reasoning_agent import (  # noqa: PLC0415
        AnalogyReasoningAgent,
    )

    partial = object.__new__(AnalogyReasoningAgent)
    partial.__del__()


def test_class_scoped_fixtures_do_not_depend_on_test_instances():
    """Instance-method class fixtures are removed in pytest 10."""
    offenders: list[str] = []
    for path in (REPO_ROOT / "tests").rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.args.args or node.args.args[0].arg != "self":
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                if not (
                    isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr == "fixture"
                ):
                    continue
                scope = next(
                    (
                        keyword.value.value
                        for keyword in decorator.keywords
                        if keyword.arg == "scope"
                        and isinstance(keyword.value, ast.Constant)
                    ),
                    None,
                )
                if scope == "class":
                    offenders.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}")
    assert offenders == []


def test_documented_coverage_command_uses_the_declared_plugin():
    """Keep the public coverage command aligned with the direct dependency."""
    readme = (REPO_ROOT / "README.md").read_text()
    assert "uv run pytest --cov=src/microgrowagents --cov-report=html" in readme
