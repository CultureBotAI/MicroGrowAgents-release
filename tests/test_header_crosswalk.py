"""Recorded dependency/link roles and exact recovered header notices for #1457."""

from __future__ import annotations

import copy
import importlib.util
from pathlib import Path
from typing import Any

import pytest

SPEC = importlib.util.spec_from_file_location(
    "header_crosswalk", Path(__file__).parents[1] / "scripts/adhoc/build_header_crosswalk_20261019.py"
)
assert SPEC is not None and SPEC.loader is not None
crosswalk = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(crosswalk)


def lineage() -> dict[str, Any]:
    """Use real record shapes with direct, archive and unsubmitted object roles."""
    header = "/usr/include/observed.h"
    objects = {}
    for name, scope in (("direct.o", "in-submitted-input-lists"),
                        ("archive.o", "in-submitted-input-lists"),
                        ("unused.o", "outside-final-shared-input-lists")):
        objects[name] = {
            "source": "/work/" + name + ".c",
            "dependencies": [header],
            "output": {"path": "/work/build/" + name, "kind": "native-object", "sha256": "a" * 64},
            "final_shared_input_scope": scope,
        }
    return {
        "package": "numpy",
        "inputs": {header: {"historical_path": header, "status": "external-to-retained-root; bytes-unresolved", "sha256": None},
                   **{unit["source"]: {"historical_path": unit["source"], "sha256": "b" * 64} for unit in objects.values()}},
        "compiled_objects": objects,
        "generated_compilation_outputs": [],
        "archives": {
            "lib.a": {"submitted_objects": ["archive.o"], "sha256": "c" * 64,
                      "members": [{"ordinal": 0, "name": "archive.o", "sha256": "a" * 64,
                                   "possible_object_paths": ["numpy-build/archive.o"]}]},
            "shipped.a": {"submitted_objects": ["unused.o"], "sha256": "d" * 64,
                          "members": [{"ordinal": 0, "name": "unused.o", "sha256": "a" * 64,
                                       "possible_object_paths": ["numpy-build/unused.o"]}]},
        },
        "shared_targets": {
            "module.so": {"direct_object_inputs": ["direct.o"], "submitted_static_archives": ["lib.a"],
                          "archive_object_candidates": ["archive.o"], "raw_wheel_members": ["numpy/module.so"],
                          "sha256": "e" * 64},
        },
        "build_to_raw_wheel": {
            "numpy/module.so": {"target": "module.so", "raw_sha256": "e" * 64},
            "numpy/shipped.a": {"target": "shipped.a", "raw_sha256": "d" * 64},
        },
        "compiled_objects_outside_final_shared_inputs": ["unused.o"],
    }


def test_direct_archive_and_separately_shipped_inputs_remain_distinct() -> None:
    joined = crosswalk.join_header("/usr/include/observed.h", lineage())
    by_object = {row["object"]: row for row in joined["compiled_object_dependencies"]}
    assert by_object["direct.o"]["direct_shared_targets"] == ["module.so"]
    assert by_object["direct.o"]["archive_link_candidates"] == []
    assert by_object["archive.o"]["direct_shared_targets"] == []
    assert by_object["archive.o"]["archive_link_candidates"] == [{"archive": "lib.a", "target": "module.so"}]
    assert by_object["unused.o"]["final_shared_input_scope"] == "outside-final-shared-input-lists"
    assert by_object["unused.o"]["separately_shipped_archives"] == [{"archive": "shipped.a", "raw_wheel_member": "numpy/shipped.a"}]
    assert joined["historical_header_byte_equality"] == "unverified"
    assert joined["final_machine_code_survival"] == "unverified"


def test_same_basename_is_not_a_header_identity_match() -> None:
    other = "/opt/include/observed.h"
    raw = lineage()
    raw["inputs"][other] = {"historical_path": other, "sha256": None}
    assert crosswalk.join_header(other, raw)["compiled_object_dependencies"] == []


def test_compaction_preserves_all_objects_and_shared_header_references() -> None:
    raw = lineage()
    header_join = crosswalk.join_header("/usr/include/observed.h", raw)
    rows = [{"path": "/one.h", "joins": [copy.deepcopy(header_join)]},
            {"path": "/two.h", "joins": [copy.deepcopy(header_join)]}]
    compact, objects = crosswalk.compact_records(rows, {"numpy": raw})
    assert set(objects["numpy"]) == set(raw["compiled_objects"])
    assert "compiled_object_dependencies" not in compact[0]["joins"][0]
    assert compact[0]["joins"][0]["compiled_object_refs"] == compact[1]["joins"][0]["compiled_object_refs"]
    assert objects["numpy"]["unused.o"]["recorded_unit"]["final_shared_input_scope"] == "outside-final-shared-input-lists"
    assert objects["numpy"]["archive.o"]["link_roles"]["archive_link_candidates"]


def test_compaction_refuses_inconsistent_duplicate_object_roles() -> None:
    raw = lineage()
    first = crosswalk.join_header("/usr/include/observed.h", raw)
    changed = copy.deepcopy(first)
    changed["compiled_object_dependencies"][0]["object_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="differ"):
        crosswalk.compact_records([{"joins": [first]}, {"joins": [changed]}], {"numpy": raw})


@pytest.mark.parametrize("problem", ["missing_object", "missing_input", "scope_mismatch", "outside_mismatch", "archive_candidates_mismatch", "unbound_wheel_target", "duplicate_archive_object", "duplicate_direct_object", "duplicate_archive_candidate"])
def test_missing_or_inconsistent_join_coverage_refuses(problem: str) -> None:
    raw = lineage()
    if problem == "missing_object":
        del raw["compiled_objects"]["direct.o"]
    elif problem == "missing_input":
        del raw["inputs"]["/usr/include/observed.h"]
    elif problem == "scope_mismatch":
        raw["compiled_objects"]["unused.o"]["final_shared_input_scope"] = "in-submitted-input-lists"
    elif problem == "outside_mismatch":
        raw["compiled_objects_outside_final_shared_inputs"] = []
    elif problem == "archive_candidates_mismatch":
        raw["shared_targets"]["module.so"]["archive_object_candidates"] = []
    elif problem == "unbound_wheel_target":
        raw["build_to_raw_wheel"]["numpy/module.so"]["target"] = "unknown.so"
    elif problem == "duplicate_archive_object":
        raw["archives"]["lib.a"]["submitted_objects"].append("archive.o")
    elif problem == "duplicate_direct_object":
        raw["shared_targets"]["module.so"]["direct_object_inputs"].append("direct.o")
    else:
        raw["shared_targets"]["module.so"]["archive_object_candidates"].append("archive.o")
    with pytest.raises(ValueError):
        crosswalk.validate_lineage(raw)


def test_generated_only_header_reference_is_not_a_compiled_object() -> None:
    raw = lineage()
    other = "/usr/include/generated-only.h"
    raw["inputs"][other] = {"historical_path": other, "sha256": None}
    raw["generated_compilation_outputs"] = [{"source": "/work/generator.py", "dependencies": [other], "output": {"path": "/work/generated.c", "kind": "generated-source", "sha256": "f" * 64}}]
    raw["inputs"]["/work/generator.py"] = {"sha256": "f" * 64}
    joined = crosswalk.join_header(other, raw)
    assert not joined["compiled_object_dependencies"]
    assert len(joined["generated_output_dependencies"]) == 1


def test_multiple_file_notices_preserve_literal_bytes_and_exceptions() -> None:
    raw = (b"/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */\r\n"
           b"/* Copyright \xa9 example\r\nadditional permission and disclaimer */\r\n"
           b"#define A 1\n/* Other copyright and license block */\n")
    result = crosswalk.notice_evidence(raw)
    assert len(result["blocks"]) == 3
    assert result["spdx_expressions_as_written"] == ["Apache-2.0 WITH LLVM-exception"]
    for block in result["blocks"]:
        expected = raw[block["start_byte"]:block["end_byte_exclusive"]]
        assert block["sha256"] == crosswalk.sha(expected)
    assert result["interpretation_status"] == "review-required; observed text only"


def test_unmarked_header_does_not_inherit_package_license() -> None:
    result = crosswalk.notice_evidence(b"#define ANSWER 42\n")
    assert result["blocks"] == []
    assert result["status"] == "no-file-notice-identified; unresolved"
    assert result["spdx_expressions_as_written"] == []


def test_notice_like_string_is_not_a_source_comment_or_grant() -> None:
    raw = b'const char *message = "/* SPDX-License-Identifier: GPL-3.0-only */";\n'
    assert crosswalk.notice_evidence(raw)["blocks"] == []


def test_duplicate_or_missing_header_inventory_refuses() -> None:
    row = {"path": "/usr/include/observed.h", "recovered_sha256": "a" * 64, "historical_sha256": None, "consumers": ["numpy"]}
    with pytest.raises(ValueError, match="duplicate"):
        crosswalk.validate_header_rows([row, copy.deepcopy(row)])
    with pytest.raises(ValueError, match="empty"):
        crosswalk.validate_header_rows([])


def test_recovered_header_hash_mismatch_refuses(tmp_path: Path) -> None:
    path = tmp_path / "header.h"
    path.write_bytes(b"unbound bytes")
    with pytest.raises(ValueError, match="hash"):
        crosswalk.read_bound(path, "0" * 64)


def test_path_escape_and_symlink_refuse(tmp_path: Path) -> None:
    target = tmp_path / "real.h"
    target.write_bytes(b"a")
    (tmp_path / "link.h").symlink_to(target)
    with pytest.raises(ValueError):
        crosswalk.safe_path(tmp_path, "../escape")
    with pytest.raises(ValueError):
        crosswalk.safe_path(tmp_path, "link.h")
