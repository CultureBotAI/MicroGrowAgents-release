"""The nightly reports when the pull-request tier takes too long, and only then (#1886)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts import check_tier_time as budget
from tests.release_tree import unless_shipped

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def junit(tmp_path: Path) -> Path:
    """A real pytest timing report for two tier modules and one other."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    for name in ("slow", "fast", "other"):
        wait = 0.2 if name == "slow" else 0.0
        (tmp_path / f"tests/test_{name}.py").write_text(
            f"import time\nclass TestIt:\n    def test_x(self):\n        time.sleep({wait})\n"
            "def test_y():\n    pass\n")
    report = tmp_path / "junit.xml"
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-c", str(tmp_path / "pytest.ini"),
         "--rootdir", str(tmp_path), f"--junitxml={report}", "-o", "junit_family=xunit1", "tests"],
        cwd=tmp_path, check=True, capture_output=True,
        env=dict(os.environ, PYTEST_ADDOPTS="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"))
    return report


def test_times_are_summed_per_module(junit: Path) -> None:
    times = budget.module_seconds(junit)
    assert set(times) == {"tests/test_slow.py", "tests/test_fast.py", "tests/test_other.py"}
    assert times["tests/test_slow.py"] >= 0.2 > times["tests/test_fast.py"]


@pytest.mark.parametrize("limit,code", [(60.0, 0), (0.1, 3)])
def test_only_the_tier_counts_against_the_budget(
    junit: Path, limit: float, code: int, capsys: pytest.CaptureFixture[str],
) -> None:
    tier = ["tests/test_slow.py", "tests/test_fast.py"]
    assert budget.report(junit, tier, limit) == code
    out = capsys.readouterr().out
    assert "2 of 2 modules" in out and "tests/test_slow.py" in out and "test_other" not in out


def test_a_report_without_the_tier_is_an_error_not_a_pass(junit: Path) -> None:
    """A timing check that measures nothing must not look like one that passed."""
    assert budget.report(junit, ["tests/test_gone.py"], 60.0) == 2
    assert budget.report(junit.parent / "absent.xml", ["tests/test_slow.py"], 60.0) == 2


def test_an_interrupted_run_is_an_error_not_a_pass(junit: Path) -> None:
    tier = ["tests/test_slow.py", *(f"tests/test_never_ran_{n}.py" for n in range(9))]
    assert budget.report(junit, tier, 60.0) == 2


@pytest.fixture
def step(tmp_path: Path) -> tuple[dict, Path, Path]:
    """The workflow's budget step, with stand-ins for uv (exits with UV_CODE) and gh."""
    steps = yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())["jobs"]["test"]["steps"]
    found = next(item for item in steps if "check_tier_time.py" in item.get("run", ""))
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "uv").write_text('#!/bin/bash\necho "the tier took 400 s"\nexit "$UV_CODE"\n')
    (tools / "gh").write_text(
        f"#!{sys.executable}\nimport json, os, sys\nfrom pathlib import Path\n"
        "log = Path(os.environ['GH_LOG']); calls = json.loads(log.read_text()) if log.exists() else []\n"
        "log.write_text(json.dumps(calls + [sys.argv[1:]]))\n"
        "print(os.environ['OPEN_ISSUES'] if sys.argv[1:3] == ['issue', 'list'] else '')\n")
    for tool in ("uv", "gh"):
        (tools / tool).chmod(0o755)
    return found, tools, tmp_path / "gh.json"


@pytest.mark.parametrize("code,already_open,calls,status", [
    (0, "0", [], 0),
    (3, "0", [["issue", "list"], ["issue", "create"]], 0),
    (3, "1", [["issue", "list"]], 0),
    (2, "0", [], 2),
    (1, "0", [], 1),  # the script itself crashed: nothing is known about the budget
])
@unless_shipped(".github/workflows/main.yaml")
def test_the_step_files_one_issue_when_the_tier_is_over_budget(
    step: tuple[dict, Path, Path], code: int, already_open: str, calls: list, status: int,
) -> None:
    item, tools, log = step
    env = dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ['PATH']}", GH_LOG=str(log),
               OPEN_ISSUES=already_open, UV_CODE=str(code), RUNNER_TEMP=str(log.parent),
               RUN_URL="https://example.invalid/run/1")
    result = subprocess.run(["bash", "-e", "-c", item["run"]], env=env, cwd=log.parent,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == status, result.stdout + result.stderr
    made = json.loads(log.read_text()) if log.exists() else []
    assert [call[:2] for call in made] == calls
    if made:
        title = "The critical test tier is over its time budget"
        assert f'"{title}" in:title' in made[0]
    if len(made) == 2:
        body = Path(made[1][made[1].index("--body-file") + 1]).read_text()
        assert title in made[1] and "400 s" in body and "https://example.invalid/run/1" in body


@unless_shipped(".github/workflows/main.yaml")
def test_the_budget_never_blocks_a_run() -> None:
    steps = yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())["jobs"]["test"]["steps"]
    item = next(entry for entry in steps if "check_tier_time.py" in entry.get("run", ""))
    assert item["continue-on-error"] is True
    assert "github.event_name != 'pull_request'" in item["if"]
