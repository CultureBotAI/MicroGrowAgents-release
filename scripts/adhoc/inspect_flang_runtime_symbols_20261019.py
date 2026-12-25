#!/usr/bin/env python3
"""Inspect retained Flang runtime symbols passively for #1457, 2026-10-19.

Inputs: exact cached runtime members, selected wheel runtime and LLVM bottle.
Outputs: new native-tool logs and a portable observation receipt. No code execution,
installation or build of candidate artifacts; symbol names do not identify source bytes.
"""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
from typing import Any

from scripts.adhoc.assemble_notice_collection_1462 import (
    digest, file_digest, read_member, safe_path,
)

Json = dict[str, Any]
PINS = {
    "package-runtime": "2698356275a396448ad1025314e410284beff3bd65ea0fa17e607ad14adad2d5",
    "wheel-runtime": "381b0819d71c5f5daa61c8b923d4f8a30f06e5544735ad5246791ae99fe2fb86",
    "package-static": "01102e0af9197e94b7255298e0834fc5c08503ca24b57a49eec2ccf86a7718ea",
    "llvm-bottle": "569a3ec02072ac72fe0709bb596485256da6f2337ee0141de47222866b5952f8",
}
BUILTINS_MEMBER = "llvm/23.1.3_1/lib/clang/23/lib/darwin/libclang_rt.osx.a"
TARGET_SYMBOLS = (
    "___divdc3", "___divsc3", "___muldc3", "___mulsc3", "_backtrace",
    "_backtrace_symbols", "_ConvertDoubleToDecimal", "_ConvertDecimalToDouble",
)
LIMITS = [
    "Passive native-tool observations of exact pinned artifacts, not execution or reconstruction of a historical build.",
    "A static archive member or matching symbol name does not prove extraction into the shipped dylib, byte equality, source version, or grant applicability.",
    "The cached LLVM compiler package is a separately acquired candidate provider; no claim it supplied these two defined helpers is made.",
    "Absence of queried symbol markers or a dynamic dependency is not proof that source code was excluded; hidden, renamed, inlined and statically incorporated code remain possible.",
    "The 88 separately inventoried Flang static objects are not an exhaustive inventory of the shared runtime's source inputs.",
    "Tool executable hashes bind the invoked macOS dispatchers; their reported versions are retained, not a complete toolchain provenance reconstruction.",
]


def bind_input(path: Path, expected: str) -> Json:
    """Refuse symlinks and bind exact passive input bytes."""
    actual = file_digest(path)
    if actual != expected:
        raise ValueError("input identity differs from the independently retained pin")
    return {"sha256": actual, "bytes": path.stat().st_size}


def parse_symbols(text: str, *, archive: bool = False) -> list[Json]:
    """Parse complete Apple nm -m records, preserving definition and member scope."""
    rows: list[Json] = []
    member: str | None = None
    expression = re.compile(
        r"^(?:(?P<address>[0-9a-fA-F]+)\s+)?(?P<section>\([^)]*\))\s+"
        r"(?P<flags>.+?)\s+(?P<symbol>\S+?)(?:\s+\(from (?P<provider>[^)]+)\))?$"
    )
    for line, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped:
            continue
        heading = re.fullmatch(r"(?:[^()]+\.a\()?([^():]+\.o)\)?:", stripped)
        if heading is not None:
            if not archive:
                raise ValueError("unexpected archive member in dylib output")
            member = heading[1]
            continue
        match = expression.fullmatch(stripped)
        if match is None or (archive and member is None):
            raise ValueError(f"unrecognized or unscoped nm record at line {line}")
        values = match.groupdict()
        undefined = values["section"] == "(undefined)"
        if undefined == (values["address"] is not None):
            raise ValueError("nm address and definition classification disagree")
        rows.append({"line": line, "member": member, "symbol": values["symbol"],
                     "defined": not undefined, "address_hex": values["address"],
                     "section": values["section"], "flags": values["flags"],
                     "provider": values["provider"]})
    if not rows:
        raise ValueError("no symbol records observed")
    return rows


def selected_symbols(rows: list[Json], names: tuple[str, ...]) -> Json:
    """Retain every matching record; an empty match list is only a query observation."""
    return {name: [row for row in rows if row["symbol"] == name] for name in names}


def symbol_observations(rows: list[Json]) -> Json:
    """Describe parsed records without treating marker queries as source exclusions."""
    return {
        "scope": "complete retained nm output, not an exhaustive source inventory",
        "symbol_record_count": len(rows), "selected_symbols": selected_symbols(rows, TARGET_SYMBOLS),
        "undefined_symbols": [row for row in rows if not row["defined"]],
        "query_markers": {marker: [row["line"] for row in rows if marker.lower() in row["symbol"].lower()]
                          for marker in ("quadmath", "FortranFloat128Math", "Fortran7decimal")},
    }


def parse_dependencies(text: str) -> Json:
    """Distinguish a dylib's install name from its actual recorded dependencies."""
    lines = text.splitlines()
    if not lines or not lines[0].endswith(":"):
        raise ValueError("missing otool artifact heading")
    rows = []
    expression = re.compile(r"^\s+(.+) \(compatibility version ([^,]+), current version ([^)]+)\)$")
    for line in lines[1:]:
        match = expression.fullmatch(line)
        if match is None:
            raise ValueError("unexpected otool dependency record")
        rows.append({"name": match[1], "compatibility_version": match[2], "current_version": match[3]})
    if not rows:
        raise ValueError("missing dylib identity")
    return {"install_name": rows[0]["name"], "dependencies": rows[1:]}


def write_new(path: Path, raw: bytes) -> None:
    """Write only a new owned regular file."""
    safe_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def write_json(path: Path, obj: Any) -> None:
    write_new(path, (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode())


def native(tool: str, args: list[str], output: Path, stem: str) -> tuple[str, Json]:
    """Run only the fixed passive system inspection tool, retaining every output byte."""
    executable = {"nm": "/usr/bin/nm", "otool": "/usr/bin/otool"}[tool]
    command = [executable, *args]
    run = subprocess.run(command, cwd=output, capture_output=True, timeout=120, check=False)
    write_new(output / (stem + ".stdout"), run.stdout)
    write_new(output / (stem + ".stderr"), run.stderr)
    record = {"command": command, "returncode": run.returncode,
              "stdout": {"path": stem + ".stdout", "sha256": digest(run.stdout), "bytes": len(run.stdout)},
              "stderr": {"path": stem + ".stderr", "sha256": digest(run.stderr), "bytes": len(run.stderr)}}
    write_json(output / (stem + ".command.json"), record)
    if run.returncode or (run.stderr and args != ["--version"]):
        raise ValueError("native inspection failed or emitted diagnostics; inspect owned raw evidence")
    reported = run.stdout + (run.stderr if args == ["--version"] else b"")
    return reported.decode("utf-8"), record


def inspect(paths: dict[str, Path], output: Path, packet: Path | None, *, canary: bool) -> Json:
    """Inspect fixed selected bytes, keeping source attribution explicitly unresolved."""
    expected = {"package-runtime"} if canary else set(PINS)
    if set(paths) != expected:
        raise ValueError("exact positive input scope required")
    bound = {key: bind_input(path, PINS[key]) for key, path in paths.items()}
    safe_path(output)
    output.mkdir(parents=True, exist_ok=False)
    tool_records: Json = {}
    for tool in ("nm", "otool"):
        text, record = native(tool, ["--version"], output, tool + "-version")
        # macOS supplies dispatcher executables, which can share a hash.
        tool_records[tool] = {"invoked_path": "/usr/bin/" + tool,
                              "sha256": file_digest(Path("/usr/bin") / tool),
                              "reported_version": text.strip(), "version_capture": record}
    selected: dict[str, Path] = {}
    for role, path in paths.items():
        if role == "llvm-bottle":
            raw = read_member(path, {"kind": "tar"}, {"member": BUILTINS_MEMBER})
            local = output / "selected/llvm-compiler-builtins.a"
            write_new(local, raw)
            selected["llvm-compiler-builtins"] = local
            bound[role]["selected_member"] = {"member": BUILTINS_MEMBER, "sha256": digest(raw), "bytes": len(raw)}
        else:
            local = output / ("selected/" + role + (".a" if role == "package-static" else ".dylib"))
            write_new(local, path.read_bytes())
            if file_digest(local) != bound[role]["sha256"]:
                raise ValueError("selected copy differs from pinned input")
            selected[role] = local
    captures: Json = {}
    observations: Json = {}
    raw_symbols: dict[str, str] = {}
    for role, local in selected.items():
        relative = str(local.relative_to(output))
        text, capture = native("nm", ["-arch", "arm64", "-m", relative], output, role + "-nm")
        rows = parse_symbols(text, archive=local.suffix == ".a")
        raw_symbols[role] = text
        captures[role + "-nm"] = capture
        observations[role] = symbol_observations(rows)
        if local.suffix == ".dylib":
            libraries, libraries_capture = native("otool", ["-L", relative], output, role + "-libraries")
            captures[role + "-libraries"] = libraries_capture
            observations[role]["dynamic_load_commands"] = parse_dependencies(libraries)
    for role, path in paths.items():
        if bind_input(path, PINS[role]) != {key: bound[role][key] for key in ("sha256", "bytes")}:
            raise ValueError("input changed during inspection")
    result = {"schema_version": 1, "issue": 1457, "mode": "canary" if canary else "full",
              "helper_sha256": file_digest(Path(__file__)),
              "reader_sha256": file_digest(Path(__file__).with_name("assemble_notice_collection_1462.py")),
              "inputs": bound, "tools": tool_records, "captures": captures, "observations": observations,
              "input_hashes_unchanged_after_inspection": True, "limits": LIMITS,
              "source_incorporation_complete": False,
              "package_and_wheel_nm_outputs_identical": None if canary else raw_symbols["package-runtime"] == raw_symbols["wheel-runtime"]}
    if packet is not None:
        if canary:
            raise ValueError("canary cannot become the full portable packet")
        safe_path(packet)
        packet.mkdir(parents=True, exist_ok=False)
        portable: Json = {}
        all_captures = [*captures.values(), *(tool["version_capture"] for tool in tool_records.values())]
        for capture in all_captures:
            for stream in ("stdout", "stderr"):
                row = capture[stream]
                compressed = gzip.compress((output / row["path"]).read_bytes(), mtime=0)
                name = row["path"] + ".gz"
                write_new(packet / name, compressed)
                portable[row["path"]] = {"path": name, "sha256": digest(compressed), "bytes": len(compressed)}
        result["portable_streams"] = portable
        write_json(packet / "receipt.json", result)
    write_json(output / "receipt.json", result)
    return result


def verify_packet(packet: Path, reviewed_receipt_sha: str) -> Json:
    """Reparse reviewed retained observations offline; never claim original reinspection."""
    safe_path(packet)
    raw = (packet / "receipt.json").read_bytes()
    if digest(raw) != reviewed_receipt_sha:
        raise ValueError("receipt differs from independently reviewed pin")
    record: Json = json.loads(raw)
    if (record["helper_sha256"] != file_digest(Path(__file__))
            or record["reader_sha256"] != file_digest(Path(__file__).with_name("assemble_notice_collection_1462.py"))
            or record["mode"] != "full" or record["source_incorporation_complete"] is not False
            or set(record["inputs"]) != set(PINS)
            or any(record["inputs"][key]["sha256"] != pin for key, pin in PINS.items())):
        raise ValueError("packet identity or declared scope differs")
    files = {"receipt.json"}
    decoded: dict[str, bytes] = {}
    captures = [*record["captures"].values(), *(tool["version_capture"] for tool in record["tools"].values())]
    for capture in captures:
        for stream in ("stdout", "stderr"):
            row = capture[stream]
            name = row["path"]
            stored = record["portable_streams"][name]
            storage_name = stored["path"]
            if (Path(name).name != name or Path(storage_name).name != storage_name
                    or storage_name in files or storage_name != name + ".gz"):
                raise ValueError("unsafe or duplicate capture path")
            files.add(storage_name)
            path = packet / storage_name
            if file_digest(path) != stored["sha256"] or path.stat().st_size != stored["bytes"]:
                raise ValueError("retained capture differs")
            expanded = gzip.decompress(path.read_bytes())
            if digest(expanded) != row["sha256"] or len(expanded) != row["bytes"]:
                raise ValueError("expanded capture differs")
            decoded[name] = expanded
    if set(decoded) != set(record["portable_streams"]):
        raise ValueError("unbound portable stream")
    for role, observed in record["observations"].items():
        text = decoded[role + "-nm.stdout"].decode()
        parsed = symbol_observations(parse_symbols(text, archive=role in {"package-static", "llvm-compiler-builtins"}))
        if role in {"package-runtime", "wheel-runtime"}:
            parsed["dynamic_load_commands"] = parse_dependencies(decoded[role + "-libraries.stdout"].decode())
        if parsed != observed:
            raise ValueError("observation differs from retained native output")
    observed_files = {str(path.relative_to(packet)) for path in packet.rglob("*") if path.is_file()}
    if observed_files - {"README.md"} != files:
        raise ValueError("unexpected or missing packet file")
    return {"verification_scope": "offline retained capture integrity and observation replay; original artifacts/tools not reopened",
            "receipt_sha256": reviewed_receipt_sha, "source_incorporation_complete": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-dylib", type=Path)
    parser.add_argument("--wheel-dylib", type=Path)
    parser.add_argument("--static-archive", type=Path)
    parser.add_argument("--llvm-bottle", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--verify-packet", type=Path)
    parser.add_argument("--reviewed-receipt-sha")
    args = parser.parse_args()
    if args.verify_packet:
        if not args.reviewed_receipt_sha:
            parser.error("offline verification requires an independently reviewed receipt SHA256")
        print(json.dumps(verify_packet(args.verify_packet, args.reviewed_receipt_sha)))
        return 0
    if args.package_dylib is None or args.output is None:
        parser.error("inspection requires --package-dylib and --output")
    values = {"package-runtime": args.package_dylib, "wheel-runtime": args.wheel_dylib,
              "package-static": args.static_archive, "llvm-bottle": args.llvm_bottle}
    result = inspect({key: value for key, value in values.items() if value is not None},
                     args.output, args.packet, canary=args.canary)
    print(json.dumps({"mode": result["mode"], "inputs": list(result["inputs"]),
                      "source_incorporation_complete": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
