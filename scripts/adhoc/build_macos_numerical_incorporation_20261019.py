#!/usr/bin/env python3
"""Recover passive macOS numerical source evidence for #1457 (2026-10-19).

Inputs: retained exact macOS wheels, source archives, candidate audit and original
SciPy build receipts/log. Outputs: new per-package JSON ledgers and hashed detail
records. No imports/installs/execution of candidate code or new builds occur.
"""

from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import importlib.util
import json
import re
import tarfile
import zipfile
from pathlib import Path
from typing import Any


MIGRATION = Path("provenance/license_alternatives/20261014-migration")
OLD = Path("provenance/license_alternatives/20261015-upstream-review")
RETAINED = Path("tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final")
WHEELS = {
    "numpy": ("numpy-2.2.6-cp313-cp313-macosx_14_0_arm64.whl", "f1372f041402e37e5e633e586f62aa53de2eac8d98cbfb822806ce4bbefcb74d"),
    "scipy": ("scipy-1.16.3+mga.flang1-cp313-cp313-macosx_26_0_arm64.whl", "b6ad6cc2eb76041f5b080f3b5e0f67f22e40016439db02e29741cb2a162466cd"),
    "scikit-learn": ("scikit_learn-1.8.0-cp313-cp313-macosx_12_0_arm64.whl", "edec98c5e7c128328124a029bceb09eda2d526997780fef8d65e9a69eead963e"),
}
MARKERS = re.compile(r"(?:_cython_[0-9_]+|pybind11|Pythran|LLVM OMP|LLVM version|Apple clang|clang version|libomp|libflang|FortranRuntime|libgfortran|libquadmath|OpenBLAS|Accelerate|libnpymath|libnpyrandom|pocketfft|libdivide|svm_train|linear_train|qh_new_qhull|qhull|superlu|unuran|BiasedUrn|Highs_run|xsf::|boost::math)")


def sha(data: bytes) -> str:
    """Return SHA256 identity."""
    return hashlib.sha256(data).hexdigest()


def load_helper(filename: str) -> Any:
    """Load this audit's passive helper code, never a candidate package."""
    path = Path(__file__).with_name(filename)
    spec = importlib.util.spec_from_file_location(filename.removesuffix(".py"), path)
    assert spec is not None and spec.loader is not None
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def native_kind(name: str, data: bytes) -> str | None:
    """Recognize native bytes, retaining static archives separately from dylibs."""
    if data.startswith((b"!<arch>\n", b"!<thin>\n")):
        return "static archive"
    if data.startswith((b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca", b"\x7fELF")):
        return "dynamic native"
    if name.endswith((".so", ".dylib", ".a")) or ".so." in name:
        raise ValueError(f"Unrecognized native bytes: {name}")
    return None


def static_members(data: bytes) -> list[dict[str, Any]]:
    """Read a BSD/GNU archive inventory without executing or extracting objects."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("Unsupported thin static archive")
    members = []
    offset = 8
    while offset < len(data):
        header = data[offset:offset + 60]
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("Truncated static archive")
        size = int(header[48:58].decode("ascii").strip())
        body = data[offset + 60:offset + 60 + size]
        if len(body) != size:
            raise ValueError("Truncated static archive member")
        name = header[:16].decode("ascii").strip()
        if name.startswith("#1/"):
            name_size = int(name[3:])
            if name_size > len(body):
                raise ValueError("Invalid archive name length")
            name = body[:name_size].rstrip(b"\0").decode("utf-8")
            body = body[name_size:]
        members.append({"name": name, "offset": offset, "bytes": len(body), "sha256": sha(body)})
        offset += 60 + size + size % 2
    return members


def inspect_wheel(path: Path, expected_sha: str, candidates: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, bytes]]:
    """Bind every candidate native hash; retain extra static archives explicitly."""
    if sha(path.read_bytes()) != expected_sha:
        raise ValueError("Unexpected wheel checksum")
    expected = {item["path"]: item for item in candidates}
    if not expected or len(expected) != len(candidates) or any(not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) for item in candidates):
        raise ValueError("Invalid candidate inventory")
    symbols = load_helper("summarize_pillow_incorporation_20261019.py").defined_symbols
    records, notices, texts = [], [], {}
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate wheel members")
        for name in names:
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Unsafe wheel member")
            if name.endswith("/"):
                continue
            data = archive.read(name)
            kind = native_kind(name, data)
            if kind:
                match = expected.get(name)
                if match and sha(data) != match["sha256"]:
                    raise ValueError(f"Native checksum mismatch: {name}")
                if kind == "dynamic native" and match is None:
                    raise ValueError(f"Unrecorded dynamic member: {name}")
                strings = sorted({value.decode("ascii") for value in re.findall(rb"[\x20-\x7e]{6,}", data) if MARKERS.search(value.decode("ascii"))})
                definitions = [] if kind == "static archive" else sorted(symbol for symbol in symbols(data) if MARKERS.search(symbol))
                records.append({"member": name, "sha256": sha(data), "bytes": len(data), "kind": kind,
                                "candidate_identity_verified": match is not None,
                                "retained_candidate_dynamic_links": match.get("linkage", []) if match else [],
                                "marker_strings": strings, "defined_marker_symbols": definitions,
                                "static_archive_members": static_members(data) if kind == "static archive" else []})
            if any(token in Path(name).name.lower() for token in ("license", "copying", "copyright", "notice")):
                notices.append({"member": name, "sha256": sha(data), "bytes": len(data)})
                texts[name] = data
            if Path(name).name in {"__config__.py", "WHEEL", "MGA-BUILD.txt", "_build_config.py"}:
                texts[name] = data
        if set(expected) != {row["member"] for row in records if row["candidate_identity_verified"]}:
            raise ValueError("Missing expected native member")
    return records, notices, texts


def build_log_evidence(text: str) -> dict[str, Any]:
    """Record bounded configuration/progress evidence without inferring final inputs."""
    rows = text.splitlines()
    groups = {"compilation_events": "Compiling ", "generation_events": "Generating ", "link_events": "Linking target "}
    result: dict[str, Any] = {key: [] for key in groups}
    for number, line in enumerate(rows, 1):
        event = re.match(r"^\[\d+/\d+\] (.*)", line)
        if event:
            for key, prefix in groups.items():
                if event[1].startswith(prefix):
                    result[key].append({"line": number, "event": event[1]})
    result["dependency_versions"] = [{"line": i, "text": line} for i, line in enumerate(rows, 1)
                                     if re.match(r"^(?:Dependency (?:xsimd|numpy|pybind11|accelerate)|(?:xsf|boost_math|qhull_r|highs)\| Project version:|Cython compiler)", line)]
    result["reconfigured_existing_build"] = any("meson setup --reconfigure" in line for line in rows)
    result["complete_compile_commands_recovered"] = False
    result["limit"] = "Progress output names targets; it does not preserve complete compile/link commands, included headers, generated bytes or selected archive members. Reconfiguration can reuse earlier objects."
    return result


def config_literals(data: bytes) -> dict[str, Any]:
    """Read selected literal fields from generated CONFIG, without importing it."""
    config = None
    for node in ast.parse(data).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "CONFIG" for target in node.targets):
            if config is not None or not isinstance(node.value, ast.Call) or len(node.value.args) != 1 or not isinstance(node.value.args[0], ast.Dict):
                raise ValueError("Unexpected CONFIG structure")
            config = node.value.args[0]
    if config is None:
        raise ValueError("No literal CONFIG dictionary")

    def literals(node: ast.Dict) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in zip(node.keys, node.values, strict=True):
            if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
                continue
            if isinstance(value, ast.Dict):
                result[key.value] = literals(value)
            elif key.value in {"name", "version", "linker", "detection method", "cpu", "system"} and isinstance(value, ast.Constant):
                result[key.value] = value.value
        return result

    result = literals(config)
    return {key: result[key] for key in ("Compilers", "Build Dependencies", "Machine Information") if key in result}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--package", choices=sorted(WHEELS), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    root, package = args.evidence_root, args.package
    consumed: list[dict[str, Any]] = []

    def read(relative: Path | str, expected: str | None = None) -> bytes:
        relative = Path(relative)
        data = (root / relative).read_bytes()
        if expected is not None and sha(data) != expected:
            raise ValueError(f"Retained input checksum mismatch: {relative}")
        consumed.append({"path": str(relative), "sha256": sha(data)})
        return data

    audit = json.loads(read(MIGRATION / "candidate-environment-audit.json"))
    expected = [item for item in audit["native"] if item["distribution"] == package]
    wheel_name, wheel_sha = WHEELS[package]
    wheel_path = root / RETAINED / "wheels" / wheel_name
    read(RETAINED / "wheels" / wheel_name, wheel_sha)
    native, notices, texts = inspect_wheel(wheel_path, wheel_sha, expected)
    metadata = json.loads(read(OLD / f"sources/{package}.json"))
    archive_path = root / metadata["archive_path"]
    read(metadata["archive_path"], metadata["archive_sha256"])
    source_records: dict[str, dict[str, Any]] = {}
    source_texts: dict[str, bytes] = {}
    with tarfile.open(archive_path) as archive:
        for member in archive:
            if not member.isfile():
                continue
            name = member.name.split("/", 1)[1]
            if name in source_records or Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Unsafe or duplicate source archive member")
            stream = archive.extractfile(member)
            assert stream is not None
            data = stream.read()
            source_records[name] = {"member": member.name, "sha256": sha(data), "bytes": len(data)}
            if Path(name).name in {"meson.build", "meson_options.txt", "pyproject.toml", "svm.cpp"} or any(token in Path(name).name.lower() for token in ("license", "copying", "copyright")):
                source_texts[name] = data
    if not source_records:
        raise ValueError("Empty source archive")
    groups_helper = load_helper("summarize_numerical_incorporation_20261019.py")
    components = []
    for name, prefix, terms, notice_paths in groups_helper.GROUPS[package]:
        matched = [row for path, row in source_records.items() if path.startswith(prefix)]
        notice_records = []
        for path in notice_paths:
            if path in source_records:
                notice_records.append({"path": path, **source_records[path]})
        components.append({"name": name, "source_prefix": prefix, "source_candidate_files": len(matched),
                           "status": "correlated source candidate; exact historical compiled subset unresolved",
                           "terms_for_review": terms, "notice_records": notice_records,
                           "missing_notice_locators": [p for p in notice_paths if p not in source_records],
                           "obligation": "Assess source-specific grants and retain applicable copyright, attribution, conditions and disclaimers; this is not legal clearance."})
    recipes = [{"path": name, **source_records[name]} for name in source_texts if Path(name).name in {"meson.build", "meson_options.txt", "pyproject.toml"}]
    wheel_text_records = [{"member": name, "sha256": sha(data), "bytes": len(data)} for name, data in texts.items()]
    declared_config = [{"member": name, "sha256": sha(data), "literal_fields": config_literals(data),
                        "status": "verified declaration inside exact wheel; original compiler-input bytes not thereby recovered"}
                       for name, data in texts.items() if Path(name).name == "__config__.py"]
    for name, data in texts.items():
        target = args.output_dir / "wheel-text" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    # Source hashes come from the package's independently verified archive, not the Linux build tree.
    detail = {"native_members": native, "source_members": source_records, "source_build_recipes": recipes}
    provenance: dict[str, Any] = {}
    if package == "scipy":
        checks = {item["path"]: item["sha256"] for item in json.loads(read(MIGRATION / "SHA256SUMS.json"))}
        for name in ("scipy-build-provenance.json", "scipy-wheel-provenance.json", "compiler-provenance.json"):
            provenance[name] = json.loads(read(MIGRATION / name, checks[name]))
        if provenance["scipy-build-provenance.json"]["source_sha256"] != metadata["archive_sha256"] or provenance["scipy-wheel-provenance.json"]["sha256"] != wheel_sha:
            raise ValueError("SciPy source/wheel receipt does not bind the selected artifacts")
        environment = read(MIGRATION / "build-environment.txt", checks["build-environment.txt"])
        provenance["build_environment_packages"] = environment.decode().splitlines()
        log = read(MIGRATION / "scipy-build.log.gz", checks["scipy-build.log.gz"])
        provenance["build_log"] = build_log_evidence(gzip.decompress(log).decode())
        helpers = json.loads(read(MIGRATION / "helper-scripts.json"))
        provenance["retained_recipe_helpers"] = []
        for item in helpers:
            if Path(item["path"]).name in {"build_permissive_scipy_20261014.py", "flang_native_runtime_20261014.sh", "package_permissive_scipy_20261014.py", "prepare_permissive_flang_20261014.py"}:
                read(item["path"], item["sha256"])
                provenance["retained_recipe_helpers"].append(item)
        provenance["compiler_status"] = "Original compiler bottle digests/versions retained; no bottle, compiler binary or original object inventory is inferred from Linux artifacts."
    all_links = sorted({link for row in native for link in row["retained_candidate_dynamic_links"]})
    bundled = [row for row in native if row["member"].endswith(".dylib")]
    compiler_runtime = []
    if package == "scipy":
        runtime_member = "scipy/.dylibs/libflang_rt.runtime.dylib"
        runtime = next(row for row in bundled if row["member"] == runtime_member)
        runtime_notice = next(row for row in notices if row["member"].endswith("/LLVM-Flang-LICENSE.TXT"))
        if runtime_notice["sha256"] != provenance["scipy-wheel-provenance.json"]["runtime_notice_sha256"]:
            raise ValueError("Bundled Flang notice differs from original repair receipt")
        compiler_runtime.append({"name": "LLVM Flang Fortran runtime", "status": "verified bundled bytes and embedded notice; source-object closure unresolved",
                                 "member": runtime_member, "sha256": runtime["sha256"], "version_in_build_receipt": "23.1.3",
                                 "notice": runtime_notice, "declared_terms": "Apache-2.0 WITH LLVM-exception, preserving included third-party and legacy notices",
                                 "compiler_acquisition_receipt": next(row for row in provenance["compiler-provenance.json"] if row["name"] == "flang"),
                                 "limit": "The original bottle digest and repair recipe are retained. The pre-repair runtime and exact source/object map are not recovered; delocate changes install names/signatures, so the shipped digest is not asserted identical to a bottle member.",
                                 "notice_action": "Retain the complete embedded LLVM-Flang notice and review source-specific exceptions; no blanket compiler-family licence conclusion."})
    elif package == "scikit-learn":
        runtime = next(row for row in bundled if row["member"] == "sklearn/.dylibs/libomp.dylib")
        runtime_notice = next(row for row in notices if row["member"].endswith("/licenses/COPYING"))
        if b"Name: libomp runtime library" not in texts[runtime_notice["member"]]:
            raise ValueError("Missing bundled OpenMP attribution")
        compiler_runtime.append({"name": "LLVM OpenMP runtime", "status": "verified bundled bytes, identity markers and explicit wheel notice",
                                 "member": runtime["member"], "sha256": runtime["sha256"], "notice": runtime_notice,
                                 "source_repository_declared_by_notice": "https://github.com/llvm/llvm-project",
                                 "declared_terms": "Apache-2.0 WITH LLVM-exception, preserving included third-party and legacy notices",
                                 "embedded_runtime_markers": [value for value in runtime["marker_strings"] if "LLVM OMP" in value or "libomp-" in value],
                                 "version_status": "unresolved: OMP API/runtime labels and build-compiler Clang11.1 do not uniquely identify the LLVM release or source commit",
                                 "notice_action": "Retain full wheel COPYING including the libomp section; exact runtime nested sources and any source-specific notices remain a closure item."})
    summaries = [{key: value for key, value in row.items() if key not in {"marker_strings", "defined_marker_symbols", "static_archive_members"}} |
                 {"marker_string_count": len(row["marker_strings"]), "defined_marker_count": len(row["defined_marker_symbols"]),
                  "static_archive_member_count": len(row["static_archive_members"])} for row in native]
    payload = json.dumps(detail, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    compressed = gzip.compress(payload, mtime=0)
    detail_name = f"{package}-macos-details.json.gz"
    (args.output_dir / detail_name).write_bytes(compressed)
    ledger = {"issue": 1457, "date": "2026-10-19", "package": package, "profile": "macos-arm64-cp313",
              "wheel": {"filename": wheel_name, "sha256": wheel_sha}, "native_members": summaries,
              "candidate_dynamic_members_verified": len(expected), "shipped_additional_static_archives": sum(row["kind"] == "static archive" and not row["candidate_identity_verified"] for row in native),
              "wheel_notices": notices, "wheel_text": wheel_text_records,
              "wheel_declared_build_configuration": declared_config,
              "source_archive": {key: metadata[key] for key in ("archive_url", "archive_sha256", "upstream_version")},
              "source_status": "Original source archive matches the SciPy build receipt." if package == "scipy" else "Published source candidate at matching release; no compiler-input hash receipt recovered for this upstream macOS wheel.",
              "components": components, "historical_build_provenance": provenance,
              "compiler_runtime_components": compiler_runtime,
              "runtime_map": {"retained_dynamic_links": all_links, "bundled_libraries": [{"member": row["member"], "sha256": row["sha256"]} for row in bundled],
                              "blas": "System Accelerate; external OS framework, no bundled BLAS dylib in the complete selected wheel inventory." if package in {"numpy", "scipy"} else "scikit-learn delegates BLAS calls through the Python numerical stack; its own retained wheel bundles libomp.",
                              "scope": "Dynamic links are original audit observations tied to matching native hashes; static compiler/header incorporation remains separate."},
              "details": {"file": detail_name, "sha256": sha(compressed), "uncompressed_sha256": sha(payload)},
              "unresolved": [
                  "Complete original compile/link commands, generated source/configuration bytes and included headers are not established; static source membership is not inferred from matching version labels.",
                  "Original Apple SDK, CPython headers, libc++/compiler-rt source bytes and selected compiler-generated/runtime routines need source-specific closure; OS dynamic linkage does not exclude inlined compiler or header code.",
                  "Per-file and nested source notices can add to the named candidate groups; this is not an exhaustive licensing inventory or clearance.",
                  "Linux retained build-tree objects, headers and command databases are not used as evidence for macOS compilation.",
              ], "inputs": consumed, "candidate_code_executed": False, "rebuild_performed": False,
              "exact_static_source_completeness_asserted": False, "legal_clearance_asserted": False,
              "generator_sha256": sha(Path(__file__).read_bytes()),
              "helper_sha256": {name: sha(Path(__file__).with_name(name).read_bytes()) for name in ("summarize_pillow_incorporation_20261019.py", "summarize_numerical_incorporation_20261019.py")}}
    if package == "numpy":
        ledger["selection_note"] = "Only macosx_14_0 is the accepted candidate. The macosx_11_0 wheel differs in all 19 originally audited dynamic files and its bundled OpenBLAS/GCC libraries do not describe this profile. The two .a files are shipped wheel content, outside the original dynamic-only candidate scan and not asserted scientifically exercised."
    path = args.output_dir / f"{package}-macos.json"
    path.write_text(json.dumps(ledger, indent=2) + "\n")
    print(json.dumps({"package": package, "candidate_dynamic_members_verified": len(expected), "native_members": len(native), "ledger_sha256": sha(path.read_bytes())}))


if __name__ == "__main__":
    main()
