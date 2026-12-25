"""Source-selection evidence parsing for #1457, without running CMake."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest


def helper():
    path = Path(__file__).resolve().parents[1] / "scripts/adhoc"
    sys.path.insert(0, str(path))
    try:
        spec = importlib.util.spec_from_file_location("optional_cpp_ledgers", path / "build_optional_cpp_source_ledgers_20261019.py")
        assert spec is not None and spec.loader is not None
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result
    finally:
        sys.path.remove(str(path))


def test_literal_source_list_is_not_an_executed_build_claim():
    result = helper().cmake_source_list("set(hipo_sources\n hipo/a.cpp # first\n hipo/b.cpp\n)\n", "hipo_sources")
    assert result == ["hipo/a.cpp", "hipo/b.cpp"]


@pytest.mark.parametrize("text", ["set(hipo_sources ${OTHER})", "set(hipo_sources a.cpp)\nset(hipo_sources b.cpp)", "set(hipo_sources)"])
def test_source_list_refuses_unresolved_or_ambiguous_recipe(text):
    with pytest.raises(ValueError):
        helper().cmake_source_list(text, "hipo_sources")


def test_highspy_retains_pdqsort_source_grant_and_bounded_selection():
    """#1471: the core MIT summary must not hide pdqsort's own Zlib grant."""
    root = Path(__file__).resolve().parents[1]
    ledger = json.loads((root / "provenance/license_audit/20261019/incorporation/highspy.json").read_text())
    component = next(row for row in ledger["components"] if row["name"] == "pdqsort")
    assert component["terms"] == "Zlib"
    assert component["exact_historical_incorporation_asserted"] is False
    assert component["notice_evidence"] == [{
        "member": "extern/pdqsort/license.txt",
        "sha256": "323fc18e35fcf058d69d684022ef844f206cb8fefb2bac1298fa1767e0b9ae38",
        "bytes": 874,
    }]
    assert {item["member"] for item in component["source_evidence"]} == {
        "extern/pdqsort/pdqsort.h", "highs/mip/HighsDomain.cpp", "highs/util/HFactor.cpp",
    }
    assert any("pdqsort" in action and "Zlib" in action for action in ledger["notice_actions"])


def test_pdqsort_mapping_binds_source_and_notice_bytes():
    module = helper()
    files = {name: f"retained bytes: {name}".encode() for name in (
        "extern/pdqsort/license.txt", "extern/pdqsort/pdqsort.h",
        "highs/mip/HighsDomain.cpp", "highs/util/HFactor.cpp",
    )}
    record = module.pdqsort_component(files)
    assert record["terms"] == "Zlib"
    for evidence in record["notice_evidence"] + record["source_evidence"]:
        assert evidence == module.descriptor(evidence["member"], files[evidence["member"]])
    assert record["exact_historical_incorporation_asserted"] is False
    del files["extern/pdqsort/license.txt"]
    with pytest.raises(ValueError):
        module.pdqsort_component(files)
