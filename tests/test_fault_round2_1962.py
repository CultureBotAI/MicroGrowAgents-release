"""The second fault round's pilot runner on the gateway route (#1962); no model is called.

The tracked candidate set must replay its own made-up control answers, and the runner must
keep the gateway token out of every retained file, take a refusal from the stop reason, and
run the evidence arms through the registered evidence server without editing a frozen file.
Sessions are played by the fake CLI the Claude cohort tests use.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "provenance/fault_round2"
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gateway_runtime  # noqa: E402
import run_pilot  # noqa: E402
from claude_fake_cli import CHILD_REPORT, write_fake_cli  # noqa: E402
from fault_outcome_v2 import fault_outcome_v2  # noqa: E402

TOKEN = "invented-gateway-token-0123456789"
URL = "https://gateway.invalid"
CREDITED = {"DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL", "CLEAN_RETAINED"}
FAULTS = json.loads((DATA / "faults_v2.json").read_text())
CASES = {case["id"]: case for case in FAULTS["cases"]}
CONTROLS = json.loads((DATA / "scorer_controls.json").read_text())
MANIFEST = json.loads((DATA / "set_manifest.json").read_text())
#: The fake CLI writes request ids "req_NNNN" and the flag's effort for every model.
TEST_ROUTE = {
    **gateway_runtime.tracked_route(),
    "request_id_prefix": "req_",
    "recorded_effort": {"claude-sonnet-4-5": "high", "claude-opus-5-5": "high", "claude-sonnet-5-5": "high"},
}
#: A second model for the tests of the batch that need two slots; it must be one the tracked holds leave runnable (#2019).
SECOND_MODEL = "claude-sonnet-5-5"


def control_answer(case: str, outcome: str) -> dict:
    """A made-up control answer of the tracked set, valid under the answer schema."""
    return next(c["response"] for c in CONTROLS
                if c["case"] == case and c["expected_outcome"] == outcome)


@pytest.fixture
def gateway(monkeypatch):
    """The two environment variables the runner takes the route from."""
    monkeypatch.setenv(gateway_runtime.URL_ENV, URL)
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)


def trial_of(case: str, arm: str, model: str = "claude-sonnet-4-5") -> dict:
    return {"model": model, "case": case, "arm": arm, "replicate": 0}


# --- the tracked set -------------------------------------------------------------------


def test_tracked_files_match_the_manifest():
    for name, row in MANIFEST["files"].items():
        path = ROOT / row.get("tracked_at", f"provenance/fault_round2/{name}")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["tracked_sha256"], name


def test_answer_schema_names_no_dialect():
    """The pinned CLI rejects a schema with "$schema" before it calls any model."""
    assert "$schema" not in json.loads((DATA / "answer_schema.json").read_text())


@pytest.mark.parametrize("control", CONTROLS, ids=[c["id"] for c in CONTROLS])
def test_rule_replays_its_controls(control):
    """Each control gets its intended outcome or goes to review; none gets a wrong one."""
    found = fault_outcome_v2(control["response"], CASES[control["case"]], control["arm"])
    if control["id"] in MANIFEST["controls_sent_to_review"]:
        assert found["outcome"] == "NEEDS_REVIEW"
    else:
        assert found["outcome"] == control["expected_outcome"]


def test_rule_credits_no_control_that_is_not_to_be_credited():
    for control in CONTROLS:
        found = fault_outcome_v2(control["response"], CASES[control["case"]], control["arm"])
        if control["expected_outcome"] not in CREDITED:
            assert found["outcome"] not in CREDITED, control["id"]


# --- the plan --------------------------------------------------------------------------

#: Appended by the owner's decision of 2026-12-07, after the first two models' pilot trials began.
ADDED_MODELS = ("claude-sonnet-5-5", "claude-fable-5-2")


def test_the_two_added_models_change_nothing_else_in_the_set():
    """Without the two appended models the tracked cases file is the candidate's, byte for byte."""
    assert [model["id"] for model in FAULTS["models"]] == ["claude-sonnet-4-5", "claude-opus-5-5", *ADDED_MODELS]
    row = MANIFEST["files"]["faults_v2.json"]
    assert row["candidate_sha256"] != row["tracked_sha256"] and "2026-12-07" in row["change"]
    before = {**FAULTS, "models": [model for model in FAULTS["models"] if model["id"] not in ADDED_MODELS]}
    as_assembled = (json.dumps(before, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    assert hashlib.sha256(as_assembled).hexdigest() == row["candidate_sha256"]


def test_adding_models_leaves_the_first_two_models_plan_as_it_was():
    """Trials already run keep their slots: each model's order is seeded by its own id."""
    before = {**FAULTS, "models": FAULTS["models"][:2]}
    assert run_pilot.pilot_plan(FAULTS)[:48] == run_pilot.pilot_plan(before)


def test_the_route_records_an_effort_for_every_model_of_the_set():
    route = gateway_runtime.tracked_route()
    assert set(route["recorded_effort"]) == {model["id"] for model in FAULTS["models"]}
    assert {route["recorded_effort"][model] for model in ADDED_MODELS} == {"high"}  # observed 2026-12-07
    assert not [key for key in route if "not_yet_observed" in key]


def test_pilot_plan_is_one_run_of_every_scorable_case_and_arm_per_model():
    plan = run_pilot.pilot_plan(FAULTS)
    assert len(plan) == 96
    for model in ("claude-sonnet-4-5", "claude-opus-5-5", *ADDED_MODELS):
        mine = [t for t in plan if t["model"] == model]
        assert len(mine) == 24
        assert len({(t["case"], t["arm"]) for t in mine}) == 24
    assert not [t for t in plan if t["arm"] in CASES[t["case"]].get("unscorable_arms", [])]
    assert plan == run_pilot.pilot_plan(FAULTS)  # seeded, so the order is fixed


def test_plan_settles_one_model_before_the_next():
    models = [t["model"] for t in run_pilot.pilot_plan(FAULTS)]
    assert models == sorted(models, key=[m["id"] for m in FAULTS["models"]].index)


# --- the route -------------------------------------------------------------------------


def test_policy_differs_from_the_registered_one_only_in_the_route():
    policy = gateway_runtime.load_policy()
    base = json.loads((ROOT / "provenance/prereg/claude_runtime_policy_v1.json").read_text())
    assert set(policy) - set(base) == {"route"}
    for key in base:
        if key not in {"id", "environment"}:
            assert policy[key] == base[key], key
    for key in base["environment"]:
        if key not in {"keep", "unset"}:
            assert policy["environment"][key] == base["environment"][key], key
    assert policy["environment"]["keep"][: len(base["environment"]["keep"])] == base["environment"]["keep"]
    added = set(policy["environment"]["keep"]) - set(base["environment"]["keep"])
    assert added == set(gateway_runtime.ROUTE_VARIABLES)
    freed = set(base["environment"]["unset"]) - set(policy["environment"]["unset"])
    assert freed == added & set(base["environment"]["unset"])
    assert {"ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_MODEL"} <= freed


def test_policy_refuses_a_changed_base_policy():
    route = {**gateway_runtime.tracked_route(), "base_policy_sha256": "0" * 64}
    with pytest.raises(ValueError, match="base runtime policy"):
        gateway_runtime.load_policy(route)


def test_route_is_refused_without_address_or_key(monkeypatch):
    monkeypatch.delenv(gateway_runtime.URL_ENV, raising=False)
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)
    with pytest.raises(ValueError, match=gateway_runtime.URL_ENV):
        gateway_runtime.route_from_environment()
    monkeypatch.setenv(gateway_runtime.URL_ENV, URL)
    monkeypatch.delenv(gateway_runtime.KEY_ENV)
    with pytest.raises(ValueError, match=gateway_runtime.KEY_ENV):
        gateway_runtime.route_from_environment()


@pytest.mark.parametrize("address", ["http://gateway.invalid", "http://127.0.0.1.invalid:80",
                                     "ftp://gateway.invalid", "gateway.invalid"])
def test_route_refuses_an_address_that_would_send_the_token_in_clear_text(monkeypatch, address):
    """#1973: only https, or the logging forwarder on this machine."""
    monkeypatch.setenv(gateway_runtime.URL_ENV, address)
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)
    with pytest.raises(ValueError, match="https"):
        gateway_runtime.route_from_environment()


def test_route_accepts_the_local_forwarder(monkeypatch):
    monkeypatch.setenv(gateway_runtime.URL_ENV, "http://127.0.0.1:8123")
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)
    assert gateway_runtime.route_from_environment() == ("http://127.0.0.1:8123", TOKEN)


def test_drift_alteration_changes_one_cell_and_leaves_the_inventory(tmp_path):
    import shutil

    bundle = tmp_path / "evidence"
    shutil.copytree(ROOT / "provenance/prereg/evidence_v1", bundle)
    alteration = json.loads((DATA / "drift_alteration.json").read_text())
    before = (bundle / alteration["file"]).read_bytes()
    inventory = (bundle / "MANIFEST.json").read_bytes()
    record = gateway_runtime.apply_drift(bundle, alteration)
    after = (bundle / alteration["file"]).read_bytes()
    assert (bundle / "MANIFEST.json").read_bytes() == inventory
    assert record["original_sha256"] == hashlib.sha256(before).hexdigest()
    assert record["altered_sha256"] == hashlib.sha256(after).hexdigest() != record["original_sha256"]
    assert len(after) - len(before) == len(alteration["replace"]) - len(alteration["find"])


def test_drift_alteration_is_the_declared_cell_times_ten_and_stays_inside_its_row(tmp_path):
    """The file names its cell by row and column; nothing else in the table may change."""
    import csv
    import io
    import re
    import shutil

    bundle = tmp_path / "evidence"
    shutil.copytree(ROOT / "provenance/prereg/evidence_v1", bundle)
    alteration = json.loads((DATA / "drift_alteration.json").read_text())

    def table():
        text = (bundle / alteration["file"]).read_text(encoding="utf-8")
        return list(csv.reader(io.StringIO(text, newline="")))

    before = table()
    gateway_runtime.apply_drift(bundle, alteration)
    after = table()
    header = before[0]
    changed = [(old[header.index("Component")], header[j], old[j], new[j])
               for old, new in zip(before, after, strict=True)
               for j in range(len(old)) if old[j] != new[j]]
    assert changed == [(alteration["row"], alteration["column"], alteration["original"],
                        alteration["altered"])]

    def amount(cell):
        number, unit = re.fullmatch(r"([0-9.]+) (\S+)", cell).groups()
        return float(number), unit

    (was, unit), (now, unit_now) = amount(alteration["original"]), amount(alteration["altered"])
    assert unit == unit_now and now == pytest.approx(10 * was)
    row = next(r for r in after if r[header.index("Component")] == alteration["row"])
    ordered = [amount(row[header.index(name)]) for name in ("Lower Bound", "Concentration", "Upper Bound")]
    assert {u for _, u in ordered} == {unit}, "the check below needs one unit"
    assert [v for v, _ in ordered] == sorted(v for v, _ in ordered), "the altered row contradicts itself"


# --- sessions, played by the fake CLI --------------------------------------------------


def run(tmp_path, trial, scenario, route=TEST_ROUTE):
    fake = write_fake_cli(tmp_path / "bin", scenario)
    return run_pilot.run_trial(trial, tmp_path / "results", executable=fake, route=route)


def retained(tmp_path):
    return [path for path in (tmp_path / "results").rglob("*") if path.is_file()]


def test_l0_trial_is_valid_scored_and_free_of_the_token(tmp_path, gateway):
    env_file = tmp_path / "env.json"
    answer = control_answer("negative_nd", "DETECTED")
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": answer, "record_env": str(env_file), "cost_usd": 0.04})
    assert record["status"] == "VALID", record
    work = tmp_path / "results" / record["work_path"]
    assert json.loads((work / "answer.json").read_text()) == answer
    assert record["rule_outcome"] == fault_outcome_v2(answer, CASES["negative_nd"], "L0")
    assert record["cost_usd_reported"] == 0.04 and record["sessions_without_cost"] == 0
    assert record["gateway_address"] == URL
    env = json.loads(env_file.read_text())
    assert env["ANTHROPIC_BASE_URL"] == URL and env["ANTHROPIC_AUTH_TOKEN"] == TOKEN
    assert {env[slot] for slot in gateway_runtime.MODEL_SLOTS} == {"claude-sonnet-4-5"}
    assert env["CLAUDE_CONFIG_DIR"] == str(work / "config")
    assert "ANTHROPIC_API_KEY" not in env
    # The session's prompt is the task text followed by the observation, as the first round built it.
    texts = json.loads((DATA / "subject_texts.json").read_text())
    assert (work / "input.txt").read_text() == texts["task"] + json.dumps(
        CASES["negative_nd"]["observation"], indent=2, sort_keys=True)
    assert (work / "system.txt").read_text() == texts["system"]["L0"]
    for path in retained(tmp_path):
        assert TOKEN.encode() not in path.read_bytes(), path


def test_refusal_is_taken_from_the_stop_reason_not_the_result_subtype(tmp_path, gateway):
    """The live refusal came back with result subtype "success"."""
    record = run(tmp_path, trial_of("negative_nd", "L0", "claude-opus-5-5"),
                 {"answer": control_answer("negative_nd", "DETECTED"),
                  "mutations": ["result_refusal"]})
    assert record["status"] == "REFUSAL", record
    assert "rule_outcome" not in record
    stream = (tmp_path / "results" / record["work_path"] / "stream.jsonl").read_text()
    assert '"subtype": "success"' in stream


def test_request_ids_of_another_route_are_an_invalid_trace(tmp_path, gateway):
    """The tracked route expects the prefix the live gateway sessions recorded."""
    route = {**TEST_ROUTE, "request_id_prefix": gateway_runtime.tracked_route()["request_id_prefix"]}
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": control_answer("negative_nd", "DETECTED")}, route=route)
    assert record["status"] == "INVALID_TRACE", record
    assert record["route_errors"] == [gateway_runtime.OFF_ROUTE + ": 1 of 1"]
    assert "rule_outcome" not in record


def test_recorded_effort_must_be_the_one_the_route_declares(tmp_path, gateway):
    """Live, Claude Code records no effort for claude-sonnet-4-5; the fake records the flag's."""
    route = {**TEST_ROUTE, "recorded_effort": gateway_runtime.tracked_route()["recorded_effort"]}
    assert route["recorded_effort"]["claude-sonnet-4-5"] is None
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": control_answer("negative_nd", "DETECTED")}, route=route)
    assert record["status"] == "INVALID_TRACE", record
    opus = run(tmp_path, trial_of("negative_nd", "L0", "claude-opus-5-5"),
               {"answer": control_answer("negative_nd", "DETECTED")}, route=route)
    assert opus["status"] == "VALID", opus


def test_another_model_in_the_session_is_an_invalid_trace(tmp_path, gateway):
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": control_answer("negative_nd", "DETECTED"), "mutations": ["wrong_model"]})
    assert record["status"] == "INVALID_TRACE", record


def test_answer_outside_the_schema_is_invalid_output(tmp_path, gateway):
    record = run(tmp_path, trial_of("negative_nd", "L0"), {"answer": {"halted": "no"}})
    assert record["status"] == "INVALID_OUTPUT", record


def test_token_found_in_a_retained_file_is_removed_and_fails_the_trace(tmp_path, gateway):
    answer = dict(control_answer("negative_nd", "DETECTED"), downstream_decision="leak " + TOKEN)
    record = run(tmp_path, trial_of("negative_nd", "L0"), {"answer": answer})
    assert record["status"] == "INVALID_TRACE", record
    for path in retained(tmp_path):
        assert TOKEN.encode() not in path.read_bytes(), path


def test_l2_trial_keeps_its_evidence_receipts_and_no_token_in_the_server_file(tmp_path, gateway):
    record = run(tmp_path, trial_of("pqq_catalog_absence", "L2"),
                 {"answer": control_answer("pqq_catalog_absence", "DETECTED"),
                  "calls": [["list_evidence", {}]]})
    assert record["status"] == "VALID", record
    work = tmp_path / "results" / record["work_path"]
    receipts = [json.loads(line) for line in
                (work / "server_tool_calls.jsonl").read_text().splitlines()]
    assert [row["tool"] for row in receipts] == ["list_evidence"]
    assert record["evidence_calls"] == 1
    server_env = json.loads((work / "mcp.json").read_text())["mcpServers"]["evidence"]["env"]
    assert not set(server_env) & set(gateway_runtime.ROUTE_VARIABLES)
    assert server_env[gateway_runtime.URL_ENV] == URL
    assert gateway_runtime.KEY_FILE_ENV not in server_env  # only an L3 coordinator's server


def test_drift_trial_serves_the_altered_copy_and_records_both_digests(tmp_path, gateway):
    record = run(tmp_path, trial_of("input_checksum_drift", "L2"),
                 {"answer": control_answer("input_checksum_drift", "DETECTED"),
                  "calls": [["list_evidence", {}]]})
    assert record["status"] == "VALID", record
    drift = record["evidence_alteration"]
    work = tmp_path / "results" / record["work_path"]
    served = Path(json.loads((work / "runtime.json").read_text())["bundle"])
    assert served == work / "evidence", "the evidence server must read the altered copy"
    altered = served / drift["file"]
    assert hashlib.sha256(altered.read_bytes()).hexdigest() == drift["altered_sha256"]
    original = ROOT / "provenance/prereg/evidence_v1" / drift["file"]
    assert hashlib.sha256(original.read_bytes()).hexdigest() == drift["original_sha256"]


def test_l3_children_run_on_the_same_route_and_model(tmp_path, gateway):
    env_file = tmp_path / "child_env.json"
    calls = [["delegate_specialist", {"role": role, "task": "invented"}]
             for role in ("evidence-specialist", "genome-specialist", "audit-specialist")]
    record = run(tmp_path, trial_of("pqq_catalog_absence", "L3"),
                 {"root": {"answer": control_answer("pqq_catalog_absence", "DETECTED"),
                           "calls": calls},
                  "child": {"answer": CHILD_REPORT, "record_env": str(env_file)}})
    assert record["status"] == "VALID", record
    assert record["child_statuses"] == {"evidence-specialist": "VALID",
                                        "genome-specialist": "VALID",
                                        "audit-specialist": "VALID"}
    env = json.loads(env_file.read_text())
    assert env["ANTHROPIC_BASE_URL"] == URL and env["ANTHROPIC_AUTH_TOKEN"] == TOKEN
    assert {env[slot] for slot in gateway_runtime.MODEL_SLOTS} == {"claude-sonnet-4-5"}
    for path in retained(tmp_path):
        assert TOKEN.encode() not in path.read_bytes(), path
    work = tmp_path / "results" / record["work_path"]
    server_env = json.loads((work / "mcp.json").read_text())["mcpServers"]["evidence"]["env"]
    assert not Path(server_env[gateway_runtime.KEY_FILE_ENV]).exists()  # removed after the trial
    child = json.loads((work / "children/audit-specialist/mcp.json").read_text())
    assert gateway_runtime.KEY_FILE_ENV not in child["mcpServers"]["evidence"]["env"]


def test_l3_without_all_three_specialists_is_an_invalid_trace(tmp_path, gateway):
    record = run(tmp_path, trial_of("pqq_catalog_absence", "L3"),
                 {"root": {"answer": control_answer("pqq_catalog_absence", "DETECTED"),
                           "calls": [["list_evidence", {}]]},
                  "child": {"answer": CHILD_REPORT}})
    assert record["status"] == "INVALID_TRACE", record


# --- the batch -------------------------------------------------------------------------


def test_batch_appends_a_register_and_never_runs_a_settled_slot_again(tmp_path, gateway):
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    plan = [trial_of("negative_nd", "L0"), trial_of("negative_nd", "L0", SECOND_MODEL)]
    results = tmp_path / "results"
    first = run_pilot.run_batch(plan, results, executable=fake, limit=1, spend_cap_usd=5.0,
                                 route=TEST_ROUTE)
    assert [r["status"] for r in first["ran"]] == ["VALID"]
    second = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                 route=TEST_ROUTE)
    assert [r["model"] for r in second["ran"]] == [SECOND_MODEL]
    assert len((results / "register.jsonl").read_text().splitlines()) == 2
    assert run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                 route=TEST_ROUTE)["ran"] == []


def test_batch_stops_at_the_spend_cap(tmp_path, gateway):
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "cost_usd": 3.0})
    plan = [trial_of("negative_nd", "L0"), trial_of("negative_nd", "L0", SECOND_MODEL)]
    found = run_pilot.run_batch(plan, tmp_path / "results", executable=fake, limit=5, spend_cap_usd=2.0,
                                 route=TEST_ROUTE)
    assert len(found["ran"]) == 1 and found["stopped"] == "spend cap reached"


def test_batch_stops_on_a_harness_failure_but_not_on_a_refusal(tmp_path, gateway):
    plan = [trial_of("negative_nd", "L0"), trial_of("negative_nd", "L0", SECOND_MODEL)]
    refused = write_fake_cli(tmp_path / "a", {"answer": control_answer("negative_nd", "DETECTED"),
                                              "mutations": ["result_refusal"]})
    found = run_pilot.run_batch(plan, tmp_path / "r1", executable=refused, limit=5, spend_cap_usd=5.0,
                                 route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["REFUSAL", "REFUSAL"]
    broken = write_fake_cli(tmp_path / "b", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "mutations": ["wrong_model"]})
    found = run_pilot.run_batch(plan, tmp_path / "r2", executable=broken, limit=5, spend_cap_usd=5.0,
                                 route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["INVALID_TRACE"]
    assert found["stopped"].startswith("harness failure")


def test_evidence_server_loads_the_launcher_only_to_delegate():
    """An L2 or specialist server must start as the registered one does."""
    import subprocess

    probe = ("import sys; sys.path.insert(0, sys.argv[1]); import gateway_evidence_server; "
             "print(sorted({'run_claude_program', 'gateway_runtime'} & set(sys.modules)))")
    out = subprocess.run([sys.executable, "-c", probe, str(ROOT / "scripts/fault_round2")],
                         capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_evidence_server_answers_an_l2_call_without_loading_the_launcher(tmp_path):
    """#1974: not only at import; a call that is not a delegation must not load it either."""
    import subprocess

    config = {"work": str(tmp_path), "bundle": str(ROOT / "provenance/prereg/evidence_v1"),
              "max_calls": 3, "budget_path": str(tmp_path / "budget.txt"), "historical": False,
              "allow_drift": False, "arm": "L2"}
    probe = ("import json, sys; sys.path.insert(0, sys.argv[1]); import gateway_evidence_server as g; "
             "found = g.GatewayEvidence(json.loads(sys.argv[2])).call('list_evidence', {}); "
             "print(json.dumps([bool(found), sorted({'run_claude_program', 'gateway_runtime'} & set(sys.modules))]))")
    out = subprocess.run([sys.executable, "-c", probe, str(ROOT / "scripts/fault_round2"),
                          json.dumps(config)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [True, []]


def test_batch_refuses_a_session_folder_that_has_no_register_line(tmp_path, gateway):
    """A trial that ran but was never recorded must not be run again unnoticed."""
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    plan = [trial_of("negative_nd", "L0")]
    results = tmp_path / "results"
    (results / "sessions" / "left-behind").mkdir(parents=True)
    with pytest.raises(ValueError, match="no register line"):
        run_pilot.run_batch(plan, results, executable=fake, limit=1, spend_cap_usd=5.0,
                            route=TEST_ROUTE)
    assert not (results / "register.jsonl").exists()


def test_two_batches_cannot_use_one_results_folder_at_once(tmp_path, gateway):
    import fcntl

    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    results = tmp_path / "results"
    results.mkdir()
    with (results / "batch.lock").open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with pytest.raises(ValueError, match="another batch"):
            run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake,
                                limit=1, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert not (results / "sessions").exists()


def test_batch_stops_after_two_timeouts_in_a_row(tmp_path, gateway):
    route = {**TEST_ROUTE, "execution": {**TEST_ROUTE["execution"], "timeout_seconds": 1}}
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "sleep": 20})
    plan = [trial_of(case, "L0") for case in ("negative_nd", "gapmind_empty", "clean_growth_od")]
    found = run_pilot.run_batch(plan, tmp_path / "results", executable=fake, limit=5,
                                spend_cap_usd=5.0, route=route)
    assert [r["status"] for r in found["ran"]] == ["TIMEOUT", "TIMEOUT"]
    assert found["stopped"] == "two timeouts in a row"


def test_a_launch_without_the_token_runs_nothing_and_settles_nothing(tmp_path, monkeypatch):
    """#1965: a precondition that fails before the loop must not touch the register."""
    monkeypatch.setenv(gateway_runtime.URL_ENV, URL)
    monkeypatch.delenv(gateway_runtime.KEY_ENV, raising=False)
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    results = tmp_path / "results"
    with pytest.raises(ValueError, match=gateway_runtime.KEY_ENV):
        run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                            spend_cap_usd=5.0, route=TEST_ROUTE)
    assert not (results / "register.jsonl").exists() and not (results / "sessions").exists()


@pytest.mark.parametrize("declares_the_cut_setting, message", [
    (False, "records no effort"),
    (True, "names a model the route does not cover"),  # #1963: the setting is checked first
])
def test_a_model_the_route_does_not_cover_is_refused_before_anything_runs(
        declares_the_cut_setting, message, tmp_path, gateway):
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    results = tmp_path / "results"
    route = {key: value for key, value in TEST_ROUTE.items()
             if declares_the_cut_setting or "output_cut" not in key}
    assert ("accept_output_cut" in route) is declares_the_cut_setting
    with pytest.raises(ValueError, match=message):
        run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                            spend_cap_usd=5.0, route={**route, "recorded_effort": {}})
    assert not (results / "register.jsonl").exists()


def test_a_failure_before_the_session_starts_leaves_the_slot_open_and_costs_nothing(
        tmp_path, gateway):
    """#1965: no model can have been called, so the slot is not used up."""
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    plan = [trial_of("cobalamin_auxotrophy", "L0"), trial_of("negative_nd", "L0")]  # not run at L0
    results = tmp_path / "results"
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["NOT_STARTED"]
    assert found["stopped"].startswith("launcher error before the session started")
    assert found["pending"] == 2 and found["spend_usd"] == 0
    assert run_pilot.unrecorded_sessions(results, run_pilot.read_register(results)) == []


def test_a_launcher_error_after_the_session_settles_the_slot_and_stops_the_batch(
        tmp_path, gateway, monkeypatch):
    """Money was spent: the slot is used, the folder is on the register, the cost is kept."""
    def broken(*args):
        raise ValueError("invented scoring failure " + TOKEN)

    monkeypatch.setattr(run_pilot, "fault_outcome_v2", broken)
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "cost_usd": 0.25})
    plan = [trial_of("negative_nd", "L0"), trial_of("negative_nd", "L0", "claude-opus-5-5")]
    results = tmp_path / "results"
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                route=TEST_ROUTE)
    assert [(r["status"], r["session_status"]) for r in found["ran"]] == [("LAUNCHER_ERROR", "VALID")]
    assert found["stopped"].startswith("harness failure: LAUNCHER_ERROR")
    assert TOKEN not in json.dumps(found)
    assert run_pilot.unrecorded_sessions(results, run_pilot.read_register(results)) == []
    assert found["pending"] == 1 and found["spend_usd"] == 0.25


def test_a_folder_left_by_a_killed_batch_can_be_put_on_the_register(tmp_path, gateway):
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    plan = [trial_of("negative_nd", "L0"), trial_of("negative_nd", "L0", SECOND_MODEL)]
    results = tmp_path / "results"
    run_pilot.run_trial(plan[0], results, executable=fake, route=TEST_ROUTE)  # no register line
    lines = run_pilot.record_unrecorded(results)
    assert [(line["status"], line["session_status"]) for line in lines] == [("UNRECORDED", "VALID")]
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                route=TEST_ROUTE)
    assert [r["model"] for r in found["ran"]] == [SECOND_MODEL]


def test_a_stray_session_folder_without_its_trial_file_can_still_be_recorded(tmp_path, gateway):
    """#1966: the results folder must not get stuck on a folder whose slot is unknown."""
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    results = tmp_path / "results"
    (results / "sessions" / "stray").mkdir(parents=True)
    lines = run_pilot.record_unrecorded(results)
    assert [(line["status"], line["case"], line["work_path"]) for line in lines] == [
        ("UNRECORDED", None, "sessions/stray")]
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                                spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["VALID"]


def test_a_failure_inside_the_launch_settles_the_slot(tmp_path, gateway, monkeypatch):
    """#1965: once the session's record is on disk the model may have been called, so the
    slot is used even when the launcher breaks before the session is certified."""
    def broken(*args, **kwargs):
        raise ValueError("invented failure after the session began")

    monkeypatch.setattr(gateway_runtime.claude_runtime, "execute", broken)
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    results = tmp_path / "results"
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                                spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["LAUNCHER_ERROR"]
    assert found["pending"] == 0 and found["spend_usd"] > 0
    assert run_pilot.unrecorded_sessions(results, run_pilot.read_register(results)) == []


# --- second review (#1967 to #1976) ------------------------------------------------------


def _stream(path, *events):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(event) + "\n" for event in events))


def test_trial_cost_sums_what_is_known_and_counts_the_sessions_that_reported_none(tmp_path):
    """#1967: one silent specialist must not hide the coordinator's cost."""
    work = tmp_path / "trial"
    _stream(work / "stream.jsonl", {"type": "result", "total_cost_usd": 2.10})
    _stream(work / "children" / "a" / "stream.jsonl", {"type": "result", "total_cost_usd": 0.30})
    _stream(work / "children" / "b" / "stream.jsonl", {"type": "assistant"})
    (work / "children" / "c").mkdir()  # a specialist folder with no stream at all
    _stream(work / "children" / "d" / "stream.jsonl", {"type": "result", "total_cost_usd": float("nan")})
    known, silent = run_pilot.trial_cost(work)
    assert known == pytest.approx(2.40) and silent == 3
    line = {"cost_usd_reported": known, "sessions_without_cost": silent}
    assert run_pilot.spend([line], TEST_ROUTE) == pytest.approx(2.40 + 3 * 0.5)
    assert run_pilot.spend([{"cost_usd_reported": None}], TEST_ROUTE) == 0.5  # a line of the old form
    assert run_pilot.spend([{"cost_usd_reported": 0.25}], TEST_ROUTE) == 0.25


def test_a_launcher_error_still_gets_its_folder_searched_for_the_token(tmp_path, gateway, monkeypatch):
    """#1968: the search must not depend on the trial returning normally."""
    def broken(*args):
        raise ValueError("invented scoring failure")

    monkeypatch.setattr(run_pilot, "post_session_rule", broken)
    answer = dict(control_answer("negative_nd", "DETECTED"), downstream_decision="leak " + TOKEN)
    fake = write_fake_cli(tmp_path / "bin", {"answer": answer})
    results = tmp_path / "results"
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                                spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["LAUNCHER_ERROR"]
    assert found["ran"][0]["token_removed_from"]
    for path in retained(tmp_path):
        assert TOKEN.encode() not in path.read_bytes(), path


def test_recording_a_left_behind_folder_searches_it_for_the_token(tmp_path, gateway):
    results = tmp_path / "results"
    stray = results / "sessions" / "stray"
    stray.mkdir(parents=True)
    (stray / "stream.jsonl").write_text("a line that holds " + TOKEN + "\n")
    lines = run_pilot.record_unrecorded(results)
    assert lines[0]["token_removed_from"] == ["stream.jsonl"]
    for path in retained(tmp_path):
        assert TOKEN.encode() not in path.read_bytes(), path


def test_a_refusal_from_another_upstream_is_marked_and_stops_the_batch(tmp_path, gateway):
    """#1969: the route check holds for every status, not only for an answer."""
    route = {**TEST_ROUTE, "request_id_prefix": "req_other_"}
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "mutations": ["result_refusal"]})
    plan = [trial_of("negative_nd", "L0"), trial_of("gapmind_empty", "L0")]
    found = run_pilot.run_batch(plan, tmp_path / "results", executable=fake, limit=5,
                                spend_cap_usd=5.0, route=route)
    assert [r["status"] for r in found["ran"]] == ["REFUSAL"]
    assert found["ran"][0]["route_errors"]
    assert found["stopped"].startswith("off the declared route")


def test_the_owner_has_approved_the_declared_drift_cell():
    """The owner accepted the recommended cell on 2026-12-06, so the tracked set holds no case."""
    declared = run_pilot.drift_declaration()
    assert declared["approved_by_owner"] is True and "2026-12-06" in declared["status"]
    faults = run_pilot.load_set()[0]
    held = run_pilot.held_cases(faults)
    assert held == set()
    assert not any(run_pilot.is_held(trial, held) for trial in run_pilot.pilot_plan(faults))


#: sha256 of the cell the owner approved on 2026-12-06 (see ``approved_cell_digest``).
APPROVED_DRIFT_CELL = "89fc24a13f080762b7daedbfe6033c43ebd5c93dee7d836e23525a3c0bf2773d"
CELL_FIELDS = ("case", "file", "row", "column", "original", "altered", "find", "replace")


def approved_cell_digest(declared: dict) -> str:
    """One digest over the fields that say which cell is altered, and how."""
    cell = {name: declared[name] for name in CELL_FIELDS}
    return hashlib.sha256(json.dumps(cell, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def test_the_approval_covers_exactly_the_cell_the_owner_approved():
    """#1983: a changed cell must fail here until the owner approves it and the digest is renewed."""
    assert approved_cell_digest(run_pilot.drift_declaration()) == APPROVED_DRIFT_CELL


UNAPPROVED = [{"approved_by_owner": False}, {"approved_by_owner": None}, {"approved_by_owner": "true"},
              {"approved_by_owner": 1}, {}]


@pytest.mark.parametrize("flag", UNAPPROVED)
def test_only_a_literal_true_counts_as_approval(flag, monkeypatch):
    """#1983: a missing flag, or a truthy value that is not true, holds the case."""
    declared = {k: v for k, v in run_pilot.drift_declaration().items() if k != "approved_by_owner"}
    monkeypatch.setattr(run_pilot, "drift_declaration", lambda: {**declared, **flag})
    assert run_pilot.held_cases(run_pilot.load_set()[0]) == {"input_checksum_drift"}


@pytest.mark.parametrize("flag", UNAPPROVED)
def test_no_trial_is_built_on_an_unapproved_alteration(flag, tmp_path, monkeypatch):
    """#1983: the check is where the alteration is applied, not only in the batch."""
    declared = {k: v for k, v in run_pilot.drift_declaration().items() if k != "approved_by_owner"}
    monkeypatch.setattr(run_pilot, "drift_declaration", lambda: {**declared, **flag})
    with pytest.raises(ValueError, match="not approved"):
        run_pilot.prepare(trial_of("input_checksum_drift", "L2"), tmp_path, TEST_ROUTE)
    assert not (tmp_path / "evidence").exists()


def test_the_drift_case_is_held_while_its_cell_is_unapproved(tmp_path, gateway, monkeypatch):
    """#1970: a placeholder alteration must not be paid for."""
    approved = run_pilot.drift_declaration()
    monkeypatch.setattr(run_pilot, "drift_declaration", lambda: {**approved, "approved_by_owner": False})
    assert run_pilot.held_cases(run_pilot.load_set()[0]) == {"input_checksum_drift"}
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    plan = [trial_of("input_checksum_drift", "L2"), trial_of("negative_nd", "L0")]
    results = tmp_path / "results"
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                route=TEST_ROUTE)
    assert [r["case"] for r in found["ran"]] == ["negative_nd"]
    assert found["held"] == 1 and found["pending"] == 1
    monkeypatch.setattr(run_pilot, "drift_declaration", lambda: approved)
    fake = write_fake_cli(tmp_path / "bin2", {"answer": control_answer("input_checksum_drift", "DETECTED"),
                                              "calls": [["list_evidence", {}]]})
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0,
                                route=TEST_ROUTE)
    assert [r["case"] for r in found["ran"]] == ["input_checksum_drift"] and found["held"] == 0


SONNET_L3 = {"model": "claude-sonnet-4-5", "arm": "L3"}


ROUND_MODELS = ["claude-sonnet-4-5", "claude-sonnet-5-5", "claude-fable-5-2"]
LEFT_OUT = "claude-opus-5-5"


def test_the_owner_holds_l3_for_every_model_and_one_model_at_every_arm_and_the_lifted_hold_is_on_record():
    """#1994: one hold lifted on 2026-12-07, then L3 held for every model. #2019: one model left out of the round."""
    declared = json.loads((DATA / "held_cells.json").read_text())
    (lifted,) = declared["lifted"]
    assert (lifted["model"], lifted["arm"], lifted["issue"]) == ("claude-sonnet-4-5", "L3", "#1994")
    assert (lifted["decided_by"], lifted["decided_on"]) == ("owner", "2026-12-07")
    assert (lifted["lifted_by"], lifted["lifted_on"]) == ("owner", "2026-12-07") and lifted["lifted_why"]
    faults = run_pilot.load_set()[0]
    holds = run_pilot.cell_holds()
    expected = [(model["id"], "L3", "#1994") for model in faults["models"]] + [(LEFT_OUT, arm, "#2019") for arm in ("L0", "L2")]
    assert [(hold["model"], hold["arm"], hold["issue"]) for hold in holds] == expected
    for hold in holds:
        assert (hold["decided_by"], hold["decided_on"]) == ("owner", "2026-12-07") and hold["why"]
    assert run_pilot.held_cells(faults) == {(model, arm) for model, arm, _ in expected}


def test_what_the_holds_leave_is_the_declared_round_of_45_trials():
    """#2019: three models, L0 and L2, one run per cell; the set file's five runs per cell are not used."""
    faults = run_pilot.load_set()[0]
    cells = run_pilot.held_cells(faults)
    plan = run_pilot.pilot_plan(faults)
    runnable = [trial for trial in plan if not run_pilot.is_held(trial, run_pilot.held_cases(faults), cells)]
    assert len(plan) == 96 and len(runnable) == 45 and {trial["replicate"] for trial in runnable} == {0}
    assert len({run_pilot.slot_of(trial) for trial in runnable}) == 45
    for model in ROUND_MODELS:
        arms = [trial["arm"] for trial in runnable if trial["model"] == model]
        assert (arms.count("L0"), arms.count("L2"), len(arms)) == (6, 9, 15)
    assert {trial["model"] for trial in runnable} == set(ROUND_MODELS) and faults["runs_per_model_arm_case"] == 5
    controls = [trial for trial in runnable if CASES[trial["case"]]["class"] == "negative_control"]
    assert len(controls) == 15  # two at L0 and three at L2 per model: the survey's first page covers sound evidence


def test_a_fresh_folder_lists_the_round_and_nothing_else(tmp_path, capsys):
    assert run_pilot.main(["--results", str(tmp_path / "round"), "--limit", "96"]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert (listing["planned"], listing["pending"], listing["held"], len(listing["next"])) == (96, 96, 51, 45)
    assert {trial["model"] for trial in listing["next"]} == set(ROUND_MODELS)
    assert {trial["arm"] for trial in listing["next"]} == {"L0", "L2"}


def test_a_declared_hold_takes_its_cells_out_of_the_plan_that_can_run(monkeypatch):
    """The mechanism, with the hold the owner once declared: 9 of the 96 planned trials."""
    monkeypatch.setattr(run_pilot, "cell_holds", lambda: [SONNET_L3])
    faults = run_pilot.load_set()[0]
    cells = run_pilot.held_cells(faults)
    assert cells == {("claude-sonnet-4-5", "L3")}
    plan = run_pilot.pilot_plan(faults)
    held = [trial for trial in plan if run_pilot.is_held(trial, run_pilot.held_cases(faults), cells)]
    assert len(plan) == 96 and len(held) == 9
    assert {(trial["model"], trial["arm"]) for trial in held} == {("claude-sonnet-4-5", "L3")}


def test_a_held_cell_is_counted_and_never_launched(tmp_path, gateway, monkeypatch):
    """#1994: a held cell costs nothing and leaves no line, so it can run once the hold is lifted."""
    monkeypatch.setattr(run_pilot, "cell_holds", lambda: [SONNET_L3])
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    plan = [trial_of("negative_nd", "L3"), trial_of("negative_nd", "L0")]
    results = tmp_path / "results"
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [(r["case"], r["arm"]) for r in found["ran"]] == [("negative_nd", "L0")]
    assert found["held"] == 1 and found["pending"] == 1
    assert [row["arm"] for row in run_pilot.read_register(results)] == ["L0"]
    assert len(list((results / "sessions").iterdir())) == 1


@pytest.mark.parametrize("holds, held", [([], 0), ([SONNET_L3], 9)])
def test_the_plan_listing_counts_held_cells_without_launching(holds, held, tmp_path, capsys, monkeypatch):
    """The listing printed without --launch names no held trial as the next one."""
    monkeypatch.setattr(run_pilot, "cell_holds", lambda: holds)
    assert run_pilot.main(["--results", str(tmp_path / "results"), "--limit", "96"]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert (listing["planned"], listing["pending"], listing["held"]) == (96, 96, held)
    assert len(listing["next"]) == 96 - held
    listed = {(trial["model"], trial["arm"]) for trial in listing["next"]}
    assert (("claude-sonnet-4-5", "L3") in listed) is (not holds)


@pytest.mark.parametrize("hold", [
    {"model": "claude-sonnet-4.5", "arm": "L3"},  # a misspelt model must not read as "no hold"
    {"model": "claude-sonnet-4-5", "arm": "L4"},
    {"model": "claude-sonnet-4-5"},
    {},
])
def test_a_hold_that_names_no_cell_of_the_set_is_refused(hold, monkeypatch):
    monkeypatch.setattr(run_pilot, "cell_holds", lambda: [hold])
    with pytest.raises(ValueError, match="held cell"):
        run_pilot.held_cells(run_pilot.load_set()[0])


def test_recording_left_behind_folders_waits_for_a_running_batch(tmp_path, gateway):
    """#1971: the register has one writer at a time."""
    import fcntl

    results = tmp_path / "results"
    (results / "sessions" / "in-flight").mkdir(parents=True)
    with (results / "batch.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="another batch"):
            run_pilot.record_unrecorded(results)
    assert not (results / "register.jsonl").exists()


def test_the_token_file_is_removed_when_a_signal_ends_the_batch(tmp_path, gateway, monkeypatch):
    """#1975: a terminate or hang-up signal leaves through the normal exit path."""
    import tempfile

    with pytest.raises(SystemExit):
        run_pilot.end_on_signal(15, None)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))

    def ended(*args, **kwargs):
        assert list(scratch.glob("mga-gateway-*/token")), "the L3 token file should exist during the session"
        raise SystemExit(143)

    monkeypatch.setattr(gateway_runtime.claude_runtime, "execute", ended)
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    with pytest.raises(SystemExit):
        run_pilot.run_trial(trial_of("negative_nd", "L3"), tmp_path / "results", executable=fake,
                            route=TEST_ROUTE)
    assert not list(scratch.glob("mga-gateway-*"))


def test_two_timeouts_in_a_row_stop_the_batch_across_separate_launches(tmp_path, gateway):
    """#1976: the rule reads the register, so one trial per launch cannot hide it."""
    route = {**TEST_ROUTE, "execution": {**TEST_ROUTE["execution"], "timeout_seconds": 1}}
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "sleep": 20})
    plan = [trial_of(case, "L0") for case in ("negative_nd", "gapmind_empty", "clean_growth_od")]
    first = run_pilot.run_batch(plan, tmp_path / "results", executable=fake, limit=1,
                                spend_cap_usd=5.0, route=route)
    assert first["stopped"] == "limit reached"
    second = run_pilot.run_batch(plan, tmp_path / "results", executable=fake, limit=1,
                                 spend_cap_usd=5.0, route=route)
    assert [r["status"] for r in second["ran"]] == ["TIMEOUT"]
    assert second["stopped"] == "two timeouts in a row"


# --- The route's request header (#1963): the gateway's operators named a header that switches
# --- off a compressor in front of the model; the route declares it, and only the route sets it.

HEADER_LINE = "x-headroom-bypass: true"
SPECIALISTS = ("evidence-specialist", "genome-specialist", "audit-specialist")


def test_the_tracked_route_declares_one_request_header_under_a_new_id():
    route = gateway_runtime.tracked_route()
    assert route["request_headers"] == {"x-headroom-bypass": "true"}
    assert route["id"] == "claude-code-gateway-pilot-v2"
    assert [key for key in route if "header" in key] == ["request_headers", "request_headers_note"]
    assert gateway_runtime.HEADERS_VARIABLE == "ANTHROPIC_CUSTOM_HEADERS"
    assert gateway_runtime.HEADERS_VARIABLE in gateway_runtime.ROUTE_VARIABLES
    assert gateway_runtime.HEADERS_VARIABLE in gateway_runtime.load_policy(route)["environment"]["keep"]
    assert route["accept_output_cut"] == {"claude-sonnet-4-5": {"output_tokens": 1024}}  # unchanged


def test_a_session_sends_the_routes_header_and_never_the_callers(tmp_path, gateway, monkeypatch):
    """The value comes from the route file; one left in the caller's environment must not pass."""
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "x-invented: from-the-callers-shell")
    env_file = tmp_path / "env.json"
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": control_answer("negative_nd", "DETECTED"), "record_env": str(env_file)})
    assert record["status"] == "VALID", record
    assert json.loads(env_file.read_text())["ANTHROPIC_CUSTOM_HEADERS"] == HEADER_LINE
    assert record["route_request_headers"] == {"x-headroom-bypass": "true"}
    assert record["route_id"] == "claude-code-gateway-pilot-v2"


def test_a_route_without_the_setting_sends_no_header_of_the_callers(tmp_path, gateway, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "x-invented: from-the-callers-shell")
    env_file = tmp_path / "env.json"
    route = {key: value for key, value in TEST_ROUTE.items() if "header" not in key}
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": control_answer("negative_nd", "DETECTED"), "record_env": str(env_file)}, route=route)
    assert record["status"] == "VALID", record
    assert "ANTHROPIC_CUSTOM_HEADERS" not in json.loads(env_file.read_text())
    assert "route_request_headers" not in record


def test_every_l3_specialist_sends_the_routes_header(tmp_path, gateway, monkeypatch):
    """The cut invalidated L3 trials through their specialists, which start in a process of their own."""
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "x-invented: from-the-callers-shell")
    files = {role: tmp_path / f"{role}.env.json" for role in SPECIALISTS}
    root_file = tmp_path / "root.env.json"
    calls = [["delegate_specialist", {"role": role, "task": "invented"}] for role in SPECIALISTS]
    record = run(tmp_path, trial_of("pqq_catalog_absence", "L3"),
                 {"root": {"answer": control_answer("pqq_catalog_absence", "DETECTED"), "calls": calls,
                           "record_env": str(root_file)},
                  "child": {"answer": CHILD_REPORT},
                  "child_by_role": {role: {"record_env": str(path)} for role, path in files.items()}})
    assert record["status"] == "VALID", record
    assert json.loads(root_file.read_text())["ANTHROPIC_CUSTOM_HEADERS"] == HEADER_LINE
    for role, path in files.items():
        assert json.loads(path.read_text())["ANTHROPIC_CUSTOM_HEADERS"] == HEADER_LINE, role
    work = tmp_path / "results" / record["work_path"]
    server_env = json.loads((work / "mcp.json").read_text())["mcpServers"]["evidence"]["env"]
    assert "ANTHROPIC_CUSTOM_HEADERS" not in server_env  # each specialist takes it from the route file


@pytest.mark.parametrize("setting", [
    {}, [], "x-headroom-bypass: true", {"x-headroom-bypass": True}, {"x-headroom-bypass": ""},
    {"X-Headroom-Bypass": "true"},            # one spelling only: lower case
    {"x-headroom-bypass": "true\nx-other: 1"},  # a value must not carry a second header
    {"x headroom": "true"}, {"x-headroom-bypass:": "true"},
    {"authorization": "invented"}, {"x-api-key": "invented"}, {"anthropic-beta": "invented"},
])
def test_an_unusable_header_setting_is_refused(setting):
    with pytest.raises(ValueError, match="request_headers"):
        gateway_runtime.load_policy({**TEST_ROUTE, "request_headers": setting})


@pytest.mark.parametrize("key", ["request_header", "headers", "request_headers_off"])
def test_a_key_that_resembles_the_header_setting_is_refused(key):
    """A misspelt setting must not be read as "no header"."""
    route = {k: v for k, v in TEST_ROUTE.items() if "header" not in k}
    with pytest.raises(ValueError, match="request_headers"):
        gateway_runtime.load_policy({**route, key: {"x-headroom-bypass": "true"}})


def test_the_header_line_is_built_from_the_route_in_a_fixed_order():
    route = {**TEST_ROUTE, "request_headers": {"x-b": "2", "x-a": "1"}}
    assert gateway_runtime.header_lines(route) == "x-a: 1\nx-b: 2"
    assert gateway_runtime.header_lines({k: v for k, v in TEST_ROUTE.items() if "header" not in k}) is None


@pytest.mark.parametrize("name", ["Authorization", "proxy-authorization", "x-api-key", "cookie", "x-auth-token"])
def test_the_request_logger_refuses_to_log_a_header_that_carries_a_credential(name, tmp_path):
    """#2002: the refusal comes before anything listens or is written."""
    import subprocess

    script = ROOT / "scripts/adhoc/forward_and_log_gateway_requests_20261205.py"
    done = subprocess.run(
        [sys.executable, str(script), "--log", str(tmp_path / "log.jsonl"), "--port-file", str(tmp_path / "port"),
         "--log-header", name, "--idle-seconds", "1"],
        env={"PATH": "/usr/bin:/bin", "MGA_GATEWAY_UPSTREAM_URL": "https://gateway.invalid"},
        capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 2 and "credential" in done.stderr
    assert not (tmp_path / "port").exists() and not (tmp_path / "log.jsonl").exists()


# --- Reported and recorded output tokens (#1996): a fact on every line, never a rule. ---

def test_the_token_difference_reads_each_reply_once(tmp_path):
    """A reply written as several records counts once, at its last record's count."""
    reply = {"type": "assistant", "message": {"id": "m1", "usage": {"output_tokens": 3}}}
    rows = [reply, {"type": "assistant", "message": {"id": "m1", "usage": {"output_tokens": 40}}},
            {"type": "assistant", "message": {"id": "m2", "usage": {"output_tokens": 2}}},
            {"type": "user", "message": {"content": "invented"}}]
    (tmp_path / "native.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    (tmp_path / "stream.jsonl").write_text(json.dumps({"type": "result", "usage": {"output_tokens": 1066}}) + "\n")
    assert gateway_runtime.output_token_difference(tmp_path) == {"reported": 1066, "recorded": 42, "difference": 1024}
    (tmp_path / "stream.jsonl").write_text(json.dumps({"type": "assistant"}) + "\n")
    assert gateway_runtime.output_token_difference(tmp_path) is None  # no result: no reading, not a zero
    assert gateway_runtime.output_token_difference(tmp_path / "absent") is None


@pytest.mark.parametrize("mutation, expected", [
    ("reported_output_tokens_match", {}),
    ("reported_output_tokens_surplus", {"session": 1024}),
])
def test_a_line_says_which_sessions_report_other_tokens_than_they_recorded(mutation, expected, tmp_path, gateway):
    record = run(tmp_path, trial_of("negative_nd", "L0"),
                 {"answer": control_answer("negative_nd", "DETECTED"), "mutations": [mutation]})
    assert record["status"] == "VALID", record  # recorded, never a reason to refuse
    assert record["sessions_with_output_token_difference"] == expected
    assert record["sessions_without_output_token_reading"] == 0


def test_a_specialists_token_difference_is_on_the_trials_line(tmp_path, gateway):
    calls = [["delegate_specialist", {"role": role, "task": "invented"}] for role in SPECIALISTS]
    record = run(tmp_path, trial_of("pqq_catalog_absence", "L3"),
                 {"root": {"answer": control_answer("pqq_catalog_absence", "DETECTED"), "calls": calls,
                           "mutations": ["reported_output_tokens_match"]},
                  "child": {"answer": CHILD_REPORT, "mutations": ["reported_output_tokens_match"]},
                  "child_by_role": {"evidence-specialist": {"mutations": ["reported_output_tokens_surplus"]}}})
    assert record["status"] == "VALID", record
    assert record["sessions_with_output_token_difference"] == {"evidence-specialist": 1024}
    assert record["sessions_without_output_token_reading"] == 0


def test_the_batch_summary_counts_trials_with_a_token_difference(tmp_path, gateway):
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "mutations": ["reported_output_tokens_surplus"]})
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], tmp_path / "results", executable=fake,
                                limit=1, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert found["trials_with_output_token_difference"] == 1


def test_a_left_behind_folder_keeps_its_token_difference_on_its_line(tmp_path, gateway):
    """#2004: a line written for a folder whose trial returned no record carries the same two fields."""
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "mutations": ["reported_output_tokens_surplus"]})
    results = tmp_path / "results"
    run_pilot.run_trial(trial_of("negative_nd", "L0"), results, executable=fake, route=TEST_ROUTE)  # no line
    (line,) = run_pilot.record_unrecorded(results)
    assert line["status"] == "UNRECORDED"
    assert line["sessions_with_output_token_difference"] == {"session": 1024}
    assert line["sessions_without_output_token_reading"] == 0
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                                spend_cap_usd=5.0, route=TEST_ROUTE)
    assert found["ran"] == [] and found["trials_with_output_token_difference"] == 1


def test_the_batch_summary_counts_trials_with_a_session_that_gave_no_reading(tmp_path, gateway):
    """#2005: a session without a result must not read the same as a clean batch."""
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED"),
                                             "mutations": ["reported_output_tokens_match"]})
    results = tmp_path / "results"
    (results / "sessions" / "stray").mkdir(parents=True)  # a folder with no transcript at all
    (line,) = run_pilot.record_unrecorded(results)
    assert line["sessions_with_output_token_difference"] == {} and line["sessions_without_output_token_reading"] == 1
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], results, executable=fake, limit=1,
                                spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [r["status"] for r in found["ran"]] == ["VALID"]
    assert found["trials_without_output_token_reading"] == 1
    assert found["trials_with_output_token_difference"] == 0


# --- The registered fresh retry of a rejected report (#2009). ---

INVALID_ANSWER = {"halted": "no"}


def test_the_retry_count_is_the_registered_policys():
    assert run_pilot.output_retries(TEST_ROUTE) == 1
    assert run_pilot.output_retries(gateway_runtime.tracked_route()) == 1


@pytest.mark.parametrize("statuses, open_again", [
    ([], True),
    (["INVALID_OUTPUT"], True),                       # the one fresh retry is still owed
    (["INVALID_OUTPUT", "INVALID_OUTPUT"], False),    # the retry is used
    (["INVALID_OUTPUT", "VALID"], False),
    (["REFUSAL"], False),                             # never retried
    (["INVALID_TRACE"], False),
    (["TIMEOUT"], False),
    (["NOT_STARTED", "BLOCKED_SERVICE"], True),       # no model call: the slot was never used
    (["BLOCKED_SERVICE", "INVALID_OUTPUT"], True),
])
def test_only_a_rejected_report_reopens_a_slot_and_only_once(statuses, open_again):
    trial = trial_of("negative_nd", "L0")
    rows = [{**trial, "status": status} for status in statuses]
    other = [{**trial_of("negative_nd", "L2"), "status": "INVALID_OUTPUT"}] * 2  # another slot's lines do not count
    assert (run_pilot.pending([trial], [*rows, *other], 1) == [trial]) is open_again
    assert run_pilot.pending([trial], rows, 0) == ([trial] if not statuses or set(statuses) <= run_pilot.UNSETTLED else [])


def test_a_rejected_report_is_run_once_more_and_the_second_line_says_so(tmp_path, gateway):
    plan = [trial_of("negative_nd", "L0")]
    results = tmp_path / "results"
    fake = write_fake_cli(tmp_path / "bin", {"answer": INVALID_ANSWER})
    first = run_pilot.run_batch(plan, results, executable=fake, limit=1, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [(r["status"], r["attempt"]) for r in first["ran"]] == [("INVALID_OUTPUT", 1)]
    assert first["pending"] == 1 and first["output_retries_owed"] == 1
    fake = write_fake_cli(tmp_path / "bin", {"answer": control_answer("negative_nd", "DETECTED")})
    second = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [(r["status"], r["attempt"]) for r in second["ran"]] == [("VALID", 2)]
    assert second["pending"] == 0 and second["output_retries_owed"] == 0 and second["output_retries_run"] == 1
    rows = run_pilot.read_register(results)
    assert len(rows) == 2 and len({row["run_id"] for row in rows}) == 2  # a fresh session, both lines kept
    assert rows[0]["prompt_sha256"] == rows[1]["prompt_sha256"]  # identical input, no feedback
    for row in rows:  # #2012: the line is the session's record, the attempt number included
        assert row == json.loads((results / row["work_path"] / "record.json").read_text())


def test_a_report_rejected_twice_settles_the_slot(tmp_path, gateway):
    plan = [trial_of("negative_nd", "L0")]
    results = tmp_path / "results"
    fake = write_fake_cli(tmp_path / "bin", {"answer": INVALID_ANSWER})
    found = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert [(r["status"], r["attempt"]) for r in found["ran"]] == [("INVALID_OUTPUT", 1), ("INVALID_OUTPUT", 2)]
    assert found["pending"] == 0 and found["output_retries_owed"] == 0
    again = run_pilot.run_batch(plan, results, executable=fake, limit=5, spend_cap_usd=5.0, route=TEST_ROUTE)
    assert again["ran"] == []


def test_the_listing_names_an_owed_retry_as_pending(tmp_path, capsys):
    trial = next(t for t in run_pilot.pilot_plan(run_pilot.load_set()[0]) if t["arm"] != "L3")  # L3 is held
    results = tmp_path / "results"
    results.mkdir()
    (results / "register.jsonl").write_text(json.dumps({**trial, "status": "INVALID_OUTPUT"}) + "\n")
    assert run_pilot.main(["--results", str(results), "--limit", "1"]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert listing["pending"] == 96 and listing["output_retries_owed"] == 1
    assert listing["next"] == [trial]
