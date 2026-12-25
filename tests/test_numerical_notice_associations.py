"""Regression contracts for finite, source-bound #1462 notice associations."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts/adhoc/build_numerical_notice_associations_20261019.py"
spec = importlib.util.spec_from_file_location("numerical_notice_associations", HELPER)
assert spec and spec.loader
association = importlib.util.module_from_spec(spec)
with pytest.MonkeyPatch.context() as paths:
    paths.syspath_prepend(str(HELPER.parent))
    spec.loader.exec_module(association)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def test_excerpt_requires_distinct_source_and_notice_bindings() -> None:
    notice = b"/* exact source grant */\n"
    source = notice + b"int value;\n"
    record: dict[str, Any] = {
        "source_sha256": sha(source), "notice_sha256": sha(notice),
        "selection": {"kind": "complete-leading-comment-group", "offset": 0, "bytes": len(notice)},
    }
    association.check_excerpt(source, notice, record)
    for wrong_source, wrong_notice, wrong_record in (
        (notice + b"int other;\n", notice, record),
        (source, b"/* same generic grant */\n", record),
        (source, notice, {**record, "source_sha256": sha(notice)}),
        (source, notice, {**record, "selection": {**record["selection"], "offset": 1}}),
    ):
        with pytest.raises(ValueError):
            association.check_excerpt(wrong_source, wrong_notice, wrong_record)


def test_profile_cannot_promote_linux_record_to_macos() -> None:
    row = {"package": "numpy", "profile": "linux-aarch64-cp313"}
    association.check_profile(row, "numpy", "linux-aarch64-cp313")
    with pytest.raises(ValueError, match="profile"):
        association.check_profile(row, "numpy", "macos-arm64-cp313")
    with pytest.raises(ValueError, match="package"):
        association.check_profile(row, "scipy", "linux-aarch64-cp313")


def test_partial_association_cannot_elect_terms_or_close_component() -> None:
    row: dict[str, Any] = {
        "component_coverage": "partial", "elected_license": None,
        "legal_clearance": False, "incorporation_complete": False,
        "final_section_survival": "not-established", "approval": "pending",
    }
    association.validate_scope(row)
    for key, value in (
        ("component_coverage", "complete"), ("elected_license", "MIT"),
        ("legal_clearance", True), ("incorporation_complete", True),
        ("final_section_survival", "verified"), ("approval", "approved"),
    ):
        with pytest.raises(ValueError):
            association.validate_scope({**row, key: value})


def test_generated_association_requires_exact_unique_target_template_edge() -> None:
    generated = "/work/numpy-build/complex.c"
    template = "/work/sources/numpy-2.2.6/complex.c.src"
    report: dict[str, Any] = {
        "inputs": {
            generated: {"sha256": "a" * 64},
            template: {
                "sha256": "b" * 64, "source_archive_member_sha256": "b" * 64,
                "source_archive_member": "complex.c.src", "source_comparison": "equal",
            },
        },
        "generated_input_edges": {
            "complex.c": {"output_input_record": generated, "direct": [template], "implicit": ["generator.py"]},
        },
    }
    bound = association.generated_binding(report, generated, template, "a" * 64, "b" * 64)
    assert bound["edge_pointer"] == "/generated_input_edges/complex.c"
    assert bound["edge"] == report["generated_input_edges"]["complex.c"]
    for mutation in ("target", "template", "generated_sha", "template_sha", "duplicate"):
        wrong = deepcopy(report)
        if mutation == "target":
            wrong["generated_input_edges"]["complex.c"]["output_input_record"] = "other"
        elif mutation == "template":
            wrong["generated_input_edges"]["complex.c"]["direct"] = ["other"]
        elif mutation == "generated_sha":
            wrong["inputs"][generated]["sha256"] = "c" * 64
        elif mutation == "template_sha":
            wrong["inputs"][template]["source_archive_member_sha256"] = "c" * 64
        else:
            wrong["generated_input_edges"]["duplicate"] = deepcopy(wrong["generated_input_edges"]["complex.c"])
        with pytest.raises(ValueError):
            association.generated_binding(wrong, generated, template, "a" * 64, "b" * 64)


def test_retained_verification_binds_reviewed_receipt_and_consumed_evidence(tmp_path: Path) -> None:
    evidence = tmp_path / "source-record.json"
    evidence.write_bytes(b'{"state":"original"}\n')
    record = {
        **association.SCOPE, "helper_sha256": sha(HELPER.read_bytes()),
        "utility_helpers": {}, "associations": [{**association.SCOPE}],
        "inputs": [{"path": evidence.name, "sha256": sha(evidence.read_bytes()), "bytes": evidence.stat().st_size}],
    }
    output = tmp_path / "packet"
    files = association.packet_files(record, {"notices/exact.txt": b"retained notice\n"})
    association.write_or_verify(output, files, False)
    receipt_sha = sha(files["receipt.json"])
    verified = association.verify_retained(tmp_path, output, receipt_sha)
    assert verified["archive_bytes_rechecked"] is False
    with pytest.raises(ValueError, match="reviewed receipt"):
        association.verify_retained(tmp_path, output, "0" * 64)
    evidence.write_bytes(b'{"state":"changed"}\n')
    with pytest.raises(ValueError, match="evidence hash"):
        association.verify_retained(tmp_path, output, receipt_sha)


def test_whole_notice_rejects_same_label_with_other_bytes_or_duplicate_member() -> None:
    raw = b"exact full notice"
    row = {"path": "LICENSE", "sha256": sha(raw), "bytes": len(raw)}
    component = {"notice_records": [row]}
    assert association.whole_notice_record(component, "LICENSE", raw)["sha256"] == sha(raw)
    with pytest.raises(ValueError):
        association.whole_notice_record(component, "LICENSE", b"same licence, other notice")
    with pytest.raises(ValueError):
        association.whole_notice_record({"notice_records": [row, row]}, "LICENSE", raw)


def test_packet_inventory_symlink_and_path_boundaries(tmp_path: Path) -> None:
    output = tmp_path / "output"
    files = {"notice.txt": b"exact"}
    association.write_or_verify(output, files, False)
    association.write_or_verify(output, files, True)
    with pytest.raises(FileExistsError):
        association.write_or_verify(output, files, False)
    (output / "extra.txt").write_bytes(b"unlisted")
    with pytest.raises(ValueError, match="inventory"):
        association.write_or_verify(output, files, True)
    linked = tmp_path / "linked"
    linked.symlink_to(output, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        association.write_or_verify(linked, files, True)
    with pytest.raises(ValueError, match="relative"):
        association.write_or_verify(tmp_path / "bad", {"../outside": b"bad"}, False)
    assert not (tmp_path / "outside").exists()
    assert not (tmp_path / "bad").exists()


def test_duplicate_json_key_refuses_claim_replacement() -> None:
    with pytest.raises(ValueError, match="duplicate JSON"):
        association.parse(b'{"approval":"pending","approval":"approved"}')


def test_committed_supplement_preserves_exact_profiles_and_partial_roles(tmp_path: Path) -> None:
    packet = ROOT / association.BASE / "numerical-notice-associations/packet"
    reviewed = "39f64a740332c3d27653cd07270d5a61a041dab26ec1bb8df72c2a587b221583"
    result = association.verify_retained(ROOT, packet, reviewed)
    assert result["archive_bytes_rechecked"] is False
    record = json.loads((packet / "associations.json").read_bytes())
    rows = record["associations"]
    assert len(rows) == 8
    assert len({row["kind"] for row in rows}) == 6
    assert {(row["package"], row["profile"]) for row in rows} == {
        ("numpy", association.LINUX), ("numpy", association.MACOS),
        ("scipy", association.LINUX), ("scipy", association.MACOS),
        ("scikit-learn", association.LINUX),
    }
    assert all(row["component_coverage"] == "partial" for row in rows)
    generated = next(row for row in rows if row["id"] == "numpy-generated-complex")
    assert generated["component"]["pointer"] == "/components/9"
    assert generated["generated_binding"]["generated_input"]["sha256"] == (
        "416e048067425b769955f1ba5c08dc7e19a7e3452ef143455796efc871589a6c"
    )
    assert generated["source"]["sha256"] == (
        "fbbd6b0d44578fcad5e0bc45422b3d0b3dac9904ddabb031d63aa2f17b0d8865"
    )
    assert any(row["source_role"] == "generated-translation-unit-input" for row in generated["linux_roles"])
    for row in rows:
        if "linux_roles" in row:
            assert row["profile"] == association.LINUX
            assert all(role["final_section_survival"] == "not-established" for role in row["linux_roles"])
    old_receipt = json.loads((packet / "receipt.json").read_bytes())
    payload = {
        name: (packet / name).read_bytes()
        for name in old_receipt["files"] if name != "associations.json"
    }
    record["associations"][0]["component_coverage"] = "complete"
    forged = tmp_path / "coordinated-substitution"
    association.write_or_verify(forged, association.packet_files(record, payload), False)
    with pytest.raises(ValueError, match="reviewed receipt"):
        association.verify_retained(ROOT, forged, reviewed)
