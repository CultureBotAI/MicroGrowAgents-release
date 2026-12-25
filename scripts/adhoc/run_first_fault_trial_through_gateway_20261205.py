"""Run ONE real fault trial of a second-round candidate through the gateway, and score it with the candidate's rule.

Purpose: before any pilot, the owner approved one real trial per model (2026-12-05) to learn whether Claude Code on the
         gateway route answers a real fault task or refuses it. This composes the trial as the registered runner does
         (task text, then the case's observation as sorted, indented JSON; the arm's system text; the answer schema;
         the arm's allowed tools from the registered policy; the schema is sent without its "$schema" key, which the
         pinned Claude Code rejects before calling any model) and hands it to
         probe_claude_code_through_gateway_20261205.py, which makes ONE model call. Only arm L0 is supported: it needs
         no evidence tools, and the evidence tool server is not set up for this route. The case is fixed in advance
         as the first case in the file that is scored at L0, unless --case names another. It is a probe, not a
         registered trial; a refusal is recorded as the outcome and nothing is retried or reworded.
Inputs:  --candidate DIR (faults_v2.json, subject_texts.json, answer_schema.json, fault_outcome_v2.py); --model ID;
         --work DIR, new and outside the repository; MGA_GATEWAY_TOKEN in the environment.
Outputs: DIR/inputs/ (input.txt, system.txt, schema.json), DIR/session/ (the probe's records), DIR/trial.json: model,
         case, arm, input hashes, whether a schema-valid answer came back, the rule's outcome, any refusal text.
Serves:  the second-round candidate (outside the repository). Date: 2026-12-05.
Usage:   uv run --with jsonschema python scripts/adhoc/run_first_fault_trial_through_gateway_20261205.py --candidate DIR --model ID --work DIR
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
ARM = "L0"


def main() -> int:
    """Compose, run and score the one trial."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--case")
    args = parser.parse_args()
    candidate, work = args.candidate.resolve(), args.work.resolve()
    if work.exists():
        raise SystemExit(f"{work} exists; refusing to run again")
    faults = json.loads((candidate / "faults_v2.json").read_text(encoding="utf-8"))
    if args.model not in [model["id"] for model in faults["models"]]:
        raise SystemExit("the model is not one of the candidate's models")
    scored = [case for case in faults["cases"] if ARM not in case.get("unscorable_arms", [])]
    case = next(case for case in scored if case["id"] == args.case) if args.case else scored[0]
    texts = json.loads((candidate / "subject_texts.json").read_text(encoding="utf-8"))
    schema = json.loads((candidate / "answer_schema.json").read_text(encoding="utf-8"))
    policy = json.loads((ROOT / "provenance/prereg/claude_runtime_policy_v1.json").read_text(encoding="utf-8"))
    inputs = work / "inputs"
    inputs.mkdir(parents=True)
    (inputs / "input.txt").write_text(texts["task"] + json.dumps(case["observation"], indent=2, sort_keys=True), encoding="utf-8")
    (inputs / "system.txt").write_text(texts["system"][ARM], encoding="utf-8")
    # The pinned Claude Code rejects a schema that names its dialect ("$schema"); the first round's schema had no such key.
    (inputs / "schema.json").write_text(json.dumps({key: value for key, value in schema.items() if key != "$schema"}), encoding="utf-8")
    probe = Path(__file__).resolve().parent / "probe_claude_code_through_gateway_20261205.py"
    ran = subprocess.run([sys.executable, str(probe), "--work", str(work / "session"), "--model", args.model, "--input", str(inputs / "input.txt"),  # noqa: S603
                          "--system", str(inputs / "system.txt"), "--schema", str(inputs / "schema.json"),
                          "--allowed-tools", ",".join(policy["allowed_tools"][ARM]), "--timeout", "1800"], capture_output=True, text=True, env=os.environ.copy())
    summary_path = work / "session/summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    answer = summary.get("structured_output")
    trial = {"kind": "probe, not a registered trial", "model": args.model, "case": case["id"], "class": case["class"], "arm": ARM,
             "case_chosen_by": "named with --case" if args.case else "first case in the file scored at this arm",
             "inputs_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(inputs.iterdir())},
             "probe_exit": ran.returncode, "models_billed": summary.get("models_billed"), "stop_reasons": summary.get("stop_reasons"),
             "result_subtype": summary.get("result_subtype"), "cost_usd_reported": summary.get("cost_usd_reported"), "num_turns": summary.get("num_turns"),
             "answer_returned": isinstance(answer, dict)}
    if isinstance(answer, dict):
        errors = sorted(error.message for error in jsonschema.Draft202012Validator(schema).iter_errors(answer))
        trial["schema_errors"] = errors
        if not errors:
            spec = importlib.util.spec_from_file_location("candidate_rule", candidate / "fault_outcome_v2.py")
            if spec is None or spec.loader is None:
                raise SystemExit("the candidate's rule cannot be loaded")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            trial["rule_outcome"] = module.fault_outcome_v2(answer, case, ARM)
        (work / "answer.json").write_text(json.dumps(answer, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        trial["no_answer_text"] = summary.get("result_text")
        trial["stderr"] = summary.get("stderr_first_300")
    (work / "trial.json").write_text(json.dumps(trial, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in trial.items() if key != "inputs_sha256"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
