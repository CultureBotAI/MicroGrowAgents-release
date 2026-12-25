"""Measure what the PR test tier costs, and what narrower selections would cost (#1877).

Purpose: parse the job log of a full-suite CI run into per-module test counts and wall time,
         then total them for the committed critical tier and for candidate selection rules.
         A full-suite run uses pytest's default verbosity: one output line per test module,
         wrapped when long. The runner timestamps each line when its newline arrives, which is
         when the next module starts or the line wraps. Each line's time since the previous
         line is therefore charged to the module that owns the line.
Inputs:  --log, the job log of a scheduled full-suite run, saved with
         `gh run view RUN --log --job JOB`; the test tree of this checkout and
         tests/critical_modules.txt; for the "tier as of" rule, `git show` of that list at a
         given commit.
Outputs: JSON on stdout (per-rule totals and the slowest modules); with --modules-tsv, a
         per-module table (module, tests, seconds, rules matched).
Serves:  #1877, "the PR test tier now runs most of the suite". Date: 2026-12-02.
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import json
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from scripts import build_critical_tier as tier  # noqa: E402

ANSI = re.compile(r"(?:\x1b|\^\[)\[[0-9;]*m")
STAMP = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?Z ?(.*)$")
MODULE = re.compile(r"^(tests/\S+\.py) ([.sxXFE]*)\s*(?:\[\s*\d+%\])?\s*$")
MORE = re.compile(r"^([.sxXFE]+)\s*(?:\[\s*\d+%\])?\s*$")
NO_ISSUE_NUMBERS = re.compile(r"gap:[a-z0-9_]+|REGRESSION|regression")
OLD_CITES = re.compile(r"#\d{2,}\b|gap:[a-z0-9_]+|REGRESSION|regression")  # the rule before #1877


def parse_log(path: Path) -> tuple[dict[str, int], dict[str, float], dict[str, object]]:
    """Per-module result counts and seconds from a full-suite job log."""
    counts: dict[str, int] = {}
    seconds: dict[str, float] = {}
    meta: dict[str, object] = {"unattributed_seconds": 0.0}
    started = False
    previous: float | None = None
    current: str | None = None
    for raw in path.read_text(errors="replace").splitlines():
        field = ANSI.sub("", raw.split("\t")[-1])
        match = STAMP.match(field)
        if not match:
            continue
        base, fraction, text = match.groups()
        when = dt.datetime.fromisoformat(base).timestamp() + float(fraction or 0)
        if not started:
            if re.match(r"collected \d+ items", text):
                started, previous = True, when
                meta["collected_line"] = text.strip()
            continue
        if text.startswith("=") and ("passed" in text or "failed" in text or "summary" in text):
            meta["summary_line"] = text.strip("= ")
            break
        delta = when - (previous if previous is not None else when)
        previous = when
        module, more = MODULE.match(text), MORE.match(text)
        if module:
            current, results = module.group(1), module.group(2)
        elif more and current is not None:
            results = more.group(1)
        else:
            meta["unattributed_seconds"] = float(meta["unattributed_seconds"]) + delta  # type: ignore[arg-type]
            continue
        assert current is not None
        counts[current] = counts.get(current, 0) + len(results)
        seconds[current] = seconds.get(current, 0.0) + delta
    meta["results_counted"] = sum(counts.values())
    return counts, seconds, meta


def test_modules() -> dict[str, str]:
    """Every collectable test module of this checkout and its text (the generator's filter)."""
    found = {}
    for path in sorted(REPO.glob("tests/**/*.py")):
        if path.name.startswith("test_") and ".bak" not in path.name:
            text = path.read_text(errors="replace")
            if tier._HAS_TEST.search(text):
                found[str(path.relative_to(REPO))] = text
    return found


def docstring(text: str) -> str:
    return ast.get_docstring(ast.parse(text)) or ""


def tier_at(commit: str) -> set[str]:
    listing = git("show", f"{commit}:tests/critical_modules.txt")
    return {ln.strip() for ln in listing.splitlines() if ln.strip() and not ln.startswith("#")}


def git(*args: str) -> str:
    return str(subprocess.check_output(["git", "-C", str(REPO), *args], text=True))


def recent(n: int, modules: dict[str, str], seconds: dict[str, float],
           tiers: dict[str, set[str]]) -> dict[str, object]:
    """For the last n first-parent commits of origin/main (merged PRs), the test time each
    PR selection would have cost, from the commit's diff against its first parent:
    - "tier+changed tests": the tier plus the changed test modules (the workflow before #1877);
    - "tier+selector": the tier plus what scripts/select_pr_tests.py selects, or the full suite
      when it says FULL (the workflow after #1877).
    Selections are made against this checkout's test modules, not each commit's."""
    from scripts import select_pr_tests as selector

    def cost(selection: set[str]) -> float:
        return sum(seconds.get(m, 0.0) for m in selection)

    full = sum(seconds.values())
    before, after = tiers["before"], tiers["after"]
    rows = []
    ran_on_some_pr: set[str] = set()
    for sha in git("rev-list", "--first-parent", f"--max-count={n}", "origin/main").split():
        changed = selector.changed_paths(f"{sha}^1", sha, REPO)
        tests = {c for c in changed if c in modules}
        extra = selector.select(changed, REPO)
        runs = set(modules) if extra is None else after | set(extra)
        ran_on_some_pr |= runs
        row: dict[str, object] = {"commit": sha[:8], "files": len(changed), "changed_tests": len(tests),
                                  "selected": "FULL" if extra is None else len(extra),
                                  "old_tier_modules_not_run": len(before - runs)}
        for name, chosen in tiers.items():
            row[f"{name}: tier+changed tests"] = round(cost(chosen | tests), 1)
            row[f"{name}: tier+selector"] = round(full if extra is None else cost(chosen | set(extra)), 1)
        rows.append(row)

    def quantiles(key: str) -> dict[str, float]:
        values = sorted(float(r[key]) for r in rows)  # type: ignore[arg-type]
        nearest_rank_p90 = values[max(0, math.ceil(0.9 * len(values)) - 1)]
        return {"median": statistics.median(values), "p90": nearest_rank_p90, "max": values[-1]}

    keys = [k for k in rows[0] if ":" in k] + ["old_tier_modules_not_run"] if rows else []
    never = sorted(before - ran_on_some_pr)
    return {"commits": len(rows), "full_suite_prs": sum(r["selected"] == "FULL" for r in rows),
            "seconds": {k: quantiles(k) for k in keys},
            "old_tier_modules_run_on_no_pr": {"modules": len(never),
                                              "seconds": round(cost(set(never)), 1), "list": never},
            "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", type=Path, required=True)
    ap.add_argument("--tier-as-of", default="6d69727e", help="commit whose committed tier is a candidate")
    ap.add_argument("--before", default="76a4789c", help="commit whose committed tier is the one #1877 replaced")
    ap.add_argument("--modules-tsv", type=Path)
    ap.add_argument("--recent-commits", type=int, default=0,
                    help="also cost candidate PR selections over this many recent merged PRs")
    args = ap.parse_args()

    counts, seconds, meta = parse_log(args.log)
    modules = test_modules()
    committed = set(tier.read_list())
    before = tier_at(args.before)
    rules = {
        f"tier before #1877 (committed at {args.before})": before,
        "tier as committed in this checkout": committed,
        "rule without issue numbers (gap: or regression only)": {
            m for m, t in modules.items() if NO_ISSUE_NUMBERS.search(t)} | set(tier.CURATED),
        "rule before #1877, applied to the module docstring only": {
            m for m, t in modules.items() if OLD_CITES.search(docstring(t))} | set(tier.CURATED),
        f"tier as committed at {args.tier_as_of}, modules still present": tier_at(args.tier_as_of) & set(modules),
        "all modules": set(modules),
    }
    total_tests, total_seconds = sum(counts.values()), sum(seconds.values())
    report: dict[str, object] = {"log": meta, "log_modules": len(counts),
                                 "log_tests": total_tests, "log_seconds": round(total_seconds, 1),
                                 "rules": {}}
    for name, selected in rules.items():
        timed = [m for m in selected if m in counts]
        tests = sum(counts[m] for m in timed)
        secs = sum(seconds[m] for m in timed)
        report["rules"][name] = {  # type: ignore[index]
            "modules": len(selected), "modules_without_timing": len(selected) - len(timed),
            "tests": tests, "seconds": round(secs, 1),
            "share_of_suite_time": round(secs / total_seconds, 3) if total_seconds else None,
        }
    narrow = rules["rule without issue numbers (gap: or regression only)"]
    report["narrow_rule_matched_by"] = {
        label: sorted(m for m in narrow if m in modules and re.search(pattern, modules[m]))
        for label, pattern in (("gap:", r"gap:[a-z0-9_]+"), ("REGRESSION", r"REGRESSION"),
                               ("regression", r"regression"))}
    if args.recent_commits:
        report["recent_prs"] = recent(args.recent_commits, modules, seconds, {
            "before": before, "after": committed, "no tier": set()})
    slowest = sorted(seconds, key=seconds.get, reverse=True)[:25]  # type: ignore[arg-type]
    report["slowest_modules"] = [
        {"module": m, "tests": counts[m], "seconds": round(seconds[m], 1),
         "in_tier_before": m in before, "in_tier_now": m in committed}
        for m in slowest]
    if args.modules_tsv:
        rows = ["module\ttests\tseconds\t" + "\t".join(rules)]
        for m in sorted(set(counts) | set(modules)):
            flags = "\t".join("1" if m in sel else "0" for sel in rules.values())
            rows.append(f"{m}\t{counts.get(m, '')}\t{round(seconds[m], 2) if m in seconds else ''}\t{flags}")
        args.modules_tsv.write_text("\n".join(rows) + "\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
