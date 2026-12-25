"""#1842: the KG edge files are deposited as copies without their stray carriage returns.

The owner decided on 2026-12-01 that the next dated candidate carries cleaned copies of the two
edge files and records the identity of each original and each copy. The producer removes only
a carriage return that sits inside a line directly before a TAB, which is where #1842 found
them (the header and every Rhea edge row), and refuses anything else: a line ending in a
carriage return, two in one line, a count that is not the expected one, or a source whose
SHA-256 is not the pinned one.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import clean_kg_edge_carriage_returns_1842 as clean

HEADER = b"subject\tpredicate\tobject\tagent_type\tagent_type\r\tknowledge_level\n"
ROWS = (
    b"A\tbiolink:related_to\tB\tmanual_agent\tmanual_agent\tknowledge_assertion\n",
    b"R1\tRO:0002233\tCHEBI:1\tauto\tautomated_agent\r\tlogical_entailment\n",
    b"R2\tRO:0002234\tCHEBI:2\tauto\tautomated_agent\r\tlogical_entailment\n",
)


def _write(path: Path, data: bytes) -> str:
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _run(tmp_path: Path, data: bytes, expect_rows: int, **overrides: str) -> int:
    digest = _write(tmp_path / "edges.tsv", data)
    argv = [
        "--root",
        str(tmp_path),
        "--source",
        "edges.tsv",
        "--expect-sha256",
        overrides.get("sha", digest),
        "--expect-rows",
        str(expect_rows),
        "--output",
        "out/edges.cleaned.tsv",
        "--record",
        "out/record.json",
    ]
    return clean.main(argv)


def test_it_removes_exactly_the_stray_carriage_returns(tmp_path: Path) -> None:
    data = HEADER + b"".join(ROWS)
    assert _run(tmp_path, data, expect_rows=2) == 0
    cleaned = (tmp_path / "out" / "edges.cleaned.tsv").read_bytes()
    assert cleaned == data.replace(b"\r\t", b"\t")
    assert b"\r" not in cleaned and cleaned.count(b"\n") == data.count(b"\n")
    record = json.loads((tmp_path / "out" / "record.json").read_text())
    # paths are kept relative to the root, so the record holds no home path
    assert record["source"]["path"] == "edges.tsv"
    assert record["copy"]["path"] == "out/edges.cleaned.tsv"
    assert record["source"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert record["source"]["size_bytes"] == len(data)
    assert record["copy"]["sha256"] == hashlib.sha256(cleaned).hexdigest()
    assert record["copy"]["size_bytes"] == len(cleaned) == len(data) - 3
    assert record["counts"] == {
        "lines": 4,
        "header_carriage_returns": 1,
        "data_rows_with_a_carriage_return": 2,
        "carriage_returns_removed": 3,
    }


@pytest.mark.parametrize(
    ("data", "expect_rows", "why"),
    [
        (HEADER + ROWS[1].replace(b"\r\t", b"\t\r"), 1, "not directly before a TAB"),
        (HEADER + b"A\tB\tC\tx\ty\tz\r\n", 0, "a line ending in a carriage return"),
        (HEADER + b"A\tB\tC\tx\r\ty\r\tz\n", 1, "two in one line"),
        (HEADER + ROWS[1], 2, "count differs"),
        (HEADER.replace(b"\r\t", b"\t") + ROWS[1], 1, "header"),
    ],
)
def test_it_refuses_what_issue_1842_did_not_find(
    tmp_path: Path, data: bytes, expect_rows: int, why: str
) -> None:
    assert _run(tmp_path, data, expect_rows=expect_rows) == 1, why
    assert not (tmp_path / "out" / "edges.cleaned.tsv").exists(), "nothing is written"
    assert not (tmp_path / "out" / "record.json").exists()


def test_it_refuses_a_source_that_is_not_the_pinned_one(tmp_path: Path) -> None:
    assert _run(tmp_path, HEADER + b"".join(ROWS), expect_rows=2, sha="0" * 64) == 1
    assert not (tmp_path / "out").exists()


def test_it_refuses_a_path_outside_the_root(tmp_path: Path) -> None:
    _write(tmp_path / "edges.tsv", HEADER)
    argv = [
        "--root",
        str(tmp_path / "sub"),
        "--source",
        "../edges.tsv",
        "--expect-sha256",
        "0" * 64,
        "--expect-rows",
        "0",
        "--output",
        "o.tsv",
        "--record",
        "r.json",
    ]
    assert clean.main(argv) == 1


def test_it_never_overwrites(tmp_path: Path) -> None:
    data = HEADER + b"".join(ROWS)
    assert _run(tmp_path, data, expect_rows=2) == 0
    assert _run(tmp_path, data, expect_rows=2) == 1


def test_a_partial_file_it_did_not_write_is_refused_and_kept(tmp_path: Path) -> None:
    """#1862, finding 6: the refusal must not delete a file another run left behind."""
    (tmp_path / "out").mkdir()
    left = tmp_path / "out" / "edges.cleaned.tsv.partial"
    left.write_bytes(b"someone else's bytes")
    assert _run(tmp_path, HEADER + b"".join(ROWS), expect_rows=2) == 1
    assert left.read_bytes() == b"someone else's bytes"
    assert not (tmp_path / "out" / "edges.cleaned.tsv").exists()


REPO = Path(__file__).resolve().parents[2]
RECORDS = REPO / "provenance/deposit/kg_edges_cleaned_2026-12-01"


@pytest.mark.parametrize(
    ("name", "source", "rows"),
    [
        ("merged-kg_edges.json", "data/raw/kg_microbe_core/merged-kg_edges.tsv", 190505),
        (
            "historical_merged-kg_edges.json",
            "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv",
            425974,
        ),
    ],
)
def test_the_tracked_records_name_the_pinned_originals(name: str, source: str, rows: int) -> None:
    """Each record pairs KG-Microbe's original, as pinned, with its copy (#1842's counts)."""
    record = json.loads((RECORDS / name).read_text(encoding="utf-8"))
    pins = json.loads((REPO / "kg_artifacts_manifest.json").read_text(encoding="utf-8"))
    pin = pins["checksums"][source]
    assert record["source"] == {
        "path": source,
        "sha256": pin["sha256"],
        "size_bytes": pin["size_bytes"],
    }
    assert record["counts"]["data_rows_with_a_carriage_return"] == rows
    assert record["counts"]["header_carriage_returns"] == 1
    removed = record["counts"]["carriage_returns_removed"]
    assert removed == rows + 1
    assert record["copy"]["size_bytes"] == pin["size_bytes"] - removed
    assert record["copy"]["path"] == source.replace("data/raw/", "data/cleaned/").replace(
        ".tsv", ".cleaned.tsv"
    )
    assert (record["generator"], record["rule"]) == (clean.GENERATOR, clean.RULE)
