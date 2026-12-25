#!/usr/bin/env python3
# Purpose: inventory exact retained notice bytes for a proposed collection, not clearance.
# Inputs: pinned local source archives/wheels; outputs: hash-only JSON inventory.
# Issue: #1462; date: 2026-10-19. No extraction, network, install or candidate execution.
"""Bind notice candidates and literal source excerpts to retained archive bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

ARCHIVE_ROOT = "tmp/publication-upstream-review-20261015/archives"
LINUX_ROOT = "tmp/publication-upstream-review-20261015/wheels"
MAC_ROOT = (
    "tmp/handoffs/codex-upstream-binary-source-20261019/"
    "audit-tmp/mac-native-audit-final/wheels"
)
ARTIFACTS = {
    "matplotlib-source": (
        f"{ARCHIVE_ROOT}/matplotlib-3.10.8.tar.gz",
        "2299372c19d56bcd35cf05a2738308758d32b9eaed2371898d8f5bd33f084aa3",
    ),
    "freetype-source": (
        f"{ARCHIVE_ROOT}/freetype-2.6.1.tar.gz",
        "0a3c7dfbda6da1e8fce29232e8e96d987ababbbf71ebc8c75659e4132c367014",
    ),
    "qhull-source": (
        f"{ARCHIVE_ROOT}/qhull-8.0.2.tgz",
        "8774e9a12c70b0180b95d6b0b563c5aa4bea8d5960c15e18ae3b6d2521d64f8b",
    ),
    "duckdb-source": (
        f"{ARCHIVE_ROOT}/duckdb-1.4.3.tar.gz",
        "fea43e03604c713e25a25211ada87d30cd2a044d8f27afab5deba26ac49e5268",
    ),
    "matplotlib-linux": (
        f"{LINUX_ROOT}/matplotlib-3.10.8-cp313-cp313-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl",
        "646d95230efb9ca614a7a594d4fcacde0ac61d25e37dd51710b36477594963ce",
    ),
    "matplotlib-macos": (
        f"{MAC_ROOT}/matplotlib-3.10.8-cp313-cp313-macosx_11_0_arm64.whl",
        "56271f3dac49a88d7fca5060f004d9d22b865f743a12a23b1e937a0be4818ee1",
    ),
    "duckdb-linux": (
        f"{LINUX_ROOT}/duckdb-1.4.3-cp313-cp313-manylinux_2_26_aarch64.manylinux_2_28_aarch64.whl",
        "006aca6a6d6736c441b02ff5c7600b099bb8b7f4de094b8b062137efddce42df",
    ),
    "duckdb-macos": (
        f"{MAC_ROOT}/duckdb-1.4.3-cp313-cp313-macosx_11_0_arm64.whl",
        "1e5457dda91b67258aae30fb1a0df84183a9f6cd27abac1d5536c0d876c6dfa1",
    ),
}
EXTRA_MEMBERS = {
    "matplotlib-source": {
        "src/_tkmini.h",
        "extern/agg24-svn/include/agg_basics.h",
        "subprojects/freetype-2.6.1.wrap",
        "subprojects/qhull.wrap",
        "subprojects/packagefiles/freetype-2.6.1-meson/meson.build",
        "subprojects/packagefiles/freetype-2.6.1-meson/builds/unix/ftconfig.h.in",
        "subprojects/packagefiles/freetype-2.6.1-meson/include/freetype/config/ftoption.h.in",
        "subprojects/packagefiles/freetype-2.6.1-meson/src/gzip/zconf.h",
        "subprojects/packagefiles/qhull-8.0.2/meson.build",
    },
    "freetype-source": {
        "src/bdf/README",
        "src/pcf/README",
        "src/gzip/zlib.h",
        "src/base/md5.c",
        "src/base/md5.h",
    },
    "duckdb-source": {
        "external/duckdb/third_party/libpg_query/src_backend_parser_gram.cpp",
    },
}
EXCERPTS = {
    ("matplotlib-source", "src/_tkmini.h"): [(1, 58, "complete Tcl/Tk notice comment")],
    ("duckdb-source", "external/duckdb/third_party/libpg_query/src_backend_parser_gram.cpp"): [
        (1, 34, "Bison identification, copyright, grant and special exception")
    ],
}
NOTICE_NAME = re.compile(r"^(?:licen[cs]e|copying|copyright|notices?|ftl|gplv\d)(?:$|[._-])", re.I)
MAX_MEMBER_BYTES = 16 * 1024 * 1024
POSTGRESQL_RECORD = "provenance/license_audit/20261019/notice-review/PostgreSQL-10.5-COPYRIGHT.txt"
POSTGRESQL_SHA256 = "24cfc70cf16b3a23242c49ffce39510683bdd48cbedb8a46fe03976ee5f5c21e"


def digest(data: bytes) -> str:
    """Return the SHA256 of unmodified bytes."""
    return hashlib.sha256(data).hexdigest()


def hash_file(path: Path) -> str:
    """Hash a file without importing or executing its contents."""
    checksum = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def member_record(key: str, member: str, data: bytes, source: bool) -> dict[str, Any]:
    """Describe exact member bytes and preselected literal line excerpts."""
    relative = member.split("/", 1)[1] if source else member
    record: dict[str, Any] = {
        "member": member,
        "relative_member": relative,
        "bytes": len(data),
        "sha256": digest(data),
        "role": "named notice candidate"
        if NOTICE_NAME.match(PurePosixPath(member).name)
        else "source-specific notice or modification reference",
    }
    excerpts = []
    for first, last, label in EXCERPTS.get((key, relative), []):
        lines = data.splitlines(keepends=True)
        if not 1 <= first <= last <= len(lines):
            raise ValueError(f"Invalid excerpt range for {member}")
        content = b"".join(lines[first - 1 : last])
        excerpts.append(
            {
                "lines_inclusive": [first, last],
                "byte_offset_start": sum(map(len, lines[: first - 1])),
                "byte_offset_end_exclusive": sum(map(len, lines[:last])),
                "bytes": len(content),
                "sha256": digest(content),
                "purpose": label,
                "transformation": "literal bytes including comment delimiters and original newlines",
            }
        )
    if excerpts:
        record["excerpts"] = excerpts
    return record


def inspect(root: Path, key: str) -> dict[str, Any]:
    """Verify one pinned archive and enumerate named notices plus explicit references."""
    relative, expected = ARTIFACTS[key]
    path = root / relative
    actual = hash_file(path)
    if actual != expected:
        raise ValueError(f"Archive hash mismatch: {relative}")
    records = []
    regular_count = 0
    seen: set[str] = set()
    extras = EXTRA_MEMBERS.get(key, set())
    found_extras: set[str] = set()

    def wanted(name: str, source: bool) -> bool:
        pure = PurePosixPath(name)
        if pure.is_absolute() or ".." in pure.parts or name in seen:
            raise ValueError(f"Unsafe or duplicate member: {name}")
        seen.add(name)
        stripped = name.split("/", 1)[1] if source else name
        if stripped in extras:
            found_extras.add(stripped)
        return bool(NOTICE_NAME.match(pure.name)) or stripped in extras

    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if member.is_dir():
                    continue
                regular_count += 1
                if wanted(member.filename, False):
                    if member.file_size > MAX_MEMBER_BYTES:
                        raise ValueError(f"Oversized notice: {member.filename}")
                    records.append(member_record(key, member.filename, archive.read(member), False))
    else:
        with tarfile.open(path, "r:gz") as tar_archive:
            for tar_member in tar_archive:
                if not tar_member.isfile():
                    continue
                regular_count += 1
                if wanted(tar_member.name, True):
                    if tar_member.size > MAX_MEMBER_BYTES:
                        raise ValueError(f"Oversized notice: {tar_member.name}")
                    handle = tar_archive.extractfile(tar_member)
                    if handle is None:
                        raise ValueError(f"Unreadable notice: {tar_member.name}")
                    with handle:
                        records.append(member_record(key, tar_member.name, handle.read(), True))
    if found_extras != extras:
        raise ValueError(f"Missing selected source references: {sorted(extras - found_extras)}")
    return {
        "artifact": key,
        "path": relative,
        "bytes": path.stat().st_size,
        "sha256": actual,
        "regular_member_count": regular_count,
        "members": sorted(records, key=lambda item: item["member"]),
    }


def inspect_postgresql_record(record_root: Path) -> dict[str, Any]:
    """Bind the already recovered PostgreSQL notice without substituting current terms."""
    path = record_root / POSTGRESQL_RECORD
    if path.is_symlink():
        raise ValueError("PostgreSQL notice is a symlink")
    raw = path.read_bytes()
    if digest(raw) != POSTGRESQL_SHA256:
        raise ValueError("PostgreSQL notice hash mismatch")
    return {
        "artifact": "postgresql-copyright",
        "kind": "file",
        "path": POSTGRESQL_RECORD,
        "bytes": len(raw),
        "sha256": digest(raw),
        "regular_member_count": 1,
        "members": [
            {
                "member": None,
                "relative_member": path.name,
                "bytes": len(raw),
                "sha256": digest(raw),
                "role": "source-bound recovered notice; see adjacent recovery records",
            }
        ],
    }


def recipe_skeleton(report: dict[str, Any]) -> dict[str, Any]:
    """Offer mechanical candidates only; the recipe author must assign applicability."""
    sources = []
    artifacts = []
    materials = []
    for artifact in report["artifacts"]:
        key = artifact["artifact"]
        filename = PurePosixPath(artifact["path"]).name
        is_wheel = filename.endswith(".whl")
        sources.append(
            {
                "id": key,
                "kind": artifact.get("kind", "zip" if is_wheel else "tar"),
                "filename": filename,
                "sha256": artifact["sha256"],
            }
        )
        if is_wheel:
            artifacts.append(
                {
                    "id": key,
                    "package": key.split("-", 1)[0],
                    "version": "3.10.8" if key.startswith("matplotlib") else "1.4.3",
                    "platform": "linux-aarch64-cp313"
                    if key.endswith("linux")
                    else "macos-arm64-cp313",
                    "filename": filename,
                    "sha256": artifact["sha256"],
                }
            )
        for member in artifact["members"]:
            identity = (
                "postgresql-10.5-copyright"
                if key == "postgresql-copyright"
                else key + "--" + member["relative_member"].replace("/", "--")
            )
            base = {
                "id": identity,
                "output": "notices/" + identity + ".txt",
                "source_id": key,
                "member": member["member"],
                "member_sha256": member["sha256"],
                "selection": {"kind": "whole"},
                "sha256": member["sha256"],
                "bytes": member["bytes"],
            }
            materials.append(base)
            for excerpt in member.get("excerpts", []):
                first, last = excerpt["lines_inclusive"]
                suffix = f"--lines-{first}-{last}"
                materials.append(
                    {
                        **base,
                        "id": identity + suffix,
                        "output": "notices/" + identity + suffix + ".txt",
                        "selection": {"kind": "lines", "start": first, "end": last},
                        "sha256": excerpt["sha256"],
                        "bytes": excerpt["bytes"],
                    }
                )
    return {"artifacts": artifacts, "sources": sources, "materials": materials}


def select_recipe(skeleton: dict[str, Any], selection: dict[str, Any]) -> dict[str, Any]:
    """Join authored applicability to verified bytes, refusing unknown or duplicate IDs."""
    reserved = {"artifacts", "sources", "materials"}
    supplied = reserved.intersection(selection)
    if supplied and supplied != reserved:
        raise ValueError("Selection cannot replace verified fields")
    authored = {key: value for key, value in selection.items() if key not in reserved}

    def index(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        indexed: dict[str, dict[str, Any]] = {}
        for item in items:
            identity = item.get("id")
            if not isinstance(identity, str) or not identity or identity in indexed:
                raise ValueError("Missing or duplicate inventory/component ID")
            indexed[identity] = item
        return indexed

    artifacts = index(skeleton["artifacts"])
    sources = index(skeleton["sources"])
    materials = index(skeleton["materials"])
    components = authored.get("components")
    if not isinstance(components, list) or not components:
        raise ValueError("Selection must contain nonempty components")
    index(components)
    used_artifacts: set[str] = set()
    used_materials: set[str] = set()
    for component in components:
        for key, known, used in (
            ("artifact_ids", artifacts, used_artifacts),
            ("material_ids", materials, used_materials),
        ):
            refs = component.get(key)
            if not isinstance(refs, list) or not refs:
                raise ValueError(f"Component needs nonempty {key}")
            if any(not isinstance(ref, str) or ref not in known for ref in refs):
                raise ValueError(f"Unknown {key}")
            if len(set(refs)) != len(refs):
                raise ValueError(f"Duplicate {key}")
            used.update(refs)
    used_sources = {materials[identity]["source_id"] for identity in used_materials}
    if not used_sources.issubset(sources):
        raise ValueError("Material references an unknown source")
    result = {
        **authored,
        "artifacts": [item for key, item in artifacts.items() if key in used_artifacts],
        "sources": [item for key, item in sources.items() if key in used_sources],
        "materials": [item for key, item in materials.items() if key in used_materials],
    }
    if supplied and any(result[key] != selection[key] for key in reserved):
        raise ValueError("Replayed recipe fields differ from verified source inventory")
    return result


def main() -> None:
    """Write an exclusive metadata inventory; the source archives remain untouched."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--recipe-skeleton", type=Path)
    parser.add_argument("--record-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--recipe-output", type=Path)
    parser.add_argument("--artifact", choices=ARTIFACTS, action="append")
    args = parser.parse_args()
    keys = args.artifact or list(ARTIFACTS)
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    if args.recipe_skeleton and (
        args.recipe_skeleton.exists() or args.recipe_skeleton.is_symlink()
    ):
        raise FileExistsError(args.recipe_skeleton)
    if bool(args.selection) != bool(args.recipe_output):
        parser.error("--selection and --recipe-output must be supplied together")
    if args.recipe_output and (args.recipe_output.exists() or args.recipe_output.is_symlink()):
        raise FileExistsError(args.recipe_output)
    report: dict[str, Any] = {
        "schema": "mga-retained-notice-source-inventory-v1",
        "issue": 1462,
        "date": "2026-10-19",
        "helper_sha256": hash_file(Path(__file__)),
        "scope": "Explicit sources and all filename-identified wheel notices; not exhaustive notice detection",
        "method": "SHA256 of complete archives and unchanged selected members; no extraction or execution",
        "artifacts": [inspect(args.evidence_root, key) for key in keys],
    }
    if args.artifact is None:
        report["artifacts"].append(inspect_postgresql_record(args.record_root))
    skeleton = recipe_skeleton(report)
    selected = None
    if args.selection:
        selected = select_recipe(skeleton, json.loads(args.selection.read_bytes()))
        report["selection"] = {
            "path": args.selection.resolve().relative_to(args.record_root.resolve()).as_posix(),
            "sha256": hash_file(args.selection),
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    if args.recipe_skeleton:
        args.recipe_skeleton.parent.mkdir(parents=True, exist_ok=True)
        with args.recipe_skeleton.open("x", encoding="utf-8") as handle:
            json.dump(skeleton, handle, indent=2, sort_keys=True)
            handle.write("\n")
    if selected is not None:
        args.recipe_output.parent.mkdir(parents=True, exist_ok=True)
        with args.recipe_output.open("x", encoding="utf-8") as handle:
            json.dump(selected, handle, indent=2, sort_keys=True)
            handle.write("\n")
    print(f"Verified {len(keys)} archives; wrote {args.output}")


if __name__ == "__main__":
    main()
