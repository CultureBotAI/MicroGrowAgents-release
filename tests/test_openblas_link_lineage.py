"""Passive OpenBLAS source/object and repair evidence regressions for #1457."""

import importlib.util
import gzip
import json
from pathlib import Path
import shutil
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adhoc/inspect_openblas_link_lineage_20261019.py"
spec = importlib.util.spec_from_file_location("openblas_lineage", SCRIPT)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)


def test_compile_parser_keeps_full_defines_and_ambiguous_commands():
    log = ('clang-19 -DNAME=one -I.. -c ../kernel/a.c -o a.o\n'
           'clang-19 -DNAME=two -I. -c ../kernel/a.c -o a.o\n'
           'flang-new-19 -O2 -c b.f -o sub/b.o\n')
    records, rejected = audit.compile_records(log)
    assert not rejected and len(records) == 3
    assert records[0]["source_token"] == "../kernel/a.c"
    assert records[1]["arguments"][1] == "-DNAME=two"
    assert records[2]["output_token"] == "sub/b.o"


def test_parallel_directory_messages_do_not_assign_compiler_cwd(tmp_path):
    source = tmp_path / "source"
    (source / "one").mkdir(parents=True)
    (source / "two").mkdir()
    (source / "one/a.c").write_bytes(b"actual")
    (source / "two/a.c").write_bytes(b"unrelated")
    record = audit.compile_records("clang-19 -c a.c -o a.o\n")[0][0]
    assert audit.resolve_compile_source(record, "one/a.o", source) == "one/a.c"
    assert audit.resolve_compile_source(record, "two/a.o", source) == "two/a.c"


def test_source_escape_refuses_and_missing_is_explicit(tmp_path):
    (tmp_path / "src").mkdir()
    records, _ = audit.compile_records("clang-19 -c ../../escape.c -o a.o\nclang-19 -c absent.c -o a.o\n")
    with pytest.raises(ValueError, match="outside"):
        audit.resolve_compile_source(records[0], "a.o", tmp_path / "src")
    assert audit.resolve_compile_source(records[1], "a.o", tmp_path / "src") is None


def test_malformed_compiler_line_is_reported_not_silently_counted():
    records, rejected = audit.compile_records('clang-19 -c "unterminated -o a.o\n')
    assert not records
    assert rejected[0]["line"] == 1


def test_interleaved_diagnostic_suffix_is_not_an_intact_command():
    records, rejected = audit.compile_records("clang-19 -c a.c -o a.o 17 warnings generated.\n")
    assert records == []
    assert len(rejected) == 1


def test_output_does_not_follow_symlink_or_replace_existing_directory(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        audit.new_directory(link / "new")
    assert not (real / "new").exists()
    with pytest.raises(FileExistsError):
        audit.new_directory(real)


def test_shared_link_requires_actual_whole_archive_bracketing():
    log = 'flang-new-19 -shared -o ../lib.so \\\n-Wl,--whole-archive ../lib.a -Wl,--no-whole-archive \\\n-lm -lpthread\n'
    record = audit.shared_link(log, "lib.so", "lib.a")
    assert record["archive_submission"] == "explicit-whole-archive"
    assert record["libraries"] == ["-lm", "-lpthread"]
    for bad in (log.replace("-Wl,--whole-archive ", ""), log.replace("../lib.a", "-Wl,-rpath,../lib.a"), log + log):
        with pytest.raises(ValueError):
            audit.shared_link(bad, "lib.so", "lib.a")


def test_archive_objects_join_by_exact_name_and_hash_and_preserve_duplicates():
    members = [{"ordinal": 0, "name": "x.o", "sha256": "a"}, {"ordinal": 1, "name": "x.o", "sha256": "b"}]
    objects = [{"path": "one/x.o", "sha256": "a"}, {"path": "two/x.o", "sha256": "b"}, {"path": "other/x.o", "sha256": "a"}]
    joined = audit.join_objects(members, objects)
    assert joined[0]["matching_object_paths"] == ["one/x.o", "other/x.o"]
    assert joined[0]["attribution"] == "ambiguous-identical-object-paths"
    assert joined[1]["matching_object_paths"] == ["two/x.o"]
    with pytest.raises(ValueError, match="unmatched"):
        audit.join_objects(members, objects[:1])


def test_notice_selection_preserves_complete_grant_and_scope():
    raw = b'/* Copyright A\nPermission with conditions.\nDisclaimer. */\nint x;\n/* ordinary */\n'
    blocks = audit.notice_blocks(raw, "a.c")
    assert len(blocks) == 1
    assert blocks[0]["text"].endswith("Disclaimer. */")
    assert blocks[0]["sha256"] == audit.sha(raw[:raw.index(b"\nint")])
    fortran = b'*> Copyright B\n*> Redistribution permitted\n*> Disclaimer.\n      end\n'
    assert "Disclaimer" in audit.notice_blocks(fortran, "b.f")[0]["text"]


def test_section_comparison_keeps_text_changes_and_unlisted_sections():
    left = {".text": {"sha256": "a", "size": 4, "type": 1, "flags": 6}, ".note": {"sha256": "b", "size": 2, "type": 1, "flags": 2}}
    right = {".text": {"sha256": "c", "size": 4, "type": 1, "flags": 6}, ".extra": {"sha256": "d", "size": 3, "type": 1, "flags": 2}}
    compared = audit.compare_sections(left, right)
    assert compared["changed"] == [".text"]
    assert compared["only_left"] == [".note"] and compared["only_right"] == [".extra"]
    assert compared["executable_section_bytes_equal"] is False


def test_committed_packet_matches_reviewed_record_and_rejects_changed_claim(tmp_path):
    packet = SCRIPT.parents[2] / "provenance/license_audit/20261019/openblas-link-lineage"
    checked = audit.verify_packet(packet)
    assert checked["summary"]["archive_members_selected"] == 6951
    assert checked["verification_scope"] == "retained evidence integrity; original inputs not reopened"
    copied = tmp_path / "copy"
    shutil.copytree(packet, copied)
    report = json.loads(gzip.decompress((copied / "lineage.json.gz").read_bytes()))
    report["archive_members"][0]["sha256"] = "0" * 64
    raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    compressed = gzip.compress(raw, mtime=0)
    (copied / "lineage.json.gz").write_bytes(compressed)
    index = json.loads((copied / "index.json").read_bytes())
    index["compressed_sha256"], index["uncompressed_sha256"] = audit.sha(compressed), audit.sha(raw)
    (copied / "index.json").write_text(json.dumps(index))
    with pytest.raises(ValueError, match="reviewed"):
        audit.verify_packet(copied)


def test_packet_notice_mutation_or_extra_file_fails(tmp_path):
    packet = SCRIPT.parents[2] / "provenance/license_audit/20261019/openblas-link-lineage"
    copied = tmp_path / "copy"
    shutil.copytree(packet, copied)
    target = copied / "notices/LICENSE"
    target.write_bytes(target.read_bytes() + b"changed")
    with pytest.raises(ValueError):
        audit.verify_packet(copied)
    extra = tmp_path / "extra"
    shutil.copytree(packet, extra)
    (extra / "unlisted.txt").write_text("unexpected")
    with pytest.raises(ValueError, match="file set"):
        audit.verify_packet(extra)


def test_full_result_cannot_hide_missing_archive_member():
    with pytest.raises(ValueError):
        audit.validate_result({"canary_member": None, "archive_members": [], "summary": {"archive_members_total": 1}})
