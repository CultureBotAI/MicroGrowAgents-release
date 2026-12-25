#!/usr/bin/env python3
# Purpose: bind a reviewed notice selection to retained package ledgers and exact bytes.
# Inputs: local ledgers, wheels, source archives and authored selection; outputs: new draft packet.
# Issue: #1462; date: 2026-10-19. No network, candidate execution, install or build.
"""Adapt retained package metadata to the existing passive notice collector."""
from __future__ import annotations

import argparse
import json
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

import assemble_notice_collection_1462 as collector
from inspect_notice_sources_20261019 import NOTICE_NAME, select_recipe

Json = dict[str, Any]
ARCHIVE_ROOT = "tmp/publication-upstream-review-20261015/archives"
WHEEL_ROOTS = {
    "linux-aarch64-cp313": "tmp/publication-upstream-review-20261015/wheels",
    "macos-arm64-cp313": "tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels",
}
ROLES = {"correlated-source", "candidate-source", "build-source-reference", "generator-output-permission"}
DRAFT_KEYS = ("schema_version", "issue", "status", "approval", "delivery_route", "incorporation_complete")


def read_json(path: Path, observed: dict[Path, str]) -> Json:
    """Read an object and retain its exact input identity for the final recheck."""
    observed[path] = collector.file_digest(path)
    result: Any = json.loads(path.read_bytes())
    if not isinstance(result, dict):
        raise ValueError("expected JSON object")
    return result


def notice_name(name: str) -> bool:
    """Recognize explicit notice filenames, including recorded plural COPYRIGHTS."""
    basename = PurePosixPath(name).name
    return bool(NOTICE_NAME.match(basename)) or basename.lower() == "copyrights.txt"


def material(source: Json, path: Path, member: str, relative: str, selection: Json) -> Json:
    """Use the collector's bounded reader and preserve exact full-member/excerpt hashes."""
    collector.relative(member)
    collector.relative(relative)
    raw = collector.read_member(path, source, {"member": member})
    full_hash = collector.digest(raw)
    suffix = ""
    if selection == {"kind": "whole"}:
        pass
    elif selection.get("kind") == "lines":
        start, end = selection.get("start"), selection.get("end")
        lines = raw.splitlines(keepends=True)
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(lines):
            raise ValueError("invalid source notice line range")
        raw = b"".join(lines[start - 1:end])
        suffix = f"--lines-{start}-{end}"
    else:
        raise ValueError("invalid source notice selection")
    identity = source["id"] + "--" + relative.replace("/", "--") + suffix
    return {"id": identity, "output": "notices/" + identity + ".txt", "source_id": source["id"],
            "member": member, "member_sha256": full_hash, "selection": selection,
            "sha256": collector.digest(raw), "bytes": len(raw)}


def build(selection_path: Path, repo: Path, evidence: Path, output: Path,
          selected_packages: list[str] | None = None) -> Json:
    """Generate a new pending draft through the existing source/material join and collector."""
    collector.safe_path(output)
    if output.exists():
        raise FileExistsError(output)
    observed: dict[Path, str] = {}
    authored = read_json(selection_path, observed)
    packages: dict[str, Json] = {}
    for package in authored["packages"]:
        name = package["name"]
        if not isinstance(name, str) or not name or name in packages:
            raise ValueError("duplicate or invalid package")
        packages[name] = package
    if not packages:
        raise ValueError("empty package scope")
    requested = list(packages) if selected_packages is None else selected_packages
    if not requested or len(requested) != len(set(requested)) or not set(requested) <= set(packages):
        raise ValueError("unknown, empty or duplicate selected package")
    packages = {name: item for name, item in packages.items() if name in requested}
    sources: dict[str, Json] = {}
    inputs: dict[str, Path] = {}
    artifacts: list[Json] = []
    materials: list[Json] = []
    wheel_components: list[Json] = []

    def add_source(identity: str, path: Path, kind: str, expected: str) -> Json:
        if identity in sources:
            raise ValueError("duplicate source binding")
        collector.valid_hash(expected)
        record = {"id": identity, "kind": kind, "filename": path.name, "sha256": expected}
        collector.check_file(path, record)
        sources[identity], inputs[identity] = record, path
        observed[path] = expected
        return record

    def add_members(source: Json, path: Path, prefix: str, members: list[Json]) -> None:
        if not members:
            raise ValueError("source requires selected notice members")
        seen: set[str] = set()
        for item in members:
            relative = collector.relative(item["member"])
            key = relative + json.dumps(item["selection"], sort_keys=True)
            if key in seen:
                raise ValueError("duplicate selected source material")
            seen.add(key)
            materials.append(material(source, path, prefix + "/" + relative, relative, item["selection"]))

    for name, package in packages.items():
        ledger_path = repo / collector.relative(package["ledger"])
        ledger = read_json(ledger_path, observed)
        if ledger.get("package") != name or ledger.get("version") != package["version"]:
            raise ValueError("ledger package/version differs from selected scope")
        profiles = ledger["binary_profiles"]
        if len(profiles) != len(WHEEL_ROOTS) or {p["profile"] for p in profiles} != set(WHEEL_ROOTS):
            raise ValueError("exactly one selected record per platform is required")
        for profile in profiles:
            platform = profile["profile"]
            identity = name + ("-linux" if platform.startswith("linux") else "-macos")
            filename = collector.relative(profile["wheel"])
            if "/" in filename or not filename.endswith(".whl"):
                raise ValueError("invalid wheel filename")
            path = evidence / WHEEL_ROOTS[platform] / filename
            source = add_source(identity, path, "zip", profile["wheel_sha256"])
            artifacts.append({"id": identity, "package": name, "version": package["version"],
                              "platform": platform, "filename": filename, "sha256": source["sha256"]})
            with zipfile.ZipFile(path) as archive:
                names = [item.filename for item in archive.infolist() if not item.is_dir()]
                if len(names) != len(set(names)):
                    raise ValueError("duplicate wheel member")
                selected = sorted(member for member in names if notice_name(member))
            if not selected:
                raise ValueError("wheel has no named notice material")
            wheel_materials = [material(source, path, member, member, {"kind": "whole"}) for member in selected]
            materials.extend(wheel_materials)
            wheel_components.append({"id": identity + "-original-wheel-notices", "artifact_ids": [identity],
                                     "material_ids": [m["id"] for m in wheel_materials],
                                     "role": "verified-wheel-material",
                                     "evidence_locators": [package["ledger"] + ":binary_profiles[" + platform + "]"],
                                     "applicability": "Complete unchanged filename-identified notice files actually present in this exact wheel, including plural COPYRIGHTS.txt. Supplemental source materials do not replace them; filename recognition is not exhaustive detection of all possible notice obligations.",
                                     "open_actions": ["Review final delivery boundary, accompanying-material placement and any other applicable obligations."]})
        source_info = ledger["source_archive"]
        if "metadata_record" in source_info:
            metadata_path = evidence / collector.relative(source_info["metadata_record"])
            metadata = read_json(metadata_path, observed)
            if observed[metadata_path] != source_info["metadata_sha256"]:
                raise ValueError("source metadata hash mismatch")
            if metadata["archive_sha256"] != source_info["sha256"]:
                raise ValueError("source archive hash binding differs")
            archive_path = evidence / collector.relative(metadata["archive_path"])
            expected = source_info["sha256"]
            prefix = PurePosixPath(metadata.get("source_dir", name + "-" + package["version"])).name
        else:
            # The earlier three package ledgers bind URL+archive hash directly.
            if set(source_info) != {"archive_url", "archive_sha256"}:
                raise ValueError("unsupported source archive binding schema")
            url = urlsplit(source_info["archive_url"])
            filename = PurePosixPath(url.path).name
            if url.scheme != "https" or url.query or url.fragment or not filename.endswith(".tar.gz"):
                raise ValueError("invalid pinned archive URL")
            collector.relative(filename)
            archive_path = evidence / ARCHIVE_ROOT / filename
            expected = source_info["archive_sha256"]
            prefix = filename[:-7]
        source = add_source(name + "-source", archive_path, "tar", expected)
        add_members(source, archive_path, prefix, package["members"])

    components: list[Json] = []
    for component in authored["source_components"]:
        names = component["package_names"]
        if not isinstance(names, list) or not names or len(names) != len(set(names)):
            raise ValueError("invalid source component package scope")
        if not set(names) <= {p["name"] for p in authored["packages"]}:
            raise ValueError("unknown source component package")
        kept = [name for name in names if name in packages]
        if not kept:
            continue
        if component.get("role") not in ROLES:
            raise ValueError("source role must preserve correlated/candidate/build/generator scope")
        components.append({k: v for k, v in component.items() if k != "package_names"} | {
            "artifact_ids": [name + suffix for name in kept for suffix in ("-linux", "-macos")]})
    needed = {identity for component in components for identity in component["material_ids"]}
    for supplement in authored["supplemental_sources"]:
        identity = supplement["id"]
        if not any(item.startswith(identity + "--") for item in needed):
            continue
        path = evidence / collector.relative(supplement["path"])
        if supplement.get("kind") != "tar":
            raise ValueError("supplemental source must be an identified tar archive")
        source = add_source(identity, path, "tar", supplement["sha256"])
        add_members(source, path, collector.relative(supplement["prefix"]), supplement["members"])
    material_index = collector.indexed(materials, "materials")
    wheel_ids = {item["id"] for item in artifacts}
    for identity in needed:
        if identity not in material_index or material_index[identity]["source_id"] in wheel_ids:
            raise ValueError("source component has unknown material or refers to wheel as source evidence")
    recipe = select_recipe({"artifacts": artifacts, "sources": list(sources.values()), "materials": materials},
                           {**{key: authored[key] for key in DRAFT_KEYS}, "components": wheel_components + components})
    # All input identities are checked again before creating any output directory.
    for path, expected in observed.items():
        if collector.file_digest(path) != expected:
            raise ValueError("observed input changed during inspection")
    output.mkdir(parents=True, exist_ok=False)
    recipe_path = output / "recipe.json"
    recipe_path.write_text(json.dumps(recipe, indent=2, sort_keys=True) + "\n")
    chosen_inputs = {source["id"]: inputs[source["id"]] for source in recipe["sources"]}
    collector.assemble(recipe_path, output / "payload", chosen_inputs)
    wheel_inputs = {item["id"]: inputs[item["id"]] for item in artifacts}
    verification = collector.verify(recipe_path, output / "payload", wheel_inputs)
    for path, expected in observed.items():
        if collector.file_digest(path) != expected:
            raise ValueError("observed input changed during assembly")
    record = {
        "schema": "mga-header-package-notice-build-v1", "status": "draft", "approval": "pending",
        "artifact_count": len(artifacts), "source_count": len(recipe["sources"]), "material_count": len(recipe["materials"]),
        "packages": sorted(packages), "all_observed_inputs_unchanged": True,
        "candidate_code_executed": False, "network_used": False,
        "helper_sha256": collector.file_digest(Path(__file__)),
        "collector_sha256": collector.file_digest(Path(collector.__file__)),
        "source_selector_sha256": collector.file_digest(Path(select_recipe.__code__.co_filename)),
        "recipe_sha256": collector.file_digest(recipe_path), "verification": verification,
        "inputs": [{"root": "repo" if path.is_relative_to(repo) else "evidence",
                    "path": path.relative_to(repo if path.is_relative_to(repo) else evidence).as_posix(),
                    "sha256": expected} for path, expected in observed.items()],
    }
    (output / "build-receipt.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return record


def main() -> None:
    """Expose passive, exclusive packet generation from an authored selection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--package", action="append")
    args = parser.parse_args()
    try:
        result = build(args.selection.resolve(), args.repo_root.resolve(), args.evidence_root.resolve(), args.output.resolve(), args.package)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Notice adaptation refused: {exc}\n")
    print(json.dumps({key: result[key] for key in ("status", "artifact_count", "source_count", "material_count", "packages", "all_observed_inputs_unchanged")}, sort_keys=True))


if __name__ == "__main__":
    main()
