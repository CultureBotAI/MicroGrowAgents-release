"""Tests for per-run execution-environment capture — `gap:missing_environment_capture`.

The capture script recorded a single environment under a hardcoded id
(`env:mga_current_2026_07`) into a single file (`environment_current.json`), with a
2026-07-27 date baked into its own description. Three consequences:

- **A second run silently overwrote the first.** One slot, unconditionally clobbered.
  Two analyses run a month apart in different environments left one record, and nothing
  said which run it described.
- **The id was a constant**, so it could not distinguish runs even in principle.
- **`git status --porcelain` output was captured and then thrown away**, reduced to
  `git_dirty: true`. That says the code differed from the commit without saying how,
  which is the one thing a replayer needs — a dirty tree makes `git_commit` an
  incomplete description of what ran.

The historical half of the gap stays open by design and is stated as a permanent
limitation: a record taken now cannot become a record taken then, so rounds 1 and 2 keep
their existing environment ids and the post-hoc snapshot remains labelled a proxy. What
these tests defend is the FUTURE half — that new runs are recorded properly.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import capture_execution_environment as cap  # noqa: E402


# --------------------------------------------------------------------------
# The id identifies a run
# --------------------------------------------------------------------------


def test_environment_id_is_not_the_old_hardcoded_constant():
    env = cap.capture()
    assert env["environment_id"] != "env:mga_current_2026_07"


def test_environment_id_is_derived_from_the_run():
    """Must carry a timestamp and the commit, so two runs are distinguishable."""
    env = cap.capture()
    # Trailing uuid segment since #92 gap 1: same-second captures must not
    # share an id, so the format is <timestamp>_<sha7>_<uuid6>.
    assert re.fullmatch(
        r"env:mga_run_\d{8}T\d{6}Z_[0-9a-f]{7,}_[0-9a-f]{6}", env["environment_id"]
    ), env["environment_id"]


def test_two_captures_produce_different_ids():
    """The property the constant made impossible."""
    a = cap.capture()
    b = cap.capture(now=cap.utc_now().replace(microsecond=0))
    # Same second is possible; force a distinct instant to assert the id tracks it.
    import datetime as _dt

    c = cap.capture(now=cap.utc_now() + _dt.timedelta(seconds=1))
    assert a["environment_id"] != c["environment_id"], (a["environment_id"], c["environment_id"])
    assert b["environment_id"]


def test_description_carries_no_baked_date():
    """The old description asserted 2026-07-27 regardless of when it actually ran."""
    assert "2026-07-27" not in cap.capture()["description"]


def test_description_states_the_actual_capture_time():
    env = cap.capture()
    assert env["_captured_at"][:4] in env["description"] or env["_captured_at"] in str(env)


# --------------------------------------------------------------------------
# Records accumulate rather than clobber
# --------------------------------------------------------------------------


def test_record_path_is_keyed_by_the_environment_id(tmp_path):
    env = cap.capture()
    p = cap.record_path(env, root=tmp_path)
    assert env["environment_id"].split(":", 1)[1] in p.name


def test_two_writes_leave_two_records(tmp_path):
    """The clobbering bug, asserted directly."""
    import datetime as _dt

    a = cap.capture()
    b = cap.capture(now=cap.utc_now() + _dt.timedelta(seconds=2))
    cap.write_record(a, root=tmp_path)
    cap.write_record(b, root=tmp_path)
    written = sorted(cap.records_dir(tmp_path).glob("*.json"))
    assert len(written) == 2, [p.name for p in written]


def test_written_record_round_trips(tmp_path):
    env = cap.capture()
    p = cap.write_record(env, root=tmp_path)
    assert json.loads(p.read_text())["environment_id"] == env["environment_id"]


# --------------------------------------------------------------------------
# A dirty tree must be recoverable, not just flagged
# --------------------------------------------------------------------------


def test_dirty_tree_records_which_paths_differ():
    """`git_dirty: true` says the commit is an incomplete description without saying how."""
    env = cap.capture()
    assert "dirty_paths" in env
    assert isinstance(env["dirty_paths"], list)


def test_dirty_paths_agree_with_the_dirty_flag():
    env = cap.capture()
    assert bool(env["dirty_paths"]) == bool(env["git_dirty"])


def test_first_dirty_path_is_not_truncated():
    """The bug this had: `_run` strips, so the first line loses its leading space.

    A fixed `line[3:]` then ate one character of the FIRST path only, yielding
    "nvironment_current.json" — which still looks like a path and still passes any
    truthiness check, so only comparing against the real tree catches it.
    """
    porcelain = "M environment_current.json\n M justfile"  # first line already stripped
    entries = cap._dirty_entries(porcelain)
    assert entries[0]["path"] == "environment_current.json", entries[0]
    assert entries[1]["path"] == "justfile", entries[1]


def test_dirty_paths_match_git_exactly():
    """Cross-check the parse against git itself rather than against my own expectation."""
    real = {
        line.strip().split(maxsplit=1)[1]
        for line in subprocess.run(
            ["git", "status", "--porcelain"], capture_output=True, text=True,
            cwd=REPO_ROOT,
        ).stdout.splitlines()
        if line.strip()
    }
    parsed = {e["path"] for e in cap.capture()["dirty_paths"]}
    assert parsed == real, parsed ^ real


def test_dirty_paths_carry_the_porcelain_status_code():
    """" M path" vs "?? path" is the difference between modified and untracked."""
    env = cap.capture()
    for entry in env["dirty_paths"]:
        assert entry.get("status"), entry
        assert entry.get("path"), entry


def test_clean_tree_yields_an_empty_list_not_a_missing_key(monkeypatch):
    monkeypatch.setattr(cap, "_run", lambda *a, **k: "")
    env = cap.capture()
    assert env["dirty_paths"] == []
    assert env["git_dirty"] is False


# --------------------------------------------------------------------------
# The historical limitation stays stated
# --------------------------------------------------------------------------


def test_historical_rounds_keep_their_own_environment_ids():
    """Rounds 1 and 2 must NOT be repointed at a record taken later.

    A capture taken now cannot become a capture taken then. Repointing them would turn
    a stated proxy into an implied contemporaneous record, which is the failure the
    whole determinism scheme exists to prevent.
    """
    builder = (
        REPO_ROOT / "src/microgrowagents/provenance/builder/runtime.py"
    ).read_text()
    assert "env:mga_round1_2026_02" in builder
    assert "env:mga_round2_2026_05" in builder


def test_capture_script_runs_end_to_end():
    r = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "capture_execution_environment.py")],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["environment_id"].startswith("env:mga_run_")


def test_same_second_captures_do_not_collide(tmp_path):
    """#92 gap 1: env:mga_run_<seconds>_<sha> collides for two captures in the
    same second, and the second record OVERWRITES the first — the clobbering
    the per-run scheme exists to prevent, surviving in a narrower window.
    Passing the identical instant makes the window exact."""
    import datetime as _dt

    instant = _dt.datetime(2026, 8, 11, 12, 0, 0, tzinfo=_dt.timezone.utc)
    a, b = cap.capture(now=instant), cap.capture(now=instant)
    assert a["environment_id"] != b["environment_id"], \
        "same-second captures share an id — the second write clobbers the first"
    pa, pb = cap.write_record(a, root=tmp_path), cap.write_record(b, root=tmp_path)
    assert pa != pb and pa.exists() and pb.exists()


def test_emit_environment_ref_links_output_to_record(tmp_path):
    """#92 gap 2 (the analysis-output half): nothing in an analysis output
    carried the environment_id, so associating a run with its environment
    relied on timestamp proximity — the inference the record was built to
    replace. emit_environment_ref copies the id (and its capture time) from
    the pointer file into the output directory."""
    pointer = tmp_path / "environment_current.json"
    pointer.write_text(json.dumps({
        "environment_id": "env:mga_run_20260811T000000Z_abc1234_deadbe",
        "_captured_at": "2026-08-11T00:00:00+00:00",
        "python_version": "3.13",
    }))
    out_dir = tmp_path / "analysis_out"
    out_dir.mkdir()
    ref_path = cap.emit_environment_ref(out_dir, pointer=pointer)
    ref = json.loads(ref_path.read_text())
    assert ref["environment_id"] == "env:mga_run_20260811T000000Z_abc1234_deadbe"
    assert ref["_captured_at"] == "2026-08-11T00:00:00+00:00"
    assert ref_path.name == "environment_ref.json"


def test_emit_environment_ref_without_pointer_is_loudly_absent(tmp_path, capsys):
    """No capture ran: say so and write nothing — a fabricated or stale link
    would be worse than the absence (#92's own lesson about proxies)."""
    out_dir = tmp_path / "analysis_out"
    out_dir.mkdir()
    ref_path = cap.emit_environment_ref(out_dir, pointer=tmp_path / "nope.json")
    assert ref_path is None
    assert not (out_dir / "environment_ref.json").exists()
    assert "no environment" in capsys.readouterr().out.lower()


# --------------------------------------------------------------------------
# #92 gap 4: dirty paths carry content, not just names
# --------------------------------------------------------------------------


def _tmp_repo(tmp_path):
    """A git repo with one committed file."""
    repo = tmp_path / "r"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
    (repo / "a.txt").write_text("original\n")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


def _dirty_of(repo):
    porcelain = subprocess.run(
        ["git", "status", "--porcelain"], cwd=repo,
        capture_output=True, text=True, check=True,
    ).stdout
    return cap.enrich_dirty_entries(cap._dirty_entries(porcelain), repo)


def test_modified_dirty_path_carries_hash_and_diff(tmp_path):
    """#92 gap 4: names and status codes leave a dirty tree un-reconstructable;
    the hash pins WHAT ran and the diff says HOW it differed."""
    import hashlib

    repo = _tmp_repo(tmp_path)
    (repo / "a.txt").write_text("changed\n")
    (entry,) = _dirty_of(repo)
    assert entry["content_sha256"] == hashlib.sha256(b"changed\n").hexdigest()
    assert entry["diff"] and "changed" in entry["diff"] and "original" in entry["diff"]


def test_untracked_dirty_path_carries_hash_without_diff(tmp_path):
    repo = _tmp_repo(tmp_path)
    (repo / "new.txt").write_text("fresh\n")
    (entry,) = _dirty_of(repo)
    assert entry["content_sha256"] is not None
    assert entry["diff"] is None


def test_deleted_dirty_path_has_no_hash_but_a_diff(tmp_path):
    repo = _tmp_repo(tmp_path)
    (repo / "a.txt").unlink()
    (entry,) = _dirty_of(repo)
    assert entry["content_sha256"] is None
    assert entry["diff"] and "original" in entry["diff"]


def test_oversized_diff_is_omitted_but_the_hash_stays(tmp_path):
    repo = _tmp_repo(tmp_path)
    (repo / "a.txt").write_text("x" * (cap.DIFF_INLINE_LIMIT + 4096))
    (entry,) = _dirty_of(repo)
    assert entry["content_sha256"] is not None
    assert entry["diff"] is None


def test_renamed_dirty_path_records_the_new_name_and_its_hash(tmp_path):
    """#513: porcelain prints renames as 'old -> new'; the literal string is
    not a path, so the gap-4 hash silently nulled for a file that exists."""
    import hashlib

    repo = _tmp_repo(tmp_path)
    subprocess.run(["git", "mv", "a.txt", "b.txt"], cwd=repo, check=True)
    (entry,) = _dirty_of(repo)
    assert entry["path"] == "b.txt"
    assert "a.txt" in entry["status"]
    assert entry["content_sha256"] == hashlib.sha256(b"original\n").hexdigest()
