"""An interrupted ledger append must not authorize another model attempt (#886)."""

from __future__ import annotations

import json

import pytest

from tests.test_codex_provenance_registration import write_json


@pytest.mark.parametrize("state", ["empty", "started", "completed", "hidden"])
def test_unregistered_session_stops_restart_without_changing_its_evidence(tmp_path, state):
    from run_codex_program import require_accounted_sessions

    config = {"paths": {"results": "outputs/cohort"}}
    work = (
        tmp_path
        / "outputs/cohort/sessions"
        / (".unfinished" if state == "hidden" else "unfinished")
    )
    work.mkdir(parents=True)
    if state in {"started", "completed"}:
        write_json(work / "record.json", {"status": "STARTED" if state == "started" else "VALID"})
        (work / "native.jsonl").write_text('{"type":"session_meta","payload":{"id":"retained"}}\n')
    before = {p.name: p.read_bytes() for p in work.iterdir()}
    with pytest.raises(ValueError, match="unregistered session.*reconciliation"):
        require_accounted_sessions(tmp_path, config, [])
    assert {p.name: p.read_bytes() for p in work.iterdir()} == before


def test_new_or_fully_accounted_cohort_can_launch_without_a_false_orphan(tmp_path):
    from run_codex_program import require_accounted_sessions

    config = {"paths": {"results": "outputs/cohort"}}
    require_accounted_sessions(tmp_path, config, [])
    work = tmp_path / "outputs/cohort/sessions/known"
    work.mkdir(parents=True)
    # The guard concerns session directories; Finder metadata is not a session.
    (work.parent / ".DS_Store").write_bytes(b"fixture metadata")
    rows = [{"run_id": "known", "work_path": str(work.relative_to(tmp_path))}]
    original = json.dumps(rows, sort_keys=True)
    require_accounted_sessions(tmp_path, config, rows)
    assert json.dumps(rows, sort_keys=True) == original


@pytest.mark.parametrize("change", ["missing", "foreign", "duplicate", "wrong_identity", "symlink"])
def test_missing_or_ambiguous_registered_session_paths_cannot_pass(tmp_path, change):
    from run_codex_program import require_accounted_sessions

    config = {"paths": {"results": "outputs/cohort"}}
    work = tmp_path / "outputs/cohort/sessions/known"
    work.mkdir(parents=True)
    row = {"run_id": "known", "work_path": str(work.relative_to(tmp_path))}
    rows = [row]
    if change == "missing":
        work.rmdir()
    elif change == "foreign":
        row["work_path"] = "outputs/another/known"
    elif change == "duplicate":
        rows.append(dict(row))
    elif change == "wrong_identity":
        row["run_id"] = "another"
    else:
        target = tmp_path / "foreign"
        target.mkdir()
        work.rmdir()
        work.symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="registered session"):
        require_accounted_sessions(tmp_path, config, rows)
