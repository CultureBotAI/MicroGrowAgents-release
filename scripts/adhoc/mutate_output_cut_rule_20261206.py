"""Weaken the cut-acceptance rule one condition at a time and see whether a test notices.

Purpose: show which conditions of the route's cut acceptance (#1963) in
``scripts/fault_round2/gateway_runtime.py`` and ``run_pilot.py`` the tests in
``tests/test_fault_round2_output_cut_1963.py`` hold in place. Each change is made in a
temporary copy of the tracked and new, non-ignored files under ``scripts``, ``tests``,
``provenance`` and ``src`` (about 90 MB), never in the working tree, and no model is
called. If the unchanged copy does not pass, nothing is reported.

Inputs:  none (the working tree it is run from).
Outputs: one line per change on stdout: "caught" when at least one test fails,
         "NOT CAUGHT" when all pass. Exit 1 if a change could not be applied, the
         unchanged copy fails, or a change was not caught.
Serves:  issue #1963. Date: 2026-12-06.

A change is one or more text replacements; each text must occur exactly once in exactly
one of the two files. A condition backed by a second one that also refuses is weakened
together with it, since alone it cannot be told apart from a rule that works.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = ("scripts/fault_round2/gateway_runtime.py", "scripts/fault_round2/run_pilot.py")
TESTS = "tests/test_fault_round2_output_cut_1963.py"
COPIED = ("scripts", "tests", "provenance", "src", "pyproject.toml", "conftest.py")
META = "if not isinstance(said, str) or not said.startswith(CUT_MESSAGE):"
PARENT = "elif not isinstance(parent, str) or parent not in ends or parent in answered:"
END = "        if not isinstance(end, str) or not end or end in ends:"
#: name -> [(text in the rule, what replaces it), ...]
CHANGES: dict[str, list[tuple[str, str]]] = {
    "any model is covered": [("(policy[\"route\"].get(CUT_SETTING) or {}).get(runtime[\"model\"])",
                              "next(iter((policy[\"route\"].get(CUT_SETTING) or {}).values()), None)")],
    "other feedback is ignored": [("or found.get(\"structured_output_feedback\") != [CUT_FEEDBACK]", "")],
    "another status is accepted": [("or found.get(\"status\") != \"INVALID_OUTPUT\"", "")],
    "another branch's error is accepted": [
        ("or not str(found.get(\"error\", \"\")).startswith(FEEDBACK_BRANCH)", "")],
    "trace errors are ignored": [("or found.get(\"trace_errors\")", "")],
    "violations are ignored": [("or found.get(\"trace_violations\")", "")],
    "refusal evidence is ignored": [("or found.get(\"refusal_evidence\")", "")],
    "an unaudited trace is accepted": [("or found.get(\"trace_audited\") is not True", "")],
    "any count is a cut": [("if set(stops) != {\"max_tokens\"} or set(counts) != {tokens}:", "if False:")],
    "one record at the count is enough": [("or set(counts) != {tokens}:", "or tokens not in counts:")],
    "one record stopped by max_tokens is enough": [
        ("if set(stops) != {\"max_tokens\"} or set(counts) != {tokens}:", "if set(counts) != {tokens}:")],
    "any meta message will do": [(META, "if False:")],
    "the words anywhere in the message will do": [
        (META, "if not isinstance(said, str) or CUT_MESSAGE not in said:")],
    "a message in blocks will do": [(META, "if CUT_MESSAGE not in str(said):")],
    "the message need not follow a cut": [(PARENT, "elif False:")],
    "records without ids pair": [
        (END, "        end = str(end)\n        if False:"),
        (PARENT, "elif str(parent) not in ends or str(parent) in answered:"),
        ("            answered.add(parent)", "            answered.add(str(parent))")],
    "a cut need not be answered": [("if answered != ends:", "if False:")],
    "the CLI's own limit is not looked at": [("or limit <= tokens:", "or False:")],
    "a limit that is not a number will do": [
        ("if not isinstance(limit, int) or isinstance(limit, bool) or limit <= tokens:",
         "if isinstance(limit, int) and not isinstance(limit, bool) and limit <= tokens:")],
    "the schema is not applied": [("validate(json.loads(answer_path.read_text()), schema)", "pass")],
    "a missing answer is not looked at": [("if not answer_path.exists():", "if False:")],
    "specialists keep the registered classifier": [
        ("run_claude_program.certify = certify_on_route  # type: ignore[assignment]", "pass")],
    "a session out of time keeps the registered classifier for its specialists": [
        ("        with children_certified_on_route(policy):\n            record.update(\n                classify_interrupted(",
         "        if True:\n            record.update(\n                classify_interrupted(")],
    "the classifier is not put back": [
        ("        run_claude_program.certify = registered  # type: ignore[assignment]", "        pass")],
    "the registered error is kept as the error": [("    del out[\"error\"]\n", "")],
    "a coordinator's registered view is not asked for": [
        ("        if policy[\"route\"].get(CUT_SETTING) and not child:", "        if False:")],
    "the registered view leaves out the trace errors": [
        ("    if registered.get(\"trace_errors\"):\n        out[\"registered_trace_errors\"]",
         "    if False:\n        out[\"registered_trace_errors\"]")],
    "the registered view keeps the route's error": [
        ("    out = {key: value for key, value in found.items() if key != \"registered_error\"}", "    out = dict(found)")],
    "an unreadable setting is let through": [("    cut_setting_errors(chosen)\n", "")],
    "a misspelt setting is off": [
        ("        if \"output_cut\" in str(key) and key not in (CUT_SETTING, CUT_SETTING + \"_note\"):", "        if False:")],
    "the covered models need not be a mapping": [
        ("    if not isinstance(covered, dict):", "    if covered is None:"),
        ("        if model not in covered:", "        if model not in (covered or ()):")],
    "every trial with an accepted cut counts as valid": [
        ("bool(row.get(\"output_cuts_accepted_in_trial\")) and row.get(\"status\") == \"VALID\" for row in rows",
         "bool(row.get(\"output_cuts_accepted_in_trial\")) for row in rows")],
    "the line does not say what the route accepts": [
        ("        record[\"route_accepts_output_cut\"] = accepts", "        pass")],
    "specialists are not counted": [
        ("for session in (work, *sorted(path for path in work.glob(\"children/*\") if path.is_dir())):\n        try:\n            stored",
         "for session in (work,):\n        try:\n            stored")],
}


def home_of(text: str, sources: dict[str, str]) -> str | None:
    """The one target file that holds ``text`` exactly once, or none."""
    holders = [name for name, source in sources.items() if source.count(text) == 1]
    others = [name for name, source in sources.items() if source.count(text) > 1]
    return holders[0] if len(holders) == 1 and not others else None


def main() -> int:
    sources = {name: (ROOT / name).read_text() for name in TARGETS}
    missing = [name for name, pairs in CHANGES.items() if any(home_of(old, sources) is None for old, _ in pairs)]
    if missing:
        print("cannot apply:", missing, file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / "tree"
        listed = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard", "-z", "--", *COPIED],
            cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
        for item in filter(None, listed):
            if (ROOT / item).is_file():
                (copy / item).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / item, copy / item)

        def tests() -> tuple[bool, str]:
            ran = subprocess.run(
                [sys.executable, "-m", "pytest", TESTS, "-q", "-x", "-p", "no:cacheprovider"],
                cwd=copy, capture_output=True, text=True, check=False)
            lines = ran.stdout.strip().splitlines()
            return ran.returncode == 0, lines[-1] if lines else ran.stderr.strip()[-120:]

        passed, tail = tests()
        if not passed:
            print(f"the unchanged copy does not pass, so nothing can be said: {tail}", file=sys.stderr)
            return 1
        print(f"unchanged  | {tail}")
        missed = 0
        for name, pairs in CHANGES.items():
            changed = dict(sources)
            for old, new in pairs:
                home = home_of(old, sources)
                assert home is not None and changed[home].count(old) == 1, (name, old)
                changed[home] = changed[home].replace(old, new)
            for target, text in changed.items():
                (copy / target).write_text(text)
            passed, tail = tests()
            missed += passed
            print(f"{'NOT CAUGHT' if passed else 'caught':10} | {name} | {tail}")
    return 1 if missed else 0


if __name__ == "__main__":
    raise SystemExit(main())
