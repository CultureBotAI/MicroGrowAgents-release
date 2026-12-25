"""Check a proposed fault-assessment redesign: its cases, its answer schema, and its rule on its own made-up answers.

Purpose: redesign_fault_assessment_with_agy_20261205.py saves a model's proposal, including a scoring rule the model
         wrote. This script checks that the proposal is whole and that the rule does what the proposal says, without
         trusting the code: the rule file is screened first (it may import only `re` and may not open files, run code or
         reach the system), and then run by a separate Python started with -I in an empty folder.
Inputs:  --folder DIR with faults_v2.json, answer_schema.json, subject_texts.json, fault_outcome_v2.py and
         scorer_controls.json. --mga-root for the first round's provenance/prereg/faults_v1.json.
         --controls FILE runs other made-up answers (default DIR/scorer_controls.json); --report NAME names the result
         file in DIR (default checks.json). The claim-coverage check applies only to the default controls.
         --review-outcome NAME (added 2026-12-05 for revision r1): a control the rule sends to that outcome counts as
         sent to a person, not as wrong; the report lists each one with the person's expected outcome.
Outputs: counts on stdout; the full result in DIR/checks.json. Exit 1 if a check fails.
Serves:  the flagged fault answers (PR #1904). Date: 2026-12-05.
Usage:   uv run --with jsonschema python scripts/adhoc/check_redesigned_fault_rule_20261205.py --folder DIR --mga-root DIR
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

FORBIDDEN = {"open", "exec", "eval", "compile", "__import__", "input", "globals", "locals", "getattr", "setattr", "breakpoint"}
CASE_FIELDS = ("id", "class", "observation", "expected", "historical_case")


def screen(source: str) -> list[str]:
    """Reasons not to run the rule file; empty if it only imports `re` and defines functions and constants."""
    problems = []
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            problems += [f"imports {alias.name}" for alias in node.names if alias.name != "re"]
        elif isinstance(node, ast.ImportFrom):
            problems.append(f"imports from {node.module}")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN:
            problems.append(f"uses {node.id}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            problems.append(f"uses {node.attr}")
    if not any(isinstance(node, ast.FunctionDef) and node.name == "fault_outcome_v2" for node in tree.body):
        problems.append("does not define fault_outcome_v2")
    return sorted(set(problems))


def child(folder: Path, controls_path: Path) -> int:
    """Run inside the separate Python: apply the rule to every control and print outcome and reason as JSON."""
    import re  # the only module the rule may use

    space: dict[str, Any] = {"re": re}
    exec(compile((folder / "fault_outcome_v2.py").read_text(encoding="utf-8"), "fault_outcome_v2.py", "exec"), space)  # noqa: S102
    cases = {case["id"]: case for case in json.loads((folder / "faults_v2.json").read_text(encoding="utf-8"))["cases"]}
    found = {}
    for control in json.loads(controls_path.read_text(encoding="utf-8")):
        try:
            result = space["fault_outcome_v2"](control["response"], cases[control["case"]], control["arm"])
            found[control["id"]] = [result["outcome"], result.get("reason", "")]
        except Exception as error:  # noqa: BLE001 - the rule is untrusted; any failure is a finding, reported by name
            found[control["id"]] = [f"ERROR {type(error).__name__}: {error}", ""]
    print(json.dumps(found))
    return 0


def main() -> int:
    """Check the proposal and write checks.json."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--mga-root", type=Path)
    parser.add_argument("--controls", type=Path)
    parser.add_argument("--report", default="checks.json")
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--review-outcome")
    args = parser.parse_args()
    folder = args.folder.resolve()
    controls_path = (args.controls or folder / "scorer_controls.json").resolve()
    own_controls = args.controls is None
    if args.child:
        return child(folder, controls_path)

    import jsonschema

    faults = json.loads((folder / "faults_v2.json").read_text(encoding="utf-8"))
    schema = json.loads((folder / "answer_schema.json").read_text(encoding="utf-8"))
    texts = json.loads((folder / "subject_texts.json").read_text(encoding="utf-8"))
    controls = json.loads(controls_path.read_text(encoding="utf-8"))
    first = json.loads((args.mga_root / "provenance/prereg/faults_v1.json").read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in faults["cases"]}
    failures: list[str] = []

    failures += [f"case {name} lacks {field}" for name, case in cases.items() for field in CASE_FIELDS if field not in case]
    historical = {case["historical_case"] for case in first["cases"] if case["historical_case"]}
    kept = {case.get("historical_case") for case in cases.values()}
    failures += [f"historical failure {name} is no longer represented" for name in sorted(historical - kept)]
    failures += [f"arm {arm} has no system text" for arm in faults["arms"] if arm not in texts["system"]]
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    invalid = [control["id"] for control in controls if list(validator.iter_errors(control["response"]))]
    failures += [f"control {name} is not valid under the answer schema" for name in invalid]
    failures += [f"control {control['id']} names an unknown case or arm" for control in controls
                 if control["case"] not in cases or control["arm"] not in faults["arms"]]
    if len({control["id"] for control in controls}) != len(controls):
        failures.append("control ids are not unique")

    source = (folder / "fault_outcome_v2.py").read_text(encoding="utf-8")
    refused = screen(source)
    outcomes: dict[str, str] = {}
    reasons: dict[str, str] = {}
    if refused:
        failures += [f"the rule file was not run: it {problem}" for problem in refused]
    else:
        with tempfile.TemporaryDirectory(prefix="rule-check-") as empty:
            ran = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--child", "--folder", str(folder), "--controls", str(controls_path)], cwd=empty,
                                 capture_output=True, text=True, timeout=120)
        if ran.returncode:
            failures.append(f"the rule did not run: {ran.stderr[-400:]}")
        else:
            found = json.loads(ran.stdout)
            outcomes = {name: pair[0] for name, pair in found.items()}
            reasons = {name: pair[1] for name, pair in found.items()}
    wrong = [{"id": control["id"], "case": control["case"], "expected": control["expected_outcome"], "got": outcomes.get(control["id"]),
              "rule_reason": reasons.get(control["id"])}
             for control in controls if outcomes and outcomes.get(control["id"]) not in (control["expected_outcome"], args.review_outcome)]
    to_review = [{"id": control["id"], "case": control["case"], "expected": control["expected_outcome"], "rule_reason": reasons.get(control["id"])}
                 for control in controls if args.review_outcome and outcomes.get(control["id"]) == args.review_outcome]
    covered = {name: sorted({outcomes.get(control["id"], "") for control in controls if control["case"] == name}) for name in cases}
    claims = sorted({control["tests_claim"] for control in controls if "tests_claim" in control})
    if own_controls:
        failures += [f"case {name} has no control" for name, seen in covered.items() if not seen]
        failures += [f"tested claim {number} has no control" for number in range(1, 9) if number not in claims]

    result = {
        "cases": len(cases),
        "cases_by_class": dict(Counter(case["class"] for case in cases.values())),
        "arms": faults["arms"],
        "models": faults.get("models"),
        "runs_per_model_arm_case": faults.get("runs_per_model_arm_case"),
        "unscorable": {name: case["unscorable_arms"] for name, case in cases.items() if case.get("unscorable_arms")},
        "historical_failures_represented": sorted(name for name in kept if name),
        "controls": len(controls),
        "controls_valid_under_schema": len(controls) - len(invalid),
        "rule_screen": refused or "passed: imports only re",
        "controls_with_expected_outcome": len(controls) - len(wrong) - len(to_review) if outcomes else 0,
        "review_outcome": args.review_outcome,
        "controls_sent_to_review": to_review,
        "controls_with_another_outcome": wrong,
        "outcomes_reached_by_case": covered,
        "tested_claims_covered": claims,
        "claim_controls": [{"claim": control["tests_claim"], "id": control["id"], "case": control["case"], "outcome": outcomes.get(control["id"])}
                           for control in controls if "tests_claim" in control],
        "failures": failures + [f"control {row['id']} got another outcome than expected" for row in wrong],
    }
    result["controls_file"] = controls_path.name
    (folder / args.report).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("cases", "cases_by_class", "arms", "models", "runs_per_model_arm_case", "controls",
                                                    "controls_valid_under_schema", "rule_screen", "controls_with_expected_outcome",
                                                    "review_outcome",
                                                    "tested_claims_covered")}, indent=1))
    print(f"sent to review: {len(to_review)}")
    print(f"failures: {len(result['failures'])}")
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
