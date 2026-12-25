#!/usr/bin/env python3
"""Bound optional C++ dependencies to retained HiGHS and RapidFuzz evidence.

Purpose: distinguish core, optional and benchmark sources for #1457; fix #1471 grants.
Inputs: retained hashed source archives and Linux/macOS native-member receipts.
Outputs: exclusive per-package JSON ledgers with source selections and proof limits.
Date: 2026-10-19. No candidate execution/builds, environment changes or legal clearance.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from build_header_component_ledgers_20261019 import Evidence, sha
from build_small_native_source_ledgers_20261019 import cython_component, descriptor, generated_metadata, require_members, source_archive
from summarize_pillow_incorporation_20261019 import defined_symbols


def cmake_source_list(text: str, variable: str) -> list[str]:
    """Read exactly one literal source list, never evaluate a CMake program."""
    text = re.sub(r"#[^\n]*", "", text)
    matches = re.findall(r"\bset\(\s*" + re.escape(variable) + r"\s+([^)]*)\)", text, re.S)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous CMake source list")
    paths = matches[0].split()
    if not paths or any(not re.fullmatch(r"[A-Za-z0-9_./-]+", path) for path in paths):
        raise ValueError("Unresolved CMake source expression")
    if len(paths) != len(set(paths)):
        raise ValueError("Duplicate CMake source member")
    return paths


def pdqsort_component(files: dict[str, bytes]) -> dict[str, Any]:
    """Bind the separately granted header and named source users, not linked bytes."""
    notice = "extern/pdqsort/license.txt"
    source_paths = ["extern/pdqsort/pdqsort.h", "highs/mip/HighsDomain.cpp", "highs/util/HFactor.cpp"]
    require_members(files, [notice, *source_paths])
    return {
        "name": "pdqsort", "terms": "Zlib",
        "selection": "The retained core sources HighsDomain.cpp and HFactor.cpp include and call the bundled pdqsort header; this is separate from the optional highs_extras target.",
        "status": "verified retained-source grant and named source-use evidence; original compiler include closure and linked-byte selection remain unresolved",
        "exact_historical_incorporation_asserted": False,
        "notice_evidence": [descriptor(notice, files[notice])],
        "source_evidence": [descriptor(path, files[path]) for path in source_paths],
    }


def highspy(files: dict[str, bytes], result: dict[str, Any]) -> list[str]:
    """Describe source-declared core and separate optional-extra targets."""
    recipes = ["pyproject.toml", "CMakeLists.txt", "highspy/CMakeLists.txt", "highs/CMakeLists.txt", "extern/CMakeLists.txt", "cmake/sources.cmake", "cmake/FindHipoDeps.cmake", "highs/HighsExternalApi.cpp"]
    notices = ["LICENSE.txt", "extern/amd/amd.h", "extern/amd/SuiteSparse_config.h", "extern/metis/LICENSE.txt", "extern/rcm/LICENSE", "extern/zstr/LICENSE", "highs/io/filereaderlp/LICENSE"]
    require_members(files, recipes + notices)
    pyproject = files["pyproject.toml"].decode()
    if not all(re.search(rf'^{name}\s*=\s*"ON"', pyproject, re.M) for name in ("HIPO", "HIPO_PYTHON")):
        raise ValueError("The source's declared HiGHS Python profile changed")
    if "set(BUILD_SHARED_EXTRAS_LIB ON)" not in files["highspy/CMakeLists.txt"].decode():
        raise ValueError("The separate-extras configuration changed")
    groups = {}
    for variable in ("basiclu_sources", "ipx_sources", "hipo_sources", "factor_highs_sources", "hipo_util_sources", "amd_sources", "metis_sources", "rcm_sources", "blas_sources"):
        names = cmake_source_list(files["cmake/sources.cmake"].decode(), variable)
        base = "extern/" if variable in {"amd_sources", "metis_sources", "rcm_sources", "blas_sources"} else "highs/"
        paths = [base + name for name in names]
        require_members(files, paths)
        groups[variable] = [descriptor(path, files[path]) for path in paths]
    result["declared_source_groups"] = groups
    result["components"] = [
        {"name": "HiGHS core including HIPO engine, IPX and BasicLU source groups", "terms": "MIT project source licence; retain per-file notices", "selection": "highs/CMakeLists.txt supplies the core source groups; pyproject enables HIPO and HIPO_PYTHON", "status": "verified source recipe; positive native definitions/markers are recorded separately", "notice_evidence": [descriptor("LICENSE.txt", files["LICENSE.txt"])]},
        pdqsort_component(files),
        {"name": "Optional AMD and SuiteSparse configuration", "terms": "BSD-3-Clause in the retained current headers", "selection": "extern/CMakeLists.txt adds these sources to highs_extras under HIPO; Python recipe selects shared extras", "status": "optional source-distribution component; not asserted statically linked into selected main wheel", "notice_evidence": [descriptor(n, files[n]) for n in notices if "/amd/" in n]},
        {"name": "Optional METIS", "terms": "Apache-2.0 plus source-specific GKlib notices", "selection": "Separate highs_extras target", "status": "optional component; exact incorporation not inferred from the word HIPO", "notice_evidence": [descriptor("extern/metis/LICENSE.txt", files["extern/metis/LICENSE.txt"])]},
        {"name": "Optional RCM", "terms": "MIT", "selection": "Separate highs_extras target", "status": "optional component", "notice_evidence": [descriptor("extern/rcm/LICENSE", files["extern/rcm/LICENSE"])]},
        {"name": "LP file reader", "terms": "MIT", "selection": "Core file-reader sources", "status": "source-backed correlation", "notice_evidence": [descriptor("highs/io/filereaderlp/LICENSE", files["highs/io/filereaderlp/LICENSE"])]},
        {"name": "zstr and zlib", "terms": "MIT wrapper; Zlib terms for an actual zlib payload", "selection": "highs/CMakeLists.txt gates include/link setup on ZLIB AND ZLIB_FOUND", "status": "conditional; exact selected library/configuration not established here", "notice_evidence": [descriptor("extern/zstr/LICENSE", files["extern/zstr/LICENSE"])]},
        {"name": "pybind11 headers", "terms": "BSD-3-Clause", "selection": "pyproject requires pybind11 without an exact version; _core links pybind11::headers", "status": "source recipe and native ABI correlated; historical header version unresolved"},
    ]
    result["selection_findings"] = [
        "The Python source profile enables HIPO/HIPO_PYTHON and shared extras. Engine code and AMD/METIS/RCM ordering dependencies are different targets.",
        "HighsExternalApi.cpp selects a runtime-loaded libhighs_extras library when HIGHS_SHARED_EXTRAS_LIBRARY is defined; the static branch calls its API directly.",
        "highs/CMakeLists.txt directly links highs_extras only in the non-shared-extras branch. The retained Python recipe installs _core and highs, not the optional extras target.",
        "All six retained native members are individually hashed; aliases with identical library hashes are distinct archive entries, not six distinct compilation outputs.",
        "No native member is named libhighs_extras in the retained whole-wheel native inventory. This filename observation and source recipe do not exclude optimized/static incorporation under an undocumented build override.",
    ]
    if any("highs_extras" in member["member"] for p in result["binary_profiles"] for member in p["native_members"]):
        raise ValueError("Extras payload present; revise component selection")
    result["notice_actions"] = [
        "Retain full MIT project/component notices and pybind11 BSD terms for the code actually distributed.",
        "Preserve pdqsort's separate Zlib notice and source-specific restrictions; the general HiGHS MIT notice does not replace it. Both retained wheels already include the pdqsort entry in THIRD_PARTY_NOTICES.md.",
        "If optional extras or source archives are distributed, include their own AMD/SuiteSparse BSD, METIS Apache/GKlib and RCM MIT notices; review actual BLAS and platform SDK conditions separately.",
    ]
    result["remaining_gaps"] += ["Exact executed CMake options and generated HConfig.h; exact pybind11 version; compiler/runtime headers; any actual zlib linkage; optional-extras runtime acquisition profile."]
    return recipes + notices


def rapidfuzz(files: dict[str, bytes], result: dict[str, Any], headers: Evidence) -> list[str]:
    """Keep bundled header selection distinct from optional benchmark source trees."""
    recipes = ["CMakeLists.txt", "src/rapidfuzz/CMakeLists.txt", "src/rapidfuzz/distance/CMakeLists.txt", "pyproject.toml", "src/rapidfuzz/process_cpp.hpp", "extern/taskflow/CMakeLists.txt", "extern/taskflow/taskflow/taskflow.hpp", "extern/rapidfuzz-cpp/CMakeLists.txt"]
    notices = ["LICENSE", "extern/taskflow/LICENSE", "extern/rapidfuzz-cpp/LICENSE", "extern/taskflow/3rd-party/eigen-3.3.7/COPYING.GPL", "extern/taskflow/3rd-party/eigen-3.3.7/COPYING.LGPL", "extern/taskflow/3rd-party/eigen-3.3.7/COPYING.MPL2"]
    require_members(files, recipes + notices)
    top = files["CMakeLists.txt"].decode()
    if not all(re.search(r"set\(" + flag + r"\s+OFF", top) for flag in ("TF_BUILD_CUDA", "TF_BUILD_TESTS", "TF_BUILD_EXAMPLES")):
        raise ValueError("Bundled Taskflow profile changed")
    if "find_package(Taskflow" not in top or "find_package(rapidfuzz" not in top:
        raise ValueError("System-versus-bundled choice changed")
    result["components"] = [
        {"name": "RapidFuzz Python/C++ sources", "terms": "MIT", "selection": "Five selected ARM64 extensions; x86-only feature/SIMD targets are conditioned on architecture", "status": "verified wheel membership and source recipe; exact executed flags unresolved", "notice_evidence": [descriptor("LICENSE", files["LICENSE"])]},
        {"name": "rapidfuzz-cpp", "terms": "MIT", "bundled_version_declaration": "3.3.3", "selection": "CMake first accepts a system rapidfuzz3.3.3 package, otherwise uses extern/rapidfuzz-cpp", "status": "actual header use correlated; exact system/bundled historical content choice unresolved", "notice_evidence": [descriptor("extern/rapidfuzz-cpp/LICENSE", files["extern/rapidfuzz-cpp/LICENSE"])]},
        {"name": "Taskflow", "terms": "MIT", "bundled_version_declaration": "3.9.0 (TF_VERSION300900)", "selection": "process_cpp.hpp directly includes Taskflow and parallel for_each headers; system versions3.3 through3.10 are searched before bundled fallback", "status": "direct source dependency verified; exact historical header choice unresolved", "notice_evidence": [descriptor("extern/taskflow/LICENSE", files["extern/taskflow/LICENSE"])]},
        cython_component(headers, "3.1.3"),
    ]
    generated = []
    for name, data in files.items():
        if name.startswith("src/rapidfuzz/") and name.endswith(".cxx"):
            meta = generated_metadata(data)
            if meta:
                generated.append({**descriptor(name, data), "generator_version": meta["generator_version"]})
    result["generated_sources_in_archive"] = generated
    result["selection_findings"] = [
        "Taskflow is an INTERFACE header library. The process module includes taskflow/taskflow.hpp and taskflow/algorithm/for_each.hpp and creates tf::Taskflow operations.",
        "The fallback explicitly disables Taskflow CUDA, tests and examples; its bundled benchmark/profiler defaults are OFF. rapidfuzz-cpp also defaults benchmark/test/fuzzer targets OFF.",
        "Taskflow's source archive also carries Eigen/TBB and other benchmark/demo trees with distinct licences. Their presence is not proof of compiled inclusion; preserving source archive notices remains separate from the selected binary recipe.",
        "Eigen GPL/LGPL/MPL notice files are preserved as source-distribution evidence. No blanket binary exclusion is inferred from a string search; recipe settings and a missing original depfile are stated separately.",
        "The module recipe prefers retained generated .cxx files when present and otherwise invokes Cython; generated-source identities are recorded without asserting they were unchanged historical wheel inputs.",
    ]
    result["source_distribution_only_notices"] = [descriptor(n, files[n]) for n in notices if "/eigen-" in n]
    result["notice_actions"] = ["Retain RapidFuzz, rapidfuzz-cpp and Taskflow MIT notices for their incorporated code; preserve separate notices for any redistributed benchmark/source assets. Retain Cython's explicit generated-output permission evidence."]
    result["remaining_gaps"] += ["Historical system-versus-bundled header resolution, selected Taskflow version and complete conditional include closure; original generated .cxx hashes and compiler configuration."]
    return recipes + notices


def build(package: str, root: Path, raw: Path, header_raw: Path) -> dict[str, Any]:
    evidence = Evidence(raw.parent)
    record = evidence.record(raw.name)
    source, files = source_archive(root, package)
    if source["sha256"] != record["source"]["archive_sha256"]:
        raise ValueError("Source archive receipt mismatch")
    profiles = record["binary_profiles"]
    if len(profiles) != 2 or {p["profile"] for p in profiles} != {"linux-aarch64-cp313", "macos-arm64-cp313"}:
        raise ValueError("Expected both platform profiles")
    result: dict[str, Any] = {
        "schema_version": 1, "issue": 1457, "date": "2026-10-19", "package": package,
        "version": record["version"], "source_archive": source, "binary_profiles": profiles,
        "candidate_code_executed": False, "rebuild_performed": False,
        "exact_static_source_completeness_asserted": False, "legal_clearance_asserted": False,
        "native_definition_evidence": [], "remaining_gaps": ["A source recipe or native marker alone is not an executed historical build attestation. Original compiler dependency files and linker maps remain unrecovered."]}
    for profile in profiles:
        payloads = evidence.native_payloads(raw.name, profile["profile"])
        for member, data in zip(profile["native_members"], payloads, strict=True):
            symbols = defined_symbols(data)
            pattern = r"hipo|ipx|basiclu|HighsExtras_" if package == "highspy" else r"Taskflow|taskflow|Executor|rapidfuzz"
            selected = sorted(symbol for symbol in symbols if re.search(pattern, symbol, re.I))
            markers = sorted({s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{6,}", data) if re.search(rb"_cython_[0-9_]+|__pybind11_internals", s)})
            result["native_definition_evidence"].append({"profile": profile["profile"], **member, "defined_symbol_count": len(symbols), "selected_defined_count": len(selected), "selected_defined_examples": selected[:15], "abi_markers": markers[:15], "limit": "Undefined imports are excluded. Stripping/optimization may remove symbols; absent names do not prove absent code."})
        if package == "rapidfuzz" and not any(b"_cython_3_1_3" in data for data in payloads):
            raise ValueError("Expected RapidFuzz native generator marker not found")
    headers = Evidence(header_raw)
    selected = highspy(files, result) if package == "highspy" else rapidfuzz(files, result, headers)
    result["source_selection_evidence"] = [descriptor(name, files[name]) for name in selected]
    result["native_verification_scope"] = "Every retained native member named by each platform's complete wheel-inventory receipt was rehashed; symbol tables were read as bytes without loading or executing libraries."
    result["consumed_evidence"] = [{"path": name, "sha256": value} for name, value in sorted(evidence.inputs.items())]
    result["consumed_cython_evidence"] = [{"path": name, "sha256": value} for name, value in sorted(headers.inputs.items())]
    result["generator_sha256"] = sha(Path(__file__).read_bytes())
    result["helper_sha256"] = {name: sha(Path(__file__).with_name(name).read_bytes()) for name in ("build_header_component_ledgers_20261019.py", "build_small_native_source_ledgers_20261019.py", "summarize_pillow_incorporation_20261019.py")}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", choices=("highspy", "rapidfuzz"), required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--header-raw", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    target = args.output_dir / f"{args.package}.json"
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    result = build(args.package, args.evidence_root, args.raw, args.header_raw)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with target.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"Recorded {target}")


if __name__ == "__main__":
    main()
