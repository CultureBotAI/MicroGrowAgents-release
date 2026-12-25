"""Historical re-certification pins a projection without rewriting a run (#869)."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from microgrowagents.analysis.agentic_evidence import digest
from tests.test_codex_dispatch_audit import bundle, write_events
from tests.test_codex_program_runtime import trace
from tests.test_codex_provenance_registration import write_json

pytest_plugins = ["tests.test_codex_provenance_registration"]


def failed_account(account):
    """A real minimal wire account with a reported terminal JavaScript exception."""
    from codex_runtime import value_hash
    from codex_tool_policy import POLICY_ID, registered_policy
    from run_codex_program import retained_artifact_paths

    _, config, cfg, ledger, _, _, _ = account
    root = cfg.parent
    raw = json.loads(ledger.read_text())
    work = root / raw["work_path"]
    model = "gpt-6-astra"
    config["models"] = {"primary": model}
    config["sampling"]["runs_per_activity_primary"] = 1
    config["paths"].update(tool_policy="policy.json", d1_rules="rules.yaml")
    config["execution"]["tool_policy_id"] = POLICY_ID
    write_json(
        root / "faults.json", {"models": [], "arms": [], "cases": [], "runs_per_model_arm_case": 0}
    )
    write_json(
        root / "activities.json",
        {"activities": [{"key": "example", "requires_reconstruction_acceptance": False}]},
    )
    (root / "rules.yaml").write_text("molar_masses: {}\n")
    catalog = {
        "models": [
            {
                "slug": name,
                "apply_patch_tool_type": None,
                "shell_type": "disabled",
                "experimental_supported_tools": [],
            }
            for name in (model, "gpt-5.6-sol")
        ]
    }
    write_json(root / "catalog.json", catalog)
    write_json(work / "model_catalog.json", catalog)
    write_json(
        root / "policy.json",
        {
            "id": POLICY_ID,
            "catalog_path": "catalog.json",
            "catalog_sha256": digest(root / "catalog.json"),
        },
    )
    runtime = {
        "model": model,
        "arm": "L2",
        "historical": True,
        "cli_version": "0.154.0",
        "tool_policy": registered_policy(root, "policy.json", model, "L2"),
    }
    write_json(work / "runtime.json", runtime)
    answer = {"decisions": {"conclusion_class": "limited"}}
    write_json(work / "answer.json", answer)
    write_json(work / "schema.json", {"type": "object", "required": ["decisions"]})
    stream, native, _ = trace()
    native[1]["payload"]["model"] = model
    source = "text(await tools.mcp__evidence__list_evidence({})); throw new TypeError('row');"
    native[2]["payload"]["input"] = source
    error = "TypeError: row\n    at exec_main.mjs:1:63"
    native[3]["payload"]["output"] = [{"type": "input_text", "text": "Script error:\n" + error}]
    native[4]["payload"]["content"][0]["text"] = json.dumps(answer)
    value = {"files": []}
    for row in stream:
        item = row.get("item", {})
        if item.get("type") == "mcp_tool_call":
            item.update(tool="list_evidence", arguments={})
            if item.get("result"):
                item["result"]["content"][0]["text"] = json.dumps(value)
        elif item.get("type") == "agent_message":
            item["text"] = json.dumps(answer)
    base, events = bundle(work)
    events[0]["payload"]["model"] = model
    request = base / events[0]["payload"]["request_payload"]["path"]
    write_json(request, {"model": model})
    events[2]["payload"]["source_js"] = source
    invocation = base / events[3]["payload"]["invocation_payload"]["path"]
    write_json(
        invocation,
        {
            "tool_name": "list_evidence",
            "tool_namespace": "mcp__evidence",
            "payload": {"type": "function", "arguments": "{}"},
        },
    )
    result_path = base / events[4]["payload"]["result_payload"]["path"]
    write_json(
        result_path,
        {
            "type": "code_mode_response",
            "value": {"content": [{"type": "text", "text": json.dumps(value)}], "isError": False},
        },
    )
    result = {"response": {"Result": {"cell_id": "1", "content_items": [], "error_text": error}}}
    write_json(base / "payloads/error.json", result)
    events[5]["payload"].update(status="failed", response_payload={"path": "payloads/error.json"})
    initial = copy.deepcopy(events[5])
    initial["payload"]["type"] = "code_cell_initial_response"
    events.insert(5, initial)
    for index, event in enumerate(events, 1):
        event["seq"] = index
    write_events(base, events)
    for name, rows in (("stream.jsonl", stream), ("native.jsonl", native)):
        (work / name).write_text("".join(json.dumps(row) + "\n" for row in rows))
    write_json(
        work / "server_tool_calls.jsonl",
        {
            "tool": "list_evidence",
            "input_sha256": value_hash({}),
            "output_sha256": value_hash(value),
        },
    )
    write_json(work / "model_calls.jsonl", {"model": model, "tool_use": ["list_evidence"]})
    raw.pop("case")
    raw.update(
        phase="historical",
        activity="example",
        arm="L2",
        model=model,
        trial_key="historical:L2:primary::example:0",
        status="INVALID_TRACE",
        exit_code=0,
        trace_errors=["code cell lacks a unique completed lifecycle"],
    )
    raw["artifacts"] = {str(p.relative_to(root)): digest(p) for p in retained_artifact_paths(work)}
    projection = root / "outputs/codex/audit_amendments/revised/invented/decisions.json"
    write_json(projection, {"conclusion_class": "limited"})
    amendment = {
        "prereg_id": "revised",
        "runs": [],
        "recertify_reported_cell_error": [
            {
                "run_id": raw["run_id"],
                "projection": {
                    "path": str(projection.relative_to(root)),
                    "sha256": digest(projection),
                },
            }
        ],
    }
    config["prereg_id"] = "revised"
    config["paths"]["carry_forward"] = "carry.json"
    return root, config, ledger, work, raw, amendment, projection


@pytest.mark.parametrize(
    "change",
    [
        None,
        "unlisted",
        "duplicate",
        "overlap",
        "wrong_error",
        "wrong_phase",
        "wrong_exit",
        "projection_missing",
        "projection_hash",
        "projection_value",
        "projection_inside_session",
        "projection_escape",
        "native_receipt",
        "runtime_scope",
    ],
)
def test_historical_audit_correction_preserves_original_and_pins_derived_decisions(account, change):
    from run_codex_program import retained_artifact_paths, validated_runs

    root, config, ledger, work, raw, amendment, projection = failed_account(account)
    entry = amendment["recertify_reported_cell_error"][0]
    if change == "unlisted":
        entry["run_id"] = "unlisted"
    elif change == "duplicate":
        amendment["recertify_reported_cell_error"].append(copy.deepcopy(entry))
    elif change == "overlap":
        amendment["recertify_presend_recovery"] = [raw["run_id"]]
    elif change == "wrong_error":
        raw["trace_errors"].append("different failure")
    elif change == "wrong_phase":
        raw["phase"] = "fault"
    elif change == "wrong_exit":
        raw["exit_code"] = 1
    elif change == "projection_missing":
        projection.unlink()
    elif change == "projection_hash":
        entry["projection"]["sha256"] = "changed"
    elif change == "projection_value":
        write_json(projection, {"conclusion_class": "different"})
        entry["projection"]["sha256"] = digest(projection)
    elif change == "projection_inside_session":
        target = work / "derived.json"
        target.write_bytes(projection.read_bytes())
        entry["projection"]["path"] = str(target.relative_to(root))
    elif change == "projection_escape":
        entry["projection"]["path"] = "../outside.json"
    elif change == "native_receipt":
        p = work / "native.jsonl"
        p.write_text(p.read_text().replace("Script error:", "Changed error:"))
    elif change == "runtime_scope":
        p = work / "runtime.json"
        runtime = json.loads(p.read_text())
        runtime["historical"] = False
        write_json(p, runtime)
    raw["artifacts"] = {str(p.relative_to(root)): digest(p) for p in retained_artifact_paths(work)}
    write_json(work / "record.json", raw)
    write_json(ledger, raw)
    original = ledger.read_bytes()
    amendment["runs"] = [
        {
            "run_id": raw["run_id"],
            "cohort": raw["cohort"],
            "prereg_commit": raw["prereg_commit"],
            "record_sha256": hashlib.sha256(
                json.dumps(raw, sort_keys=True, allow_nan=False).encode()
            ).hexdigest(),
        }
    ]
    amendment["register_prefix"] = {
        "path": str(ledger.relative_to(root)),
        "size_bytes": len(original),
        "sha256": hashlib.sha256(original).hexdigest(),
    }
    write_json(root / "carry.json", amendment)
    if change:
        with pytest.raises(ValueError):
            validated_runs(root, config, [raw], "new-commit")
    else:
        result = validated_runs(root, config, [raw], "new-commit")[0]
        assert result["status"] == "VALID"
        assert result["original_status"] == "INVALID_TRACE"
        assert result["dispatch_failed_cells"] == 1
        assert result["decisions_path"] == str(projection.relative_to(root))
        assert result["artifacts"][result["decisions_path"]] == digest(projection)
        assert result["artifacts"] == {
            **raw["artifacts"],
            result["decisions_path"]: digest(projection),
        }
    assert ledger.read_bytes() == original
    assert json.loads((work / "record.json").read_text()) == raw
