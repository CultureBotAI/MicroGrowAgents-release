#!/usr/bin/env python3
"""Build bounded component ledgers from retained source-incorporation evidence.

Purpose: record four wheel families' recovered header/runtime provenance (#1457).
Inputs: exclusive collector receipts and hashed source/wheel text under --raw-root.
Outputs: new individual JSON ledgers under --output-dir; refuse overwrites.
Date: 2026-10-19. No builds, candidate imports, or legal eligibility conclusions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

PACKAGES = ("charset-normalizer", "contourpy", "kiwisolver", "pyyaml")
COLLECTED = {
    "charset-normalizer": "charset-normalizer-native-v2",
    "contourpy": "contourpy-native-v3",
    "kiwisolver": "kiwisolver-native-v2",
    "pyyaml": "pyyaml-native-v3",
}


def sha(data: bytes) -> str:
    """Return a SHA256 artifact identity."""
    return hashlib.sha256(data).hexdigest()


class Evidence:
    """Read receipts while verifying retained selected source and wheel text bytes."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.inputs: dict[str, str] = {}

    def checked(self, path: Path, expected: str | None = None) -> bytes:
        data = path.read_bytes()
        actual = sha(data)
        if expected is not None and actual != expected:
            raise ValueError(f"Evidence checksum mismatch: {path.name}")
        self.inputs[str(path.relative_to(self.root))] = actual
        return data

    def record(self, directory: str) -> dict[str, Any]:
        base = self.root / directory
        record = json.loads(self.checked(base / "receipt.json"))
        for item in record.get("source_members", []) + record.get("selected_source_members", []):
            self.checked(base / "source" / item["member"], item["sha256"])
        for profile in record.get("binary_profiles", []):
            for item in profile["text_members"]:
                self.checked(base / profile["profile"] / item["member"], item["sha256"])
        if "file" in record:
            self.checked(base / record["file"], record["sha256"])
        return record

    def component_source(self, directory: str) -> dict[str, Any]:
        record = self.record(directory)
        return {key: record[key] for key in ("url", "file", "sha256", "selected_source_members")}

    def fetched(self, directory: str) -> dict[str, Any]:
        record = self.record(directory)
        return {key: record[key] for key in ("url", "file", "sha256")}

    def native_payloads(self, directory: str, profile: str) -> list[bytes]:
        """Rebind every selected native member to its recorded digest."""
        record = self.record(directory)
        profiles = [item for item in record["binary_profiles"] if item["profile"] == profile]
        if len(profiles) != 1:
            raise ValueError("Missing or duplicate native profile")
        members = profiles[0]["native_members"]
        if not members or len({item["member"] for item in members}) != len(members):
            raise ValueError("Invalid native inventory")
        payloads = []
        for item in members:
            path = Path(item["member"])
            if path.is_absolute() or ".." in path.parts or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
                raise ValueError("Invalid native inventory member")
            payloads.append(self.checked(self.root / directory / profile / path, item["sha256"]))
        return payloads

    def strings(self, directory: str, profile: str) -> list[str]:
        """Extract markers from rehashed native bytes; derived text caches are untrusted."""
        pattern = re.compile(rb"mypy|pybind11|cppy|Cython|libyaml|0\.2\.5|site-packages/|CPyArg_|1\.18\.2", re.I)
        return sorted({
            value.decode("ascii")
            for data in self.native_payloads(directory, profile)
            for value in re.findall(rb"[\x20-\x7e]{6,}", data)
            if pattern.search(value)
        })


def source_members(source: dict[str, Any], suffixes: tuple[str, ...]) -> list[dict[str, Any]]:
    """Select unambiguous source locators without claiming unselected files are absent."""
    return [item for item in source["selected_source_members"] if item["member"].endswith(suffixes)]


def baseline(package: str, evidence: Evidence) -> dict[str, Any]:
    """Carry verified archive/native identities and bounded status vocabulary forward."""
    record = evidence.record(COLLECTED[package])
    profiles = []
    for profile in record["binary_profiles"]:
        evidence.native_payloads(COLLECTED[package], profile["profile"])
        profiles.append({key: profile[key] for key in (
            "profile", "wheel", "wheel_sha256", "wheel_url", "native_members", "text_members"
        )})
        for item in profiles[-1]["text_members"]:
            if "declared_build_config" in item:
                item["declared_build_config"] = {
                    key: value for key, value in item["declared_build_config"].items()
                    if key in {"contourpy_version", "pybind11_version", "meson_version", "mesonpy_version",
                               "compiler_name", "compiler_version", "linker_id", "cpp_std", "python_version",
                               "host_cpu", "host_cpu_system", "optimization", "buildtype"}
                }
    return {
        "schema_version": 1, "issue": 1457, "date": "2026-10-19", "package": package,
        "version": record["version"], "source_archive": record["source"], "binary_profiles": profiles,
        "scope": "Retained Linux AArch64 CPython3.13 and macOS ARM64 CPython3.13 candidate wheel bytes only.",
        "status_definitions": {
            "verified": "The specified bytes or directly observable property were checked; scope is stated per claim.",
            "correlated": "Source/configuration supports attribution without proving exact historical build-input bytes.",
            "unresolved": "Evidence needed for this specific claim has not been recovered in the stated search.",
        },
        "candidate_code_executed": False, "rebuild_performed": False,
        "exact_static_source_completeness_asserted": False, "legal_clearance_asserted": False,
        "compiler_and_python_header_closure": "Separate cross-package obligation; package source identity does not close it.",
        "components": [], "recovered_evidence": [], "remaining_gaps": [],
    }


def contourpy(evidence: Evidence, result: dict[str, Any]) -> None:
    source = evidence.component_source("pybind11-source-canary")
    tag = evidence.fetched("pybind11-tag")
    for profile in result["binary_profiles"]:
        config = next(item for item in profile["text_members"] if "declared_build_config" in item)
        if config["declared_build_config"]["pybind11_version"] != "3.0.0":
            raise ValueError("Unexpected ContourPy pybind11 declaration")
    result["components"] = [{
        "name": "pybind11", "version": "3.0.0", "presence_status": "verified",
        "version_status": "verified", "version_scope": "Version declared by build configuration inside each hashed wheel.",
        "historical_header_bytes_status": "unresolved", "source_status": "correlated",
        "source": source, "tag_resolution": tag,
        "upstream_revision": "ed5057ded698e305210269dafa57574ecf964483",
        "selected_license_terms": ["BSD-3-Clause"],
        "license_evidence": source_members(source, ("/LICENSE",)),
        "notice_actions": ["Retain pybind11 copyright, conditions and disclaimer in binary redistribution materials; do not imply endorsement."],
        "notice_delivery_status": "Requires review of the assembled distribution notice package; the wheel's project licence alone is not that review.",
    }]
    result["recovered_evidence"] = [{
        "status": "verified", "claim": "Both exact wheels declare pybind113.0.0, Meson1.8.2 and meson-python0.18.0.",
        "locator": "contourpy/util/_build_config.py; parsed as AST literals, never imported",
    }, {
        "status": "verified", "claim": "Linux declares GCC14.2.1/ld.bfd; macOS declares Clang15.0.0/ld64.",
        "locator": "Same wheel-bound build configuration; source src/meson.build supplies pybind11_dep to the extension.",
    }]
    result["remaining_gaps"] = [
        "No contemporaneous header-content digest, dependency file or build image archive proves that upstream3.0.0 header bytes were the exact compiled inputs.",
        "Conditional/transitive headers and compiler/runtime source incorporation still require the selected-platform closure review.",
    ]


def kiwisolver(evidence: Evidence, result: dict[str, Any]) -> None:
    old = evidence.component_source("cppy130-source")
    new = evidence.component_source("cppy131-source")
    def headers(src: dict[str, Any]) -> dict[str, str]:
        return {Path(item["member"]).name: item["sha256"] for item in src["selected_source_members"] if item["member"].endswith(".h")}
    if headers(old) != headers(new) or set(headers(new)) != {"cppy.h", "defines.h", "errors.h", "ptr.h"}:
        raise ValueError("Expected cppy header equivalence does not hold")
    debug = evidence.record("kiwisolver-dwarf-canary")
    evidence.checked(evidence.root / "kiwisolver-dwarf-canary/debug-line.txt", debug["output_sha256"])
    cppy_files = [name for name in debug["referenced_files"] if "/cppy/" in name]
    mac_debug = evidence.record("kiwisolver-dwarf-mac")
    evidence.checked(evidence.root / "kiwisolver-dwarf-mac/debug-line.txt", mac_debug["output_sha256"])
    result["components"] = [{
        "name": "cppy", "declared_build_requirement": "cppy>=1.3.0", "presence_status": "verified",
        "version_status": "unresolved", "source_status": "correlated",
        "sources": [old, new], "header_sha256_equal_across_1_3_0_and_1_3_1": headers(new),
        "tag_resolution": evidence.fetched("cppy131-tag"),
        "upstream_revision_1_3_1": "92caedc877b9ec93921ecd4c23bacaae212bf81d",
        "release_comparison": evidence.fetched("cppy-version-diff"),
        "selected_license_terms": ["BSD-3-Clause"],
        "license_evidence": source_members(new, ("/LICENSE",)),
        "notice_actions": ["Retain cppy's own copyright, BSD conditions and disclaimer in binary redistribution materials; do not imply endorsement."],
        "notice_delivery_status": "Review cppy-specific notice coverage, even though kiwi and cppy share a project family.",
    }]
    result["recovered_evidence"] = [{
        "status": "verified", "claim": "Retained Linux DWARF4 directly records cppy errors.h and ptr.h include paths.",
        "binary_sha256": debug["binary_sha256"], "debug_output_sha256": debug["output_sha256"],
        "source_file_names": [Path(name).name for name in cppy_files],
        "limit": "DWARF4 records zero mtime/length and no header-content hashes; it does not identify cppy version.",
    }, {
        "status": "verified", "claim": "The four cppy headers are byte-identical in separately hash-verified1.3.0 and1.3.1 sdists.",
        "header_sha256": headers(new),
    }, {
        "status": "verified", "claim": "Linux DWARF records CPython3.13.5 and GCC14 header families.",
        "locator": "kiwisolver-dwarf-canary/receipt.json referenced_files; cross-package toolchain review still required.",
    }, {
        "status": "verified", "claim": "No debug line table was returned for the selected macOS native member.",
        "binary_sha256": mac_debug["binary_sha256"], "debug_output_sha256": mac_debug["output_sha256"],
        "search_scope": "dwarfdump --debug-line on the complete retained native file, independent of gitignore.",
    }]
    result["remaining_gaps"] = [
        "Exact upstream cppy installation record and complete historical dependency/header hashes remain unverified on both platforms.",
        "Equal published header versions narrow the uncertainty but do not exclude a locally patched historical build input.",
        "macOS compiler/header provenance needs additional evidence; Linux source names alone do not close compiler-header terms.",
    ]


def charset_normalizer(evidence: Evidence, result: dict[str, Any]) -> None:
    source = evidence.component_source("mypy1182-source")
    sboms = []
    native_runtime_identifiers = []
    for profile, directory, filename in (
        (result["binary_profiles"][0], "charset-sbom-canary", "charset-linux.cdx.json"),
        (result["binary_profiles"][1], "charset-sbom-mac", "charset-mac.cdx.json"),
    ):
        sbom_source = evidence.fetched(directory)
        sbom = json.loads(evidence.checked(evidence.root / directory / filename))
        if sbom["metadata"]["component"]["version"] != "sha256:" + profile["wheel_sha256"]:
            raise ValueError("SBOM does not identify the retained wheel")
        sboms.append({"profile": profile["profile"], **sbom_source,
                      "declared_wheel_sha256": profile["wheel_sha256"],
                      "named_software_components": [item["name"] for item in sbom["components"] if item.get("purl")]})
        symbols = [value for value in evidence.strings(COLLECTED["charset-normalizer"], profile["profile"]) if "CPyArg_" in value]
        if not any("CPyArg_ParseTupleAndKeywords" in value for value in symbols):
            raise ValueError("Expected mypyc parser symbol is absent")
        native_runtime_identifiers.append({"profile": profile["profile"], "identifiers": symbols})
    result["components"] = [{
        "name": "mypyc embedded runtime", "presence_status": "verified", "version_status": "unresolved",
        "declared_build_requirement": "mypy>=1.4.1,<=1.18.2", "candidate_source_version": "1.18.2",
        "source_status": "correlated", "source": source,
        "upstream_revision": "df05f05555ee62dbdb9960c64cad186172e92be1",
        "build_recipe": evidence.fetched("mypyc-build-recipe"),
        "runtime_file_list": evidence.fetched("mypyc-runtime-list"),
        "selected_license_terms": ["MIT", "PSF-2.0", "0BSD"],
        "license_scope": "Terms directly present in the candidate runtime source, not a claim that every candidate file was linked.",
        "license_evidence": source_members(source, ("/LICENSE", "/mypyc/lib-rt/pythoncapi_compat.h", "/mypyc/lib-rt/pythonsupport.h", "/mypyc/lib-rt/getargs.c", "/mypyc/lib-rt/getargsfast.c")),
        "notice_actions": [
            "Include the mypyc MIT notice for incorporated runtime code.",
            "Preserve the PSF agreement/copyright and assess its changes-summary condition for the explicitly PSF-licensed parser/support portions.",
            "Retain the complete upstream LICENSE evidence, including its bundled Python historical terms; do not flatten this component to MIT alone.",
            "Record pythoncapi_compat's0BSD header separately; this is not a copyleft finding.",
        ],
        "notice_delivery_status": "Assembled binary-distribution notice coverage has not been established.",
    }]
    result["recovered_evidence"] = [{
        "status": "verified", "claim": "Both retained native runtimes contain CPyArg parser identifiers mapped to getargs.c/getargsfast.c in the candidate source.",
        "native_runtime_identifiers": native_runtime_identifiers,
    }, {
        "status": "verified", "claim": "Published per-wheel SBOMs bind the exact wheel hashes but inventory the package rather than the embedded mypyc runtime.",
        "sboms": sboms,
    }, {
        "status": "verified", "claim": "Candidate runtime LICENSE explicitly marks pythonsupport.h, getargs.c and getargsfast.c PSF-2.0; pythoncapi_compat.h declares0BSD.",
        "locators": ["mypy-1.18.2/LICENSE:30-36", "mypyc/lib-rt/pythoncapi_compat.h:1-12", "mypyc/lib-rt/pythonsupport.h:1-11"],
    }]
    result["remaining_gaps"] = [
        "Actual mypy version and complete runtime/header bytes used by each historical wheel build remain unverified; the build hook specifies a range.",
        "The package SBOM is not a source-incorporation SBOM and cannot close the runtime inventory.",
        "Generated translation units, conditional runtime participation and CPython/compiler-header closure remain unresolved.",
    ]


def pyyaml(evidence: Evidence, result: dict[str, Any]) -> None:
    cython = evidence.component_source("cython314-source")
    libyaml = evidence.component_source("libyaml-commit-source")
    identifiers = []
    for profile in result["binary_profiles"]:
        strings = evidence.strings(COLLECTED["pyyaml"], profile["profile"])
        if not any("_cython_3_1_4" in text for text in strings):
            raise ValueError("Expected Cython marker not present")
        members = sorted({match.group(1) for text in strings if (match := re.search(r"libyaml\.a\(([^)]+)\)", text))})
        identifiers.append({"profile": profile["profile"], "cython_marker": "_cython_3_1_4", "libyaml_archive_member_names": members})
    result["components"] = [{
        "name": "LibYAML", "version": "0.2.5", "presence_status": "verified",
        "version_status": "correlated", "source_status": "correlated", "source": libyaml,
        "upstream_revision": "2c891fc7a770e8ba2fec34fc6b545c672beb37e6",
        "tag_resolution": evidence.fetched("libyaml-tag"),
        "parent_release_revision": "49790e73684bebad1df05ef8d828fa12f685bffb",
        "release_workflow": evidence.fetched("pyyaml-release-ci"),
        "static_build_recipe": evidence.fetched("pyyaml-libyaml-recipe"),
        "selected_license_terms": ["MIT"], "license_evidence": source_members(libyaml, ("/License",)),
        "notice_actions": ["Include LibYAML's own copyright and MIT permission/disclaimer notice in the binary distribution materials."],
        "notice_delivery_status": "Assess LibYAML-specific notice inclusion in the final distribution, separately from PyYAML's project licence.",
    }, {
        "name": "Cython generated runtime snippets", "version": "3.1.4", "presence_status": "verified",
        "version_status": "verified", "version_scope": "Compiler-version marker embedded in both retained binaries.",
        "historical_generated_translation_unit_status": "unresolved", "source_status": "correlated", "source": cython,
        "selected_license_terms": ["Apache-2.0", "Cython upstream generated-output permission statement"],
        "license_evidence": source_members(cython, ("/LICENSE.txt", "/COPYING.txt")),
        "notice_actions": [
            "Preserve Cython COPYING.txt's generated-output permission statement for licensing review; do not automatically impose compiler-source terms on output snippets.",
            "If distributing Cython source/tooling itself, assess Apache-2.0 obligations separately from the generated-output statement.",
        ],
    }]
    result["recovered_evidence"] = [{
        "status": "verified", "claim": "Both wheels identify Cython3.1.4; macOS retains six LibYAML static archive object paths.",
        "binary_identifiers": identifiers,
    }, {
        "status": "verified", "claim": "PyYAML6.0.3's immutable workflow defaults to LibYAML0.2.5 and uses a recipe that configures --enable-shared=no.",
        "locators": [".github/workflows/ci.yaml:32-33,203-208,396-401", "packaging/build/libyaml.sh:5-9,35-39"],
        "limit": "CI caches LibYAML by platform/architecture/ref; tag selection and recipe identity do not prove cached archive contents.",
    }]
    result["remaining_gaps"] = [
        "Actual cached LibYAML archive/object hashes for the upstream wheel jobs remain unverified despite matching version and build recipe.",
        "Exact generated C files and source-mapped runtime snippets used by both wheel jobs were not recovered.",
        "Compiler/CPython-header incorporation and final assembled notice coverage remain separate checks.",
    ]


def build(package: str, raw_root: Path) -> dict[str, Any]:
    """Build one package ledger from rechecked evidence."""
    evidence = Evidence(raw_root)
    result = baseline(package, evidence)
    {"charset-normalizer": charset_normalizer, "contourpy": contourpy,
     "kiwisolver": kiwisolver, "pyyaml": pyyaml}[package](evidence, result)
    result["consumed_evidence"] = [{"relative_path": key, "sha256": value} for key, value in sorted(evidence.inputs.items())]
    result["generator"] = {"path": "scripts/adhoc/build_header_component_ledgers_20261019.py", "sha256": sha(Path(__file__).read_bytes())}
    return result


def main() -> None:
    """Write a new ledger; never replace retained evidence or previous output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", choices=PACKAGES, required=True)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.package, args.raw_root)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    destination = args.output_dir / f"{args.package}.json"
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(f"Wrote {destination}")


if __name__ == "__main__":
    main()
