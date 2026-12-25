#!/usr/bin/env python3
"""Inspect retained Linux numerical build inputs without rebuilding (#1457, 2026-10-19).

Inputs: retained /work tree, package sdist, raw/repaired/final wheels and Ninja.
Outputs: new JSON input, dependency, object and wheel-binding receipts. No candidate
code executes. Host system paths are never resolved against the current machine.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import subprocess
import tarfile
import zipfile


def digest(data: bytes) -> str:
    """Return a content identity, not a source-origin assertion."""
    return hashlib.sha256(data).hexdigest()


def resolve_retained(path: str, directory: str, root: Path) -> Path | None:
    """Map historical /work paths only; refuse symlinks escaping retained root."""
    historical = PurePosixPath(posixpath.normpath(posixpath.join(directory, path)))
    try:
        relative = historical.relative_to("/work")
    except ValueError:
        return None
    candidate = root.joinpath(*relative.parts)
    if not candidate.resolve().is_relative_to(root.resolve()):
        return None
    return candidate


def parse_deps(text: str) -> dict[str, list[str]]:
    """Read Ninja's dependency dump, rejecting truncation and duplicate objects."""
    result: dict[str, list[str]] = {}
    name: str | None = None
    expected = 0
    for line in [*text.splitlines(), ""]:
        if not line:
            if name is not None and len(result[name]) != expected:
                raise ValueError(f"Truncated dependencies: {name}")
            name = None
            continue
        if line.startswith("    ") and name is not None:
            result[name].append(line[4:])
            continue
        if name is None and line.endswith(": deps not found"):
            continue
        match = re.fullmatch(r"(.+): #deps (\d+), deps mtime \d+ \((?:VALID|STALE)\)", line)
        if not match or name is not None:
            raise ValueError("Unrecognized Ninja dependency record")
        name, count = match.groups()
        if name in result:
            raise ValueError(f"Duplicate object: {name}")
        expected = int(count)
        result[name] = []
    return result


def dependency_manifest(outputs: list[str]) -> str:
    """Declare passive nodes so Ninja does not filter its log to an empty graph."""
    lines = ["rule passive", "  command = false", "  deps = gcc"]
    for name in outputs:
        if "\n" in name or "\r" in name:
            raise ValueError("Newlines in Ninja target")
        escaped = name.replace("$", "$$").replace(" ", "$ ").replace(":", "$:")
        lines.append(f"build {escaped}: passive")
    return "\n".join(lines) + "\n"


def source_archive_index(path: Path) -> dict[str, str]:
    """Hash regular source members by exact path below the single package root."""
    result: dict[str, str] = {}
    roots: set[str] = set()
    with tarfile.open(path) as archive:
        for member in archive:
            if not member.isfile():
                continue
            parts = PurePosixPath(member.name).parts
            if len(parts) < 2 or ".." in parts or member.name.startswith("/"):
                raise ValueError(f"Unsafe source member: {member.name}")
            roots.add(parts[0])
            name = "/".join(parts[1:])
            if name in result:
                raise ValueError(f"duplicate source member: {name}")
            stream = archive.extractfile(member)
            assert stream is not None
            result[name] = digest(stream.read())
    if len(roots) != 1 or not result:
        raise ValueError("Expected a populated single-root source archive")
    return result


def native_members(path: Path) -> dict[str, str]:
    """Inventory native payloads without extracting or executing the wheel."""
    result = {}
    with zipfile.ZipFile(path) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("Duplicate wheel member")
        for member in archive.infolist():
            if member.is_dir():
                continue
            with archive.open(member) as stream:
                magic = stream.read(8)
                if magic.startswith((b"\x7fELF", b"!<arch>\n", b"!<thin>\n")) or re.search(
                    r"\.(?:so(?:\..*)?|a|o)$", member.filename
                ):
                    result[member.filename] = digest(magic + stream.read())
    if not result:
        raise ValueError("Wheel has no native payload")
    return result


def describe_input(path: str, directory: str, root: Path, source_dir: str,
                   source_index: dict[str, str]) -> dict:
    """Separate retained-file identity from its exact source-archive member."""
    historical = posixpath.normpath(posixpath.join(directory, path))
    retained = resolve_retained(path, directory, root)
    row: dict = {"historical_path": historical}
    if retained is None:
        row["status"] = "external-to-retained-root; bytes-unresolved"
    elif not retained.is_file():
        row["status"] = "retained-path-missing"
    else:
        row.update(sha256=digest(retained.read_bytes()), status="retained-bytes")
        prefix = f"/work/sources/{source_dir}/"
        if historical.startswith(prefix):
            member = historical[len(prefix):]
            upstream = source_index.get(member)
            row["source_archive_member"] = member
            row["source_archive_member_sha256"] = upstream
            row["source_comparison"] = (
                "equal" if upstream == row["sha256"] else "differs" if upstream else "not-in-sdist"
            )
    return row


def describe_output(path: str, directory: str, root: Path) -> dict:
    """Classify declared outputs without counting generated C as native objects."""
    retained = resolve_retained(path, directory, root)
    content = retained.read_bytes() if retained and retained.is_file() else None
    suffix = PurePosixPath(path).suffix.lower()
    kind = "other-declared-output"
    if suffix in {".c", ".cpp", ".cxx", ".h", ".hpp"}:
        kind = "generated-source"
    elif suffix in {".o", ".obj"}:
        kind = "native-object" if content and content.startswith(b"\x7fELF") else "object-output-unverified"
    return {"path": posixpath.normpath(posixpath.join(directory, path)), "kind": kind,
            "sha256": digest(content) if content is not None else None}


def inspect(args: argparse.Namespace) -> dict:
    """Collect historical records and current retained-byte agreement separately."""
    root = args.retained_root.resolve()
    build = root / f"{args.package}-build"
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=False)
    def identity(path: Path) -> dict[str, str]:
        return {"path": str(path.relative_to(root)), "sha256": digest(path.read_bytes())}
    source_record_path = root / f"{args.package}-source.json"
    source_record = json.loads(source_record_path.read_text())
    source_archive = root / "sources" / source_record["url"].rsplit("/", 1)[1]
    if digest(source_archive.read_bytes()) != source_record["sha256"]:
        raise ValueError("Retained source archive does not match recorded hash")
    source_index = source_archive_index(source_archive)
    source_dir = source_archive.name.removesuffix(".tar.gz")
    commands = json.loads((build / "compile_commands.json").read_text())
    depfile = build / ".ninja_deps"
    dep_probe = output / "ninja-inspection"
    dep_probe.mkdir()
    shutil.copyfile(depfile, dep_probe / ".ninja_deps")
    (dep_probe / "build.ninja").write_text(dependency_manifest([c["output"] for c in commands]))
    completed = subprocess.run(
        [str(args.ninja.resolve()), "-t", "deps"], cwd=dep_probe,
        text=True, capture_output=True, check=True,
    )
    (output / "ninja-deps.txt").write_text(completed.stdout)
    deps = parse_deps(completed.stdout)
    files: dict[str, dict] = {}

    def input_record(path: str, directory: str) -> str:
        historical = posixpath.normpath(posixpath.join(directory, path))
        if historical in files:
            return historical
        files[historical] = describe_input(path, directory, root, source_dir, source_index)
        return historical

    units = []
    for command in commands:
        directory = command["directory"]
        output_name = command["output"]
        units.append({
            "source": input_record(command["file"], directory),
            "output": describe_output(output_name, directory, root),
            "recorded_command": command.get("command", command.get("arguments")),
            "dependency_record_present": output_name in deps,
            "dependencies": [input_record(p, directory) for p in deps.get(output_name, [])],
        })
    distributions = {"scikit-learn": "scikit_learn"}
    distribution = distributions.get(args.package, args.package)

    def unique_wheel(folder: Path) -> Path:
        matches = sorted(folder.glob(f"{distribution}-*.whl"))
        if len(matches) != 1:
            raise ValueError(f"Expected one wheel in {folder.name}, got {len(matches)}")
        return matches[0]

    wheels = {name: unique_wheel(folder) for name, folder in {
        "raw": root / "raw-wheels", "repaired": root / "repaired-wheels" / distribution,
        "candidate": root / "wheels",
    }.items()}
    wheel_members = {name: native_members(path) for name, path in wheels.items()}
    installed = json.loads((build / "meson-info/intro-installed.json").read_text())
    bindings = []
    for original, destination in installed.items():
        relative = destination.split("/site-packages/", 1)[-1]
        if relative not in wheel_members["raw"]:
            continue
        retained = resolve_retained(original, "/work", root)
        current = digest(retained.read_bytes()) if retained and retained.is_file() else None
        bindings.append({"member": relative, "build_path": original, "build_sha256": current,
                         "raw_sha256": wheel_members["raw"][relative],
                         "matches_build": current == wheel_members["raw"][relative]})
    records = [
        source_record_path, source_archive, build / "compile_commands.json", build / "build.ninja",
        depfile, build / ".ninja_log", build / "meson-info/intro-installed.json",
        build / "meson-info/intro-targets.json", build / "meson-info/intro-compilers.json",
        root / f"{args.package}-build.log", root / f"{args.package}-build.log.command.json",
        root / f"{distribution}-repair.log", root / f"{distribution}-repair.log.command.json",
    ]
    receipts = {"compilation_database_entries": units, "inputs": list(files.values()), "build_to_raw": bindings,
                "native_members": wheel_members}
    for name, value in receipts.items():
        (output / f"{name}.json").write_text(json.dumps(value, indent=2) + "\n")
    summary = {
        "issue": 1457, "package": args.package, "assessment_date": "2026-10-19",
        "method": "Passive retained Meson/Ninja record and byte inspection; no build or candidate execution",
        "source": source_record, "historical_record_hashes": [identity(p) for p in records],
        "ninja_inspector": {"sha256": digest(args.ninja.resolve().read_bytes()),
                            "version": subprocess.check_output([str(args.ninja.resolve()), "--version"], text=True).strip()},
        "wheels": {name: identity(path) for name, path in wheels.items()},
        "compilation_database_entries": len(units),
        "entries_with_dependency_records": sum(u["dependency_record_present"] for u in units),
        "present_output_kinds": dict(Counter(u["output"]["kind"] for u in units if u["output"]["sha256"] is not None)),
        "missing_outputs": sum(u["output"]["sha256"] is None for u in units),
        "input_statuses": dict(Counter(r["status"] for r in files.values())),
        "source_comparisons": dict(Counter(r["source_comparison"] for r in files.values() if "source_comparison" in r)),
        "build_to_raw": {"matched": sum(b["matches_build"] for b in bindings), "compared": len(bindings),
                         "raw_members": len(wheel_members["raw"])},
        "repaired_to_candidate_native_identical": wheel_members["repaired"] == wheel_members["candidate"],
        "raw_to_repaired_native_identical": wheel_members["raw"] == wheel_members["repaired"],
        "compilers": json.loads((build / "meson-info/intro-compilers.json").read_text()),
        "detail_hashes": {p.name: digest(p.read_bytes()) for p in sorted(output.glob("*.json"))},
        "limitations": [
            "Retained records are historical local evidence, not signed build attestations.",
            "Compiled objects/headers include targets not necessarily linked or installed; inclusion requires final link analysis.",
            "Header inclusion is not itself proof that copyrightable material survived compilation.",
            "System/toolchain files outside retained /work remain unresolved, not substituted from this Mac.",
            "Auditwheel relocation changes raw binary bytes; its recorded invocation does not alone prove every transformation.",
            "Current retained bytes and timestamps alone do not prove those bytes were read historically.",
        ],
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--package", choices=["numpy", "scipy", "scikit-learn"], required=True)
    parser.add_argument("--ninja", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = inspect(args)
    print(json.dumps({key: summary[key] for key in ["package", "compilation_database_entries", "present_output_kinds", "input_statuses", "build_to_raw", "repaired_to_candidate_native_identical"]}, indent=2))


if __name__ == "__main__":
    main()
