"""Integrity and scope contracts for the passive #1462 component/material join."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts/adhoc/build_component_material_matrix_20261019.py"
spec = importlib.util.spec_from_file_location("component_material_matrix", HELPER)
assert spec and spec.loader
matrix = importlib.util.module_from_spec(spec)
with pytest.MonkeyPatch.context() as import_paths:
    import_paths.syspath_prepend(str(HELPER.parent))
    spec.loader.exec_module(matrix)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def test_bound_material_rejects_drift_and_symlink(tmp_path: Path) -> None:
    source = tmp_path / "notice.txt"
    source.write_bytes(b"whole original notice\n")
    record = {"sha256": sha(source.read_bytes()), "bytes": source.stat().st_size}
    assert matrix.bound_file(tmp_path, "notice.txt", record) == source.read_bytes()
    source.write_bytes(b"substitute notice\n")
    with pytest.raises(ValueError, match="hash|size"):
        matrix.bound_file(tmp_path, "notice.txt", record)
    link = tmp_path / "link.txt"
    link.symlink_to(source)
    with pytest.raises(ValueError, match="symlink"):
        matrix.bound_file(tmp_path, "link.txt", record)
    with pytest.raises(ValueError, match="relative|escape"):
        matrix.bound_file(tmp_path, "../outside.txt", record)


def test_every_component_keeps_source_pointer_and_target_role() -> None:
    record: dict[str, Any] = {
        "package": "example",
        "package_components": [
            {
                "name": "host-macro",
                "license_expression": "MIT OR Apache-2.0",
                "status": "correlated-selected-source",
                "selected_for_targets": {
                    "aarch64-apple-darwin": {"roles": ["host-proc-macro"]},
                    "aarch64-unknown-linux-gnu": {"roles": ["host-build-dependency"]},
                },
            },
            {"name": "unused", "selected_for_targets": {}, "status": "excluded"},
        ],
        "compiler_and_runtime": {
            "additional_components": [{"name": "unwind", "license_expression": "MIT"}],
            "standard_library": {
                "compiler_builtins": {"license_expression": "MIT AND Apache-2.0 WITH LLVM-exception"},
                "inlined_source_components": [{"name": "libm", "licence": "MIT"}],
                "per_file_exceptions": [{"path": "unicode_data.rs", "licence": "Unicode-3.0"}],
            },
        },
    }
    rows = matrix.component_rows(record, "incorporation/example.json")
    assert len(rows) == 7
    macro = rows[0]
    assert macro["pointer"] == "/package_components/0"
    assert macro["source_declarations"]["license_expression"] == "MIT OR Apache-2.0"
    assert macro["target_scope"] == record["package_components"][0]["selected_for_targets"]
    assert all(row["reviewer_disposition"] == "pending" for row in rows)
    assert all(row["elected_license"] is None for row in rows)
    assert rows[1]["target_scope"] == {}


def test_hash_match_never_crosses_artifact_scope_or_elects_a_grant() -> None:
    digest = sha(b"shared notice")
    component = {
        "artifact_ids": ["linux"],
        "source_hashes": [{"pointer": "/notices/0/sha256", "sha256": digest}],
    }
    material = {
        "id": "notice",
        "artifact_ids": ["macos"],
        "sha256": digest,
        "source_member_sha256": digest,
        "role": "host-tool-source",
    }
    assert matrix.join_materials(component, [material]) == []
    material["artifact_ids"] = ["linux"]
    result = matrix.join_materials(component, [material])
    assert result == [{
        "material_id": "notice",
        "artifact_ids": ["linux"],
        "source_pointer": "/notices/0/sha256",
        "matched_field": "sha256",
        "sha256": digest,
        "meaning": "equal retained bytes within artifact investigation scope; applicability pending",
    }]


def artifact(package: str, profile: str, digest: str = "a" * 64) -> dict[str, Any]:
    return {
        "id": f"{package}:{profile}",
        "package": package,
        "profile": profile,
        "sha256": digest,
        "filename": "example-cp313-cp313-manylinux_2_28_aarch64.whl",
        "native_members": [{"member": "example.so", "sha256": "b" * 64}],
    }


def test_artifact_coverage_refuses_empty_duplicate_or_missing_native_rows() -> None:
    expected = {("example", "linux-aarch64-cp313")}
    row = artifact(*next(iter(expected)))
    matrix.validate_artifacts([row], expected)
    for rows in ([], [row, row], [{**row, "native_members": []}]):
        with pytest.raises(ValueError):
            matrix.validate_artifacts(rows, expected)
    with pytest.raises(ValueError, match="profile|platform"):
        matrix.validate_artifacts(
            [{**row, "profile": "macos-arm64-cp313"}],
            {("example", "macos-arm64-cp313")},
        )


def test_artifact_adapter_retains_explicit_source_identity_limits() -> None:
    source = {
        "profile": matrix.MACOS,
        "wheel": {"filename": "numpy-cp313-cp313-macosx_14_0_arm64.whl", "sha256": "a" * 64},
        "native_members": [{
            "member": "numpy/example.so", "sha256": "b" * 64,
            "candidate_identity_verified": False, "scope": "retained inventory only",
        }],
    }
    rows = matrix.artifact_rows(source, "numpy", "incorporation/numpy-macos.json", None)
    assert rows[0]["native_members"] == source["native_members"]


def test_requirements_binding_ignores_only_unrelated_document_fields(tmp_path: Path) -> None:
    original: dict[str, Any] = {"requirements": [{"id": "NOTICES", "status": "open"}], "followup_records": {}}
    source = tmp_path / "ledger.json"
    source.write_text(json.dumps(original))
    binding = {
        "path": "ledger.json",
        "pointer": "/requirements",
        "selected_value_sha256": sha(matrix.json_bytes(original["requirements"])),
    }
    assert matrix.verify_field(tmp_path, binding) == original["requirements"]
    original["followup_records"] = {"new_pointer": "matrix/README.md"}
    source.write_text(json.dumps(original))
    assert matrix.verify_field(tmp_path, binding) == original["requirements"]
    original["requirements"][0]["status"] = "closed"
    source.write_text(json.dumps(original))
    with pytest.raises(ValueError, match="field hash"):
        matrix.verify_field(tmp_path, binding)


def test_duplicate_json_keys_are_never_accepted() -> None:
    with pytest.raises(ValueError, match="duplicate JSON"):
        matrix.read_json(b'{"sha256":"first","sha256":"second"}')


def test_component_complete_record_hash_binds_omitted_nested_fields() -> None:
    source: dict[str, Any] = {"name": "example", "nested_conditions": {"obligation": "retain"}}
    original = matrix.component_rows({"components": [source]}, "example.json")[0]
    source["nested_conditions"]["obligation"] = "different"
    changed = matrix.component_rows({"components": [source]}, "example.json")[0]
    assert original["source_declarations"] == changed["source_declarations"]
    assert original["complete_source_record_sha256"] != changed["complete_source_record_sha256"]
    assert "complete bound source pointer" in original["summary_scope"]


def test_shared_bytes_keep_independent_source_pointers() -> None:
    digest = sha(b"MIT")
    component = {
        "artifact_ids": ["linux"],
        "source_hashes": [
            {"pointer": "/first/sha256", "sha256": digest},
            {"pointer": "/second/sha256", "sha256": digest},
        ],
    }
    material = {
        "id": "copied-notice", "artifact_ids": ["linux"], "sha256": "0" * 64,
        "source_member_sha256": digest,
    }
    joins = matrix.join_materials(component, [material])
    assert {row["source_pointer"] for row in joins} == {"/first/sha256", "/second/sha256"}
    assert all(row["matched_field"] == "source_member_sha256" for row in joins)


def test_output_refuses_existing_or_symlink_destination(tmp_path: Path) -> None:
    target = tmp_path / "existing"
    target.mkdir()
    with pytest.raises(FileExistsError):
        matrix.write_packet(target, {})
    linked = tmp_path / "linked"
    linked.symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        matrix.write_packet(linked / "child", {})


def test_unhandled_component_inventory_refuses_silent_omission() -> None:
    with pytest.raises(ValueError, match="unhandled component"):
        matrix.component_rows(
            {"components": [{"name": "known"}], "new_components": [{"name": "unhandled"}]},
            "fixture.json",
        )


def test_cli_output_scope_preserves_existing_evidence(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="output scope"):
        matrix.output_scope(tmp_path, tmp_path / "provenance/license_audit/20261019/incorporation/new")
    with pytest.raises(ValueError, match="output scope"):
        matrix.output_scope(tmp_path, tmp_path / "data/new")
    with pytest.raises(ValueError, match="output scope"):
        matrix.output_scope(tmp_path, tmp_path.parent / "outside")
    matrix.output_scope(tmp_path, tmp_path / "tmp/canary")


def test_rebinding_mutated_sources_requires_an_explicit_review(tmp_path: Path) -> None:
    bindings = tmp_path / "bindings.json"
    bindings.write_text('{"source_revision":"' + matrix.SOURCE_COMMIT + '","files":[]}')
    with pytest.raises(ValueError, match="unreviewed input bindings"):
        matrix.Inputs(tmp_path, bindings)


def test_recipe_source_selectors_require_exact_component_identity() -> None:
    component = {
        "ledger": "incorporation/example.json", "pointer": "/components/0",
        "name": "A", "artifact_ids": ["linux"],
    }
    base = f"{matrix.AUDIT}/incorporation/example.json:"
    recipes = [
        {"id": "exact", "source_locators": [base + "components[A]"], "artifact_ids": ["linux"], "material_ids": ["m1"]},
        {"id": "pointer", "source_locators": [base + "/components/0"], "artifact_ids": ["linux"], "material_ids": ["m2"]},
        {"id": "other", "source_locators": [base + "components[AB]"], "artifact_ids": ["linux"], "material_ids": ["m3"]},
        {"id": "broad", "source_locators": [base + "components"], "artifact_ids": ["linux"], "material_ids": ["m4"]},
        {"id": "platform", "source_locators": [base + "/components/0"], "artifact_ids": ["macos"], "material_ids": ["m5"]},
    ]
    links = matrix.declared_component_links(component, recipes)
    assert {row["notice_component_id"] for row in links} == {"exact", "pointer"}
    assert all(row["meaning"] == "retained recipe source selector; applicability pending" for row in links)


def test_declared_exact_selector_refuses_missing_or_ambiguous_component() -> None:
    base = f"{matrix.AUDIT}/incorporation/example.json:"
    recipe = {"id": "source", "source_locators": [base + "components[A]"]}
    row = {"ledger": "incorporation/example.json", "pointer": "/components/0", "name": "A"}
    matrix.validate_declared_selectors([row], [recipe])
    with pytest.raises(ValueError, match="missing or ambiguous"):
        matrix.validate_declared_selectors([], [recipe])
    with pytest.raises(ValueError, match="missing or ambiguous"):
        matrix.validate_declared_selectors([row, {**row, "pointer": "/components/1"}], [recipe])


@pytest.fixture(scope="module")
def bound_result() -> dict[str, Any]:
    packet = ROOT / matrix.AUDIT / "component-material-matrix"
    return matrix.build_matrix(matrix.Inputs(ROOT, packet / "input-bindings.json"))


def test_committed_packet_derives_from_reviewed_inputs_and_receipt(
    bound_result: dict[str, Any],
) -> None:
    packet = ROOT / matrix.AUDIT / "component-material-matrix/packet"
    assert sha((packet / "receipt.json").read_bytes()) == (
        "be835523621336e01350585665b6c161edd9b39466efa1b953617afc04a650c9"
    )
    matrix.verify_packet(packet, bound_result)
    assert matrix.read_packet_matrix(packet) == bound_result
    assert all(
        path.stat().st_size < 2 * 1024 * 1024
        for path in packet.rglob("*.json")
    )
    prior_logical = {**bound_result, "generator_sha256": (
        "e8eeec0ba6b7c498663758ca97c786b8286b3eacc7bfd88b1f2e23c64f4ea6bf"
    )}
    assert sha(matrix.json_bytes(prior_logical)) == (
        "c3555d94af7201e267bd7e7f0e6db7649636c4b29ba57f8c9304ec08afc08e30"
    )
    assert bound_result["coverage"]["native_artifact_profiles"] == 36
    assert bound_result["coverage"]["packages"] == 18
    assert set(bound_result["coverage"]["full_component_pointer_set"]) == {
        row["id"] for row in bound_result["components"]
    }
    assert bound_result["delivery_boundary"]["native_matrix_is_complete_python_profile"] is False
    assert bound_result["delivery_boundary"]["out_of_native_scope"][0]["package"] == "requests"
    native = next(
        row for row in bound_result["artifacts"]
        if row["id"] == "numpy:macos-arm64-cp313"
    )
    assert sum(
        row.get("candidate_identity_verified") is False for row in native["native_members"]
    ) == 2


def test_all_component_material_and_exception_links_preserve_pending_scope(
    bound_result: dict[str, Any],
) -> None:
    artifact_ids = {row["id"] for row in bound_result["artifacts"]}
    material_ids = {row["id"] for row in bound_result["materials"]}
    notice_ids = {row["id"] for row in bound_result["notice_components"]}
    for row in bound_result["components"]:
        assert set(row["artifact_ids"]) <= artifact_ids
        assert row["reviewer_disposition"] == "pending"
        assert row["elected_license"] is None
        for link in row["material_byte_joins"]:
            assert link["material_id"] in material_ids
        for link in row["declared_notice_links"]:
            assert link["notice_component_id"] in notice_ids
            assert set(link["material_ids"]) <= material_ids
    assert {row["id"] for row in bound_result["exception_reviews"]} == {
        "BISON-PARSER", "GCC-RUNTIME-HEADERS", "LLVM-EMBEDDED-OBJECTS",
    }
    for row in bound_result["exception_reviews"]:
        assert row["exception_applicability"] == "pending"
        assert row["elected_license"] is None
    assert all(row["status"] == "pending" for row in bound_result["release_decisions"])


def test_self_consistent_payload_substitution_does_not_replace_bound_evidence(
    bound_result: dict[str, Any], tmp_path: Path,
) -> None:
    altered = deepcopy(bound_result)
    altered["components"][0]["reviewer_disposition"] = "approved"
    output = tmp_path / "substitution"
    matrix.write_packet(output, altered)
    with pytest.raises(ValueError, match="bound derivation"):
        matrix.verify_packet(output, bound_result)


def test_matrix_shards_bound_size_and_reconstruct_exact_logical_bytes(tmp_path: Path) -> None:
    source = {"schema_version": 1, "components": [{"id": str(i), "text": "x" * 180} for i in range(12)]}
    files = matrix.matrix_shards(source, max_bytes=700)
    assert len(files) > 2
    assert all(len(raw) <= 700 for name, raw in files.items() if name != "matrix.json")
    for name, raw in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    assert matrix.json_bytes(matrix.read_packet_matrix(tmp_path)) == matrix.json_bytes(source)


@pytest.mark.parametrize("mutation", ["missing", "truncated", "duplicate", "traversal"])
def test_shard_loader_refuses_broken_or_ambiguous_binding(tmp_path: Path, mutation: str) -> None:
    source = {"components": [{"id": str(i), "text": "x" * 180} for i in range(8)]}
    files = matrix.matrix_shards(source, max_bytes=700)
    for name, raw in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    index = json.loads(files["matrix.json"])
    descriptors = index["fields"]["components"]["shards"]
    first = tmp_path / descriptors[0]["path"]
    if mutation == "missing":
        first.unlink()
    elif mutation == "truncated":
        first.write_bytes(first.read_bytes()[:-1])
    elif mutation == "duplicate":
        descriptors.append(descriptors[0])
    else:
        descriptors[0]["path"] = "../outside.json"
    (tmp_path / "matrix.json").write_bytes(matrix.json_bytes(index))
    with pytest.raises((ValueError, FileNotFoundError)):
        matrix.read_packet_matrix(tmp_path)
