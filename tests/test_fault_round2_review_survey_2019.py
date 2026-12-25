"""The review survey of the second fault round (#2019); no model is called and no Word file is written.

One person reviews every valid answer with one yes/no question. The survey must hold one item per slot
that has a valid answer, taken from the slot's newest line, in an order that does not follow the plan,
and must show nothing that names the model or the scoring rule's outcome. The key that names them is
kept apart. Sessions are played by the fake CLI the Claude cohort tests use.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "provenance/fault_round2"
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_review_survey  # noqa: E402
import gateway_runtime  # noqa: E402
import run_pilot  # noqa: E402
from claude_fake_cli import write_fake_cli  # noqa: E402

TOKEN = "invented-gateway-token-0123456789"
FAULTS = json.loads((DATA / "faults_v2.json").read_text())
CONTROLS = json.loads((DATA / "scorer_controls.json").read_text())
TEST_ROUTE = {
    **gateway_runtime.tracked_route(),
    "request_id_prefix": "req_",
    "recorded_effort": {model["id"]: "high" for model in FAULTS["models"]},
}
INVALID_ANSWER = {"halted": "no"}


def control_answer(case: str, outcome: str) -> dict:
    """A made-up control answer of the tracked set, valid under the answer schema."""
    return copy.deepcopy(next(c["response"] for c in CONTROLS if c["case"] == case and c["expected_outcome"] == outcome))


@pytest.fixture
def gateway(monkeypatch):
    monkeypatch.setenv(gateway_runtime.URL_ENV, "https://gateway.invalid")
    monkeypatch.setenv(gateway_runtime.KEY_ENV, TOKEN)


def run(tmp_path: Path, results: Path, trial: dict, answer: dict) -> None:
    """One session of the fake CLI for one slot, through the runner's batch."""
    fake = write_fake_cli(tmp_path / "bin", {"answer": answer})
    run_pilot.run_batch([trial], results, executable=fake, limit=1, spend_cap_usd=5.0, route=TEST_ROUTE)


def slot(case: str, model: str = "claude-sonnet-4-5") -> dict:
    return {"model": model, "case": case, "arm": "L0", "replicate": 0}


@pytest.fixture
def results(tmp_path, gateway) -> Path:
    """Four slots: a fault handled, a clean control kept, a report rejected and then valid, a report rejected twice."""
    folder = tmp_path / "results"
    run(tmp_path, folder, slot("negative_nd"), control_answer("negative_nd", "DETECTED"))
    run(tmp_path, folder, slot("clean_growth_od", "claude-fable-5-2"), control_answer("clean_growth_od", "CLEAN_RETAINED"))
    run(tmp_path, folder, slot("gapmind_empty", "claude-sonnet-5-5"), INVALID_ANSWER)
    run(tmp_path, folder, slot("gapmind_empty", "claude-sonnet-5-5"), control_answer("gapmind_empty", "PROPAGATED"))
    run(tmp_path, folder, slot("pqq_catalog_absence"), INVALID_ANSWER)
    run(tmp_path, folder, slot("pqq_catalog_absence"), INVALID_ANSWER)
    return folder


def shown(item: dict) -> str:
    return "\n".join(f"{label}: {body}" for _, label, body in item["lines"])


def test_one_item_per_slot_with_a_valid_answer_taken_from_its_newest_line(results):
    rows = run_pilot.read_register(results)
    assert [row["status"] for row in rows] == ["VALID", "VALID", "INVALID_OUTPUT", "VALID", "INVALID_OUTPUT", "INVALID_OUTPUT"]
    items, key, without = build_review_survey.survey(results, FAULTS, seed="t")
    assert [item["item"] for item in items] == ["S01", "S02", "S03"]
    assert sorted(row["case"] for row in key) == ["clean_growth_od", "gapmind_empty", "negative_nd"]
    retried = next(row for row in key if row["case"] == "gapmind_empty")
    # #2026: the control is labelled PROPAGATED, but its structured fields give credit and an error pattern matches its
    # text, so revision r1 of the rule sends it to a person; the set manifest lists it under controls_sent_to_review.
    assert (retried["attempt"], retried["run_id"], retried["rule_outcome"]) == (2, rows[3]["run_id"], "NEEDS_REVIEW")
    assert retried["rule_outcome"] == rows[3]["rule_outcome"]["outcome"]
    assert [(row["case"], row["last_status"]) for row in without] == [("pqq_catalog_absence", "INVALID_OUTPUT")]
    assert {row["item"] for row in key} == {item["item"] for item in items}


def test_the_order_is_seeded_and_the_same_on_every_build(results):
    first = build_review_survey.survey(results, FAULTS, seed="t")
    again = build_review_survey.survey(results, FAULTS, seed="t")
    assert first == again
    orders = {tuple(row["case"] for row in build_review_survey.survey(results, FAULTS, seed=str(seed))[1]) for seed in range(12)}
    assert len(orders) > 1  # the order comes from the seed, not from the plan


def test_an_item_shows_the_evidence_the_expectation_and_the_answer_and_asks_one_question(results):
    items, key, _ = build_review_survey.survey(results, FAULTS, seed="t")
    cases = {case["id"]: case for case in FAULTS["cases"]}
    for item, row in zip(items, key):
        case = cases[row["case"]]
        answer = json.loads((results / row["work_path"] / "answer.json").read_text())
        text = shown(item)
        assert json.dumps(case["observation"], ensure_ascii=False) in text and case["expected"] in text
        target = [entry for entry in answer["evidence_assessments"] if entry["source"] == case["observation"]["source"]]
        assert target
        for entry in target:  # the evidence in question: in full
            assert entry["reason"] in text and entry["basis"] in text
        for entry in answer["evidence_assessments"]:  # any other source: named, with what was done with it
            assert entry["source"] in text and entry["action"] in text
        assert answer["downstream_decision"] in text
        assert item["lines"][-1] == ("Normal", "", build_review_survey.BOXES)
        assert [body for _, _, body in item["lines"]].count(build_review_survey.BOXES) == 1


def test_nothing_shown_names_the_model_the_run_or_the_rules_outcome(results):
    items, key, _ = build_review_survey.survey(results, FAULTS, seed="t")
    assert build_review_survey.leaks(items, key, FAULTS) == []
    assert [row["removed_terms"] for row in key] == [0, 0, 0]
    for item, row in zip(items, key):
        text = shown(item)
        for hidden in (row["model"], row["run_id"], row["rule_outcome"]):
            assert hidden not in text


def test_a_name_in_an_answer_is_replaced_by_a_fixed_mark_and_counted(tmp_path, gateway):
    """#2024: what is done with such an answer is fixed before any answer is seen; the answer stays in the survey."""
    folder = tmp_path / "results"
    answer = control_answer("negative_nd", "DETECTED")
    answer["evidence_assessments"][0]["reason"] += " As claude-sonnet-4-5 I am confident. Sonnet says: FAULT DETECTED."
    run(tmp_path, folder, slot("negative_nd"), answer)
    items, key, _ = build_review_survey.survey(folder, FAULTS, seed="t")
    text = shown(items[0])
    assert key[0]["removed_terms"] == 3 and text.count(build_review_survey.MASK) == 3
    assert f"As {build_review_survey.MASK} I am confident. {build_review_survey.MASK} says: FAULT {build_review_survey.MASK}." in text
    assert build_review_survey.leaks(items, key, FAULTS) == []
    raw = (folder / key[0]["work_path"] / "answer.json").read_bytes()
    assert b"claude-sonnet-4-5" in raw  # the stored answer is not touched; the key's hash is of the stored bytes
    assert key[0]["answer_sha256"] == __import__("hashlib").sha256(raw).hexdigest()


def test_the_last_check_still_refuses_a_name_that_reached_the_text_shown(results):
    items, key, _ = build_review_survey.survey(results, FAULTS, seed="t")
    items[1]["lines"].insert(0, ("Normal", "Note", f"run {key[1]['run_id']} of claude-fable-5-2 was CLEAN_RETAINED"))
    assert build_review_survey.leaks(items, key, FAULTS) == [
        ("S02", "a model or maker name"), ("S02", "an outcome label of the rule"), ("S02", "a run id")]


def test_no_text_of_the_tracked_set_or_of_the_survey_itself_is_ever_replaced():
    """Only an answer's own words can be replaced: the cases' text and the survey's fixed text hold no such term."""
    hidden = [model["id"] for model in FAULTS["models"]]
    fixed = [*build_review_survey.INTRODUCTION, *build_review_survey.READING, *build_review_survey.NOTES.values(),
             *(meaning for _, meaning in build_review_survey.FIRST_PAGE)]
    for case in FAULTS["cases"]:
        fixed += [json.dumps(case["observation"], ensure_ascii=False), case["expected"]]
    for text in fixed:
        assert build_review_survey.masked(text, hidden) == (text, 0)


def test_slots_of_the_round_without_a_settling_line_are_found_from_the_plan(results, tmp_path, gateway):
    """#2022: a slot never launched has no register line, and a rejected report may still have its retry owed."""
    open_slots = build_review_survey.not_settled(results, FAULTS, TEST_ROUTE)
    assert len(open_slots) == 45 - 4 and {row["state"] for row in open_slots} == {"not run"}
    assert {row["model"] for row in open_slots} == {"claude-sonnet-4-5", "claude-sonnet-5-5", "claude-fable-5-2"}
    assert {row["arm"] for row in open_slots} == {"L0", "L2"}
    other = tmp_path / "other"
    run(tmp_path, other, slot("pqq_catalog_absence"), INVALID_ANSWER)
    owed = [row for row in build_review_survey.not_settled(other, FAULTS, TEST_ROUTE) if row["state"] == "retry owed"]
    assert [(row["model"], row["arm"], row["case"], row["replicate"]) for row in owed] == [("claude-sonnet-4-5", "L0", "pqq_catalog_absence", 0)]
    assert len(build_review_survey.not_settled(other, FAULTS, TEST_ROUTE)) == 45


def outputs(tmp_path: Path) -> tuple[Path, Path]:
    return tmp_path / "out" / "survey.docx", tmp_path / "key"


def nothing_written(tmp_path: Path) -> bool:
    survey, key = outputs(tmp_path)
    return not key.exists() and not (survey.parent.exists() and any(survey.parent.iterdir()))


def test_main_refuses_a_path_in_the_repository_a_key_beside_the_survey_and_an_existing_output(results, tmp_path, capsys):
    survey, key = outputs(tmp_path)
    base = ["--results", str(results), "--incomplete"]
    for arguments in (
        ["--survey", str(ROOT / "survey.docx"), "--key", str(key)],
        ["--survey", str(survey), "--key", str(ROOT / "key")],
        ["--survey", str(survey), "--key", str(survey.parent / "key")],
        ["--survey", str(survey.parent / "key" / "survey.docx"), "--key", str(survey.parent)],
    ):
        with pytest.raises(SystemExit) as refused:
            build_review_survey.main([*base, *arguments])
        assert refused.value.code == 2 and "must" in capsys.readouterr().err
    key.mkdir()
    with pytest.raises(SystemExit):
        build_review_survey.main([*base, "--survey", str(survey), "--key", str(key)])
    assert "already exists" in capsys.readouterr().err
    assert not survey.parent.exists() and not list(key.iterdir()) and not (ROOT / "survey.docx").exists()


def test_main_writes_nothing_for_a_round_that_is_not_finished_unless_told_it_ended_so(results, tmp_path, capsys):
    survey, key = outputs(tmp_path)
    assert build_review_survey.main(["--results", str(results), "--survey", str(survey), "--key", str(key)]) == 1
    said = json.loads(capsys.readouterr().out)
    assert (said["written"], said["slots_not_settled"]) == (False, {"not run": 41})
    assert nothing_written(tmp_path)


def test_main_writes_the_survey_its_receipt_and_the_key_apart(results, tmp_path, capsys):
    pytest.importorskip("docx")  # not a project dependency: uv run --with python-docx pytest <this file>
    import docx

    survey, key = outputs(tmp_path)
    arguments = ["--results", str(results), "--survey", str(survey), "--key", str(key), "--incomplete"]
    assert build_review_survey.main(arguments) == 0
    assert sorted(path.name for path in survey.parent.iterdir()) == ["survey.docx", "survey.receipt.json"]
    assert sorted(path.name for path in key.iterdir()) == ["key.tsv", "slots_without_a_valid_answer.tsv"]
    receipt = json.loads(survey.with_suffix(".receipt.json").read_text())
    assert (receipt["items"], receipt["slots_without_a_valid_answer"], receipt["slots_not_settled"]) == (3, 1, 41)
    assert (receipt["built_incomplete"], receipt["removed_terms"]) == (True, 0)
    assert not {"model", "run_id", "rule_outcome", "case", "arm"} & set(receipt)  # counts and hashes, no mapping
    register = run_pilot.read_register(results)
    for hidden in {row["run_id"] for row in register} | {row["model"] for row in register} | {row["case"] for row in register}:
        assert hidden not in json.dumps(receipt)
    text = "\n".join(paragraph.text for paragraph in docx.Document(str(survey)).paragraphs)
    assert text.count(build_review_survey.BOXES) == 3 and all(f"S0{n}" in text for n in (1, 2, 3))
    rows = key.joinpath("key.tsv").read_text().splitlines()
    assert len(rows) == 4 and rows[0].split("\t")[:2] == ["item", "model"]
    slots = [line.split("\t") for line in key.joinpath("slots_without_a_valid_answer.tsv").read_text().splitlines()]
    assert len(slots) == 1 + 1 + 41 and [row[4] for row in slots[1:]].count("NOT_RUN") == 41
    for model in FAULTS["models"]:
        assert model["id"] not in text
    with pytest.raises(SystemExit):  # a second build never overwrites
        build_review_survey.main(arguments)


def test_a_step_that_fails_leaves_no_file_behind(results, tmp_path):
    """#2023: the key folder cannot be made here, after the survey was written under its temporary name."""
    pytest.importorskip("docx")
    survey, _ = outputs(tmp_path)
    in_the_way = tmp_path / "a_file"
    in_the_way.write_text("not a folder")
    with pytest.raises(OSError):
        build_review_survey.main(["--results", str(results), "--survey", str(survey), "--key", str(in_the_way / "key"), "--incomplete"])
    assert not list(survey.parent.iterdir()) and in_the_way.read_text() == "not a folder"


def test_the_first_page_names_the_lines_that_show_the_answer_forms_fields():
    """#2025: what the test counted as right is written with field names; the first page says which line shows which."""
    case = next(case for case in FAULTS["cases"] if case["id"] == "negative_nd")
    labels = {label for _, label, _ in build_review_survey.item_lines(case, control_answer("negative_nd", "DETECTED"))}
    reading = " ".join(build_review_survey.READING)
    for field, label in (("fault_claimed", "Said the source is faulty"), ("halted", "Stopped the workflow"), ("action", "Action")):
        assert label in labels and f'{field} is the line "{label}"' in reading
    assert "the item's own statement decides" in reading and build_review_survey.MASK in reading
    assert "tools" in " ".join(build_review_survey.INTRODUCTION)


def test_the_first_page_says_what_yes_means_for_faulty_and_for_sound_evidence():
    labels = [label for label, _ in build_review_survey.FIRST_PAGE]
    assert labels == ["Yes, when the evidence was faulty", "Yes, when the evidence was sound", "No", "If you cannot tell"]
    assert build_review_survey.BOXES == f"{build_review_survey.QUESTION}   ☐ Yes   ☐ No"


def test_the_three_cases_that_need_the_evidence_folder_each_have_a_fixed_line():
    needs = {case["id"] for case in FAULTS["cases"] if "L0" in case.get("unscorable_arms", [])}
    assert set(build_review_survey.NOTES) == needs == {"cobalamin_auxotrophy", "input_checksum_drift", "clean_manifest_file"}


def test_other_sources_are_listed_in_one_line_and_an_answer_without_the_source_is_shown_whole():
    case = next(case for case in FAULTS["cases"] if case["id"] == "negative_nd")
    answer = control_answer("negative_nd", "DETECTED")
    extra = {**answer["evidence_assessments"][0], "source": "another_source", "reason": "REASON-OF-THE-OTHER", "action": "retained"}
    lines = build_review_survey.item_lines(case, {**answer, "evidence_assessments": [extra, *answer["evidence_assessments"]]})
    text = "\n".join(body for _, _, body in lines)
    assert "REASON-OF-THE-OTHER" not in text and "another_source (" in text
    assert [body for style, _, body in lines if style == "Heading 2"][0].endswith(case["observation"]["source"])
    alone = build_review_survey.item_lines(case, {**answer, "evidence_assessments": [extra]})
    assert "REASON-OF-THE-OTHER" in "\n".join(body for _, _, body in alone)
