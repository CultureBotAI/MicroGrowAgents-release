"""Portable review lineage regression tests: scoped adoption cannot erase gaps."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from microgrowagents.corpus import (
    CorpusError,
    CorpusSelection,
    EvidenceExcluded,
    build_bundle,
    json_bytes,
)


ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT / "provenance/corpus/ingredient_properties"
BASE = FAMILY / "2026-09-17.1"
LATEST = FAMILY / "2026-09-19.1"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_bytes())


def load(directory: Path = LATEST) -> Any:
    raw = (directory / "ledger.json").read_bytes()
    return CorpusSelection(directory, LATEST.name, hashlib.sha256(raw).hexdigest()).load()


def copied_bundle(tmp_path: Path) -> Path:
    current = tmp_path / LATEST.name
    shutil.copytree(LATEST, current)
    (tmp_path / BASE.name).mkdir()
    shutil.copyfile(BASE / "curation.json", tmp_path / BASE.name / "curation.json")
    # The pre-fix producer omitted dependency fields. Seed the proposed fields
    # in copied runtime fixtures so red cases exercise validation, not KeyError.
    ledger = read_json(current / "ledger.json")
    if "review_dependencies" not in ledger:
        ledger["review_dependencies"] = read_json(current / "curation.json")["review_dependencies"]
        ledger["input_sha256"].update(
            {d["path"]: d["sha256"] for d in ledger["review_dependencies"]}
        )
        (current / "ledger.json").write_bytes(json_bytes(ledger))
    return current


def test_amendment_preserves_full_accounting_and_constraints() -> None:
    corpus = load()
    baseline = read_json(BASE / "ledger.json")
    assert len(corpus.rows) == 403
    assert sum(len(r["claims"]) for r in corpus.rows) == 231
    assert sum(bool(r["evidence_gaps"]) for r in corpus.rows) == 387
    assert [r["original"] for r in corpus.rows] == [r["original"] for r in baseline["rows"]]
    assert [r["prior_audit"] for r in corpus.rows] == [r["prior_audit"] for r in baseline["rows"]]
    assert corpus.historical_bytes() == (BASE / "historical.csv").read_bytes()
    revised = [
        r for r, old in zip(corpus.rows, baseline["rows"]) if r["claims"] and not old["claims"]
    ]
    assert len(revised) == 49
    for row in corpus.rows:
        with pytest.raises(EvidenceExcluded, match="constraint"):
            corpus.require(row["row_id"], use="constraint", scope={})
    assert all(c["permitted_uses"] == ["description"] for r in revised for c in r["claims"])
    assert {r["row_id"] for r in baseline["rows"] if r["evidence_gaps"]} - {
        r["row_id"] for r in corpus.rows if r["evidence_gaps"]
    } == {45}
    assert corpus.row(314)["evidence_gaps"]
    for row_id in (29, 50):
        assert corpus.row(row_id)["claims"] == baseline["rows"][row_id - 1]["claims"]
        assert corpus.row(row_id)["evidence_gaps"] == baseline["rows"][row_id - 1]["evidence_gaps"]


def test_followup_dispositions_remain_separate_from_original_support() -> None:
    reviewed = read_json(LATEST / "followup_review.json")["rows"]
    assert len(reviewed) == 77
    assert sum(r["outcome"] == "QUALIFIED" for r in reviewed) == 51
    assert sum(r["outcome"] == "CONTRADICTED" for r in reviewed) == 7
    assert sum(r["outcome"] == "UNSUPPORTED" for r in reviewed) == 3
    assert sum(r["outcome"] == "UNRESOLVED" for r in reviewed) == 16
    corpus = load()
    for record in reviewed:
        assert record["numeric_constraint_admissible"] is False
        assert record["original_claim_fully_supported"] is False
        if record["outcome"] != "QUALIFIED":
            assert corpus.row(record["row_id"])["claims"] == []


@pytest.mark.parametrize("version", ["2026-09-16.1", "2026-09-17.1", "2026-09-19.1"])
def test_all_versioned_views_remain_deterministic(version: str) -> None:
    build_bundle(FAMILY / version, check=True)


@pytest.mark.parametrize("consumer", ["producer", "check", "runtime"])
@pytest.mark.parametrize("defect", ["missing", "changed"])
def test_review_dependency_bytes_fail_closed(tmp_path: Path, consumer: str, defect: str) -> None:
    current = copied_bundle(tmp_path)
    target = current / "followup_review.json"
    if defect == "missing":
        target.unlink()
    else:
        target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(CorpusError, match="review"):
        if consumer == "runtime":
            load(current)
        else:
            build_bundle(current, check=consumer == "check")


@pytest.mark.parametrize("consumer", ["producer", "check", "runtime"])
@pytest.mark.parametrize(
    "defect",
    [
        "record_hash",
        "prior_row",
        "prior_hash",
        "prior_string",
        "followup_string",
        "invalid_json",
        "duplicate_row",
        "missing_row",
        "source_file",
        "source_hash",
        "source_row",
        "nul_path",
        "row_identity",
        "source_identity",
        "missing_prior",
        "missing_followup",
        "missing_source_link",
        "prior_invalid_json",
        "prior_duplicate_row",
        "prior_missing_row",
        "record_shape",
        "source_rows_shape",
        "absolute_path",
        "escape_path",
        "dependency_kind",
        "duplicate_dependency",
        "followup_row",
        "source_membership",
    ],
)
def test_review_record_references_fail_closed(tmp_path: Path, consumer: str, defect: str) -> None:
    """Fresh file hashes must not bless inconsistent row/source review references."""
    current = copied_bundle(tmp_path)
    filename = "ledger.json" if consumer == "runtime" else "curation.json"
    document = read_json(current / filename)
    source_document = read_json(current / "source_records.json")
    sources = document["sources"] if consumer == "runtime" else source_document["sources"]
    row = document["rows"][44]
    source = next(s for s in sources if s["source_id"] == "F20260918_010")
    dependency_path = "followup_review.json"
    if defect == "record_hash":
        row["followup_review"]["record_sha256"] = "0" * 64
    elif defect == "prior_row":
        row["prior_curation_2026_09_17_1"]["row_id"] = 46
    elif defect == "prior_hash":
        row["prior_curation_2026_09_17_1"]["row_sha256"] = "0" * 64
    elif defect == "prior_string":
        row["prior_curation_2026_09_17_1"] = "bad-link"
    elif defect == "followup_string":
        row["followup_review"] = "bad-link"
    elif defect == "followup_row":
        row["followup_review"]["row_id"] = 46
    elif defect == "missing_prior":
        del row["prior_curation_2026_09_17_1"]
    elif defect == "missing_followup":
        del row["followup_review"]
    elif defect == "source_file":
        source["review_record"] = "missing_source_review.json"
    elif defect == "source_hash":
        source["review_file_sha256"] = "0" * 64
    elif defect == "source_row":
        source["followup_rows"] = [32]
    elif defect == "source_rows_shape":
        source["followup_rows"] = "45"
    elif defect == "source_identity":
        source["title"] = "Unrelated title"
    elif defect == "missing_source_link":
        del source["review_record"]
    elif defect in {"nul_path", "absolute_path", "escape_path"}:
        document["review_dependencies"][0]["path"] = {
            "nul_path": "bad\x00path.json",
            "absolute_path": "/etc/passwd",
            "escape_path": "../../outside.json",
        }[defect]
    elif defect == "dependency_kind":
        document["review_dependencies"][0]["kind"] = "unknown"
    elif defect == "duplicate_dependency":
        document["review_dependencies"].append(copy.deepcopy(document["review_dependencies"][0]))
    else:
        if defect.startswith("prior_"):
            dependency_path = "../2026-09-17.1/curation.json"
        review = read_json(current / dependency_path)
        if defect in {"duplicate_row", "prior_duplicate_row"}:
            review["rows"].append(review["rows"][0])
        elif defect in {"missing_row", "prior_missing_row"}:
            review["rows"] = [r for r in review["rows"] if r["row_id"] != 45]
        elif defect == "record_shape":
            review["rows"][0] = "not-a-record"
        elif defect == "row_identity":
            next(r for r in review["rows"] if r["row_id"] == 45)["ingredient"] = "Wrong compound"
        elif defect == "source_membership":
            next(r for r in review["rows"] if r["row_id"] == 45)["sources"][0]["source_id"] = (
                "missing-source"
            )
        raw_review = (
            b"not-json" if defect in {"invalid_json", "prior_invalid_json"} else json_bytes(review)
        )
        (current / dependency_path).write_bytes(raw_review)
        pin = hashlib.sha256(raw_review).hexdigest()
        for dependency in document["review_dependencies"]:
            if dependency["path"] == dependency_path:
                dependency["sha256"] = pin
        for candidate in document["rows"]:
            for key in ("followup_review", "prior_curation_2026_09_17_1"):
                link = candidate.get(key)
                if isinstance(link, dict) and link.get("review_record") == dependency_path:
                    link["review_file_sha256"] = pin
                    record = next(
                        (
                            r
                            for r in review["rows"]
                            if isinstance(r, dict) and r.get("row_id") == candidate["row_id"]
                        ),
                        None,
                    )
                    if record is not None and defect in {"row_identity", "source_membership"}:
                        link["record_sha256"] = hashlib.sha256(json_bytes(record)).hexdigest()
        for candidate in sources:
            if candidate.get("review_record") == dependency_path:
                candidate["review_file_sha256"] = pin
        if consumer == "runtime":
            document["input_sha256"][dependency_path] = pin
    if consumer != "runtime":
        (current / "source_records.json").write_bytes(json_bytes(source_document))
    (current / filename).write_bytes(json_bytes(document))
    with pytest.raises(CorpusError, match="review"):
        if consumer == "runtime":
            load(current)
        else:
            build_bundle(current, check=consumer == "check")


def test_regression_module_is_in_derived_critical_tier() -> None:
    import runpy

    namespace = runpy.run_path(str(ROOT / "scripts/build_critical_tier.py"))
    assert "tests/test_ingredient_corpus_followup.py" in namespace["derive"]()
    assert (
        "tests/test_ingredient_corpus_followup.py"
        in (ROOT / "tests/critical_modules.txt").read_text().splitlines()
    )


@pytest.mark.parametrize("consumer", ["producer", "check", "runtime"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("extent", "primary_full_text"),
        ("locator", "Uninspected full thesis results"),
        ("paraphrase", "The full results establish the originally proposed percentage."),
        ("source_url", "https://example.invalid/uninspected-thesis"),
        ("access_limitation", "Full thesis inspected without an access limitation."),
    ],
)
def test_adopted_evidence_cannot_exceed_row_specific_review(
    tmp_path: Path, consumer: str, field: str, value: str
) -> None:
    """R5 regression: the thesis abstract/PDF-403 review cannot become full text."""
    current = copied_bundle(tmp_path)
    filename = "ledger.json" if consumer == "runtime" else "curation.json"
    document = read_json(current / filename)
    review = next(
        r for r in read_json(current / "followup_review.json")["rows"] if r["row_id"] == 314
    )
    assert "abstract" in review["sources"][0]["extent"]
    assert "403" in review["sources"][0]["extent"]
    document["rows"][313]["claims"][0]["evidence"][0][field] = value
    (current / filename).write_bytes(json_bytes(document))
    with pytest.raises(CorpusError, match="review evidence"):
        if consumer == "runtime":
            load(current)
        else:
            build_bundle(current, check=consumer == "check")


@pytest.mark.parametrize("consumer", ["producer", "check", "runtime"])
def test_malformed_adoption_source_identity_is_a_corpus_error(
    tmp_path: Path, consumer: str
) -> None:
    """Malformed review metadata has the same fail-closed public error contract."""
    current = copied_bundle(tmp_path)
    filename = "ledger.json" if consumer == "runtime" else "curation.json"
    document = read_json(current / filename)
    review = read_json(current / "followup_review.json")
    row = next(r for r in review["rows"] if r["row_id"] == 314)
    row["adoption_evidence"][0]["evidence"]["source_id"] = []
    raw_review = json_bytes(review)
    digest = hashlib.sha256(raw_review).hexdigest()
    (current / "followup_review.json").write_bytes(raw_review)
    for dependency in document["review_dependencies"]:
        if dependency["path"] == "followup_review.json":
            dependency["sha256"] = digest
    for item in document["rows"]:
        if "followup_review" in item:
            item["followup_review"]["review_file_sha256"] = digest
    document["rows"][313]["followup_review"]["record_sha256"] = hashlib.sha256(
        json_bytes(row)
    ).hexdigest()
    source_document = read_json(current / "source_records.json")
    sources = document["sources"] if consumer == "runtime" else source_document["sources"]
    for source in sources:
        if source.get("review_record") == "followup_review.json":
            source["review_file_sha256"] = digest
    if consumer == "runtime":
        document["input_sha256"]["followup_review.json"] = digest
    else:
        (current / "source_records.json").write_bytes(json_bytes(source_document))
    (current / filename).write_bytes(json_bytes(document))
    with pytest.raises(CorpusError, match="review evidence"):
        if consumer == "runtime":
            load(current)
        else:
            build_bundle(current, check=consumer == "check")
