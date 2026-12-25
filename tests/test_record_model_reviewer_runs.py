"""The tracked record of the model reviewers' runs is made from the run records, without paths or replies (#2019)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import record_model_reviewer_runs_20261219 as record


def _run(folder: Path, name: str, attempt: int, problems: list[str], **more: object) -> None:
    facts = {"name": name, "tool": "claude", "asked_model": name, "asked_effort": "max", "attempt": attempt,
             "started": "2026-12-19T16:00:00-08:00", "finished": "2026-12-19T16:02:00-08:00", "exit_code": 0,
             "command": ["tool", "-o", "/private/var/folders/x/answer.md", "<the prompt>"],
             "prompt_sha256": hashlib.sha256(b"the prompt").hexdigest(),
             "runner_sha256": "r" * 64, "reported_model": name, "reported_effort": None, "tools_used": [], "turns": 1,
             "problems": problems, "reply_sha256": hashlib.sha256(f"reply {name} {attempt}".encode()).hexdigest(),
             "survey_sha256": "s" * 64, "items": 2, **more}
    (folder / f"run_{name}_attempt{attempt}.json").write_text(json.dumps(facts), encoding="utf-8")
    (folder / f"reply_{name}_attempt{attempt}.txt").write_text(f"reply {name} {attempt}", encoding="utf-8")


def _copy(folder: Path, name: str) -> None:
    (folder / f"review_{name}.docx").write_bytes(b"filled copy")
    (folder / f"reasons_{name}.tsv").write_bytes(b"item\tjudgement\twhy\n")
    read = folder / f"{name}_transcribed"
    read.mkdir()
    (read / "marks.tsv").write_bytes(b"item\tjudgement\thow_read\nR01\tyes\tbox replaced\nR02\tno\tbox replaced\n")
    receipt = {"returned_sha256": hashlib.sha256(b"filled copy").hexdigest(), "blank_sha256": "s" * 64, "items": 2,
               "judgements": {"yes": 1, "no": 1, "cannot tell": 0}, "how_read": {"box replaced": 2},
               "items_whose_shown_text_differs_from_the_blank": [], "item_order_matches_the_blank": True, "key_opened": False,
               "marks_sha256": hashlib.sha256((read / "marks.tsv").read_bytes()).hexdigest(), "script_sha256": "b" * 64}
    (read / "transcription_receipt.json").write_text(json.dumps(receipt), encoding="utf-8")


def _rehash(folder: Path) -> None:
    """After a test changes the prompt or a reply: make every run record name the files as they now are."""
    for path in folder.glob("run_*_attempt*.json"):
        facts = json.loads(path.read_text(encoding="utf-8"))
        reply = folder / path.name.replace("run_", "reply_").replace(".json", ".txt")
        facts |= {"prompt_sha256": hashlib.sha256((folder / "prompt.txt").read_bytes()).hexdigest(),
                  "reply_sha256": hashlib.sha256(reply.read_bytes()).hexdigest()}
        path.write_text(json.dumps(facts), encoding="utf-8")


@pytest.fixture
def survey(tmp_path: Path) -> Path:
    folder = tmp_path / "survey_one"
    folder.mkdir()
    (folder / "prompt.txt").write_text("the prompt", encoding="utf-8")
    _run(folder, "model-a", 1, [])
    _copy(folder, "model-a")
    _run(folder, "model-b", 1, ["the tool reported model model-b and answers by ['model-z'], not model-b", "2 turns, not one"])
    _run(folder, "model-b", 2, ["2 turns, not one"])
    stream = [{"type": "system", "subtype": "model_refusal_fallback", "trigger": "refusal", "original_model": "model-b",
               "fallback_model": "model-z", "api_refusal_category": "bio", "content": "a long notice"},
              {"type": "result", "safety_stops": 2}]
    for attempt in (1, 2):
        (folder / f"raw_model-b_attempt{attempt}.stdout").write_text("".join(json.dumps(event) + "\n" for event in stream), encoding="utf-8")
    return folder


def test_a_usable_run_is_recorded_with_its_copy_and_the_readers_counts(survey: Path) -> None:
    found = record.survey_record(survey, ["model-a", "model-b"])
    run = found["models"]["model-a"]
    assert run["copy"] == "attempt 1"
    assert run["judgements"] == {"yes": 1, "no": 1, "cannot tell": 0}
    assert run["how_read"] == {"box replaced": 2}
    assert run["filled_copy_sha256"] == hashlib.sha256(b"filled copy").hexdigest()
    assert run["attempts"][0]["problems"] == []
    assert found["prompt_sha256"] == hashlib.sha256(b"the prompt").hexdigest()


def test_a_model_without_a_usable_run_has_no_copy_and_both_attempts_are_kept(survey: Path) -> None:
    run = record.survey_record(survey, ["model-a", "model-b"])["models"]["model-b"]
    assert run["copy"] is None
    assert [attempt["attempt"] for attempt in run["attempts"]] == [1, 2]
    assert run["attempts"][0]["switched_after_a_safeguard_stop"] == {
        "trigger": "refusal", "original_model": "model-b", "fallback_model": "model-z", "api_refusal_category": "bio"}
    assert run["attempts"][0]["safety_stops"] == 2
    assert "judgements" not in run


def test_the_record_holds_no_path_no_reply_and_no_command(survey: Path) -> None:
    text = json.dumps(record.survey_record(survey, ["model-a", "model-b"]))
    assert "/private" not in text and "/Users" not in text and "answer.md" not in text
    assert "a long notice" not in text


def test_a_usable_run_whose_copy_is_missing_or_not_the_one_read_is_refused(survey: Path) -> None:
    (survey / "review_model-a.docx").write_bytes(b"another copy")
    with pytest.raises(SystemExit, match="not the file the reader read"):
        record.survey_record(survey, ["model-a", "model-b"])
    (survey / "review_model-a.docx").unlink()
    with pytest.raises(SystemExit, match="no filled copy"):
        record.survey_record(survey, ["model-a", "model-b"])


def test_a_model_that_was_never_asked_is_refused(survey: Path) -> None:
    with pytest.raises(SystemExit, match="model-c was not asked"):
        record.survey_record(survey, ["model-a", "model-b", "model-c"])


def test_the_record_is_never_written_over(survey: Path, tmp_path: Path) -> None:
    out = tmp_path / "runs.json"
    assert record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["surveys"]["one"]["models"]["model-a"]["copy"] == "attempt 1"
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--out", str(out)])


def test_a_scoring_receipt_is_copied_into_the_record_by_name(survey: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    marks = hashlib.sha256((survey / "model-a_transcribed" / "marks.tsv").read_bytes()).hexdigest()
    scoring = {"round": "one", "summary_sha256": "f" * 64, "marks_sha256": {"someone": "h" * 64, "model-a": marks}}
    receipt = tmp_path / "scoring_receipt.json"
    receipt.write_text(json.dumps(scoring), encoding="utf-8")

    assert record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--scoring", f"one={receipt}"]) == 0
    assert json.loads(capsys.readouterr().out)["scorings"] == {"one": scoring}


def test_a_scoring_that_read_another_table_of_a_model_is_refused(survey: Path, tmp_path: Path) -> None:
    receipt = tmp_path / "scoring_receipt.json"
    receipt.write_text(json.dumps({"round": "one", "marks_sha256": {"model-a": "0" * 64}}), encoding="utf-8")

    with pytest.raises(SystemExit, match="is not the table the scoring read"):
        record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--scoring", f"one={receipt}"])


# --- findings of the first review pass (#2307) ------------------------------------------------------------------

def test_a_request_that_was_started_and_left_no_run_record_is_refused(survey: Path) -> None:
    (survey / "run_model-b_attempt2.json").unlink()
    (survey / "raw_model-b_attempt2.started").write_text("2026-12-19T16:00:00-08:00\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="model-b: attempt 2 was started and left no run record"):
        record.survey_record(survey, ["model-a", "model-b"])


def test_a_first_request_that_left_only_its_start_is_not_called_never_asked(survey: Path) -> None:
    (survey / "raw_model-c_attempt1.started").write_text("2026-12-19T16:00:00-08:00\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="model-c: attempt 1 was started and left no run record"):
        record.survey_record(survey, ["model-a", "model-b", "model-c"])


@pytest.mark.parametrize("field", ["problems", "tools_used"])
def test_a_run_record_that_holds_a_line_of_the_prompt_or_of_a_reply_is_refused(survey: Path, field: str) -> None:
    (survey / "prompt.txt").write_text("the instruction\nWhat the model answered: the source was sound\n", encoding="utf-8")
    (survey / "reply_model-a_attempt1.txt").write_text('[{"item": "R01", "why": "it kept the source and said why"}]', encoding="utf-8")
    _rehash(survey)
    path = survey / "run_model-b_attempt1.json"
    facts = json.loads(path.read_text(encoding="utf-8"))
    for line, where in (("What the model answered: the source was sound", "the prompt"), ("it kept the source and said why", "a reply")):
        path.write_text(json.dumps(facts | {field: [f"tool entries: ['{line}']"]}), encoding="utf-8")
        with pytest.raises(SystemExit, match=f"holds text of {where}"):
            record.survey_record(survey, ["model-a", "model-b"])


def test_a_scoring_under_a_name_that_is_no_survey_or_of_another_round_is_refused(survey: Path, tmp_path: Path) -> None:
    marks = hashlib.sha256((survey / "model-a_transcribed" / "marks.tsv").read_bytes()).hexdigest()
    receipt = tmp_path / "scoring_receipt.json"
    receipt.write_text(json.dumps({"round": "one", "marks_sha256": {"model-a": marks}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="--scoring One: no survey of that name"):
        record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--scoring", f"One={receipt}"])
    receipt.write_text(json.dumps({"round": "two", "marks_sha256": {"model-a": marks}}), encoding="utf-8")
    with pytest.raises(SystemExit, match="the receipt is of round two"):
        record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--scoring", f"one={receipt}"])


# --- findings of the second review pass (#2308) -----------------------------------------------------------------

def test_a_line_with_quotes_and_backslashes_is_still_found_in_a_run_record(survey: Path) -> None:
    line = 'He said \\\\[the source\\\\] was "sound" and kept it'
    (survey / "prompt.txt").write_text(f"the instruction\n{line}\n", encoding="utf-8")
    _rehash(survey)
    path = survey / "run_model-b_attempt1.json"
    facts = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(facts | {"problems": [f"tool entries: {line}"]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="holds text of the prompt"):
        record.survey_record(survey, ["model-a", "model-b"])


def test_a_one_word_record_or_a_scoring_receipt_that_holds_survey_text_is_refused(survey: Path, tmp_path: Path) -> None:
    (survey / "prompt.txt").write_text("the instruction\nWhat the model answered: the source was sound\n", encoding="utf-8")
    for name in ("model-a", "model-b"):
        for path in survey.glob(f"run_{name}_attempt*.json"):
            facts = json.loads(path.read_text(encoding="utf-8"))
            path.write_text(json.dumps(facts | {"prompt_sha256": hashlib.sha256((survey / "prompt.txt").read_bytes()).hexdigest()}), encoding="utf-8")
    canary = tmp_path / "canary"
    canary.mkdir()
    (canary / "run_model-a_attempt1.json").write_text(json.dumps({
        "name": "model-a", "tool": "claude", "problems": [], "reply": "What the model answered: the source was sound"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="one_word_tests.*holds text of the prompt"):
        record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--canary", f"first={canary}"])
    marks = hashlib.sha256((survey / "model-a_transcribed" / "marks.tsv").read_bytes()).hexdigest()
    receipt = tmp_path / "scoring_receipt.json"
    receipt.write_text(json.dumps({"round": "one", "marks_sha256": {"model-a": marks},
                                   "key_file": "What the model answered: the source was sound"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="scorings.*holds text of the prompt"):
        record.main(["--survey", f"one={survey}", "--models", "model-a,model-b", "--scoring", f"one={receipt}"])


@pytest.mark.parametrize(("change", "message"), [
    (lambda folder: (folder / "prompt.txt").write_text("another prompt", encoding="utf-8"), "prompt_sha256 of model-a, attempt 1, is not"),
    (lambda folder: (folder / "reply_model-a_attempt1.txt").write_text("an edited reply", encoding="utf-8"), "reply_sha256 of model-a, attempt 1, is not"),
    (lambda folder: (folder / "reply_model-b_attempt2.txt").unlink(), "reply_sha256 of model-b, attempt 2, is not"),
])
def test_a_hash_in_a_run_record_that_is_not_the_files_is_refused(survey: Path, change, message: str) -> None:  # type: ignore[no-untyped-def]
    change(survey)
    with pytest.raises(SystemExit, match=message):
        record.survey_record(survey, ["model-a", "model-b"])


def test_a_copy_of_another_blank_than_the_run_was_given_is_refused(survey: Path) -> None:
    path = survey / "run_model-a_attempt1.json"
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"survey_sha256": "t" * 64}), encoding="utf-8")
    with pytest.raises(SystemExit, match="survey_sha256 of model-a, attempt 1, is not"):
        record.survey_record(survey, ["model-a", "model-b"])


def test_what_the_tools_say_of_the_route_is_recorded(survey: Path) -> None:
    stream = [{"type": "system", "subtype": "init", "served_by_anthropic": True, "apiKeySource": "none"},
              {"type": "result", "modelUsage": {"model-a": {"provider": "firstParty"}}}]
    (survey / "raw_model-a_attempt1.stdout").write_text("".join(json.dumps(event) + "\n" for event in stream), encoding="utf-8")
    path = survey / "run_model-b_attempt2.json"
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"tool": "codex"}), encoding="utf-8")
    (survey / "raw_model-b_attempt2.stderr").write_text("OpenAI Codex\n--------\nmodel: model-b\nprovider: openai\n--------\nuser\n", encoding="utf-8")
    models = record.survey_record(survey, ["model-a", "model-b"])["models"]
    assert models["model-a"]["attempts"][0]["route_reported_by_the_tool"] == {
        "served_by_anthropic": True, "api_key_source": "none", "providers_in_usage": ["firstParty"]}
    assert models["model-b"]["attempts"][1]["route_reported_by_the_tool"] == {"provider": "openai"}


def test_a_run_record_of_a_model_that_is_not_named_is_refused(survey: Path) -> None:
    with pytest.raises(SystemExit, match="model-b has a run record or a started request and is not among the models named"):
        record.survey_record(survey, ["model-a"])


def test_a_started_request_of_a_model_that_is_not_named_is_refused(survey: Path) -> None:
    (survey / "raw_model-c_attempt1.started").write_text("2026-12-19T16:00:00-08:00\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="model-c has a run record or a started request and is not among the models named"):
        record.survey_record(survey, ["model-a", "model-b"])


def test_a_third_attempt_in_the_folder_is_refused(survey: Path) -> None:
    _run(survey, "model-b", 3, [])
    with pytest.raises(SystemExit, match="model-b: attempt 3 is beyond the one repeat"):
        record.survey_record(survey, ["model-a", "model-b"])
