"""The tracked records of the valid Claude fault trials: all there, all checkable, and nothing private in them."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

import pytest

from scripts.adhoc import claude_trial_record_20261204 as claude

ORIGINAL = claude.RECORDS
PATHS = sorted(ORIGINAL.glob("*/*.json"))


def load(path: Path) -> dict[str, Any]:
    """One record."""
    return dict(json.loads(path.read_text(encoding="utf-8")))


def test_there_is_one_record_for_each_valid_trial_and_no_other() -> None:
    expected = {claude.target(name, run).relative_to(claude.RECORDS) for name in claude.COHORTS for run in claude.valid_runs(name)}
    assert len(expected) == 34
    assert {path.relative_to(claude.RECORDS) for path in PATHS} == expected


def test_every_record_passes_its_check() -> None:
    assert {path.name: failed for path in PATHS if (failed := claude.failed_checks(path))} == {}


def test_no_record_holds_private_text() -> None:
    private = re.compile(r"/Users/|/home/|/private/|@[\w-]+\.(?:gov|com|org|edu)|sk-ant|session_id|request_id", re.IGNORECASE)
    assert [path.name for path in PATHS if private.search(path.read_text(encoding="utf-8"))] == []


def place(record: dict[str, Any], like: Path, root: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Write a record to another root, at the place a tracked one has."""
    monkeypatch.setattr(claude, "RECORDS", root)
    path = root / like.relative_to(ORIGINAL)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "change",
    [
        lambda record: record.update(response_text=record["response_text"] + " "),
        lambda record: record["response"].update(halted="changed"),
        lambda record: record["classification"]["registered"].update(outcome="changed"),
        lambda record: record["input"].update(task="changed"),
        lambda record: record["tool_observations"][0].update(result="changed"),
        lambda record: record["tool_observations"][0].update(added="text"),
        lambda record: record["tool_observations"].pop(),
        lambda record: record.update(added="text"),
        lambda record: record["account"].update(cohort="agentic-prereg-claude-units-v1"),
        lambda record: record["trial"].update(run_id="unknown"),
    ],
)
def test_a_changed_record_fails(change: Callable[[dict[str, Any]], Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = next(path for path in PATHS if load(path)["tool_observations"])
    record = load(path)
    assert claude.failed_checks(place(record, path, tmp_path, monkeypatch)) == []
    change(record)
    assert claude.failed_checks(place(record, path, tmp_path, monkeypatch))


def test_a_record_in_the_place_of_another_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert claude.failed_checks(place(load(PATHS[0]), PATHS[1], tmp_path, monkeypatch))


def test_a_missing_record_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert claude.missing_records() == []
    place(load(PATHS[0]), PATHS[0], tmp_path, monkeypatch)
    assert len(claude.missing_records()) == 33
