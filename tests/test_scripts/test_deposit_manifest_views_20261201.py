"""The manifest views of the 2026-12-01 candidate: the derived members and their originals."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from microgrowagents.provenance.builder.orchestrator import render_yaml
from microgrowagents.provenance.manifest import canonical_manifest_sha256, summarize_reproducibility
from scripts.adhoc import build_deposit_manifest_views_20261201 as views

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORD = REPO_ROOT / "provenance/deposit/manifest_views_2026-12-24.json"
# The synthetic manifests of the 2026-11-26 views test, copied so that this test does not
# import a module the public tree leaves out (#1713).
PRIVATE = "1PrivateDriveFileIdForViewsTestAa01"
REPLACEMENTS = {PRIVATE: "withheld-1602-01-not-public"}
OLD_SHA, NEW_SHA, KEEP_SHA, LOCK_SHA = "a" * 64, "b" * 64, "c" * 64, "d" * 64
ORIGINAL = b'{"design": "/Users/alice/designs/table.csv", "n": 3}\n'
ORIGINAL_SHA = hashlib.sha256(ORIGINAL).hexdigest()
NEW_TABLE = "provenance/new/table.csv"
RELEASED = frozenset({NEW_TABLE, "uv.lock"})
MEMBERS = {NEW_TABLE: NEW_SHA}
VIEW_RECORDS: dict[str, Any] = {
    "dropped_records": {
        identifier: {"decision": "#0", "decided": "2026-01-01", "reason": "synthetic"}
        for identifier in ("ent:old_table", "act:old_run", "claim:old", "gap:old")
    },
    "kept_art_records": ["agent:art", "act:new_run", "ent:new_table"],
}


def _tree_hash(path: str) -> str | None:
    return {"uv.lock": LOCK_SHA, NEW_TABLE: NEW_SHA}.get(path)


def _activity(aid: str, used: list[str], determinism: str = "DETERMINISTIC") -> dict:
    return {"activity_id": aid, "determinism": determinism, "status": "COMPLETED", "used": used}


def _entity(eid: str, path: str, sha: str, availability: str = "IN_REPO") -> dict:
    return {"entity_id": eid, "path": path, "sha256": sha, "availability": availability}


def _manifests(
    r1_note: str = "~/.claude/projects/-Users-alice-Documents-x/s.jsonl",
) -> dict[str, dict]:
    round0 = {
        "manifest_id": "m:dbtl0",
        "generated_at": "t0",
        "round_id": "DBTL0",
        "activities": [],
        "entities": [
            {**_entity("ent:r0", "data/r0.csv", "0" * 64), "note": "from /Users/alice/data/r0.csv"}
        ],
    }
    round1 = {
        "manifest_id": "m:dbtl1",
        "generated_at": "t1",
        "round_id": "DBTL1",
        "derived_from_manifests": [
            {"manifest_id": "m:dbtl0", "sha256": canonical_manifest_sha256(round0)}
        ],
        "entities": [
            {
                "entity_id": "ent:r1",
                "availability": "EXTERNAL",
                "locator": f"gdrive:{PRIVATE}",
                "note": r1_note,
            },
            _entity("ent:lock", "uv.lock", LOCK_SHA),
        ],
        "activities": [],
    }
    round2: dict[str, Any] = {
        "manifest_id": "m:dbtl2",
        "generated_at": "t2",
        "round_id": "DBTL2",
        "derived_from_manifests": [
            {"manifest_id": "m:dbtl1", "sha256": canonical_manifest_sha256(round1)}
        ],
        "agents": [{"agent_id": "agent:art"}, {"agent_id": "agent:mga", "git_commit": "e" * 40}],
        "round": {"summary": "ART was fitted outside this repository."},
        "activities": [
            {
                **_activity("act:old_run", ["ent:keep"], "STOCHASTIC"),
                "generated": ["ent:old_table"],
            },
            {
                **_activity("act:new_run", ["ent:keep"], "STOCHASTIC"),
                "generated": ["ent:new_table"],
            },
            _activity("act:bench", ["ent:keep", "ent:old_table"]),
        ],
        "entities": [
            _entity("ent:old_table", "outputs/old/table.csv", OLD_SHA),
            _entity("ent:new_table", NEW_TABLE, NEW_SHA),
            _entity("ent:keep", "outputs/keep.csv", KEEP_SHA),
            _entity("ent:results", views.MASKED_ORIGINAL, ORIGINAL_SHA),
            _entity("ent:lock", "uv.lock", LOCK_SHA),
            {"entity_id": "ent:elsewhere", "availability": "EXTERNAL"},
        ],
        "claims": [
            {"claim_id": "claim:old", "asserted_by": "act:old_run"},
            {
                "claim_id": "claim:keep",
                "asserted_by": "act:bench",
                "confidence_basis": "see claim:old",
            },
        ],
        "gaps": [
            {"gap_id": "gap:old", "affected_activities": ["act:old_run"]},
            {
                "gap_id": "gap:keep",
                "affected_activities": ["act:old_run", "act:bench"],
                "remediation": "the peak is in outputs/round3_recommendations/art_dbtl3/input1.csv",
            },
        ],
    }
    round2["reproducibility"] = {
        **summarize_reproducibility(round2),
        "reproducibility_statement": "text",
    }
    index = {
        "index_id": "ci",
        "round_manifests": [
            {
                "manifest_id": m["manifest_id"],
                "round_id": m["round_id"],
                "sha256": canonical_manifest_sha256(m),
            }
            for m in (round0, round1, round2)
        ],
    }
    return {
        "round0_manifest.yaml": round0,
        "round1_manifest.yaml": round1,
        "round2_manifest.yaml": round2,
        "campaign_index.yaml": index,
    }


def _records(manifests: dict[str, dict] | None = None) -> dict[str, str]:
    return {name: render_yaml(m) for name, m in (manifests or _manifests()).items()}


def _build(manifests: dict[str, dict] | None = None, **changes: Any) -> dict[str, Any]:
    arguments: dict[str, Any] = {
        "masked_original": ORIGINAL,
        "tree_hash": _tree_hash,
        "view_records": VIEW_RECORDS,
        **changes,
    }
    released = arguments.pop("released", RELEASED)
    members = arguments.pop("members", MEMBERS)
    replacements = arguments.pop("replacements", REPLACEMENTS)
    return views.build_views(_records(manifests), replacements, released, members, **arguments)


def test_a_candidate_can_state_a_later_decision_and_nothing_else_changes() -> None:
    """#1852: the record says what the candidate it is made for decides; the copies do not change."""
    plain, changed = _build(), _build(decisions={"#1852": "left out"})
    before, after = json.loads(plain.pop(views.RECORD)), json.loads(changed.pop(views.RECORD))
    assert plain == changed
    assert before["decisions"]["#1852"] != "left out" and after["decisions"].pop("#1852") == "left out"
    del before["decisions"]["#1852"]
    assert before == after
    with pytest.raises(ValueError, match="no such decision"):
        _build(decisions={"#1": "a decision the record does not list"})


def _entities(text: str) -> dict[str, dict]:
    return {e["entity_id"]: e for e in yaml.safe_load(text)["entities"]}


#: a copy in the synthetic deposit whose original the synthetic Round 2 pins as ent:keep
DERIVED = {
    "repository_path": NEW_TABLE,
    "sha256": NEW_SHA,
    "size_bytes": 1,
    "derivation_record": "provenance/x/record.json",
    "original_path": "outputs/keep.csv",
    "original_sha256": KEEP_SHA,
}


def _tree_with_keep(path: str) -> str | None:
    """The synthetic public tree, with the original released as it is."""
    return KEEP_SHA if path == "outputs/keep.csv" else _tree_hash(path)


def _build_derived(
    derived: dict, released: frozenset[str] = RELEASED, kg_pins: dict[str, str] | None = None
) -> dict:
    tree_hash = _tree_with_keep if "outputs/keep.csv" in released else _tree_hash
    return _build(released=released, tree_hash=tree_hash, derived=(derived,), kg_pins=kg_pins)


def test_a_derived_member_is_mapped_to_its_pinned_original() -> None:
    record = json.loads(_build_derived(DERIVED)[views.RECORD])
    (row,) = record["derived_members"]
    assert row["copy"] == NEW_TABLE and row["original_path"] == "outputs/keep.csv"
    assert row["pinned_by"] == ["ent:keep in round2_manifest.yaml"]


#: a copy whose original no manifest entity pins: the KG manifest must pin it (#1862)
KG_ORIGINAL = "data/raw/kg/edges.tsv"
DERIVED_KG = {**DERIVED, "original_path": KG_ORIGINAL, "original_sha256": "9" * 64}


def test_an_original_only_the_kg_manifest_pins_is_checked_there() -> None:
    record = json.loads(_build_derived(DERIVED_KG, kg_pins={KG_ORIGINAL: "9" * 64})[views.RECORD])
    (row,) = record["derived_members"]
    assert row["pinned_by"] == [f"{views.KG_MANIFEST} (no manifest entity has this path)"]


@pytest.mark.parametrize("kg_pins", [None, {}, {KG_ORIGINAL: "8" * 64}])
def test_an_original_no_record_pins_with_those_bytes_is_refused(kg_pins: dict | None) -> None:
    with pytest.raises(ValueError, match="does not pin the bytes"):
        _build_derived(DERIVED_KG, kg_pins=kg_pins)


@pytest.mark.parametrize(
    ("change", "released", "message"),
    [
        ({}, RELEASED | {"outputs/keep.csv"}, "released as it is"),
        ({"original_sha256": "f" * 64}, RELEASED, "pins other bytes"),
        ({"sha256": "e" * 64}, RELEASED, "not a deposit member"),
    ],
)
def test_a_derived_member_that_does_not_hold_is_refused(
    change: dict, released: frozenset[str], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _build_derived({**DERIVED, **change}, released)


def test_the_tracked_record_maps_every_derived_member() -> None:
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    rows = {row["copy"]: row for row in record["derived_members"]}
    assert len(rows) == 5
    pinned = {row["original_path"]: row["pinned_by"] for row in rows.values()}
    assert pinned[
        "data/experimental/plate_designs_v10_maxprooptblock_long__results/BER_CMM_results_v1.xlsx"
    ] == ["ent:r1_raw_workbook in round1_manifest.yaml"]
    assert pinned[
        "data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/"
        "plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx"
    ] == ["ent:r1_nd_workbook in round1_manifest.yaml"]
    for edge in (
        "data/raw/kg_microbe_core/merged-kg_edges.tsv",
        "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv",
    ):
        assert pinned[edge] == ["kg_artifacts_manifest.json (no manifest entity has this path)"]
    assert record["generator"] == views.GENERATOR and record["schema_version"] == 3


# --- the script's logic on synthetic manifests --------------------------------------------------
# The 2026-11-26 views test's synthetic tests, on this candidate's script (#1862, finding 3):
# that test leaves the public tree with its candidate, and this script is the one that ships.


def test_the_round2_copy_is_the_release_view() -> None:
    out = _build()
    r2 = yaml.safe_load(out["round2_manifest.yaml"])
    ids = {r.get(k) for s, k in views.SECTIONS.items() for r in r2.get(s) or []}
    assert not ids & set(VIEW_RECORDS["dropped_records"])
    assert set(VIEW_RECORDS["kept_art_records"]) <= ids
    assert next(a for a in r2["activities"] if a["activity_id"] == "act:bench")["used"] == [
        "ent:keep"
    ]
    assert next(g for g in r2["gaps"] if g["gap_id"] == "gap:keep")["affected_activities"] == [
        "act:bench"
    ]
    assert r2["reproducibility"]["total_activities"] == 2
    view = json.loads(out[views.RECORD])["round2_release_view"]
    assert view["dropped_records"] == list(VIEW_RECORDS["dropped_records"])
    assert {"record": "act:bench", "field": "used", "removed": "ent:old_table"} in view[
        "pruned_references"
    ]
    assert view["free_text_mentions_kept"] == [
        {"record": "claim:keep", "field": "confidence_basis", "names": ["claim:old"]}
    ]
    assert {"record": "round", "field": "round.summary", "mentions": 1} in view["art_prose_kept"]
    assert view["art_directory_paths_kept"] == [
        {"record": "gap:keep", "field": "remediation", "mentions": 1}
    ]
    text = "".join(out[name] for name in views.NAMES)
    assert OLD_SHA not in text and "outputs/old/table.csv" not in text


def test_a_file_a_reader_does_not_have_is_marked_and_keeps_its_identity() -> None:
    out = _build()
    r2 = _entities(out["round2_manifest.yaml"])
    assert r2["ent:keep"] == {
        **_entity("ent:keep", "outputs/keep.csv", KEEP_SHA),
        "availability": "NOT_RELEASED",
    }
    assert r2["ent:results"]["availability"] == "NOT_RELEASED"
    assert r2["ent:new_table"]["availability"] == "IN_REPO"  # a deposit member
    assert r2["ent:lock"]["availability"] == "IN_REPO"  # in the public tree
    assert r2["ent:elsewhere"]["availability"] == "EXTERNAL"  # not a checked value: untouched
    assert _entities(out["round0_manifest.yaml"])["ent:r0"]["availability"] == "NOT_RELEASED"
    recorded = json.loads(out[views.RECORD])["availability"]
    assert recorded["identities_compared_with_a_built_public_tree"] is True
    assert {name: row["marked"] for name, row in recorded["by_copy"].items()} == {
        "round0_manifest.yaml": 1,
        "round1_manifest.yaml": 0,
        "round2_manifest.yaml": 2,
    }
    assert recorded["by_copy"]["round2_manifest.yaml"]["left_checked"] == [
        {"entity": "ent:new_table", "in": "the deposit", "path": NEW_TABLE, "sha256": NEW_SHA},
        {"entity": "ent:lock", "in": "the public tree", "path": "uv.lock", "sha256": LOCK_SHA},
    ]


def test_pins_point_at_the_copies_and_private_strings_are_masked() -> None:
    out = _build()
    loaded = {name: yaml.safe_load(out[name]) for name in views.NAMES}
    digest = {name: canonical_manifest_sha256(loaded[name]) for name in views.ROUNDS}
    r1, r2 = loaded["round1_manifest.yaml"], loaded["round2_manifest.yaml"]
    assert r1["derived_from_manifests"][0]["sha256"] == digest["round0_manifest.yaml"]
    assert r2["derived_from_manifests"][0]["sha256"] == digest["round1_manifest.yaml"]
    assert [p["sha256"] for p in loaded["campaign_index.yaml"]["round_manifests"]] == [
        digest[name] for name in views.ROUNDS
    ]
    record = json.loads(out[views.RECORD])
    assert len(record["pins_rewritten"]) == 5
    text = "".join(out[name] for name in views.NAMES)
    for needle in (PRIVATE, "/Users/alice", "-Users-alice-"):
        assert needle not in text, needle
    assert record["copies"]["round1_manifest.yaml"]["masked"] == {"drive_ids": 1, "home_paths": 1}
    assert record["copies"]["round0_manifest.yaml"]["masked"] == {"drive_ids": 0, "home_paths": 1}
    records = _records()
    for name in views.NAMES:
        assert (
            record["manifests_of_record"][name]["file_sha256"]
            == hashlib.sha256(records[name].encode()).hexdigest()
        )
        assert (
            record["copies"][name]["file_sha256"] == hashlib.sha256(out[name].encode()).hexdigest()
        )
    assert record["built_from"]["manifests_of_record_commit"] == "e" * 40


def test_the_copies_are_deterministic() -> None:
    assert _build() == _build()


def test_the_masked_member_differs_from_its_original_only_in_the_user_name() -> None:
    out = _build()
    masked = out[views.MASKED_COPY]
    assert isinstance(masked, bytes)
    placeholder = views.clean_tree.USER_PLACEHOLDER.encode()
    assert masked == ORIGINAL.replace(b"/Users/alice/", b"/Users/" + placeholder + b"/")
    row = json.loads(out[views.RECORD])["masked_members"][0]
    assert row["original_sha256"] == ORIGINAL_SHA and row["original_path"] == views.MASKED_ORIGINAL
    assert row["copy_sha256"] == hashlib.sha256(masked).hexdigest() != ORIGINAL_SHA
    assert row["home_paths_masked"] == 1 and row["pinned_by"] == "ent:results"


def test_bytes_that_are_not_the_pinned_original_are_refused() -> None:
    with pytest.raises(ValueError, match="not the file Round 2 pins"):
        _build(masked_original=ORIGINAL + b" ")


def test_an_original_that_is_released_as_it_is_is_refused() -> None:
    with pytest.raises(ValueError, match="released as it is"):
        _build(
            released=RELEASED | {views.MASKED_ORIGINAL},
            members={**MEMBERS, views.MASKED_ORIGINAL: ORIGINAL_SHA},
        )


def test_a_record_left_checked_must_equal_what_a_reader_gets() -> None:
    """A tree file the builder alters, or a member with other bytes, would fail the reader."""
    with pytest.raises(ValueError, match="cannot verify"):
        _build(tree_hash=lambda path: "f" * 64 if path == "uv.lock" else None)
    with pytest.raises(ValueError, match="cannot verify"):
        _build(members={NEW_TABLE: "f" * 64})


def test_a_marked_file_that_a_reader_has_is_refused() -> None:
    """#1818: the step and its checks share one released set; the tree is asked as well."""
    with pytest.raises(ValueError, match="a reader has the file"):
        _build(tree_hash=_tree_with_keep)


def test_the_manifests_of_record_must_name_their_build_commit() -> None:
    manifests = _manifests()
    del manifests["round2_manifest.yaml"]["agents"][1]["git_commit"]
    manifests["campaign_index.yaml"]["round_manifests"][2]["sha256"] = canonical_manifest_sha256(
        manifests["round2_manifest.yaml"]
    )
    with pytest.raises(ValueError, match="one build commit"):
        _build(manifests)


def test_without_a_tree_the_record_says_identities_were_not_compared() -> None:
    record = json.loads(_build(tree_hash=None)[views.RECORD])
    assert record["availability"]["identities_compared_with_a_built_public_tree"] is False


def test_a_kept_record_left_with_no_reference_is_refused() -> None:
    """#1754: pruning may not empty a list of a kept record in silence."""
    manifests = _manifests()
    manifests["round2_manifest.yaml"]["gaps"][1]["affected_activities"] = ["act:old_run"]
    with pytest.raises(ValueError, match="#1754"):
        _build(manifests)


def test_a_dropped_id_absent_from_the_manifest_is_a_stale_list() -> None:
    manifests = _manifests()
    manifests["round2_manifest.yaml"]["claims"] = manifests["round2_manifest.yaml"]["claims"][1:]
    with pytest.raises(ValueError, match="stale list"):
        _build(manifests)


@pytest.mark.parametrize(
    "locator",
    [
        "https://drive.google.com/file/d/1UnlistedDriveFileIdForViewsTest02",
        "gdrive:1UnlistedDriveFileIdForViewsTest02",
    ],
)
def test_a_drive_id_the_placeholder_map_does_not_know_is_refused(locator: str) -> None:
    with pytest.raises(ValueError, match="does not know"):
        _build(_manifests(r1_note=locator))


def _walk(view_change: Any) -> list[str]:
    """The independent walk on a Round-2 copy that was altered after it was built."""
    out = _build()
    record = yaml.safe_load(_records()["round2_manifest.yaml"])
    view = yaml.safe_load(out["round2_manifest.yaml"])
    view_change(view)
    made = json.loads(out[views.RECORD])
    return views.residual_differences(
        record,
        view,
        dropped=tuple(VIEW_RECORDS["dropped_records"]),
        replacements=REPLACEMENTS,
        recomputed=made["round2_release_view"]["summary_keys_recomputed"],
        released=RELEASED,
        pin_digests={row["record_digest"]: row["view_digest"] for row in made["pins_rewritten"]},
        summary=summarize_reproducibility(view),
    )


def _entity_index(view: dict, eid: str) -> int:
    return next(i for i, e in enumerate(view["entities"]) if e["entity_id"] == eid)


def test_the_independent_walk_accepts_the_copy_as_built() -> None:
    assert _walk(lambda view: None) == []


def test_the_independent_walk_reports_each_change_that_is_not_allowed() -> None:
    def unmark(view: dict) -> None:
        view["entities"][_entity_index(view, "ent:keep")]["availability"] = "IN_REPO"

    def overmark(view: dict) -> None:
        view["entities"][_entity_index(view, "ent:lock")]["availability"] = "NOT_RELEASED"

    def external(view: dict) -> None:
        view["entities"][_entity_index(view, "ent:elsewhere")]["availability"] = "NOT_RELEASED"

    def rehash(view: dict) -> None:
        view["entities"][_entity_index(view, "ent:keep")]["sha256"] = "f" * 64

    def extra(view: dict) -> None:
        view["claims"].append({"claim_id": "claim:foreign"})

    def retype(view: dict) -> None:
        view["reproducibility"]["total_activities"] = True

    for change in (unmark, overmark, external, rehash, extra, retype):
        assert _walk(change), change.__name__


def test_check_mode_compares_every_output_with_the_files_on_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts.adhoc import prepare_deposit_candidate_20261201 as candidate

    records = tmp_path / "records"
    records.mkdir()
    for name, text in _records().items():
        (records / name).write_text(text, encoding="utf-8")
    data_root = tmp_path / "data-root"
    (data_root / views.MASKED_ORIGINAL).parent.mkdir(parents=True)
    (data_root / views.MASKED_ORIGINAL).write_bytes(ORIGINAL)
    monkeypatch.setattr(views.clean_tree, "resolve_commit", lambda repo, commit: commit)
    monkeypatch.setattr(views, "head_commit", lambda repo: "f" * 40)
    monkeypatch.setattr(views, "placeholder_map", lambda repo, commit: REPLACEMENTS)
    monkeypatch.setattr(
        views.availability, "released_paths", lambda repo, commit, members: RELEASED
    )
    monkeypatch.setattr(views.availability, "tree_hasher", lambda repo, commit, tree: _tree_hash)
    monkeypatch.setattr(
        candidate,
        "load_planned_members",
        lambda repo: [{"repository_path": NEW_TABLE, "sha256": NEW_SHA}],
    )
    monkeypatch.setattr(views.release, "load_records", lambda repo=None: VIEW_RECORDS)
    common = [
        "--records", str(records), "--commit", "f" * 40, "--data-root", str(data_root),
        "--output", str(tmp_path / "out"), "--record", str(tmp_path / "record.json"),
    ]  # fmt: skip
    with pytest.raises(SystemExit):
        views.main(common)  # writing needs a built public tree
    assert views.main([*common, "--public-tree", str(tmp_path)]) == 0
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == sorted(
        [*views.NAMES, views.MASKED_COPY]
    )
    capsys.readouterr()
    # The same content checks identical with a tree, and without one.
    assert views.main([*common, "--public-tree", str(tmp_path), "--check"]) == 0
    assert views.main([*common, "--check"]) == 0
    assert '"check": "identical"' in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        views.main([*common, "--public-tree", str(tmp_path)])
    (tmp_path / "out" / views.MASKED_COPY).write_bytes(ORIGINAL)
    assert views.main([*common, "--check"]) == 1
    assert views.MASKED_COPY in capsys.readouterr().out
    # A rebuild that is refused is reported as a difference, not as a traceback (#1818).
    monkeypatch.setattr(
        views.availability,
        "tree_hasher",
        lambda repo, commit, tree: lambda path: "0" * 64 if path == "uv.lock" else None,
    )
    assert views.main([*common, "--public-tree", str(tmp_path), "--check"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["check"] == "differ" and "cannot verify" in report["refused"]
    # The members are read from the working tree, so another commit than the one checked out
    # is refused.
    monkeypatch.setattr(views, "head_commit", lambda repo: "1" * 40)
    with pytest.raises(ValueError, match="checked out"):
        views.main([*common, "--check"])


def test_nothing_else_of_the_fixture_changes() -> None:
    """Outside the allowed changes a copy equals its record: Round 1 here differs in two places.

    The last of the 2026-11-26 views test's synthetic tests (#1863, finding 6).
    """
    record = yaml.safe_load(_records()["round1_manifest.yaml"])
    view = yaml.safe_load(_build()["round1_manifest.yaml"])
    expected = copy.deepcopy(record)
    expected["entities"][0]["locator"] = "gdrive:withheld-1602-01-not-public"
    expected["entities"][0]["note"] = view["entities"][0]["note"]
    expected["derived_from_manifests"][0]["sha256"] = view["derived_from_manifests"][0]["sha256"]
    assert view == expected


# --- the tracked record in the public tree ----------------------------------------------------
# These checks were the 2026-11-26 views test's; that test leaves the public tree with its
# candidate (owner decision of 2026-12-01), so they are repeated here for the current record.


def _tracked() -> dict[str, Any]:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def test_the_tracked_record_drops_what_the_release_list_drops() -> None:
    listed = json.loads((REPO_ROOT / views.release.RECORDS).read_text(encoding="utf-8"))
    view = _tracked()["round2_release_view"]
    assert view["dropped_records"] == list(listed["dropped_records"])
    assert view["art_records_kept"] == listed["kept_art_records"]
    assert view["free_text_mentions_kept"] == []
    kept = {row["record"] for row in view["art_prose_kept"]}
    assert not kept & set(listed["dropped_records"])


def test_the_tracked_record_compared_identities_and_marks_most_files() -> None:
    recorded = _tracked()["availability"]
    assert recorded["identities_compared_with_a_built_public_tree"] is True
    by_copy = recorded["by_copy"]
    assert set(by_copy) == set(views.ROUNDS)
    for name, row in by_copy.items():
        assert {entry["in"] for entry in row["left_checked"]} <= {"the deposit", "the public tree"}
        for entry in row["left_checked"]:
            assert entry["path"] and len(entry["sha256"]) == 64, (name, entry["entity"])
    # The 590 nm run's two tables and five files are tracked files and deposit members (#1847).
    kept = {entry["entity"] for entry in by_copy["round2_manifest.yaml"]["left_checked"]}
    assert {
        "ent:r2_art_590_training_table",
        "ent:r2_art_590_cv_metrics",
        "ent:r2_art_590_config",
        "ent:r2_art_590_state_record",
        "ent:r2_art_590_excluded_wells",
        "ent:r2_art_590_package_list",
        "ent:r2_art_590_decision_record",
    } <= kept


def test_in_a_public_tree_the_tracked_files_left_checked_have_the_recorded_bytes() -> None:
    """#1818: a copy tells a reader to hash these files; in the tree a reader gets they must match.

    Only in a public clean tree. In the development repository a tracked file may move on
    after the copies were made; the check with ``--public-tree`` before a release is what
    notices that there. The files the tree carries that are also deposit members are checked
    too: a reader gets those twice.
    """
    from tests.release_tree import declared_manifest

    if declared_manifest() is None:
        pytest.skip("not a public clean tree")
    rows = [
        entry
        for row in _tracked()["availability"]["by_copy"].values()
        for entry in row["left_checked"]
        if entry["in"] == "the public tree" or (REPO_ROOT / entry["path"]).is_file()
    ]
    assert len(rows) >= 11
    for entry in rows:
        data = (REPO_ROOT / entry["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"], entry["path"]


def test_the_tracked_record_is_canonical_json_and_names_its_masked_member() -> None:
    text = RECORD.read_text(encoding="utf-8")
    record = json.loads(text)
    assert text == json.dumps(record, indent=2, sort_keys=True) + "\n"
    assert record["generator"] == views.GENERATOR
    (masked,) = record["masked_members"]
    assert masked["copy"] == views.MASKED_COPY and masked["original_path"] == views.MASKED_ORIGINAL
    assert masked["copy_sha256"] != masked["original_sha256"]
    assert masked["home_paths_masked"] == 1
    assert masked["pinned_by"] == "ent:r2_det_md_results"
