#!/usr/bin/env python3
"""Check that each refusal test of the record stripper fails when its guard is turned off.

Purpose: #1805 added two forms to the clean-tree builder's record stripping (an activity
statement, a YAML list item) and a refusal for each unsafe case. A refusal test proves
something only if it fails without the guard. For each guard this script replaces one
snippet of the builder with a disabled form, runs the tests that cover the guard, and
restores the file. A guard passes the check when every one of its tests fails.

Inputs: scripts/adhoc/build_public_clean_tree_20261116.py and
tests/test_scripts/test_clean_tree_activity_and_yaml_stripping_1805.py in this checkout.
The builder is changed in place while a guard is checked and restored after each one, also
on an error. Run it on a clean working copy of the builder.

Output: one line per guard on standard output, then a total. Exit 1 if any test still
passes with its guard off, or if a snippet is not found exactly once.

Usage: uv run python scripts/adhoc/check_stripper_guards_off_1805_20261125.py

Serves: #1805.
Date: 2026-11-25.
"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER = REPO_ROOT / "scripts/adhoc/build_public_clean_tree_20261116.py"
TESTS = "tests/test_scripts/test_clean_tree_activity_and_yaml_stripping_1805.py"

ACTIVITY = "test_an_activity_removal_that_is_not_clean_is_refused"
REMAINS = "test_an_identifier_that_remains_as_a_whole_token_is_refused"
RULE = "test_a_rule_with_a_bad_yaml_list_is_refused"

#: (guard, snippet in the builder, its disabled form, the tests that cover the guard)
GUARDS: list[tuple[str, str, str, list[str]]] = [
    (
        "source: a removed identifier remains as a value (generated_by=, asserted_by)",
        '    if remaining:\n        raise ValueError(f"{remaining} identifier(s) of a removed record remains as a value in',
        '    if False:\n        raise ValueError(f"{remaining} identifier(s) of a removed record remains as a value in',
        [f"{ACTIVITY}[generated_by]", f"{ACTIVITY}[asserted_by]"],
    ),
    (
        "source: an activity statement shares its line",
        'if before.strip() or after.strip() not in ("", ","):',
        "if False:",
        [f"{ACTIVITY}[shared_line]"],
    ),
    (
        "source: a comment names a removed activity",
        "    if naming:\n",
        "    if False:\n",
        [f"{ACTIVITY}[comment]"],
    ),
    (
        "source: the stripped source does not parse (the parse is part of the remaining-value check)",
        "    remaining = sum(1 for node in ast.walk(ast.parse(stripped)) if named(node))\n",
        "    remaining = 0\n",
        ["test_an_activity_removal_that_leaves_source_that_does_not_parse_is_refused"],
    ),
    (
        "YAML: the source does not parse",
        'raise ValueError(f"{path}: the source does not parse as YAML") from error',
        "raise",
        ["test_a_source_that_does_not_parse_is_refused"],
    ),
    (
        "YAML: the stripped text does not parse",
        'raise ValueError(f"{path}: the stripped text does not parse as YAML") from error',
        "raise",
        ["test_stripped_text_that_does_not_parse_is_refused"],
    ),
    (
        "YAML: an identifier remains as a scalar of its own",
        '    if remaining:\n        raise ValueError(f"{path}: {remaining} identifier(s)',
        '    if False:\n        raise ValueError(f"{path}: {remaining} identifier(s)',
        [f"{REMAINS}[{case}]" for case in ("inline_flow_list", "mapping_value", "own_gap_id", "mapping_key",
                                           "item_with_comment", "nested_item")],
    ),
    (
        "YAML: a list is left empty",
        "    if emptied:\n",
        "    if False:\n",
        ["test_a_list_left_empty_is_refused[list_under_a_key]", "test_a_list_left_empty_is_refused[whole_file]"],
    ),
    (
        "YAML: the parsed result differs by more than the removed items",
        "    if after != expected:\n",
        "    if False:\n",
        ["test_a_change_beyond_the_removed_items_is_refused[block_scalar]",
         "test_a_change_beyond_the_removed_items_is_refused[quoted_scalar]"],
    ),
    (
        "rule: removed is not a positive integer",
        '        if not _positive(entry.get("removed")):\n            raise ValueError(f"record_stripping.yaml_lists',
        '        if False:\n            raise ValueError(f"record_stripping.yaml_lists',
        [f"{RULE}[{case}]" for case in ("removed_zero", "removed_bool", "removed_text", "removed_missing")],
    ),
    (
        "rule: a path is listed twice",
        "    if len(set(list_paths)) != len(list_paths):\n",
        "    if False:\n",
        [f"{RULE}[listed_twice]"],
    ),
    (
        "rule: a path is absent from the tree or is a symlink (the YAML paths join the checked paths)",
        '    named_paths = [rule.get("path"), records.get("source"), *pins, *list_paths]\n',
        '    named_paths = [rule.get("path"), records.get("source"), *pins]\n',
        [f"{RULE}[absent]", f"{RULE}[symlink]"],
    ),
    (
        "rule: a path is the stripped builder or a stale pin",
        "    if handled:\n",
        "    if False:\n",
        [f"{RULE}[is_the_builder]", f"{RULE}[is_a_stale_pin]"],
    ),
    (
        "rule: yaml_lists is not a list of rules",
        '        raise ValueError("record_stripping: yaml_lists must be a list of rules, each with a path and a removed '
        'count")\n',
        "        pass\n",
        [f"{RULE}[not_a_list]", f"{RULE}[not_rules]", f"{RULE}[null]"],
    ),
    (
        "rule: removed does not count every kind",
        "    if not counted or sum(removed.values()) < 1:\n",
        "    if False:\n",
        [f"{RULE}[three_kinds]"],
    ),
    (
        "build: the number of items removed differs from the recorded count",
        '            if removed_items != list_rules[path]["removed"]:\n',
        "            if False:\n",
        ["test_a_wrong_recorded_item_count_is_refused"],
    ),
    (
        "build: the YAML file is not UTF-8",
        '                raise ValueError(f"record_stripping.yaml_lists names a file that is not UTF-8: {path}") from None\n',
        "                raise\n",
        ["test_a_list_file_that_is_not_utf8_is_refused"],
    ),
    (
        "build: a shipped file holds the SHA-256 of the unstripped YAML file",
        "        for name, value in stripped_list_digests.items():\n",
        "        for name, value in ():\n",
        ["test_a_list_file_pinned_by_hash_is_refused[False]", "test_a_list_file_pinned_by_hash_is_refused[True]"],
    ),
]


def _outcomes(tests: list[str]) -> dict[str, str]:
    """Run the named tests and return the outcome pytest reports for each."""
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rA", "-p", "no:cacheprovider", *(f"{TESTS}::{name}" for name in tests)],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    found = dict.fromkeys(tests, "NOT RUN")
    for outcome, node in re.findall(r"^(PASSED|FAILED|ERROR) (\S+::\S+)", done.stdout, flags=re.MULTILINE):
        name = node.split("::", 1)[1].split(" - ", 1)[0]
        if name in found:
            found[name] = outcome
    return found


def main() -> int:
    original = BUILDER.read_text(encoding="utf-8")
    baseline = _outcomes([name for *_, tests in GUARDS for name in tests])
    not_passing = sorted(name for name, outcome in baseline.items() if outcome != "PASSED")
    if not_passing:
        print(f"with every guard on, these tests do not pass: {not_passing}")
        return 1
    weak = 0
    for guard, snippet, disabled, tests in GUARDS:
        if original.count(snippet) != 1:
            print(f"SNIPPET FOUND {original.count(snippet)} TIMES  {guard}")
            weak += 1
            continue
        try:
            BUILDER.write_text(original.replace(snippet, disabled), encoding="utf-8")
            outcomes = _outcomes(tests)
        finally:
            BUILDER.write_text(original, encoding="utf-8")
        still_passing = sorted(name for name, outcome in outcomes.items() if outcome != "FAILED")
        weak += bool(still_passing)
        verdict = "tests fail with the guard off" if not still_passing else f"STILL NOT FAILING: {still_passing}"
        print(f"{guard}: {len(tests)} test(s); {verdict}")
    print(f"{len(GUARDS)} guards checked; {weak} with a test that does not fail when the guard is off")
    return 1 if weak else 0


if __name__ == "__main__":
    sys.exit(main())
