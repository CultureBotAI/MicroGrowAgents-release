"""The autouse fixture in conftest must actually contain matplotlib's global state.

Two of the four failures this repository carried as "pre-existing, ordering-sensitive,
passes in isolation" across five PRs were global matplotlib state surviving a test: a
leaked figure, and `font.sans-serif` left starting with Arial by an import in an unrelated
test module (#755, since fixed at its source). Both only ever appeared in the full suite.

HOW THESE TESTS WORK (#758)
---------------------------
The first version paired a polluting test with a following assertion and relied on
pytest's file-order guarantee -- `test_aaa_...` then `test_bbb_...`. That is a hidden
dependency on the absence of any shuffler; with pytest-randomly or xdist it fails
confusingly, pointing at a fixture that is working. So each test here runs its OWN
throwaway two-test session with `pytester`, whose conftest imports the real fixture from
`tests.conftest`, and asserts on that session's outcome. Order inside the throwaway
session is pytest's to guarantee; nothing here depends on the order this file runs in.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

#: The throwaway session's conftest: the REAL fixture, not a copy of it.
_CONFTEST = f'''
import sys
sys.path.insert(0, {str(REPO_ROOT)!r})
from tests.conftest import _isolate_global_matplotlib_state  # noqa: F401  (autouse)
'''

#: The pollution the real suite used to leak, then an assertion that it did not arrive.
_POLLUTE_THEN_ASSERT = '''
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def test_1_pollute():
    matplotlib.rcParams["font.sans-serif"] = ["Arial", "Helvetica", "DejaVu Sans"]
    plt.figure(); plt.figure()
    assert len(plt.get_fignums()) == 2

def test_2_nothing_survived():
    assert plt.get_fignums() == [], "a figure leaked across the test boundary"
    assert matplotlib.rcParams["font.sans-serif"][0] != "Arial", (
        "rcParams were restored to a polluted snapshot, not the pristine baseline"
    )
'''


def _run(pytester, conftest: str | None) -> "pytest.RunResult":
    if conftest is not None:
        pytester.makeconftest(conftest)
    pytester.makepyfile(test_iso=_POLLUTE_THEN_ASSERT)
    # The throwaway session's rootdir is pytester's tmp dir, so the repository's
    # pyproject addopts do NOT apply inside it -- only what is passed here does.
    # -p no:cacheprovider keeps it from writing a .pytest_cache into that tmp dir.
    return pytester.runpytest("-q", "-p", "no:cacheprovider")


def test_with_the_fixture_the_leak_does_not_reach_the_next_test(pytester):
    result = _run(pytester, _CONFTEST)
    result.assert_outcomes(passed=2)


def test_without_the_fixture_the_leak_does_reach_it(pytester):
    """The control that makes the test above mean something: same two tests, no
    fixture, and the second one fails on exactly the leak the fixture exists to stop."""
    result = _run(pytester, conftest=None)
    result.assert_outcomes(passed=1, failed=1)
    result.stdout.fnmatch_lines(["*a figure leaked across the test boundary*"])


def test_the_backend_chosen_by_one_test_survives_into_the_next(pytester):
    """Guards that the fixture leaves backend selection alone. It passes with and
    without the `_BACKEND_KEYS` exclusion -- verified -- because `RcParams.copy()`
    resolves the auto-backend sentinel, so restoring it is already a no-op for that key
    (#757, filed on the opposite assumption and closed as invalid). Kept because the
    property is worth holding whatever the resolution semantics do next."""
    pytester.makeconftest(_CONFTEST)
    pytester.makepyfile(test_backend='''
import matplotlib

def test_1_select_agg():
    matplotlib.use("Agg")
    assert matplotlib.get_backend().lower() == "agg"

def test_2_still_agg():
    assert matplotlib.get_backend().lower() == "agg", "the fixture undid matplotlib.use('Agg')"
''')
    pytester.runpytest("-q", "-p", "no:cacheprovider").assert_outcomes(passed=2)


def test_the_default_font_can_render_the_subscripts_this_project_uses():
    """The property the glyph failure was really about. Axis labels across this
    repository use (NH₄)₂SO₄ and CoCl₂; the font tests run under must have them.
    Order-independent by construction: it reads the pristine baseline, not live state."""
    import matplotlib
    from matplotlib.font_manager import findfont, FontProperties

    from tests.conftest import _PRISTINE_RCPARAMS

    family = _PRISTINE_RCPARAMS["font.sans-serif"][0]
    path = findfont(FontProperties(family=family))
    try:
        from fontTools.ttLib import TTFont
    except ImportError:  # fontTools is not a hard dependency of the suite
        pytest.skip("fontTools not installed")
    font = TTFont(path, fontNumber=0)
    has = any(ord("₄") in table.cmap for table in font["cmap"].tables)
    assert has, f"{family} ({path}) cannot render U+2084; figure labels would show tofu"
    assert matplotlib.rcParams["font.sans-serif"][0] == family  # and the live state agrees
