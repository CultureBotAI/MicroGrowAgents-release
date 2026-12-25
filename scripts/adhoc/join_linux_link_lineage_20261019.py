#!/usr/bin/env python3
"""Join retained Linux source/object/archive/target/wheel evidence (#1457, 2026-10-19).

Inputs: immutable retained build trees and committed numerical ledger/details.
Outputs: an exclusive JSON lineage receipt in a new owned output directory.
No rebuild, install, candidate execution, or retained-input modification occurs.
Link inputs establish submission, not final archive extraction or section survival.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex
from typing import Any
import zipfile


def digest(data: bytes) -> str:
    """Return SHA256 for exact bytes."""
    return hashlib.sha256(data).hexdigest()


def hash_file(path: Path) -> str:
    """Hash a passive artifact without executing it."""
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def local_module(name: str) -> Any:
    """Load an existing repository helper without changing module search paths."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load helper {name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def retained_path(historical: str, root: Path) -> Path:
    """Resolve only historical /work files inside the retained tree."""
    normalized = PurePosixPath(posixpath.normpath(historical))
    try:
        relative = normalized.relative_to("/work")
    except ValueError as exc:
        raise ValueError(f"Path outside retained root: {historical}") from exc
    result = root.joinpath(*relative.parts)
    if not result.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path outside retained root: {historical}")
    return result


def normalize_target(path: str, build_directory: str) -> str:
    """Normalize a recorded build path while rejecting escapes from that build."""
    full = PurePosixPath(posixpath.normpath(posixpath.join(build_directory, path)))
    try:
        return str(full.relative_to(PurePosixPath(build_directory)))
    except ValueError as exc:
        raise ValueError(f"Target outside build directory: {path}") from exc


def reconcile_targets(edges: dict[str, dict[str, Any]], intro: list[dict[str, Any]],
                      build_directory: str) -> dict[str, list[str]]:
    """Require exact normalized Meson/Ninja target identities, not equal counts."""
    ninja: dict[str, set[str]] = {"shared": set(), "static": set()}
    meson: dict[str, set[str]] = {"shared": set(), "static": set()}
    for name, edge in edges.items():
        rule = edge["rule"].removesuffix("_RSP")
        kind = "static" if rule == "STATIC_LINKER" else "shared" if rule in {"c_LINKER", "cpp_LINKER", "fortran_LINKER"} else None
        if kind is None:
            continue
        normal = normalize_target(name, build_directory)
        if normal in ninja[kind]:
            raise ValueError("duplicate normalized Ninja target")
        ninja[kind].add(normal)
    for entry in intro:
        kind = "static" if entry["type"] == "static library" else "shared" if entry["type"] in {"shared module", "shared library"} else None
        if kind is None:
            continue
        for path in entry["filename"]:
            normal = normalize_target(path, build_directory)
            if normal in meson[kind]:
                raise ValueError("duplicate normalized Meson target")
            meson[kind].add(normal)
    if not ninja["shared"] or ninja != meson:
        raise ValueError(f"Meson/Ninja target identities differ: {ninja.keys()}; "
                         f"ninja-only={ninja['shared'] - meson['shared']}; "
                         f"meson-only={meson['shared'] - ninja['shared']}; "
                         f"static symmetric difference={ninja['static'] ^ meson['static']}")
    return {kind: sorted(names) for kind, names in ninja.items()}


def link_metadata(path: Path, build_directory: str) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]], dict[str, str]]:
    """Read exact retained rule and edge bindings without executing Ninja."""
    rules: dict[str, dict[str, str]] = {}
    bindings: dict[str, dict[str, str]] = {}
    globals_: dict[str, str] = {}
    current: dict[str, str] | None = None
    tokenizer = local_module("inspect_retained_ninja_links_20261019").tokens
    for line in path.read_text().replace("$\n", "").splitlines():
        if line.startswith(("include ", "subninja ")):
            raise ValueError("Unsupported external Ninja bindings")
        if line.startswith("rule "):
            name = line[5:]
            if name in rules:
                raise ValueError("Duplicate retained link rule")
            current = {}
            rules[name] = current
        elif line.startswith("build "):
            outputs = tokenizer(line[6:].split(": ", 1)[0])
            current = {}
            for name in outputs:
                if name == "|":
                    continue
                full = posixpath.normpath(posixpath.join(build_directory, name))
                if not full.startswith(build_directory + "/"):
                    continue
                normal = normalize_target(name, build_directory)
                if normal in bindings:
                    raise ValueError("Duplicate retained edge binding")
                bindings[normal] = current
        elif line and not line.startswith((" ", "#")):
            current = None
            if " = " in line:
                key, value = line.split(" = ", 1)
                if key in globals_:
                    raise ValueError("Repeated global Ninja binding is unsupported")
                globals_[key] = value
        elif line.startswith(" ") and " = " in line and current is not None:
            key, value = line.lstrip().split(" = ", 1)
            if key in current:
                raise ValueError("Duplicate retained Ninja binding")
            current[key] = value
    return rules, bindings, globals_


def literal_arguments(value: str) -> list[str]:
    """Decode literal Ninja escapes and shell quoting, refusing variable expansion."""
    def escape(match: re.Match[str]) -> str:
        char = match.group(1)
        if char not in "$ :":
            raise ValueError("Unsupported variable in retained link arguments")
        return char
    expanded = re.sub(r"\$(.)", escape, value)
    if value.endswith("$") and not value.endswith("$$"):
        raise ValueError("Incomplete retained link argument escape")
    result = shlex.split(expanded)
    if any(token in {";", "&&", "||", "|", ">", "<"} or token.startswith("@") for token in result):
        raise ValueError("Unsupported indirect or shell link arguments")
    return result


def command_file_arguments(tokens: list[str]) -> tuple[list[str], list[str], list[dict[str, str]]]:
    """Separate file operands from option values in the supported link dialect."""
    linker_values = {"-rpath", "--rpath", "-rpath-link", "--rpath-link", "-soname", "--soname",
                     "--version-script", "--dynamic-list", "-Map", "--Map", "-z", "--exclude-libs",
                     "--undefined", "-u", "--entry", "-e", "--defsym", "--wrap", "--hash-style"}
    linker_flags = {"--as-needed", "--no-as-needed", "--allow-shlib-undefined", "--no-undefined",
                    "--start-group", "--end-group", "--whole-archive", "--no-whole-archive",
                    "--push-state", "--pop-state", "--gc-sections", "--export-dynamic",
                    "--enable-new-dtags", "--disable-new-dtags", "-Bsymbolic", "-Bsymbolic-functions"}
    driver_values = {"-L", "-I", "-isystem", "-isysroot", "--sysroot", "-B", "-o", "-include", "-imacros"}
    expanded: list[tuple[str, str]] = []
    for token in tokens:
        if token == "-Xlinker":
            raise ValueError("Unsupported indirect link arguments: -Xlinker")
        if token.startswith("-Wl,"):
            expanded.extend(("linker", value) for value in token[4:].split(","))
        else:
            expanded.append(("driver", token))
    files, searches, operands = [], [], []
    position = 0
    while position < len(expanded):
        domain, value = expanded[position]
        position += 1
        valued = linker_values if domain == "linker" else driver_values
        option = value.split("=", 1)[0]
        if option in valued:
            if "=" in value:
                operand = value.split("=", 1)[1]
            else:
                if position >= len(expanded) or expanded[position][0] != domain:
                    raise ValueError("Missing supported link option operand")
                operand = expanded[position][1]
                position += 1
            operands.append({"domain": domain, "option": option, "value": operand})
        elif value.startswith("-l"):
            searches.append(value)
        elif domain == "linker" and value.startswith("-"):
            if value not in linker_flags and re.fullmatch(r"-O\d+", value) is None:
                raise ValueError(f"Unsupported linker option: {value}")
        elif value.endswith((".a", ".o")) and not value.startswith("-"):
            files.append(value)
    return files, searches, operands


def verify_link_command(rule_name: str, edge: dict[str, Any], rule: dict[str, str],
                        bindings: dict[str, str], globals_: dict[str, str]) -> dict[str, Any]:
    """Establish command submission separately from Ninja prerequisite membership.

    Only the retained simple compiler-driver templates and their response-file
    equivalent are supported. The result is a historical recipe interpretation,
    not a new invocation or proof of linker member/section selection.
    """
    command = rule.get("command", "")
    compiler = r"(?:cc|c\+\+|clang(?:\+\+)?(?:-\d+)?|flang-new(?:-\d+)?)"
    if rule_name.endswith("_RSP"):
        if (re.fullmatch(compiler + r" @\$out\.rsp", command) is None
                or rule.get("rspfile") != "$out.rsp"
                or rule.get("rspfile_content") != "$ARGS -o $out $in $LINK_ARGS"):
            raise ValueError("Unsupported retained response-file link rule")
    elif re.fullmatch(compiler + r" \$ARGS -o \$out \$in \$LINK_ARGS", command) is None:
        raise ValueError("Unsupported retained link rule")
    args = literal_arguments(bindings.get("ARGS", rule.get("ARGS", globals_.get("ARGS", ""))))
    link_args = literal_arguments(bindings.get("LINK_ARGS", rule.get("LINK_ARGS", globals_.get("LINK_ARGS", ""))))
    command_inputs, external_library_selections, option_operands = command_file_arguments(args + edge["direct"] + link_args)
    return {"rule": rule_name, "command_template": command,
            "response_file_template": rule.get("rspfile_content"), "args": args, "link_args": link_args,
            "explicit_inputs_expanded_by_in": edge["direct"], "literal_object_archive_inputs": command_inputs,
            "library_search_arguments": external_library_selections,
            "non_object_option_operands": option_operands,
            "scope": "retained rule interpretation; execution and final selection not independently reconstructed"}


def read_archive(path: Path, root: Path) -> list[dict[str, Any]]:
    """Read regular/GNU-thin ar members with ordinal identity and exact hashes.

    GNU long names and BSD extended names are supported. Unknown layouts refuse
    success. Thin member references never resolve outside the retained root.
    Symbol/string tables are metadata, not object members.
    """
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Archive outside retained root")
    data = path.read_bytes()
    if data[:8] not in {b"!<arch>\n", b"!<thin>\n"}:
        raise ValueError("Not a supported ar archive")
    thin = data.startswith(b"!<thin>\n")
    offset = 8
    long_names = b""
    members: list[dict[str, Any]] = []
    while offset < len(data):
        header = data[offset:offset + 60]
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("Truncated or invalid archive header")
        raw_name = header[:16].decode("ascii").strip()
        try:
            size = int(header[48:58])
        except ValueError as exc:
            raise ValueError("Invalid archive member size") from exc
        if size < 0:
            raise ValueError("Negative archive member size")
        offset += 60
        special = raw_name in {"/", "/SYM64/", "//"} or raw_name.startswith("__.SYMDEF")
        stored_size = size if not thin or special else 0
        if offset + stored_size > len(data):
            raise ValueError("Truncated archive member bytes")
        payload = data[offset:offset + stored_size]
        offset += stored_size + stored_size % 2
        if offset > len(data):
            raise ValueError("Truncated archive padding")
        if raw_name == "//":
            long_names = payload
            continue
        if special:
            continue
        if raw_name.startswith("#1/"):
            if thin:
                raise ValueError("Unsupported BSD extended name in thin archive")
            length = int(raw_name[3:])
            if length <= 0 or length > len(payload):
                raise ValueError("Invalid BSD extended name")
            name = payload[:length].rstrip(b"\0").decode("utf-8")
            payload = payload[length:]
            if name.startswith("__.SYMDEF"):
                continue
        elif raw_name.startswith("/"):
            reference = raw_name[1:].removesuffix("/").rstrip()
            if not reference.isdigit():
                raise ValueError(f"Unsupported archive name reference {raw_name!r} in {path.name}")
            start = int(reference)
            if start >= len(long_names) or (start and long_names[start - 1:start] not in {b"\n", b"\0"}):
                raise ValueError("Invalid GNU archive name offset")
            end = long_names.find(b"/\n", start)
            if end < 0:
                raise ValueError("Unterminated GNU archive name")
            name = long_names[start:end].decode("utf-8")
        else:
            name = raw_name.removesuffix("/")
        if not name or "\x00" in name:
            raise ValueError("Empty or invalid archive member name")
        member: dict[str, Any] = {"ordinal": len(members), "name": name,
                                  "storage": "thin-external" if thin else "archive-bytes"}
        if thin:
            external = path.parent / name
            if not external.resolve().is_relative_to(root.resolve()):
                raise ValueError("Thin member outside retained root")
            payload = external.read_bytes()
            if len(payload) != size:
                raise ValueError("Recorded thin member size differs from retained bytes")
            member["resolved_path"] = str(external.resolve().relative_to(root.resolve()))
        if not payload.startswith(b"\x7fELF") or len(payload) < 20 or int.from_bytes(payload[16:18], "little") != 1:
            raise ValueError(f"Archive member is not a retained ELF relocatable object: {name}")
        member.update(sha256=digest(payload), size=len(payload))
        members.append(member)
    if not members:
        raise ValueError("Archive contains no object members")
    return members


def match_archive_members(members: list[dict[str, Any]], expected: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Match actual archive members to submitted objects without collapsing duplicates."""
    def key(path: str, sha256: str) -> tuple[str, str]:
        return PurePosixPath(path).name, sha256
    expected_counts = Counter(key(row["path"], row["sha256"]) for row in expected)
    actual_counts = Counter(key(row["name"], row["sha256"]) for row in members)
    if expected_counts != actual_counts:
        raise ValueError("Actual archive member multiset differs from submitted object inputs")
    joined = []
    for row in members:
        matches = [item["path"] for item in expected if key(item["path"], item["sha256"]) == key(row["name"], row["sha256"])]
        if row["storage"] == "thin-external":
            matches = [path for path in matches if path == row["resolved_path"]]
            if len(matches) != 1:
                raise ValueError("Thin archive reference does not match exact submitted object path")
            status = "exact-thin-member-path"
        else:
            status = "unique-name-and-hash" if len(matches) == 1 else "ambiguous-identical-members"
        joined.append({**row, "possible_object_paths": sorted(matches), "object_path_attribution": status})
    return joined


def join_wheel_members(raw: dict[str, str], repaired: dict[str, str], candidate: dict[str, str],
                       historical_audit: dict[str, str], allowed_unlisted_archives: set[str] | None = None) -> list[dict[str, Any]]:
    """Bind all current payloads and mark recorded repair changes explicitly."""
    if not raw or not repaired or repaired != candidate:
        raise ValueError("Native repaired and candidate payload sets/hashes must match")
    if set(raw) - set(repaired):
        raise ValueError("raw member missing from repaired candidate")
    omitted = set(candidate) - set(historical_audit)
    if not historical_audit or omitted != (allowed_unlisted_archives or set()) or any(
            candidate.get(name) != value for name, value in historical_audit.items()):
        raise ValueError("Final payloads differ from candidate audit; unexplained missing coverage")
    return [{"member": name, "raw_sha256": raw.get(name), "repaired_sha256": value,
             "candidate_sha256": candidate[name], "historical_audit_sha256": historical_audit.get(name),
             "audit_coverage": "not-listed-static-archive; independently-inventoried" if name in omitted else "exact-historical-native-hash",
             "raw_to_repaired": "added-by-recorded-repair" if name not in raw else "unchanged" if raw[name] == value else "changed-by-recorded-repair; transformation-not-independently-proven"}
            for name, value in sorted(repaired.items())]


def verify_input(record: dict[str, Any], root: Path) -> dict[str, Any]:
    """Recheck the actual retained bytes behind a source/dependency input record."""
    if record["status"] == "retained-bytes":
        path = retained_path(record["historical_path"], root)
        if hash_file(path) != record["sha256"]:
            raise ValueError(f"Changed retained input hash: {record['historical_path']}")
    elif record["status"] not in {"external-to-retained-root; bytes-unresolved", "retained-path-missing"}:
        raise ValueError("Unrecognized input status")
    return dict(record)


def load_details(ledger_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify compressed and expanded committed details before using any join key."""
    ledger = json.loads(ledger_path.read_bytes())
    entry = ledger["details"]
    path = ledger_path.parent / entry["file"]
    if not path.resolve().is_relative_to(ledger_path.parent.resolve()):
        raise ValueError("Detail path escapes committed ledger directory")
    compressed = path.read_bytes()
    if digest(compressed) != entry["sha256"]:
        raise ValueError("Compressed detail hash mismatch")
    expanded = gzip.decompress(compressed)
    if digest(expanded) != entry["uncompressed_sha256"]:
        raise ValueError("Expanded detail hash mismatch")
    details = json.loads(expanded)
    expected = ledger["build_receipt"]["detail_hashes"]
    if set(details) != set(expected):
        raise ValueError("Detail member set differs from bound receipt")
    # The committed bundle sorts JSON keys. Its exact compressed/expanded bytes
    # are bound above; original per-file serialization hashes cannot be recreated
    # from semantically equivalent parsed values and are not claimed here.
    return ledger, details


def join_package(root: Path, ledger_root: Path, package: str, output: Path) -> dict[str, Any]:
    """Join byte-verified historical records, preserving explicit evidence limits."""
    root = root.resolve()
    if output.exists() or output.resolve().is_relative_to(root):
        raise ValueError("Output must be new and outside the immutable retained root")
    graph_helper = local_module("inspect_retained_ninja_links_20261019")
    evidence_helper = local_module("inspect_retained_build_20261019")
    ledger_path = ledger_root / f"{package}-linux.json"
    ledger, details = load_details(ledger_path)
    receipt = ledger["build_receipt"]
    if ledger["package"] != package or ledger["profile"] != "linux-aarch64-cp313":
        raise ValueError("Prior ledger package/profile mismatch")
    observed: dict[Path, str] = {}

    def remember(path: Path, expected: str | None = None) -> str:
        actual = hash_file(path)
        if expected is not None and actual != expected:
            raise ValueError(f"Evidence hash mismatch: {path.name}")
        if path in observed and observed[path] != actual:
            raise ValueError(f"Evidence changed during inspection: {path.name}")
        observed[path] = actual
        return actual

    for record in receipt["historical_record_hashes"]:
        remember(retained_path("/work/" + record["path"], root), record["sha256"])
    remember(ledger_path)
    remember(ledger_root / ledger["details"]["file"], ledger["details"]["sha256"])
    for script in (Path(__file__), Path(graph_helper.__file__), Path(evidence_helper.__file__)):
        remember(script)
    build_directory = f"/work/{package}-build"
    build = retained_path(build_directory, root)
    edges = graph_helper.parse_edges(build / "build.ninja")
    normalized_edges = {}
    external_phony_nodes = []
    for path, edge in edges.items():
        historical = posixpath.normpath(posixpath.join(build_directory, path))
        if edge["rule"] == "phony" and not historical.startswith(build_directory + "/"):
            external_phony_nodes.append(historical)
            continue
        normalized = normalize_target(path, build_directory)
        if normalized in normalized_edges:
            raise ValueError("duplicate normalized Ninja output")
        normalized_edges[normalized] = edge
    edges = normalized_edges
    rules, edge_bindings, global_bindings = link_metadata(build / "build.ninja", build_directory)
    intro = json.loads((build / "meson-info/intro-targets.json").read_bytes())
    target_sets = reconcile_targets(edges, intro, build_directory)
    log_lines = (build / ".ninja_log").read_text().splitlines()
    if not log_lines or not log_lines[0].startswith("# ninja log v"):
        raise ValueError("Unknown Ninja completion log")
    completed: dict[str, list[dict[str, str]]] = {}
    for line in log_lines[1:]:
        fields = line.split("\t")
        if len(fields) != 5:
            raise ValueError("Malformed Ninja completion record")
        name = normalize_target(fields[3], build_directory)
        completed.setdefault(name, []).append({"start": fields[0], "end": fields[1],
                                              "mtime": fields[2], "command_hash": fields[4]})
    source_name = receipt["source"]["url"].rsplit("/", 1)[1]
    source_archive = root / "sources" / source_name
    remember(source_archive, receipt["source"]["sha256"])
    source_index = evidence_helper.source_archive_index(source_archive)
    source_directory = source_name.removesuffix(".tar.gz")
    inputs: dict[str, dict[str, Any]] = {}
    for row in details["inputs.json"]:
        name = row["historical_path"]
        if name in inputs:
            raise ValueError("Duplicate source/dependency identity")
        verified = verify_input(row, root)
        if row["status"] == "retained-bytes":
            remember(retained_path(name, root), row["sha256"])
        if "source_archive_member" in row:
            member = row["source_archive_member"]
            if source_index.get(member) != row["source_archive_member_sha256"]:
                raise ValueError("Source archive member hash mismatch")
            expected_state = "not-in-sdist" if member not in source_index else "equal" if source_index[member] == row["sha256"] else "differs"
            if expected_state != row["source_comparison"]:
                raise ValueError("Source member comparison differs from exact bytes")
        inputs[name] = verified

    def input_record(historical: str) -> str:
        historical = posixpath.normpath(historical)
        if historical not in inputs:
            row = evidence_helper.describe_input(historical, "/work", root, source_directory, source_index)
            row["record_origin"] = "new-passive-generated-input-inspection"
            if row["status"] == "retained-bytes":
                remember(retained_path(historical, root), row["sha256"])
            inputs[historical] = row
        return historical

    units: dict[str, dict[str, Any]] = {}
    generated_units = []
    commands = json.loads((build / "compile_commands.json").read_bytes())
    command_records = {posixpath.normpath(posixpath.join(row["directory"], row["output"])): row for row in commands}
    if len(command_records) != len(commands) or len(commands) != len(details["compilation_database_entries.json"]):
        raise ValueError("Compilation detail/command identity counts differ")
    for unit in details["compilation_database_entries.json"]:
        original = unit["output"]
        historical = original["path"]
        command = command_records.get(historical)
        if command is None or posixpath.normpath(posixpath.join(command["directory"], command["file"])) != unit["source"]:
            raise ValueError("Compilation source/output identity differs from retained command")
        if command.get("command", command.get("arguments")) != unit["recorded_command"]:
            raise ValueError("Compilation command differs from retained record")
        path = retained_path(historical, root)
        if original["sha256"] is None:
            raise ValueError("Missing recorded build output")
        remember(path, original["sha256"])
        if unit["source"] not in inputs or any(name not in inputs for name in unit["dependencies"]):
            raise ValueError("Compilation input absent from bound input records")
        name = normalize_target(historical, build_directory)
        record = {**unit, "normalized_target": name, "historical_log_entries": completed.get(name, [])}
        if original["kind"] == "generated-source":
            generated_units.append(record)
            continue
        if original["kind"] != "native-object":
            raise ValueError("Unclassified compiled output")
        header = path.read_bytes()[:20]
        if not header.startswith(b"\x7fELF") or int.from_bytes(header[16:18], "little") != 1:
            raise ValueError("Compiled object is not ELF relocatable bytes")
        if name in units:
            raise ValueError("Duplicate compiled object identity")
        ninja_sources = [posixpath.normpath(posixpath.join(build_directory, value)) for value in edges.get(name, {}).get("direct", [])]
        if ninja_sources != [unit["source"]]:
            raise ValueError("Ninja compilation source differs from bound object source")
        units[name] = record
    ninja_objects = {name for name, edge in edges.items() if name.endswith(".o") and edge["rule"].endswith("_COMPILER")}
    if set(units) != ninja_objects:
        raise ValueError("Compilation records/Ninja object identity sets differ")

    generated_inputs: dict[str, dict[str, Any]] = {}

    def trace_generated(historical: str) -> None:
        if not historical.startswith(build_directory + "/"):
            return
        name = normalize_target(historical, build_directory)
        if name not in edges or name in generated_inputs or name.endswith((".o", ".so", ".a")):
            return
        edge = edges[name]
        generated_inputs[name] = {"rule": edge["rule"], "output_input_record": input_record(historical)}
        for category in ("direct", "implicit", "order_only"):
            records = [input_record(posixpath.join(build_directory, value)) for value in edge[category]]
            generated_inputs[name][category] = records
            for child in records:
                trace_generated(child)

    for unit in [*units.values(), *generated_units]:
        for historical in [unit["source"], *unit["dependencies"]]:
            trace_generated(historical)

    archives: dict[str, dict[str, Any]] = {}
    for name in target_sets["static"]:
        archive_path = retained_path(posixpath.join(build_directory, name), root)
        archive_sha = remember(archive_path)
        edge = edges[name]
        object_names = [normalize_target(value, build_directory) for value in edge["direct"]]
        if not object_names or any(value not in units for value in object_names):
            raise ValueError("Archive includes an unbound or non-object explicit input")
        expected = [{"path": f"{package}-build/{value}", "sha256": units[value]["output"]["sha256"]} for value in object_names]
        members = match_archive_members(read_archive(archive_path, root), expected)
        archives[name] = {"sha256": archive_sha, "submitted_objects": object_names, "members": members,
                          "historical_log_entries": completed.get(name, []),
                          "member_selection_status": "archive-membership-verified; later-linker-selection-not-proven"}

    distribution = "scikit-learn" if package == "scikit-learn" else package
    wheels = {}
    native_sets = {}
    for stage, entry in receipt["wheels"].items():
        path = retained_path("/work/" + entry["path"], root)
        remember(path, entry["sha256"])
        members = evidence_helper.native_members(path)
        if members != details["native_members.json"][stage]:
            raise ValueError("Current complete native set differs from prior bound inventory")
        wheels[stage] = entry
        native_sets[stage] = members
    manifest_path = root / "wheel-manifest.json"
    manifest_sha = remember(manifest_path)
    manifest = json.loads(manifest_path.read_bytes())
    manifest_match = [entry for entry in manifest if entry["path"] == wheels["candidate"]["path"]]
    if len(manifest_match) != 1 or manifest_match[0]["sha256"] != wheels["candidate"]["sha256"]:
        raise ValueError("Historical candidate whole-wheel manifest mismatch")
    audit_path = root / "candidate-audit.json"
    audit_sha = remember(audit_path)
    candidate_audit = json.loads(audit_path.read_bytes())
    audit_entries = [row for row in candidate_audit["native"] if row["distribution"] == distribution]
    historical_native = {row["path"]: row["sha256"] for row in audit_entries}
    if len(historical_native) != len(audit_entries):
        raise ValueError("Duplicate historical candidate native member")
    unlisted_archives: set[str] = set()
    candidate_path = retained_path("/work/" + wheels["candidate"]["path"], root)
    with zipfile.ZipFile(candidate_path) as candidate_zip:
        for name in set(native_sets["candidate"]) - set(historical_native):
            with candidate_zip.open(name) as stream:
                if stream.read(8) in {b"!<arch>\n", b"!<thin>\n"}:
                    unlisted_archives.add(name)
    wheel_chain = join_wheel_members(native_sets["raw"], native_sets["repaired"], native_sets["candidate"],
                                    historical_native, unlisted_archives)
    installed = json.loads((build / "meson-info/intro-installed.json").read_bytes())
    build_to_raw = {}
    for original, destination in installed.items():
        member = destination.split("/site-packages/", 1)[-1]
        if member not in native_sets["raw"]:
            continue
        name = normalize_target(original, build_directory)
        if name not in set(target_sets["shared"] + target_sets["static"]):
            raise ValueError("Installed raw native payload lacks a reconciled Ninja/Meson target")
        if member in build_to_raw:
            raise ValueError("Duplicate installed wheel member identity")
        build_sha = remember(retained_path(original, root), native_sets["raw"][member])
        build_to_raw[member] = {"target": name, "build_sha256": build_sha, "raw_sha256": native_sets["raw"][member]}
    if set(build_to_raw) != set(native_sets["raw"]):
        raise ValueError("Some raw native wheel members lack exact retained build-target identities")
    prior_binding = {row["member"]: row for row in details["build_to_raw.json"]}
    if len(prior_binding) != len(details["build_to_raw.json"]) or set(prior_binding) != set(build_to_raw):
        raise ValueError("Prior build-to-wheel mapping identity set differs")
    for member, current in build_to_raw.items():
        previous = prior_binding[member]
        if (previous["build_sha256"] != current["build_sha256"] or previous["raw_sha256"] != current["raw_sha256"]
                or normalize_target(previous["build_path"], build_directory) != current["target"]):
            raise ValueError("Prior build-to-wheel mapping differs from actual retained bytes")

    targets = {}
    submitted_objects: set[str] = set()
    for name in target_sets["shared"]:
        edge = edges[name]
        if any(not value.endswith((".o", ".a")) for value in edge["direct"]):
            raise ValueError("Final shared target has an unsupported explicit input")
        command_evidence = verify_link_command(edge["rule"], edge, rules.get(edge["rule"], {}),
                                              edge_bindings[name], global_bindings)
        direct = []
        local_archives = []
        other_inputs = []
        for value in command_evidence["literal_object_archive_inputs"]:
            full = posixpath.normpath(posixpath.join(build_directory, value))
            if full.startswith(build_directory + "/"):
                normal = normalize_target(value, build_directory)
                if normal in archives:
                    local_archives.append(normal)
                elif normal in units:
                    direct.append(normal)
                else:
                    raise ValueError("Final link command names an unbound object or archive")
            else:
                other_inputs.append(input_record(full))
        prerequisite_records = {category: [input_record(posixpath.join(build_directory, value))
                                          for value in edge[category]] for category in ("implicit", "order_only")}
        archive_objects = sorted({value for archive in local_archives for value in archives[archive]["submitted_objects"]})
        submitted_objects.update(direct + archive_objects)
        if name not in completed:
            raise ValueError("Final target lacks retained Ninja completion log entry")
        target_sha = remember(retained_path(posixpath.join(build_directory, name), root))
        members = sorted(member for member, row in build_to_raw.items() if row["target"] == name)
        if not members:
            raise ValueError("Final shared target is not bound to a raw wheel member")
        targets[name] = {"sha256": target_sha, "direct_object_inputs": direct,
                         "submitted_static_archives": local_archives, "archive_object_candidates": archive_objects,
                         "other_command_input_records": other_inputs, "prerequisite_records": prerequisite_records,
                         "verified_link_recipe": command_evidence,
                         "historical_log_entries": completed[name], "raw_wheel_members": members,
                         "linker_archive_member_selection": "not-established; submitted archives only",
                         "final_section_survival": "not-established"}
    outside = sorted(set(units) - submitted_objects)
    for name, record in units.items():
        record["final_shared_input_scope"] = "in-submitted-input-lists" if name in submitted_objects else "outside-final-shared-input-lists"
    result = {
        "schema": "mga-linux-link-lineage-v1", "issue": 1457, "date": "2026-10-19", "package": package,
        "profile": "linux-aarch64-cp313", "method": "passive retained-byte and historical-record join",
        "source_archive": receipt["source"], "prior_ledger_sha256": observed[ledger_path],
        "prior_details": ledger["details"], "target_identity_equality": target_sets,
        "external_phony_regeneration_nodes": sorted(external_phony_nodes),
        "detail_comparison_scope": "exact compressed/expanded bundle hashes; semantic field joins; no reconstruction of original per-file serialization hashes",
        "inputs": inputs, "generated_input_edges": generated_inputs, "compiled_objects": units,
        "generated_compilation_outputs": generated_units, "archives": archives, "shared_targets": targets,
        "compiled_objects_outside_final_shared_inputs": outside,
        "wheels": wheels, "build_to_raw_wheel": build_to_raw, "wheel_payload_lineage": wheel_chain,
        "historical_candidate_binding": {"wheel_manifest_sha256": manifest_sha, "candidate_audit_sha256": audit_sha,
                                          "unlisted_static_archive_members": sorted(unlisted_archives)},
        "summary": {"package": package, "shared_targets": len(targets), "static_archives": len(archives),
                    "compiled_objects": len(units), "objects_in_final_shared_input_lists": len(submitted_objects),
                    "objects_outside_final_shared_input_lists": len(outside), "raw_payloads_bound": len(build_to_raw),
                    "candidate_native_payloads": len(wheel_chain), "candidate_static_archives_unlisted_by_historical_audit": len(unlisted_archives)},
        "limitations": ["Retained records are local historical evidence, not signed build attestations.",
                        "Archive membership and link input submission do not prove archive extraction or final section survival.",
                        "Retained source/header equality does not by itself prove every byte was read historically or survived compilation.",
                        "System and compiler inputs outside the retained /work tree remain unresolved.",
                        "Auditwheel changes are linked by recorded stages and hashes; this pass does not independently reproduce its transformations."]}
    for path, expected_digest in observed.items():
        if hash_file(path) != expected_digest:
            raise ValueError(f"Input changed during read-only inspection: {path.name}")
    result["observed_files_unchanged_after_read"] = len(observed)
    result["helper_sha256"] = observed[Path(__file__)]
    result["helper_dependencies"] = {Path(module.__file__).name: observed[Path(module.__file__)] for module in (graph_helper, evidence_helper)}
    output.mkdir(parents=True, exist_ok=False)
    destination = output / f"{package}-link-lineage.json"
    with destination.open("x") as report_stream:
        json.dump(result, report_stream, indent=2, sort_keys=True)
        report_stream.write("\n")
    with (output / "receipt.json").open("x") as report_stream:
        json.dump({"result": destination.name, "sha256": hash_file(destination), "helper_sha256": result["helper_sha256"],
                   "summary": result["summary"], "observed_files_unchanged_after_read": len(observed)}, report_stream, indent=2)
        report_stream.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--ledger-root", type=Path, required=True)
    parser.add_argument("--package", choices=("numpy", "scipy", "scikit-learn"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = join_package(args.retained_root, args.ledger_root, args.package, args.output_dir)
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
