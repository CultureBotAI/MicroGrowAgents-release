"""The one-session diagnostic of the gateway's other model id (#1963); no model is called.

Its summary is what a finding was read from, so it must not count an API error as a model
reply; its launch path must not touch the pilot's own results folder, mix up model ids, or
leave the gateway token in a folder when the trial fails.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
sys.path.insert(0, str(ROOT / "scripts/adhoc"))
import gateway_runtime  # noqa: E402
import run_l2_diagnostic_on_other_upstream_20261206 as diagnostic  # noqa: E402
import run_pilot  # noqa: E402

TOKEN = "invented-gateway-token-0123456789"


def assistant(message_id: str, block: str, tokens: int, stop: str | None, model: str = "other/model") -> dict:
    """One made-up transcript record of a reply."""
    return {"type": "assistant",
            "message": {"id": message_id, "model": model, "stop_reason": stop,
                        "content": [{"type": block}], "usage": {"output_tokens": tokens}}}


def session(folder: Path, records: list[dict], **files: dict) -> Path:
    folder.mkdir(parents=True)
    (folder / "native.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    for name, content in files.items():
        (folder / f"{name}.json").write_text(json.dumps(content))
    return folder


def test_an_api_error_record_is_not_counted_as_a_reply(tmp_path):
    """#1982: the refused request is reported in its own fields."""
    work = session(
        tmp_path / "s",
        [assistant("msg_a", "thinking", 40, None), assistant("msg_a", "tool_use", 1500, "tool_use"),
         assistant("msg_b", "thinking", 1024, "max_tokens"),
         assistant("0000-not-a-message-id", "text", 0, "stop_sequence", model="<synthetic>")],
        cli_result={"terminal_reason": "api_error", "is_error": True},
        runtime={"model": "other/model"},
    )
    found = diagnostic.summarize({"status": "MODEL_ERROR", "case": "c"}, work)
    assert found["replies"] == 2 and found["api_error_records"] == 1
    assert found["terminal_reason"] == "api_error"
    assert found["id_prefixes"] == ["msg_a", "msg_b"]
    assert found["cut_replies"] == 1 and found["cut_reply_output_tokens"] == [1024]
    assert found["uncut_replies_with_thinking_above_1024"] == 1
    assert found["gateway_model"] == "other/model"  # from runtime.json when the record has no field


def test_a_session_without_an_error_reports_none(tmp_path):
    work = session(tmp_path / "s", [assistant("msg_a", "tool_use", 10, "tool_use")])
    found = diagnostic.summarize({"status": "VALID", "diagnostic_gateway_model": "x/y"}, work)
    assert found["api_error_records"] == 0 and found["terminal_reason"] is None
    assert found["gateway_model"] == "x/y"


def test_records_without_a_message_id_are_counted_apart(tmp_path):
    """#1985: they are not merged into one reply."""
    work = session(tmp_path / "s", [assistant("msg_a", "tool_use", 10, "tool_use"),
                                    {"type": "assistant"}, {"type": "assistant", "message": None}])
    found = diagnostic.summarize({"status": "VALID"}, work)
    assert found["replies"] == 1 and found["records_without_message_id"] == 2
    assert found["id_prefixes"] == ["msg_a"]


def test_summarizing_a_folder_without_a_record_says_so(tmp_path, capsys):
    (tmp_path / "sessions" / "abc").mkdir(parents=True)
    with pytest.raises(SystemExit):
        diagnostic.main(["--results", str(tmp_path), "--summarize", "abc"])
    assert "no record.json" in capsys.readouterr().err


@pytest.fixture
def no_launch(monkeypatch):
    """Nothing in a refusal test may reach a session, whatever the script does (#1985)."""
    monkeypatch.delenv(gateway_runtime.URL_ENV, raising=False)
    monkeypatch.delenv(gateway_runtime.KEY_ENV, raising=False)

    def never(*positional, **named):
        raise AssertionError("a trial was started")

    monkeypatch.setattr(run_pilot, "run_trial", never)
    monkeypatch.setattr(gateway_runtime, "run_model", never)


@pytest.mark.parametrize("marker", ["register.jsonl", "batch.lock"])
def test_it_refuses_a_pilot_results_folder(marker, tmp_path, capsys, no_launch):
    """#1984: a diagnostic folder there would stop the next batch or settle a real slot."""
    (tmp_path / marker).write_text("")
    with pytest.raises(SystemExit):
        diagnostic.main(["--results", str(tmp_path), "--case", "negative_nd"])
    assert "pilot" in capsys.readouterr().err


@pytest.mark.parametrize("extra", [["--model", "claude-opus-5-5"], ["--gateway-model", "other/claude-opus-5-5"]])
def test_the_two_model_ids_are_given_together_or_not_at_all(extra, tmp_path, capsys, no_launch):
    """#1984: one id alone would run the other id's default under the wrong slot."""
    with pytest.raises(SystemExit):
        diagnostic.main(["--results", str(tmp_path), "--case", "negative_nd", *extra])
    assert "together" in capsys.readouterr().err


@pytest.fixture
def stubbed(monkeypatch):
    """The route variables, a stand-in binary and recorded signal handlers; no session can start."""
    monkeypatch.setenv(gateway_runtime.URL_ENV, "https://gateway.invalid")
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)
    monkeypatch.setattr(gateway_runtime, "verify_binary", lambda policy: Path("/nonexistent/claude"))
    monkeypatch.setattr(gateway_runtime, "run_model", lambda *a, **k: pytest.fail("a session was started"))
    monkeypatch.setattr(run_pilot, "prepare", run_pilot.prepare)  # restored after the test, whatever happens
    handlers = {}
    monkeypatch.setattr(diagnostic.signal, "signal", lambda number, handler: handlers.__setitem__(number, handler))
    return handlers


def test_a_failed_trial_still_gets_its_folder_searched_for_the_token(tmp_path, monkeypatch, stubbed):
    """#1984: the batch does this after a launcher error; the bare call has to as well."""
    built = run_pilot.prepare
    seen = {}

    def failing_trial(trial, results, *, executable, route, run_id):
        work = results / "sessions" / run_id
        work.mkdir(parents=True)
        (work / "stderr.txt").write_text("Authorization: Bearer " + TOKEN)
        seen["work"] = work
        seen["model"] = run_pilot.prepare(trial, work, route)[0]["model"]
        seen["handlers"] = dict(stubbed)
        raise ValueError("after the session")

    monkeypatch.setattr(run_pilot, "run_trial", failing_trial)
    with pytest.raises(ValueError, match="after the session"):
        diagnostic.main(["--results", str(tmp_path / "results"), "--case", "negative_nd"])
    assert TOKEN not in (seen["work"] / "stderr.txt").read_text()
    assert seen["model"] == "amazon/claude-sonnet-4-5"
    assert run_pilot.prepare is built  # #1985: the script puts the runner's function back itself
    # #1985: a terminate or hang-up signal leaves through the same path, so the folder is searched.
    assert seen["handlers"] == {diagnostic.signal.SIGTERM: run_pilot.end_on_signal,
                                diagnostic.signal.SIGHUP: run_pilot.end_on_signal}


def test_a_failed_token_search_does_not_hide_the_trials_error(tmp_path, monkeypatch, capsys, stubbed):
    """#1985: the trial's error is the one that is raised; the failed search is reported."""
    def failing_trial(trial, results, *, executable, route, run_id):
        (results / "sessions" / run_id).mkdir(parents=True)
        raise ValueError("after the session")

    def failing_search(folder, token):
        raise OSError("unreadable")

    monkeypatch.setattr(run_pilot, "run_trial", failing_trial)
    monkeypatch.setattr(gateway_runtime, "scrub_token", failing_search)
    with pytest.raises(ValueError, match="after the session"):
        diagnostic.main(["--results", str(tmp_path / "results"), "--case", "negative_nd"])
    assert "could not be searched for the token" in capsys.readouterr().err


def test_a_finished_trial_gets_the_id_it_called_on_its_record(tmp_path, monkeypatch, capsys, stubbed):
    """#1985: the path after a session that ran, with the runner's trial function stood in for."""
    built = run_pilot.prepare

    def finished_trial(trial, results, *, executable, route, run_id):
        work = session(results / "sessions" / run_id, [assistant("msg_a", "tool_use", 10, "tool_use")])
        record = {**trial, "status": "VALID", "run_id": run_id, "work_path": str(work.relative_to(results))}
        gateway_runtime.write_json(work / "record.json", record)
        return record

    monkeypatch.setattr(run_pilot, "run_trial", finished_trial)
    results = tmp_path / "results"
    assert diagnostic.main(["--results", str(results), "--case", "negative_nd"]) == 0
    printed = json.loads(capsys.readouterr().out)
    saved = json.loads((results / "sessions" / printed["run_id"] / "record.json").read_text())
    assert saved["model"] == "claude-sonnet-4-5"  # the slot, as the runner writes it
    assert saved["diagnostic_gateway_model"] == printed["gateway_model"] == "amazon/claude-sonnet-4-5"
    assert printed["replies"] == 1 and run_pilot.prepare is built
    assert not (results / "register.jsonl").exists()
