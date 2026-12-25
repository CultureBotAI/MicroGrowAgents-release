"""#1787: the terms the person who ran ART stated on 2026-11-30, and the run files they released.

The bench operator, who also ran ART's 590 nm run (agent:expert_naseem), answered the
owner's terms request on 2026-11-30. The answer is recorded as their statements in
`provenance/deposit/operator_terms_2026-11-30.json`. Five of the run's files are tracked
under `provenance/art_590_run/`, byte for byte. The local change to ART is left out at
their request, and what it changed is recorded in their words.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FOLDER = REPO / "provenance/art_590_run"
RECORD = REPO / "provenance/deposit/operator_terms_2026-11-30.json"
#: The current deposit candidate, as the release-scope registry names it. It ships in the
#: public tree, so the comparison below runs there too (#1862, finding 2).
REGISTRY = REPO / "provenance/deposit/release_scope_2026-11-16.json"
CANDIDATE = REPO / json.loads(REGISTRY.read_text(encoding="utf-8"))["deposit_candidate"]["current"]
RELEASED = {
    "config_used.json",
    "state.json",
    "excluded_wells.csv",
    "environment_freeze.txt",
    "DECISION_RECORD.md",
}
PATCH = "art_src_local_patch.diff"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _record() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def _group(record: dict, name: str) -> dict:
    (found,) = [g for g in record["covered"] if g["group"] == name]
    return found


def _inherited(record: dict, name: str) -> dict:
    (found,) = [g for g in record["inherited"] if g["group"] == name]
    return found


def _frozen_pins() -> dict[str, str]:
    """Path to SHA-256 for every entity the frozen baseline pins."""
    pins: dict[str, str] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("path"), str) and isinstance(node.get("sha256"), str):
                pins[node["path"]] = node["sha256"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads((REPO / "frozen_baseline.json").read_text()))
    return pins


def test_the_folder_holds_the_released_files_and_their_pins() -> None:
    sources = json.loads((FOLDER / "sources.json").read_text())
    assert {p.name for p in FOLDER.iterdir()} == RELEASED | {"sources.json", "README.md"}
    assert set(sources["files"]) == RELEASED
    for name, pin in sources["files"].items():
        path = FOLDER / name
        assert pin["sha256"] == _sha256(path), name
        assert pin["size_bytes"] == path.stat().st_size, name
        assert pin["origin"] and pin["what"], name
    assert sources["licence"]["terms"] == "CC BY 4.0"
    assert sources["licence"]["stated_on"] == "2026-11-30"
    assert sources["licence"]["record"] == "provenance/deposit/operator_terms_2026-11-30.json"
    assert PATCH in sources["left_out"]


NAMED_ART_FILES = {
    PATCH,
    "ART_590nm_dbtl3_run.zip",
    "art.cpkl",
    "art_exploitation.cpkl",
    "art_exploration.cpkl",
}


def test_no_named_art_file_is_tracked() -> None:
    """#1853: none of the ART files the operator named is tracked here (the 590 nm model
    objects may go to the deposit only, #1852)."""
    assert not list(FOLDER.glob("*.diff"))
    tracked = subprocess.run(
        ["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True, check=False
    ).stdout
    if not tracked:
        pytest.skip("not a git checkout; the folder check above has run")
    paths = tracked.splitlines()
    assert not {Path(p).name for p in paths} & NAMED_ART_FILES
    assert not [p for p in paths if "/checkpoints/" in f"/{p}"]


def test_the_record_gives_the_terms_as_the_operators_statements() -> None:
    record = _record()
    assert record["stated_by"].startswith("agent:expert_naseem")
    assert record["stated_on"] == "2026-11-30"
    assert "held outside this repository" in record["route"]
    assert record["licence"] == "CC BY 4.0"
    # #1846: a second reply the same day (US Pacific) covers the two Round-1 workbooks
    assert record["schema_version"] == 2
    assert set(record["replies"]) == {"first", "second"}
    assert record["replies"]["second"]["sent_utc"].startswith("2026-12-01T00:05")
    assert {g["group"] for g in record["covered"]} == {
        "round2_delivered_collection",
        "round1_results",
        "art_590_tables",
        "art_590_run",
        "round1_data",
    }
    assert all(g["basis"] == "stated by the operator" for g in record["covered"])
    replies = {g["group"]: g["reply"] for g in record["covered"]}
    assert replies["round1_data"] == "second"
    # #1853: the "already agreed" premise is the owner's, and this repository's own check
    # of the arsenazo workbook is labelled as such
    workbooks = _group(record, "round1_data")
    assert "already agreed" in workbooks["note"] and "does not dispute" in workbooks["note"]
    assert "2026-11-04" in workbooks["checked_here"] and "dbtl0" in workbooks["checked_here"]
    assert "identical" not in workbooks["what"]
    assert {r for g, r in replies.items() if g != "round1_data"} == {"first"}
    sizes = {g["group"]: len(g["files"]) for g in record["covered"]}
    assert sizes == {
        "round2_delivered_collection": 4,
        "round1_results": 5,
        "art_590_tables": 2,
        "art_590_run": 5,
        "round1_data": 2,
    }
    # nothing in the record identifies the message or the person beyond the agent record
    text = json.dumps(record)
    assert not re.findall(r"[\w.+-]+@[\w-]+\.\w+", text), "an address"


def test_tracked_files_in_the_record_match_their_bytes() -> None:
    record = _record()
    for name in ("art_590_tables", "art_590_run"):
        for entry in _group(record, name)["files"]:
            path = REPO / entry["repository_path"]
            assert entry["sha256"] == _sha256(path), entry["repository_path"]
            assert entry["size_bytes"] == path.stat().st_size, entry["repository_path"]
    run = {Path(e["repository_path"]).name for e in _group(record, "art_590_run")["files"]}
    assert run == RELEASED


def test_deposit_members_in_the_record_are_the_current_candidates() -> None:
    """The record's files are the current candidate's, with the same bytes (no skip: it ships)."""
    record = _record()
    items = json.loads(CANDIDATE.read_text())["payload_items"]
    for name, profile in (
        ("round2_delivered_collection", "round2_delivered_collection"),
        ("round1_results", "round1_results"),
    ):
        expected = {
            (i["repository_path"], i["sha256"])
            for i in items
            if i["terms_profile"] == profile or i["group"] == profile
        }
        recorded = {(e["repository_path"], e["sha256"]) for e in _group(record, name)["files"]}
        assert recorded == expected, name
    inherited = {
        (i["repository_path"], i["sha256"])
        for i in items
        if any("#1411" in str(o) or "#1572" in str(o) for o in i.get("open_items", []))
    }
    recorded = {
        (e["repository_path"], e["sha256"]) for e in _inherited(record, "cited_results")["files"]
    }
    assert recorded == inherited


def test_the_round1_identities_are_the_frozen_pins() -> None:
    """#1846: the two delivered workbooks (stated) and the three growth plate tables
    extracted from the first (inferred) carry the identities the frozen baseline pins.
    The three Nd plate tables extracted from the arsenazo workbook are pinned nowhere
    yet; the record says so. frozen_baseline.json ships with the public tree, so this
    runs there too."""
    record = _record()
    pins = _frozen_pins()
    workbooks = _group(record, "round1_data")["files"]
    plates = _inherited(record, "round1_plate_tables")
    growth = [e for e in plates["files"] if "_long__results/" in e["repository_path"]]
    nd = [e for e in plates["files"] if "_long__results_asezuran/" in e["repository_path"]]
    assert len(growth) == 3 and len(nd) == 3 and len(plates["files"]) == 6
    for entry in workbooks + growth:
        assert pins[entry["repository_path"]] == entry["sha256"], entry["repository_path"]
    for entry in nd:
        assert entry["repository_path"] not in pins, entry["repository_path"]
        assert len(entry["sha256"]) == 64
    assert all(e["size_bytes"] > 0 for e in workbooks + plates["files"])
    assert {Path(e["repository_path"]).name for e in workbooks} == {
        "BER_CMM_results_v1.xlsx",
        "plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx",
    }
    for group in (growth, nd):
        assert {Path(e["repository_path"]).name for e in group} == {
            "plate1.tsv",
            "plate2.tsv",
            "plate3.tsv",
        }
    assert "not pinned" in plates["notes"] and "OD600_t" in plates["notes"]


def test_what_is_inferred_left_out_or_still_open_is_said() -> None:
    record = _record()
    assert {g["group"] for g in record["inherited"]} == {"cited_results", "round1_plate_tables"}
    assert all(g["basis"].startswith("inference") for g in record["inherited"])
    assert len(_inherited(record, "cited_results")["files"]) == 10
    assert "owner's decision" in _inherited(record, "round1_plate_tables")["basis"]
    excluded, archive = record["excluded"]
    assert excluded["file"] == PATCH and excluded["reply"] == "first"
    assert "non-commercial academic licence" in excluded["reason_as_stated"]
    assert "patent pending" in excluded["reason_as_stated"]
    assert excluded["described_instead"].startswith("The run used ART commit ac26b2a")
    assert "does not affect model fitting or cross-validation" in excluded["described_instead"]
    # #1853: the archive is excluded only "as it is", in the operator's words
    assert archive["file"] == "ART_590nm_dbtl3_run.zip" and archive["reply"] == "second"
    assert "don't deposit that zip as it is" in archive["reason_as_stated"]
    round1, attribution = record["not_covered"]
    assert "Round-1 (DBTL0) data" in round1["what"] and "#1846" in round1["why"]
    assert "round1_data" in round1["superseded"]
    assert attribution["what"] == "Attribution text" and "#1411" in attribution["why"]
    assert "either request" in attribution["why"] and "superseded" not in attribution
    # #1846: the ART files, named in the second reply, in its own two tiers
    assert "unresolved" not in record
    art = record["art_files"]
    # #1853: the first reply's sentence verbatim
    assert art["first_reply"] == (
        "The folder has some ART files which we may not be able to release; "
        "we will have to remove them."
    )
    second = art["second_reply"]
    cannot, may = second["cannot_be_released"], second["may_also_be_left_out"]
    assert len(cannot) == 2 and any(PATCH in item for item in cannot)
    assert any("ART_590nm_dbtl3_run.zip" in item and "as it is" in item for item in cannot)
    # the model objects sit only in the second tier
    assert not [item for item in cannot if ".cpkl" in item or "checkpoints" in item]
    assert any("art_exploitation.cpkl" in item and "checkpoints/" in item for item in may)
    assert any("740 nm" in item for item in may)
    assert "for the archive, because it holds a copy" in second["reason_given"]
    assert "none is given for the model objects" in second["reason_given"]
    note = art["note"]
    assert "git ls-files" in note and "not checked" in note
    assert "stays shared until submission" in note and "#1439" in note and "#1850" in note
    # owner, 2026-11-30: the three model objects under CC BY 4.0, the checkpoints left out;
    # the licence is the owner's decision, not the operator's statement
    assert "#1852" in note and "under CC BY 4.0" in note
    assert "the operator has stated no terms" in note and "without the checkpoints/ folder" in note


def _check_script():  # noqa: ANN202 - a module loaded from its file
    """The decision-record check, loaded from its file (scripts/adhoc is not a package)."""
    path = REPO / "scripts/adhoc/check_art590_decision_record_20261130.py"
    spec = importlib.util.spec_from_file_location("check_art590_decision_record", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_decision_records_figures_recompute_from_tracked_files() -> None:
    """#1849: the CV, the counts, the settings and the fingerprints, read from the record."""
    check = _check_script()
    said = check.stated((FOLDER / "DECISION_RECORD.md").read_text(encoding="utf-8"))
    assert said["excluded_cv"] == ("40",) and said["far_wells"] == ("12", "15")
    assert said["wells_designs"] == ("288", "69") and said["control_wells"] == ("16",)
    table = REPO / "provenance/art_590_prediction_errors/inputs/art_training_590.csv"
    results = [
        *check.training_checks(table, said),
        *check.excluded_checks(FOLDER / "excluded_wells.csv", said),
        *check.run_file_checks(FOLDER, table, said),
    ]
    assert len(results) == 15
    failing = [r["check"] for r in results if not r["holds"]]
    assert not failing, failing
