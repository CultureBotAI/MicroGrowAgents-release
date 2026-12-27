"""Derive the CRITICAL test tier, and check the committed list still matches (#216).

WHAT MAKES A MODULE CRITICAL. Not a judgement call, and deliberately not a hand-picked
list: a module is critical if it **names a regression or cites a gap** (`gap:<id>`). Those
are the tests that exist because something actually broke here, so they are the ones whose
silence is worth trusting on every pull request.

A BARE ISSUE NUMBER NO LONGER QUALIFIES (#1877). It did until 2026-12-02, and nearly every
module here cites one, so the tier grew from 35 modules on 2026-08-04 to 373 of 473 modules:
7,605 of the 9,233 tests in nightly run 46790712107 and 89% of its test time. Pull requests
were running almost the full suite. `--check` proves the list matches its rule, not that the
rule still picks a few minutes of tests, so the nightly run also measures the tier's time
and files an issue when it passes a budget (`scripts/check_tier_time.py`, #1886).

Measured 2026-08-05: 33 modules, 673 tests, ~123 s — against 2708 tests and ~340 s for the
full suite. Measured 2026-12-02 from nightly run 46790712107 (#1877): 120 modules (97 by the
rule, 23 curated in), about 2,600 tests, ~200 s — against 9,233 tests and ~1,358 s for the
full suite. Per-module times leave out collection, so a real run takes somewhat longer.

Pull requests also run what `scripts/select_pr_tests.py` picks from their diff: the test
modules they change, the modules that name a file they change, and the modules that reach
one through imports (#1882). So an edit to a script alone still runs the test that names it
(#1563) without that test joining the tier.

CURATED ADDITIONS exist because the rule is a proxy, not a definition. A module that
guards a manuscript-critical invariant, or scans the whole tree for a repository-wide
policy, but never names a regression or a gap would otherwise fall out. A pull request's
diff cannot select a whole-tree check by name, since a change anywhere can break it.
Each addition names its reason; there is no unexplained entry.

WHY THIS IS GENERATED RATHER THAN MAINTAINED. A hand-kept list rots silently: an entry
whose file is renamed simply stops matching, and nothing says so — the same failure as a
stale `--ignore` (#216) or an inert data gate (#215). `--check` re-derives and compares, so
the list cannot drift from its own rule without failing.

WHAT THIS TIER IS NOT. It is not the full suite and must not be described as one. The
nightly workflow runs everything; this runs on pull requests. #215 is the standing evidence
for why the difference matters: a module that ran nowhere hid a real defect (#232) for
months, so "tests we chose not to run" is a category that needs an owner and a schedule,
not merely a rationale.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LIST_PATH = REPO / "tests" / "critical_modules.txt"

#: A module naming either of these is guarding something that once went wrong. A bare
#: issue number is not enough (#1877): nearly every module cites one. The word counts in
#: any case, so a docstring that opens with "Regression" qualifies, but not inside a longer
#: CamelCase name: a statistics class such as LinearRegression does not.
_CITES = re.compile(r"gap:[a-z0-9_]+|(?<![A-Za-z])regression", re.IGNORECASE)
_HAS_TEST = re.compile(r"^\s*(?:async )?def test_", re.M)

#: Modules the rule misses, each with the reason it belongs anyway.
CURATED: dict[str, str] = {
    "tests/test_sha_anchors.py": (
        "scans every maintained document and gap record for quoted hashes, and hashes "
        "the tracked files they name (#2246, #2311)"
    ),
    "tests/test_operator_role_attribution_2083.py": (
        "scans every maintained Markdown document for the bench operator's name (#2083)"
    ),
    "tests/test_organism_workspace.py": (
        "guards organism/program ownership, private results and protected legacy directories"
    ),
    "tests/test_projects.py": (
        "guards isolated organism inputs, numerical designs, optional adapters and the packaged CLI"
    ),
    "tests/test_project_contracts.py": (
        "guards evidence admission, case integrity and observed-response membership"
    ),
    "tests/test_output_validation.py": (
        "validates the shape of every published analysis output; a break here reaches "
        "the manuscript's tables without any intermediate check catching it"
    ),
    # Whole-tree policy checks (#1877): a change anywhere can break them, and none is a
    # separate workflow step, so a pull request's diff cannot select them by name.
    "tests/test_exception_policy.py": (
        "scans every source module for a new silent broad fallback (#606)"
    ),
    "tests/test_agent_inventory_726.py": (
        "checks the committed agent inventory against every agent class; a new agent "
        "breaks it without being named in it (#726)"
    ),
    "tests/test_no_backup_files.py": (
        "refuses editor and tool backup files anywhere in the code trees (#221)"
    ),
    "tests/test_no_service_account_address_1602.py": (
        "refuses a Google service-account address in any tracked file (#1602)"
    ),
    "tests/test_scripts/test_clean_tree_art_and_round3_residue_1677.py": (
        "keeps the hash of an ART file that does not ship out of every public-tree file "
        "but the ones the registry records (#1677)"
    ),
    "tests/test_slow_marker_policy.py": (
        "checks every slow-marked test in the suite against the rule that lets it leave the "
        "default run"
    ),
    # Found by recording which modules list the repository's own folders while they run
    # (scripts/adhoc/census_tree_scans_1877.py), after text searches had missed them (#1893).
    "tests/test_release_consistency_gates.py": (
        "checks release-facing statements and refuses tracked session prompts and handoffs anywhere (#723, #1528)"
    ),
    "tests/test_replicate_inclusion_rule_719.py": (
        "refuses a caller anywhere in scripts/ or src/ that turns outlier removal on (#719)"
    ),
    "tests/skills/test_skill_framework.py": (
        "checks every skill module against the framework's required declarations"
    ),
    "tests/test_skill_count.py": (
        "counts every registered skill and refuses duplicate names"
    ),
    "tests/test_doc_counts.py": (
        "compares the documents' release counts with the skills in the code (#27)"
    ),
    "tests/test_architecture_taxonomy.py": (
        "compares the architecture taxonomy with every agent and skill in the code"
    ),
    "tests/test_agent_guidance.py": (
        "checks every tracked instruction file and symlink against the canonical guide (#602)"
    ),
    "tests/test_agent_smoke.py": (
        "constructs every agent class"
    ),
    "tests/test_data_gates.py": (
        "checks the data gates against every test module (#215)"
    ),
    "tests/test_slow_modules_list.py": (
        "checks the slow and critical lists against every test module (#216)"
    ),
    "tests/test_scripts/test_build_public_clean_tree_20261116.py": (
        "plans the public clean tree from the real tracked files"
    ),
    "tests/test_scripts/test_clean_tree_home_path_masking_1732.py": (
        "checks the public tree's home-path masking against the real tracked files (#1732)"
    ),
    "tests/test_scripts/test_clean_tree_drive_withholding_1602.py": (
        "checks that the public tree withholds private Drive IDs in the real tracked files (#1602)"
    ),
    "tests/test_scripts/test_clean_tree_round2_builder_view_1756.py": (
        "builds the public tree's Round-2 view from the real tracked files (#1756)"
    ),
    "tests/test_repository_addresses_2362.py": (
        "checks the repository address in every tracked file: issue, pull-request and commit "
        "links name the development repository, links to shipped files the public one (#2362)"
    ),
}


def derive() -> list[str]:
    """Every test module (test_*.py or *_test.py) that names a regression or cites a gap."""
    found = []
    for path in sorted(REPO.glob("tests/**/*.py")):
        if not (path.name.startswith("test_") or path.stem.endswith("_test")) or ".bak" in path.name:
            continue
        text = path.read_text(errors="replace")
        if _HAS_TEST.search(text) and _CITES.search(text):
            found.append(str(path.relative_to(REPO)))
    return found


def render() -> str:
    """The list file exactly as it should appear on disk."""
    derived = derive()
    curated = [p for p in CURATED if p not in derived]
    # Report counts in CLI output, not this mergeable list (#1268). Independent
    # branches can add modules cleanly while retaining the same stale header count.
    lines = [
        "# GENERATED by scripts/build_critical_tier.py -- do not edit by hand.",
        "# Regenerate with `just critical-tier`; verify with `just check-critical-tier`.",
        "#",
        "# A module is CRITICAL if it names a regression or cites a gap -- i.e. it exists",
        "# because something actually broke. Those are the tests worth running on every",
        "# pull request. A bare issue number does not qualify (#1877). The nightly",
        "# workflow runs the FULL suite; this is not it.",
        "",
        "# --- derived: names a regression or cites a gap ---",
        *derived,
    ]
    if curated:
        lines += ["", "# --- curated: the rule misses these, reason given ---"]
        for path in curated:
            lines += [f"# {CURATED[path]}", path]
    return "\n".join(lines) + "\n"


def read_list() -> list[str]:
    """The committed modules, comments and blanks stripped."""
    if not LIST_PATH.exists():
        return []
    return [
        ln.strip()
        for ln in LIST_PATH.read_text().splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--check",
        action="store_true",
        help="compare the committed list against a fresh derivation; write nothing",
    )
    args = ap.parse_args()

    expected = render()
    count = len([ln for ln in expected.splitlines() if ln and not ln.startswith("#")])

    if not args.check:
        LIST_PATH.write_text(expected)
        print(f"  wrote {LIST_PATH.relative_to(REPO)} — {count} module(s)")
        return 0

    actual = LIST_PATH.read_text() if LIST_PATH.exists() else None
    if actual == expected:
        print(f"  critical tier is current — {len(read_list())} module(s).")
        return 0

    if actual is None:
        print(f"  ✗ {LIST_PATH.relative_to(REPO)} is MISSING. Run `just critical-tier`.")
        return 1

    now, then = set(read_list()), set()
    for ln in expected.splitlines():
        if ln.strip() and not ln.strip().startswith("#"):
            then.add(ln.strip())
    print("  ✗ the critical tier list no longer matches its own rule:\n")
    for path in sorted(then - now):
        print(f"    + {path}  (now names a regression or cites a gap, or was curated in)")
    for path in sorted(now - then):
        print(f"    - {path}  (no longer qualifies, or was renamed/deleted)")
    print("\n  Run `just critical-tier` to regenerate.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
