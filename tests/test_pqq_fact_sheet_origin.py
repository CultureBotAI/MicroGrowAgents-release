"""The record of who wrote the AM1 fact sheet and whether the PQQ evidence run read it (#2044).

Until 2026-12-08 Figure 4 drew the sheet as a resource; the owner had that box removed (#2044).
The record ties three tracked things together: the sheet's bytes as the drawing of 2026-12-03
pinned them, the run record of 2026-02-25, and the copy of the sheet in the frozen evidence bundle.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import record_pqq_fact_sheet_origin_20261208 as recorder
from scripts.figures import pqq_evidence_provenance as port

REPO_ROOT = Path(__file__).resolve().parents[1]
SHEET_NAME = Path(recorder.SHEET).name


def _record() -> dict[str, Any]:
    return json.loads(recorder.OUTPUT.read_text(encoding="utf-8"))


def _entry(time: str, kind: str, content: Any, **extra: Any) -> str:
    return json.dumps({"timestamp": time, "type": kind, "message": {"content": content}, **extra})


def test_the_sheet_was_written_once_and_is_the_file_the_drawing_of_2026_12_03_pinned() -> None:
    """#2048: the sheet's name is written out so that a PR editing only the sheet runs this module."""
    assert Path(recorder.SHEET).name == "FACTS__Methylorubrum_AM1_vs_MP_medium.md"
    record = _record()
    sheet = hashlib.sha256((REPO_ROOT / recorder.SHEET).read_bytes()).hexdigest()
    drawn = json.loads((REPO_ROOT / "provenance/reproduction/pqq_evidence_provenance_2026-12-03.json").read_text(encoding="utf-8"))
    assert record["sheet"]["sha256"] == sheet == drawn["inputs_sha256"]["facts"]
    assert record["written_by"]["tool"] == "Write"
    assert record["written_by"]["content_sha256"] == sheet


def test_the_statements_are_in_the_sheet_and_one_has_a_source_line() -> None:
    """The drawing of 2026-12-03 cited them; the chart has not drawn the sheet since #2044."""
    sheet = (REPO_ROOT / recorder.SHEET).read_text(encoding="utf-8")
    assert all(statement in sheet for statement in recorder.CITED)
    assert "facts" not in port.INPUTS
    sourced = {row["statement"]: row["has_a_source_line_in_the_sheet"] for row in _record()["statements_figure_4_cites"]}
    assert sourced == dict(zip(recorder.CITED, (False, True)))


def test_the_run_is_the_recorded_one_and_it_opened_neither_resource() -> None:
    run = _record()["run_of_2026-02-25"]
    recorded = json.loads((REPO_ROOT / port.INPUTS["agent_run"][0]).read_text(encoding="utf-8"))
    assert run["transcript"]["sha256"] == recorded["transcript"]["sha256"]
    assert run["transcript"]["entries"] == recorded["transcript"]["entries"]
    assert run["tool_calls"]["WebSearch"] == sum(search["kind"] == "literature search" for search in recorded["searches"])
    assert run["files_read"] == [port.RECORD.replace("provenance/reproduction/pqq_evidence_record/",
                                                     "data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/") + "evidence_sources_pqq.tsv"]
    assert not any(run[key] for key in ("names_the_sheet", "names_the_notes_folder", "names_the_genome_annotation",
                                        "prompt_holds_a_cited_statement"))


def test_no_other_transcript_opened_the_sheet() -> None:
    others = _record()["other_transcripts"]
    assert others["calls_naming_the_sheet"] == 0
    assert others["files_holding_a_line_of_the_sheet"] == 0
    assert set(others["results_naming_the_sheet_by_command"]) == {"find", "git status"}
    assert others["files_naming_the_sheet"] >= others["files_naming_the_sheet_in_a_call_or_result"] > 0
    assert _record()["sheet"]["lines_of_40_characters_or_more"] == len(recorder.long_lines(
        (REPO_ROOT / recorder.SHEET).read_text(encoding="utf-8")))


def test_the_frozen_copy_is_the_sheet_less_the_recorded_lines() -> None:
    sheet_text = (REPO_ROOT / recorder.SHEET).read_text(encoding="utf-8")
    copy = recorder.frozen_copy(sheet_text)
    assert copy == _record()["frozen_copy"]
    assert copy["equals_the_sheet_less_those_lines"] is True
    assert copy["lines_removed"] == [16, 17]


def test_a_transcript_is_scanned_for_calls_listings_and_the_sheet_text(tmp_path: Path) -> None:
    sheet_text = (REPO_ROOT / recorder.SHEET).read_text(encoding="utf-8")
    transcript = tmp_path / "session.jsonl"
    transcript.write_text("\n".join([
        _entry("2026-02-18T07:49:05.000Z", "user", "a correction"),
        _entry("2026-02-18T07:49:30.000Z", "user", "an injected reminder", isMeta=True),
        _entry("2026-02-18T07:49:48.000Z", "assistant", [
            {"type": "tool_use", "id": "a", "name": "Write", "input": {"file_path": f"notes/{SHEET_NAME}", "content": "text"}}]),
        _entry("2026-02-19T20:10:00.000Z", "assistant", [
            {"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "git add x && git status"}},
            {"type": "tool_use", "id": "c", "name": "Read", "input": {"file_path": "notes/other.md"}}]),
        _entry("2026-02-19T20:10:01.000Z", "user", [
            {"type": "tool_result", "tool_use_id": "b", "content": f"?? notes/{SHEET_NAME}"},
            {"type": "tool_result", "tool_use_id": "c", "content": [{"type": "text", "text": sheet_text}]}]),
        "not json",
    ]), encoding="utf-8")
    found = recorder.scan(transcript, sheet_text)
    assert found["calls"] == [{"time": "2026-02-18T07:49:48.000Z", "tool": "Write",
                               "content_sha256": hashlib.sha256(b"text").hexdigest(),
                               "seconds_after_the_last_user_message": 43}]
    assert found["results"] == {"git status": 1}
    assert found["names_the_sheet"] is True
    assert found["lines_of_the_sheet_held"] == len(recorder.long_lines(sheet_text))
    assert (found["first"], found["last"]) == ("2026-02-18T07:49:05.000Z", "2026-02-19T20:10:01.000Z")


def test_another_transcript_is_refused_as_the_run(tmp_path: Path) -> None:
    other = tmp_path / "other.jsonl"
    other.write_text(_entry("2026-02-25T19:21:13.000Z", "user", "a prompt") + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="is not the transcript"):
        recorder.run_facts(other)


def test_a_line_of_the_sheet_is_found_without_its_name_or_its_first_line(tmp_path: Path) -> None:
    """What a recursive search that prints no file names would leave in a transcript."""
    sheet_text = (REPO_ROOT / recorder.SHEET).read_text(encoding="utf-8")
    line = next(line for line in recorder.long_lines(sheet_text) if recorder.CITED[0] in line)
    transcript = tmp_path / "session.jsonl"
    transcript.write_text("\n".join([
        _entry("2026-02-20T10:00:00.000Z", "assistant", [
            {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "grep -rh pqq notes"}}]),
        _entry("2026-02-20T10:00:01.000Z", "user", [{"type": "tool_result", "tool_use_id": "a", "content": line}]),
    ]), encoding="utf-8")
    found = recorder.scan(transcript, sheet_text)
    assert (found["names_the_sheet"], found["lines_of_the_sheet_held"]) == (False, 1)
    assert found["calls"] == [] and found["results"] == {}


@pytest.mark.parametrize(("tool", "command", "kind"), [
    ("Read", "", "Read"),
    ("Bash", "git add x && git status", "git status"),
    ("Bash", "cd x && ls notes", "ls"),
    ("Bash", "find notes -name '*.md' | head", "find"),
    ("Bash", "echo false categories findings", "other shell command"),
])
def test_a_listing_is_labelled_by_whole_words_of_its_command(tool: str, command: str, kind: str) -> None:
    assert recorder.kind_of(tool, {"command": command} if command else {}) == kind
