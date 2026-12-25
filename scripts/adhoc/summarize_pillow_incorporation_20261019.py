#!/usr/bin/env python3
"""Build a source-bound Pillow incorporation ledger for #1457 (2026-10-19).

Inputs: retained exact wheels/audits and read-only upstream evidence fetched by
recover_pillow_incorporation_20261019.py. Outputs: new JSON ledger and raw source
inventories. No candidate imports, builds, installs, or binary execution occur.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import tarfile
import zipfile
from pathlib import Path
from typing import Any

from audit_upstream_binary_evidence_20261019 import inspect_wheel

PILLOW_REV = "bb1d8e8ab8d29048624d96e3ee53cecf7c13d13d"
DEPENDS_REV = "8aa03253ae251784d8cbee25d783fefde7589a70"
MULTIBUILD_REV = "4546f4d4820ffd0104b872c3b6187260b3e64edc"
AVIF_REV = "c5240fc79fe5c2407e10afd35f5505ef6333ea49"
SHIM_REV = "12b65ab2c37decd4e83368ef91e7e66042d046f7"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require_native_inventory(wheel: Path, expected: list[dict[str, Any]]) -> dict[str, Any]:
    """Refuse partial inventories before reporting whole-wheel native verification."""
    if not isinstance(expected, list) or not expected or any(
        not isinstance(row, dict) or not isinstance(row.get("path"), str)
        or not row["path"] or not isinstance(row.get("sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
        for row in expected
    ):
        raise ValueError("Invalid native inventory")
    if len({row["path"] for row in expected}) != len(expected):
        raise ValueError("Duplicate native inventory entries")
    result = inspect_wheel(wheel, expected)
    if result["status"] != "pass" or len(result["native_members"]) != len(expected):
        raise ValueError(f"Incomplete or mismatched native inventory: {result}")
    return result


def blob(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def write_new(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def source_inventory(path: Path, expected: str) -> list[dict[str, Any]]:
    if sha(path.read_bytes()) != expected:
        raise ValueError(f"source archive mismatch: {path.name}")
    result = []
    with tarfile.open(path) as archive:
        for item in archive:
            if not item.isfile():
                continue
            stream = archive.extractfile(item)
            assert stream is not None
            data = stream.read()
            result.append({"path": item.name, "sha256": sha(data), "size": len(data),
                           "git_blob_sha1": blob(data)})
    if not result or len(result) != len({item["path"] for item in result}):
        raise ValueError("empty or duplicate source inventory")
    return result


def license_path(path: str) -> bool:
    return Path(path).name.lower().startswith(("license", "copying", "copyright", "patent", "ftl."))


def freetype_license_expression(source_grant: bytes) -> str:
    """Require the retained FreeType grant to state both license alternatives."""
    normalized = " ".join(source_grant.decode("utf-8").split())
    required = ("The FreeType License", "docs/FTL.TXT", "GNU General Public License version 2",
                "(any later version can be used also)")
    if not all(phrase in normalized for phrase in required):
        raise ValueError("FreeType licence alternatives are not established by the source grant")
    return "FTL OR GPL-2.0-or-later"


def defined_symbols(data: bytes) -> set[str]:
    """Read defined ELF64/Mach-O64 symbols; no candidate code is executed.

    Stripped symbol tables can yield no symbols: absence is not exclusion evidence.
    Undefined imports never count as incorporated definitions.
    """
    def section(offset: int, size: int) -> bytes:
        if offset < 0 or size < 0 or offset + size > len(data):
            raise ValueError("truncated native symbol data")
        return data[offset:offset + size]

    def unpack(fmt: str, offset: int) -> tuple[Any, ...]:
        return struct.unpack(fmt, section(offset, struct.calcsize(fmt)))

    def name(strings: bytes, index: int) -> str:
        if index >= len(strings):
            raise ValueError("symbol string offset outside table")
        end = strings.find(b"\0", index)
        if end < 0:
            raise ValueError("unterminated symbol name")
        return strings[index:end].decode("utf-8", errors="replace")

    result: set[str] = set()
    if data.startswith(b"\x7fELF\x02\x01"):
        table = unpack("<Q", 40)[0]
        entry_size, count = unpack("<HH", 58)
        if count and entry_size < 64:
            raise ValueError("short ELF section entry")
        section(table, entry_size * count)
        headers = [unpack("<IIQQQQIIQQ", table + index * entry_size) for index in range(count)]
        for header in headers:
            if header[1] not in (2, 11):
                continue
            if header[6] >= len(headers):
                raise ValueError("ELF symbol table has invalid string-table link")
            string_header = headers[header[6]]
            strings = section(string_header[4], string_header[5])
            offset, size, stride = header[4], header[5], header[9]
            if stride < 24 or size % stride:
                raise ValueError("invalid ELF symbol stride")
            section(offset, size)
            for current in range(offset, offset + size, stride):
                string_index, _, _, defined_section, _, _ = unpack("<IBBHQQ", current)
                if string_index and defined_section:
                    result.add(name(strings, string_index))
    elif data.startswith(b"\xcf\xfa\xed\xfe"):
        command_count, command_bytes = unpack("<II", 16)
        section(32, command_bytes)
        offset = 32
        for _ in range(command_count):
            command, size = unpack("<II", offset)
            if size < 8 or offset + size > 32 + command_bytes:
                raise ValueError("invalid Mach-O command size")
            if command == 2:
                if size < 24:
                    raise ValueError("short Mach-O symbol command")
                _, _, symbols, count, string_offset, string_size = unpack("<IIIIII", offset)
                strings = section(string_offset, string_size)
                section(symbols, count * 16)
                for index in range(count):
                    string_index, kind, _, _, _ = unpack("<IBBHQ", symbols + index * 16)
                    if string_index and not kind & 0xE0 and kind & 0x0E == 0x0E:
                        result.add(name(strings, string_index))
            offset += size
        if offset != 32 + command_bytes:
            raise ValueError("Mach-O command table length mismatch")
    else:
        raise ValueError("unsupported native format: expected little-endian ELF64 or Mach-O64")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--derived-dir", type=Path, required=True)
    args = parser.parse_args()
    root, raw = args.evidence_root, args.raw
    if args.output.exists() or args.derived_dir.exists():
        parser.error("refusing existing outputs")
    args.derived_dir.mkdir(parents=True)
    inputs: list[dict[str, Any]] = []

    def record(path: Path, label: str) -> bytes:
        data = path.read_bytes()
        inputs.append({"path": label, "sha256": sha(data)})
        return data

    fetched: dict[str, Any] = {}
    for receipt_path in sorted(raw.glob("*/receipt.json")):
        receipt = json.loads(record(receipt_path, str(receipt_path.relative_to(raw))))
        if receipt["action"] != "fetch":
            continue
        path = receipt_path.parent / receipt["path"]
        data = record(path, str(path.relative_to(raw)))
        if sha(data) != receipt["sha256"]:
            raise ValueError(f"fetched evidence changed: {path.name}")
        if receipt.get("expected_git_blob_sha1") and blob(data) != receipt["expected_git_blob_sha1"]:
            raise ValueError("fetched Git blob changed")
        fetched[receipt_path.parent.name] = {
            "url": receipt["url"], "sha256": sha(data), "size": len(data),
            "path": str(path.relative_to(raw)), "git_blob_sha1": blob(data),
            "verified_against_git_tree": bool(receipt.get("expected_git_blob_sha1")),
        }

    old = root / "provenance/license_alternatives/20261015-upstream-review"
    metadata = json.loads(record(old / "pypi/pillow-12.3.0.json", "retained/pypi/pillow-12.3.0.json"))
    profiles = {}
    needles = ("aom_codec", "dav1d", "SharpYuv", "I420ToARGB", "load_fribidi", "raqm_create",
               "fribidi_get_par_embedding_levels", "BZ2_bzDecompress", "3.14.1", "1.5.3", "liq_quantize")
    candidates = {
        "linux-arm64": (root / "tmp/publication-upstream-review-20261015/wheels", root / "tmp/license-linux-20261014/candidate-audit.json", "manylinux_2_27_aarch64.manylinux_2_28_aarch64"),
        "macos-arm64": (root / "tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels", root / "provenance/license_alternatives/20261014-migration/candidate-environment-audit.json", "macosx_11_0_arm64"),
    }
    sboms = {}
    for profile, (wheel_dir, audit_path, platform) in candidates.items():
        filename = f"pillow-12.3.0-cp313-cp313-{platform}.whl"
        match = next(item for item in metadata["urls"] if item["filename"] == filename)
        wheel = wheel_dir / filename
        wheel_sha = sha(record(wheel, f"retained/{filename}"))
        if wheel_sha != match["digests"]["sha256"]:
            raise ValueError("wheel differs from retained PyPI digest")
        audit = json.loads(record(audit_path, f"retained/{profile}-candidate-audit.json"))
        expected_rows = [item for item in audit["native"] if item["distribution"] == "pillow"]
        require_native_inventory(wheel, expected_rows)
        expected = {item["path"]: item for item in expected_rows}
        native = []
        with zipfile.ZipFile(wheel) as archive:
            entries = archive.namelist()
            for path in entries:
                if path not in expected:
                    continue
                data = archive.read(path)
                if sha(data) != expected[path]["sha256"]:
                    raise ValueError("retained native hash differs from exact wheel")
                strings = re.findall(rb"[ -~]{6,}", data)
                symbols = defined_symbols(data)
                native.append({"path": path, "sha256": sha(data),
                               "links": expected[path].get("needed", expected[path].get("linkage", [])),
                               "positive_string_markers": {needle: sum(needle.encode() in value for value in strings)
                                                           for needle in needles if any(needle.encode() in value for value in strings)},
                               "defined_symbol_count": len(symbols),
                               "positive_defined_symbol_markers": {needle: sorted(symbol for symbol in symbols if needle in symbol)
                                                                   for needle in needles if any(needle in symbol for symbol in symbols)}})
            missing = set(expected) - {item["path"] for item in native}
            if missing:
                raise ValueError(f"missing native: {missing}")
            sbom_name = "pillow-12.3.0.dist-info/sboms/pillow-12.3.0.cdx.json"
            sbom_data = archive.read(sbom_name)
            sboms[profile] = json.loads(sbom_data)
            notice_name = "pillow-12.3.0.dist-info/licenses/LICENSE"
            notice = archive.read(notice_name)
            profiles[profile] = {"wheel": filename, "url": match["url"], "sha256": wheel_sha,
                                 "native_members_verified": native, "native_count": len(native),
                                 "publisher_sbom": {"path": sbom_name, "sha256": sha(sbom_data)},
                                 "notice": {"path": notice_name, "sha256": sha(notice), "bytes": len(notice)},
                                 "binding_status": "verified: native hashes equal scientifically tested retained candidate records",
                                 "marker_limit": "Positive strings corroborate linked components; missing strings are not absence proof."}

    sources = {}
    for name, evidence in sorted(fetched.items()):
        if not name.startswith("archive-"):
            continue
        inventory = source_inventory(raw / evidence["path"], evidence["sha256"])
        destination = args.derived_dir / f"{name}-files.json"
        write_new(destination, inventory)
        sources[name[8:]] = {**evidence, "files": len(inventory),
                            "inventory_sha256": sha(destination.read_bytes()),
                            "license_files": [item for item in inventory if license_path(item["path"])],
                            "incorporation_status": "correlated: source recipe and artifact/version evidence; original compiler input digest not retained"}

    freetype_notice, = [item for item in sources["freetype"]["license_files"]
                        if item["path"] == "freetype-2.14.3/LICENSE.TXT"]
    with tarfile.open(raw / sources["freetype"]["path"]) as freetype_archive:
        stream = freetype_archive.extractfile(freetype_notice["path"])
        assert stream is not None
        freetype_grant = stream.read()
    if sha(freetype_grant) != freetype_notice["sha256"]:
        raise ValueError("FreeType source-grant hash differs from verified source inventory")
    freetype_expression = freetype_license_expression(freetype_grant)
    component_notices = {}
    for key, source, path in (("harfbuzz", "harfbuzz", "harfbuzz-14.2.1/COPYING"),
                              ("harfbuzz-ms-use", "harfbuzz", "harfbuzz-14.2.1/src/ms-use/COPYING"),
                              ("libxcb", "libxcb", "libxcb-1.17.0/COPYING"),
                              ("xcb-proto", "xcb-proto", "xcb-proto-1.17.0/COPYING")):
        notice, = [item for item in sources[source]["license_files"] if item["path"] == path]
        component_notices[key] = {"path": path, "sha256": notice["sha256"]}

    source_meta = json.loads(record(old / "sources/pillow.json", "retained/sources/pillow.json"))
    source_tar = root / source_meta["archive_path"]
    inventory = source_inventory(source_tar, source_meta["archive_sha256"])
    source_dir = root / source_meta["source_dir"]
    tree = read_json(raw / "pillow-tree/tree.json")
    tree_blobs = {item["path"]: item["sha"] for item in tree["tree"] if item["type"] == "blob"}
    source_matches = []
    for item in inventory:
        relative = item["path"].split("/", 1)[1]
        if relative.startswith("src/") and Path(relative).suffix in (".c", ".h", ".cpp"):
            if tree_blobs.get(relative) != item["git_blob_sha1"]:
                raise ValueError(f"Pillow source differs from release commit: {relative}")
            source_matches.append({**item, "release_git_path": relative})
    write_new(args.derived_dir / "pillow-c-source-release-matches.json", source_matches)
    sources["pillow"] = {"url": source_meta["archive_url"], "sha256": source_meta["archive_sha256"],
                         "revision": PILLOW_REV, "c_family_files_equal_release_tree": len(source_matches),
                         "inventory_sha256": sha((args.derived_dir / "pillow-c-source-release-matches.json").read_bytes()),
                         "license_files": [item for item in inventory if license_path(item["path"])]}

    vendor_names = {"fribidi-shim": "src/thirdparty/fribidi-shim/fribidi.c",
                    "pythoncapi_compat": "src/thirdparty/pythoncapi_compat.h", "raqm": "src/thirdparty/raqm/raqm.c"}
    vendors = []
    for component, relative in vendor_names.items():
        data = record(source_dir / relative, f"pillow-sdist/{relative}")
        vendor_entries = [next(item for item in sboms[profile]["components"] if item["name"] == component) for profile in profiles]
        if any(entry["hashes"][0]["content"] != sha(data) for entry in vendor_entries):
            raise ValueError("publisher SBOM source hash differs")
        vendors.append({"name": component, "source_path": relative, "sha256": sha(data),
                        "source_url": f"https://github.com/python-pillow/Pillow/blob/{PILLOW_REV}/{relative}",
                        "status": "verified: source bytes equal hashes embedded in both exact wheels",
                        "original_sbom_license": vendor_entries[0]["licenses"]})

    shim_comparisons = []
    for suffix in ("c", "h"):
        original = (source_dir / f"src/thirdparty/fribidi-shim/fribidi.{suffix}").read_bytes()
        parent = (raw / f"shim-parent-{suffix}/fribidi.{suffix}").read_bytes()
        clarified = (raw / f"shim-clarified-{suffix}/fribidi.{suffix}").read_bytes()
        remainder = clarified.split(b"*/\n", 1)[1]
        if remainder != parent:
            raise ValueError("clarification changed more than a leading comment relative to its parent")
        shim_comparisons.append({"file": f"fribidi.{suffix}", "original_sha256": sha(original),
                                 "clarification_parent_sha256": sha(parent),
                                 "clarified_sha256": sha(clarified), "clarification_change": "leading license comment only relative to PR base",
                                 "original_body_equal_to_october_parent": original == parent,
                                 "intervening_change": "October source additionally loads/declares fribidi_get_par_direction; no equivalence to the July implementation is claimed"})

    recipes = {}
    for relative in (".github/workflows/wheels.yml", ".github/workflows/wheels-dependencies.sh", ".github/dependencies.json", ".github/generate-sbom.py", ".github/embed-sbom.py"):
        data = record(old / "upstream-build-recipes/pillow" / relative, f"pillow-release/{relative}")
        if blob(data) != tree_blobs[relative]:
            raise ValueError("release recipe Git blob mismatch")
        recipes[relative] = {"revision": PILLOW_REV, "sha256": sha(data), "git_blob_sha1": blob(data),
                             "url": f"https://github.com/python-pillow/Pillow/blob/{PILLOW_REV}/{relative}"}

    for relative in ("pyproject.toml", "setup.py"):
        data = record(source_dir / relative, f"pillow-sdist/{relative}")
        if blob(data) != tree_blobs[relative]:
            raise ValueError("sdist build selection differs from release tree")
        recipes[relative] = {"revision": PILLOW_REV, "sha256": sha(data), "git_blob_sha1": blob(data),
                             "url": f"https://github.com/python-pillow/Pillow/blob/{PILLOW_REV}/{relative}"}

    ledger = {"schema": "mga-incorporation-package-v1", "issue": 1457, "date": "2026-10-19",
              "package": "Pillow", "version": "12.3.0", "scope": "retained scientifically tested cp313 ARM64 Linux and macOS candidate wheels",
              "status": "partial source incorporation recovered; exact historical full build inputs remain unresolved",
              "profiles": profiles, "source_archives": sources, "fetched_evidence": fetched,
              "release_recipes": recipes, "vendored_source_hash_matches": vendors,
              "shim_license_resolution": {
                  "status": "verified upstream clarification explicitly addressing the 12.3.0 SBOM; no binary changes",
                  "license_expression": "MIT-CMU", "obsolete_sbom_label": "LGPL-2.1-or-later",
                  "url": "https://github.com/python-pillow/Pillow/pull/10194", "revision": SHIM_REV,
                  "scope": "Upstream explicitly names Pillow12.3.0's erroneous shim label; external FriBiDi is separate.",
                  "comparisons": shim_comparisons},
              "component_license_and_incorporation_map": [
                  {"component": "Pillow core/Tk adapter", "expression": "MIT-CMU AND TCL", "binding": "8 native extension hashes per profile; source C-family files equal release tree; Tk source-specific notices preserved", "source": "pillow", "obligation": "retain Pillow copyright/permission and Tcl/Tk component notices; no author endorsement"},
                  {"component": "Raqm", "expression": "MIT", "binding": "raqm.c source hash embedded in both exact wheel SBOMs; setup.py:947-962 compiles vendored Raqm into _imagingft", "source": "pillow/src/thirdparty/raqm", "obligation": "retain MIT copyright and permission notice"},
                  {"component": "FriBiDi shim", "expression": "MIT-CMU", "binding": "fribidi.c source hash embedded in both exact wheel SBOMs; upstream PR10194 corrects their LGPL label", "source": "pillow/src/thirdparty/fribidi-shim", "obligation": "retain Pillow notice and upstream clarification; independently supplied external FriBiDi has different terms"},
                  {"component": "pythoncapi_compat", "expression": "0BSD", "binding": "header SHA256 equals both exact wheel SBOMs; compiled inline subset remains compiler/configuration dependent", "source": "pillow/src/thirdparty/pythoncapi_compat.h", "obligation": "0BSD has no notice-retention condition; preserve source notice as audit evidence"},
                  {"component": "FreeType", "expression": freetype_expression, "selected_route": "FTL", "source": "freetype", "license_alternative_source_grant": {"path": freetype_notice["path"], "sha256": freetype_notice["sha256"], "locator": "lines 23-25"}, "binding": "profile-specific bundled FreeType native hashes and release recipe 2.14.3", "obligation": "use FTL option and its required binary documentation acknowledgement; preserve FTL text and source-specific notices"},
                  {"component": "Brotli decoder/common", "expression": "MIT", "source": "brotli", "binding": "bundled decoder/common libraries on both profiles, linked by FreeType", "obligation": "retain copyright and permission notice"},
                  {"component": "bzip2", "expression": "bzip2-1.0.6", "source": "bzip2", "binding": "Linux FreeType defines BZ2_bzDecompress/Init/End with no external bzip2 dependency, supporting static incorporation; recipe selects 1.0.8. macOS FreeType links OS libbz2 instead", "obligation": "retain source and binary notice/disclaimer; no endorsement"},
                  {"component": "HarfBuzz", "expression": "MIT-Modern-Variant", "expression_scope": "top-level COPYING; individual source-specific exceptions remain distinct", "source": "harfbuzz", "license_source_grant": component_notices["harfbuzz"], "source_specific_licenses": [{**component_notices["harfbuzz-ms-use"], "expression": "MIT", "scope": "src/ms-use"}], "binding": "bundled library hashes on both profiles; 14.2.1 recipe with freetype enabled/glib disabled", "obligation": "retain copyright and both Old MIT permission/disclaimer paragraphs, including the no-maintenance/support obligation; preserve source-specific third-party notices"},
                  {"component": "libjpeg-turbo libjpeg API", "expression": "IJG AND Zlib", "source": "jpeg", "binding": "bundled libjpeg hashes; source LICENSE distinguishes libjpeg/IJG+SIMD from TurboJPEG wrapper/BSD", "obligation": "retain IJG notice/acknowledgement and altered-source identification; preserve bundled combined notice"},
                  {"component": "libtiff", "expression": "libtiff", "source": "tiff", "binding": "both bundled libraries; release patch fixes CVE-2026-4775; macOS recipe disables webp/libdeflate/zstd, Linux links bundled zstd", "obligation": "retain copyright, permission and warranty notices including per-file exceptions"},
                  {"component": "Little CMS2", "expression": "MIT", "source": "lcms2", "binding": "bundled library hashes and 2.19.1 release recipe; runtime 2.19 label alone cannot identify patch version", "obligation": "retain MIT notice; commercial/GPL optional plugins are not established as incorporated by this evidence"},
                  {"component": "libpng", "expression": "libpng-2.0", "source": "libpng", "binding": "bundled library hashes and 1.6.58 source recipe", "obligation": "retain copyright notice, mark altered sources, do not misrepresent origin"},
                  {"component": "zlib-ng in zlib compatibility mode", "expression": "Zlib", "source": "zlibng", "profiles": ["macos-arm64"], "linux_boundary": "external libz.so.1", "binding": "macOS exact PIL/.dylibs/libz.1.3.1.zlib-ng.dylib hash and release source recipe 2.3.3; source LICENSE.md is hash-inventoried. Linux links the platform libz.so.1 instead of bundling this macOS library", "obligation": "do not misrepresent origin; plainly identify altered sources; preserve the Zlib notice in source distributions. The existing wheel combined notice already includes ZLIB terms"},
                  {"component": "XZ liblzma", "expression": "0BSD", "source": "xz", "binding": "bundled liblzma only, both profiles; XZ COPYING explicitly assigns liblzma 0BSD and separates GPL tools/build files", "obligation": "0BSD has no notice-retention condition; preserve original notices; no inference that GPL executables are shipped"},
                  {"component": "Zstandard", "expression": "BSD-3-Clause OR GPL-2.0-only", "selected_route": "BSD-3-Clause", "source": "zstd", "binding": "Linux bundled library; macOS tiff explicitly disables zstd and exact wheel has no zstd member", "obligation": "retain BSD copyright, terms and disclaimer; no endorsement"},
                  {"component": "OpenJPEG", "expression": "BSD-2-Clause", "source": "openjpeg", "binding": "bundled libopenjp2 hashes; does not establish inclusion of separate JPIP/tools source trees", "obligation": "retain copyright, terms and disclaimer"},
                  {"component": "libwebp and dynamic libsharpyuv", "expression": "BSD-3-Clause AND LicenseRef-WebM-Patent-Grant", "source": "webp", "binding": "bundled webp, mux, demux and sharpyuv libraries; distinct from libavif's static sharpyuv target", "obligation": "retain copyright/disclaimer and patent grant; avoid endorsement"},
                  {"component": "libavif and static codecs", "expression": "BSD-2-Clause plus component-specific terms", "source": "avif", "binding": "libavif native hashes on both profiles; nested-source recipe separately listed", "obligation": "retain libavif and each nested codec's notices/patent terms; nested third-party source closure remains open"},
                  {"component": "libxcb and generated protocol code", "expression": "X11", "source": "libxcb + xcb-proto", "license_source_grants": [component_notices["libxcb"], component_notices["xcb-proto"]], "binding": "both bundled xcb libraries; protocol XML/generator source 1.17.0 fetched and hashed; top-level COPYING in each source contains the X11 advertising-name restriction", "obligation": "retain source-specific copyright/permission notices; do not use authors' or institutions' names in advertising or promotion without prior written authorization. Exact generated files require original build evidence"},
                  {"component": "libXau", "expression": "MIT/X11-style source-specific notices", "source": "xau for macOS; Linux RPM source still unresolved", "binding": "macOS recipe 1.0.12; Linux wheel auditwheel SBOM names AlmaLinux libXau 1.0.9-3.el8, not 1.0.12", "obligation": "retain each source copyright/permission notice; recover Linux source RPM and patch set"}],
              "historical_dependency_cache": {
                  "status": "correlated; latest reachable commit dated before build, not a recorded consumed archive digest",
                  "revision": DEPENDS_REV, "multibuild_revision": MULTIBUILD_REV,
                  "actual_url": "https://github.com/python-pillow/pillow-depends/archive/main.zip",
                  "lookup": "fetch_unpack first checks exact archive basename in pillow-depends, then pinned multibuild archives, then downloads URL; no checksum in this path",
                  "known_fallbacks": ["libavif-1.4.2.tar.gz", "harfbuzz-14.2.1.tar.xz", "lcms2-2.19.1.tar.gz", "zstd-1.5.7.tar.gz", "v2.5.4.tar.gz", "2.3.3.tar.gz"],
                  "locator": "common_utils.sh:249-299; library_builders.sh:55-94; wheels-dependencies.sh ARCHIVE_SDIR/build blocks"},
              "libavif_static_recipe": {
                  "revision": AVIF_REV, "source_version": "1.4.2", "status": "verified recipe; binary strings and missing dynamic codec dependencies corroborate incorporation; exact linked source-object closure unresolved",
                  "components": [
                      {"name": "AOM", "revision_or_tag": "v3.14.1", "license_expression": "BSD-2-Clause AND LicenseRef-AOM-Patent-License", "settings": ["static target", "AV1 decoder disabled", "AV1 encoder enabled", "high-bit-depth encoding disabled", "tests/tools/examples/webm-io disabled"]},
                      {"name": "dav1d", "revision_or_tag": "1.5.3", "license_expression": "BSD-2-Clause", "settings": ["default-library=static", "ASM enabled", "tools/examples/tests disabled"]},
                      {"name": "libyuv", "revision_or_tag": "644251f252a84bf8ce91ff0aca86a9b16b069ab8", "license_expression": "BSD-3-Clause AND LicenseRef-libyuv-Patent-Grant", "settings": ["static yuv target", "JPEG dependency disabled"]},
                      {"name": "libsharpyuv", "revision_or_tag": "v1.6.0", "license_expression": "BSD-3-Clause AND LicenseRef-WebM-Patent-Grant", "settings": ["static sharpyuv target from libwebp", "webp tools/extras disabled"]}],
                  "upstream_sbom_limit": "Pillow's generic SBOM omits these nested codec entries and includes optional unsupported libraries; it is not an exact linker inventory."},
              "source_selection": {
                  "status": "verified release recipe; execution/configuration binding remains correlated",
                  "wheel_config": ["raqm=enable", "raqm=vendor", "fribidi=vendor", "imagequant=disable"],
                  "platform_notes": ["macOS also disables platform guessing and excludes Homebrew from PATH", "Linux native links leave libz.so.1 external; macOS bundles zlib-ng 2.3.3", "macOS tiff configuration disables webp/libdeflate/zstd; Linux bundles zstd"],
                  "binary_definition_evidence": ["Both libavif binaries define dav1d and SharpYuv functions", "Both _imagingft binaries define Raqm and shim loader functions", "Linux FreeType defines BZ2 decompressor functions"],
                  "absence_limit": "No negative symbol/string search is used to prove an optional component absent; release flags are source selection evidence, not original compiler logs.",
                  "locators": ["pyproject.toml tool.cibuildwheel.config-settings", "setup.py vendored Raqm/FriBiDi source lists", ".github/workflows/wheels-dependencies.sh platform dependency and libavif build blocks"]},
              "evidence_limitations": [
                  "No compiler/linker map, exact CI cache digest, generated-config archive, or complete original build log was recovered.",
                  "Source archives downloaded in this audit establish current hash-addressed source candidates; version, recipe, and string agreement alone do not prove the historical binary consumed those exact bytes.",
                  "Publisher SBOM hashes verify the three named vendored source files; they do not bind every header/object or codec source to the wheel.",
                  "The original upstream CI run metadata is retained but its build logs were already unavailable (HTTP410) in the earlier audit; not retried as an approval workaround.",
                  "No legal clearance or blanket compatibility conclusion is asserted; preserve the original wheel notices and component-specific terms."],
              "inputs": inputs, "generator_sha256": sha(Path(__file__).read_bytes()),
              "native_inventory_verifier_sha256": sha(Path(__file__).with_name("audit_upstream_binary_evidence_20261019.py").read_bytes())}
    write_new(args.output, ledger)
    print(json.dumps({"output": str(args.output), "sha256": sha(args.output.read_bytes()),
                      "profiles": {key: value["native_count"] for key, value in profiles.items()},
                      "source_archives": len(sources), "vendor_hash_matches": len(vendors),
                      "pillow_c_family_files": len(source_matches), "shim_clarification_comment_only_vs_parent": True}))


if __name__ == "__main__":
    main()
