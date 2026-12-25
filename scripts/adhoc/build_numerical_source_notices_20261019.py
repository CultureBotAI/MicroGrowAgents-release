"""Retain bounded numerical source grants and roles for #1457/#1462 (2026-10-19).

Inputs: three exact local source archives and pinned retained Linux/macOS records.
Outputs: a NEW supplementary packet of literal notices and source/role bindings.
No candidate execution, rebuild, licence election or complete delivery-notice claim.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import tarfile
from pathlib import Path, PurePosixPath
from typing import Any

Json = dict[str, Any]
SCHEMA = "mga-numerical-source-notices-v1"
BASE = Path("provenance/license_audit/20261019")
INDEX_SHA = "36535ffbbc0a225876a515a29a6312d4c560b4a6f7885bcfad39ae6e5818eb45"
MAX_MEMBER = 8 * 1024 * 1024
PACKAGES = {
    "numpy": ("numpy-2.2.6", "e29554e2bef54a90aa5cc07da6ce955accb83f21ab5de01a62c8478897b264fd",
              "dce8b9e6041ef9c26e40e3856caae9360492b16b51175ea2ff9b403ebb28d3be"),
    "scipy": ("scipy-1.16.3", "01e87659402762f43bd2fee13370553a17ada367d42e7487800bf2916535aecb",
              "9a155356c899ddceac03eb03c675c584dd7b2d5ce2f56a810940c0a63b920395"),
    "scikit-learn": ("scikit_learn-1.8.0", "9bccbb3b40e3de10351f8f5068e105d0f4083b1a65fa07b6634fbc401a6287fd",
                     "590f61d4f23067271b4d2e72a383f539240d62f4dac96eb503d58f86e48f44f8"),
}


def group(identifier: str, terms: str, members: list[str], markers: list[str],
          whole_notices: list[str] | None = None, missing_references: list[str] | None = None) -> Json:
    """Declare a bounded source scope; alternatives remain unelected."""
    return {"id": identifier, "declared_terms": terms, "elected_license": None,
            "members": members, "required_notice_markers": markers,
            "whole_notices": whole_notices or [], "missing_references": missing_references or []}


NPYMATH = "numpy/_core/src/npymath/"
FMM = "scipy/io/_fast_matrix_market/fast_matrix_market/"
TRLIB = "scipy/optimize/_trlib/"
SELECTION = {
    "numpy": [
        group("sun-msun", "Sun permission notice; retain exact notice, no SPDX election",
              [NPYMATH + "npy_math_private.h", NPYMATH + "npy_math_internal.h.src"],
              ["Sun Microsystems", "provided that this notice", "is preserved"]),
        group("freebsd-complex-math", "BSD-2-Clause-style FreeBSD msun grant; exact text retained",
              [NPYMATH + "npy_math_complex.c.src"], ["David Schultz", "Stephen Montgomery-Smith", "Redistributions in binary form"]),
        group("quickselect-attribution", "Attribution to public-domain predecessor; not a grant for the entire modified file",
              ["numpy/_core/src/npysort/selection.cpp"], ["loosely based", "Nicolas Devillard", "public domain"]),
    ],
    "scipy": [
        group("trlib", "MIT", [TRLIB + name for name in (
            "trlib.h", "trlib_private.h", "trlib_krylov.c", "trlib_eigen_inverse.c",
            "trlib_leftmost.c", "trlib_quadratic_zero.c", "trlib_tri_factor.c",
            "trlib/trlib_types.h", "trlib/trlib_eigen_inverse.h", "trlib/trlib_krylov.h",
            "trlib/trlib_leftmost.h", "trlib/trlib_quadratic_zero.h", "trlib/trlib_tri_factor.h")],
              ["MIT License", "Felix Lenders", "permission notice"]),
        group("optimal-leaf-ordering", "MIT for adapted Polo code; preserve source attribution",
              ["scipy/cluster/_optimal_leaf_ordering.pyx"], ["MIT License", "Adrian Veres", "permission notice"]),
        group("fast-float", "Apache-2.0 OR MIT OR BSL-1.0",
              [FMM + "dependencies/fast_float/include/fast_float/fast_float.h"],
              ["Apache License", "MIT License or the Boost License", "permission notice"],
              [FMM + "dependencies/fast_float/LICENSE-MIT"]),
        group("ryu", "Apache-2.0 OR BSL-1.0", [FMM + "dependencies/ryu/ryu/" + name for name in (
            "ryu.h", "common.h", "f2s.c", "f2s_intrinsics.h", "d2s_full_table.h", "digit_table.h",
            "d2s.c", "d2s_intrinsics.h", "d2fixed.c", "d2fixed_full_table.h")],
              ["Apache License", "Alternatively", "Boost Software License"],
              [FMM + "dependencies/ryu/LICENSE-Boost"], [FMM + "dependencies/ryu/LICENSE-Apache"]),
        group("task-thread-pool", "BSD-2-Clause OR MIT OR BSL-1.0",
              [FMM + "include/fast_matrix_market/thirdparty/task_thread_pool.hpp"],
              ["BSD-2-Clause OR MIT OR BSL-1.0", "Adam Lugowski", "Boost Software License 1.0"]),
    ],
    "scikit-learn": [
        group("murmurhash3", "Author-declared public domain; retain declaration, no jurisdictional conclusion",
              ["sklearn/utils/src/MurmurHash3.cpp", "sklearn/utils/src/MurmurHash3.h"],
              ["Austin Appleby", "public", "disclaims copyright"]),
    ],
}
LIMITS = [
    "This is a bounded source-grant supplement, not a complete delivery notice or licence approval.",
    "Declared alternatives remain unelected; retaining a notice does not choose a release licence.",
    "Linux roles are rejoined from independently pinned retained reports; original build inspection is not rerun.",
    "Submitted archive candidates are not proven extracted members; final section survival is not established.",
    "A source/header dependency does not establish survival of copyrightable material in the final binary.",
    "macOS corresponding member names and matching-release source archives do not establish historical input bytes.",
    "Original compiler/SDK/CPython/external-header equality and complete runtime incorporation remain unresolved.",
    "Existing source-specific and compiler-runtime notices remain applicable review records; this supplement does not replace them.",
]


def sha(raw: bytes) -> str:
    """Hash exact retained bytes."""
    return hashlib.sha256(raw).hexdigest()


def safe_path(path: Path) -> None:
    """Refuse filesystem symlinks, including ancestors."""
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"symlink path refused: {path}")


def relative(value: str) -> str:
    """Require a canonical POSIX relative path."""
    path = PurePosixPath(value)
    if not value or value == "." or "\\" in value or path.is_absolute() or str(path) != value or ".." in path.parts:
        raise ValueError(f"unsafe path: {value!r}")
    return value


def file_sha(path: Path) -> str:
    """Stream a regular local file without following a symlink."""
    safe_path(path)
    if not path.is_file():
        raise ValueError(f"not a regular file: {path}")
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def pinned(path: Path, expected: str) -> bytes:
    """Read an independently pinned evidence file."""
    safe_path(path)
    raw = path.read_bytes()
    if sha(raw) != expected:
        raise ValueError(f"input hash mismatch: {path}")
    return raw


def read_sources(path: Path, expected_sha: str, root: str, members: list[str],
                 required_absent: list[str] | None = None) -> dict[str, bytes]:
    """Read exact regular members of a pinned tarball without extracting files."""
    relative(root)
    if not members or len(set(members)) != len(members):
        raise ValueError("empty or duplicate selected member set")
    names = {root + "/" + relative(member): member for member in members}
    absent = {root + "/" + relative(member) for member in required_absent or []}
    if file_sha(path) != expected_sha:
        raise ValueError("source archive hash mismatch")
    selected: dict[str, bytes] = {}
    with tarfile.open(path) as archive:
        for member in archive:
            if member.name in absent:
                raise ValueError(f"notice recorded absent is present: {member.name}")
            if member.name not in names:
                continue
            key = names[member.name]
            if key in selected or not member.isfile() or member.size > MAX_MEMBER:
                raise ValueError(f"ambiguous or nonregular selected member: {key}")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(f"unreadable member: {key}")
            with stream:
                raw = stream.read(MAX_MEMBER + 1)
            if len(raw) != member.size:
                raise ValueError(f"member size mismatch: {key}")
            selected[key] = raw
    if set(selected) != set(members):
        raise ValueError(f"missing selected source members: {sorted(set(members) - set(selected))}")
    if file_sha(path) != expected_sha:
        raise ValueError("source archive hash changed while reading")
    return selected


def leading_notice(raw: bytes, markers: list[str], *, python_comments: bool = False) -> bytes:
    """Retain the complete leading comment group; never scan code/string literals."""
    offset = 0
    comments = 0
    while offset < len(raw):
        whitespace = re.match(rb"\s*", raw[offset:])
        assert whitespace is not None
        offset += whitespace.end()
        if raw.startswith(b"/*", offset):
            end = raw.find(b"*/", offset + 2)
            if end < 0:
                raise ValueError("unterminated leading comment")
            offset = end + 2
        elif raw.startswith(b"//", offset) or (python_comments and raw.startswith(b"#", offset)):
            end = raw.find(b"\n", offset)
            offset = len(raw) if end < 0 else end + 1
        else:
            break
        comments += 1
    notice = raw[:offset]
    if not comments or not markers or any(marker.encode() not in notice for marker in markers):
        raise ValueError("leading notice marker missing")
    return notice


def source_roles(report: Json, member: str, expected_sha: str, source_root: str) -> list[Json]:
    """Join exact source identity to distinct compile, header and retained link roles."""
    source = "/work/sources/" + source_root + "/" + relative(member)
    identity = report["inputs"].get(source, {})
    if any(identity.get(key) != value for key, value in {
        "source_archive_member": member, "sha256": expected_sha,
        "source_archive_member_sha256": expected_sha, "source_comparison": "equal",
    }.items()):
        raise ValueError(f"source identity differs from pinned lineage: {member}")
    generation = {row["output_input_record"]: row["direct"]
                  for row in report["generated_input_edges"].values()}

    def derives(path: str, active: frozenset[str] = frozenset()) -> bool:
        if path == source:
            return True
        if path in active:
            raise ValueError("cycle in generated source relationships")
        return any(derives(p, active | {path}) for p in generation.get(path, []))

    rows: list[Json] = []
    for name, obj in sorted(report["compiled_objects"].items()):
        if obj["source"] == source:
            role = "direct-translation-unit"
        elif derives(obj["source"]):
            role = "generated-translation-unit-input"
        elif source in obj["dependencies"]:
            role = "recorded-header-dependency"
        elif any(derives(p) for p in obj["dependencies"]):
            role = "generated-header-dependency-input"
        else:
            continue
        direct = sorted(target for target, link in report["shared_targets"].items() if name in link["direct_object_inputs"])
        candidates = sorted(target for target, link in report["shared_targets"].items() if name in link["archive_object_candidates"])
        archive_hashes = set()
        archive_names = []
        for archive_name, archive in report["archives"].items():
            if any(report["package"] + "-build/" + name in record["possible_object_paths"]
                   and record["sha256"] == obj["output"]["sha256"] for record in archive["members"]):
                archive_hashes.add(archive["sha256"])
                archive_names.append(archive_name)
        shipped = sorted(row["member"] for row in report["wheel_payload_lineage"]
                         if row["member"].endswith(".a") and row["raw_sha256"] in archive_hashes)
        rows.append({"object": name, "object_sha256": obj["output"]["sha256"], "source_role": role,
                     "direct_shared_targets": direct, "archive_candidate_shared_targets": candidates,
                     "containing_archives": sorted(archive_names), "separately_shipped_archives": shipped,
                     "outside_shared_link_input_lists": not (direct or candidates),
                     "final_section_survival": "not-established"})
    if not rows:
        raise ValueError(f"selected source has no retained object/dependency role: {member}")
    return rows


def package_record(package: str, archive_dir: Path, repository: Path, lineage_index: Json,
                   observed: dict[Path, str], payload: dict[str, bytes]) -> Json:
    """Rehash source and retained evidence, then produce one bounded package record."""
    root, archive_sha, mac_sha = PACKAGES[package]
    archive = archive_dir / (root + ".tar.gz")
    index_row = lineage_index["packages"][package]
    packed_path = repository / BASE / "link-lineage" / relative(index_row["file"])
    packed = pinned(packed_path, index_row["compressed_sha256"])
    raw = gzip.decompress(packed)
    if sha(raw) != index_row["uncompressed_sha256"]:
        raise ValueError("expanded lineage hash mismatch")
    report: Json = json.loads(raw)
    if (report["package"], report["profile"], report["source_archive"]["sha256"]) != (package, "linux-aarch64-cp313", archive_sha):
        raise ValueError("lineage package/source/profile mismatch")
    mac_path = repository / BASE / "incorporation" / (package + "-macos.json")
    mac: Json = json.loads(pinned(mac_path, mac_sha))
    if (mac["package"], mac["profile"], mac["source_archive"]["archive_sha256"]) != (package, "macos-arm64-cp313", archive_sha):
        raise ValueError("macOS package/source/profile mismatch")
    selected = [member for spec in SELECTION[package] for member in (*spec["members"], *spec["whole_notices"])]
    absent = [member for spec in SELECTION[package] for member in spec["missing_references"]]
    sources = read_sources(archive, archive_sha, root, selected, absent)
    observed.update({archive: archive_sha, packed_path: index_row["compressed_sha256"], mac_path: mac_sha})
    components = []
    for spec in SELECTION[package]:
        source_records = []
        targets: set[str] = set()
        for member in spec["members"]:
            source = sources[member]
            notice = leading_notice(source, spec["required_notice_markers"], python_comments=member.endswith(".pyx"))
            name = f"notices/{package}/{spec['id']}/{sha(notice)}.txt"
            payload[name] = notice
            roles = source_roles(report, member, sha(source), root)
            for role in roles:
                targets.update(role["direct_shared_targets"])
                targets.update(role["archive_candidate_shared_targets"])
                targets.update(role["separately_shipped_archives"])
            source_records.append({"member": root + "/" + member, "source_sha256": sha(source),
                                   "notice": name, "notice_sha256": sha(notice),
                                   "selection": {"kind": "complete-leading-comment-group", "offset": 0, "bytes": len(notice)},
                                   "linux_roles": roles})
        whole = []
        for member in spec["whole_notices"]:
            name = f"notices/{package}/{spec['id']}/{Path(member).name}.txt"
            payload[name] = sources[member]
            whole.append({"member": root + "/" + member, "sha256": sha(sources[member]), "file": name,
                          "role": "whole source notice; not a compiled input claim"})
        corresponding = {target.replace(".cpython-313-aarch64-linux-gnu.so", ".cpython-313-darwin.so") for target in targets}
        mac_members = [{key: row[key] for key in ("member", "sha256", "kind")}
                       for row in mac["native_members"] if row["member"] in corresponding]
        components.append({**{k: spec[k] for k in ("id", "declared_terms", "elected_license")},
                           "source_records": source_records, "whole_source_notices": whole,
                           "unavailable_referenced_notices": [
                               {"member": root + "/" + member,
                                "status": "exact member absent from pinned source archive; referenced alternative remains unelected",
                                "action": "resolve complete text and applicable route during delivery-notice review"}
                               for member in spec["missing_references"]],
                           "macos_corresponding_members": mac_members,
                           "macos_relation": "member-name correspondence and matching-release source only; historical source/object identity not established"})
    return {"package": package, "source_archive": report["source_archive"], "components": components,
            "linux_lineage": {"path": str(BASE / "link-lineage" / index_row["file"]),
                              "compressed_sha256": index_row["compressed_sha256"], "expanded_sha256": sha(raw)},
            "linux_wheel_payload_bindings_from_pinned_record": report["wheel_payload_lineage"],
            "linux_candidate_record_binding": report["historical_candidate_binding"],
            "macos_ledger": {"path": str(BASE / "incorporation" / (package + "-macos.json")), "sha256": mac_sha},
            "macos_wheel": mac["wheel"], "macos_original_source_status": mac["source_status"]}


def write_packet(output: Path, record: Json, payload: dict[str, bytes]) -> Json:
    """Exclusively retain payload bytes and a deterministic receipt."""
    safe_path(output)
    if output.exists():
        raise FileExistsError(output)
    for name in payload:
        relative(name)
        if name == "receipt.json":
            raise ValueError("reserved payload path")
    result = {**record, "files": {name: sha(raw) for name, raw in sorted(payload.items())}}
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in sorted(payload.items()):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    raw_record = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with (output / "receipt.json").open("xb") as stream:
        stream.write(raw_record)
    verify_packet(output, sha(raw_record))
    return result


def verify_packet(output: Path, reviewed_receipt_sha: str) -> Json:
    """Recheck a separately reviewed receipt and payload bytes, not source extraction."""
    safe_path(output)
    raw = pinned(output / "receipt.json", reviewed_receipt_sha)
    record: Json = json.loads(raw)
    if record.get("schema") != SCHEMA or not record.get("files"):
        raise ValueError("invalid or empty packet receipt")
    expected = {"receipt.json", *record["files"]}
    actual = set()
    for path in output.rglob("*"):
        safe_path(path)
        if path.is_file():
            actual.add(path.relative_to(output).as_posix())
    if actual != expected:
        raise ValueError("payload file set differs")
    for name, digest in record["files"].items():
        if file_sha(output / relative(name)) != digest:
            raise ValueError(f"payload hash differs: {name}")
    return {"scope": "independently pinned reviewed receipt and exact payload bytes; original archives not reread",
            "receipt_sha256": sha(raw), "files": len(record["files"])}


def build(archive_dir: Path, repository: Path, output: Path, packages: list[str]) -> Json:
    """Canary or batch selected packages after preflight, then verify unchanged inputs."""
    safe_path(output)
    if output.exists():
        raise FileExistsError(output)
    if not packages or len(set(packages)) != len(packages) or set(packages) - set(PACKAGES):
        raise ValueError("empty, duplicate or unknown package selection")
    index_path = repository / BASE / "link-lineage/index.json"
    index: Json = json.loads(pinned(index_path, INDEX_SHA))
    observed = {index_path: INDEX_SHA}
    payload: dict[str, bytes] = {}
    records = [package_record(p, archive_dir, repository, index, observed, payload) for p in sorted(packages)]
    for path, expected in observed.items():
        if file_sha(path) != expected:
            raise ValueError("consumed input changed before output")
    record = {"schema": SCHEMA, "date": "2026-10-19", "issues": [1457, 1462],
              "status": "draft source-grant supplement", "licensing_approval": "pending",
              "incorporation_complete": False, "complete_delivery_notice": False,
              "candidate_executed": False, "limits": LIMITS, "packages": records,
              "helper_sha256": file_sha(Path(__file__)), "selection_sha256": sha(json.dumps(SELECTION, sort_keys=True).encode()),
              "lineage_index_sha256": INDEX_SHA,
              "consumed_inputs": [{"filename": path.name, "sha256": expected} for path, expected in sorted(observed.items())],
              "input_hashes_rechecked_before_output": True}
    write_packet(output, record, payload)
    for path, expected in observed.items():
        if file_sha(path) != expected:
            raise ValueError("consumed input changed after output; packet not accepted")
    return {"packages": sorted(packages), "files": len(payload), "receipt_sha256": file_sha(output / "receipt.json"),
            "input_hashes_rechecked_after_output": True, "limits": LIMITS}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--package", action="append", choices=sorted(PACKAGES))
    parser.add_argument("--reviewed-receipt-sha")
    args = parser.parse_args()
    if args.reviewed_receipt_sha:
        if args.archive_dir or args.package:
            parser.error("verification does not accept archives/packages")
        result = verify_packet(args.output, args.reviewed_receipt_sha)
    else:
        if args.archive_dir is None:
            parser.error("building requires --archive-dir")
        result = build(args.archive_dir, args.repository, args.output, args.package or sorted(PACKAGES))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
