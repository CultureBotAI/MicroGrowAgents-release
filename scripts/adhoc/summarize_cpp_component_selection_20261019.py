#!/usr/bin/env python3
"""Audit DuckDB/Matplotlib source selection for #1457, 2026-10-19.

Inputs: retained hashed source/wheel archives and recover_cpp receipts.
Outputs: new package ledger and complete source-file hash inventory in owned scratch.
This reads archive bytes and symbol tables only; it never imports candidate code.
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import json
import re
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from summarize_pillow_incorporation_20261019 import defined_symbols, require_native_inventory


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def new_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def archive_files(path: Path, expected: str) -> dict[str, bytes]:
    """Verify a source archive and read regular members without extraction."""
    if sha(path.read_bytes()) != expected:
        raise ValueError("source archive checksum mismatch")
    members: dict[str, bytes] = {}
    with tarfile.open(path) as archive:
        for item in archive:
            if not item.isfile():
                continue
            pieces = PurePosixPath(item.name).parts
            if item.name.startswith("/") or ".." in pieces or len(pieces) < 2:
                raise ValueError("unsafe or unrooted archive member")
            name = "/".join(pieces[1:])
            if name in members:
                raise ValueError("duplicate archive member")
            handle = archive.extractfile(item)
            assert handle is not None
            members[name] = handle.read()
    if not members:
        raise ValueError("empty source archive")
    return members


def notice_name(path: str) -> bool:
    return Path(path).name.lower().startswith(("license", "copying", "copyright", "notice", "ftl."))


def wheel_notice_markers(archive: zipfile.ZipFile, package: str) -> dict[str, Any]:
    """Search every archive member, independent of filename and gitignore.

    A marker match is a locator, not a finding that the full notice is compliant.
    A missing marker does not exclude differently worded notices outside this wheel.
    """
    markers = ({"matplotlib-license": b"license agreement for matplotlib", "qhull-notice": b"qhull is free software", "freetype-ftl": b"the freetype project license", "agg-permission": b"permission to copy, use, modify, sell and distribute this software", "tcl-header-notice": b"this software is copyrighted by the regents of the university", "pybind11-name": b"pybind11"}
               if package == "matplotlib" else {"icu-copyright": b"unicode, inc.", "bison-exception": b"version 2.2 of bison", "jemalloc-copyright": b"copyright (c) 2002-present jason evans", "apache-license": b"apache license", "libpg-query-copyright": b"pganalyze"})
    found: dict[str, list[str]] = {key: [] for key in markers}
    for entry in archive.infolist():
        if entry.is_dir():
            continue
        content = archive.read(entry).lower()
        for key, marker in markers.items():
            if marker in content:
                found[key].append(entry.filename)
    return {"scope": "all bytes of every non-directory wheel member; ignored files and filename conventions do not limit this search", "member_count": sum(not entry.is_dir() for entry in archive.infolist()), "markers": found, "limit": "Positive hits are locators only. Negative hits indicate missing exact source-notice markers within this wheel, not absence of differently worded/external notices or a legal conclusion."}


def file_record(files: dict[str, bytes], path: str, **extra: Any) -> dict[str, Any]:
    data = files[path]
    return {"path": path, "sha256": sha(data), "bytes": len(data), **extra}


def matplotlib_details(files: dict[str, bytes], root: Path, derived: Path) -> dict[str, Any]:
    native_sources = {}
    for key, wrap_name in (("freetype", "freetype-2.6.1"), ("qhull", "qhull")):
        wrap_path = f"subprojects/{wrap_name}.wrap"
        cfg = configparser.ConfigParser()
        cfg.read_string(files[wrap_path].decode())
        spec = cfg["wrap-file"]
        archive = root / "tmp/publication-upstream-review-20261015/archives" / spec["source_filename"]
        source = archive_files(archive, spec["source_hash"])
        source_inventory = [file_record(source, path) for path in sorted(source)]
        destination = derived / f"{key}-source-inventory.json"
        new_json(destination, source_inventory)
        native_sources[key] = {
            "url": spec["source_url"], "sha256": spec["source_hash"],
            "filename": spec["source_filename"], "wrap": file_record(files, wrap_path),
            "status": "verified archive digest equals hash enforced by retained release Meson wrap",
            "inventory_sha256": sha(destination.read_bytes()), "source_file_count": len(source),
            "notices": [file_record(source, path) for path in sorted(source) if notice_name(path)],
            "patches": [file_record(files, path) for path in sorted(files)
                        if path.startswith(f"subprojects/packagefiles/{spec['patch_directory']}/")],
        }
    agg_build = "extern/agg24-svn/meson.build"
    agg_sources = re.findall(r"'([^']+\.cpp)'", files[agg_build].decode())
    components = [
        {"component": "Matplotlib", "license": "LicenseRef-Matplotlib (PSF-derived)", "obligation": "retain copyright, license and warranty terms; document modifications", "evidence": ["LICENSE/LICENSE"]},
        {"component": "vendored AGG 2.4", "license": "LicenseRef-AGG-2.4-Permissive", "obligation": "retain the source copyright/permission notice in all copies", "evidence": [agg_build, "extern/agg24-svn/include/agg_basics.h"], "binding": "release unconditionally compiles its patched AGG static library; this is the permissively licensed 2.4 source, not a later GPL AGG release"},
        {"component": "FreeType 2.6.1", "license": "(FTL OR GPL-2.0-or-later) AND BSD-3-Clause AND MIT AND MIT-Modern-Variant AND Zlib", "selected_route": "FTL plus the indicated source-specific permissive terms", "obligation": "include FreeType acknowledgement, preserve FTL and individual notices", "evidence": ["subprojects/freetype-2.6.1.wrap", "subprojects/packagefiles/freetype-2.6.1-meson/meson.build"], "binding": "hashed source plus Matplotlib patches build static FreeType by default; its gzip code includes internal zlib sources; no system library inference from version alone"},
        {"component": "Qhull 8.0.2", "license": "Qhull", "obligation": "retain copyright/permission/disclaimer and identify source modifications", "evidence": ["subprojects/qhull.wrap", "subprojects/packagefiles/qhull-8.0.2/meson.build"], "binding": "hashed source; explicit 17-file reentrant qhull static target linked into _qhull"},
        {"component": "pybind11 headers", "license": "BSD-3-Clause", "obligation": "retain pybind11 copyright, conditions and disclaimer; establish exact build header revision", "evidence": ["pyproject.toml", "meson.build", "src/meson.build"], "binding": "build requirement >=2.13.2 excluding2.13.3; binary ABI marker corroborates compilation but does not identify exact patch version"},
        {"component": "Tcl/Tk header excerpts", "license": "TCL", "obligation": "retain full Tcl/Tk notice verbatim", "evidence": ["src/_tkmini.h", "src/_tkagg.cpp", "src/meson.build"], "binding": "_tkagg builds copied header declarations and looks up Tcl/Tk dynamically; external Tcl/Tk runtime remains a separate boundary"},
        {"component": "fonts and non-native assets", "license": "source-specific font/data licenses", "obligation": "preserve every wheel/source license entry, including STIX, DejaVu, BaKoMa and other shipped font notices", "evidence": [path for path in sorted(files) if path.startswith("LICENSE/")], "binding": "data assets are additional distribution obligations, not statically linked executable code"},
    ]
    return {"components": components, "native_source_archives": native_sources,
            "agg_static_source_files": [file_record(files, f"extern/agg24-svn/{path}") for path in agg_sources],
            "selection": ["system-freetype=false and system-qhull=false are release defaults; retained wheel symbol/link evidence must be considered alongside these defaults", "macOS adds _macosx with Cocoa framework headers; Linux does not build that target", "AGG, FreeType and Qhull headers/static objects may survive only partially after optimization; no linker map was recovered"],
            "recipe_paths": ["meson.build", "meson.options", "src/meson.build", "extern/meson.build", agg_build, "pyproject.toml", ".github/workflows/cibuildwheel.yml"],
            "unresolved": ["exact build-time pybind11 header version and complete transitive include list", "original compiler/linker map and generated FreeType configuration", "confirm full notice aggregation for statically incorporated dependencies; upstream generic wheel notice is not by itself source-license closure"]}


def duckdb_details(files: dict[str, bytes]) -> dict[str, Any]:
    prefix = "external/duckdb/"
    base = prefix + "third_party/"
    compiled = re.findall(r"add_subdirectory\(([^)]+)\)", files[base + "CMakeLists.txt"].decode().split("if(NOT WIN32", 1)[0])
    terms = {
        "fmt": "MIT WITH optional object-code notice exception", "libpg_query": "BSD-3-Clause AND PostgreSQL AND (GPL-2.0-or-later WITH Bison-exception-2.2)",
        "re2": "BSD-3-Clause", "miniz": "MIT", "utf8proc": "MIT AND Unicode data terms", "hyperloglog": "MIT", "skiplist": "MIT", "fastpforlib": "Apache-2.0", "mbedtls": "Apache-2.0 OR GPL-2.0-or-later", "fsst": "MIT", "yyjson": "MIT", "zstd": "BSD-3-Clause", "brotli": "MIT", "lz4": "BSD-2-Clause", "snappy": "BSD-3-Clause AND MIT source exception", "thrift": "Apache-2.0 AND MIT source exceptions", "parquet": "Apache-2.0 plus included attribution notices", "fast_float": "MIT", "tdigest": "Apache-2.0", "pcg": "MIT", "concurrentqueue": "BSD-2-Clause OR BSL-1.0", "ska_sort": "BSL-1.0", "vergesort": "MIT", "pdqsort": "Zlib", "jaro_winkler": "MIT", "httplib": "MIT", "snowball": "BSD-3-Clause",
    }
    components = []
    for name, expression in terms.items():
        folder = f"{base}{name}/"
        notices = [file_record(files, path) for path in sorted(files) if path.startswith(folder) and notice_name(path)]
        cmakes = [file_record(files, path) for path in sorted(files) if path.startswith(folder) and path.endswith("CMakeLists.txt")]
        components.append({"component": name, "license": expression, "source_prefix": folder,
                           "status": "verified source/notice bytes; incorporation correlated with recipe and positive binary evidence",
                           "selection": "explicit core CMake target" if name in compiled else "Parquet sources or header/optional consumers require individual selection evidence",
                           "notices": notices, "build_files": cmakes,
                           "obligation": "retain applicable source/binary notices, disclaimers and any Apache NOTICE/modified-file attribution; per-file exceptions remain authoritative"})
    for name, folder, license_value in (("ICU", prefix + "extension/icu/third_party/icu/", "Unicode/ICU terms AND bundled third-party notices"), ("jemalloc", prefix + "extension/jemalloc/jemalloc/", "BSD-2-Clause")):
        components.append({"component": name, "license": license_value, "source_prefix": folder,
                           "notices": [file_record(files, path) for path in sorted(files) if path.startswith(folder) and notice_name(path)],
                           "status": "verified default source recipe and positive binary evidence; exact object closure unresolved",
                           "obligation": "retain full component and nested third-party notices in binary distribution materials"})
    components.append({"component": "pybind11 headers", "license": "BSD-3-Clause", "status": "correlated by build dependency and binary ABI strings; exact header revision unresolved", "obligation": "retain source copyright/conditions/disclaimer; retrieve build header version"})
    parser_path = base + "libpg_query/src_backend_parser_gram.cpp"
    parser = files[parser_path].decode()
    if "special exception" not in parser[:3000] or "version 2.2 of Bison" not in parser[:3000]:
        raise ValueError("expected Bison exception not found in actual generated parser")
    return {"components": components, "explicit_core_third_party_targets": compiled,
            "bison_exception": {**file_record(files, parser_path), "locator": "generated parser header lines1-34", "status": "verified GPL-2.0-or-later skeleton retains Bison special exception; larger-work use is distinguished from distributing a parser generator"},
            "selection": ["pyproject.toml explicitly selects core_functions,json,parquet,icu,jemalloc", "cmake/duckdb_loader.cmake removes jemalloc for non-Linux release builds; Linux ARM64 remains enabled", "Parquet CMake explicitly compiles bundled Thrift/Parquet types, Snappy, LZ4 and Brotli sources and links mbedTLS/Zstd", "ICU uses WITH_INTERNAL_ICU=true by default and builds a static extension", "BUILD_UNITTESTS, BUILD_SHELL and BUILD_BENCHMARKS default OFF for Python; TPC-E is behind the unit-test/build-TPC-E conditions", "TPC-H/TPC-DS are not in the selected extension list; recipe exclusion is stronger than a missing binary string but is not a recovered original linker map"],
            "recipe_paths": ["pyproject.toml", "CMakeLists.txt", "cmake/duckdb_loader.cmake", base + "CMakeLists.txt", prefix + "CMakeLists.txt", prefix + "extension/extension_config.cmake", prefix + "extension/parquet/CMakeLists.txt", prefix + "extension/icu/CMakeLists.txt", prefix + "extension/jemalloc/CMakeLists.txt"],
            "unresolved": ["original build configuration, exact pybind11 headers and compiler/runtime inputs", "complete per-translation-unit include/object map, including optional/header-only code and nested ICU source/data selection", "positive TPC exclusion evidence is the source recipe, not an original executed build log; preserve source archive TPC notices without asserting they are linked", "wheel ships project/Spark notices; full static-component notice aggregation must be assembled and reviewed"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--package", choices=("duckdb", "matplotlib"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--derived-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.derived_dir.exists():
        parser.error("refusing existing outputs")
    args.derived_dir.mkdir(parents=True)
    receipt_path = args.raw / "receipt.json"
    receipt = json.loads(receipt_path.read_text())
    if receipt["package"] != args.package:
        raise ValueError("wrong package receipt")
    collected_profiles = receipt.get("binary_profiles")
    if not isinstance(collected_profiles, list) or len(collected_profiles) != 2 or any(
        not isinstance(profile, dict) for profile in collected_profiles
    ) or {profile.get("profile") for profile in collected_profiles} != {"linux-aarch64-cp313", "macos-arm64-cp313"}:
        raise ValueError("Expected both retained platform profiles exactly once")
    meta_path = args.evidence_root / f"provenance/license_alternatives/20261015-upstream-review/sources/{args.package}.json"
    meta = json.loads(meta_path.read_text())
    if meta["archive_sha256"] != receipt["source"]["archive_sha256"]:
        raise ValueError("source metadata and collection receipt disagree")
    files = archive_files(args.evidence_root / meta["archive_path"], receipt["source"]["archive_sha256"])
    for entry in receipt["source_members"]:
        relative = entry["member"].split("/", 1)[1]
        if sha(files[relative]) != entry["sha256"] or sha((args.raw / "source" / entry["member"]).read_bytes()) != entry["sha256"]:
            raise ValueError("source receipt/file mismatch")
    inventory = [file_record(files, path) for path in sorted(files)]
    inventory_path = args.derived_dir / "source-inventory.json"
    new_json(inventory_path, inventory)
    profiles = []
    needles = (("jemalloc", "je_malloc", "icu_66", "Brotli", "ZSTD_", "snappy", "mbedtls", "duckdb_re2", "duckdb_fmt", "duckdb_miniz", "utf8proc", "hyperloglog", "skiplist", "FastPFor", "fsst", "yyjson", "duckdb_fast_float", "duckdb_jaro_winkler", "LZ4_", "duckdb_thrift", "base_yyparse", "pybind11_internals", "tpch_init", "tpcds_init", "dbgen")
               if args.package == "duckdb" else ("FT_Init_FreeType", "FT_Library_Version", "FT_New_Face", "qh_new_qhull", "3agg", "pybind11_internals", "inflate", "Tk_PhotoPutBlock", "2.6.1", "2020.2"))
    for profile in receipt["binary_profiles"]:
        wheel_dir = "tmp/publication-upstream-review-20261015/wheels" if profile["profile"].startswith("linux") else "tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels"
        wheel = args.evidence_root / wheel_dir / profile["wheel"]
        if sha(wheel.read_bytes()) != profile["wheel_sha256"]:
            raise ValueError("wheel archive hash changed")
        require_native_inventory(wheel, [{"path": member["member"], "sha256": member["sha256"]}
                                         for member in profile["native_members"]])
        binaries = []
        for member in profile["native_members"]:
            data = (args.raw / profile["profile"] / member["member"]).read_bytes()
            if sha(data) != member["sha256"]:
                raise ValueError("native payload checksum mismatch")
            symbols = defined_symbols(data)
            strings = re.findall(rb"[ -~]{6,}", data)
            binaries.append({**member, "defined_symbol_count": len(symbols),
                             "defined_symbol_markers": {needle: {"count": sum(needle in value for value in symbols), "examples": sorted(value for value in symbols if needle in value)[:5]} for needle in needles if any(needle in value for value in symbols)},
                             "string_marker_counts": {needle: sum(needle.encode() in value for value in strings) for needle in needles if any(needle.encode() in value for value in strings)}})
        with zipfile.ZipFile(wheel) as archive:
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("duplicate wheel member")
            for member in profile["native_members"]:
                if sha(archive.read(member["member"])) != member["sha256"]:
                    raise ValueError("native receipt does not match wheel member")
            notices = [{"path": name, "sha256": sha(archive.read(name)), "bytes": len(archive.read(name))} for name in archive.namelist() if not name.endswith("/") and notice_name(name)]
            coverage = wheel_notice_markers(archive, args.package)
        profiles.append({"profile": profile["profile"], "wheel": profile["wheel"], "wheel_sha256": profile["wheel_sha256"], "wheel_url": profile["wheel_url"], "native_members": binaries, "all_named_wheel_notices": notices, "notice_marker_coverage": coverage})
    details = duckdb_details(files) if args.package == "duckdb" else matplotlib_details(files, args.evidence_root, args.derived_dir)
    recipes = [file_record(files, path) for path in details.pop("recipe_paths")]
    ledger = {"schema": "mga-incorporation-package-v1", "issue": 1457, "date": "2026-10-19", "package": args.package, "version": receipt["version"], "scope": "both retained scientifically tested ARM64 candidate profiles", "status": "source selection and notice mapping recovered; exact historical transitive build inputs remain incomplete", "source": receipt["source"], "profiles": profiles, "source_inventory": {"file_count": len(files), "sha256": sha(inventory_path.read_bytes())}, "source_notices": [item for item in inventory if notice_name(item["path"])], "recipe_evidence": recipes, **details,
              "method": "verify archive, receipt and every inspected native hash; read source files and ELF/Mach-O symbol tables without candidate imports/execution; positive symbols corroborate incorporation, missing symbols never establish absence",
              "inputs": [{"path": str(receipt_path), "sha256": sha(receipt_path.read_bytes())}, {"path": str(meta_path.relative_to(args.evidence_root)), "sha256": sha(meta_path.read_bytes())}], "generator_sha256": sha(Path(__file__).read_bytes()), "symbol_parser_sha256": sha(Path(__file__).with_name("summarize_pillow_incorporation_20261019.py").read_bytes()), "legal_clearance_asserted": False}
    ledger["native_inventory_verifier_sha256"] = sha(Path(__file__).with_name("audit_upstream_binary_evidence_20261019.py").read_bytes())
    new_json(args.output, ledger)
    print(json.dumps({"output": str(args.output), "sha256": sha(args.output.read_bytes()), "source_files": len(files), "profile_native_counts": {item["profile"]: len(item["native_members"]) for item in profiles}}))


if __name__ == "__main__":
    main()
