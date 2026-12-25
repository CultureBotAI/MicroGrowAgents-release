"""The `just quick` exclusion list must stay real (#216).

`tests/slow_modules.txt` is consumed as a list of `--ignore=` paths. pytest does not
complain about `--ignore` for a path that does not exist, so a renamed or deleted module
leaves an entry that silently does nothing: the tier gets slower, coverage of the quick
run changes, and no failure ever says so.

That is the same failure mode as a gate that cannot fail — the command still reports
success, so nobody looks.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LIST_PATH = REPO / "tests" / "slow_modules.txt"


def read_slow_modules() -> list[str]:
    """The excluded paths, comments and blanks stripped."""
    lines = LIST_PATH.read_text().splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


def test_the_list_is_not_empty() -> None:
    """An empty list would make `just quick` identical to `just test` and just as slow."""
    assert read_slow_modules(), "slow_modules.txt lists nothing — quick would run everything"


def test_every_excluded_module_exists() -> None:
    """A stale entry is an --ignore that silently matches nothing."""
    missing = [p for p in read_slow_modules() if not (REPO / p).exists()]
    assert not missing, (
        f"slow_modules.txt names {len(missing)} path(s) that no longer exist: {missing}. "
        "pytest accepts --ignore for a missing path without complaint, so these are inert "
        "and the quick tier is quietly running more than it says."
    )


def test_entries_are_test_modules() -> None:
    """Guard against a directory or a stray glob creeping in.

    `--ignore` accepts directories, but this list is documented as modules and the
    staleness check above assumes files; letting a directory in would make the two
    disagree about what the list means.
    """
    bad = [p for p in read_slow_modules() if not p.endswith(".py")]
    assert not bad, f"non-module entries in slow_modules.txt: {bad}"


def test_no_duplicates() -> None:
    entries = read_slow_modules()
    dupes = sorted({p for p in entries if entries.count(p) > 1})
    assert not dupes, f"duplicated entries in slow_modules.txt: {dupes}"


# --------------------------------------------------------------------------
# #216 — the CRITICAL tier list must match its own derivation rule
# --------------------------------------------------------------------------


def test_critical_tier_list_matches_its_rule() -> None:
    """The committed critical tier must equal a fresh derivation.

    This list decides what runs on every pull request, so a stale entry is not cosmetic:
    a renamed module silently drops out of PR coverage and nothing says so. That is the
    same failure as an inert `--ignore` above, or the directory gate that let #232 hide.

    Regenerate with `just critical-tier`.
    """
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "scripts/build_critical_tier.py", "--check"],
        cwd=REPO, capture_output=True, text=True,
    )
    assert result.returncode == 0, (
        f"tests/critical_modules.txt is out of date.\n{result.stdout}\n{result.stderr}"
    )


def test_critical_tier_is_not_empty_and_names_real_modules() -> None:
    """An empty or stale tier would make PR CI green while testing almost nothing."""
    entries = [
        ln.strip()
        for ln in (REPO / "tests" / "critical_modules.txt").read_text().splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    assert len(entries) >= 20, f"critical tier has only {len(entries)} modules — suspiciously few"
    missing = [p for p in entries if not (REPO / p).exists()]
    assert not missing, f"critical tier names modules that do not exist: {missing}"
