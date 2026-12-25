"""#1411/#1702/#1703: a newer candidate can be staged from an earlier verified stage, through its renames."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import build_source_map_from_stage_20261119 as source_map
from scripts.adhoc import stage_deposit_candidate_1411 as staging

COMMIT = "a" * 40
OLD_KG, NEW_KG, RECS = "data/kg/old/edges.tsv", "data/kg/historical/edges.tsv", "outputs/recs.csv"
PAYLOADS = {OLD_KG: b"a\tb\n", RECS: b"x,1\n"}


def _write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n")


def _candidate(path: Path, schema: int, names: dict[str, bytes], renamed: list[dict] | None = None) -> None:
    items = [{"repository_path": name, "deposit_path": "repository_files/" + name,
              "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}
             for name, data in names.items()]
    value = {"schema_version": schema, "candidate_id": path.stem, "source_commit": COMMIT,
             "payload_items": items, "excluded_originals": [],
             "totals": {"file_count": len(items), "uncompressed_size_bytes": sum(map(len, names.values()))}}
    if renamed is not None:
        value["renamed_from_previous"] = renamed
    _write(path, value)


@pytest.fixture
def earlier(tmp_path: Path) -> dict:
    """A real earlier stage built by the helper; one original source is then removed."""
    sources = tmp_path / "clone"
    for name, data in PAYLOADS.items():
        (sources / name).parent.mkdir(parents=True, exist_ok=True)
        (sources / name).write_bytes(data)
    candidate = tmp_path / "fixture-earlier-record.json"
    _candidate(candidate, 1, PAYLOADS)
    mapping = tmp_path / "earlier-map.json"
    _write(mapping, {"schema_version": 1, "candidate_sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
                     "files": {name: {"root": str(sources), "relative_path": name, "source_commit": COMMIT,
                                      "ownership_evidence": "fixture audit"} for name in PAYLOADS}})
    stage = tmp_path / "earlier-stage"
    assert staging.stage(candidate, mapping, stage, tmp_path / "r.json", code_commit=COMMIT)["complete"]
    (sources / OLD_KG).unlink()
    report = tmp_path / "verify.json"
    _write(report, {"candidate_count": 2, "verified_count": 2,
                    "total_bytes": sum(map(len, PAYLOADS.values())), "problems": {}, "clear": True})
    return {"map": mapping, "stage": stage, "tmp": tmp_path, "report": report}


def _newer(earlier: dict, rename: bool = True, rename_sha: str | None = None) -> Path:
    names = dict(PAYLOADS)
    names[NEW_KG] = names.pop(OLD_KG)
    rows = [{"before": {"repository_path": OLD_KG}, "after": {"repository_path": NEW_KG},
             "sha256": rename_sha or hashlib.sha256(PAYLOADS[OLD_KG]).hexdigest()}]
    newer = earlier["tmp"] / "newer.json"
    _candidate(newer, 2, names, rows if rename else [])
    return newer


def _build(earlier: dict, newer: Path) -> dict:
    return source_map.build(newer, earlier["map"], earlier["stage"], earlier["report"])


def test_newer_candidate_stages_from_the_earlier_stage_through_its_rename(earlier):
    newer = _newer(earlier)
    output = earlier["tmp"] / "newer-map.json"
    assert source_map.main(["--candidate", str(newer), "--previous-map", str(earlier["map"]),
                            "--previous-stage", str(earlier["stage"]), "--verify-report", str(earlier["report"]),
                            "--output", str(output)]) == 0
    files = json.loads(output.read_text())["files"]
    kg, recs = files[NEW_KG], files[RECS]
    assert kg["relative_path"] == "repository_files/" + OLD_KG
    assert kg["source_commit"] == COMMIT
    report_sha = hashlib.sha256(earlier["report"].read_bytes()).hexdigest()
    for entry in (kg, recs):
        evidence = entry["ownership_evidence"]
        assert "stage built for fixture-earlier-record" in evidence
        assert "verified clear 2/2" in evidence and report_sha in evidence
        assert evidence.endswith("Earlier evidence: fixture audit")
    assert "(no longer present when this map was built)" in kg["ownership_evidence"]
    assert "(still present when this map was built)" in recs["ownership_evidence"]
    result = staging.stage(newer, output, earlier["tmp"] / "newer-stage", earlier["tmp"] / "n.json",
                           code_commit=COMMIT)
    assert result["complete"] is True
    staged = earlier["tmp"] / "newer-stage" / "repository_files" / NEW_KG
    assert staged.read_bytes() == PAYLOADS[OLD_KG]


def test_existing_output_is_refused(earlier):
    output = earlier["tmp"] / "taken.json"
    output.write_text("{}")
    with pytest.raises(FileExistsError):
        source_map.main(["--candidate", str(_newer(earlier)), "--previous-map", str(earlier["map"]),
                         "--previous-stage", str(earlier["stage"]), "--verify-report", str(earlier["report"]),
                         "--output", str(output)])
    assert output.read_text() == "{}"


@pytest.mark.parametrize("kind", ["size", "symlink", "missing"])
def test_unusable_staged_copy_is_refused(earlier, kind):
    staged = earlier["stage"] / "repository_files" / RECS
    staged.chmod(0o644)
    if kind == "size":
        staged.write_bytes(b"changed length\n")
        match = "bytes"
    elif kind == "symlink":
        twin = earlier["tmp"] / "twin.csv"
        twin.write_bytes(PAYLOADS[RECS])
        staged.unlink()
        staged.symlink_to(twin)
        match = "not a regular file"
    else:
        staged.unlink()
        match = "missing"
    with pytest.raises(ValueError, match=match):
        _build(earlier, _newer(earlier))


def test_member_without_an_earlier_entry_is_refused(earlier):
    with pytest.raises(ValueError, match="no entry"):
        _build(earlier, _newer(earlier, rename=False))


def test_rename_with_a_different_hash_is_refused(earlier):
    with pytest.raises(ValueError, match="rename"):
        _build(earlier, _newer(earlier, rename_sha="0" * 64))


def test_map_the_stage_is_not_bound_to_is_refused(earlier):
    earlier["map"].write_text(earlier["map"].read_text() + "\n")
    with pytest.raises(ValueError, match="bound to"):
        _build(earlier, _newer(earlier))


@pytest.mark.parametrize("change", [{"clear": False}, {"verified_count": 1}, {"candidate_count": 3},
                                    {"total_bytes": 1}])
def test_report_that_does_not_clear_these_bytes_is_refused(earlier, change):
    report = json.loads(earlier["report"].read_text())
    report.update(change)
    _write(earlier["report"], report)
    with pytest.raises(ValueError, match="verification"):
        _build(earlier, _newer(earlier))
