"""Claude Code runtime for the registered Claude cohorts (no model is ever called).

Pins the per-arm ``claude -p`` command to the registered runtime policy, the explicit
environment allowlist, the per-session settings and MCP files, the absolute wall
deadline with process-group cleanup, the exactly-one native transcript rule under an
explicit CLAUDE_CONFIG_DIR, and the payload-free model-call log.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_runtime  # noqa: E402
from claude_fake_cli import valid_session, write_fake_cli  # noqa: E402
from evidence_server import TOOLS  # noqa: E402

POLICY = json.loads((ROOT / "provenance/prereg/claude_runtime_policy_v1.json").read_text())
EVIDENCE = [f"mcp__evidence__{name}" for name, _, _ in TOOLS]
SID = "11111111-2222-4333-8444-555555555555"


def golden(work: Path, executable: str, tools: list[str], model: str = "claude-opus-5-5"):
    return [
        executable, "-p", "--restricted", "--setting-sources", "",
        "--settings", str(work / "settings.json"),
        "--strict-mcp-config", "--mcp-config", str(work / "mcp.json"),
        "--tools", "", "--allowedTools", ",".join(tools),
        "--permission-mode", "dontAsk", "--permission-prompts", "none",
        "--disable-slash-commands", "--model", model, "--effort", "high",
        "--session-id", SID, "--system-prompt-file", str(work / "system.txt"),
        "--json-schema", (work / "schema.json").read_text(),
        "--output-format", "stream-json", "--verbose",
    ]


@pytest.mark.parametrize(
    "role, tools",
    [
        ("L0", ["StructuredOutput"]),
        ("L1", ["StructuredOutput"]),
        ("L2", ["StructuredOutput", *EVIDENCE]),
        ("L3", ["StructuredOutput", *EVIDENCE, "mcp__evidence__delegate_specialist"]),
        ("L3_child", ["StructuredOutput", *EVIDENCE]),
    ],
)
def test_golden_command_per_arm(tmp_path, role, tools):
    (tmp_path / "schema.json").write_text('{"type": "object"}\n')
    command = claude_runtime.make_command(
        POLICY, tmp_path, executable="/pinned/claude", model="claude-opus-5-5",
        role=role, session_id=SID, effort="high",
    )
    assert command == golden(tmp_path, "/pinned/claude", tools)
    assert not set(command) & set(POLICY["command"]["forbidden_flags"])


def test_registered_tool_sets_are_the_evidence_server_tools():
    assert claude_runtime.allowed_tools(POLICY, "L2") == ["StructuredOutput", *EVIDENCE]
    assert claude_runtime.allowed_tools(POLICY, "L3")[-1] == "mcp__evidence__delegate_specialist"
    with pytest.raises(ValueError):
        claude_runtime.allowed_tools(POLICY, "L4")


@pytest.mark.parametrize("bad", [
    {"effort": "medium"},
    {"session_id": "not-a-uuid"},
    {"model": ""},
])
def test_command_rejects_unregistered_effort_session_or_model(tmp_path, bad):
    (tmp_path / "schema.json").write_text("{}")
    kwargs = dict(executable="/pinned/claude", model="claude-opus-5-5", role="L0",
                  session_id=SID, effort="high")
    kwargs.update(bad)
    with pytest.raises(ValueError):
        claude_runtime.make_command(POLICY, tmp_path, **kwargs)


def test_command_rejects_a_policy_that_adds_a_forbidden_flag(tmp_path):
    (tmp_path / "schema.json").write_text("{}")
    policy = json.loads(json.dumps(POLICY))
    policy["command"]["flags"] += ["--max-budget-usd", "5"]
    with pytest.raises(ValueError, match="forbidden"):
        claude_runtime.make_command(policy, tmp_path, executable="/x", model="m", role="L0",
                                    session_id=SID, effort="high")


def test_session_role_maps_children_to_the_child_tool_set():
    assert claude_runtime.session_role("L2", child=True) == "L3_child"
    assert claude_runtime.session_role("L3", child=False) == "L3"
    with pytest.raises(ValueError):
        claude_runtime.session_role("L3", child=True)


SOURCE_ENV = {
    "HOME": "/Users/someone",
    "PATH": "/usr/bin:/bin",
    "USER": "someone",
    "LOGNAME": "someone",
    "TMPDIR": "/tmp/x/",
    "LANG": "en_US.UTF-8",
    "CLAUDE_CONFIG_DIR": "/Users/someone/.claude-operator",
    "ANTHROPIC_API_KEY": "sk-invented",
    "ANTHROPIC_AUTH_TOKEN": "invented",
    "CLAUDE_CODE_OAUTH_TOKEN": "invented",
    "ANTHROPIC_MODEL": "claude-opus-5",
    "ANTHROPIC_BASE_URL": "https://example.invalid",
    "CLAUDE_CODE_EFFORT_LEVEL": "low",
    "CLAUDECODE": "1",
    "CLAUDE_CODE_ENTRYPOINT": "cli",
    "CLAUDE_CODE_EXECPATH": "/x",
    "CLAUDE_CODE_SESSION_ID": "parent",
    "CLAUDE_CODE_CHILD_SESSION": "1",
    "OPENAI_API_KEY": "invented",
    "MGA_STRICT_FAILURES": "1",
    "PYTHONPATH": "/somewhere",
}


def test_environment_is_an_explicit_allowlist(tmp_path):
    env = claude_runtime.build_environment(SOURCE_ENV, tmp_path / "profile", POLICY)
    keep = {k: SOURCE_ENV[k] for k in ("HOME", "PATH", "USER", "LOGNAME", "TMPDIR", "LANG")}
    assert env == {**keep, "CLAUDE_CONFIG_DIR": str(tmp_path / "profile"),
                   **POLICY["environment"]["set"]}
    assert env["HOME"] == SOURCE_ENV["HOME"], "HOME must never be overridden"
    for name in POLICY["environment"]["unset"]:
        assert name not in env
    assert not any(k.startswith("CLAUDE_CODE_") and k not in POLICY["environment"]["set"]
                   for k in env)
    for switch in ("CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK", "CLAUDE_CODE_NO_MODEL_FALLBACK",
                   "CLAUDE_CODE_DISABLE_REFUSAL_RETRY", "DISABLE_AUTOUPDATER",
                   "ENABLE_CLAUDEAI_MCP_SERVERS", "ENABLE_TOOL_SEARCH", "DISABLE_COMPACT"):
        assert switch in env


@pytest.mark.parametrize("config_dir", ["relative/profile", ""])
def test_environment_requires_an_explicit_absolute_config_dir(config_dir):
    with pytest.raises(ValueError):
        claude_runtime.build_environment(SOURCE_ENV, config_dir, POLICY)


def test_environment_requires_home_for_the_keychain_login(tmp_path):
    source = {k: v for k, v in SOURCE_ENV.items() if k != "HOME"}
    with pytest.raises(ValueError, match="HOME"):
        claude_runtime.build_environment(source, tmp_path, POLICY)


def test_settings_switch_off_memory_claude_md_and_model_switching(tmp_path):
    path = claude_runtime.write_settings(tmp_path, POLICY)
    settings = json.loads(path.read_text())
    assert settings == {"autoMemoryEnabled": False, "claudeMdExcludes": ["**"],
                        "switchModelsOnFlag": False, "includeGitInstructions": False,
                        # The built-in plugins the live probe found enabled (one loads
                        # AGENTS.md as project instructions, one adds a skill).
                        "enabledPlugins": {"cc-plugin-agents-md@builtin": False,
                                           "cc-plugin-plugin-authoring@builtin": False}}


def test_mcp_config_is_empty_without_tools_and_strict_with_tools(tmp_path):
    env = {"HOME": "/h", "CLAUDE_CONFIG_DIR": "/p"}
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    empty = claude_runtime.write_mcp_config(tmp_path / "a", POLICY, role="L1", server=None,
                                            env=env)
    assert json.loads(empty.read_text()) == {"mcpServers": {}}
    with pytest.raises(ValueError):
        claude_runtime.write_mcp_config(tmp_path / "a", POLICY, role="L0",
                                        server=["/py", "s.py"], env=env)
    full = claude_runtime.write_mcp_config(tmp_path / "b", POLICY, role="L2",
                                           server=["/py", "s.py", "--config", "r.json"],
                                           env=env)
    assert json.loads(full.read_text()) == {"mcpServers": {"evidence": {
        "type": "stdio", "command": "/py", "args": ["s.py", "--config", "r.json"],
        "env": env, "timeout": 1260000}}}


def test_server_command_uses_the_claude_evidence_server(tmp_path):
    command = claude_runtime.server_command(tmp_path / "runtime.json")
    assert command[0] == sys.executable
    assert command[1].endswith("scripts/prereg/claude_evidence_server.py")
    assert command[2:] == ["--config", str(tmp_path / "runtime.json")]


def test_deadline_kills_the_whole_process_group(tmp_path):
    late = tmp_path / "late"
    fake = write_fake_cli(tmp_path / "bin", {"sleep": 30, "late_marker": str(late)})
    work = tmp_path / "work"
    (work / "cwd").mkdir(parents=True)
    (work / "mcp.json").write_text('{"mcpServers": {}}')
    (work / "system.txt").write_text("s")
    command = [str(fake), "--allowedTools", "StructuredOutput", "--json-schema", "{}",
               "--system-prompt-file", str(work / "system.txt"), "--session-id", SID,
               "--mcp-config", str(work / "mcp.json"), "--model", "m", "--effort", "high"]
    env = claude_runtime.build_environment(SOURCE_ENV, tmp_path / "profile", POLICY)
    started = time.time()
    with pytest.raises(subprocess.TimeoutExpired):
        claude_runtime.execute(command, "prompt", work, env=env, deadline=time.time() + 2)
    assert time.time() - started < 15
    time.sleep(0.5)
    assert not late.exists(), "the session continued past the absolute deadline"
    assert (work / "stream.jsonl").read_text().startswith('{"type": "system"')


def test_already_expired_deadline_launches_nothing(tmp_path):
    marker = tmp_path / "started"
    (tmp_path / "cwd").mkdir()
    with pytest.raises(subprocess.TimeoutExpired):
        claude_runtime.execute(
            [sys.executable, "-c", f"open({str(marker)!r}, 'w')"], "", tmp_path,
            env={"HOME": "/h"}, deadline=time.time() - 1,
        )
    assert not marker.exists()


def test_execute_passes_only_the_given_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-invented")
    (tmp_path / "cwd").mkdir()
    out = tmp_path / "env.json"
    script = f"import json,os; open({str(out)!r},'w').write(json.dumps(dict(os.environ)))"
    code = claude_runtime.execute([sys.executable, "-c", script], "", tmp_path,
                                  env={"HOME": "/h", "MARK": "1"}, deadline=time.time() + 30)
    assert code == 0
    seen = json.loads(out.read_text())
    assert "ANTHROPIC_API_KEY" not in seen and seen["MARK"] == "1"


def _transcript(config_dir: Path, project: str, session_id: str, records: list) -> Path:
    path = config_dir / "projects" / project / f"{session_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return path


def test_native_transcript_is_copied_from_the_explicit_config_dir(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    source = _transcript(tmp_path / "profile", "-some-cwd", SID, [{"type": "user"}])
    _transcript(tmp_path / "profile", "-other", str(uuid.uuid4()), [{"type": "user"}])
    target = claude_runtime.retain_native(work, SID, tmp_path / "profile")
    assert target == work / "native.jsonl"
    assert target.read_bytes() == source.read_bytes()
    with pytest.raises(FileExistsError):
        claude_runtime.retain_native(work, SID, tmp_path / "profile")


@pytest.mark.parametrize("copies", [0, 2])
def test_native_transcript_requires_exactly_one_match(tmp_path, copies):
    work = tmp_path / "work"
    work.mkdir()
    for index in range(copies):
        _transcript(tmp_path / "profile", f"-p{index}", SID, [{"type": "user"}])
    with pytest.raises(ValueError, match="exactly one"):
        claude_runtime.retain_native(work, SID, tmp_path / "profile")
    assert not (work / "native.jsonl").exists()


def test_native_lookup_never_falls_back_to_the_home_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    _transcript(tmp_path / "home" / ".claude", "-p", SID, [{"type": "user"}])
    (tmp_path / "work").mkdir()
    with pytest.raises(ValueError):
        claude_runtime.retain_native(tmp_path / "work", SID, tmp_path / "profile")


def test_model_calls_are_payload_free():
    stream, native = valid_session(
        session_id=SID, model="claude-opus-5-5", role="L2", tools=["StructuredOutput"],
        system="SECRET-SYSTEM", prompt="SECRET-PROMPT", answer={"notes": "SECRET-ANSWER"},
        calls=[("mcp__evidence__list_evidence", {"q": "SECRET-ARG"}, '{"x": "SECRET-OUT"}')],
    )
    rows = claude_runtime.model_calls(native)
    assert len(rows) == 2
    assert rows[0]["model"] == "claude-opus-5-5" and rows[0]["effort"] == "high"
    assert rows[0]["tool_use"] == ["mcp__evidence__list_evidence"]
    assert len(rows[0]["tool_use_input_sha256"]) == 1
    assert "SECRET" not in json.dumps(rows)


def test_the_strict_reader_refuses_a_line_that_is_not_an_object(tmp_path):
    """read_jsonl refuses what read_jsonl_partial reports (#1361)."""
    path = tmp_path / "stream.jsonl"
    path.write_text('{"type": "system"}\n[1]\n')
    with pytest.raises(ValueError, match="not a JSON object"):
        claude_runtime.read_jsonl(path)
    records, problems = claude_runtime.read_jsonl_partial(path)
    assert records == [{"type": "system"}]
    assert problems == ["stream.jsonl: line 2 is not a JSON object"]
