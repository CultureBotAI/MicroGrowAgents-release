"""Critical-tier signals and independent branch merges stay correct.

#1025 and #1268 shaped the list's checks. #1877 dropped bare issue numbers as a signal,
because nearly every module cites one. The tier's time budget is tested in
test_check_tier_time.py (#1886).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from scripts import build_critical_tier as tier


@pytest.fixture
def isolated_tier(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Give the real generator a small independent source tree and output list."""
    (tmp_path / "tests").mkdir()
    monkeypatch.setattr(tier, "REPO", tmp_path)
    monkeypatch.setattr(tier, "LIST_PATH", tmp_path / "tests/critical_modules.txt")
    monkeypatch.setattr(tier, "CURATED", {})
    return tmp_path


#: A signal that qualifies a module, for tests whose subject is not the signal itself.
QUALIFIES = "regression"


def write_module(root: Path, citation: str, filename: str = "test_example.py") -> None:
    """Write source text whose only selection signal is the supplied citation."""
    (root / "tests" / filename).write_text(
        f'"""{citation}"""\ndef test_example():\n    pass\n'
    )


@pytest.mark.parametrize("citation", ["#12", "#123", "#1000", "#12345"])
def test_bare_issue_numbers_no_longer_select_test_modules(
    isolated_tier: Path, citation: str,
) -> None:
    """#1877: nearly every module cites an issue, so the citation no longer discriminates."""
    write_module(isolated_tier, citation)
    assert tier.derive() == []


@pytest.mark.parametrize("citation", ["gap:lost_input", "REGRESSION", "regression"])
def test_existing_nonissue_signals_remain_supported(
    isolated_tier: Path, citation: str,
) -> None:
    write_module(isolated_tier, citation)
    assert tier.derive() == ["tests/test_example.py"]


@pytest.mark.parametrize("citation", ["Regression guard for the loader", "a ReGrEsSiOn", "non_regression"])
def test_the_word_qualifies_in_any_case(isolated_tier: Path, citation: str) -> None:
    """A docstring that opens with "Regression" names one as plainly as lower case does."""
    write_module(isolated_tier, citation)
    assert tier.derive() == ["tests/test_example.py"]


@pytest.mark.parametrize("citation", ["fits a LinearRegression", "a LogisticRegression model"])
def test_a_camelcase_statistics_name_does_not_qualify(isolated_tier: Path, citation: str) -> None:
    write_module(isolated_tier, citation)
    assert tier.derive() == []


@pytest.mark.parametrize("citation", ["#1", "#123word", "#1000word", "ordinary prose"])
def test_nonqualifying_citations_stay_excluded(isolated_tier: Path, citation: str) -> None:
    write_module(isolated_tier, citation)
    assert tier.derive() == []


def test_a_module_named_like_pytests_other_pattern_can_qualify(isolated_tier: Path) -> None:
    """pytest also collects *_test.py, and the PR selector treats it as a test module (#1890)."""
    write_module(isolated_tier, QUALIFIES, "example_test.py")
    assert tier.derive() == ["tests/example_test.py"]


@pytest.mark.parametrize("filename", ["helper.py", "test_example.bak.py"])
def test_nontest_and_backup_modules_stay_excluded(
    isolated_tier: Path, filename: str,
) -> None:
    write_module(isolated_tier, QUALIFIES, filename)
    assert tier.derive() == []


def test_citation_without_test_function_stays_excluded(isolated_tier: Path) -> None:
    (isolated_tier / "tests/test_example.py").write_text(f'"""{QUALIFIES}"""\n')
    assert tier.derive() == []


def test_check_reports_missing_qualifying_module(
    isolated_tier: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    tier.LIST_PATH.write_text(tier.render())
    previous_bytes = tier.LIST_PATH.read_bytes()
    write_module(isolated_tier, QUALIFIES)
    monkeypatch.setattr(sys, "argv", ["build_critical_tier", "--check"])

    assert tier.main() == 1
    assert "+ tests/test_example.py" in capsys.readouterr().out
    assert tier.LIST_PATH.read_bytes() == previous_bytes


def test_regenerated_list_passes_read_only_check(
    isolated_tier: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_module(isolated_tier, QUALIFIES)
    monkeypatch.setattr(sys, "argv", ["build_critical_tier"])
    assert tier.main() == 0
    assert tier.read_list() == ["tests/test_example.py"]
    before = (tier.LIST_PATH.read_bytes(), tier.LIST_PATH.stat().st_mtime_ns)

    monkeypatch.setattr(sys, "argv", ["build_critical_tier", "--check"])
    assert tier.main() == 0
    assert (tier.LIST_PATH.read_bytes(), tier.LIST_PATH.stat().st_mtime_ns) == before


def test_independently_generated_lists_merge_without_stale_metadata(
    isolated_tier: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real three-way merge must pass when both branches add qualifying modules."""
    for name in ("alpha", "middle", "zulu"):
        write_module(isolated_tier, QUALIFIES, f"test_{name}.py")
    base = isolated_tier / "base.txt"
    ours = isolated_tier / "ours.txt"
    theirs = isolated_tier / "theirs.txt"
    base.write_text(tier.render())

    write_module(isolated_tier, QUALIFIES, "test_beta.py")
    ours.write_text(tier.render())
    (isolated_tier / "tests/test_beta.py").unlink()
    write_module(isolated_tier, QUALIFIES, "test_whiskey.py")
    theirs.write_text(tier.render())

    merged = subprocess.run(
        ["git", "merge-file", "-p", str(ours), str(base), str(theirs)],
        check=True, capture_output=True, text=True,
    )
    write_module(isolated_tier, QUALIFIES, "test_beta.py")
    tier.LIST_PATH.write_text(merged.stdout)
    assert tier.read_list() == [
        f"tests/test_{name}.py" for name in ("alpha", "beta", "middle", "whiskey", "zulu")
    ]
    before = (tier.LIST_PATH.read_bytes(), tier.LIST_PATH.stat().st_mtime_ns)
    monkeypatch.setattr(sys, "argv", ["build_critical_tier", "--check"])

    assert tier.main() == 0
    assert (tier.LIST_PATH.read_bytes(), tier.LIST_PATH.stat().st_mtime_ns) == before


@pytest.mark.parametrize("change", ["missing", "extra", "duplicate", "header"])
def test_check_still_refuses_list_drift_without_rewriting(
    isolated_tier: Path, monkeypatch: pytest.MonkeyPatch, change: str,
) -> None:
    """Removing redundant counts must not loosen exact list validation (#1268)."""
    write_module(isolated_tier, QUALIFIES)
    expected = tier.render()
    changed = {
        "missing": expected.replace("tests/test_example.py\n", ""),
        "extra": expected + "tests/test_unselected.py\n",
        "duplicate": expected + "tests/test_example.py\n",
        "header": expected.replace("# GENERATED", "# changed GENERATED", 1),
    }[change]
    tier.LIST_PATH.write_text(changed)
    before = (tier.LIST_PATH.read_bytes(), tier.LIST_PATH.stat().st_mtime_ns)
    monkeypatch.setattr(sys, "argv", ["build_critical_tier", "--check"])

    assert tier.main() == 1
    assert (tier.LIST_PATH.read_bytes(), tier.LIST_PATH.stat().st_mtime_ns) == before
