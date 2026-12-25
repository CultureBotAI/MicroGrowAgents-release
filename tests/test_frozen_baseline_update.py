"""`verify_frozen_baseline.py --update` must regenerate the baseline, not print advice (#761).

The flag used to print "see the generator in git history" and change nothing. That is
why frozen_baseline.json stayed at its 42 original entries while the manifests grew to
54 frozen ones, and why an overwrite of a frozen input went unnoticed for two weeks
(#754). These pin the semantics that make a re-baseline safe to offer at all: it adds
what was never baselined, keeps what it cannot re-hash, preserves what did not change
byte-for-byte, and reports a changed hash LOUDLY rather than quietly absorbing it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify_frozen_baseline as vfb  # noqa: E402


def _manifests(manifest_dir: Path, entities_by_round: dict[str, list[dict]]) -> None:
    manifest_dir.mkdir(parents=True, exist_ok=True)
    for rnd in vfb.ROUNDS:
        (manifest_dir / f"{rnd}_manifest.yaml").write_text(
            yaml.safe_dump({"entities": entities_by_round.get(rnd, [])})
        )


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "a.txt").write_text("alpha")
    (tmp_path / "b.txt").write_text("beta")
    baseline = tmp_path / "frozen_baseline.json"
    baseline.write_text(json.dumps({
        "_purpose": "test", "_verify": "test", "_generated": "2026-01-01",
        "n_frozen": 1,
        "entities": {
            "ent:a": {"path": "a.txt", "sha256": vfb.sha256_of(tmp_path / "a.txt"),
                      "round": "round1", "freeze_rationale": "hand-edited rationale, keep me"},
            "ent:gone": {"path": "gone.txt", "sha256": "0" * 64, "round": "round1",
                         "freeze_rationale": "file not on this machine"},
        },
    }, indent=2))
    _manifests(tmp_path / "prov", {
        "round1": [
            {"entity_id": "ent:a", "path": "a.txt", "frozen": True, "freeze_rationale": "REGENERATED text"},
            {"entity_id": "ent:b", "path": "b.txt", "frozen": True, "freeze_rationale": "new one"},
            {"entity_id": "ent:gone", "path": "gone.txt", "frozen": True, "freeze_rationale": "x"},
            {"entity_id": "ent:never", "path": "never.txt", "frozen": True, "freeze_rationale": "y"},
            {"entity_id": "ent:notfrozen", "path": "a.txt", "frozen": False},
            {"entity_id": "ent:nopath", "frozen": True},
        ],
    })
    return tmp_path


def test_a_frozen_entity_never_baselined_is_added_with_its_live_hash(repo):
    summary = vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    data = json.loads((repo / "frozen_baseline.json").read_text())
    assert summary["added"] == ["ent:b"]
    assert data["entities"]["ent:b"]["sha256"] == vfb.sha256_of(repo / "b.txt")
    assert data["entities"]["ent:b"]["round"] == "round1"


def test_an_unchanged_entry_is_preserved_byte_for_byte_including_its_rationale(repo):
    """The manifest's rationale may have moved on; a baseline entry that still matches
    its file is the record and is not rewritten underneath the person who committed it."""
    before = json.loads((repo / "frozen_baseline.json").read_text())["entities"]["ent:a"]
    summary = vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    after = json.loads((repo / "frozen_baseline.json").read_text())["entities"]["ent:a"]
    assert "ent:a" in summary["unchanged"]
    assert after == before
    assert after["freeze_rationale"] == "hand-edited rationale, keep me"


def test_a_changed_file_is_re_baselined_and_reported_loudly(repo):
    (repo / "a.txt").write_text("alpha CHANGED")
    summary = vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    assert [eid for eid, _, _ in summary["rebaselined"]] == ["ent:a"]
    data = json.loads((repo / "frozen_baseline.json").read_text())
    assert data["entities"]["ent:a"]["sha256"] == vfb.sha256_of(repo / "a.txt")
    # and the record now carries the manifest's rationale, since it was rewritten
    assert data["entities"]["ent:a"]["freeze_rationale"] == "REGENERATED text"


def test_an_absent_file_keeps_its_recorded_entry_and_a_never_recorded_one_is_skipped(repo):
    summary = vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    data = json.loads((repo / "frozen_baseline.json").read_text())
    assert summary["kept_absent"] == ["ent:gone"]
    assert data["entities"]["ent:gone"]["sha256"] == "0" * 64  # nothing to re-hash: kept
    assert summary["skipped_absent"] == ["ent:never"]
    assert "ent:never" not in data["entities"]


def test_unfrozen_and_pathless_entities_are_ignored(repo):
    vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    data = json.loads((repo / "frozen_baseline.json").read_text())
    assert "ent:notfrozen" not in data["entities"]
    assert "ent:nopath" not in data["entities"]


def test_metadata_is_preserved_and_the_count_and_update_note_are_set(repo):
    vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    data = json.loads((repo / "frozen_baseline.json").read_text())
    assert data["_purpose"] == "test" and data["_verify"] == "test" and data["_generated"] == "2026-01-01"
    assert data["n_frozen"] == len(data["entities"]) == 3  # a, gone, b
    assert "--update" in data["_updated"] and "COMMIT WITH A REASON" in data["_updated"]


def test_a_moved_path_is_a_change_even_when_the_bytes_match(repo):
    """#768: keeping the old record would leave the baseline naming a path the manifest
    no longer does, and verify would silently keep checking the old location."""
    (repo / "moved.txt").write_text("alpha")  # same bytes as a.txt
    _manifests(repo / "prov", {"round1": [
        {"entity_id": "ent:a", "path": "moved.txt", "frozen": True, "freeze_rationale": "r"},
    ]})
    summary = vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    assert summary["moved"] == [("ent:a", "a.txt", "moved.txt")]
    assert "ent:a" not in summary["unchanged"]
    data = json.loads((repo / "frozen_baseline.json").read_text())
    assert data["entities"]["ent:a"]["path"] == "moved.txt"


def test_a_no_op_run_writes_nothing(repo):
    """#768: a diff with no substance invites a commit with no reason."""
    _manifests(repo / "prov", {"round1": [
        {"entity_id": "ent:a", "path": "a.txt", "frozen": True, "freeze_rationale": "r"},
        {"entity_id": "ent:gone", "path": "gone.txt", "frozen": True, "freeze_rationale": "x"},
    ]})
    before = (repo / "frozen_baseline.json").read_bytes()
    summary = vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)
    assert summary["written"] is False
    assert (repo / "frozen_baseline.json").read_bytes() == before
    assert "_updated" not in json.loads(before)


def test_unbuilt_manifests_are_refused_not_guessed(repo):
    (repo / "prov" / "round2_manifest.yaml").unlink()
    with pytest.raises(FileNotFoundError, match="not built"):
        vfb.update_baseline(repo / "frozen_baseline.json", repo / "prov", repo)


def test_the_cli_flag_actually_updates(repo, monkeypatch, capsys):
    """The whole point of #761: --update used to print instructions and return."""
    monkeypatch.setattr(vfb, "BASELINE", repo / "frozen_baseline.json")
    monkeypatch.setattr(vfb, "MANIFEST_DIR", repo / "prov")
    monkeypatch.setattr(vfb, "REPO_ROOT", repo)
    assert vfb.main(["--update"]) == 0
    out = capsys.readouterr().out
    assert "ADDED        ent:b" in out
    assert "NOT BASELINED ent:never" in out
    assert "git history" not in out
    assert json.loads((repo / "frozen_baseline.json").read_text())["n_frozen"] == 3
    # a second, no-op run must say so and leave the file alone
    before = (repo / "frozen_baseline.json").read_bytes()
    assert vfb.main(["--update"]) == 0
    assert "left untouched" in capsys.readouterr().out
    assert (repo / "frozen_baseline.json").read_bytes() == before


def test_against_the_real_repository_update_changes_no_entity_that_matches_its_file(tmp_path):
    """Run --update on a COPY of the real baseline against the real built manifests: every
    entry whose file is present and unchanged must survive byte-for-byte. The one entity
    this checkout is known to have drifted locally (v16 memo) is reported, not laundered."""
    real = REPO_ROOT / "frozen_baseline.json"
    manifests = REPO_ROOT / "data" / "provenance"
    if not (manifests / "round2_manifest.yaml").exists():
        pytest.skip("manifests not built on this checkout")
    copy = tmp_path / "frozen_baseline.json"
    copy.write_text(real.read_text())
    before = json.loads(real.read_text())["entities"]
    summary = vfb.update_baseline(copy, manifests, REPO_ROOT)
    after = json.loads(copy.read_text())["entities"]
    for eid in summary["unchanged"]:
        assert after[eid] == before[eid], eid
    assert summary["skipped_absent"] == [], "a frozen entity with a path exists that the baseline cannot hold"
    for eid, _old, _new in summary["rebaselined"]:
        assert eid == "ent:r2_v16_revised_recommendation", f"unexpected local drift on {eid}"
