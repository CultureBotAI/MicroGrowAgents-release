"""The exception policy must reject new silent broad fallbacks (#606)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
CHECKER_PATH = REPO_ROOT / "scripts" / "check_exception_policy.py"


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_exception_policy", CHECKER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_production_source_has_no_silent_broad_fallbacks():
    checker = _load_checker()
    violations = checker.find_violations(REPO_ROOT / "src" / "microgrowagents")
    assert violations == [], checker.format_violations(violations)


def test_checker_detects_bare_and_exception_empty_fallbacks(tmp_path):
    checker = _load_checker()
    source = tmp_path / "unsafe.py"
    source.write_text(
        "def bare():\n"
        "    try:\n"
        "        work()\n"
        "    except:\n"
        "        pass\n\n"
        "def broad():\n"
        "    try:\n"
        "        work()\n"
        "    except Exception:\n"
        "        return []\n"
    )

    violations = checker.find_violations(tmp_path)
    assert [item.behavior for item in violations] == ["bare-except", "empty-return"]


def test_checker_accepts_observable_fallback(tmp_path):
    checker = _load_checker()
    source = tmp_path / "safe.py"
    source.write_text(
        "def boundary():\n"
        "    try:\n"
        "        work()\n"
        "    except Exception as error:\n"
        "        report_degraded_operation('boundary', error)\n"
        "        return []\n"
    )

    assert checker.find_violations(tmp_path) == []


@pytest.mark.parametrize(
    ("handler_body", "expected_behavior"),
    [
        (
            "        if debug:\n"
            "            raise\n"
            "        return []\n",
            "empty-return",
        ),
        (
            "        if debug:\n"
            "            report_degraded_operation('boundary', error)\n"
            "        return []\n",
            "empty-return",
        ),
        (
            "        def report_later():\n"
            "            report_degraded_operation('boundary', error)\n"
            "        return []\n",
            "empty-return",
        ),
    ],
)
def test_checker_rejects_conditional_or_nested_observability(
    tmp_path, handler_body, expected_behavior
):
    """Every path to an empty fallback must report the caught failure (#625).

    An `ast.walk()` over the whole handler body treats a raise/report ANYWHERE — even
    inside a branch that isn't taken, or inside a nested function that never runs as part
    of this handler's own control flow — as proof every path is observable. It is not.
    """
    checker = _load_checker()
    source = tmp_path / "conditional.py"
    source.write_text(
        "def boundary(debug):\n"
        "    try:\n"
        "        work()\n"
        "    except Exception as error:\n"
        + handler_body
    )

    violations = checker.find_violations(tmp_path)
    assert [item.behavior for item in violations] == [expected_behavior]


def test_checker_accepts_fallback_after_every_branch_reports(tmp_path):
    """Branch-local reports are sufficient when every continuing branch has one (#625)."""
    checker = _load_checker()
    source = tmp_path / "all_branches.py"
    source.write_text(
        "def boundary(debug):\n"
        "    try:\n"
        "        work()\n"
        "    except Exception as error:\n"
        "        if debug:\n"
        "            logger.error('failed: %s', error)\n"
        "        else:\n"
        "            report_degraded_operation('boundary', error)\n"
        "        return []\n"
    )

    assert checker.find_violations(tmp_path) == []


def test_checker_accepts_unconditional_raise_before_fallback_in_a_loop(tmp_path):
    """A `continue` inside a NESTED loop refers to that loop, not the handler (#625) — it
    must not be flagged as the handler's own silent fallback."""
    checker = _load_checker()
    source = tmp_path / "nested_loop.py"
    source.write_text(
        "def boundary(items):\n"
        "    try:\n"
        "        work()\n"
        "    except Exception as error:\n"
        "        report_degraded_operation('boundary', error)\n"
        "        for item in items:\n"
        "            if not item:\n"
        "                continue\n"
        "            print(item)\n"
        "        return []\n"
    )

    assert checker.find_violations(tmp_path) == []
