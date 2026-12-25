"""#1805: the Round-2 release view and the tracked list of the records it drops."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import round2_release_view_1805 as release
from tests.release_tree import declared_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]

MANIFEST: dict[str, Any] = {
    "activities": [
        {"activity_id": "act:kept", "used": ["ent:kept", "ent:gone"], "generated": ["ent:out"]},
        {"activity_id": "act:gone", "generated": ["ent:gone"]},
    ],
    "entities": [
        {"entity_id": "ent:kept"},
        {"entity_id": "ent:gone", "generated_by": "act:gone"},
        {"entity_id": "ent:out", "generated_by": "act:kept", "description": "made after ent:gone"},
    ],
    "gaps": [{"gap_id": "gap:kept", "affected_activities": ["act:kept", "act:gone"]}],
    "reproducibility": {"frozen_entities": ["ent:kept", "ent:gone"]},
}
DROPPED = ("act:gone", "ent:gone")


def test_dropped_records_go_and_references_to_them_are_pruned_and_listed() -> None:
    view, pruned, mentions = release.drop_and_prune(MANIFEST, DROPPED)
    assert [a["activity_id"] for a in view["activities"]] == ["act:kept"]
    assert [e["entity_id"] for e in view["entities"]] == ["ent:kept", "ent:out"]
    assert view["activities"][0]["used"] == ["ent:kept"]
    assert view["gaps"][0]["affected_activities"] == ["act:kept"]
    assert view["reproducibility"]["frozen_entities"] == ["ent:kept"]
    assert sorted((p["record"], p["field"], p["removed"]) for p in pruned) == [
        ("act:kept", "used", "ent:gone"),
        ("gap:kept", "affected_activities", "act:gone"),
        ("reproducibility", "reproducibility.frozen_entities", "ent:gone"),
    ]
    # prose that names a dropped record stays as written, and is listed
    assert view["entities"][1]["description"] == "made after ent:gone"
    assert mentions == [{"record": "ent:out", "field": "description", "names": ["ent:gone"]}]
    assert MANIFEST["activities"][0]["used"] == ["ent:kept", "ent:gone"], "the input is not changed"


def test_a_kept_record_whose_list_is_emptied_is_refused() -> None:
    """#1754: pruning must not leave a kept record with an empty reference list."""
    manifest = copy.deepcopy(MANIFEST)
    manifest["gaps"][0]["affected_activities"] = ["act:gone"]
    with pytest.raises(ValueError, match=r"gap:kept affected_activities holds only dropped IDs.*#1754"):
        release.drop_and_prune(manifest, DROPPED)


def test_a_list_that_was_empty_before_is_not_refused() -> None:
    manifest = copy.deepcopy(MANIFEST)
    manifest["gaps"][0]["affected_entities"] = []
    view, _, _ = release.drop_and_prune(manifest, DROPPED)
    assert view["gaps"][0]["affected_entities"] == []


def test_a_kept_record_that_depends_on_a_dropped_one_is_refused() -> None:
    manifest = copy.deepcopy(MANIFEST)
    manifest["entities"][2]["generated_by"] = "act:gone"
    with pytest.raises(ValueError, match="ent:out generated_by is a dropped ID"):
        release.drop_and_prune(manifest, DROPPED)


def test_a_dropped_id_that_the_manifest_does_not_have_is_refused() -> None:
    with pytest.raises(ValueError, match=r"absent from the manifest.*ent:never"):
        release.drop_and_prune(MANIFEST, (*DROPPED, "ent:never"))


def test_the_summary_is_recomputed_and_a_missing_kept_record_is_refused() -> None:
    records = {"dropped_records": {name: {} for name in DROPPED}, "kept_art_records": ["act:kept"]}
    view, done = release.release_view(MANIFEST, records)
    assert done["dropped_records"] == list(DROPPED) and done["art_records_kept"] == ["act:kept"]
    assert "act:gone" not in json.dumps(view["activities"])
    records["kept_art_records"] = ["act:absent"]
    with pytest.raises(ValueError, match=r"kept ART records absent.*act:absent"):
        release.release_view(MANIFEST, records)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"dropped_records": {}}, "names no dropped record"),
        ({"dropped_records": {"ent:x": {"decision": "#1", "decided": "2026-11-25"}}}, "needs a decision, its date and a reason"),
        (
            {
                "dropped_records": {"ent:x": {"decision": "#1", "decided": "2026-11-25", "reason": "r"}},
                "kept_art_records": ["ent:x"],
            },
            "both dropped and kept",
        ),
    ],
)
def test_a_malformed_list_is_refused(tmp_path: Path, change: dict[str, Any], message: str) -> None:
    target = tmp_path / release.RECORDS
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"schema_version": 1, **change}), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        release.load_records(tmp_path)


def test_the_tracked_list_drops_the_earlier_art_run_and_keeps_the_590_run() -> None:
    records = release.load_records()
    dropped = list(records["dropped_records"])
    assert dropped == [
        "ent:r2_art_index",
        "ent:r2_art_model",
        "ent:r2_art_recommendations",
        "ent:r2_art_train_metrics",
        "claim:r2_art_narrowing",
        "claim:r2_auc_proxy_caveat",
        "claim:r2_no_gain_over_record",
        "act:r2_art_run",
        "ent:r2_art_cv_metrics",
        "gap:r2_art_artifacts_external",
    ]
    assert records["kept_art_records"] == [
        "agent:art",
        "act:r2_art_590_run",
        "ent:r2_art_590_training_table",
        "ent:r2_art_590_cv_metrics",
        "gap:r2_art_590_run_not_held",
        "env:art_external_2026_06",
    ]
    for identifier in ("act:r2_art_run", "ent:r2_art_cv_metrics", "gap:r2_art_artifacts_external"):
        assert records["dropped_records"][identifier]["decision"] == "#1805"


def test_the_view_of_the_built_round2_manifest() -> None:
    """In the development repository the build holds every record and the view drops ten.
    In the public tree the shipped builder is already stripped: there is nothing to drop."""
    from microgrowagents.provenance import builder

    built = json.loads(json.dumps(builder.build_round2(builder.build_round1(builder.build_round0())), default=str))
    if declared_manifest() is not None:
        with pytest.raises(ValueError, match="absent from the manifest"):
            release.release_view(built)
        return
    view, done = release.release_view(built)
    text = json.dumps(view)
    for identifier in done["dropped_records"]:
        assert f'"{identifier}"' not in text, identifier
    assert sorted((p["record"], p["field"], p["removed"]) for p in done["pruned_references"]) == [
        ("act:r2_held_out_benchmark", "used", "ent:r2_art_train_metrics"),
        ("gap:methanol_ceiling_scope_unknown", "affected_activities", "act:r2_art_run"),
        ("gap:metric_heterogeneity_across_layers", "affected_activities", "act:r2_art_run"),
        ("reproducibility", "reproducibility.boundary_activities", "act:r2_art_run"),
        *[
            ("reproducibility", "reproducibility.frozen_entities", name)
            for name in (
                "ent:r2_art_cv_metrics",
                "ent:r2_art_index",
                "ent:r2_art_model",
                "ent:r2_art_recommendations",
                "ent:r2_art_train_metrics",
            )
        ],
    ]
    assert done["free_text_mentions_kept"] == []
    assert len(view["activities"]) == len(built["activities"]) - 1
    assert len(view["gaps"]) == len(built["gaps"]) - 1
    assert view["reproducibility"]["total_activities"] == len(view["activities"])
