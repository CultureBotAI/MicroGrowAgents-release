"""The gate that blocks NEW type errors — and proof it can fail.

A baseline gate has two failure modes that matter, and only one is obvious:

1. **It misses a new error.** The obvious one, and the easy one to test.
2. **It passes because the checker never ran.** If mypy crashes, or its output stops
   matching the parser, an unguarded implementation sees zero errors, concludes nothing is
   new, and reports success. That is strictly worse than no gate, because it is a green
   tick over an unchecked tree. The first version of this script had exactly that hole.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_mypy_baseline as mb  # noqa: E402


def _result(stdout: str, returncode: int = 1) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout,
                                       stderr="")


ONE_ERROR = 'src/a.py:1: error: Bad thing  [assignment]\nFound 1 error in 1 file\n'


def test_signatures_ignore_line_numbers():
    """Editing above an error must not manufacture a new one."""
    a = mb.signatures('src/a.py:10: error: Bad thing  [assignment]')
    b = mb.signatures('src/a.py:99: error: Bad thing  [assignment]')
    assert a == b == ['src/a.py [assignment] Bad thing']


def test_signatures_distinguish_file_code_and_message():
    out = mb.signatures(
        'src/a.py:1: error: X  [assignment]\n'
        'src/b.py:1: error: X  [assignment]\n'
        'src/a.py:1: error: X  [arg-type]\n'
        'src/a.py:1: error: Y  [assignment]\n')
    assert len(set(out)) == 4


def test_repeated_identical_errors_are_counted_not_collapsed():
    """Two of the same error in one file is not the same as one."""
    out = mb.signatures('src/a.py:1: error: X  [assignment]\n'
                        'src/a.py:5: error: X  [assignment]\n')
    assert len(out) == 2


def test_a_new_error_fails(monkeypatch, tmp_path):
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        ONE_ERROR + 'src/c.py:2: error: New thing  [arg-type]\n')])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1


def test_the_baselined_error_alone_passes(monkeypatch, tmp_path):
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(ONE_ERROR)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 0


def test_a_crashed_mypy_fails_rather_than_reporting_success(monkeypatch, tmp_path):
    """The hole this test exists for: no output must never read as 'nothing is wrong'."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result("", returncode=2)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1


def test_unparseable_output_fails_rather_than_reporting_success(monkeypatch, tmp_path):
    """If mypy's format changes, the parser silently matching nothing must not pass."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result("mypy said something else\n")])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1


def test_a_genuinely_clean_tree_passes(monkeypatch, tmp_path):
    """Zero errors with a zero baseline is success, not a suspected crash."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy",
                        lambda: [_result("Success: no issues found in 1 source file\n", 0)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 0


def test_mypy_exiting_clean_having_checked_NOTHING_fails(monkeypatch, tmp_path):
    """The second fail-open path, missed by the first fix.

    `check_ran` originally only guarded exit-1-with-no-errors. But mypy exits **0** when it
    finds nothing to check — a mistyped target, a moved package, a bad config — and zero
    errors against a 35-entry baseline then reads as "all 35 were fixed", exit 0. Success
    must be evidenced by a count of files actually examined, not merely by the absence of
    complaints.
    """
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result("", returncode=0)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1


def test_mypy_reporting_zero_source_files_fails(monkeypatch, tmp_path):
    """`Success: no issues found in 0 source files` is not success."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy",
                        lambda: [_result("Success: no issues found in 0 source files\n", 0)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1


def test_genuinely_fixing_every_baselined_error_still_passes(monkeypatch, tmp_path):
    """The guard must not punish real success — mypy checked files and found nothing."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy",
                        lambda: [_result("Success: no issues found in 812 source files\n", 0)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 0


def test_update_refuses_to_grow_the_baseline(monkeypatch, tmp_path):
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        ONE_ERROR + 'src/c.py:2: error: New thing  [arg-type]\n')])
    monkeypatch.setattr(sys, "argv", ["x", "--update"])
    assert mb.main() == 1
    assert "New thing" not in baseline.read_text()


def test_update_refuses_a_swap_that_keeps_the_count_the_same(monkeypatch, tmp_path):
    """Fixing one old error while adding one new one must not launder the new one in.

    The first version guarded on `len(current) > len(baseline)`, which a one-for-one swap
    slips straight through — the count is identical and the regression gets recorded as
    accepted debt. Counting is not the property; the SET of signatures is.
    """
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/old.py [assignment] Old debt\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        'src/new.py:1: error: New regression  [arg-type]\nFound 1 error in 1 file\n')])
    monkeypatch.setattr(sys, "argv", ["x", "--update"])
    assert mb.main() == 1
    assert "New regression" not in baseline.read_text()


def test_update_refuses_when_more_are_fixed_than_introduced(monkeypatch, tmp_path):
    """Net-negative count still must not smuggle in a new signature."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] A\nsrc/b.py [assignment] B\n"
                        "src/c.py [assignment] C\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        'src/a.py:1: error: A  [assignment]\n'
        'src/new.py:1: error: Sneaky  [arg-type]\nFound 2 errors in 2 files\n')])
    monkeypatch.setattr(sys, "argv", ["x", "--update"])
    assert mb.main() == 1
    assert "Sneaky" not in baseline.read_text()


def test_update_refuses_even_when_the_baseline_is_empty(monkeypatch, tmp_path):
    """The guard was `if added and baseline` — disabled exactly when it was needed.

    With an empty or missing baseline every error is "added", so `--update` recorded
    whatever it found. Reachable after the documented zero-debt transition: shrink the
    baseline to comments, introduce an error before the gate is removed, and a second
    `--update` launders it back in against a passing suite.
    """
    baseline = tmp_path / "b.txt"
    baseline.write_text("# only comments\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        'src/x.py:1: error: Regression  [arg-type]\nFound 1 error in 1 file\n')])
    monkeypatch.setattr(sys, "argv", ["x", "--update"])
    assert mb.main() == 1
    assert "Regression" not in baseline.read_text()


def test_update_refuses_when_the_baseline_file_is_missing(monkeypatch, tmp_path):
    baseline = tmp_path / "does_not_exist.txt"
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        'src/x.py:1: error: Regression  [arg-type]\nFound 1 error in 1 file\n')])
    monkeypatch.setattr(sys, "argv", ["x", "--update"])
    assert mb.main() == 1
    assert not baseline.exists()


def test_bootstrap_is_the_only_way_to_add_and_it_is_explicit(monkeypatch, tmp_path):
    """Creating a baseline must still be possible — but never as a side effect."""
    baseline = tmp_path / "b.txt"
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(
        'src/x.py:1: error: Pre-existing  [arg-type]\nFound 1 error in 1 file\n')])
    monkeypatch.setattr(sys, "argv", ["x", "--bootstrap"])
    assert mb.main() == 0
    assert "Pre-existing" in baseline.read_text()


def test_update_banks_progress(monkeypatch, tmp_path):
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\nsrc/c.py [arg-type] Gone\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(ONE_ERROR)])
    monkeypatch.setattr(sys, "argv", ["x", "--update"])
    assert mb.main() == 0
    assert "Gone" not in baseline.read_text()


@pytest.mark.parametrize("path", ["docs/mypy_tests_baseline.txt"])
def test_the_committed_baseline_is_parseable(path):
    """A baseline that no longer parses would silently tolerate everything."""
    lines = [ln.strip() for ln in (REPO_ROOT / path).read_text().splitlines()
             if ln.strip() and not ln.startswith("#")]
    assert lines, "baseline is empty — if the debt is paid, remove the gate instead"
    for ln in lines:
        assert " [" in ln and "] " in ln, f"unparseable baseline entry: {ln}"


def test_run_mypy_forces_uncolored_output():
    """The parser reads plain text; the invocation must guarantee it gets plain text.

    Issue #320: under a shell exporting FORCE_COLOR (any CI or wrapper that wants
    pretty logs), mypy colorizes even piped output. Every error line then carries
    ANSI codes, the regex matches nothing, and the gate REFUSES to report — the
    correct fail-closed response, but to a condition the gate should never be in.
    Force plainness at the source instead of hoping about the environment.
    """
    for cmd in mb.MYPY_CMDS:
        assert "--no-color-output" in cmd, cmd


def test_the_focused_baseline_checker_covers_tests_only():
    """Source and maintained scripts are owned by check_mypy_scopes (#607)."""
    assert len(mb.MYPY_CMDS) == 1
    command = mb.MYPY_CMDS[0]
    assert "tests" in command
    assert "src" not in command and "scripts" not in command


@pytest.mark.parametrize("var", ["FORCE_COLOR", "MYPY_FORCE_COLOR"])
def test_run_mypy_env_strips_color_forcers(var):
    """`--no-color-output` in argv AND a scrubbed env — mypy's env vars can win over
    flags depending on version, so the invocation must not leak the caller's."""
    env = mb.mypy_env({var: "3", "PATH": "/usr/bin"})
    assert var not in env
    assert env["PATH"] == "/usr/bin"
    assert env["NO_COLOR"] == "1"


def test_run_mypy_invocation_actually_uses_the_hardened_cmd_and_env(monkeypatch):
    """Pin the INVOCATION, not just the helpers (#322).

    MYPY_CMD and mypy_env being correct proves nothing if run_mypy stops using
    them — an inlined subprocess.run would keep every helper test green while
    the gate is again unreadable under a FORCE_COLOR shell (#320).
    """
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((list(cmd), kwargs.get("env")))
        return _result("Success: no issues found in 1 source file\n", 0)

    monkeypatch.setattr(mb.subprocess, "run", fake_run)
    monkeypatch.setenv("FORCE_COLOR", "3")
    mb.run_mypy()
    assert [cmd for cmd, _ in calls] == [list(c) for c in mb.MYPY_CMDS]
    for cmd, env in calls:
        assert env is not None, "run_mypy passed no env — caller's FORCE_COLOR leaks"
        assert "FORCE_COLOR" not in env
        assert env["NO_COLOR"] == "1"


def test_a_broken_second_run_refuses_rather_than_reporting_partial_success(
    monkeypatch, tmp_path, capsys
):
    """Every invocation must be evidenced; one green run is not a green gate.

    With scripts/ checked as its own invocation (#324), a crash there while
    src+tests pass would otherwise read as 'nothing new' — a green tick over an
    unchecked tree, the exact fail-open hole check_ran exists to close.
    """
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "MYPY_CMDS", (("mypy", "tests"), ("mypy", "scripts")))
    monkeypatch.setattr(mb, "run_mypy",
                        lambda: [_result(ONE_ERROR), _result("", returncode=2)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1
    assert "REFUSING" in capsys.readouterr().out


def test_a_signature_reported_by_both_runs_is_one_error_not_two(monkeypatch, tmp_path):
    """#352: merge runs with per-signature MAX, never sum.

    A scripts/ file imported by tests via `from scripts.X import ...` is analyzed
    by BOTH invocations. Summing would couple the baseline to the test import
    graph: adding one import turns X's baselined errors into 'NEW', the gate
    false-fails, --update refuses, and the only escape a developer finds is
    --bootstrap — the one operation that can launder real regressions.
    """
    baseline = tmp_path / "b.txt"
    baseline.write_text("scripts/x.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "MYPY_CMDS", (("mypy", "tests"), ("mypy", "scripts")))
    both = 'scripts/x.py:1: error: Bad thing  [assignment]\nFound 1 error in 1 file\n'
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(both), _result(both)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 0


def test_genuine_within_run_repeats_are_still_counted(monkeypatch, tmp_path):
    """The dedupe must not collapse two real occurrences inside ONE run."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] X\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    twice = ('src/a.py:1: error: X  [assignment]\n'
             'src/a.py:9: error: X  [assignment]\nFound 2 errors in 1 file\n')
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(twice)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1, "two occurrences against a baseline of one is a NEW error"


def test_bootstrap_refuses_over_a_nonempty_baseline_without_force(monkeypatch, tmp_path, capsys):
    """#354: '--bootstrap is one-time' must be enforced, not asserted.

    Re-bootstrapping over live debt re-admits every current error wholesale —
    the laundering vector --update exists to prevent. A deliberate re-admission
    (new tree, changed merge semantics) says so explicitly with --force.
    """
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Old debt\n")
    monkeypatch.setattr(mb, "BASELINE", baseline)
    monkeypatch.setattr(mb, "run_mypy", lambda: [_result(ONE_ERROR)])
    monkeypatch.setattr(sys, "argv", ["x", "--bootstrap"])
    assert mb.main() == 1
    assert "REFUSING" in capsys.readouterr().out
    assert "Old debt" in baseline.read_text(), "a refused bootstrap must not write"

    monkeypatch.setattr(sys, "argv", ["x", "--bootstrap", "--force"])
    assert mb.main() == 0
    assert "Bad thing" in baseline.read_text()


def test_refusal_names_the_invocation_that_refused(monkeypatch, tmp_path, capsys):
    """#353: 'mypy examined 0 source files' must say WHICH target set is broken."""
    baseline = tmp_path / "b.txt"
    baseline.write_text("src/a.py [assignment] Bad thing\n")
    monkeypatch.setattr(mb, "MYPY_CMDS", (("mypy", "tests"), ("mypy", "scripts")))
    monkeypatch.setattr(mb, "run_mypy",
                        lambda: [_result(ONE_ERROR), _result("", returncode=2)])
    monkeypatch.setattr(sys, "argv", ["x"])
    assert mb.main() == 1
    out = capsys.readouterr().out
    assert "scripts" in out, f"the refusal must identify the failing invocation: {out}"
