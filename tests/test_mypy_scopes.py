"""Contracts for split mypy ownership and zero-debt shipped source (#607)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_mypy_scopes as scopes  # noqa: E402


def _result(stdout: str, returncode: int) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], returncode, stdout, "")


def test_every_script_has_exactly_one_explicit_owner():
    assert scopes.classification_errors() == []


def test_shipped_source_has_no_baseline():
    source = scopes.scope_by_name("source")
    assert source.baseline is None
    assert source.targets == ("src/microgrowagents",)


def test_tests_and_maintained_scripts_have_separate_baselines():
    tests = scopes.scope_by_name("tests")
    maintained = scopes.scope_by_name("maintained-scripts")
    assert tests.baseline != maintained.baseline
    assert tests.baseline is not None and tests.baseline.name == "mypy_tests_baseline.txt"
    assert maintained.baseline is not None
    assert maintained.baseline.name == "mypy_maintained_scripts_baseline.txt"


def test_source_error_fails_without_baseline(monkeypatch):
    error = "src/microgrowagents/a.py:1: error: bad  [assignment]\n"
    monkeypatch.setattr(
        scopes,
        "run_scope",
        lambda scope: _result(error, 1),
    )
    assert scopes.check_scope(scopes.scope_by_name("source"), update=False) == 1


def test_baseline_update_cannot_admit_new_maintained_script_error(
    monkeypatch, tmp_path: Path
):
    baseline = tmp_path / "maintained.txt"
    baseline.write_text("scripts/a.py [assignment] old\n")
    scope = scopes.Scope(
        "maintained-scripts", ("scripts/a.py",), baseline, (),
    )
    output = "scripts/new.py:1: error: new  [arg-type]\n"
    monkeypatch.setattr(scopes, "run_scope", lambda selected: _result(output, 1))

    assert scopes.check_scope(scope, update=True) == 1
    assert "new" not in baseline.read_text()


def test_all_scopes_run_even_when_an_earlier_scope_fails(monkeypatch):
    seen = []
    monkeypatch.setattr(scopes, "classification_errors", lambda: [])
    monkeypatch.setattr(
        scopes,
        "check_scope",
        lambda scope, *, update: seen.append(scope.name) or int(scope.name == "source"),
    )
    monkeypatch.setattr(sys, "argv", ["check_mypy_scopes.py"])

    assert scopes.main() == 1
    assert seen == ["source", "tests", "maintained-scripts"]


@pytest.mark.parametrize("manifest_name", [
    "mypy_maintained_scripts.txt",
    "mypy_historical_scripts.txt",
])
def test_classification_manifests_are_sorted(manifest_name: str):
    paths = scopes.read_manifest(REPO_ROOT / "config" / manifest_name)
    assert list(paths) == sorted(paths)
