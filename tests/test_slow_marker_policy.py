"""`slow` excludes tests from every default run, so it needs a rule and a check.

Adding `not slow` to `addopts` in #108 removed one test nobody intended to remove. A
pre-existing `@pytest.mark.slow` sat on `test_search_performance_large_dataset` — 0.28s,
and the only assertion of the <20ms bound at 10,000 x 512 embeddings. The marker had been
decorative because nothing excluded it; the moment it had teeth, a real assertion left CI
silently, and no test could notice.

A marker that quietly deletes coverage needs its own gate. The policy:

    Mark a test `slow` ONLY when it is genuinely slow, AND a fast test in the same file
    asserts the same property.

The second half is what stops the marker from becoming the only coverage of a behaviour.
This module enforces both halves mechanically, so the next person to reach for the marker
gets told the rule rather than reading it here.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path
import tomllib

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Every marked test must be justified here, naming the fast test that covers the same
#: property. An unlisted marked test fails, so the marker cannot be applied silently.
JUSTIFIED: dict[str, str] = {
    "test_archived_70_condition_loocv_reproduction":
        "test_minimal_loocv_reproduces_dry_benchmark in the same file checks real "
        "four-condition LOOCV against the dry-benchmark loop at the same R2 tolerance; "
        "this opt-in variant checks the historically bound 70-condition reference (#946).",
    "test_design_with_mp_constraints_at_production_scale":
        "test_design_with_mp_constraints asserts the same three constraint properties "
        "at 2 iterations; this one re-checks them after a full 50-iteration run.",
}


def _names_slow(node: ast.AST) -> bool:
    """Whether this expression is a `…mark.slow` reference, however it is spelled."""
    target = node.func if isinstance(node, ast.Call) else node
    return isinstance(target, ast.Attribute) and target.attr == "slow"


def _marked_slow(paths: list[Path] | None = None) -> dict[str, Path]:
    """Everything excluded by `-m "not slow"`, by name.

    Covers BOTH ways pytest applies a marker, because only checking decorators left the
    bigger hole open: a module-level `pytestmark = pytest.mark.slow` excludes **every test
    in the file** and was invisible to this gate. Verified by probe — a module using it was
    silently deselected while these tests passed.
    """
    found: dict[str, Path] = {}
    if paths is None:
        tracked = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "tests/*.py"],
                                 capture_output=True, text=True, check=True).stdout.split()
        paths = [REPO_ROOT / rel for rel in tracked]
    for path in paths:
        if not path.exists():
            continue
        rel = path.name
        tree = ast.parse(path.read_text())

        # Module-level `pytestmark = pytest.mark.slow`, or a list containing it.
        for stmt in tree.body:
            if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                continue
            targets: list[ast.expr] = (
                list(stmt.targets) if isinstance(stmt, ast.Assign) else [stmt.target])
            if not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets):
                continue
            if stmt.value is None:  # a bare `pytestmark: list` annotation marks nothing
                continue
            marks: list[ast.expr] = (
                list(stmt.value.elts) if isinstance(stmt.value, (ast.List, ast.Tuple))
                else [stmt.value])
            if any(_names_slow(m) for m in marks):
                found[f"<whole module> {rel}"] = path

        for node in ast.walk(tree):
            # A marker on a CLASS applies to every test method in it, and the decorator
            # sits on the ClassDef — invisible to a scan that only reads function
            # decorators. Third spelling, third hole; all three exclude tests identically.
            if isinstance(node, ast.ClassDef) and any(
                    _names_slow(d) for d in node.decorator_list):
                found[f"<whole class> {node.name} in {rel}"] = path
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if any(_names_slow(d) for d in node.decorator_list):
                found[node.name] = path
    return found


def test_every_slow_test_is_justified():
    """An unjustified `slow` marker is coverage deleted without anyone deciding to."""
    marked = _marked_slow()
    unjustified = sorted(set(marked) - set(JUSTIFIED))
    assert not unjustified, (
        "these tests are marked `slow`, which removes them from every default run and "
        f"from CI, but are not justified in {Path(__file__).name}: {unjustified}\n"
        "Add an entry naming the FAST test that asserts the same property — or, if there "
        "isn't one, do not mark it slow."
    )


def test_the_justification_list_has_no_dead_entries():
    """A justification for a marker that no longer exists is stale documentation."""
    marked = _marked_slow()
    dead = sorted(set(JUSTIFIED) - set(marked))
    assert not dead, f"justified but no longer marked slow — remove these entries: {dead}"


@pytest.mark.parametrize("label,src", [
    ("function decorator", "import pytest\n@pytest.mark.slow\ndef test_a(): pass\n"),
    ("decorator with args",
     "import pytest\n@pytest.mark.slow(reason='x')\ndef test_a(): pass\n"),
    ("imported alias", "from pytest import mark\n@mark.slow\ndef test_a(): pass\n"),
    ("class decorator",
     "import pytest\n@pytest.mark.slow\nclass TestA:\n    def test_a(self): pass\n"),
    ("module pytestmark", "import pytest\npytestmark = pytest.mark.slow\ndef test_a(): pass\n"),
    ("module pytestmark list",
     "import pytest\npytestmark = [pytest.mark.slow]\ndef test_a(): pass\n"),
])
def test_every_spelling_of_the_marker_is_detected(label, src, tmp_path):
    """pytest honours all six; a scan that reads only one leaves five silent holes.

    Found the hard way, twice. The first version read function decorators only, so
    `pytestmark = pytest.mark.slow` hid a whole module; fixing that still missed a class
    decorator, which hides every method. Each is a way to remove tests from CI with this
    policy staying green, so each is pinned here.
    """
    f = tmp_path / "test_probe.py"
    f.write_text(src)
    assert _marked_slow([f]), f"{label} was NOT detected — it would silently leave CI"


def test_slow_tests_are_excluded_by_default_but_reachable():
    """The marker must actually do both halves of its job."""
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())
    addopts = config["tool"]["pytest"]["ini_options"]["addopts"]
    assert '-m "not llm and not slow"' in addopts, (
        "default run no longer excludes slow tests — update this test or pyproject.toml"
    )
    justfile = (REPO_ROOT / "justfile").read_text()
    # Reachability moved from -m "" (a full 2,658-test re-run for one test) to
    # positive selection (#212); either way, SOMETHING must run the excluded
    # markers or the #108 silent-coverage-loss failure mode returns.
    assert 'pytest -m "llm or slow"' in justfile, \
        "nothing runs the slow tests any more; pytest-integration used to"


def test_pytest_integration_uses_positive_marker_selection():
    """#212: `test-full` ran `pytest -m \"\"` after the default suite — 2,658
    tests re-run to pick up exactly ONE (`slow`; `llm` counts zero). The
    recipe's intent, documented in pyproject.toml, is 'include the markers the
    default run excludes'; positive selection says exactly that, and this
    pin stops a well-meaning revert to the six-minute double run."""
    justfile = (REPO_ROOT / "justfile").read_text()
    for line in justfile.splitlines():
        if "pytest -m" in line and "integration" not in line:
            assert '-m ""' not in line, (
                "pytest-integration regressed to -m \"\" — the full re-run (#212). "
                'Use positive selection: -m "llm or slow"'
            )
    assert 'pytest -m "llm or slow"' in justfile, (
        'pytest-integration must positively select the excluded markers (#212)'
    )
