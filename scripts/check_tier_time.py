"""Say whether the critical test tier still takes only a few minutes (#1886).

Every pull request runs the whole tier (tests/critical_modules.txt), so its cost is test time,
not the number of modules: one slow module can outweigh dozens of fast ones. The nightly run
times every module anyway. This adds up the tier's share from pytest's own report.

Inputs:  a JUnit XML report of a full pytest run, written with `-o junit_family=xunit1` (the
         format that records each test's file), and the committed tier.
Outputs: stdout, a Markdown summary with the slowest modules.
Exit:    0 within the budget; 3 over it; 2 when the report does not show the tier's time.
         (1 is what Python exits with when a script crashes, so it must not mean "over".)
Usage:   python scripts/check_tier_time.py REPORT.xml
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts import build_critical_tier  # noqa: E402

#: The most test time the tier may take in the nightly run. Runner speed alone moves it by half:
#: the same tier took about 200 s on 2026-12-02 and 318 s on 2026-12-03 (#1898), so this allows
#: for a slow runner and still notices the tier growing by about 40% on one.
BUDGET_SECONDS = 450.0


def module_seconds(report_path: Path) -> dict[str, float]:
    """Seconds per test module, setup and teardown included."""
    seconds: dict[str, float] = {}
    for case in ElementTree.parse(report_path).iter("testcase"):
        module = case.get("file")
        if module:
            seconds[module] = seconds.get(module, 0.0) + float(case.get("time") or 0)
    return seconds


def report(report_path: Path, tier: list[str], budget: float = BUDGET_SECONDS) -> int:
    """Print the tier's test time against the budget; return the exit status."""
    try:
        seconds = module_seconds(report_path)
    except (OSError, ElementTree.ParseError) as error:
        print(f"The tier's test time is unknown: cannot read {report_path}: {error}")
        return 2
    timed = {module: seconds[module] for module in tier if module in seconds}
    if len(timed) < 0.9 * len(tier) or not timed:
        # An interrupted run reports only the modules it got to.
        print(f"The tier's test time is unknown: {report_path} times {len(timed)} of its {len(tier)} modules.")
        return 2
    total = sum(timed.values())
    over = total > budget
    print(f"The critical test tier took {total:.0f} s in this run, "
          f"{'over' if over else 'within'} its budget of {budget:.0f} s "
          f"({len(timed)} of {len(tier)} modules timed).\n")
    print("Slowest modules:\n")
    for module in sorted(timed, key=lambda name: -timed[name])[:10]:
        print(f"- {timed[module]:.0f} s `{module}`")
    if over:
        print("\nEvery pull request runs the whole tier. Speed up or split the slowest modules, "
              "narrow the rule in `scripts/build_critical_tier.py`, or raise `BUDGET_SECONDS` in "
              "`scripts/check_tier_time.py` deliberately.")
    return 3 if over else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("report", type=Path, help="JUnit XML report of a full pytest run")
    return report(ap.parse_args(argv).report, build_critical_tier.read_list())


if __name__ == "__main__":
    sys.exit(main())
