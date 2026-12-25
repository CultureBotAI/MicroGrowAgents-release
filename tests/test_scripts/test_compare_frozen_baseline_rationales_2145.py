"""The frozen-baseline rationale comparison separates drift from missing pins (#2152, #2153, #2155).

scripts/adhoc/compare_frozen_baseline_rationales_20261213.py serves #2145 and #2146. These
tests use synthetic records, so they need no built manifests.
"""

from __future__ import annotations

from pathlib import Path

from scripts.adhoc import compare_frozen_baseline_rationales_20261213 as helper


def _row(eid: str, rnd: str, rationale: str) -> dict:
    return {"entity_id": eid, "path": f"data/{eid}", "round": rnd, "freeze_rationale": rationale}


def test_every_manifest_row_is_compared_when_rounds_share_an_id() -> None:
    """A shared id whose round-1 row drifts is reported even if round 2's matches (#2152)."""
    baseline = {"ent:shared": {"freeze_rationale": "old"}}
    rows = [_row("ent:shared", "round1", "new"), _row("ent:shared", "round2", "old")]
    result = helper.classify(baseline, rows)
    assert result["drift"] == [("ent:shared", "round1", "old", "new")]


def test_one_sided_entities_are_not_counted_as_drift() -> None:
    """A manifest-only id needs a pin, and a baseline-only id is reported even without a rationale (#2153)."""
    baseline = {"ent:dropped": {"path": "data/x"}, "ent:same": {"freeze_rationale": "t"}}
    rows = [_row("ent:new", "round2", "t"), _row("ent:same", "round1", "t")]
    result = helper.classify(baseline, rows)
    assert result["drift"] == []
    assert result["only_in_manifests"] == [("ent:new", "round2")]
    assert result["only_in_baseline"] == ["ent:dropped"]


def test_a_missing_manifest_exits_2_not_1(tmp_path: Path) -> None:
    """Exit 1 means drift was found; an audit that could not run exits 2 (#2155)."""
    assert helper.main(manifest_dir=tmp_path) == 2


def _write_manifests(tmp_path: Path, entities_by_round: dict[str, list[dict]]) -> Path:
    import yaml
    from verify_frozen_baseline import ROUNDS

    for rnd in ROUNDS:
        (tmp_path / f"{rnd}_manifest.yaml").write_text(
            yaml.safe_dump({"entities": entities_by_round.get(rnd, [])})
        )
    return tmp_path


def test_a_malformed_manifest_exits_2(tmp_path: Path) -> None:
    """A manifest that does not parse means nothing was compared (#2171)."""
    manifests = _write_manifests(tmp_path, {})
    (manifests / "round1_manifest.yaml").write_text("entities: [\n")
    assert helper.main(manifest_dir=manifests) == 2


def test_main_reports_each_round_and_counts_ids(tmp_path: Path, capsys) -> None:
    """End to end: a shared id drifting in two rounds prints twice and counts once (#2173)."""
    import json

    baseline = tmp_path / "frozen_baseline.json"
    baseline.write_text(json.dumps({"entities": {"ent:shared": {"freeze_rationale": "old"}}}))
    row = {"entity_id": "ent:shared", "path": "data/x", "frozen": True}
    manifest_dir = tmp_path / "manifests"
    manifest_dir.mkdir()
    manifests = _write_manifests(
        manifest_dir,
        {"round1": [dict(row, freeze_rationale="new")], "round2": [dict(row, freeze_rationale="newer")]},
    )
    assert helper.main(manifest_dir=manifests, baseline_path=baseline) == 1
    out = capsys.readouterr().out
    assert "ent:shared (round1)" in out and "ent:shared (round2)" in out
    assert out.strip().splitlines()[-1].startswith("1 of 1 baselined entities")


def test_an_unreadable_baseline_exits_2(tmp_path: Path) -> None:
    """The baseline is an input too; a malformed one means nothing was compared (#2171)."""
    manifests = _write_manifests(tmp_path, {})
    baseline = tmp_path / "frozen_baseline.json"
    baseline.write_text("{")
    assert helper.main(manifest_dir=manifests, baseline_path=baseline) == 2
