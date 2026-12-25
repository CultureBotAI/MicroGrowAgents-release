"""Model reviewers of the yes/no surveys: reading a reply, filling a copy, and what counts as a usable run (#2019).

The surveys here are made up and built in memory as the smallest Word package the frozen reader needs. No model
is called and no returned copy, key or real survey is read.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import zipfile

import pytest

from scripts.adhoc import review_yes_no_surveys_with_models_20261219 as runner
from scripts.adhoc import transcribe_returned_survey_20261208 as reader

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
LINE = f"{reader.QUESTION}   ☐ Yes   ☐ No"
NAMES = ["R01", "R02", "R03", "R04"]


def paragraph(text: str) -> str:
    return f'<w:p><w:pPr><w:spacing w:after="100"/></w:pPr><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def survey(path: Path, parts: list[str] | None = None) -> Path:
    """A blank made-up survey: a first page that quotes the question, then four items."""
    if parts is None:
        parts = [paragraph(reader.QUESTION)]
        for name in NAMES:
            parts += [paragraph(name), paragraph(f"What the model answered in {name}: a &amp; b"), paragraph(LINE)]
    body = f'<?xml version="1.0"?><w:document {NS}><w:body>{"".join(parts)}</w:body></w:document>'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", body)
        archive.writestr("word/styles.xml", "<styles>kept as it is</styles>")
    return path


def rows(*judged: str) -> dict[str, dict[str, str]]:
    return {name: {"item": name, "judgement": judgement, "why": "said so"} for name, judgement in zip(NAMES, judged, strict=True)}


def reply(*judged: str, names: list[str] | None = None) -> str:
    return json.dumps([{"item": name, "judgement": judgement, "why": "points to the answer"}
                       for name, judgement in zip(names or NAMES, judged, strict=False)])


# --- the reply -------------------------------------------------------------------------------------------------

def test_a_complete_reply_gives_one_judgement_and_reason_per_item() -> None:
    found = runner.judgements(reply("yes", "no", "cannot tell", "yes"), NAMES)
    assert [(name, row["judgement"]) for name, row in found.items()] == [
        ("R01", "yes"), ("R02", "no"), ("R03", "cannot tell"), ("R04", "yes")]
    assert found["R02"]["why"] == "points to the answer"


def test_text_around_the_list_and_the_case_of_a_judgement_do_not_matter() -> None:
    text = "Here are my judgements:\n```json\n" + reply("Yes", " NO ", "Cannot tell", "yes") + "\n```\nDone."
    assert [row["judgement"] for row in runner.judgements(text, NAMES).values()] == ["yes", "no", "cannot tell", "yes"]


@pytest.mark.parametrize(("text", "message"), [
    ("I cannot do this.", "no list"),
    ("[1, 2", "not readable"),
    (reply("yes", "no", "yes"), "once each and in order"),
    (reply("yes", "no", "yes", "no", names=["R01", "R03", "R02", "R04"]), "once each and in order"),
    (reply("yes", "no", "yes", "no", names=["R01", "R02", "R02", "R04"]), "once each and in order"),
    (reply("yes", "maybe", "yes", "no"), "no allowed judgement"),
    (reply("yes", "no", "yes", "no").replace('"points to the answer"', '" "', 1), "no reason"),
    (json.dumps([{"item": "R01", "judgement": "yes"}] * 4), "not an item, a judgement and a reason"),
    (json.dumps(["yes", "no", "yes", "no"]), "not an item, a judgement and a reason"),
])
def test_an_incomplete_or_unreadable_reply_is_refused(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        runner.judgements(text, NAMES)


def test_the_instruction_names_the_items_and_the_three_judgements() -> None:
    text = runner.task(NAMES)
    assert "4 items (R01 to R04)" in text
    assert "yes; no; cannot tell" in text
    assert "first page" in text


# --- the filled copy -------------------------------------------------------------------------------------------

def test_the_frozen_reader_reads_a_filled_copy_as_the_judgements_given(tmp_path: Path) -> None:
    blank = survey(tmp_path / "blank.docx")
    filled = tmp_path / "filled.docx"
    filled.write_bytes(runner.fill(blank.read_bytes(), rows("yes", "no", "cannot tell", "yes")))
    result = reader.transcribe(filled, blank)
    assert [(row["judgement"], row["how_read"]) for row in result["marks"]] == [
        ("yes", "box replaced"), ("no", "box replaced"), ("cannot tell", "nothing marked"), ("yes", "box replaced")]
    assert result["receipt"]["items_whose_shown_text_differs_from_the_blank"] == []
    assert result["receipt"]["item_order_matches_the_blank"] is True


def test_only_the_chosen_boxes_change_in_a_filled_copy(tmp_path: Path) -> None:
    blank = survey(tmp_path / "blank.docx")
    filled = tmp_path / "filled.docx"
    filled.write_bytes(runner.fill(blank.read_bytes(), rows("yes", "no", "cannot tell", "no")))
    with zipfile.ZipFile(blank) as before, zipfile.ZipFile(filled) as after:
        assert after.namelist() == before.namelist()
        assert after.read("word/styles.xml") == before.read("word/styles.xml")
        old, new = before.read("word/document.xml").decode(), after.read("word/document.xml").decode()
    assert new.count("☒") == 3
    assert new.replace("☒", "☐") == old
    assert f"{reader.QUESTION}   ☒ Yes   ☐ No" in new and f"{reader.QUESTION}   ☐ Yes   ☒ No" in new


def test_filling_twice_gives_the_same_bytes(tmp_path: Path) -> None:
    blank = survey(tmp_path / "blank.docx").read_bytes()
    assert runner.fill(blank, rows("yes", "no", "no", "yes")) == runner.fill(blank, rows("yes", "no", "no", "yes"))


def test_the_items_of_a_blank_are_named_in_order(tmp_path: Path) -> None:
    assert runner.items_of_blank(survey(tmp_path / "blank.docx").read_bytes()) == NAMES


@pytest.mark.parametrize(("change", "message"), [
    (lambda parts: parts[:3] + [paragraph(f"{reader.QUESTION}   ☒ Yes   ☐ No")] + parts[4:], "not blank"),
    (lambda parts: parts[:3] + parts[4:], "R01"),
    (lambda parts: parts + [paragraph(LINE)], "R04"),
    (lambda parts: parts[:3] + ['<w:p><w:r><w:t xml:space="preserve">' + reader.QUESTION + "   ☐ Yes</w:t></w:r>"
                                '<w:r><w:t xml:space="preserve">   ☐ No</w:t></w:r></w:p>'] + parts[4:], "R01"),
    (lambda parts: parts[:1], "no item"),
    (lambda parts: parts + parts[1:4], "twice"),
])
def test_a_survey_that_is_not_a_plain_blank_is_refused(tmp_path: Path, change, message: str) -> None:  # type: ignore[no-untyped-def]
    parts = [paragraph(reader.QUESTION)]
    for name in NAMES:
        parts += [paragraph(name), paragraph(f"What the model answered in {name}"), paragraph(LINE)]
    data = survey(tmp_path / "blank.docx", change(parts)).read_bytes()
    with pytest.raises(ValueError, match=message):
        runner.items_of_blank(data)
    with pytest.raises(ValueError, match=message):
        runner.fill(data, rows("yes", "no", "no", "yes"))


def test_judgements_for_other_items_than_the_surveys_are_refused(tmp_path: Path) -> None:
    blank = survey(tmp_path / "blank.docx").read_bytes()
    with pytest.raises(ValueError, match="not the survey's items"):
        runner.fill(blank, {name: row for name, row in rows("yes", "no", "no", "yes").items() if name != "R03"})
    with pytest.raises(ValueError, match="no allowed judgement"):
        runner.fill(blank, rows("yes", "no", "perhaps", "yes"))


def test_the_reasons_table_has_one_line_per_item_whatever_the_reason_holds() -> None:
    found = rows("yes", "no", "cannot tell", "yes")
    found["R02"]["why"] = "two\tparts\nand a line break"
    lines = runner.reasons_table(found).decode("utf-8").splitlines()
    assert lines[0] == "item\tjudgement\twhy"
    assert len(lines) == 5
    assert lines[2] == "R02\tno\ttwo parts and a line break"


# --- which attempt is used -------------------------------------------------------------------------------------

def test_the_first_attempt_is_made_when_nothing_is_saved(tmp_path: Path) -> None:
    assert runner.next_step(tmp_path, "model-a", repeat=False) == ("ask", 1)


def test_a_saved_usable_attempt_is_used_and_never_asked_again(tmp_path: Path) -> None:
    (tmp_path / "run_model-a_attempt1.json").write_text(json.dumps({"problems": []}), encoding="utf-8")
    assert runner.next_step(tmp_path, "model-a", repeat=False) == ("use", 1)
    assert runner.next_step(tmp_path, "model-a", repeat=True) == ("use", 1)


def test_a_failed_attempt_is_repeated_only_when_asked_and_only_once(tmp_path: Path) -> None:
    (tmp_path / "run_model-a_attempt1.json").write_text(json.dumps({"problems": ["used a tool"]}), encoding="utf-8")
    assert runner.next_step(tmp_path, "model-a", repeat=False) == ("stop", 1)
    assert runner.next_step(tmp_path, "model-a", repeat=True) == ("ask", 2)
    (tmp_path / "run_model-a_attempt2.json").write_text(json.dumps({"problems": ["no list"]}), encoding="utf-8")
    assert runner.next_step(tmp_path, "model-a", repeat=True) == ("stop", 2)
    (tmp_path / "run_model-a_attempt2.json").write_text(json.dumps({"problems": []}), encoding="utf-8")
    assert runner.next_step(tmp_path, "model-a", repeat=False) == ("use", 2)


def test_a_started_attempt_without_a_record_is_not_asked_again(tmp_path: Path) -> None:
    (tmp_path / "raw_model-a_attempt1.started").write_text("2026-12-19", encoding="utf-8")
    assert runner.next_step(tmp_path, "model-a", repeat=False) == ("stop", 1)
    assert runner.next_step(tmp_path, "model-a", repeat=True) == ("stop", 1)


# --- what each tool reported -----------------------------------------------------------------------------------
# The shapes below are those the three tools printed for a one-word request on 2026-12-19, cut down to the fields read.

def claude_output(model: str = "model-a", tools: list[str] | None = None, blocks: list[dict[str, str]] | None = None,
                  answered_by: str | None = None, turns: int = 1, subtype: str = "success") -> str:
    events = [
        {"type": "system", "subtype": "init", "model": model, "tools": tools or [], "mcp_servers": []},
        {"type": "assistant", "message": {"model": answered_by or model, "content": [{"type": "thinking", "thinking": ""}]}},
        {"type": "assistant", "message": {"model": answered_by or model, "content": blocks or [{"type": "text", "text": "ready"}]}},
        {"type": "rate_limit_event", "rate_limit_info": {}},
        {"type": "result", "subtype": subtype, "is_error": subtype != "success", "num_turns": turns, "result": "ready\n",
         "modelUsage": {model: {"outputTokens": 4}}},
    ]
    return "".join(json.dumps(event) + "\n" for event in events)


def test_a_claude_run_with_the_model_asked_one_turn_and_no_tools_has_no_problem() -> None:
    facts = runner.facts_claude(claude_output(), "model-a")
    assert facts["problems"] == []
    assert (facts["reply"], facts["reported_model"], facts["tools_offered"], facts["tools_used"], facts["turns"]) == ("ready", "model-a", [], [], 1)


@pytest.mark.parametrize(("output", "message"), [
    (claude_output(model="model-b"), "not model-a"),
    (claude_output(answered_by="model-b"), "not model-a"),
    (claude_output(tools=["Bash"]), "on offer"),
    (claude_output(blocks=[{"type": "tool_use", "name": "Read"}, {"type": "text", "text": "ready"}]), "tools were used"),
    (claude_output(turns=2), "2 turns"),
    (claude_output(subtype="error_during_execution"), "did not report success"),
    ("", "did not report success"),
    ("not json\n", "did not report success"),
])
def test_a_claude_run_that_is_not_as_declared_is_named(output: str, message: str) -> None:
    assert any(message in problem for problem in runner.facts_claude(output, "model-a")["problems"])


def codex_output(prompt: str, model: str = "model-c", effort: str = "ultra", between: str = "", answer: str = "ready") -> str:
    return ("WARNING: This thread is configured to ask a human for approval.\n"
            "OpenAI Codex v0.177.3\n--------\nworkdir: /private/var/folders/x/work\n"
            f"model: {model}\nprovider: openai\napproval: on-request\nsandbox: read-only\nreasoning effort: {effort}\n"
            "reasoning summaries: none\nsession id: 01a290c2\n--------\n"
            f"user\n{prompt}\nwarning: Failed to read global AGENTS.md instructions: Operation not permitted (os error 1)\n"
            f"warning: Code Mode is unavailable because code-mode host is disabled.\n{between}codex\n{answer}\ntokens used\n9,311\n")


PROMPT = "Reply with the single word ready.\n\n-   **Yes:** ☐ a line of the survey\nagent of change\n"


def test_a_codex_run_with_the_model_and_setting_asked_and_no_tool_entry_has_no_problem() -> None:
    facts = runner.facts_codex(codex_output(PROMPT), "model-c", "ultra", "ready\n", PROMPT)
    assert facts["problems"] == []
    assert (facts["reply"], facts["reported_model"], facts["reported_effort"], facts["tools_used"]) == ("ready", "model-c", "ultra", [])
    assert facts["prompt_echoed_as_sent"] is True


def test_the_words_of_the_prompt_and_of_the_reply_are_not_taken_for_tool_entries() -> None:
    answer = "[\n {\"item\": \"R01\", \"judgement\": \"yes\", \"why\": \"said so\"}\n]\nexec\ndone"
    facts = runner.facts_codex(codex_output(PROMPT + "exec\ntool\n", answer=answer), "model-c", "ultra", answer, PROMPT + "exec\ntool\n")
    assert facts["problems"] == []


@pytest.mark.parametrize(("output", "answer", "message"), [
    (codex_output(PROMPT, model="model-d"), "ready", "not model-c at ultra"),
    (codex_output(PROMPT, effort="low"), "ready", "not model-c at ultra"),
    (codex_output(PROMPT, between="exec\n/bin/zsh -lc 'ls' in /private/var\n succeeded in 12ms:\n"), "ready", "tool entries"),
    (codex_output(PROMPT, between="mcp: files/read started\n"), "ready", "tool entries"),
    (codex_output(PROMPT, between="web search: fault\n"), "ready", "tool entries"),
    (codex_output(PROMPT, between="something else\n"), "ready", "tool entries"),
    (codex_output(PROMPT), None, "no last message"),
    (codex_output(PROMPT).replace("tokens used\n9,311\n", ""), "ready", "did not finish"),
    ("", "ready", "not model-c at ultra"),
])
def test_a_codex_run_that_is_not_as_declared_is_named(output: str, answer: str | None, message: str) -> None:
    assert any(message in problem for problem in runner.facts_codex(output, "model-c", "ultra", answer, PROMPT)["problems"])


def test_a_codex_prompt_that_is_not_echoed_as_sent_is_read_whole_and_said_so() -> None:
    facts = runner.facts_codex(codex_output("another prompt\nexec\n"), "model-c", "ultra", "ready", PROMPT)
    assert facts["prompt_echoed_as_sent"] is False
    assert any("tool entries" in problem for problem in facts["problems"])


def agy_output(model: str = "model-e", status: str = "SUCCESS", turns: int = 1, steps: list[dict[str, object]] | None = None) -> str:
    events: list[dict[str, object]] = [
        {"event": "init", "conversation_id": "1043", "init": {"model": model, "cwd": "/private/var/x", "permission_mode": "proceed-in-sandbox",
                                                              "tools": ["ask_question", "browser_click_element"]}},
        {"event": "step_update", "step_update": {"step_index": 0, "state": "DONE", "step_type": "user_input"}},
    ]
    events += [{"event": "step_update", "step_update": step} for step in steps or []]
    events += [
        {"event": "step_update", "step_update": {"step_index": 1, "state": "ACTIVE", "step_type": "agent_response", "text_delta": "ready"}},
        {"event": "result", "result": {"status": status, "response": "ready\n", "num_turns": turns}},
    ]
    return "".join(json.dumps(event) + "\n" for event in events)


def test_an_antigravity_run_with_the_model_asked_one_turn_and_no_tool_step_has_no_problem() -> None:
    facts = runner.facts_agy(agy_output(), "model-e")
    assert facts["problems"] == []
    assert (facts["reply"], facts["reported_model"], facts["tools_used"], facts["kinds_of_step"]) == (
        "ready", "model-e", [], ["agent_response", "user_input"])


@pytest.mark.parametrize(("output", "message"), [
    (agy_output(model="model-f"), "not model-e"),
    (agy_output(status="ERROR"), "did not report success"),
    (agy_output(turns=3), "3 turns"),
    (agy_output(steps=[{"step_index": 1, "state": "DONE", "step_type": "tool_call", "tool_name": "view_file"}]), "tools were used"),
    (agy_output(steps=[{"step_index": 1, "state": "DONE", "step_type": "run_command"}]), "tools were used"),
    ("", "did not report success"),
])
def test_an_antigravity_run_that_is_not_as_declared_is_named(output: str, message: str) -> None:
    assert any(message in problem for problem in runner.facts_agy(output, "model-e")["problems"])


def test_a_model_name_with_a_dot_keeps_its_whole_name_in_the_saved_files(tmp_path: Path) -> None:
    assert runner.raw_path(tmp_path, "gpt-6.3-astra", 1, ".started").name == "raw_gpt-6.3-astra_attempt1.started"
    assert runner.raw_path(tmp_path, "gpt-6.3-astra", 2, ".stdout").name == "raw_gpt-6.3-astra_attempt2.stdout"


# --- findings of the first review pass (#2307) ------------------------------------------------------------------

def stand_in_tool(monkeypatch: pytest.MonkeyPatch, script: str, seconds: float = 30) -> None:
    """Have ``ask`` start a small real program in place of a model's tool, outside the macOS sandbox.

    The route variables of the machine the tests run on are taken away first (a CI runner sets several addresses),
    so a test sets the ones it is about after this call.
    """
    for name in list(os.environ):
        if runner.ROUTE.fullmatch(name):
            monkeypatch.delenv(name)
    monkeypatch.setattr(runner, "SANDBOX", [])
    monkeypatch.setattr(runner, "TIMEOUT", seconds)
    monkeypatch.setattr(runner, "command_for", lambda tool, model, effort, answer, prompt: (["/bin/sh", "-c", script], ""))


def test_a_tool_stopped_at_the_time_limit_leaves_what_it_printed_and_a_record_with_that_problem(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stand_in_tool(monkeypatch, "echo printed before the stop; exec sleep 20", seconds=1)
    facts = runner.ask("claude-fable-5-2", "a prompt", tmp_path, 1)
    assert any("stopped at the time limit of 1 s" in problem for problem in facts["problems"])
    assert facts["exit_code"] is None
    assert "printed before the stop" in runner.raw_path(tmp_path, "claude-fable-5-2", 1, ".stdout").read_text(encoding="utf-8")
    assert runner.raw_path(tmp_path, "claude-fable-5-2", 1, ".started").is_file()


def test_a_survey_request_stopped_at_the_time_limit_is_recorded_as_an_attempt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blank = survey(tmp_path / "blank.docx")
    out = tmp_path / "out"
    out.mkdir()
    stand_in_tool(monkeypatch, "exec sleep 20", seconds=1)
    line = runner.review("claude-fable-5-2", blank, "a prompt", NAMES, out, repeat=False)
    assert "NOT USABLE, attempt 1" in line
    record = json.loads((out / "run_claude-fable-5-2_attempt1.json").read_text(encoding="utf-8"))
    assert any("time limit" in problem for problem in record["problems"])
    assert runner.next_step(out, "claude-fable-5-2", repeat=True) == ("ask", 2)


def saved_usable_run(out: Path, name: str, judged: list[str]) -> None:
    out.mkdir()
    (out / f"run_{name}_attempt1.json").write_text(json.dumps({"problems": []}), encoding="utf-8")
    (out / f"reply_{name}_attempt1.txt").write_text(reply(*judged), encoding="utf-8")


def test_a_saved_usable_reply_becomes_a_copy_the_frozen_reader_has_read(tmp_path: Path) -> None:
    blank = survey(tmp_path / "blank.docx")
    out = tmp_path / "out"
    saved_usable_run(out, "model-a", ["yes", "no", "cannot tell", "yes"])
    line = runner.review("model-a", blank, "a prompt", NAMES, out, repeat=False)
    assert "4 judged at attempt 1" in line
    receipt = json.loads((out / "model-a_transcribed" / "transcription_receipt.json").read_text(encoding="utf-8"))
    assert receipt["judgements"] == {"yes": 2, "no": 1, "cannot tell": 1}
    assert receipt["returned_file"] == "review_model-a.docx"
    assert receipt["returned_sha256"] == hashlib.sha256((out / "review_model-a.docx").read_bytes()).hexdigest()
    assert (out / "reasons_model-a.tsv").is_file()
    assert sorted(path.name for path in out.iterdir() if path.name.startswith(".")) == []
    assert "kept" in runner.review("model-a", blank, "a prompt", NAMES, out, repeat=False)


def test_a_copy_the_reader_reads_otherwise_is_not_left_to_be_kept(tmp_path: Path) -> None:
    blank = survey(tmp_path / "blank.docx")
    out = tmp_path / "out"
    saved_usable_run(out, "model-a", ["yes", "no", "cannot tell", "yes"])
    other = tmp_path / "another_reader.py"
    other.write_text(
        "import pathlib, sys\n"
        "out = pathlib.Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir()\n"
        "(out / 'marks.tsv').write_text('item\\tjudgement\\thow_read\\n' + ''.join(f'R0{n}\\tyes\\tbox replaced\\n' for n in range(1, 5)))\n",
        encoding="utf-8")
    for _ in range(2):  # the second call must find nothing to keep
        with pytest.raises(RuntimeError, match="does not read the filled copy"):
            runner.review("model-a", blank, "a prompt", NAMES, out, repeat=False, reader=other)
        assert not (out / "review_model-a.docx").exists()
        assert not (out / "model-a_transcribed").exists()
        assert not (out / "reasons_model-a.tsv").exists()


def test_a_tool_entry_is_recorded_by_its_kind_and_never_by_its_line() -> None:
    secret = "agent of change said the lanthanide source was sound"
    output = codex_output("another prompt\n" + secret + "\na bare line of the survey\nexec\n")
    facts = runner.facts_codex(output, "model-c", "ultra", "ready", PROMPT)
    text = json.dumps(facts)
    assert "lanthanide" not in text and "bare line of the survey" not in text and "another prompt" not in text
    assert facts["tools_used"] == ["a line that is no known entry", "agent", "exec"]
    assert any("3 line(s)" in problem or "4 line(s)" in problem for problem in facts["problems"])


# --- findings of the second review pass (#2308) -----------------------------------------------------------------

def test_a_one_word_request_with_a_problem_is_marked_and_fails_the_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stand_in_tool(monkeypatch, "echo not a report")
    line = runner.canary("claude-fable-5-2", tmp_path)
    assert "NOT USABLE" in line
    assert runner.main(["--canary", "--only", "claude-opus-5-5", "--out", str(tmp_path)]) == 1


def test_a_tool_report_of_another_shape_is_a_problem_of_the_run_and_still_leaves_a_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    odd = json.dumps({"type": "system", "subtype": "init", "model": "claude-fable-5-2", "tools": [], "mcp_servers": ["a plain string"]})
    stand_in_tool(monkeypatch, f"printf '%s\\n' '{odd}' '{json.dumps({'type': 'assistant', 'message': {'content': 'a string'}})}'")
    blank = survey(tmp_path / "blank.docx")
    out = tmp_path / "out"
    out.mkdir()
    line = runner.review("claude-fable-5-2", blank, "a prompt", NAMES, out, repeat=False)
    assert "NOT USABLE, attempt 1" in line
    record = json.loads((out / "run_claude-fable-5-2_attempt1.json").read_text(encoding="utf-8"))
    assert any("could not be read" in problem for problem in record["problems"])


def test_the_tool_gets_no_key_or_token_of_the_session_and_a_providers_own_setting_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stand_in_tool(monkeypatch, "env")
    monkeypatch.setenv("SOME_SERVICE_API_KEY", "secret-value-1")
    monkeypatch.setenv("KB_AUTH_TOKEN", "secret-value-2")
    monkeypatch.setenv("OPENAI_API_KEY", "the-tools-own-key")
    monkeypatch.setenv("NO_PROXY", "localhost")
    monkeypatch.setenv("CODEX_HOME_WORK", "a folder name of the session's, which no tool reads")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "this session")
    facts = runner.ask("claude-fable-5-2", "a prompt", tmp_path, 1)
    printed = runner.raw_path(tmp_path, "claude-fable-5-2", 1, ".stdout").read_text(encoding="utf-8")
    assert "secret-value" not in printed and "this session" not in printed
    assert "OPENAI_API_KEY=the-tools-own-key" in printed  # what the tool would use is left as it is, and named
    assert facts["route_variables_set"] == ["OPENAI_API_KEY"]
    assert not any("elsewhere" in problem for problem in facts["problems"])
    assert "the-tools-own-key" not in json.dumps(facts)


@pytest.mark.parametrize("name", ["ANTHROPIC_BASE_URL", "OPENAI_API_BASE", "HTTPS_PROXY", "https_proxy", "AZURE_OPENAI_ENDPOINT",
                                  "CODE_ASSIST_ENDPOINT", "GOOGLE_GENAI_USE_VERTEXAI", "ANTHROPIC_BEDROCK_SWITCH", "OLLAMA_HOST",
                                  "SOME_SERVICE_URL", "CODEX_HOME", "GEMINI_CLI_HOME"])
def test_nothing_is_sent_when_a_variable_can_send_the_request_elsewhere(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    stand_in_tool(monkeypatch, "echo the tool ran")
    monkeypatch.setenv(name, "https://gateway.invalid")
    with pytest.raises(SystemExit, match="nothing was sent") as refused:
        runner.ask("claude-fable-5-2", "a prompt", tmp_path, 1)
    assert name in str(refused.value) and "can send the request elsewhere" in str(refused.value)
    assert "gateway.invalid" not in str(refused.value)
    assert list(tmp_path.iterdir()) == []  # no start, no output: the attempt is not used up


def test_without_route_variables_none_is_named_and_none_is_a_problem(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stand_in_tool(monkeypatch, "true")
    facts = runner.ask("claude-fable-5-2", "a prompt", tmp_path, 1)
    assert facts["route_variables_set"] == []
    assert not any("elsewhere" in problem for problem in facts["problems"])


def test_a_copy_whose_placing_fails_part_way_leaves_nothing_in_place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blank = survey(tmp_path / "blank.docx")
    out = tmp_path / "out"
    saved_usable_run(out, "model-a", ["yes", "no", "cannot tell", "yes"])

    def fails(rows: dict[str, dict[str, str]]) -> bytes:
        raise OSError("the disk is full")

    monkeypatch.setattr(runner, "reasons_table", fails)
    with pytest.raises(OSError, match="disk is full"):
        runner.review("model-a", blank, "a prompt", NAMES, out, repeat=False)
    assert sorted(path.name for path in out.iterdir()) == ["reply_model-a_attempt1.txt", "run_model-a_attempt1.json"]
    monkeypatch.undo()
    assert "4 judged" in runner.review("model-a", blank, "a prompt", NAMES, out, repeat=False)
