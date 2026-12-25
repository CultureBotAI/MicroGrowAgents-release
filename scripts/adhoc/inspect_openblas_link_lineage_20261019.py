#!/usr/bin/env python3
"""Inspect retained OpenBLAS source/object/link evidence; #1457, 2026-10-19.

Inputs: pinned Linux build root and source/archive/wheel records. Outputs: exclusive
JSON lineage, full source notices and exact source comment excerpts. All inspection
is passive: no build command, candidate binary, import or installer is executed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex
import struct
import tarfile
from typing import Any
import zipfile

Json = dict[str, Any]
COMMIT = "993fad6aebbce34a97d3f8c34d6d79d35b64cc48"
SOURCE_DIR = "sources/OpenBLAS-" + COMMIT
LIBRARY = "libopenblas_armv8p-r0.3.30"
SOURCE_SHA = "568fc199ac74379e2cc359d2e20c6e6fbcb61f9b2c20fae0897217acdc6f2947"
PINS = {
    "openblas-source.json": "f946786c77eecfebdbec30d4c5ce617afc7b56a1abb5beddcefdd99c2d1db8b8",
    "openblas-build.log.command.json": "6b72027dc31baf516228acb385e0a89cc9accc42c7326b2c9f2a0c9f6bae540c",
    "openblas-build.log": "68d6594d6e1a62f01eb31d267277b08b2f89e8bb8a6d24390ba1d6f85f64d303",
    "openblas-install.log.command.json": "e7aaa1d47c61f954dda3812876e6fbecd4adcd6f52ff0b5e5351c4e8c7e93d78",
    "openblas-install.log": "1fb46b6a1fb6283951314e3d8323d323927ab5fe303ce46571caa2b0d77849f9",
    SOURCE_DIR + ".tar.gz": SOURCE_SHA,
    SOURCE_DIR + "/" + LIBRARY + ".a": "9490de9cb00001887eabd34259206903842cb0ed9c1ca8c3b0b75e192af075ee",
    SOURCE_DIR + "/" + LIBRARY + ".so": "0fc22ba4359864fa1e96a39f2303dde4fd1775e72087a31afb6f00d30869728d",
    "openblas-prefix/lib/" + LIBRARY + ".so": "0fc22ba4359864fa1e96a39f2303dde4fd1775e72087a31afb6f00d30869728d",
}
WHEELS = {
    "numpy": {
        "repaired": ("repaired-wheels/numpy/numpy-2.2.6-cp313-cp313-manylinux_2_38_aarch64.manylinux_2_41_aarch64.whl", "f93c6d52495b223cf62926cc783b027bb408c385723510f08541605815472bfb"),
        "candidate": ("wheels/numpy-2.2.6+mgallvm1-cp313-cp313-manylinux_2_38_aarch64.manylinux_2_41_aarch64.whl", "3610786c1a37149a4ad8cb4d53d16a5e25b76be9482f969c135a420832f1bca8"),
    },
    "scipy": {
        "repaired": ("repaired-wheels/scipy/scipy-1.16.3-cp313-cp313-manylinux_2_39_aarch64.manylinux_2_41_aarch64.whl", "413a1e031ea2ed88f8f6977885fcb7c6ae7c69d9e7c8d5ad44cf77a936e5a42f"),
        "candidate": ("wheels/scipy-1.16.3+mga.flang1-cp313-cp313-manylinux_2_39_aarch64.manylinux_2_41_aarch64.whl", "a91758a1eddd8a246b3c718ef3448f9abc95d96fc3d1b79f823b0c282af7dd3a"),
    },
}
NOTICE_PATHS = ("LICENSE", "GotoBLAS_00License.txt", "lapack-netlib/LICENSE", "lapack-netlib/LAPACKE/LICENSE", "reference/LICENSE", "relapack/LICENSE", "test/LICENSE", "ctest/LICENSE")
REVIEWED_RESULT_DIGEST = "2bdaae24b009b3bb679378151da3766c8eda82f3a5ca39bd6e5c06d80d6d0be1"


def module(name: str) -> Any:
    specification = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    assert specification and specification.loader
    loaded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(loaded)
    return loaded


archive_reader = module("join_linux_link_lineage_20261019")
elf_reader = module("recover_almalinux_libxau_20261019")
reader = module("assemble_notice_collection_1462")


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def new_directory(path: Path) -> None:
    """Create an exclusive output directory without following ancestor symlinks."""
    reader.safe_path(path)
    path.mkdir(parents=True, exist_ok=False)


def logical_lines(log: str) -> list[tuple[int, int, str]]:
    """Join explicit shell continuations, retaining exact source line ranges."""
    result, current, start = [], "", 0
    for number, line in enumerate(log.splitlines(), 1):
        if not current:
            start = number
        if line.endswith("\\"):
            current += line[:-1] + " "
        else:
            result.append((start, number, current + line))
            current = ""
    if current:
        raise ValueError("Unterminated build-log continuation")
    return result


def compile_records(log: str) -> tuple[list[Json], list[Json]]:
    """Parse only intact declared compiler invocations; preserve rejected candidates."""
    records, rejected = [], []
    for start, end, line in logical_lines(log):
        if not re.match(r"^(?:clang-19|flang-new-19)\s", line) or " -c " not in line:
            continue
        try:
            args = shlex.split(line)
            if any(token in {";", "&&", "||", "|", ">", "2>"} for token in args) or args.count("-o") != 1 or args.count("-c") != 1:
                raise ValueError("Ambiguous compiler command")
            output = args[args.index("-o") + 1]
            sources = [token for token in args[1:] if not token.startswith("-") and PurePosixPath(token).suffix in {".c", ".cc", ".cpp", ".S", ".s", ".f", ".F", ".f90", ".F90"}]
            if len(sources) != 1 or not output.endswith(".o"):
                raise ValueError("Ambiguous source/output selection")
            operands = [token for token in args[1:] if not token.startswith("-")]
            if sorted(operands) != sorted([sources[0], output]):
                raise ValueError("Unexpected compiler operands or interleaved diagnostics")
            records.append({"line": start, "end_line": end, "raw_line_sha256": sha(line.encode()), "arguments": args,
                            "source_token": sources[0], "output_token": output})
        except (ValueError, IndexError) as error:
            rejected.append({"line": start, "end_line": end, "raw_line_sha256": sha(line.encode()), "reason": str(error)})
    return records, rejected


def resolve_compile_source(record: Json, object_path: str, source_root: Path) -> str | None:
    """Infer candidate cwd from output suffix, not interleaved make-directory messages."""
    output = PurePosixPath(record["output_token"])
    observed = PurePosixPath(object_path)
    if output.is_absolute() or ".." in output.parts:
        return None
    if tuple(observed.parts[-len(output.parts):]) != output.parts:
        return None
    cwd = PurePosixPath(*observed.parts[:-len(output.parts)])
    candidate = posixpath.normpath(str(cwd / record["source_token"]))
    if candidate.startswith("../") or candidate == ".." or candidate.startswith("/"):
        raise ValueError("Compiler source resolves outside retained source root")
    path = source_root / candidate
    reader.safe_path(path)
    return candidate if path.is_file() else None


def shared_link(log: str, library: str, archive: str) -> Json:
    rows = []
    for start, end, line in logical_lines(log):
        if not line.startswith("flang-new-19 ") or " -shared " not in line:
            continue
        args = shlex.split(line)
        if args.count("-o") != 1 or PurePosixPath(args[args.index("-o") + 1]).name != library:
            continue
        matches = [index for index, token in enumerate(args) if not token.startswith("-") and PurePosixPath(token).name == archive]
        if len(matches) != 1:
            raise ValueError("Expected unique literal archive input")
        at = matches[0]
        if (args.count("-Wl,--whole-archive") != 1 or args.count("-Wl,--no-whole-archive") != 1
                or not args.index("-Wl,--whole-archive") < at < args.index("-Wl,--no-whole-archive")):
            raise ValueError("Archive not explicitly bracketed by whole-archive options")
        rows.append({"line": start, "end_line": end, "arguments": args, "raw_line_sha256": sha(line.encode()),
                     "archive_submission": "explicit-whole-archive", "archive_token": args[at],
                     "libraries": [token for token in args if token.startswith("-l")],
                     "scope": "recorded driver arguments, not reconstructed driver expansion or surviving sections"})
    if len(rows) != 1:
        raise ValueError("Expected unique shared-library link command")
    return rows[0]


def join_objects(members: list[Json], objects: list[Json]) -> list[Json]:
    lookup: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in objects:
        lookup[(PurePosixPath(row["path"]).name, row["sha256"])].append(row["path"])
    result = []
    for member in members:
        matches = sorted(lookup[(PurePosixPath(member["name"]).name, member["sha256"])])
        if not matches:
            raise ValueError("Archive contains unmatched retained object")
        result.append({**member, "matching_object_paths": matches,
                       "attribution": "unique-object-path" if len(matches) == 1 else "ambiguous-identical-object-paths"})
    return result


def notice_blocks(raw: bytes, name: str) -> list[Json]:
    """Retain full lexical comment blocks with legal markers; no licence inference."""
    patterns = [rb"/\*.*?\*/", rb"(?m)^(?:[ \t]*//[^\n]*(?:\n|$))+"]
    if PurePosixPath(name).suffix.lower() in {".f", ".f90"}:
        patterns.append(rb"(?m)^(?:[cC*!][^\n]*(?:\n|$))+")
    found: dict[tuple[int, int], Json] = {}
    for pattern in patterns:
        for match in re.finditer(pattern, raw, re.DOTALL if pattern.startswith(rb"/\*") else 0):
            block = match.group()
            if not re.search(rb"copyright|redistribut|licen[cs]e|permission|public.domain|SPDX", block, re.I):
                continue
            found[match.span()] = {"byte_start": match.start(), "byte_end": match.end(), "sha256": sha(block),
                                   "text": block.decode("utf-8"), "selection": "complete lexical comment block; interpretation pending"}
    return [found[key] for key in sorted(found)]


def compare_sections(left: Json, right: Json) -> Json:
    common = sorted(set(left) & set(right))
    changed = [name for name in common if left[name] != right[name]]
    executable = {name for name, row in left.items() if row["flags"] & 4} | {name for name, row in right.items() if row["flags"] & 4}
    return {"equal": [name for name in common if name not in changed], "changed": changed,
            "only_left": sorted(set(left) - set(right)), "only_right": sorted(set(right) - set(left)),
            "executable_section_bytes_equal": bool(executable) and all(name in left and name in right and left[name] == right[name] for name in executable)}


def inspect(root: Path, output: Path, member_name: str | None = None) -> Json:
    observed: dict[str, str] = {}
    def read(relative: str, expected: str | None = None) -> bytes:
        path = root / relative
        reader.safe_path(path)
        data = path.read_bytes()
        checksum = sha(data)
        if expected is not None and checksum != expected:
            raise ValueError(f"Pinned input differs: {relative}")
        if relative in observed and observed[relative] != checksum:
            raise ValueError("Retained input changed during reading")
        observed[relative] = checksum
        return data

    pinned = {name: read(name, expected) for name, expected in PINS.items()}
    source_record = json.loads(pinned["openblas-source.json"])
    if source_record["commit"] != COMMIT or source_record["sha256"] != SOURCE_SHA:
        raise ValueError("Source declaration differs from selected identity")
    source_root = root / SOURCE_DIR
    log = pinned["openblas-build.log"].decode()
    commands, rejected = compile_records(log)
    link = shared_link(log, LIBRARY + ".so", LIBRARY + ".a")
    members = archive_reader.read_archive(root / SOURCE_DIR / (LIBRARY + ".a"), source_root)
    if member_name:
        selected = [row for row in members if row["name"] == member_name]
        if not selected:
            raise ValueError("Canary member not present")
    else:
        selected = members
    objects = []
    for path in sorted(source_root.rglob("*.o")):
        if not path.is_file():
            continue
        relative = str(path.relative_to(source_root))
        data = read(SOURCE_DIR + "/" + relative)
        if len(data) < 20 or data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", data, 16) != (1, 183):
            raise ValueError("Unexpected retained object architecture/type")
        objects.append({"path": relative, "sha256": sha(data), "bytes": len(data)})
    joined = join_objects(selected, objects)
    by_basename: dict[str, list[Json]] = defaultdict(list)
    for command in commands:
        by_basename[PurePosixPath(command["output_token"]).name].append(command)
    source_paths: set[str] = set()
    for row in joined:
        record_matches = []
        for object_path in row["matching_object_paths"]:
            for command in by_basename[PurePosixPath(object_path).name]:
                source_path = resolve_compile_source(command, object_path, source_root)
                if source_path:
                    source_paths.add(source_path)
                    record_matches.append({"object_path": object_path, "source_path": source_path, "command": command})
        row["compile_record_candidates"] = record_matches
        row["compile_attribution"] = "unique-record-candidate" if len(record_matches) == 1 else "ambiguous-record-candidates" if record_matches else "no-intact-record-resolved"
    # Archive members are never extracted to disk; only selected regular source files are read.
    archive_sources: dict[str, bytes] = {}
    with tarfile.open(root / (SOURCE_DIR + ".tar.gz"), "r:gz") as archive:
        names: set[str] = set()
        for member in archive.getmembers():
            prefix = "OpenBLAS-" + COMMIT + "/"
            if not member.name.startswith(prefix):
                continue
            relative = member.name[len(prefix):]
            if relative not in source_paths and relative not in NOTICE_PATHS:
                continue
            if relative in names or not member.isfile() or member.size > 5_000_000:
                raise ValueError("Ambiguous or nonregular selected source member")
            names.add(relative)
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("Selected source member unreadable")
            archive_sources[relative] = stream.read()
    sources = []
    for name in sorted(source_paths):
        raw = read(SOURCE_DIR + "/" + name)
        original = archive_sources.get(name)
        sources.append({"path": name, "sha256": sha(raw), "bytes": len(raw),
                        "source_archive_member_sha256": sha(original) if original is not None else None,
                        "archive_comparison": "identical" if original == raw else "different" if original is not None else "absent-from-pinned-archive-generated-or-local",
                        "notice_blocks": notice_blocks(raw, name)})
    new_directory(output)
    notices = []
    for name in NOTICE_PATHS:
        if name not in archive_sources:
            raise ValueError("Required full source notice absent")
        raw = archive_sources[name]
        local = read(SOURCE_DIR + "/" + name)
        if raw != local:
            raise ValueError("Retained full notice differs from source archive")
        filename = "notices/" + name.replace("/", "__")
        target = output / filename
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(raw)
        notices.append({"member": "OpenBLAS-" + COMMIT + "/" + name, "sha256": sha(raw), "bytes": len(raw),
                        "output": filename, "scope": "test-only source scope" if name.startswith(("test/", "ctest/")) else "source component notice; actual inclusion scoped by lineage"})
    raw_sections = elf_reader.elf_sections(pinned[SOURCE_DIR + "/" + LIBRARY + ".so"])
    wheel_records = []
    for package, stages in WHEELS.items():
        stage_records = {}
        for stage, (name, expected) in stages.items():
            read(name, expected)
            exact_member = package + ".libs/libopenblas_armv8p-r0-0fc22ba4.3.30.so"
            with zipfile.ZipFile(root / name) as wheel:
                candidates = [info for info in wheel.infolist() if info.filename == exact_member]
                if len(candidates) != 1:
                    raise ValueError("Required unique bundled OpenBLAS member absent")
                raw = wheel.read(candidates[0])
            sections = elf_reader.elf_sections(raw)
            stage_records[stage] = {"wheel": name, "wheel_sha256": expected, "member": exact_member,
                                    "sha256": sha(raw), "bytes": len(raw), "sections": sections,
                                    "raw_section_comparison": compare_sections(raw_sections, sections)}
        if stage_records["repaired"]["sha256"] != stage_records["candidate"]["sha256"]:
            raise ValueError("Candidate bundled library differs from repaired wheel")
        wheel_records.append({"package": package, "stages": stage_records, "repaired_candidate_bytes_identical": True})
    configs = []
    for name in ("Makefile.conf", "config.h"):
        raw = read(SOURCE_DIR + "/" + name)
        configs.append({"path": name, "sha256": sha(raw), "text": raw.decode(),
                        "scope": "retained generated configuration; current bytes not independently timestamped to original compile"})
    for relative, checksum in observed.items():
        if reader.file_digest(root / relative) != checksum:
            raise ValueError("Observed input changed after read")
    counts = Counter(row["compile_attribution"] for row in joined)
    report = {"schema_version": 1, "issue": 1457, "source": source_record, "canary_member": member_name,
              "method": "passive retained records and exact bytes; no candidate execution or rebuild",
              "helper_sha256": reader.file_digest(Path(__file__)),
              "reader_helpers": {name: reader.file_digest(Path(__file__).with_name(name + ".py")) for name in ("join_linux_link_lineage_20261019", "recover_almalinux_libxau_20261019", "assemble_notice_collection_1462")},
              "pinned_inputs": PINS, "observed_inputs": observed, "input_bytes_unchanged": True,
              "recorded_build_command": json.loads(pinned["openblas-build.log.command.json"]),
              "recorded_install_command": json.loads(pinned["openblas-install.log.command.json"]),
              "shared_link": link, "configurations": configs, "archive_members": joined,
              "sources": sources, "full_notices": notices, "raw_elf_sections": raw_sections, "wheel_lineage": wheel_records,
              "rejected_compile_command_lines": rejected,
              "summary": {"archive_members_total": len(members), "archive_members_selected": len(joined), "retained_objects": len(objects),
                          "recognized_compile_commands": len(commands), "rejected_compile_command_lines": len(rejected),
                          "compile_attribution": dict(counts), "unique_resolved_sources": len(sources),
                          "source_archive_status": dict(Counter(row["archive_comparison"] for row in sources))},
              "limits": ["Whole-archive submission is recorded; final symbol/section survival is not reconstructed.",
                         "Compiler source matches are candidates inferred from recorded output tokens and retained object paths; concurrent directory messages are not used.",
                         "Object bytes equal archive members, but current bytes and command records are not signed proof of historical input reads.",
                         "Retained LLVM19 driver use does not resolve its implicit FortranRuntime/FortranDecimal static inputs or original external headers.",
                         "Literal legal-marker comment blocks and full component notices are retained without a complete language parse or licence election.",
                         "No package code, source build or candidate binary was executed; no source or dependency was changed."]}
    (output / "lineage.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def result_digest(report: Json) -> str:
    """Bind the reviewed evidence independently of the producer self-fingerprint."""
    return sha(json.dumps({key: value for key, value in report.items() if key != "helper_sha256"}, sort_keys=True, separators=(",", ":")).encode())


def validate_result(report: Json) -> None:
    """Check full-member coverage and cross-record source/object/hash joins."""
    members = report["archive_members"]
    if (report["canary_member"] is not None or not members
            or [row["ordinal"] for row in members] != list(range(report["summary"]["archive_members_total"]))):
        raise ValueError("Incomplete or duplicated archive member coverage")
    if report["summary"]["archive_members_selected"] != len(members):
        raise ValueError("Member summary differs from records")
    sources = {row["path"]: row for row in report["sources"]}
    if len(sources) != len(report["sources"]) or report["summary"]["unique_resolved_sources"] != len(sources):
        raise ValueError("Duplicated/miscounted source records")
    used_sources: set[str] = set()
    for row in members:
        if not row["matching_object_paths"]:
            raise ValueError("Missing retained object binding")
        for path in row["matching_object_paths"]:
            if report["observed_inputs"].get(SOURCE_DIR + "/" + path) != row["sha256"]:
                raise ValueError("Object/member hash binding differs")
        for candidate in row["compile_record_candidates"]:
            if candidate["object_path"] not in row["matching_object_paths"] or candidate["source_path"] not in sources:
                raise ValueError("Compile candidate references missing object/source")
            used_sources.add(candidate["source_path"])
    if used_sources != set(sources):
        raise ValueError("Source coverage differs from compile candidates")
    if dict(Counter(row["compile_attribution"] for row in members)) != report["summary"]["compile_attribution"]:
        raise ValueError("Compile attribution summary differs")
    for path, row in sources.items():
        if report["observed_inputs"].get(SOURCE_DIR + "/" + path) != row["sha256"]:
            raise ValueError("Source hash binding differs")
        if row["archive_comparison"] == "identical" and row["source_archive_member_sha256"] != row["sha256"]:
            raise ValueError("Source archive equality claim differs")
        for block in row["notice_blocks"]:
            raw = block["text"].encode()
            if sha(raw) != block["sha256"] or len(raw) != block["byte_end"] - block["byte_start"]:
                raise ValueError("Source comment bytes differ")
    for wheel in report["wheel_lineage"]:
        for stage in wheel["stages"].values():
            if compare_sections(report["raw_elf_sections"], stage["sections"]) != stage["raw_section_comparison"]:
                raise ValueError("Section correspondence differs")
        if wheel["stages"]["repaired"]["sha256"] != wheel["stages"]["candidate"]["sha256"]:
            raise ValueError("Wheel library identity differs")


def retain_packet(raw_directory: Path, output: Path) -> None:
    """Retain deterministic compressed exact records and source-bound notice bytes."""
    reader.safe_path(raw_directory)
    raw = (raw_directory / "lineage.json").read_bytes()
    report = json.loads(raw)
    if result_digest(report) != REVIEWED_RESULT_DIGEST:
        raise ValueError("Result differs from reviewed evidence")
    validate_result(report)
    if report["helper_sha256"] != reader.file_digest(Path(__file__)):
        raise ValueError("Producer changed since full run")
    new_directory(output)
    compressed = gzip.compress(raw, mtime=0)
    (output / "lineage.json.gz").write_bytes(compressed)
    files = {}
    for row in report["full_notices"]:
        name = reader.relative(row["output"])
        reader.safe_path(raw_directory / name)
        content = (raw_directory / name).read_bytes()
        if sha(content) != row["sha256"] or len(content) != row["bytes"]:
            raise ValueError("Raw notice differs from bound source bytes")
        target = output / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
        files[name] = {"sha256": row["sha256"], "bytes": row["bytes"]}
    index = {"schema_version": 1, "compressed_sha256": sha(compressed), "uncompressed_sha256": sha(raw),
             "reviewed_result_digest": REVIEWED_RESULT_DIGEST, "helper_sha256": report["helper_sha256"],
             "summary": report["summary"], "notices": files, "allowed_unindexed_file": "README.md"}
    (output / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    verify_packet(output)


def verify_packet(packet: Path) -> Json:
    """Verify portable evidence without reopening or re-deriving original inputs."""
    reader.safe_path(packet)
    for path in packet.rglob("*"):
        reader.safe_path(path)
    index = json.loads((packet / "index.json").read_bytes())
    compressed = (packet / "lineage.json.gz").read_bytes()
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        raw = stream.read(64_000_001)
    if len(raw) > 64_000_000 or sha(compressed) != index["compressed_sha256"] or sha(raw) != index["uncompressed_sha256"]:
        raise ValueError("Compressed or expanded evidence differs")
    report = json.loads(raw)
    if result_digest(report) != REVIEWED_RESULT_DIGEST or index["reviewed_result_digest"] != REVIEWED_RESULT_DIGEST:
        raise ValueError("Evidence differs from reviewed result")
    validate_result(report)
    if index["summary"] != report["summary"] or index["helper_sha256"] != report["helper_sha256"] or index["helper_sha256"] != reader.file_digest(Path(__file__)):
        raise ValueError("Helper or summary differs")
    for name, checksum in report["reader_helpers"].items():
        if reader.file_digest(Path(__file__).with_name(name + ".py")) != checksum:
            raise ValueError("Reader helper differs")
    required = {"index.json", "lineage.json.gz"}
    expected_notices = {row["output"]: {"sha256": row["sha256"], "bytes": row["bytes"]} for row in report["full_notices"]}
    if index["notices"] != expected_notices:
        raise ValueError("Notice inventory differs")
    for name, binding in expected_notices.items():
        reader.relative(name)
        payload = (packet / name).read_bytes()
        if sha(payload) != binding["sha256"] or len(payload) != binding["bytes"]:
            raise ValueError("Notice bytes differ")
        required.add(name)
    observed = {str(path.relative_to(packet)) for path in packet.rglob("*") if path.is_file()}
    if observed not in (required, required | {"README.md"}):
        raise ValueError("Packet file set differs")
    return {"summary": report["summary"], "verification_scope": "retained evidence integrity; original inputs not reopened",
            "uncompressed_sha256": sha(raw)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--member", help="One archive basename for the canary; omitted means every member")
    parser.add_argument("--digest-result", type=Path)
    parser.add_argument("--retain-result", type=Path)
    parser.add_argument("--verify-packet", type=Path)
    args = parser.parse_args()
    if args.digest_result:
        print(result_digest(json.loads(args.digest_result.read_bytes())))
        return
    if args.verify_packet:
        print(json.dumps(verify_packet(args.verify_packet), sort_keys=True))
        return
    if args.retain_result:
        if not args.output:
            parser.error("--retain-result requires --output")
        retain_packet(args.retain_result, args.output)
        return
    if not args.retained_root or not args.output:
        parser.error("Inspection requires --retained-root and --output")
    report = inspect(args.retained_root, args.output, args.member)
    print(json.dumps(report["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
