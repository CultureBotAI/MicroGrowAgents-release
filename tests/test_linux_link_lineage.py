"""Verify passive Linux source/object/archive/wheel joins for issue #1457."""
from __future__ import annotations

import importlib.util
import gzip
import io
import json
from pathlib import Path
import struct
import tarfile
import zipfile

import pytest


SCRIPTS = Path(__file__).parents[1] / "scripts/adhoc"
SPEC = importlib.util.spec_from_file_location("linux_link_lineage", SCRIPTS / "join_linux_link_lineage_20261019.py")
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def object_bytes(label: bytes = b"object") -> bytes:
    data = bytearray(64)
    data[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", data, 16, 1)
    return bytes(data) + label


def ar_header(name: str, size: int) -> bytes:
    return f"{name:<16}{0:<12}{0:<6}{0:<6}{'644':<8}{size:<10}`\n".encode()


def ar_member(name: str, payload: bytes) -> bytes:
    return ar_header(name, len(payload)) + payload + (b"\n" if len(payload) % 2 else b"")


def test_regular_archive_preserves_duplicate_basenames_and_distinct_payloads(tmp_path: Path) -> None:
    first, second = object_bytes(b"first"), object_bytes(b"second")
    archive = tmp_path / "lib.a"
    archive.write_bytes(b"!<arch>\n" + ar_member("same.o/", first) + ar_member("same.o/", second))
    members = audit.read_archive(archive, tmp_path)
    assert [row["name"] for row in members] == ["same.o", "same.o"]
    assert [row["ordinal"] for row in members] == [0, 1]
    assert [row["sha256"] for row in members] == [audit.digest(first), audit.digest(second)]
    expected = [{"path": "one/same.o", "sha256": audit.digest(first)},
                {"path": "two/same.o", "sha256": audit.digest(second)}]
    joined = audit.match_archive_members(members, expected)
    assert joined[0]["possible_object_paths"] == ["one/same.o"]
    assert joined[1]["possible_object_paths"] == ["two/same.o"]


def test_equal_duplicate_members_do_not_invent_unique_path_attribution(tmp_path: Path) -> None:
    payload = object_bytes()
    archive = tmp_path / "lib.a"
    archive.write_bytes(b"!<arch>\n" + ar_member("same.o/", payload) * 2)
    members = audit.read_archive(archive, tmp_path)
    expected = [{"path": name, "sha256": audit.digest(payload)} for name in ("a/same.o", "b/same.o")]
    joined = audit.match_archive_members(members, expected)
    assert all(row["possible_object_paths"] == ["a/same.o", "b/same.o"] for row in joined)
    assert all(row["object_path_attribution"] == "ambiguous-identical-members" for row in joined)
    with pytest.raises(ValueError, match="archive member multiset"):
        audit.match_archive_members(members, expected[:1])


def test_gnu_thin_archive_hashes_external_member_bytes(tmp_path: Path) -> None:
    payload = object_bytes(b"thin")
    (tmp_path / "objects").mkdir()
    obj = tmp_path / "objects/long-member-name.o"
    obj.write_bytes(payload)
    names = b"objects/long-member-name.o/\n"
    archive = tmp_path / "thin.a"
    archive.write_bytes(b"!<thin>\n" + ar_member("//", names) + ar_header("/0", len(payload)))
    members = audit.read_archive(archive, tmp_path)
    assert len(members) == 1
    assert members[0]["storage"] == "thin-external"
    assert members[0]["resolved_path"] == "objects/long-member-name.o"
    assert members[0]["sha256"] == audit.digest(payload)
    joined = audit.match_archive_members(members, [{"path": "objects/long-member-name.o", "sha256": audit.digest(payload)}])
    assert joined[0]["object_path_attribution"] == "exact-thin-member-path"
    obj.write_bytes(payload + b"changed")
    with pytest.raises(ValueError, match="thin member size"):
        audit.read_archive(archive, tmp_path)


def test_thin_archive_refuses_external_symlink_and_path_escape(tmp_path: Path) -> None:
    retained = tmp_path / "retained"
    retained.mkdir()
    outside = tmp_path / "outside.o"
    outside.write_bytes(object_bytes())
    (retained / "escape.o").symlink_to(outside)
    archive = retained / "thin.a"
    for name in ("escape.o/", "../outside.o/"):
        archive.write_bytes(b"!<thin>\n" + ar_header(name, outside.stat().st_size))
        with pytest.raises(ValueError, match="outside retained root"):
            audit.read_archive(archive, retained)


def test_regular_gnu_long_name_and_bsd_extended_name(tmp_path: Path) -> None:
    payload = object_bytes()
    long_name = b"long-object-name.o"
    for member in (ar_member("//", long_name + b"/\n") + ar_member("/0", payload),
                   ar_member(f"#1/{len(long_name)}", long_name + payload)):
        archive = tmp_path / "lib.a"
        archive.write_bytes(b"!<arch>\n" + member)
        row, = audit.read_archive(archive, tmp_path)
        assert row["name"] == long_name.decode()
        assert row["sha256"] == audit.digest(payload)


def test_thin_archive_accepts_padded_slash_terminated_long_name_offset(tmp_path: Path) -> None:
    """Retained SciPy Fortran archives pad the offset before a terminal slash."""
    payload = object_bytes(b"fortran")
    (tmp_path / "long-fortran-source.f.o").write_bytes(payload)
    archive = tmp_path / "libmach.a"
    archive.write_bytes(b"!<thin>\n" + ar_member("//", b"long-fortran-source.f.o/\n")
                        + ar_header("/0             /", len(payload)))
    row, = audit.read_archive(archive, tmp_path)
    assert row["name"] == "long-fortran-source.f.o"
    assert row["sha256"] == audit.digest(payload)


@pytest.mark.parametrize("payload", [b"!<arch>\nshort", b"!<arch>\n" + ar_header("obj.o/", 300) + b"short", b"!<arch>\n"])
def test_empty_or_truncated_archive_refuses_success(tmp_path: Path, payload: bytes) -> None:
    archive = tmp_path / "lib.a"
    archive.write_bytes(payload)
    with pytest.raises(ValueError):
        audit.read_archive(archive, tmp_path)


def test_equal_target_counts_with_different_identities_fail() -> None:
    edges = {"pkg/a.so": {"rule": "c_LINKER"}, "pkg/lib.a": {"rule": "STATIC_LINKER"}}
    intro = [{"type": "shared module", "filename": ["/work/pkg-build/pkg/b.so"]},
             {"type": "static library", "filename": ["/work/pkg-build/pkg/lib.a"]}]
    with pytest.raises(ValueError, match="target identities"):
        audit.reconcile_targets(edges, intro, "/work/pkg-build")
    intro[0]["filename"] = ["/work/pkg-build/./pkg/a.so"]
    result = audit.reconcile_targets(edges, intro, "/work/pkg-build")
    assert result == {"shared": ["pkg/a.so"], "static": ["pkg/lib.a"]}


def test_target_aliases_cannot_hide_duplicate_normalized_identity() -> None:
    edges = {"pkg/a.so": {"rule": "c_LINKER"}, "./pkg/a.so": {"rule": "c_LINKER"}}
    intro = [{"type": "shared module", "filename": ["/work/pkg-build/pkg/a.so"]}]
    with pytest.raises(ValueError, match="duplicate normalized"):
        audit.reconcile_targets(edges, intro, "/work/pkg-build")


def test_wheel_chain_preserves_repair_changes_and_binds_final_audit() -> None:
    raw = {"pkg/a.so": "rawhash", "pkg/lib.a": "archivehash"}
    repaired = {"pkg/a.so": "repairedhash", "pkg/lib.a": "archivehash", "pkg.libs/libdep.so": "dependency"}
    result = audit.join_wheel_members(raw, repaired, dict(repaired), dict(repaired))
    changed, = [row for row in result if row["member"] == "pkg/a.so"]
    assert changed["raw_to_repaired"] == "changed-by-recorded-repair; transformation-not-independently-proven"
    assert changed["repaired_sha256"] == changed["candidate_sha256"]
    added, = [row for row in result if row["member"] == "pkg.libs/libdep.so"]
    assert added["raw_sha256"] is None
    with pytest.raises(ValueError, match="repaired and candidate"):
        audit.join_wheel_members(raw, repaired, {**repaired, "pkg/a.so": "changed"}, repaired)
    with pytest.raises(ValueError, match="candidate audit"):
        audit.join_wheel_members(raw, repaired, repaired, {"pkg/a.so": "repairedhash"})
    with pytest.raises(ValueError, match="raw member missing"):
        audit.join_wheel_members({**raw, "pkg/lost.so": "lost"}, repaired, repaired, repaired)


def test_retained_file_verification_rejects_changed_or_external_input(tmp_path: Path) -> None:
    path = tmp_path / "source.c"
    path.write_bytes(b"original source")
    record = {"historical_path": "/work/source.c", "sha256": audit.digest(path.read_bytes()), "status": "retained-bytes"}
    assert audit.verify_input(record, tmp_path)["sha256"] == record["sha256"]
    path.write_bytes(b"changed source")
    with pytest.raises(ValueError, match="retained input hash"):
        audit.verify_input(record, tmp_path)
    with pytest.raises(ValueError, match="outside retained root"):
        audit.verify_input({**record, "historical_path": "/etc/passwd"}, tmp_path)


def make_join_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """Create real minimal archives, wheels and records without native execution."""
    root = tmp_path / "retained"
    ledgers = tmp_path / "ledgers"
    root.mkdir()
    ledgers.mkdir()
    build = root / "numpy-build"
    (build / "pkg").mkdir(parents=True)
    (build / "meson-info").mkdir()
    source = root / "sources/numpy-0.0"
    source.mkdir(parents=True)
    for name in ("direct.c", "unused.c", "generated.in", "generator.py"):
        (source / name).write_bytes((name + " contents").encode())
    archive_path = root / "sources/numpy-0.0.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        for path in sorted(source.iterdir()):
            data = path.read_bytes()
            item = tarfile.TarInfo("numpy-0.0/" + path.name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
    (build / "pkg/generated.c").write_bytes(b"generated body")
    for name in ("direct.o", "archive.o", "unused.o"):
        (build / "pkg" / name).write_bytes(object_bytes(name.encode()))
    for library, obj in (("lib.a", "archive.o"), ("unused.a", "unused.o")):
        (build / "pkg" / library).write_bytes(b"!<arch>\n" + ar_member(obj + "/", (build / "pkg" / obj).read_bytes()))
    target = bytearray(object_bytes(b"shared"))
    struct.pack_into("<H", target, 16, 3)
    (build / "pkg/module.so").write_bytes(target)
    (build / "build.ninja").write_text(
        "rule c_LINKER\n command = cc $ARGS -o $out $in $LINK_ARGS\n"
        "rule STATIC_LINKER\n command = rm -f $out && ar $LINK_ARGS $out $in\n"
        "build pkg/direct.o: c_COMPILER ../sources/numpy-0.0/direct.c\n"
        "build pkg/archive.o: c_COMPILER pkg/generated.c\n"
        "build pkg/unused.o: c_COMPILER ../sources/numpy-0.0/unused.c\n"
        "build pkg/generated.c: CUSTOM_COMMAND ../sources/numpy-0.0/generated.in | ../sources/numpy-0.0/generator.py\n"
        "build pkg/lib.a: STATIC_LINKER pkg/archive.o\n"
        "build pkg/unused.a: STATIC_LINKER pkg/unused.o\n"
        "build pkg/module.so: c_LINKER pkg/direct.o | pkg/lib.a\n"
        " LINK_ARGS = -shared pkg/lib.a\n"
        "build ../sources/numpy-0.0/direct.c: phony\n"
    )
    nodes = ["pkg/" + name for name in ("direct.o", "archive.o", "unused.o", "generated.c", "lib.a", "unused.a", "module.so")]
    (build / ".ninja_log").write_text("# ninja log v6\n" + "".join(f"0\t1\t1\t{name}\tabcd\n" for name in nodes))
    (build / ".ninja_deps").write_bytes(b"retained dependency log fixture")
    intro = [{"type": "shared module", "filename": ["/work/numpy-build/pkg/module.so"]}]
    intro.extend({"type": "static library", "filename": ["/work/numpy-build/pkg/" + name]} for name in ("lib.a", "unused.a"))
    (build / "meson-info/intro-targets.json").write_text(json.dumps(intro))
    installed = {"/work/numpy-build/pkg/" + name: "/prefix/site-packages/pkg/" + name for name in ("module.so", "lib.a")}
    (build / "meson-info/intro-installed.json").write_text(json.dumps(installed))
    units = []
    inputs = []
    commands = []
    for obj, src in (("direct.o", "../sources/numpy-0.0/direct.c"), ("archive.o", "pkg/generated.c"), ("unused.o", "../sources/numpy-0.0/unused.c")):
        historical_source = "/work/" + str((build / src).resolve().relative_to(root))
        src_path = root / historical_source.removeprefix("/work/")
        row = {"historical_path": historical_source, "status": "retained-bytes", "sha256": audit.hash_file(src_path)}
        if src_path.is_relative_to(source):
            row.update(source_archive_member=src_path.name, source_archive_member_sha256=row["sha256"], source_comparison="equal")
        inputs.append(row)
        command = {"directory": "/work/numpy-build", "output": "pkg/" + obj, "file": src, "command": f"cc -c {src} -o pkg/{obj}"}
        commands.append(command)
        units.append({"source": historical_source, "output": {"path": "/work/numpy-build/pkg/" + obj,
                      "kind": "native-object", "sha256": audit.hash_file(build / "pkg" / obj)},
                      "recorded_command": command["command"], "dependency_record_present": True, "dependencies": [historical_source]})
    (build / "compile_commands.json").write_text(json.dumps(commands))
    wheels = {}
    native = {}
    raw_payloads = {"pkg/module.so": bytes(target), "pkg/lib.a": (build / "pkg/lib.a").read_bytes()}
    final_payloads = {**raw_payloads, "pkg/module.so": bytes(target) + b"recorded relocation"}
    for stage, payloads in (("raw", raw_payloads), ("repaired", final_payloads), ("candidate", final_payloads)):
        wheel = root / f"{stage}.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            for name, payload in payloads.items():
                archive.writestr(name, payload)
        wheels[stage] = {"path": wheel.name, "sha256": audit.hash_file(wheel)}
        native[stage] = {name: audit.digest(payload) for name, payload in payloads.items()}
    (root / "wheel-manifest.json").write_text(json.dumps([wheels["candidate"]]))
    (root / "candidate-audit.json").write_text(json.dumps({"native": [
        {"distribution": "numpy", "path": "pkg/module.so", "sha256": native["candidate"]["pkg/module.so"]}]}))
    bound = [{"member": member, "build_path": "/work/numpy-build/" + member, "build_sha256": value,
              "raw_sha256": value, "matches_build": True} for member, value in native["raw"].items()]
    details = {"inputs.json": inputs, "compilation_database_entries.json": units, "native_members.json": native, "build_to_raw.json": bound}
    expanded = json.dumps(details).encode()
    packed = gzip.compress(expanded)
    detail_path = ledgers / "numpy-linux-build-details.json.gz"
    detail_path.write_bytes(packed)
    history = [build / name for name in ("build.ninja", ".ninja_log", ".ninja_deps", "compile_commands.json", "meson-info/intro-targets.json", "meson-info/intro-installed.json")]
    ledger = {"package": "numpy", "profile": "linux-aarch64-cp313", "details": {
        "file": detail_path.name, "sha256": audit.digest(packed), "uncompressed_sha256": audit.digest(expanded)},
        "build_receipt": {"source": {"url": "https://example.invalid/numpy-0.0.tar.gz", "sha256": audit.hash_file(archive_path)},
                          "historical_record_hashes": [{"path": str(path.relative_to(root)), "sha256": audit.hash_file(path)} for path in history],
                          "detail_hashes": {name: audit.digest((json.dumps(value, indent=2) + "\n").encode()) for name, value in details.items()},
                          "wheels": wheels}}
    (ledgers / "numpy-linux.json").write_text(json.dumps(ledger))
    return root, ledgers


def test_complete_passive_join_preserves_unused_objects_and_generated_sources(tmp_path: Path) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    result = audit.join_package(root, ledgers, "numpy", tmp_path / "result")
    assert result["summary"]["compiled_objects"] == 3
    assert result["compiled_objects_outside_final_shared_inputs"] == ["pkg/unused.o"]
    assert result["compiled_objects"]["pkg/unused.o"]["final_shared_input_scope"] == "outside-final-shared-input-lists"
    generated = result["generated_input_edges"]["pkg/generated.c"]
    assert generated["direct"] == ["/work/sources/numpy-0.0/generated.in"]
    assert generated["implicit"] == ["/work/sources/numpy-0.0/generator.py"]
    assert result["inputs"][generated["direct"][0]]["source_comparison"] == "equal"
    assert result["build_to_raw_wheel"]["pkg/module.so"]["build_sha256"] == result["shared_targets"]["pkg/module.so"]["sha256"]
    assert result["historical_candidate_binding"]["unlisted_static_archive_members"] == ["pkg/lib.a"]
    assert result["shared_targets"]["pkg/module.so"]["final_section_survival"] == "not-established"
    assert result["external_phony_regeneration_nodes"] == ["/work/sources/numpy-0.0/direct.c"]
    with pytest.raises(ValueError, match="Output must be new"):
        audit.join_package(root, ledgers, "numpy", tmp_path / "result")


def test_complete_join_fails_if_generated_source_changed(tmp_path: Path) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    (root / "numpy-build/pkg/generated.c").write_bytes(b"changed")
    with pytest.raises(ValueError, match="retained input hash"):
        audit.join_package(root, ledgers, "numpy", tmp_path / "result")


def test_complete_join_fails_if_committed_details_changed(tmp_path: Path) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    details = ledgers / "numpy-linux-build-details.json.gz"
    details.write_bytes(details.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="Compressed detail hash"):
        audit.join_package(root, ledgers, "numpy", tmp_path / "result")


def change_bound_ninja(root: Path, ledgers: Path, old: str, new: str) -> None:
    """Change a fixture's historical graph and bind its new exact digest."""
    ninja = root / "numpy-build/build.ninja"
    text = ninja.read_text()
    assert old in text
    ninja.write_text(text.replace(old, new))
    ledger_path = ledgers / "numpy-linux.json"
    ledger = json.loads(ledger_path.read_bytes())
    for row in ledger["build_receipt"]["historical_record_hashes"]:
        if row["path"] == "numpy-build/build.ninja":
            row["sha256"] = audit.hash_file(ninja)
    ledger_path.write_text(json.dumps(ledger))


@pytest.mark.parametrize("argument_only", [False, True])
def test_link_submission_uses_command_arguments_not_implicit_prerequisites(tmp_path: Path, argument_only: bool) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    if argument_only:
        change_bound_ninja(root, ledgers, "LINK_ARGS = -shared pkg/lib.a", "LINK_ARGS = -shared pkg/lib.a pkg/unused.a")
    else:
        change_bound_ninja(root, ledgers, "c_LINKER pkg/direct.o | pkg/lib.a", "c_LINKER pkg/direct.o | pkg/lib.a pkg/unused.a")
    result = audit.join_package(root, ledgers, "numpy", tmp_path / "result")
    target = result["shared_targets"]["pkg/module.so"]
    assert ("pkg/unused.a" in target["submitted_static_archives"]) is argument_only
    assert ("pkg/unused.o" in result["compiled_objects_outside_final_shared_inputs"]) is not argument_only


def test_unrecognized_link_rule_cannot_claim_explicit_inputs_were_submitted(tmp_path: Path) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    change_bound_ninja(root, ledgers, "cc $ARGS -o $out $in $LINK_ARGS", "cc $ARGS -o $out $LINK_ARGS")
    with pytest.raises(ValueError, match="link rule"):
        audit.join_package(root, ledgers, "numpy", tmp_path / "result")


def test_rpath_operand_is_not_a_submitted_static_archive(tmp_path: Path) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    change_bound_ninja(root, ledgers, "LINK_ARGS = -shared pkg/lib.a", "LINK_ARGS = -shared pkg/lib.a -Wl,-rpath,pkg/unused.a")
    result = audit.join_package(root, ledgers, "numpy", tmp_path / "result")
    assert result["compiled_objects_outside_final_shared_inputs"] == ["pkg/unused.o"]
    target = result["shared_targets"]["pkg/module.so"]
    assert target["submitted_static_archives"] == ["pkg/lib.a"]


def test_response_file_link_rule_tracks_literal_paths_and_separates_library_search() -> None:
    rule = {"command": "clang-19 @$out.rsp", "rspfile": "$out.rsp",
            "rspfile_content": "$ARGS -o $out $in $LINK_ARGS"}
    edge = {"direct": ["pkg/direct.o"]}
    bindings = {"ARGS": "-shared", "LINK_ARGS": "'path$ with$ spaces/lib.a' -Wl,pkg/second.a -lm '-Wl,-rpath,$$ORIGIN'"}
    row = audit.verify_link_command("c_LINKER_RSP", edge, rule, bindings, {})
    assert row["literal_object_archive_inputs"] == ["pkg/direct.o", "path with spaces/lib.a", "pkg/second.a"]
    assert row["library_search_arguments"] == ["-lm"]
    assert row["link_args"][-1] == "-Wl,-rpath,$ORIGIN"
    with pytest.raises(ValueError, match="response-file link rule"):
        audit.verify_link_command("c_LINKER_RSP", edge, {**rule, "rspfile_content": "$ARGS $LINK_ARGS"}, bindings, {})


@pytest.mark.parametrize("value", ["$UNRESOLVED/pkg.a", "@external.rsp", "pkg.a && other-command"])
def test_unresolved_link_arguments_refuse_success(value: str) -> None:
    with pytest.raises(ValueError, match="link arguments"):
        audit.literal_arguments(value)


def test_bound_bundle_can_sort_keys_without_recreating_original_json_bytes(tmp_path: Path) -> None:
    _, ledgers = make_join_fixture(tmp_path)
    path = ledgers / "numpy-linux.json"
    ledger = json.loads(path.read_bytes())
    detail_path = ledgers / ledger["details"]["file"]
    expanded = json.dumps(json.loads(gzip.decompress(detail_path.read_bytes())), sort_keys=True).encode()
    packed = gzip.compress(expanded)
    detail_path.write_bytes(packed)
    ledger["details"].update(sha256=audit.digest(packed), uncompressed_sha256=audit.digest(expanded))
    path.write_text(json.dumps(ledger))
    loaded, details = audit.load_details(path)
    assert loaded["build_receipt"]["detail_hashes"] == ledger["build_receipt"]["detail_hashes"]
    assert set(details) == set(ledger["build_receipt"]["detail_hashes"])


def test_changed_detail_values_do_not_pass_as_equivalent_serialization(tmp_path: Path) -> None:
    root, ledgers = make_join_fixture(tmp_path)
    path = ledgers / "numpy-linux.json"
    ledger = json.loads(path.read_bytes())
    detail_path = ledgers / ledger["details"]["file"]
    details = json.loads(gzip.decompress(detail_path.read_bytes()))
    details["inputs.json"][0]["sha256"] = "0" * 64
    expanded = json.dumps(details, sort_keys=True).encode()
    packed = gzip.compress(expanded)
    detail_path.write_bytes(packed)
    ledger["details"].update(sha256=audit.digest(packed), uncompressed_sha256=audit.digest(expanded))
    path.write_text(json.dumps(ledger))
    with pytest.raises(ValueError, match="retained input hash"):
        audit.join_package(root, ledgers, "numpy", tmp_path / "result")
