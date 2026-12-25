"""Inspect pinned Flang runtime source/grants and archive membership for #1457.

Date: 2026-10-19. Inputs: LLVM release source tar, retained Flang bottle and ledger.
Outputs: exclusive raw inspection directory and optional portable evidence packet.
Passive bytes only; no source evaluation, build, installation or candidate execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from typing import Any


Json = dict[str, Any]
SOURCE_URL = "https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.3/llvm-project-23.1.3.src.tar.xz"
SOURCE_SHA = "c44186a7762ed28954be72e5ff6df9808e0779d4f1bf014ecc4e7e211d31ee34"
SOURCE_ROOT = "llvm-project-23.1.3.src"
BOTTLE_SHA = "db8f5bba7c53468f87e62998bb8c7f7983d54ce918923d9f26df1b0555a705b1"
BOTTLE_ROOT = "flang/23.1.3"
STATIC_MEMBER = "lib/clang/23/lib/darwin/libflang_rt.runtime.a"
STATIC_SHA = "01102e0af9197e94b7255298e0834fc5c08503ca24b57a49eec2ccf86a7718ea"
FORMULA_SHA = "5bf2854457e5b1b136305d59835655e1194dbe16074da02217430d2b0a020cac"
LEDGER = "provenance/license_audit/20261019/incorporation/scipy-macos.json"
LEDGER_SHA = "9a155356c899ddceac03eb03c675c584dd7b2d5ce2f56a810940c0a63b920395"
MAX_MEMBER = 16 * 1024 * 1024
MAX_TOTAL = 96 * 1024 * 1024
MAX_MEMBERS = 10000
PREFIXES = ["flang-rt/lib/runtime/", "flang-rt/lib/quadmath/", "flang-rt/include/", "flang-rt/cmake/",
            "flang/lib/Decimal/", "flang/include/flang/Common/", "flang/include/flang/Decimal/"]
EXACT = ["flang-rt/LICENSE.TXT", "flang/LICENSE.TXT", "llvm/LICENSE.TXT",
         "flang-rt/CMakeLists.txt", "flang-rt/lib/CMakeLists.txt", "flang/CMakeLists.txt",
         "flang/include/flang/ISO_Fortran_binding.h", "compiler-rt/LICENSE.TXT"]
COMPILER_RT_CANDIDATES = ["compiler-rt/lib/builtins/" + name for name in (
    "divdc3.c", "divsc3.c", "fp_lib.h", "int_lib.h", "int_math.h", "int_types.h", "int_util.h", "int_endianness.h")]
EXACT.extend(COMPILER_RT_CANDIDATES)
MARKERS = re.compile(rb"(?i)copyright|SPDX-License|licen[sc]e|permission|redistribut|warranty|public domain|Apache|GPL|BSD|MIT")


def sha(raw: bytes) -> str:
    """Return exact byte SHA256."""
    return hashlib.sha256(raw).hexdigest()


def file_sha(path: Path) -> str:
    """Stream SHA256 without evaluating file content."""
    safe_path(path)
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def safe_path(path: Path) -> None:
    """Refuse symlink traversal through any existing host component."""
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError(f"symlink host path refused: {part.name}")


def relative(name: str) -> str:
    """Accept only canonical nonempty archive-relative names."""
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name or "\\" in name or "\x00" in name:
        raise ValueError("unsafe archive member path")
    return name


def new_destination(path: Path) -> None:
    """Refuse existing destinations, including dangling symlinks."""
    safe_path(path)
    if path.exists():
        raise FileExistsError(path)


def select_sources(archive: Path, expected_sha: str, root: str, prefixes: list[str], exact: list[str]) -> dict[str, bytes]:
    """Read only bounded selected regular tar members after whole-archive pin check."""
    relative(root)
    if file_sha(archive) != expected_sha:
        raise ValueError("source archive pin differs")
    if not prefixes and not exact:
        raise ValueError("empty selected scope")
    for name in exact + [item.rstrip("/") for item in prefixes]:
        relative(name)
    selected: dict[str, bytes] = {}
    total = 0
    with tarfile.open(archive, "r|*") as handle:
        for member in handle:
            if not member.name.startswith(root + "/"):
                continue
            name = member.name[len(root) + 1:]
            if not (name in exact or any(name.startswith(prefix) for prefix in prefixes)):
                continue
            relative(name.rstrip("/") if member.isdir() else name)
            if member.isdir():
                continue
            if name in selected:
                raise ValueError("duplicate selected member")
            if not member.isfile():
                raise ValueError("selected member is not regular")
            if not 0 <= member.size <= MAX_MEMBER or len(selected) >= MAX_MEMBERS:
                raise ValueError("selected member bound exceeded")
            total += member.size
            if total > MAX_TOTAL:
                raise ValueError("selected total byte bound exceeded")
            stream = handle.extractfile(member)
            if stream is None:
                raise ValueError("selected member unreadable")
            with stream:
                body = stream.read(MAX_MEMBER + 1)
            if len(body) != member.size:
                raise ValueError("selected member truncated or bound exceeded")
            selected[name] = body
    if not selected or any(name not in selected for name in exact) or any(not any(name.startswith(prefix) for name in selected) for prefix in prefixes):
        raise ValueError("selected scope missing or empty")
    if file_sha(archive) != expected_sha:
        raise ValueError("source archive pin changed while reading")
    return dict(sorted(selected.items()))


def ar_inventory(raw: bytes) -> list[Json]:
    """Inventory regular BSD/GNU ar payloads, preserving duplicate member ordinals.

    Thin archives refuse: host filesystem references are outside this contract.
    Archive presence is not evidence of extraction into a final linked target.
    """
    if not raw.startswith(b"!<arch>\n"):
        raise ValueError("only regular ar archives supported")
    offset, long_names = 8, b""
    rows: list[Json] = []
    occurrences: Counter[str] = Counter()
    while offset < len(raw):
        header_offset = offset
        header = raw[offset:offset + 60]
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("truncated archive header")
        try:
            raw_name = header[:16].decode("ascii").strip()
            size = int(header[48:58])
        except (UnicodeDecodeError, ValueError) as error:
            raise ValueError("invalid archive header") from error
        offset += 60
        if size < 0 or offset + size + size % 2 > len(raw):
            raise ValueError("truncated archive payload or padding")
        payload = raw[offset:offset + size]
        payload_offset = offset
        offset += size + size % 2
        kind = "unclassified-member"
        name = raw_name
        if raw_name == "//":
            long_names, kind = payload, "long-name-table"
        elif raw_name in {"/", "/SYM64/"}:
            kind = "symbol-table"
        elif raw_name.startswith("#1/"):
            try:
                length = int(raw_name[3:])
            except ValueError as error:
                raise ValueError("invalid BSD member name length") from error
            if not 0 < length <= len(payload):
                raise ValueError("invalid BSD member name length")
            name = payload[:length].rstrip(b"\0").decode("utf-8")
            payload, payload_offset = payload[length:], payload_offset + length
        elif raw_name.startswith("/"):
            ref = raw_name[1:].removesuffix("/").rstrip()
            if not ref.isdigit():
                raise ValueError("invalid GNU member name offset")
            start = int(ref)
            if start >= len(long_names) or (start and long_names[start - 1:start] not in {b"\n", b"\0"}):
                raise ValueError("invalid GNU member name offset")
            end = long_names.find(b"/\n", start)
            if end < 0:
                raise ValueError("unterminated GNU member name")
            name = long_names[start:end].decode("utf-8")
        else:
            name = raw_name.removesuffix("/")
        if not name or "\x00" in name:
            raise ValueError("empty or invalid archive member name")
        if name.startswith("__.SYMDEF"):
            kind = "symbol-table"
        elif kind == "unclassified-member" and len(payload) >= 32 and payload[:4] == b"\xcf\xfa\xed\xfe":
            if int.from_bytes(payload[4:8], "little") == 0x100000C and int.from_bytes(payload[12:16], "little") == 1:
                kind = "arm64-relocatable-object"
        occurrences[name] += 1
        rows.append({"ordinal": len(rows), "name": name, "occurrence": occurrences[name], "kind": kind,
                     "header_offset": header_offset, "payload_offset": payload_offset,
                     "bytes": len(payload), "sha256": sha(payload)})
    if not any(row["kind"] == "arm64-relocatable-object" for row in rows):
        raise ValueError("archive has no ARM64 object members")
    return rows


def leading_comment(name: str, raw: bytes) -> bytes:
    """Retain initial comments in recognized source languages, never directives."""
    offset = len(raw) - len(raw.lstrip(b" \t\r\n"))
    if raw[offset:offset + 2] == b"/*":
        end = raw.find(b"*/", offset + 2)
        return raw[offset:end + 2] if end >= 0 else b""
    if raw[offset:offset + 2] == b"//":
        prefix = b"//"
    elif name.endswith((".f90", ".F90")):
        prefix = b"!"
    elif PurePosixPath(name).name == "CMakeLists.txt" or name.endswith((".cmake", ".cmake.in")):
        prefix = b"#"
    else:
        return b""
    if not raw[offset:].startswith(prefix):
        return b""
    result = []
    for line in raw[offset:].splitlines(keepends=True):
        if not line.lstrip().startswith(prefix):
            break
        result.append(line)
    return b"".join(result)


def source_record(name: str, raw: bytes) -> tuple[Json, dict[str, bytes]]:
    """Preserve literal source notice evidence, never infer an umbrella grant."""
    comment = leading_comment(name, raw)
    row: Json = {"path": name, "sha256": sha(raw), "bytes": len(raw),
                 "grant_assignment": "literal source evidence; no project-wide grant inferred",
                 "keyword_lines": [{"line": line + 1, "text": text.decode("utf-8", errors="replace")}
                                   for line, text in enumerate(raw.splitlines()) if MARKERS.search(text)]}
    excerpts = {}
    if comment:
        output = f"source-comment-blocks/{sha(comment)}.txt"
        excerpts[output] = comment
        start = raw.index(comment)
        row["leading_comment"] = {"sha256": sha(comment), "bytes": len(comment),
                                  "byte_start": start, "byte_end": start + len(comment), "output": output,
                                  "scope": "literal initial comment; not a complete file-specific notice determination"}
    else:
        row["leading_comment"] = None
    row["includes"] = [match.decode() for match in re.findall(rb'^\s*#\s*include\s*[<"]([^>"\n]+)[>"]', raw, re.MULTILINE)]
    return row, excerpts


def cmake_source_sets(raw: bytes) -> dict[str, Json]:
    """Retain three literal source sets without evaluating conditional build logic."""
    sets = {}
    text = raw.decode("utf-8")
    for name in ("supported_sources", "host_sources", "gpu_sources"):
        matches = list(re.finditer(r"\bset\s*\(\s*" + name + r"\s+([^)]*)\)", text))
        if len(matches) != 1:
            raise ValueError("duplicate or ambiguous CMake source set")
        match = matches[0]
        body = re.sub(r"#[^\n]*", "", match[1])
        paths = []
        for item in body.split():
            if item.startswith("${FLANG_SOURCE_DIR}/"):
                path = "flang/" + item.removeprefix("${FLANG_SOURCE_DIR}/")
            elif re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:cpp|c)", item):
                path = "flang-rt/lib/runtime/" + item
            else:
                raise ValueError("unsupported literal CMake source entry")
            paths.append(relative(path))
        if not paths or len(paths) != len(set(paths)):
            raise ValueError("empty or duplicate CMake source entries")
        sets[name] = {"paths": paths, "literal_sha256": sha(match[0].encode()),
                      "line_start": text.count("\n", 0, match.start()) + 1,
                      "line_end": text.count("\n", 0, match.end()) + 1,
                      "status": "literal source-list declaration; configured selection unverified"}
    return sets


def source_candidates(objects: list[Json], paths: list[str]) -> list[Json]:
    """Keep all filename correlations, without declaring original compilation."""
    result = []
    for obj in objects:
        if obj["kind"] != "arm64-relocatable-object":
            continue
        name = PurePosixPath(obj["name"]).name.removesuffix(".o")
        matches = sorted(path for path in paths if PurePosixPath(path).name == name)
        result.append({**obj, "source_name_candidates": matches,
                       "association": "filename correlation only; historical compilation unverified"})
    return result


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def write_new(path: Path, raw: bytes) -> None:
    relative(path.name)
    safe_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)


def inspect(repo: Path, source: Path, bottle: Path, output: Path, packet: Path | None, canary: bool) -> Json:
    """Recheck pinned source/package bytes and emit only new bounded records."""
    new_destination(output)
    if packet is not None:
        new_destination(packet)
        if canary or packet.resolve().is_relative_to(output.resolve()) or output.resolve().is_relative_to(packet.resolve()):
            raise ValueError("packet needs a separate full inspection destination")
    helper = Path(__file__)
    inputs = {"source_archive": source, "bottle_archive": bottle, "historical_ledger": repo / LEDGER, "producer": helper}
    before = {name: file_sha(path) for name, path in inputs.items()}
    if (before["source_archive"], before["bottle_archive"], before["historical_ledger"]) != (SOURCE_SHA, BOTTLE_SHA, LEDGER_SHA):
        raise ValueError("independent input pin differs")
    prefixes, exact = ([], ["flang-rt/LICENSE.TXT"]) if canary else (PREFIXES, EXACT)
    sources = select_sources(source, SOURCE_SHA, SOURCE_ROOT, prefixes, exact)
    package_exact = ["LICENSE.TXT", ".brew/flang.rb"] + ([] if canary else [STATIC_MEMBER])
    package = select_sources(bottle, BOTTLE_SHA, BOTTLE_ROOT, [], package_exact)
    if sha(package[".brew/flang.rb"]) != FORMULA_SHA:
        raise ValueError("formula pin differs")
    if SOURCE_URL.encode() not in package[".brew/flang.rb"] or SOURCE_SHA.encode() not in package[".brew/flang.rb"]:
        raise ValueError("formula source declaration missing")
    rows, materials = [], {}
    for name, raw in sources.items():
        row, excerpts = source_record(name, raw)
        if name in COMPILER_RT_CANDIDATES:
            row["source_role"] = "correlated compiler-helper candidate; historical contribution unverified"
        elif name.startswith("flang-rt/lib/quadmath/"):
            row["source_role"] = "conditional quadmath source; configured inclusion unverified"
        else:
            row["source_role"] = "declared source/header/build context; historical contribution unverified"
        rows.append(row)
        materials.update(excerpts)
        if ("LICENSE" in PurePosixPath(name).name or PurePosixPath(name).name == "CMakeLists.txt"
                or name.endswith(".cmake") or name in COMPILER_RT_CANDIDATES):
            destination = f"selected-source-materials/{name}"
            materials[destination] = raw
            row["full_material_output"] = destination
    archive_rows = []
    if not canary:
        if sha(package[STATIC_MEMBER]) != STATIC_SHA:
            raise ValueError("static archive member pin differs")
        archive_rows = ar_inventory(package[STATIC_MEMBER])
    correlations = source_candidates(archive_rows, list(sources))
    source_sets = {} if canary else cmake_source_sets(sources["flang-rt/lib/runtime/CMakeLists.txt"])
    if not canary and any(path not in sources for row in source_sets.values() for path in row["paths"]):
        raise ValueError("declared runtime source missing from selected source archive")
    for row in correlations:
        row["literal_cmake_sets_by_candidate"] = {
            path: [name for name, record in source_sets.items() if path in record["paths"]]
            for path in row["source_name_candidates"]}
    members = {name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in package.items()}
    materials["formula.rb"] = package[".brew/flang.rb"]
    materials["package-LICENSE.TXT"] = package["LICENSE.TXT"]
    materials["source-inventory.json"] = json_bytes(rows)
    materials["static-archive-members.json"] = json_bytes(archive_rows)
    materials["source-name-correlations.json"] = json_bytes(correlations)
    materials["cmake-source-declarations.json"] = json_bytes(source_sets)
    after = {name: file_sha(path) for name, path in inputs.items()}
    if after != before:
        raise ValueError("input changed during passive inspection")
    receipt: Json = {
        "schema": 1, "issue": 1457, "mode": "one-source-notice-canary" if canary else "bounded-source-and-static-archive",
        "source": {"url": SOURCE_URL, "sha256": SOURCE_SHA, "bytes": source.stat().st_size,
                   "association": "exact formula-declared source archive; historical source consumption unverified"},
        "bottle": {"sha256": BOTTLE_SHA, "root": BOTTLE_ROOT, "selected_members": members},
        "incorporation_record": {"path": LEDGER, "sha256": LEDGER_SHA},
        "producer": {"path": f"scripts/adhoc/{helper.name}", "sha256": before["producer"]},
        "selection": {"prefixes": prefixes, "exact": exact},
        "inputs_before": before, "inputs_after": after, "all_inputs_unchanged": True,
        "counts": {"selected_source_members": len(rows), "archive_entries": len(archive_rows),
                   "archive_arm64_objects": len(correlations),
                   "objects_with_source_name_candidates": sum(bool(row["source_name_candidates"]) for row in correlations),
                   "duplicate_object_names": {name: count for name, count in Counter(row["name"] for row in correlations).items() if count > 1}},
        "materials": {name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in sorted(materials.items())},
        "limits": ["No source code, retained library or candidate wheel was executed, imported, installed or rebuilt.",
                   "Source lists and conditional CMake branches are declarations, not a recovered configured build or compiler dependency closure.",
                   "Static archive membership does not establish archive extraction or code survival in the shipped dynamic runtime or SciPy.",
                   "Filename correlations are not source-to-object proof; original generated inputs, exact compilation and final link map remain unverified.",
                   "The selected compiler-rt helper sources are candidates motivated by symbol observations, not proof of the original helper implementation or archive.",
                   "Literal initial comments and keyword lines are navigation evidence; full applicable per-file grant review remains separate.",
                   "No licence alternative is elected and no compatibility, distribution permission or exhaustive incorporation clearance is asserted."]}
    output.mkdir(parents=True)
    for name, raw in sources.items():
        write_new(output / "source-members" / name, raw)
    for name, raw in package.items():
        write_new(output / "package-members" / name, raw)
    for name, raw in materials.items():
        write_new(output / "packet" / name, raw)
    write_new(output / "packet/receipt.json", json_bytes(receipt))
    if packet is not None:
        packet.mkdir(parents=True)
        for name, raw in materials.items():
            write_new(packet / name, raw)
        write_new(packet / "receipt.json", json_bytes(receipt))
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--bottle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--canary", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect(args.repo_root, args.source, args.bottle, args.output, args.packet, args.canary)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f"Flang source inspection refused: {error}\n")
    print(json.dumps({"mode": result["mode"], "counts": result["counts"], "all_inputs_unchanged": result["all_inputs_unchanged"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
