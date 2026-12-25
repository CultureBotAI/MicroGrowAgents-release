#!/usr/bin/env python3
"""Collect source-incorporation evidence without executing candidate code.

Purpose: trace four retained wheel families to build/runtime/header evidence (#1457).
Inputs: retained 20261015 upstream evidence and 20261019 macOS wheel audit, or a URL.
Outputs: exclusive raw evidence directory with hashes and selected source/wheel text.
Date: 2026-10-19. This establishes evidence identity, never licensing clearance.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import tarfile
import urllib.request
import urllib.parse
import zipfile
from pathlib import Path
from typing import Any

from audit_upstream_binary_evidence_20261019 import is_native_member

OLD = Path("provenance/license_alternatives/20261015-upstream-review")
RAW = Path("tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp")
TEXT_NAMES = {"pyproject.toml", "setup.py", "setup.cfg", "meson.build", "meson_options.txt", "backend.py", "CMakeLists.txt"}
STRING_PATTERN = re.compile(rb"mypy|pybind11|cppy|Cython|libyaml|0\.2\.5|site-packages/|CPyArg_|1\.18\.2", re.I)


def digest(data: bytes) -> str:
    """Hash bytes using the artifact identity algorithm."""
    return hashlib.sha256(data).hexdigest()


def checked_read(path: Path, expected: str) -> bytes:
    """Reject mismatched retained inputs before using their content."""
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"SHA256 mismatch: {path.name}")
    return data


def write_new(path: Path, data: bytes) -> None:
    """Write a new evidence member, refusing collisions and overwrites."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def inspect(package: str, root: Path, output: Path, source_only: bool = False) -> dict[str, Any]:
    """Bind selected build text and native-member identities to retained archives."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", package):
        raise ValueError("Expected a normalized package name")
    output.mkdir(parents=True, exist_ok=False)
    inputs: list[dict[str, str]] = []

    def load(relative: Path) -> Any:
        data = (root / relative).read_bytes()
        inputs.append({"path": str(relative), "sha256": digest(data)})
        return json.loads(data)

    source = load(OLD / "sources" / f"{package}.json")
    archive = root / source["archive_path"]
    checked_read(archive, source["archive_sha256"])
    source_files = []
    with tarfile.open(archive, "r:*") as stream:
        for source_member in stream.getmembers():
            if not source_member.isfile():
                continue
            relative = Path(source_member.name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe source archive member")
            selected = (
                relative.name in TEXT_NAMES
                or any(token in relative.name.lower() for token in ("license", "copyright", "copying", "notice"))
                or relative.suffix in {".c", ".cpp", ".h", ".hpp", ".pyx", ".pxd", ".cmake", ".wrap", ".sh"}
                or ".github/workflows" in source_member.name
                or "_build_config" in source_member.name
            )
            if not selected:
                continue
            extracted = stream.extractfile(source_member)
            if extracted is None:
                raise ValueError("Source member has no data")
            data = extracted.read()
            write_new(output / "source" / relative, data)
            source_files.append({"member": source_member.name, "sha256": digest(data), "bytes": len(data)})

    if source_only:
        return {
            "issue": 1457, "package": package, "version": source["upstream_version"],
            "source": {key: source[key] for key in ("archive_url", "archive_sha256")},
            "source_members": source_files, "consumed_inputs": inputs,
            "script_sha256": digest(Path(__file__).read_bytes()), "source_only": True,
            "candidate_code_executed": False, "binary_identity_verified_in_this_run": False,
            "exact_historical_build_inputs_asserted": False, "legal_clearance_asserted": False,
        }

    scope = load(OLD / "scope.json")
    linux = load(OLD / "wheel-summary.json")
    mac = load(RAW / "mac-native-audit-final/summary.json")
    package_scope = next(row for row in scope["packages"] if row["name"] == package)
    linux_record = next(row for row in linux["results"] if row["name"] == package)
    mac_record = next(row for row in mac["packages"] if row["name"] == package)
    profiles = []
    for platform, trials, expected_native in (
        ("linux-aarch64-cp313", linux_record["trials"], package_scope["native_files"]),
        ("macos-arm64-cp313", mac_record["trials"], None),
    ):
        if len(trials) != 1:
            raise ValueError(f"Ambiguous retained trial count for {package}/{platform}")
        trial = trials[0]
        expected_hash = trial.get("sha256", trial.get("wheel_sha256"))
        if platform.startswith("linux"):
            wheel = root / "tmp/publication-upstream-review-20261015/wheels" / trial["filename"]
        else:
            matches = sorted((root / RAW).glob(f"mac-native-audit*/wheels/{trial['filename']}"))
            if not matches:
                raise FileNotFoundError(trial["filename"])
            wheel = matches[0]
        checked_read(wheel, expected_hash)
        required = expected_native if expected_native is not None else trial["native_members"]
        expected = {row["path"]: row["sha256"] for row in required}
        if not expected or len(expected) != len(required) or not all(
            re.fullmatch(r"[0-9a-f]{64}", value) for value in expected.values()
        ):
            raise ValueError("Invalid expected native inventory")
        native = []
        text = []
        embedded = []
        with zipfile.ZipFile(wheel) as wheel_stream:
            if len(wheel_stream.namelist()) != len(set(wheel_stream.namelist())):
                raise ValueError("Duplicate wheel member")
            for member in wheel_stream.namelist():
                path = Path(member)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError("Unsafe wheel member")
                if member.endswith("/"):
                    continue
                data = wheel_stream.read(member)
                if member in expected or is_native_member(member, data[:8]):
                    identity = digest(data)
                    if expected.get(member) != identity:
                        raise ValueError(f"Unrecorded or mismatched native member: {member}")
                    native.append({"member": member, "sha256": identity})
                    write_new(output / platform / path, data)
                    strings = sorted({
                        value.decode("ascii") for value in re.findall(rb"[\x20-\x7e]{6,}", data)
                        if STRING_PATTERN.search(value)
                    })
                    embedded.append({"member": member, "strings": strings})
                elif "_build_config" in member or any(
                    token in path.name.lower() for token in ("license", "copyright", "copying", "notice")
                ) or path.name in {"WHEEL", "METADATA", "RECORD"}:
                    write_new(output / platform / path, data)
                    entry: dict[str, Any] = {"member": member, "sha256": digest(data), "bytes": len(data)}
                    if path.name == "_build_config.py":
                        tree = ast.parse(data.decode("utf-8"))
                        returns = [node for node in ast.walk(tree) if isinstance(node, ast.Return)]
                        if len(returns) != 1 or not isinstance(returns[0].value, ast.Call):
                            raise ValueError("Unexpected build configuration syntax")
                        entry["declared_build_config"] = {
                            kw.arg: ast.literal_eval(kw.value) for kw in returns[0].value.keywords
                        }
                    text.append(entry)
        if {row["member"] for row in native} != set(expected):
            raise ValueError("Missing retained native member")
        write_new(output / f"{platform}-strings.json", json.dumps(embedded, indent=2).encode() + b"\n")
        profiles.append({
            "profile": platform, "wheel": trial["filename"], "wheel_sha256": expected_hash,
            "wheel_url": trial["url"], "native_members": native, "text_members": text,
        })
    return {
        "issue": 1457, "package": package, "version": source["upstream_version"],
        "source": {key: source[key] for key in ("archive_url", "archive_sha256")},
        "source_members": source_files, "binary_profiles": profiles, "consumed_inputs": inputs,
        "script_sha256": digest(Path(__file__).read_bytes()),
        "candidate_code_executed": False, "exact_historical_build_inputs_asserted": False,
        "legal_clearance_asserted": False,
    }


def main() -> None:
    """Fetch source text or inspect one package through the same exclusive output path."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    collect = sub.add_parser("inspect")
    collect.add_argument("--package", required=True)
    collect.add_argument("--evidence-root", type=Path, required=True)
    collect.add_argument("--output-dir", type=Path, required=True)
    collect.add_argument("--source-only", action="store_true")
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--url", required=True)
    fetch.add_argument("--name", required=True)
    fetch.add_argument("--output-dir", type=Path, required=True)
    fetch.add_argument("--sha256")
    fetch.add_argument("--inspect-source", action="store_true")
    debug = sub.add_parser("debug")
    debug.add_argument("--binary", type=Path, required=True)
    debug.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        record = inspect(args.package, args.evidence_root, args.output_dir, args.source_only)
    elif args.command == "debug":
        args.output_dir.mkdir(parents=True, exist_ok=False)
        native_hash = digest(args.binary.read_bytes())
        command = ["dwarfdump", "--debug-line", str(args.binary)]
        result = subprocess.run(command, check=True, capture_output=True, timeout=120)
        write_new(args.output_dir / "debug-line.txt", result.stdout)
        directories: dict[int, str] = {}
        files = set()
        name = ""
        for line in result.stdout.decode("utf-8").splitlines():
            if line.startswith("debug_line["):
                directories = {}
            directory = re.match(r'include_directories\[\s*(\d+)\] = "(.*)"', line)
            filename = re.match(r'\s+name: "(.*)"', line)
            index = re.match(r"\s+dir_index: (\d+)", line)
            if directory:
                directories[int(directory[1])] = directory[2]
            elif filename:
                name = filename[1]
            elif index and name:
                files.add(str(Path(directories.get(int(index[1]), "")) / name))
                name = ""
        record = {
            "binary_name": args.binary.name, "binary_sha256": native_hash,
            "tool": "dwarfdump --debug-line", "output_sha256": digest(result.stdout),
            "referenced_files": sorted(files),
            "dwarf_versions": sorted(set(re.findall(r"version: (\d+)", result.stdout.decode()))),
            "candidate_executed": False,
            "limit": "Debug line names identify recorded inputs, not their exact source bytes or complete build coverage.",
            "script_sha256": digest(Path(__file__).read_bytes()),
        }
    else:
        if Path(args.name).name != args.name or not args.url.startswith("https://"):
            raise ValueError("Fetch requires an HTTPS URL and a plain output filename")
        args.output_dir.mkdir(parents=True, exist_ok=False)
        with urllib.request.urlopen(args.url, timeout=120) as response:
            data = response.read()
            final_url = urllib.parse.urlunsplit(urllib.parse.urlsplit(response.url)._replace(query="", fragment=""))
        if args.sha256 is not None and digest(data) != args.sha256:
            raise ValueError("Fetched source SHA256 mismatch")
        write_new(args.output_dir / args.name, data)
        record = {"url": args.url, "resolved_url": final_url, "file": args.name,
                  "sha256": digest(data), "bytes": len(data),
                  "script_sha256": digest(Path(__file__).read_bytes())}
        if args.inspect_source:
            selected = []
            with tarfile.open(args.output_dir / args.name, "r:*") as stream:
                for member in stream.getmembers():
                    path = Path(member.name)
                    if path.is_absolute() or ".." in path.parts:
                        raise ValueError("Unsafe fetched archive member")
                    if not member.isfile() or not (
                        any(token in path.name.lower() for token in ("license", "copyright", "copying", "notice"))
                        or path.suffix in {".h", ".hpp", ".c", ".cpp"}
                        and any(part in path.parts for part in ("include", "lib-rt", "Utility", "src"))
                    ):
                        continue
                    source_stream = stream.extractfile(member)
                    if source_stream is None:
                        raise ValueError("Selected source member has no data")
                    content = source_stream.read()
                    write_new(args.output_dir / "source" / path, content)
                    selected.append({"member": member.name, "sha256": digest(content), "bytes": len(content)})
            record["selected_source_members"] = selected
    write_new(args.output_dir / "receipt.json", json.dumps(record, indent=2, sort_keys=True).encode() + b"\n")
    print(f"Recorded {args.output_dir / 'receipt.json'}")


if __name__ == "__main__":
    main()
