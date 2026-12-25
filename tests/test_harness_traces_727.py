"""The harness trace instrument (#727, hook half): a session produces a tool-call log
and a model-call log, redacted at the hook, and a test can prove a run left >= 1 tool
call and a model id behind.

The campaign's own model calls (Feb-May 2026) are unrecoverable and the manifests say
so; this is the prospective account. These tests pin what a record carries, what it
never carries (payloads, credentials, home paths), and that a broken hook cannot stop
the work it traces.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK = REPO_ROOT / "scripts" / "provenance" / "harness_trace_hook.py"
TRACE = REPO_ROOT / "scripts" / "provenance" / "trace_session.py"
sys.path.insert(0, str(REPO_ROOT / "scripts" / "provenance"))

import harness_trace_hook as hook  # noqa: E402
import trace_session as trace  # noqa: E402
from tests.release_tree import unless_shipped  # noqa: E402


def test_child_model_calls_are_deposited_without_counting_child_prompts_as_humans(tmp_path):
    """#728: organization comparisons must account for every child model call."""
    parent = _transcript(tmp_path, os.path.expanduser("~"))
    child_dir = tmp_path / "s9" / "subagents"
    child_dir.mkdir(parents=True)
    child = child_dir / "agent-worker.jsonl"
    child.write_text(json.dumps({
        "type": "assistant", "sessionId": "s9", "agentId": "worker",
        "requestId": "child-request", "isSidechain": True,
        "message": {"model": "pinned-child", "content": [
            {"type": "text", "text": "PRIVATE CHILD OUTPUT"},
            {"type": "tool_use", "id": "child-tool", "name": "Read", "input": {"file_path": "evidence.csv"}},
        ]},
    }) + "\n")
    out = trace.deposit(parent, tmp_path / "deposit")
    calls = [json.loads(line) for line in (out / "model_calls.jsonl").read_text().splitlines()]
    children = [call for call in calls if call.get("agent_id") == "worker"]
    assert len(children) == 1
    assert children[0]["model"] == "pinned-child"
    assert children[0]["tool_use_ids"] == ["child-tool"]
    summary = json.loads((out / "session_summary.json").read_text())
    assert summary["n_child_model_calls"] == 1
    assert summary["n_human_turns"] == 1
    assert summary["child_transcripts"][0]["sha256"] == hashlib.sha256(child.read_bytes()).hexdigest()
    assert "PRIVATE CHILD OUTPUT" not in (out / "model_calls.jsonl").read_text()
    assert (out / "subagents" / child.name).read_bytes() == child.read_bytes()


def test_tool_identity_distinguishes_repeated_identical_inputs():
    """#727: content hashes alone cannot distinguish two calls of the same tool."""
    first = hook.make_record({"tool_name": "Read", "tool_use_id": "one", "tool_input": {"file_path": "x"}})
    second = hook.make_record({"tool_name": "Read", "tool_use_id": "two", "tool_input": {"file_path": "x"}})
    assert first["input_sha256"] == second["input_sha256"]
    assert first["tool_use_id"] == "one" and second["tool_use_id"] == "two"


def _run_hook(event: dict, root: Path, strict: bool = True) -> subprocess.CompletedProcess:
    args = [sys.executable, str(HOOK), "--root", str(root)] + (["--strict"] if strict else [])
    return subprocess.run(args, input=json.dumps(event), capture_output=True, text=True, cwd=REPO_ROOT)


def _records(root: Path, session: str) -> list[dict]:
    return [json.loads(ln) for ln in (root / session / "tool_calls.jsonl").read_text().splitlines()]


class TestToolCallLog:
    def test_a_pre_and_post_event_become_two_records_with_hashes_not_payloads(self, tmp_path):
        home = os.path.expanduser("~")
        event = {
            "hook_event_name": "PreToolUse", "session_id": "s1", "cwd": f"{home}/proj",
            "transcript_path": f"{home}/.claude/projects/x/s1.jsonl",
            "tool_name": "Bash", "tool_input": {"command": "uv run pytest -q"},
        }
        assert _run_hook(event, tmp_path).returncode == 0
        post = dict(event, hook_event_name="PostToolUse", tool_response={"stdout": "3 passed", "exit_code": 0})
        assert _run_hook(post, tmp_path).returncode == 0
        pre, pst = _records(tmp_path, "s1")
        assert pre["event"] == "PreToolUse" and pst["event"] == "PostToolUse"
        assert pre["tool"] == "Bash" and pre["input_summary"] == "uv run pytest -q"
        expected = hashlib.sha256(json.dumps(event["tool_input"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        assert pre["input_sha256"] == expected == pst["input_sha256"]
        assert "output_sha256" not in pre and len(pst["output_sha256"]) == 64
        blob = json.dumps([pre, pst])
        assert "3 passed" not in blob and home not in blob  # no payload, no home path
        assert pre["cwd"] == "~/proj" and pre["transcript_path"].startswith("~/")

    def test_credentials_are_redacted_at_the_hook(self, tmp_path):
        event = {
            "hook_event_name": "PreToolUse", "session_id": "s2", "tool_name": "Bash",
            "tool_input": {"command": "curl -H 'Authorization: Bearer abc123' https://x --data api_key=SECRET9"},
        }
        assert _run_hook(event, tmp_path).returncode == 0
        (rec,) = _records(tmp_path, "s2")
        assert "abc123" not in rec["input_summary"] and "SECRET9" not in rec["input_summary"]
        assert "<redacted>" in rec["input_summary"]
        assert "SECRET9" not in json.dumps(rec)

    def test_file_tools_are_summarised_by_path_and_the_summary_is_capped(self, tmp_path):
        event = {"hook_event_name": "PreToolUse", "session_id": "s3", "tool_name": "Edit",
                 "tool_input": {"file_path": "/x/" + "a" * 500, "old_string": "PRIVATE", "new_string": "x"}}
        assert _run_hook(event, tmp_path).returncode == 0
        (rec,) = _records(tmp_path, "s3")
        assert rec["input_summary"].startswith("/x/aaa") and len(rec["input_summary"]) == hook.SUMMARY_CHARS
        assert "PRIVATE" not in json.dumps(rec)

    def test_a_broken_event_never_blocks_the_tool_but_strict_mode_reports_it(self, tmp_path):
        r = subprocess.run([sys.executable, str(HOOK), "--root", str(tmp_path)], input="not json", capture_output=True, text=True)
        assert r.returncode == 0 and not any(tmp_path.iterdir())
        r = subprocess.run([sys.executable, str(HOOK), "--root", str(tmp_path), "--strict"], input="not json", capture_output=True, text=True)
        assert r.returncode == 1 and "harness_trace_hook" in r.stderr

    def test_the_opt_out_writes_nothing_and_blocks_nothing(self, tmp_path):
        """#795: MGA_TRACE_OFF=1 turns the hook off for a session that does not want a trace."""
        env = dict(os.environ, MGA_TRACE_OFF="1")
        r = subprocess.run([sys.executable, str(HOOK), "--root", str(tmp_path), "--strict"],
                           input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s0", "tool_name": "Bash", "tool_input": {}}),
                           capture_output=True, text=True, env=env)
        assert r.returncode == 0 and not any(tmp_path.iterdir())

    def test_missing_keys_produce_a_record_with_nulls_not_a_crash(self, tmp_path):
        assert _run_hook({"hook_event_name": "PreToolUse"}, tmp_path).returncode == 0
        (rec,) = _records(tmp_path, "unknown-session")
        assert rec["tool"] is None and rec["input_sha256"] is None

    def test_the_hook_is_stdlib_only_so_it_can_run_without_the_project_env(self):
        src = HOOK.read_text()
        for third_party in ("import yaml", "import pandas", "import numpy", "from microgrowagents"):
            assert third_party not in src


def _transcript(tmp_path: Path, home: str) -> Path:
    lines = [
        {"type": "user", "sessionId": "s9", "timestamp": "2026-09-11T00:00:00Z", "message": {"role": "user", "content": "design round 3"}},
        {"type": "assistant", "sessionId": "s9", "timestamp": "2026-09-11T00:00:01Z", "uuid": "u1", "requestId": "req1",
         "message": {"model": "claude-fable-5-1", "role": "assistant", "stop_reason": "tool_use",
                     "content": [{"type": "text", "text": "SECRET-PROSE"}, {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}],
                     "usage": {"input_tokens": 10, "output_tokens": 5}}},
        {"type": "user", "sessionId": "s9", "timestamp": "2026-09-11T00:00:02Z",
         "message": {"role": "user", "content": [{"type": "tool_result", "content": "a b c"}]}},
        {"type": "user", "sessionId": "s9", "timestamp": "2026-09-11T00:00:02Z", "isCompactSummary": True,
         "message": {"role": "user", "content": "This session is being continued from a previous conversation"}},
        {"type": "user", "sessionId": "s9", "timestamp": "2026-09-11T00:00:02Z",
         "message": {"role": "user", "content": "<system-reminder>\n[SYSTEM NOTIFICATION - NOT USER INPUT]</system-reminder>"}},
        {"type": "assistant", "sessionId": "s9", "timestamp": "2026-09-11T00:00:03Z", "uuid": "u2", "requestId": "req2",
         "message": {"model": "claude-opus-5", "role": "assistant", "stop_reason": "end_turn",
                     "content": [{"type": "text", "text": "done"}], "usage": {"input_tokens": 12, "output_tokens": 2}}},
    ]
    p = tmp_path / "s9.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return p


class TestModelCallLog:
    def test_a_run_leaves_a_model_id_and_at_least_one_tool_call(self, tmp_path):
        """The DONE-WHEN of #727's hook half, on a synthetic session."""
        root = tmp_path / "traces"
        home = os.path.expanduser("~")
        transcript = _transcript(tmp_path, home)
        _run_hook({"hook_event_name": "PreToolUse", "session_id": "s9", "tool_name": "Bash", "tool_input": {"command": "ls"},
                   "transcript_path": str(transcript)}, root)
        out = trace.deposit(transcript, root)
        assert out == root / "s9"
        summary = json.loads((out / "session_summary.json").read_text())
        assert summary["models"] == {"claude-fable-5-1": 1, "claude-opus-5": 1}
        assert summary["n_tool_use_blocks"] >= 1 and summary["n_tool_call_log_records"] == 1
        # the tool_result turn, the compaction summary and the system reminder are not a person (#797)
        assert summary["n_user_turns"] == 4 and summary["n_human_turns"] == 1 and summary["n_injected_user_turns"] == 2
        assert summary["transcript_sha256"] == hashlib.sha256(transcript.read_bytes()).hexdigest()
        calls = [json.loads(ln) for ln in (out / "model_calls.jsonl").read_text().splitlines()]
        assert [c["model"] for c in calls] == ["claude-fable-5-1", "claude-opus-5"]
        assert calls[0]["tool_use"] == ["Bash"] and calls[0]["request_id"] == "req1"
        # #796: the model-call record joins the tool-call record on the same canonical hash
        (rec,) = [json.loads(ln) for ln in (out / "tool_calls.jsonl").read_text().splitlines()]
        assert calls[0]["tool_use_input_sha256"] == [rec["input_sha256"]]
        assert "SECRET-PROSE" not in (out / "model_calls.jsonl").read_text()  # payload-free
        assert "SECRET-PROSE" in (out / "transcript.jsonl").read_text()  # the verbatim copy keeps it, locally

    def test_the_transcript_path_can_come_from_the_tool_call_log(self, tmp_path):
        root = tmp_path / "traces"
        transcript = _transcript(tmp_path, os.path.expanduser("~"))
        _run_hook({"hook_event_name": "PreToolUse", "session_id": "s9", "tool_name": "Bash", "tool_input": {"command": "ls"},
                   "transcript_path": str(transcript)}, root)
        assert trace.transcript_path_from_tool_log(root, "s9") == transcript
        with pytest.raises(SystemExit, match="no tool-call log"):
            trace.transcript_path_from_tool_log(root, "nope")

    def test_cli_end_to_end(self, tmp_path):
        transcript = _transcript(tmp_path, os.path.expanduser("~"))
        r = subprocess.run([sys.executable, str(TRACE), "--transcript", str(transcript), "--root", str(tmp_path / "t")],
                           capture_output=True, text=True, cwd=REPO_ROOT)
        assert r.returncode == 0, r.stderr
        assert "claude-fable-5-1" in r.stdout and (tmp_path / "t" / "s9" / "session_summary.json").exists()

    def test_a_non_json_transcript_line_is_a_named_error(self, tmp_path):
        p = tmp_path / "bad.jsonl"
        p.write_text('{"type":"user"}\nnot json\n')
        with pytest.raises(SystemExit, match="bad.jsonl:2"):
            trace.read_transcript(p)


@unless_shipped(".claude/settings.json")
def test_the_wired_command_line_actually_produces_a_record(tmp_path):
    """#798: the hook is wired as a bare `python3 <path>`; where that interpreter is not on
    the harness PATH the session silently leaves no trace. `just check-trace-hook` is the
    gate; this runs its substance."""
    settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text())
    cmd = next(h["command"] for e in settings["hooks"]["PreToolUse"] for h in e["hooks"] if "harness_trace_hook" in h["command"])
    cmd = cmd.replace('"$CLAUDE_PROJECT_DIR"', str(REPO_ROOT))
    r = subprocess.run(
        f'{cmd} --root {tmp_path} --strict', shell=True, cwd=REPO_ROOT, text=True, capture_output=True,
        input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "wired", "tool_name": "Bash", "tool_input": {"command": "true"}}),
    )
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "wired" / "tool_calls.jsonl").stat().st_size > 0


@unless_shipped(".claude/settings.json")
def test_the_hooks_are_wired_in_the_tracked_settings():
    settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text())
    for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        cmds = [h["command"] for entry in settings["hooks"][event] for h in entry["hooks"]]
        assert any("harness_trace_hook.py" in c for c in cmds), event
        assert all("uv run" not in c for c in cmds if "harness_trace_hook" in c), "the hook must not pay for uv on every tool call"
