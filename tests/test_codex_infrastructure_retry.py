"""Regression for #872: a pinned host interruption permits one unchanged replacement."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone

import pytest

from microgrowagents.analysis.agentic_evidence import digest
from tests.test_codex_provenance_registration import write_json

pytest_plugins = ["tests.test_codex_provenance_registration"]


@pytest.fixture
def interrupted(account):
    from run_codex_program import retained_artifact_paths

    _, config, cfg, ledger, _, _, _ = account
    root = cfg.parent
    raw = json.loads(ledger.read_text())
    work = root / raw["work_path"]
    config.update(prereg_id="amended")
    config["sampling"]["runs_per_activity_primary"] = 1
    config["execution"]["max_evidence_calls"] = 24
    config["paths"]["carry_forward"] = "carry.json"
    write_json(
        root / "faults.json", {"models": [], "arms": [], "cases": [], "runs_per_model_arm_case": 0}
    )
    write_json(
        root / "activities.json",
        {"activities": [{"key": "example", "requires_reconstruction_acceptance": False}]},
    )
    start = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()

    def stamp(seconds):
        return datetime.fromtimestamp(start + seconds, timezone.utc).isoformat()

    (work / "answer.json").unlink()
    (work / "input.txt").write_text("frozen prompt\n")
    (work / "system.txt").write_text("frozen system\n")
    write_json(work / "schema.json", {"type": "object"})
    for filename in ("stream.jsonl", "native.jsonl"):
        rows = [json.loads(line) for line in (work / filename).read_text().splitlines()]
        rows = [
            row
            for row in rows
            if row.get("type") != "turn.completed"
            and row.get("item", {}).get("type") != "agent_message"
            and row.get("payload", {}).get("channel") != "final"
        ]
        (work / filename).write_text("".join(json.dumps(row) + "\n" for row in rows))
    runtime = {
        "model": raw["model"],
        "arm": "L2",
        "historical": True,
        "deadline": start + 1200,
        "cli_version": "0.154.0",
    }
    write_json(work / "runtime.json", runtime)
    raw.pop("case")
    raw.update(
        phase="historical",
        activity="example",
        arm="L2",
        trial_key="historical:L2:primary::example:0",
        status="INVALID_TRACE",
        exit_code=0,
        started_at=stamp(0),
        ended_at=stamp(1801),
        prompt_sha256=digest(work / "input.txt"),
        shared_evidence_calls=1,
        trace_errors=[f"[Errno 2] No such file or directory: '{work / 'answer.json'}'"],
    )
    stop = root / "outputs/codex/audit_amendments/stop.json"
    write_json(
        stop,
        {
            "run_id": raw["run_id"],
            "deadline": runtime["deadline"],
            "at_utc": stamp(1800),
            "original_ledger_sha256": hashlib.sha256(b"").hexdigest(),
            "original_started_record": {
                "status": "STARTED",
                "started_at": raw["started_at"],
                "model": raw["model"],
                "prompt_sha256": raw["prompt_sha256"],
            },
        },
    )
    host = root / "host.json"
    write_json(
        host,
        {
            "events": [
                {"at_utc": stamp(180), "event": "Sleep"},
                {"at_utc": stamp(1790), "event": "Wake"},
            ]
        },
    )
    entry = {
        "run_id": raw["run_id"],
        "registration": "amended",
        "trial_key": raw["trial_key"],
        "maximum_replacement_attempts": 1,
        "stop_receipt": {"path": str(stop.relative_to(root)), "sha256": digest(stop)},
        "host_sleep": {"path": str(host.relative_to(root)), "sha256": digest(host)},
    }
    prior = {"prereg_id": "amended", "runs": [], "infrastructure_retries": [entry]}

    def save():
        raw["artifacts"] = {
            str(p.relative_to(root)): digest(p) for p in retained_artifact_paths(work)
        }
        write_json(work / "record.json", raw)
        write_json(ledger, raw)
        prior["runs"] = [
            {
                "run_id": raw["run_id"],
                "cohort": raw["cohort"],
                "prereg_commit": raw["prereg_commit"],
                "record_sha256": hashlib.sha256(
                    json.dumps(raw, sort_keys=True, allow_nan=False).encode()
                ).hexdigest(),
            }
        ]
        prior["register_prefix"] = {
            "path": str(ledger.relative_to(root)),
            "sha256": digest(ledger),
            "size_bytes": ledger.stat().st_size,
        }
        write_json(root / "carry.json", prior)

    save()
    return root, config, raw, work, prior, stop, host, save


def audited(case):
    from run_codex_program import validated_runs

    root, config, raw, *_ = case
    return validated_runs(root, config, [raw], "new-commit")


def test_registered_interruption_remains_invalid_and_gets_one_input_pinned_replacement(interrupted):
    rows = audited(interrupted)
    assert rows[0]["status"] == rows[0]["original_status"] == "INVALID_TRACE"
    authorization = rows[0]["infrastructure_retry"]
    assert authorization["run_id"] == interrupted[2]["run_id"]
    from codex_infrastructure_audit import replacement_context, verify_replacement_input

    eligible, replacement = replacement_context(interrupted[2], rows)
    assert eligible == [] and replacement == authorization
    work = interrupted[3]
    verify_replacement_input(
        authorization,
        (work / "input.txt").read_text(),
        (work / "system.txt").read_text(),
        json.loads((work / "schema.json").read_text()),
    )
    for field in ("prompt", "system", "schema"):
        args = [
            (work / "input.txt").read_text(),
            (work / "system.txt").read_text(),
            json.loads((work / "schema.json").read_text()),
        ]
        args[("prompt", "system", "schema").index(field)] = {} if field == "schema" else "changed"
        with pytest.raises(ValueError, match="replacement input"):
            verify_replacement_input(authorization, *args)
    for status in ("INVALID_OUTPUT", "INVALID_TRACE", "TIMEOUT", "VALID"):
        later = {**rows[0], "run_id": "replacement", "status": status, "infrastructure_retry": None}
        eligible, replacement = replacement_context(interrupted[2], [*rows, later])
        assert len(eligible) == 2 and replacement is None


@pytest.mark.parametrize(
    "change",
    [
        "receipt_hash",
        "wrong_run",
        "no_sleep",
        "no_expiry",
        "native_final",
        "answer",
        "duplicate",
        "unpinned",
    ],
)
def test_infrastructure_exception_rejects_unproved_or_ambiguous_interruptions(interrupted, change):
    _, _, raw, work, prior, stop, host, save = interrupted
    entry = prior["infrastructure_retries"][0]
    if change == "receipt_hash":
        entry["stop_receipt"]["sha256"] = "0" * 64
    elif change == "wrong_run":
        value = json.loads(stop.read_text())
        value["run_id"] = "another"
        write_json(stop, value)
        entry["stop_receipt"]["sha256"] = digest(stop)
    elif change == "no_sleep":
        write_json(host, {"events": []})
        entry["host_sleep"]["sha256"] = digest(host)
    elif change == "no_expiry":
        value = json.loads(work.joinpath("runtime.json").read_text())
        value["deadline"] += 3600
        write_json(work / "runtime.json", value)
    elif change == "native_final":
        with (work / "native.jsonl").open("a") as stream:
            stream.write(json.dumps({"payload": {"role": "assistant", "channel": "final"}}) + "\n")
    elif change == "answer":
        write_json(work / "answer.json", {"ok": True})
    elif change == "duplicate":
        prior["infrastructure_retries"].append(copy.deepcopy(entry))
    elif change == "unpinned":
        entry["run_id"] = "foreign"
    save()
    with pytest.raises(ValueError, match="infrastructure|interruption"):
        audited(interrupted)


def test_raw_retry_flags_cannot_self_authorize(interrupted):
    _, _, raw, _, prior, _, _, save = interrupted
    prior["infrastructure_retries"] = []
    raw["infrastructure_retry"] = {"run_id": raw["run_id"], "registration": "forged"}
    save()
    assert audited(interrupted)[0].get("infrastructure_retry") is None


@pytest.mark.parametrize(
    "change",
    ["missing_label", "wrong_source", "wrong_registration", "foreign_trial", "second_attempt"],
)
def test_replacement_record_must_identify_the_single_registered_exception(interrupted, change):
    from codex_infrastructure_audit import verify_replacement_records

    source = audited(interrupted)[0]
    entries = interrupted[4]["infrastructure_retries"]
    replacement = {
        **source,
        "run_id": "fresh",
        "infrastructure_retry": None,
        "infrastructure_replacement": {
            "source_run_id": source["run_id"],
            "registration": "amended",
        },
    }
    verify_replacement_records([source, replacement], entries)
    if change == "missing_label":
        replacement.pop("infrastructure_replacement")
    elif change == "wrong_source":
        replacement["infrastructure_replacement"]["source_run_id"] = "foreign"
    elif change == "wrong_registration":
        replacement["infrastructure_replacement"]["registration"] = "foreign"
    elif change == "foreign_trial":
        replacement["trial_key"] = "historical:L2:primary::another:0"
    rows = [source, replacement]
    if change == "second_attempt":
        rows.append({**replacement, "run_id": "extra"})
    with pytest.raises(ValueError, match="infrastructure replacement"):
        verify_replacement_records(rows, entries)
