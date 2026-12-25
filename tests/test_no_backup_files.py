"""No editor/tool backup files (``*.py.bak``/``.orig``/``.rej``) in the code trees (#221).

103 ``.py.bak`` files accumulated under ``tests/`` (plus one under ``src/``).
They never affected pytest collection, but they polluted every ``grep``/``rg``
across the tree — several were near-duplicates of live test files, so a search
hit in a ``.bak`` read as real until you checked the path. Before deletion,
every file was compared against its live counterpart at the test-function and
assert-line granularity: zero bak-only test functions or classes anywhere, and
the six files with bak-only assert lines were all SUPERSEDED wording
(deliberate rewordings, ``== True`` style migrations, an output-filename
change, a count deliberately relaxed to ``>=``, one retired phrasing), not
lost coverage — so nothing was ported. All 104 were git-tracked; history
recovers any of them. (An earlier draft of this docstring claimed 13 were
untracked — a counting error from an unglobbed ``git ls-files`` pattern,
caught by the #334 review: #336.)

``.gitignore`` keeps new backup files from being committed, but an ignored
file is also invisible to ``git status`` — only this test fails loudly. The
scan therefore covers every tree holding Python sources, including the repo
root, and the sibling extensions the local tooling actually produces
(``.tsv.orig`` files exist under ``data/`` today), not just the one that had
already accumulated (#338).
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

TREES = ("tests", "src", "scripts", "examples", "MicroGrowAgents")
PATTERNS = ("*.py.bak", "*.py.orig", "*.py.rej")


def test_no_python_backup_files_in_code_trees() -> None:
    stale = [
        p.relative_to(REPO_ROOT).as_posix()
        for pattern in PATTERNS
        for tree in TREES
        if (REPO_ROOT / tree).exists()
        for p in (REPO_ROOT / tree).rglob(pattern)
    ] + [
        p.relative_to(REPO_ROOT).as_posix()
        for pattern in PATTERNS
        for p in REPO_ROOT.glob(pattern)  # repo root, non-recursive (run.py lives here)
    ]
    assert not stale, (
        f"{len(stale)} backup file(s) — delete them; git history is the recovery path "
        f"for anything that was tracked (#221): {stale[:10]}"
    )
