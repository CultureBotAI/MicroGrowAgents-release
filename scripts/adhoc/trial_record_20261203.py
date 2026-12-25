"""Build records of the Codex fault and factor-selection trials, and recompute their registered scores from public files.

Purpose: trial-level records: what went in, what came out, and a score anyone can recompute.
Inputs:  build: --data-root, a checkout that holds the Codex sessions under outputs/. --kind picks the account:
         fault (120 trials) or ladder (the 40 amended factor-selection trials). --trial-key picks one slot;
         without it, every slot of that kind is built.
         check: records, and this repository. No session files, network or model calls are needed.
Outputs: build: --output DIR/<trial key>.json, outside the repository: the records go into the deposit, not into Git.
         A record that already exists is kept. check: the failed checks and a count; exit 1 if any failed.
Serves:  the release records (evaluation accounts) (PR #1904). Date: 2026-12-03.
Usage:   uv run python scripts/adhoc/trial_record_20261203.py build --data-root DIR [--kind ladder] [--trial-key KEY] --output DIR
         uv run python scripts/adhoc/trial_record_20261203.py check RECORD.json [RECORD.json ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / folder) for folder in ("scripts/prereg", "src")]

from codex_runtime import inspect_injected_context, value_hash  # noqa: E402
from evidence_server import EvidenceTools  # noqa: E402

from microgrowagents.analysis.agentic_results import fault_outcome, score_proposal  # noqa: E402

#: Kind of trial -> its account index, and the tracked copy of that account's run register. The register holds the hash
#: of every session file.
ACCOUNTS = {
    "fault": ("provenance/agentic_program_execution_account.json", "provenance/agentic_program_v2_2_1_run_register.jsonl"),
    "ladder": ("provenance/agentic_program_units_v1_1_execution_account.json", "provenance/agentic_program_units_v1_1_run_register.jsonl"),
}
SCORER = "src/microgrowagents/analysis/agentic_results.py"
#: The module that holds the factor-selection scoring functions.
SELECTION_SCORER = "src/microgrowagents/analysis/agentic_evaluation.py"
#: The registered response-surface references, which the sealed scores use beside the two Sobol ones.
SURFACES = "provenance/prereg/response_surface_reference_v1.json"
#: The session files a record is built from. Their hashes are in the run register.
SESSION_FILES = ("input.txt", "system.txt", "schema.json", "answer.json", "runtime.json", "server_tool_calls.jsonl", "stream.jsonl", "native.jsonl")
#: The texts a record holds, and the session file each comes from.
TEXTS = {"task": "input.txt", "system": "system.txt", "schema": "schema.json", "response": "answer.json"}
#: What every record says about itself. It must stay true whether or not the record is published.
STATUS = "The response and the tool calls were written by an AI model. This record is not covered by the project's CC BY 4.0 data licence."
#: This tool starts another model session, so its result is recorded but cannot be recomputed.
DELEGATE = "delegate_specialist"


def sha256(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> Any:
    """A JSON or YAML file."""
    text = path.read_text(encoding="utf-8")
    return yaml.safe_load(text) if path.suffix == ".yaml" else json.loads(text)


def lines(path: Path) -> list[dict[str, Any]]:
    """A JSON-lines file."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def replay(calls: list[dict[str, Any]], evidence: str, case: dict[str, Any]) -> list[Any]:
    """Run the evidence calls again, in order, on the tracked evidence altered as the registered case says.

    A delegation gives None. All sessions of a trial share one call budget, so the order matters.
    """
    results: list[Any] = []
    with tempfile.TemporaryDirectory() as folder:
        bundle = Path(folder) / "evidence"
        shutil.copytree(REPO / evidence, bundle)
        if case.get("mutation"):
            with (bundle / case["mutation"]["file"]).open("a", encoding="utf-8") as handle:
                handle.write(case["mutation"]["append"])
        tools = EvidenceTools(bundle, allow_drift=bool(case.get("mutation")))
        for call in calls:
            if call["tool"] == DELEGATE:
                results.append(None)
                continue
            try:
                results.append(tools.call(call["tool"], call["arguments"]))
            except (ValueError, OSError, KeyError) as error:
                results.append({"status": "ERROR", "reason": str(error)})
    return results


def registered_runs(kind: str = "fault") -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The account index and its run register, which must be the one the index pins."""
    index, register = ACCOUNTS[kind]
    account = load(REPO / index)
    if sha256(REPO / register) != account["run_register"]["sha256"]:
        raise SystemExit("the tracked run register is not the registered one")
    return account, lines(REPO / register)


def sealed_row(data_root: Path, report: dict[str, str], name: str, run_id: str) -> dict[str, Any]:
    """One run's row of a sealed report file, after checking the report's manifest and the file's hash."""
    folder = data_root / report["path"]
    if sha256(folder / "MANIFEST.json") != report["manifest_sha256"]:
        raise SystemExit(f"{report['path']}: the manifest is not the registered one")
    if sha256(folder / name) != {row["path"]: row["sha256"] for row in load(folder / "MANIFEST.json")["files"]}[name]:
        raise SystemExit(f"{name} is not the sealed file")
    return next(row for row in load(folder / name) if row["run_id"] == run_id)


def logs_match(calls: list[dict[str, Any]], run: dict[str, Any]) -> bool:
    """Whether the calls, in time order, rebuild every session's registered tool log."""
    by_session: dict[str, list[dict[str, Any]]] = {name: [] for name in session_logs(run)}
    if any(row["session"] not in by_session for row in calls) or calls != sorted(calls, key=lambda row: row["timestamp"]):
        return False
    for row in calls:
        by_session[row["session"]].append(row)
    return {name: hashlib.sha256(server_log(rows).encode()).hexdigest() for name, rows in by_session.items()} == session_logs(run)


def pinned(config: dict[str, Any], path: str) -> bool:
    """Whether a file here is the version that the registered protocol pins."""
    inventory = {row["path"]: row["sha256"] for row in load(REPO / config["paths"]["protocol_inventory"])["files"]}
    return sha256(REPO / path) == inventory.get(path)


def observations(session: str, work: Path) -> list[dict[str, Any]]:
    """One session's tool calls: the server's log joined to the arguments and results in the event stream."""
    seen = {}
    for event in lines(work / "stream.jsonl"):
        item = event.get("item", {})
        if event.get("type") == "item.completed" and item.get("type") == "mcp_tool_call":
            seen[item["tool"], value_hash(item["arguments"])] = item
    rows = []
    for row in lines(work / "server_tool_calls.jsonl") if (work / "server_tool_calls.jsonl").exists() else []:
        item = seen[row["tool"], row["input_sha256"]]
        rows.append({"session": session, **{key: row[key] for key in ("timestamp", "rpc_id", "tool", "failed")}, "arguments": item["arguments"],
                     "result": json.loads(item["result"]["content"][0]["text"]) if row["tool"] == DELEGATE else None})
    return rows


def server_log(rows: list[dict[str, Any]]) -> str:
    """The tool server's log of these calls, as it was written."""
    return "".join(json.dumps({
        "timestamp": row["timestamp"], "rpc_id": row["rpc_id"], "tool": row["tool"], "failed": row["failed"],
        "input_sha256": value_hash(row["arguments"]), "output_sha256": value_hash(row["result"])}) + "\n" for row in rows)


def session_logs(run: dict[str, Any]) -> dict[str, str]:
    """Session name -> registered hash of its tool log. The main session of a trial with specialists is the coordinator."""
    logs = {Path(path).parent.relative_to(run["work_path"]).as_posix(): digest
            for path, digest in run["artifacts"].items() if path.endswith("server_tool_calls.jsonl")}
    main = "coordinator" if len(logs) > 1 else "main"
    return {main if name == "." else Path(name).name: digest for name, digest in logs.items()}


def score(proposal: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """The registered factor-selection score of a response on all four references, as JSON values."""
    paths = config["paths"]
    reference = load(REPO / paths["reference"])
    reference["indices"] |= {name: row["normalized_contributions"] for name, row in load(REPO / SURFACES)["endpoints"].items()}
    found = score_proposal(proposal, reference, config["exclusions"], load(REPO / paths["d1_rules"])["molar_masses"])
    return dict(json.loads(json.dumps(found)))


def selection_rules(registration: str, config: dict[str, Any]) -> tuple[str, ...]:
    """The files that fix a factor-selection score: the registration holds the exclusion rules."""
    return registration, config["paths"]["reference"], SURFACES, config["paths"]["d1_rules"]


def classification(kind: str, registration: str, config: dict[str, Any], run: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    """How the response was scored: by code, with the registered rules and files."""
    scorer = {"function": "fault_outcome" if kind == "fault" else "score_proposal", "path": SCORER, "registered_at_commit": run["prereg_commit"]}
    if kind == "ladder":
        return {"registered": score(response, config), "made_by": "code: fixed scoring rules applied to the response; no judgement",
                "scorer": scorer, "rules": {path: sha256(REPO / path) for path in selection_rules(registration, config)}}
    faults = config["paths"]["faults"]
    case = next(case for case in load(REPO / faults)["cases"] if case["id"] == run["case"])
    return {"registered": fault_outcome(response, case, run["arm"]), "made_by": "code: a fixed text rubric applied to the response; no judgement",
            "scorer": scorer, "case": {"path": faults, "sha256": sha256(REPO / faults), "id": case["id"]}}


def supplied_evidence(kind: str, config: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    """The evidence version a trial had, and how it was supplied."""
    path = config["paths"]["evidence"]
    found = {"path": path, "manifest_sha256": sha256(REPO / path / "MANIFEST.json"), "altered_for_this_case": registered_case(config, run).get("mutation")}
    if kind == "ladder":
        supplied = config["arms"][run["arm"]]["evidence"]
        return {"supplied": supplied} if supplied == "none" else {"supplied": supplied, **found}
    return found


def registered_case(config: dict[str, Any], run: dict[str, Any]) -> dict[str, Any]:
    """The registered fault case of a run; a factor-selection run has none."""
    if not run.get("case"):
        return {}
    return next(case for case in load(REPO / config["paths"]["faults"])["cases"] if case["id"] == run["case"])


def assemble(account: dict[str, Any], runs: list[dict[str, Any]], run: dict[str, Any], texts: dict[str, str], calls: list[dict[str, Any]],
             present: dict[str, bool], changes: bool | None = None, kind: str = "fault") -> dict[str, Any]:
    """The record of one run, from the registered account, its texts, its tool calls, and the facts only its files hold."""
    config = load(REPO / account["configuration"])
    report = account["reports"]["report"]
    attempts = [other for other in runs if other["trial_key"] == run["trial_key"]]
    response = json.loads(texts["response"])
    later = {"changes_if_reason_and_basis_are_pooled": changes, "note": "post hoc; it did not change the registered classification"} if kind == "fault" else {
        "note": "post hoc; provenance/reproduction/recipe_score_controls_2026-12-03.json scores every response again with the forms of a factor's name taken together"}
    return {
        "schema_version": 4,
        "status": STATUS,
        "account": {"index": ACCOUNTS[kind][0], "registration": account["configuration"], "report": report["path"],
                    "report_manifest_sha256": report["manifest_sha256"]},
        "trial": {"attempt": attempts.index(run) + 1, "attempts_for_this_slot": len(attempts),
                  "harness": f"{account['harness']} {config['execution']['cli_version']}",
                  **{key: run[key] for key in ("trial_key", "run_id", "arm", "case", "replicate", "model", "status", "started_at", "ended_at") if key in run}},
        "input": {
            "task": texts["task"], "system": texts["system"], "response_schema": json.loads(texts["schema"]),
            "evidence": supplied_evidence(kind, config, run),
            "also_present_but_not_included": present,
        },
        "tool_observations": calls,
        "response": response,
        "response_text": texts["response"],
        "classification": classification(kind, account["configuration"], config, run, response),
        "later_checks": later,
        "cannot_be_checked": "The model's answers, and those of any specialist session it started, cannot be regenerated: "
                             "the model is proprietary and its sampling is not repeatable.",
    }


def build(data_root: Path, trial_key: str, kind: str = "fault") -> dict[str, Any]:
    """Assemble the record of one slot's valid attempt, checking each part against its registered hash."""
    account, runs = registered_runs(kind)
    config = load(REPO / account["configuration"])
    run = next((run for run in runs if (run["trial_key"], run["phase"], run["status"]) == (trial_key, kind, "VALID")), None)
    if run is None:
        raise SystemExit(f"no valid {kind} trial {trial_key}; --kind picks the account")
    work = data_root / run["work_path"]
    children = sorted((work / "children").iterdir()) if (work / "children").is_dir() else []
    sessions = {"coordinator" if children else "main": work, **{child.name: child for child in children}}
    for folder in sessions.values():
        for path in (folder / name for name in SESSION_FILES):
            if path.exists() and sha256(path) != run["artifacts"][path.relative_to(data_root).as_posix()]:
                raise SystemExit(f"{path.name} is not the registered file")
    if load(work / "runtime.json")["cli_version"] != config["execution"]["cli_version"]:
        raise SystemExit("the harness version is not the registered one")
    case = registered_case(config, run)
    calls = sorted((row for name, folder in sessions.items() for row in observations(name, folder)), key=lambda row: row["timestamp"])
    for call, result in zip(calls, replay(calls, config["paths"]["evidence"], case)):
        call["result"] = call["result"] if call["tool"] == DELEGATE else result
    if not logs_match(calls, run):
        raise SystemExit("the tool calls do not match the registered logs")
    injected = [inspect_injected_context(lines(folder / "native.jsonl")) for folder in sessions.values()]
    texts = {key: (work / name).read_text(encoding="utf-8") for key, name in TEXTS.items()}
    present = {"operator_global_instructions": any(row["agents_md_injected"] for row in injected),
               "host_skill_list": any(row["host_skills_injected"] for row in injected)}
    changes = None
    if kind == "fault":
        changes = sealed_row(data_root, account["reports"]["fault_diagnostic"], "fault_interpretation.json", run["run_id"])["field_location_probe"]["changed"]
    record = assemble(account, runs, run, texts, calls, present, changes, kind)
    sealed = sealed_row(data_root, account["reports"]["report"], "fault_runs.json" if kind == "fault" else "ladder_runs.json", run["run_id"])
    if record["classification"]["registered"] != {key: sealed[key] for key in record["classification"]["registered"]}:
        raise SystemExit("the recomputed classification differs from the sealed one")
    return record


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A JSON object, refused if it repeats a key: a reader keeps the last one only."""
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("a JSON object repeats a key")
    return dict(pairs)


def check(record: dict[str, Any]) -> dict[str, bool]:
    """Compare a record with the tracked run register, and recompute its observations and classification.

    The register holds the hash of every input, answer and tool log, and the protocol pins the scorer, the cases and the
    evidence. Not checked, because only private session files or the sealed report show them: the two flags in
    "also_present_but_not_included" and the one in "later_checks".
    """
    kind = next((kind for kind, (index, _) in ACCOUNTS.items() if index == record["account"]["index"]), "fault")
    account, runs = registered_runs(kind)
    config = load(REPO / account["configuration"])
    run = next((run for run in runs if run["run_id"] == record["trial"]["run_id"]), None)
    if run is None:
        return {"run is in the registered account": False}
    given, observed = record["input"], record["tool_observations"]
    texts = {"task": given["task"], "system": given["system"], "response": record["response_text"],
             "schema": json.dumps(given["response_schema"], indent=2) + "\n"}
    digests = {key: hashlib.sha256(text.encode()).hexdigest() for key, text in texts.items()}
    evidence, paths = config["paths"]["evidence"], config["paths"]
    scoring = (SCORER, paths["faults"]) if kind == "fault" else (SCORER, SELECTION_SCORER, *selection_rules(account["configuration"], config))
    case = registered_case(config, run)
    expected = assemble(account, runs, run, texts, observed, given["also_present_but_not_included"],
                        record["later_checks"].get("changes_if_reason_and_basis_are_pooled"), kind)
    return {
        "run is in the registered account": True,
        "input and answer are the registered ones": digests == {key: run["artifacts"][f"{run['work_path']}/{name}"] for key, name in TEXTS.items()},
        "tool calls match the registered logs": logs_match(observed, run),
        "tool results can be recomputed": all(
            row["tool"] == DELEGATE or result == row["result"] for result, row in zip(replay(observed, evidence, case), observed)),
        "scorer, cases and evidence are the registered ones": all(
            pinned(config, path) for path in (*scoring, f"{evidence}/MANIFEST.json")),
        "classification matches": expected["classification"] == record["classification"],
        "everything else is as registered": json.dumps(expected, sort_keys=True) == json.dumps(record, sort_keys=True),
    }


def failed_checks(path: Path) -> list[str]:
    """The checks a record file fails; a file that cannot be read as a record fails as a whole."""
    try:
        found = check(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique))
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        return [f"not a readable record: {type(error).__name__}: {error}"]
    return [name for name, passed in found.items() if not passed]


def main() -> int:
    """Build records, or check them."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = ap.add_subparsers(dest="command", required=True)
    builder = commands.add_parser("build")
    builder.add_argument("--data-root", type=Path, required=True)
    builder.add_argument("--kind", choices=list(ACCOUNTS), default="fault")
    builder.add_argument("--trial-key")
    builder.add_argument("--output", type=Path, required=True)
    commands.add_parser("check").add_argument("records", type=Path, nargs="+")
    args = ap.parse_args()
    if args.command == "check":
        failed = {str(path): names for path in args.records if (names := failed_checks(path))}
        print(json.dumps({"records": len(args.records), "failed": failed}, indent=2))
        return 1 if failed else 0
    if any((folder / ".git").exists() for folder in (args.output.resolve(), *args.output.resolve().parents)):
        raise SystemExit("write trial records outside any Git checkout: they go into the deposit, not into Git")
    args.output.mkdir(parents=True, exist_ok=True)
    slots = sorted({run["trial_key"] for run in registered_runs(args.kind)[1] if run["phase"] == args.kind})
    written = 0
    for key in [args.trial_key] if args.trial_key else slots:
        target = args.output / f"{key.replace(':', '_')}.json"
        if not target.exists():
            record = build(args.data_root, key, args.kind)
            target.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            written += 1
    print(f"wrote {written} records to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
