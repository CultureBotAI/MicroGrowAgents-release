"""Accepting a reply the gateway cut at a fixed output-token count (#1963); no model is called.

On the gateway route, replies of one model are now and then stopped by ``max_tokens`` at
exactly 1,024 output tokens; Claude Code then tells the model to resume. The registered
rules class such a session INVALID_OUTPUT. A route may declare, per model, that such a
session is classified as if the cut had not happened, and flagged. The tracked route
declares it for that one model, at that count. Sessions are played by the fake CLI; its cut
has the shape the route recorded.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_runtime  # noqa: E402
import gateway_runtime  # noqa: E402
import run_claude_program  # noqa: E402
import run_pilot  # noqa: E402
from claude_fake_cli import CHILD_REPORT, write_fake_cli  # noqa: E402
from fault_outcome_v2 import fault_outcome_v2  # noqa: E402

TOKEN = "invented-gateway-token-0123456789"
DATA = ROOT / "provenance/fault_round2"
CASES = {case["id"]: case for case in json.loads((DATA / "faults_v2.json").read_text())["cases"]}
CONTROLS = json.loads((DATA / "scorer_controls.json").read_text())
FEEDBACK = "CLI output-recovery message: output token limit"
#: What the fake CLI writes: request ids "req_..." and the flag's effort for every model.
FAKE_CLI = {
    "request_id_prefix": "req_",
    "recorded_effort": {"claude-sonnet-4-5": "high", "claude-opus-5-5": "high"},
}
#: The tracked route as it is on disk, setting included.
TRACKED = {**gateway_runtime.tracked_route(), **FAKE_CLI}
#: The same route with the setting taken out: the registered rules alone.
SILENT = {key: value for key, value in TRACKED.items() if "output_cut" not in key}
ROLES = ("evidence-specialist", "genome-specialist", "audit-specialist")


def accepting(*models: str, tokens: int = 1024) -> dict:
    """The test route with the cut accepted for the named models."""
    return {**SILENT, "accept_output_cut": {model: {"output_tokens": tokens} for model in models}}


SONNET = accepting("claude-sonnet-4-5")


@pytest.fixture(autouse=True)
def gateway(monkeypatch):
    monkeypatch.setenv(gateway_runtime.URL_ENV, "https://gateway.invalid")
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)


def answer_of(case: str = "negative_nd", outcome: str = "DETECTED") -> dict:
    return next(c["response"] for c in CONTROLS if c["case"] == case and c["expected_outcome"] == outcome)


def trial_of(case: str, arm: str, model: str = "claude-sonnet-4-5") -> dict:
    return {"model": model, "case": case, "arm": arm, "replicate": 0}


def run(tmp_path, scenario, route, trial=None, name="results"):
    fake = write_fake_cli(tmp_path / f"bin-{name}", scenario)
    record = run_pilot.run_trial(trial or trial_of("negative_nd", "L0"), tmp_path / name,
                                 executable=fake, route=route)
    return record, tmp_path / name / record["work_path"]


# --- the fixture and the default -------------------------------------------------------


@pytest.mark.parametrize("mutation", ["output_cut", "output_cut_two_blocks"])
def test_the_registered_rules_call_the_fixture_invalid_output_for_the_recovery_message_only(mutation, tmp_path):
    """The made-up cut has to satisfy the whole registered audit, or the tests below prove nothing."""
    record, _ = run(tmp_path, {"answer": answer_of(), "mutations": [mutation]}, SILENT)
    assert record["status"] == "INVALID_OUTPUT", record
    assert record["structured_output_feedback"] == [FEEDBACK]
    assert record["trace_errors"] == [] and record["trace_violations"] == []
    assert record["trace_audited"] is True
    assert "output_cuts_accepted" not in record and "registered_status" not in record
    assert record["output_cuts_accepted_in_trial"] == 0


def test_the_tracked_route_accepts_the_cut_for_one_model_at_one_count():
    """Switched on for the model whose replies were cut, at the count recorded, and for nothing else."""
    route = gateway_runtime.tracked_route()
    assert route["accept_output_cut"] == {"claude-sonnet-4-5": {"output_tokens": 1024}}
    assert set(route["recorded_effort"]) == {"claude-sonnet-4-5", "claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}
    assert [key for key in route if "output_cut" in key] == ["accept_output_cut", "accept_output_cut_note"]
    gateway_runtime.load_policy(route)  # the route is one the launcher accepts


def test_the_route_that_accepts_the_cut_is_not_the_route_of_the_earlier_lines():
    """Lines written before the setting carry the first id; a settled slot is never run again."""
    assert gateway_runtime.tracked_route()["id"] == "claude-code-gateway-pilot-v2"


def test_the_silent_route_of_these_tests_declares_nothing():
    """The tests of the registered behaviour must not inherit the tracked setting."""
    assert not [key for key in SILENT if "output_cut" in key]
    assert {key: SILENT[key] for key in SILENT} == {key: TRACKED[key] for key in SILENT}


@pytest.mark.parametrize("setting", [
    {},                                                     # present but empty
    ["claude-sonnet-4-5"],                                  # not a mapping
    {"claude-sonnet-4-5": 1024},                            # the count without its name
    {"claude-sonnet-4-5": {"output_tokens": "1024"}},       # not a number
    {"claude-sonnet-4-5": {"output_tokens": True}},
    {"claude-sonnet-4-5": {"output_tokens": 0}},
    {"claude-sonnet-4-5": {"output_tokens": 1024, "any": True}},
    {"another-model": {"output_tokens": 1024}},             # a model the route does not cover
])
def test_a_setting_that_cannot_be_read_is_refused_before_anything_runs(setting, tmp_path):
    with pytest.raises(ValueError, match="accept_output_cut"):
        gateway_runtime.load_policy({**SILENT, "accept_output_cut": setting})
    fake = write_fake_cli(tmp_path / "bin", {"answer": answer_of()})
    with pytest.raises(ValueError, match="accept_output_cut"):
        run_pilot.run_trial(trial_of("negative_nd", "L0"), tmp_path / "results", executable=fake,
                            route={**SILENT, "accept_output_cut": setting})
    assert not (tmp_path / "results").exists() or not list((tmp_path / "results").rglob("stream.jsonl"))


@pytest.mark.parametrize("change", [
    {"recorded_effort": None},
    {"recorded_effort": ["claude-sonnet-4-5"]},             # a list is not a declaration per model
    {"recorded_effort": "claude-sonnet-4-5 and others"},
    {"accept_output_cuts": {"claude-sonnet-4-5": {"output_tokens": 1024}}},  # a misspelt key is not "off"
    {"accept_output_cut ": {"claude-sonnet-4-5": {"output_tokens": 1024}}},
])
def test_a_route_the_setting_cannot_be_checked_against_is_refused(change):
    with pytest.raises(ValueError, match="accept_output_cut"):
        gateway_runtime.load_policy({**SONNET, **change})


def test_a_setting_without_covered_models_is_refused():
    route = {key: value for key, value in SONNET.items() if key != "recorded_effort"}
    with pytest.raises(ValueError, match="accept_output_cut"):
        gateway_runtime.load_policy(route)


def test_a_note_beside_the_setting_is_allowed():
    gateway_runtime.load_policy({**SONNET, "accept_output_cut_note": "invented"})
    gateway_runtime.load_policy({**SILENT, "accept_output_cut_note": "invented"})


# --- the transcript rule on its own ----------------------------------------------------


def transcript(tmp_path, *, replies, messages, limit=32000):
    """A minimal transcript: ``replies`` are lists of (stop, tokens) records, ``messages`` are
    (parent reply index or None, content). Returns the folder ``recovered_cuts`` reads."""
    native, ends = [], {}
    for number, records in enumerate(replies):
        for block, (stop, tokens) in enumerate(records):
            native.append({"type": "assistant", "uuid": f"r{number}-{block}",
                           "message": {"id": f"msg_{number}", "model": "claude-sonnet-4-5",
                                       "stop_reason": stop, "usage": {"output_tokens": tokens}}})
        ends[number] = native[-1]["uuid"]
    for parent, content in messages:
        native.append({"type": "user", "isMeta": True, "uuid": f"m{len(native)}",
                       "parentUuid": ends.get(parent), "message": {"role": "user", "content": content}})
    usage = {} if limit is None else {"maxOutputTokens": limit}
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "native.jsonl").write_text("".join(json.dumps(r) + "\n" for r in native))
    (tmp_path / "stream.jsonl").write_text(json.dumps(
        {"type": "result", "modelUsage": {"claude-sonnet-4-5": usage}}) + "\n")
    return tmp_path


HIT = "Output token limit hit. Resume directly"
CUT = [("max_tokens", 1024)]
FINAL = [("tool_use", 5)]


def test_the_transcript_rule_counts_a_cut_and_its_message(tmp_path):
    work = transcript(tmp_path, replies=[CUT, CUT * 2, FINAL], messages=[(0, HIT), (1, HIT)])
    assert gateway_runtime.recovered_cuts(work, 1024, "claude-sonnet-4-5") == (2, [])


@pytest.mark.parametrize(("replies", "messages", "limit"), [
    ([[("max_tokens", 1024), ("end_turn", 1024)], FINAL], [(0, HIT)], 32000),   # mixed stop reasons
    ([CUT, FINAL], [(0, HIT)], None),                                           # no limit reported
    ([CUT, FINAL], [(0, HIT)], "32000"),                                        # a limit that is not a number
    ([CUT, FINAL], [(0, HIT)], True),
    ([CUT, FINAL], [(0, [{"type": "text", "text": HIT}])], 32000),              # not the CLI's plain string
    ([CUT, FINAL], [(0, "Note. " + HIT)], 32000),                               # the words, not at the start
    ([CUT, FINAL], [], 32000),
    ([FINAL], [], 32000),                                                       # nothing was cut
], ids=["mixed-stops", "no-limit", "text-limit", "boolean-limit", "list-content", "not-at-start",
        "unanswered", "no-cut"])
def test_the_transcript_rule_refuses(replies, messages, limit, tmp_path):
    work = transcript(tmp_path, replies=replies, messages=messages, limit=limit)
    cuts, problems = gateway_runtime.recovered_cuts(work, 1024, "claude-sonnet-4-5")
    assert problems, cuts


def test_records_without_ids_do_not_pair_with_each_other(tmp_path):
    """Two cut replies and one message: with the ids missing, "none" must not match "none"."""
    work = transcript(tmp_path, replies=[CUT, CUT, FINAL], messages=[(0, HIT)])
    assert gateway_runtime.recovered_cuts(work, 1024, "claude-sonnet-4-5")[1]
    rows = [json.loads(line) for line in (work / "native.jsonl").read_text().splitlines()]
    for row in rows:
        row.pop("uuid" if row["type"] == "assistant" else "parentUuid", None)
    (work / "native.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    cuts, problems = gateway_runtime.recovered_cuts(work, 1024, "claude-sonnet-4-5")
    assert problems, cuts


def test_a_transcript_that_cannot_be_read_is_refused(tmp_path):
    assert gateway_runtime.recovered_cuts(tmp_path, 1024, "claude-sonnet-4-5")[1]


# --- acceptance ------------------------------------------------------------------------


@pytest.mark.parametrize(("mutations", "cuts"), [
    (["output_cut"], 1),
    (["output_cut_two_blocks"], 1),
    (["output_cut", "output_cut_again"], 2),
])
def test_a_reply_cut_at_the_declared_count_and_recovered_is_scored_and_flagged(mutations, cuts, tmp_path):
    answer = answer_of()
    record, work = run(tmp_path, {"answer": answer, "mutations": mutations}, SONNET)
    assert record["status"] == "VALID", record
    assert record["output_cuts_accepted"] == cuts and record["output_cuts_accepted_in_trial"] == cuts
    assert record["registered_status"] == "INVALID_OUTPUT"
    assert record["registered_error"].startswith("in-session structured-output feedback")
    assert "error" not in record and "registered_trace_errors" not in record
    assert record["route_accepts_output_cut"] == {"output_tokens": 1024}
    registered = certify_again(work, record, SONNET, run_claude_program.certify)
    assert (registered["status"], registered["error"]) == (record["registered_status"], record["registered_error"])
    assert record["structured_output_feedback"] == [FEEDBACK]  # what the audit saw is kept
    assert record["rule_outcome"] == fault_outcome_v2(answer, CASES["negative_nd"], "L0")
    assert json.loads((work / "record.json").read_text())["output_cuts_accepted"] == cuts


@pytest.mark.parametrize(("mutations", "status"), [
    (["output_cut_other_count"], "INVALID_OUTPUT"),              # cut, but not at the declared count
    (["output_cut_other_message"], "INVALID_OUTPUT"),            # the CLI's other output-limit message
    (["meta_output_token_limit"], "INVALID_OUTPUT"),             # the message with no cut reply before it
    (["output_cut", "output_cut_unanswered"], "INVALID_OUTPUT"),  # one cut reply has no message
    (["output_cut", "output_cut_again_other_count"], "INVALID_OUTPUT"),  # a second cut at another count
    (["output_cut_uneven_counts"], "INVALID_OUTPUT"),            # one record of the reply at another count
    (["output_cut_at_the_cli_limit"], "INVALID_OUTPUT"),         # the stop was Claude Code's own limit
    (["output_cut_answered_twice"], "INVALID_OUTPUT"),           # two messages after one cut reply
    (["output_cut", "meta_output_token_limit"], "INVALID_OUTPUT"),  # a second message after no cut reply
    (["output_cut", "enforcement_nudge"], "INVALID_OUTPUT"),     # other in-session feedback as well
    (["output_cut", "injected_user_turn"], "INVALID_TRACE"),     # a violation of the treatment
    (["output_cut", "refusal_stop_reason"], "REFUSAL"),          # a refusal decides first
])
def test_anything_beyond_the_declared_cut_keeps_the_registered_status(mutations, status, tmp_path):
    record, _ = run(tmp_path, {"answer": answer_of(), "mutations": mutations}, SONNET)
    assert record["status"] == status, record
    assert "output_cuts_accepted" not in record and "registered_status" not in record
    assert record["output_cuts_accepted_in_trial"] == 0


def test_a_cut_that_is_not_accepted_says_why(tmp_path):
    record, _ = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut_other_count"]}, SONNET)
    assert record["output_cut_not_accepted"], record


def test_the_setting_covers_only_the_models_it_names(tmp_path):
    scenario = {"answer": answer_of(), "mutations": ["output_cut"]}
    record, _ = run(tmp_path, scenario, accepting("claude-opus-5-5"))
    assert record["status"] == "INVALID_OUTPUT" and "output_cuts_accepted" not in record
    record, _ = run(tmp_path, scenario, accepting("claude-opus-5-5"), name="opus",
                    trial=trial_of("negative_nd", "L0", model="claude-opus-5-5"))
    assert record["status"] == "VALID" and record["output_cuts_accepted"] == 1


#: Fields of a register line that differ between two runs of one scenario.
PER_RUN = {"answer_path", "artifacts", "ended_at", "run_id", "session_id", "started_at", "work_path"}


@pytest.mark.parametrize("mutations", [[], ["output_cut"]])
@pytest.mark.parametrize("arm", ["L0", "L2", "L3"])
def test_the_tracked_setting_changes_no_line_of_the_model_it_does_not_name(arm, mutations, tmp_path):
    """The tracked route switches the classifier for the whole route; the other model must not notice."""
    case = "pqq_catalog_absence"
    if arm == "L3":
        scenario = l3_scenario(mutations)
    else:
        scenario = {"answer": answer_of(case), "mutations": mutations,
                    "calls": [["list_evidence", {}]] if arm == "L2" else []}
    trial = trial_of(case, arm, model="claude-opus-5-5")
    silent, _ = run(tmp_path, scenario, SILENT, trial=trial, name="silent")
    tracked, _ = run(tmp_path, scenario, TRACKED, trial=trial, name="tracked")
    assert silent["status"] == ("VALID" if not mutations else "INVALID_TRACE" if arm == "L3" else "INVALID_OUTPUT")
    assert {key: tracked[key] for key in tracked if key not in PER_RUN} == {
        key: silent[key] for key in silent if key not in PER_RUN}
    assert not [key for key in tracked if "output_cut" in key and key != "output_cuts_accepted_in_trial"]
    assert tracked["output_cuts_accepted_in_trial"] == 0 and "registered_status" not in tracked


def test_the_tracked_setting_accepts_a_cut_of_the_model_it_names(tmp_path):
    """The route as it is on disk, not a route built for the test."""
    record, _ = run(tmp_path, {"answer": answer_of("pqq_catalog_absence"), "mutations": ["output_cut"],
                               "calls": [["list_evidence", {}]]}, TRACKED,
                    trial=trial_of("pqq_catalog_absence", "L2"))
    assert record["status"] == "VALID", record
    assert record["output_cuts_accepted"] == 1 and record["registered_status"] == "INVALID_OUTPUT"
    assert record["route_accepts_output_cut"] == {"output_tokens": 1024}
    assert record["route_id"] == "claude-code-gateway-pilot-v2"
    record, _ = run(tmp_path, l3_scenario(["output_cut"]), TRACKED, name="l3",
                    trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "VALID" and record["output_cuts_accepted_in_trial"] == 3
    assert record["registered_status"] == "INVALID_TRACE"


def test_the_declared_count_is_the_routes_not_a_constant(tmp_path):
    record, _ = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut_other_count"]},
                    accepting("claude-sonnet-4-5", tokens=1500))
    assert record["status"] == "VALID" and record["output_cuts_accepted"] == 1


@pytest.mark.parametrize("answer", [answer_of(), {"halted": "no"}], ids=["valid", "outside-the-schema"])
def test_what_follows_is_classified_as_it_is_without_the_cut(answer, tmp_path):
    """Only the two branches after the feedback branch are applied again: no answer, then the schema."""
    plain, _ = run(tmp_path, {"answer": answer}, SONNET, name="plain")
    cut, _ = run(tmp_path, {"answer": answer, "mutations": ["output_cut"]}, SONNET, name="cut")
    assert cut["status"] == plain["status"]
    assert cut.get("error") == plain.get("error")
    assert cut["output_cuts_accepted"] == 1 and "output_cuts_accepted" not in plain


def certify_again(work: Path, record: dict, route: dict, classifier) -> dict:
    runtime = json.loads((work / "runtime.json").read_text())
    return classifier(
        work, runtime, json.loads((work / "schema.json").read_text()), gateway_runtime.load_policy(route),
        role=claude_runtime.session_role(runtime["arm"], child=False),
        session_id=record["session_id"], exit_code=record["exit_code"],
    )


@pytest.mark.parametrize("found_also", [
    {"structured_output_feedback": [FEEDBACK, "StructuredOutput validator error returned to the model"]},
    {"structured_output_feedback": []},
    {"trace_errors": ["invented error"]},
    {"trace_violations": ["invented violation"]},
    {"refusal_evidence": ["invented"]},
    {"trace_audited": False},
    {"status": "INVALID_TRACE"},
    {"error": "no structured output"},  # INVALID_OUTPUT reached by another branch
], ids=lambda found: next(iter(found)))
def test_each_other_thing_the_registered_rules_found_keeps_their_status(found_also, tmp_path):
    """The gate on the registered record, one field at a time, over a transcript that would be accepted."""
    record, work = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut"]}, SONNET)
    assert record["status"] == "VALID" and record["output_cuts_accepted"] == 1
    runtime = json.loads((work / "runtime.json").read_text())
    schema = json.loads((work / "schema.json").read_text())
    policy = gateway_runtime.load_policy(SONNET)
    registered = certify_again(work, record, SONNET, run_claude_program.certify)
    assert gateway_runtime.accept_output_cut(dict(registered), work, runtime, schema, policy)["status"] == "VALID"
    found = {**registered, **found_also}
    assert gateway_runtime.accept_output_cut(dict(found), work, runtime, schema, policy) == found


def test_a_recovered_session_without_an_answer_is_invalid_output(tmp_path):
    record, work = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut"]}, SONNET)
    (work / "answer.json").unlink()
    again = certify_again(work, record, SONNET, gateway_runtime.certify_on_route)
    assert again["status"] == "INVALID_OUTPUT" and again["error"] == "no structured output"
    assert again["output_cuts_accepted"] == 1 and again["registered_status"] == "INVALID_OUTPUT"


def test_the_registered_classifier_is_put_back_and_still_says_invalid_output(tmp_path):
    original = run_claude_program.certify
    record, work = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut"]}, SONNET)
    assert record["status"] == "VALID"
    assert run_claude_program.certify is original
    assert certify_again(work, record, SONNET, run_claude_program.certify)["status"] == "INVALID_OUTPUT"


# --- the three-specialist arm ----------------------------------------------------------


def l3_scenario(child_mutations: list[str]) -> dict:
    calls = [["delegate_specialist", {"role": role, "task": "invented"}] for role in ROLES]
    return {"root": {"answer": answer_of("pqq_catalog_absence"), "calls": calls},
            "child": {"answer": CHILD_REPORT, "mutations": child_mutations}}


def registered_view(work: Path, record: dict, route: dict) -> dict:
    """What the registered rules alone say of a coordinator's folder."""
    assert run_claude_program.certify.__module__ == "run_claude_program"
    return certify_again(work, record, route, run_claude_program.certify)


def test_a_recovered_specialist_still_reports_to_its_coordinator(tmp_path):
    record, work = run(tmp_path, l3_scenario(["output_cut"]), SONNET,
                       trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "VALID", record
    assert record["child_statuses"] == dict.fromkeys(ROLES, "VALID")
    assert "output_cuts_accepted" not in record  # the coordinator's own replies were not cut
    assert record["output_cuts_accepted_in_trial"] == 3
    # The coordinator's record still says what the registered rules alone make of it.
    registered = registered_view(work, record, SONNET)
    assert registered["status"] == "INVALID_TRACE"
    assert record["registered_status"] == "INVALID_TRACE"
    assert record["registered_trace_errors"] == registered["trace_errors"]
    assert len(record["registered_trace_errors"]) == 3 and "registered_error" not in record
    assert record["trace_errors"] == []
    for role in ROLES:
        child = json.loads((work / "children" / role / "record.json").read_text())
        assert child["status"] == "VALID" and child["output_cuts_accepted"] == 1
        assert child["registered_status"] == "INVALID_OUTPUT"
    assert run_claude_program.certify.__module__ == "run_claude_program"


def test_a_cut_in_the_evidence_arm_is_accepted_with_its_receipts(tmp_path):
    """The arm the route really cut: a session that also called the evidence server."""
    record, work = run(tmp_path, {"answer": answer_of("pqq_catalog_absence"), "mutations": ["output_cut"],
                                  "calls": [["list_evidence", {}]]}, SONNET,
                       trial=trial_of("pqq_catalog_absence", "L2"))
    assert record["status"] == "VALID", record
    assert record["output_cuts_accepted"] == 1 and record["output_cuts_accepted_in_trial"] == 1
    assert record["shared_evidence_calls"] == 1
    assert len((work / "server_tool_calls.jsonl").read_text().splitlines()) == 1


def test_a_coordinator_and_its_specialists_all_cut_are_all_accepted(tmp_path):
    """What the one real three-specialist trial showed: the coordinator and a specialist cut together."""
    scenario = l3_scenario(["output_cut"])
    scenario["root"]["mutations"] = ["output_cut_two_blocks"]
    record, work = run(tmp_path, scenario, SONNET, trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "VALID", record
    assert record["output_cuts_accepted"] == 1
    assert record["child_statuses"] == dict.fromkeys(ROLES, "VALID")
    assert record["output_cuts_accepted_in_trial"] == 4
    registered = registered_view(work, record, SONNET)
    assert registered["status"] == "INVALID_TRACE" == record["registered_status"]
    assert record["registered_trace_errors"] == registered["trace_errors"]
    assert "registered_error" not in record  # the registered rules stop at the trace errors


def test_a_session_nothing_was_accepted_in_carries_no_registered_view(tmp_path):
    record, _ = run(tmp_path, l3_scenario([]), SONNET, trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "VALID", record
    assert not [key for key in record if key.startswith("registered_")]
    assert record["output_cuts_accepted_in_trial"] == 0
    assert record["route_accepts_output_cut"] == {"output_tokens": 1024}


def test_a_session_out_of_time_is_classified_inside_the_scope_and_never_accepted(tmp_path, monkeypatch):
    """The deadline rule is called with the route's classifier in place, and put back after."""
    seen = []
    registered = gateway_runtime.classify_interrupted

    def watched(*args, **kwargs):
        seen.append(run_claude_program.certify)
        return registered(*args, **kwargs)

    monkeypatch.setattr(gateway_runtime, "classify_interrupted", watched)
    route = {**SONNET, "execution": {**SONNET["execution"], "timeout_seconds": 1}}
    record, _ = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut"], "sleep": 20}, route)
    assert record["status"] == "TIMEOUT", record
    assert seen == [gateway_runtime.certify_on_route]
    assert run_claude_program.certify.__module__ == "run_claude_program"
    assert "output_cuts_accepted" not in record and record["output_cuts_accepted_in_trial"] == 0


def test_under_the_scope_the_deadline_rule_does_not_list_accepted_specialists_as_failures(tmp_path):
    """The registered deadline rule over a finished coordinator's folder, with and without the scope."""
    record, work = run(tmp_path, l3_scenario(["output_cut"]), SONNET,
                       trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "VALID", record
    policy = gateway_runtime.load_policy(SONNET)
    arguments = dict(role=claude_runtime.session_role("L3", child=False), session_id=record["session_id"],
                     interrupted="deadline")
    runtime = json.loads((work / "runtime.json").read_text())
    schema = json.loads((work / "schema.json").read_text())
    alone = run_claude_program.classify_interrupted(work, runtime, schema, policy, **arguments)
    with gateway_runtime.children_certified_on_route(policy):
        scoped = run_claude_program.classify_interrupted(work, runtime, schema, policy, **arguments)
    assert alone["status"] == scoped["status"] == "TIMEOUT"
    assert len([error for error in alone["trace_errors"] if "child" in error]) == 3
    assert not [error for error in scoped["trace_errors"] if "child" in error]
    assert scoped["child_statuses"] == dict.fromkeys(ROLES, "VALID")


def test_the_registered_classifier_is_put_back_after_an_error():
    policy = gateway_runtime.load_policy(SONNET)
    original = run_claude_program.certify
    with pytest.raises(RuntimeError), gateway_runtime.children_certified_on_route(policy):
        assert run_claude_program.certify is gateway_runtime.certify_on_route
        raise RuntimeError("invented")
    assert run_claude_program.certify is original
    with gateway_runtime.children_certified_on_route(gateway_runtime.load_policy(SILENT)):
        assert run_claude_program.certify is original  # a route without the setting replaces nothing


def test_without_the_setting_a_cut_specialist_ends_the_trial_as_today(tmp_path):
    record, _ = run(tmp_path, l3_scenario(["output_cut"]), SILENT,
                    trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "INVALID_TRACE", record
    assert record["output_cuts_accepted_in_trial"] == 0


def test_a_specialist_cut_some_other_way_is_not_accepted(tmp_path):
    record, _ = run(tmp_path, l3_scenario(["output_cut_other_count"]), SONNET,
                    trial=trial_of("pqq_catalog_absence", "L3"))
    assert record["status"] == "INVALID_TRACE", record
    assert record["output_cuts_accepted_in_trial"] == 0


# --- the batch -------------------------------------------------------------------------


def test_the_register_and_the_summary_carry_the_count(tmp_path):
    fake = write_fake_cli(tmp_path / "bin", {"answer": answer_of(), "mutations": ["output_cut"]})
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], tmp_path / "results", executable=fake,
                                limit=1, spend_cap_usd=5.0, route=SONNET)
    assert [row["status"] for row in found["ran"]] == ["VALID"]
    assert found["ran"][0]["output_cuts_accepted_in_trial"] == 1
    assert found["trials_with_accepted_cuts"] == 1 and found["valid_trials_with_accepted_cuts"] == 1
    line = json.loads((tmp_path / "results" / "register.jsonl").read_text().splitlines()[-1])
    assert line["output_cuts_accepted_in_trial"] == 1 and line["registered_status"] == "INVALID_OUTPUT"


def test_an_accepted_session_the_route_check_then_refuses_is_not_counted_as_valid(tmp_path):
    """Acceptance is about the session's classification; the trial's status has the last word."""
    off_route = {**SONNET, "request_id_prefix": "another_route_"}
    fake = write_fake_cli(tmp_path / "bin", {"answer": answer_of(), "mutations": ["output_cut"]})
    found = run_pilot.run_batch([trial_of("negative_nd", "L0")], tmp_path / "results", executable=fake,
                                limit=1, spend_cap_usd=5.0, route=off_route)
    row = found["ran"][0]
    assert row["status"] == "INVALID_TRACE" and row["route_errors"], row
    assert row["output_cuts_accepted"] == 1 and row["output_cuts_accepted_in_trial"] == 1
    assert found["trials_with_accepted_cuts"] == 1 and found["valid_trials_with_accepted_cuts"] == 0


def test_a_route_without_the_setting_writes_no_setting_on_its_lines(tmp_path):
    record, _ = run(tmp_path, {"answer": answer_of(), "mutations": ["output_cut"]}, SILENT)
    assert "route_accepts_output_cut" not in record
    record, _ = run(tmp_path, {"answer": answer_of()}, accepting("claude-opus-5-5"), name="other-model")
    assert "route_accepts_output_cut" not in record  # declared, but not for this trial's model
