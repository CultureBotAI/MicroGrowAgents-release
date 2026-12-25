"""Source-byte, role and notice-retention contracts for #1457/#1462."""

import copy
import hashlib
import importlib.util
import io
import json
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "numerical_source_notices", ROOT / "scripts/adhoc/build_numerical_source_notices_20261019.py"
)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def archive(tmp_path, members):
    path = tmp_path / "source.tar.gz"
    with tarfile.open(path, "w:gz") as stream:
        for name, raw, kind in members:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.size = len(raw) if kind == tarfile.REGTYPE else 0
            member.linkname = "elsewhere" if kind != tarfile.REGTYPE else ""
            stream.addfile(member, io.BytesIO(raw) if member.size else None)
    return path


def lineage():
    source = "/work/sources/demo-1/src/input.pyx"
    generated = "/work/demo-build/generated.c"
    return {
        "package": "demo",
        "inputs": {
            source: {"source_archive_member": "src/input.pyx", "sha256": "a" * 64,
                     "source_archive_member_sha256": "a" * 64, "source_comparison": "equal"},
        },
        "generated_input_edges": {
            "generated.c": {"direct": [source], "implicit": [], "order_only": [],
                            "output_input_record": generated},
        },
        "compiled_objects": {
            "direct.o": {"source": source, "dependencies": [source], "output": {"sha256": "b" * 64}},
            "generated.o": {"source": generated, "dependencies": [generated], "output": {"sha256": "c" * 64}},
            "header.o": {"source": "/work/sources/demo-1/other.c", "dependencies": [source],
                         "output": {"sha256": "d" * 64}},
            "outside.o": {"source": source, "dependencies": [source], "output": {"sha256": "e" * 64}},
        },
        "shared_targets": {
            "direct.so": {"direct_object_inputs": ["direct.o"], "archive_object_candidates": [], "submitted_static_archives": []},
            "archive.so": {"direct_object_inputs": [], "archive_object_candidates": ["generated.o"],
                           "submitted_static_archives": ["lib.a"]},
            "headers.so": {"direct_object_inputs": ["header.o"], "archive_object_candidates": [], "submitted_static_archives": []},
            "not-a-match.so": {"direct_object_inputs": ["prefixdirect.o"], "archive_object_candidates": [], "submitted_static_archives": []},
        },
        "archives": {"lib.a": {"members": [{"possible_object_paths": ["demo-build/generated.o"], "sha256": "c" * 64}],
                               "sha256": "f" * 64}},
        "wheel_payload_lineage": [{"member": "demo/lib/lib.a", "raw_sha256": "f" * 64, "candidate_sha256": "f" * 64}],
    }


def test_source_reader_rehashes_archive_and_retains_exact_bytes(tmp_path):
    raw = b"/* MIT License\r\n * retain this notice\r\n */\r\nint x;\r\n"
    path = archive(tmp_path, [("demo-1/src.c", raw, tarfile.REGTYPE)])
    expected = sha(path.read_bytes())
    assert audit.read_sources(path, expected, "demo-1", ["src.c"]) == {"src.c": raw}
    path.write_bytes(path.read_bytes() + b"drift")
    with pytest.raises(ValueError, match="hash"):
        audit.read_sources(path, expected, "demo-1", ["src.c"])


@pytest.mark.parametrize("kind", [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE])
def test_source_reader_refuses_nonregular_selected_member(tmp_path, kind):
    path = archive(tmp_path, [("demo-1/src.c", b"x", kind)])
    with pytest.raises(ValueError, match="regular|ambiguous|member"):
        audit.read_sources(path, sha(path.read_bytes()), "demo-1", ["src.c"])


def test_source_reader_refuses_duplicate_members_and_filesystem_links(tmp_path):
    path = archive(tmp_path, [("demo-1/src.c", b"a", tarfile.REGTYPE), ("demo-1/src.c", b"b", tarfile.REGTYPE)])
    with pytest.raises(ValueError, match="ambiguous|duplicate"):
        audit.read_sources(path, sha(path.read_bytes()), "demo-1", ["src.c"])
    alias = tmp_path / "alias.tar.gz"
    alias.symlink_to(path)
    with pytest.raises(ValueError, match="symlink"):
        audit.read_sources(alias, sha(path.read_bytes()), "demo-1", ["src.c"])


def test_missing_referenced_notice_is_checked_against_the_exact_archive(tmp_path):
    path = archive(tmp_path, [("demo-1/src.c", b"x", tarfile.REGTYPE)])
    assert audit.read_sources(path, sha(path.read_bytes()), "demo-1", ["src.c"], ["LICENSE-Apache"]) == {"src.c": b"x"}
    with pytest.raises(ValueError, match="absent|present"):
        audit.read_sources(path, sha(path.read_bytes()), "demo-1", ["src.c"], ["src.c"])


@pytest.mark.parametrize("member", ["../src.c", "/src.c", "a/../src.c", "a\\src.c"])
def test_source_reader_refuses_noncanonical_member_names(tmp_path, member):
    path = archive(tmp_path, [("demo-1/src.c", b"a", tarfile.REGTYPE)])
    with pytest.raises(ValueError, match="path"):
        audit.read_sources(path, sha(path.read_bytes()), "demo-1", [member])


@pytest.mark.parametrize("raw, expected", [
    (b"/* MIT License\r\n * full conditions\r\n */\r\nint x;\r\n", b"/* MIT License\r\n * full conditions\r\n */\r\n"),
    (b"// SPDX: MIT OR BSD\n/** full grant */\n\nint x;\n", b"// SPDX: MIT OR BSD\n/** full grant */\n\n"),
    (b"# cython: profile=False\n\n# MIT License\n# full grant\n\nimport x\n", b"# cython: profile=False\n\n# MIT License\n# full grant\n\n"),
])
def test_notice_is_exact_complete_leading_comment_group(raw, expected):
    assert audit.leading_notice(raw, ["MIT"], python_comments=raw.startswith(b"#")) == expected


def test_comment_looking_code_is_not_a_notice():
    with pytest.raises(ValueError, match="leading|marker"):
        audit.leading_notice(b'const char *s = "/* MIT License */";\n', ["MIT"])
    with pytest.raises(ValueError, match="unterminated"):
        audit.leading_notice(b"/* MIT License\n", ["MIT"])


def test_c_preprocessor_directives_do_not_become_notice_bytes():
    raw = b"// MIT License\n\n#ifndef HEADER_H\n#define HEADER_H\nint x;\n"
    assert audit.leading_notice(raw, ["MIT"]) == b"// MIT License\n\n"


def test_preprocessor_license_string_is_not_a_python_comment():
    with pytest.raises(ValueError, match="leading|marker"):
        audit.leading_notice(b'#define LICENSE "MIT"\nint x;\n', ["MIT"])


def test_source_roles_preserve_direct_archive_header_and_outside_distinctions():
    rows = audit.source_roles(lineage(), "src/input.pyx", "a" * 64, "demo-1")
    by_object = {row["object"]: row for row in rows}
    assert by_object["direct.o"]["source_role"] == "direct-translation-unit"
    assert by_object["direct.o"]["direct_shared_targets"] == ["direct.so"]
    assert by_object["generated.o"]["source_role"] == "generated-translation-unit-input"
    assert by_object["generated.o"]["archive_candidate_shared_targets"] == ["archive.so"]
    assert by_object["generated.o"]["separately_shipped_archives"] == ["demo/lib/lib.a"]
    assert by_object["header.o"]["source_role"] == "recorded-header-dependency"
    assert by_object["outside.o"]["outside_shared_link_input_lists"] is True
    assert all(row["final_section_survival"] == "not-established" for row in rows)


@pytest.mark.parametrize("mutation", ["missing", "source-hash", "archive-hash", "different-member"])
def test_source_roles_refuse_a_mismatched_source_identity(mutation):
    report = lineage()
    key = "/work/sources/demo-1/src/input.pyx"
    if mutation == "missing":
        del report["inputs"][key]
    elif mutation == "source-hash":
        report["inputs"][key]["sha256"] = "z" * 64
    elif mutation == "archive-hash":
        report["inputs"][key]["source_archive_member_sha256"] = "z" * 64
    else:
        report["inputs"][key]["source_archive_member"] = "other.pyx"
    with pytest.raises(ValueError, match="source identity"):
        audit.source_roles(report, "src/input.pyx", "a" * 64, "demo-1")


def test_order_only_generation_prerequisite_is_not_a_consumed_source():
    report = lineage()
    edge = report["generated_input_edges"]["generated.c"]
    edge["order_only"] = edge.pop("direct")
    edge["direct"] = []
    rows = audit.source_roles(report, "src/input.pyx", "a" * 64, "demo-1")
    assert "generated.o" not in {row["object"] for row in rows}


def test_generation_cycle_refuses_instead_of_inventing_attribution():
    report = lineage()
    report["generated_input_edges"]["generated.c"]["direct"] = ["/work/demo-build/generated.c"]
    with pytest.raises(ValueError, match="cycle"):
        audit.source_roles(report, "src/input.pyx", "a" * 64, "demo-1")


def test_declared_alternatives_are_not_an_election():
    groups = {g["id"]: g for g in audit.SELECTION["scipy"]}
    assert groups["fast-float"]["declared_terms"] == "Apache-2.0 OR MIT OR BSL-1.0"
    assert groups["ryu"]["declared_terms"] == "Apache-2.0 OR BSL-1.0"
    assert groups["task-thread-pool"]["declared_terms"] == "BSD-2-Clause OR MIT OR BSL-1.0"
    assert all(g["elected_license"] is None for groups in audit.SELECTION.values() for g in groups)


def test_packet_integrity_requires_independent_receipt_digest(tmp_path):
    payload = b"retained literal notice\n"
    record = {"schema": audit.SCHEMA, "files": {"notices/a.txt": sha(payload)}}
    (tmp_path / "notices").mkdir()
    (tmp_path / "notices/a.txt").write_bytes(payload)
    receipt = json.dumps(record).encode()
    (tmp_path / "receipt.json").write_bytes(receipt)
    audit.verify_packet(tmp_path, sha(receipt))
    (tmp_path / "notices/a.txt").write_bytes(b"different grant")
    with pytest.raises(ValueError, match="payload"):
        audit.verify_packet(tmp_path, sha(receipt))
    changed = copy.deepcopy(record)
    changed["files"]["notices/a.txt"] = sha(b"different grant")
    (tmp_path / "receipt.json").write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="receipt"):
        audit.verify_packet(tmp_path, sha(receipt))


def test_writer_refuses_existing_output_without_mutation(tmp_path):
    (tmp_path / "keep").write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        audit.write_packet(tmp_path, {}, {})
    assert (tmp_path / "keep").read_bytes() == b"existing"


def test_committed_packet_matches_reviewed_receipt_inputs_and_current_helper():
    packet = ROOT / audit.BASE / "numerical-source-notices/packet"
    expected = "4f66cdaef6b7b02ac6fea36be92a33d95e923b4ba998d9ef68cf430a5b5e1b82"
    audit.verify_packet(packet, expected)
    record = json.loads((packet / "receipt.json").read_bytes())
    assert record["helper_sha256"] == sha(Path(audit.__file__).read_bytes())
    assert record["lineage_index_sha256"] == sha((ROOT / audit.BASE / "link-lineage/index.json").read_bytes())
    assert {p["package"] for p in record["packages"]} == {"numpy", "scipy", "scikit-learn"}
    for package in record["packages"]:
        assert sha((ROOT / package["macos_ledger"]["path"]).read_bytes()) == package["macos_ledger"]["sha256"]
        assert sha((ROOT / package["linux_lineage"]["path"]).read_bytes()) == package["linux_lineage"]["compressed_sha256"]
        for component in package["components"]:
            assert component["elected_license"] is None
            assert component["source_records"]
            assert all(source["linux_roles"] for source in component["source_records"])
    assert record["complete_delivery_notice"] is False
    assert record["incorporation_complete"] is False
