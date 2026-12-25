"""Fail-closed material selection for the retained #1462 notice source inventory."""

from __future__ import annotations

import copy
import importlib.util
from pathlib import Path
from typing import Any

import pytest

SPEC = importlib.util.spec_from_file_location(
    "notice_sources", Path(__file__).parents[1] / "scripts/adhoc/inspect_notice_sources_20261019.py"
)
assert SPEC is not None and SPEC.loader is not None
notice = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(notice)


def skeleton() -> dict[str, Any]:
    """Return two independent source/material pairs and a wheel binding."""
    return {
        "artifacts": [{"id": "wheel", "sha256": "a" * 64}],
        "sources": [{"id": "source", "sha256": "b" * 64}, {"id": "unused"}],
        "materials": [
            {"id": "notice", "source_id": "source", "sha256": "c" * 64},
            {"id": "unused", "source_id": "unused"},
        ],
    }


def selection() -> dict[str, Any]:
    """Model authored applicability without permitting it to replace verified bytes."""
    return {
        "status": "draft",
        "components": [
            {"id": "component", "artifact_ids": ["wheel"], "material_ids": ["notice"]}
        ],
    }


def test_selects_only_referenced_materials_and_sources_without_mutating() -> None:
    raw, semantic = skeleton(), selection()
    before = copy.deepcopy(raw)
    result = notice.select_recipe(raw, semantic)
    assert result["materials"] == [raw["materials"][0]]
    assert result["sources"] == [raw["sources"][0]]
    assert result["artifacts"] == raw["artifacts"]
    assert result["components"] == semantic["components"]
    assert raw == before


def test_recipe_replay_rebinds_mechanical_fields_instead_of_trusting_them() -> None:
    raw = skeleton()
    recipe = notice.select_recipe(raw, selection())
    assert notice.select_recipe(raw, copy.deepcopy(recipe)) == recipe
    recipe["materials"][0] = dict(recipe["materials"][0], sha256="0" * 64)
    with pytest.raises(ValueError, match="differ"):
        notice.select_recipe(raw, recipe)


@pytest.mark.parametrize(
    "problem",
    ["unknown_material", "unknown_artifact", "duplicate_material", "duplicate_component",
     "empty_components", "empty_materials", "replace_verified_fields", "missing_source"],
)
def test_bad_selection_refuses(problem: str) -> None:
    raw, semantic = skeleton(), selection()
    if problem == "unknown_material":
        semantic["components"][0]["material_ids"] = ["unknown"]
    elif problem == "unknown_artifact":
        semantic["components"][0]["artifact_ids"] = ["unknown"]
    elif problem == "duplicate_material":
        raw["materials"].append(raw["materials"][0].copy())
    elif problem == "duplicate_component":
        semantic["components"].append(semantic["components"][0].copy())
    elif problem == "empty_components":
        semantic["components"] = []
    elif problem == "empty_materials":
        semantic["components"][0]["material_ids"] = []
    elif problem == "replace_verified_fields":
        semantic["materials"] = []
    elif problem == "missing_source":
        raw["materials"][0]["source_id"] = "missing"
    with pytest.raises(ValueError):
        notice.select_recipe(raw, semantic)


def test_literal_excerpt_retains_original_crlf_and_non_utf8(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = b"/* grant \xa9\r\nretained */\r\ncode follows\n"
    monkeypatch.setitem(notice.EXCERPTS, ("fixture", "header.h"), [(1, 2, "test")])
    record = notice.member_record("fixture", "source/header.h", raw, True)
    excerpt = record["excerpts"][0]
    assert excerpt["sha256"] == notice.digest(b"/* grant \xa9\r\nretained */\r\n")
    assert excerpt["byte_offset_end_exclusive"] == len(b"/* grant \xa9\r\nretained */\r\n")


def test_ftl_name_does_not_classify_freetype_code_as_license() -> None:
    assert notice.NOTICE_NAME.match("FTL.TXT")
    assert not notice.NOTICE_NAME.match("ftlist.h")


def test_local_record_requires_independent_pinned_hash(tmp_path: Path) -> None:
    path = tmp_path / notice.POSTGRESQL_RECORD
    path.parent.mkdir(parents=True)
    path.write_bytes(b"substituted notice")
    with pytest.raises(ValueError, match="hash mismatch"):
        notice.inspect_postgresql_record(tmp_path)
