#!/usr/bin/env python3
"""Fail on new mypy errors in tests against their dedicated shrinking baseline.

The aggregate type gate is :mod:`check_mypy_scopes`, which runs clean shipped
source, this test scope, and maintained scripts independently. This module keeps
the hardened baseline comparison primitives and remains a focused test-scope CLI.

Errors are keyed by (file, error-code, message) and deliberately NOT by line number, so
editing a file above an existing error does not manufacture a spurious "new" one. The cost
is that moving a known error to a different line in the same file stays invisible; that is
the right trade for a debt ledger.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BASELINE = REPO / "docs/mypy_tests_baseline.txt"

#: `path:line: error: message  [code]`
_ERROR = re.compile(r"^(?P<path>[^:]+):\d+: error: (?P<msg>.*?)\s+\[(?P<code>[a-z-]+)\]\s*$")


#: `--no-color-output` because the parser below reads plain text: under a shell
#: exporting FORCE_COLOR, mypy colorizes even piped output, every error line
#: carries ANSI codes, the regex matches nothing, and the gate refuses to report
#: (fail-closed, but to a condition the invocation should simply preclude — #320).
#:
MYPY_CMDS = (
    (
        "uv", "run", "mypy", "--no-color-output", "--follow-imports=skip", "tests"
    ),
)


def mypy_env(env: dict[str, str]) -> dict[str, str]:
    """The caller's environment minus its color forcers, plus an explicit NO_COLOR.

    Belt and braces with the flag above: mypy consults FORCE_COLOR /
    MYPY_FORCE_COLOR itself, and which one wins over the flag is a version detail
    this gate must not depend on. NO_COLOR is speculative future-proofing only —
    mypy 1.19.1 demonstrably ignores it (#323); the protections doing the work
    today are the flag and the scrub.
    """
    cleaned = {k: v for k, v in env.items() if k not in ("FORCE_COLOR", "MYPY_FORCE_COLOR")}
    cleaned["NO_COLOR"] = "1"
    return cleaned


def run_mypy() -> list[subprocess.CompletedProcess]:
    """One ``CompletedProcess`` per invocation in ``MYPY_CMDS``, in order.

    Deliberately eager: every configured run executes before ``main`` inspects
    any result, so one refusal does not hide diagnostics from another scope.
    """
    return [
        subprocess.run(list(cmd), cwd=REPO, capture_output=True, text=True,
                       env=mypy_env(dict(os.environ)))
        for cmd in MYPY_CMDS
    ]


def signatures(output: str) -> list[str]:
    """Stable keys for each error, order-independent."""
    out = []
    for line in output.splitlines():
        m = _ERROR.match(line.strip())
        if m:
            out.append(f"{m['path']} [{m['code']}] {m['msg']}")
    return sorted(out)


def load_baseline() -> list[str]:
    if not BASELINE.exists():
        return []
    return sorted(ln.strip() for ln in BASELINE.read_text().splitlines()
                  if ln.strip() and not ln.startswith("#"))


#: mypy's clean-run summary, e.g. `Success: no issues found in 812 source files`.
_SUCCESS = re.compile(r"Success: no issues found in (\d+) source file")


def check_ran(proc: subprocess.CompletedProcess, parsed: list[str]) -> str | None:
    """Why this run should NOT be trusted, or None if it looks like a real mypy run.

    Success has to be EVIDENCED, not merely inferred from the absence of complaints. A
    crashed or misconfigured mypy produces no errors, the diff against the baseline comes
    out empty, and the gate reports success over a tree nothing type-checked — a green tick
    that means less than no gate at all.

    Two distinct fail-open paths, and the second was missed by the first attempt at this:

    - exit 1 with nothing parseable → mypy's output format changed and the regex above is
      no longer reading it;
    - exit **0** having examined **no files** → a mistyped target, a moved package, a bad
      config. Against a non-empty baseline this reads as "everything was fixed" and passes.

    mypy exits 0 clean, 1 with errors, 2 on a usage or internal error.
    """
    if proc.returncode not in (0, 1):
        return (f"mypy exited {proc.returncode} (expected 0 or 1) — it did not complete.\n"
                f"  stderr: {proc.stderr.strip()[:300]}")
    if proc.returncode == 1 and not parsed:
        return ("mypy reported failure but produced no parseable errors — its output "
                "format has probably changed and this gate is no longer reading it.\n"
                f"  stdout: {proc.stdout.strip()[:300]}")
    if proc.returncode == 0:
        m = _SUCCESS.search(proc.stdout)
        if m is None:
            return ("mypy exited 0 without its 'Success: no issues found in N source "
                    "files' summary, so there is no evidence it checked anything.\n"
                    f"  stdout: {proc.stdout.strip()[:300] or '(empty)'}")
        if int(m.group(1)) == 0:
            return ("mypy examined 0 source files — the target paths are wrong, so this "
                    "run proves nothing.")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--update", action="store_true",
                    help="rewrite the baseline from the current output (shrinking only)")
    ap.add_argument("--bootstrap", action="store_true",
                    help="CREATE a baseline from the current errors. One-time; --update "
                         "refuses to add, so this is the only way in, and it is separate "
                         "so that adding debt is always a deliberate act. Refuses over a "
                         "non-empty baseline without --force (#354).")
    ap.add_argument("--force", action="store_true",
                    help="allow --bootstrap to OVERWRITE a non-empty baseline — a "
                         "deliberate wholesale re-admission (a new tree joining the "
                         "gate, changed merge semantics), never routine.")
    args = ap.parse_args()

    # Every invocation must individually pass check_ran. Runs are merged with
    # per-signature MAX (Counter union), never sum, so an imported file seen in
    # multiple invocations is not counted twice (#352/#354).
    merged: Counter[str] = Counter()
    for cmd, proc in zip(MYPY_CMDS, run_mypy()):
        parsed = signatures(proc.stdout)
        if (why := check_ran(proc, parsed)) is not None:
            print(f"REFUSING to report a result for `{' '.join(cmd)}`: {why}")
            return 1
        merged |= Counter(parsed)
    current = sorted(merged.elements())
    baseline = load_baseline()

    if args.bootstrap and baseline and not args.force:
        print("REFUSING: --bootstrap over an existing non-empty baseline re-admits every "
              "current error wholesale — the laundering vector --update exists to prevent "
              "(#354). If this re-admission is deliberate (a new tree joining the gate, "
              "changed merge semantics), rerun with --force and say why in the commit.")
        return 1

    if args.update or args.bootstrap:
        # Guard on the SET, not the count. Guarding on `len(current) > len(baseline)` let a
        # one-for-one swap through: fix one old error, introduce one new one, count is
        # unchanged, and the regression gets laundered into the ledger as accepted debt.
        # Same for fixing three and adding two.
        added = sorted((Counter(current) - Counter(baseline)).elements())
        # NOT `if added and baseline`. That exempted exactly the case the guard is for:
        # with an empty or missing baseline every error is "added", so --update recorded
        # whatever it found. Reachable after the zero-debt transition this file documents
        # — shrink the baseline to comments, introduce an error before the gate is
        # removed, and a second --update launders it back in against a passing suite.
        # The initial baseline already exists, so the exemption buys nothing.
        if added and not args.bootstrap:
            print(f"REFUSING: {len(added)} error(s) here are NOT in the baseline:")
            for s in added:
                print(f"    {s}")
            print("\n--update exists to record PROGRESS. Fix these instead — a swap that "
                  "keeps the count level is still a regression.")
            return 1
        BASELINE.write_text(
            "# Accepted mypy debt for the tests scope (#607).\n"
            "# This file may only shrink; check_mypy_scopes.py --update refuses new entries.\n"
            + "".join(s + "\n" for s in current))
        print(f"Baseline updated: {len(current)} errors recorded.")
        return 0

    new = list((Counter(current) - Counter(baseline)).elements())
    fixed = list((Counter(baseline) - Counter(current)).elements())

    print(f"mypy: {len(current)} errors, {len(baseline)} baselined.\n")
    for s in sorted(new):
        print(f"  NEW: {s}")
    if fixed:
        print(f"\n  {len(fixed)} baselined error(s) are now fixed. Run "
              "`just mypy-scopes-update` to bank the progress.")

    if new:
        print(f"\n  {len(new)} NEW type error(s). Fix them — do not add them to the "
              "baseline.")
        return 1
    print("  No new type errors." if not fixed else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
