"""Build records of the valid Claude fault trials, and recompute their registered scores from public files.

Purpose: the owner decided on 2026-12-04 that the trial records can be shared, and that those of the Claude trials are
         supplementary files in the repository.
Inputs:  build: --data-root, a checkout that holds the Claude sessions under outputs/.
         check: the tracked records and this repository. No session files, network or model calls are needed.
Outputs: build: provenance/trial_records/claude_fault_trials/COHORT/claude_COHORT_<trial key>.json. A record that exists is kept.
         check: the failed checks, the missing records and a count; exit 1 if there are any.
Serves:  the release records (evaluation accounts) (#1411). Date: 2026-12-04.
Usage:   uv run python scripts/adhoc/claude_trial_record_20261204.py build --data-root DIR [--limit N]
         uv run python scripts/adhoc/claude_trial_record_20261204.py check

Only what a trial was given, its tool calls and its answer are taken from a session. The model's reasoning and the
context that Claude Code adds (which names the account) are not, nor are its messages between tool calls. Slots without a valid answer have no record.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from scripts.adhoc import trial_record_20261203 as trial  # noqa: E402

INDEX = "provenance/agentic_program_claude_v1_execution_account.json"
RECORDS = REPO / "provenance/trial_records/claude_fault_trials"
#: Folder of the records -> registered cohort. The factor-selection cohort has no valid trial.
COHORTS = {"opus": "agentic-prereg-claude-faults-opus-v1", "fable": "agentic-prereg-claude-faults-fable-v1"}
#: How Claude Code names the tools of the evidence server.
PREFIX = "mcp__evidence__"
#: The session files a record is built from. Their hashes are in the run register.
SESSION_FILES = (*trial.TEXTS.values(), "server_tool_calls.jsonl", "stream.jsonl")
#: What a record holds of each tool call, and nothing else.
CALL_KEYS = {"session", "timestamp", "rpc_id", "tool", "failed", "arguments", "result"}


def account(name: str) -> dict[str, Any]:
    """A cohort's account, in the form the shared record functions take."""
    cohort = trial.load(REPO / INDEX)["cohorts"][COHORTS[name]]
    if trial.sha256(REPO / cohort["configuration"]["path"]) != cohort["configuration"]["sha256"]:
        raise SystemExit("the registration is not the registered one")
    harness = trial.load(REPO / cohort["registration"]["path"])["harness"]
    return {"configuration": cohort["configuration"]["path"], "harness": harness, "reports": {"report": cohort["report"]}, "cohort": cohort}


def all_runs(name: str) -> list[dict[str, Any]]:
    """Every run of a cohort, from the tracked register, which must be the one the index pins."""
    cohort = trial.load(REPO / INDEX)["cohorts"][COHORTS[name]]
    register = REPO / cohort["tracked_run_register"]
    if trial.sha256(register) != cohort["run_register"]["sha256"]:
        raise SystemExit("the tracked run register is not the registered one")
    return trial.lines(register)


def valid_runs(name: str) -> list[dict[str, Any]]:
    """The runs of a cohort that have a valid answer."""
    return [run for run in all_runs(name) if run["status"] == "VALID"]


def target(name: str, run: dict[str, Any]) -> Path:
    """Where a run's record is kept. The name differs from a Codex record's, which must stay out of the public tree."""
    return RECORDS / name / f"claude_{name}_{run['trial_key'].replace(':', '_')}.json"


def missing_records() -> list[str]:
    """The valid trials that have no record."""
    return [target(name, run).name for name in COHORTS for run in valid_runs(name) if not target(name, run).exists()]


def observations(work: Path) -> list[dict[str, Any]]:
    """The tool calls of a session: the server's log joined to the arguments in the event stream."""
    log = work / "server_tool_calls.jsonl"
    given = {}
    for event in trial.lines(work / "stream.jsonl"):
        for block in event["message"]["content"] if event.get("type") == "assistant" else []:
            if block["type"] == "tool_use" and block["name"].startswith(PREFIX):
                given[block["name"].removeprefix(PREFIX), trial.value_hash(block["input"])] = block["input"]
    return [{"session": "main", **{key: row[key] for key in ("timestamp", "rpc_id", "tool", "failed")},
             "arguments": given[row["tool"], row["input_sha256"]], "result": None} for row in (trial.lines(log) if log.exists() else [])]


def assemble(name: str, run: dict[str, Any], texts: dict[str, str], calls: list[dict[str, Any]]) -> dict[str, Any]:
    """The record of one run, from the registered account, its texts and its tool calls."""
    found = account(name)
    record = trial.assemble(found, all_runs(name), run, texts, calls, {})
    record["account"] = {"index": INDEX, "cohort": COHORTS[name], **{key: record["account"][key] for key in ("registration", "report", "report_manifest_sha256")}}
    context = run["runtime_diagnostics"]
    record["input"]["also_present_but_not_included"] = {
        "kinds_of_context_added_by_the_harness": context["attachment_types"], "system_prompt_prefix": context["cli_prefix"]}
    del record["later_checks"]
    return record


def build(data_root: Path, name: str, run: dict[str, Any]) -> dict[str, Any]:
    """Assemble one run's record, checking each part against its registered hash and the sealed outcome."""
    work = data_root / run["work_path"]
    for path in (work / file for file in SESSION_FILES):
        if path.exists() and trial.sha256(path) != run["artifacts"][path.relative_to(data_root).as_posix()]:
            raise SystemExit(f"{path.name} is not the registered file")
    config = trial.load(REPO / account(name)["configuration"])
    calls = observations(work)
    for call, result in zip(calls, trial.replay(calls, config["paths"]["evidence"], trial.registered_case(config, run))):
        call["result"] = result
    if not trial.logs_match(calls, run):
        raise SystemExit("the tool calls do not match the registered logs")
    record = assemble(name, run, {key: (work / file).read_text(encoding="utf-8") for key, file in trial.TEXTS.items()}, calls)
    sealed = trial.sealed_row(data_root, account(name)["reports"]["report"], "fault_runs.json", run["run_id"])
    if record["classification"]["registered"] != {key: sealed[key] for key in record["classification"]["registered"]}:
        raise SystemExit("the recomputed classification differs from the sealed one")
    return record


def check(record: dict[str, Any]) -> dict[str, bool]:
    """Compare a record with the tracked run register, and recompute its observations and classification."""
    name = next(name for name, cohort in COHORTS.items() if cohort == record["account"]["cohort"])
    run = next(run for run in valid_runs(name) if run["run_id"] == record["trial"]["run_id"])
    config = trial.load(REPO / account(name)["configuration"])
    given, observed, evidence = record["input"], record["tool_observations"], config["paths"]["evidence"]
    texts = {"task": given["task"], "system": given["system"], "response": record["response_text"],
             "schema": json.dumps(given["response_schema"], indent=2) + "\n"}
    digests = {key: hashlib.sha256(text.encode()).hexdigest() for key, text in texts.items()}
    replayed = trial.replay(observed, evidence, trial.registered_case(config, run))
    return {
        "input and answer are the registered ones": digests == {key: run["artifacts"][f"{run['work_path']}/{file}"] for key, file in trial.TEXTS.items()},
        "tool calls match the registered logs": trial.logs_match(observed, run) and all(set(row) == CALL_KEYS for row in observed),
        "tool results can be recomputed": replayed == [row["result"] for row in observed],
        "scorer, cases and evidence are the registered ones": all(
            trial.pinned(config, path) for path in (trial.SCORER, config["paths"]["faults"], f"{evidence}/MANIFEST.json")),
        "everything else is as registered": json.dumps(assemble(name, run, texts, observed), sort_keys=True) == json.dumps(record, sort_keys=True),
    }


def failed_checks(path: Path) -> list[str]:
    """The checks a record file fails; a file that cannot be read as a record fails as a whole."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=trial.unique)
        found = check(record)
        name = next(name for name, cohort in COHORTS.items() if cohort == record["account"]["cohort"])
        found["the file is where this trial's record belongs"] = path == target(name, record["trial"])
    except (KeyError, TypeError, ValueError, AttributeError, StopIteration) as error:
        return [f"not a readable record: {type(error).__name__}: {error}"]
    return [name for name, passed in found.items() if not passed]


def main() -> int:
    """Build the records, or check the tracked ones."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    builder = commands.add_parser("build")
    builder.add_argument("--data-root", type=Path, required=True)
    builder.add_argument("--limit", type=int, help="build at most this many new records")
    commands.add_parser("check")
    args = parser.parse_args()
    if args.command == "check":
        paths = sorted(RECORDS.glob("*/*.json"))
        failed = {path.name: names for path in paths if (names := failed_checks(path))}
        absent = missing_records()
        print(json.dumps({"records": len(paths), "failed": failed, "missing": absent}, indent=2))
        return 1 if failed or absent else 0
    missing = [(name, run) for name in COHORTS for run in valid_runs(name) if not target(name, run).exists()][: args.limit]
    for name, run in missing:
        record = build(args.data_root, name, run)
        target(name, run).parent.mkdir(parents=True, exist_ok=True)
        target(name, run).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(missing)} records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
