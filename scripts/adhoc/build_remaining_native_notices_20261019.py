#!/usr/bin/env python3
# Purpose: bind remaining native notice selections to reviewed source ledgers.
# Inputs: local ledgers/selection, retained archives and notice files; outputs: draft packet.
# Issues: #1462/#1471; date: 2026-10-19. No network, candidate execution or builds.
"""Adapt explicit ledger pointers to the existing passive notice collector."""
from __future__ import annotations

import argparse
import json
import re
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import assemble_notice_collection_1462 as collector
from inspect_notice_sources_20261019 import select_recipe

Json = dict[str, Any]
WHEEL_ROOTS = {
    "linux-aarch64-cp313": "tmp/publication-upstream-review-20261015/wheels",
    "macos-arm64-cp313": "tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels",
}
ROLES = {"correlated-source", "selected-source-graph", "host-generator-source", "optional-source",
         "build-only-source", "candidate-source", "source-policy-reference"}
DRAFT = {"schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending",
         "delivery_route": "undecided", "incorporation_complete": False}


def pointer(record: Any, value: str) -> Any:
    """Resolve an explicit JSON pointer without treating missing fields as empty."""
    if not isinstance(value, str) or not value.startswith("/"):
        raise ValueError("nonempty JSON pointer required")
    for token in value[1:].split("/"):
        if re.search(r"~(?![01])", token):
            raise ValueError("invalid JSON pointer escape")
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(record, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", token) or int(token) >= len(record):
                raise ValueError("invalid JSON pointer list index")
            record = record[int(token)]
        elif isinstance(record, dict) and token in record:
            record = record[token]
        else:
            raise ValueError(f"unresolved JSON pointer: {value}")
    return record


def ids(values: Any, allowed: set[str], label: str) -> list[str]:
    """Require distinct nonempty references within an explicitly allowed scope."""
    if not isinstance(values, list) or not values or any(not isinstance(v, str) for v in values):
        raise ValueError(f"invalid {label}")
    if len(values) != len(set(values)) or not set(values) <= allowed:
        raise ValueError(f"duplicate or unknown {label}")
    return values


def notice_name(name: str) -> bool:
    """Recognize named notice files, including embedded THIRD_PARTY_NOTICES names."""
    return bool(re.search(r"(^|[_ .-])(licen[sc]e|copying|copyrights?|notices?)([_. -]|$)", PurePosixPath(name).name, re.I))


def wheel_platform(record: Json, wheel: Json) -> str:
    """Bind platform labels to the same ledger row as filename and digest."""
    name_parent = wheel["filename_pointer"].rsplit("/", 1)[0]
    hash_parent = wheel["sha256_pointer"].rsplit("/", 1)[0]
    if name_parent != hash_parent:
        raise ValueError("wheel name/hash point at different ledger identities")
    row = pointer(record, name_parent)
    if not isinstance(row, dict):
        raise ValueError("wheel binding must refer to a ledger record")
    declared = row.get("profile", row.get("platform"))
    if declared is not None:
        if declared not in WHEEL_ROOTS:
            raise ValueError("unknown ledger wheel platform")
        return str(declared)
    filename = pointer(record, wheel["filename_pointer"])
    if not isinstance(filename, str):
        raise ValueError("wheel filename must be a string")
    # Rust and Pillow ledger records bind exact wheel names but lack a row label.
    # Inspect the standard platform tag, not arbitrary substrings in package names.
    tag = filename.removesuffix(".whl").rsplit("-", 1)[-1]
    if re.fullmatch(r"macosx_[0-9_]+_arm64", tag):
        return "macos-arm64-cp313"
    if all(re.fullmatch(r"manylinux(?:_[0-9_]+|2014)_aarch64", item) for item in tag.split(".")):
        return "linux-aarch64-cp313"
    raise ValueError("unsupported exact wheel platform tag")


def cargo_scope(record: Json, path: str, role: str) -> dict[str, Any]:
    """Keep host/target graph evidence attached to its exact source record."""
    targets = pointer(record, path)
    expected_targets = {"aarch64-apple-darwin", "aarch64-unknown-linux-gnu"}
    if not isinstance(targets, dict) or not targets or not set(targets) <= expected_targets:
        raise ValueError("Cargo component has no supported selected target")
    roles: set[str] = set()
    for target in targets.values():
        roles.update(ids(target.get("roles"), {"target-library", "host-build-dependency", "host-macro-dependency", "host-proc-macro"}, "Cargo roles"))
    expected_role = "selected-source-graph" if "target-library" in roles else "host-generator-source"
    if role != expected_role:
        raise ValueError("Cargo host/target role differs from selected graph")
    return {"pointer": path, "selected_for_targets": targets}


def material(source: Json, path: Path, spec: Json, ledger: Json) -> Json:
    """Read exact source bytes through the collector and bind optional excerpts."""
    member = spec.get("member")
    if source["kind"] == "file":
        if member is not None:
            raise ValueError("plain source file cannot name a member")
        suffix = source["filename"]
    else:
        suffix = collector.relative(member)
    raw = collector.read_member(path, source, {"member": member})
    expected = pointer(ledger, spec["sha256_pointer"]) if "sha256_pointer" in spec else None
    if expected is not None and collector.digest(raw) != expected:
        raise ValueError("source member hash differs from its ledger")
    selection = spec.get("selection", {"kind": "whole"})
    if selection == {"kind": "whole"}:
        selected = raw
    elif selection.get("kind") == "lines":
        start, end = selection.get("start"), selection.get("end")
        lines = raw.splitlines(keepends=True)
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(lines):
            raise ValueError("invalid source notice line range")
        selected = b"".join(lines[start - 1:end])
    else:
        raise ValueError("unknown source selection")
    identity = source["id"] + "--" + suffix.replace("/", "--")
    if selection["kind"] == "lines":
        identity += f"--lines-{selection['start']}-{selection['end']}"
    return {"id": identity, "output": "notices/" + identity + ".txt", "source_id": source["id"],
            "member": member, "member_sha256": collector.digest(raw), "selection": selection,
            "sha256": collector.digest(selected), "bytes": len(selected)}


def build(selection_path: Path, repo: Path, evidence: Path, output: Path,
          requested: list[str] | None = None) -> Json:
    """Produce an exclusive, hash-bound draft without acquiring or executing inputs."""
    observed: dict[Path, str] = {}
    cached: dict[str, Json] = {}

    def read(path: Path) -> Json:
        observed[path] = collector.file_digest(path)
        value: Any = json.loads(path.read_bytes())
        if not isinstance(value, dict):
            raise ValueError("expected JSON object")
        return value

    def ledger(relative: str) -> Json:
        name = collector.relative(relative)
        if name not in cached:
            cached[name] = read(repo / name)
        return cached[name]

    authored = read(selection_path)
    if any(authored.get(key) != value for key, value in DRAFT.items()):
        raise ValueError("selection must remain a pending draft")
    packages = collector.indexed([dict(p, id=p["name"]) for p in authored["packages"]], "packages")
    selected_names = set(ids(requested, set(packages), "requested packages")) if requested else set(packages)
    artifacts: list[Json] = []
    sources: dict[str, Json] = {}
    inputs: dict[str, Path] = {}
    materials: list[Json] = []
    components: list[Json] = []
    scope_by_source: dict[str, set[str]] = {}

    def add_source(identity: str, path: Path, kind: str, expected: Any) -> Json:
        collector.valid_hash(expected)
        if identity in sources:
            raise ValueError("duplicate source identity")
        actual = collector.file_digest(path)
        if actual != expected:
            raise ValueError(f"source hash differs: {identity}")
        observed[path] = actual
        source = {"id": identity, "kind": kind, "filename": path.name, "sha256": actual}
        sources[identity], inputs[identity] = source, path
        return source

    for name, package in packages.items():
        if name not in selected_names:
            continue
        record = ledger(package["ledger"])
        if str(record.get("package", "")).lower().replace("_", "-") != name.lower().replace("_", "-") or record.get("version") != package["version"]:
            raise ValueError("ledger package/version differs from declared scope")
        wheels = package["wheels"]
        if len(wheels) != 2 or {item["platform"] for item in wheels} != set(WHEEL_ROOTS):
            raise ValueError("exactly one selected wheel per platform required")
        for wheel in wheels:
            platform = wheel["platform"]
            if wheel_platform(record, wheel) != platform:
                raise ValueError("selected platform differs from bound wheel identity")
            filename = collector.relative(pointer(record, wheel["filename_pointer"]))
            if "/" in filename or not filename.endswith(".whl"):
                raise ValueError("invalid wheel filename binding")
            identity = name + ("-linux" if platform.startswith("linux") else "-macos")
            path = evidence / WHEEL_ROOTS[platform] / filename
            source = add_source(identity, path, "zip", pointer(record, wheel["sha256_pointer"]))
            artifacts.append({"id": identity, "package": name, "version": package["version"],
                              "platform": platform, "filename": filename, "sha256": source["sha256"]})
            with zipfile.ZipFile(path) as archive:
                names = [item.filename for item in archive.infolist() if not item.is_dir()]
                if len(names) != len(set(names)):
                    raise ValueError("duplicate wheel member")
            required = ids(wheel["required_notices"], set(names), "required notice members")
            chosen = sorted(set(required) | {member for member in names if notice_name(member)})
            wheel_materials = [material(source, path, {"member": member}, record) for member in chosen]
            materials.extend(wheel_materials)
            components.append({"id": identity + "-original-notices", "artifact_ids": [identity],
                               "material_ids": [m["id"] for m in wheel_materials], "role": "verified-wheel-material",
                               "evidence_locators": [package["ledger"] + ":" + wheel["sha256_pointer"]],
                               "applicability": "Unchanged named notices in this exact wheel; additional source material does not replace them. Named-file selection is not exhaustive source-incorporation proof.",
                               "open_actions": ["Review delivery placement and source-specific conditions."]})

    source_specs = collector.indexed(authored["sources"], "source selections")
    for identity, spec in source_specs.items():
        scoped = set(ids(spec["package_names"], set(packages), "source package scope")) & selected_names
        if not scoped:
            continue
        if spec["kind"] not in ("tar", "file") or spec["root"] not in ("repo", "evidence"):
            raise ValueError("source scope must be a retained source archive or notice file")
        record = ledger(spec["ledger"])
        path = (repo if spec["root"] == "repo" else evidence) / collector.relative(spec["path"])
        source = add_source(identity, path, spec["kind"], pointer(record, spec["sha256_pointer"]))
        scope_by_source[identity] = scoped
        if not isinstance(spec["members"], list) or not spec["members"]:
            raise ValueError("source must have selected members")
        materials.extend(material(source, path, member, record) for member in spec["members"])

    for component in authored["source_components"]:
        scoped = set(ids(component["package_names"], set(packages), "component package scope")) & selected_names
        if not scoped:
            continue
        if component["role"] not in ROLES:
            raise ValueError("source role may not assert verified historical incorporation")
        refs = ids(component["source_ids"], set(scope_by_source), "component source references")
        if any(not scoped <= scope_by_source[ref] for ref in refs):
            raise ValueError("source/component package scope differs")
        record = ledger(component["ledger"])
        bound_graphs = []
        selected_platforms = ids(component.get("platforms", list(WHEEL_ROOTS)), set(WHEEL_ROOTS), "component platforms")
        artifact_suffixes = {"-macos" if platform.startswith("macos") else "-linux" for platform in selected_platforms}
        for ref in refs:
            spec = source_specs[ref]
            matched = re.fullmatch(r"(/package_components/[0-9]+)/source_archive_sha256", spec["sha256_pointer"])
            if matched and component["role"] != "source-policy-reference":
                if spec["ledger"] != component["ledger"]:
                    raise ValueError("Cargo component and source ledger identities differ")
                graph_path = matched.group(1)
                graph = cargo_scope(record, graph_path + "/selected_for_targets", component["role"])
                graph["license_expression"] = pointer(record, graph_path + "/license_expression")
                bound_graphs.append(graph)
                artifact_suffixes &= {"-macos" if target == "aarch64-apple-darwin" else "-linux" for target in graph["selected_for_targets"]}
        if not artifact_suffixes:
            raise ValueError("Cargo component sources have incompatible target scope")
        if "scope_binding" in component:
            binding = component["scope_binding"]
            if binding.get("kind") != "cargo-selected-targets":
                raise ValueError("unknown source scope binding")
            cargo_scope(record, binding["pointer"], component["role"])
        for fact in component.get("facts", []):
            if pointer(record, fact["pointer"]) != fact["value"]:
                raise ValueError("component semantic fact differs from bound ledger")
            if fact["pointer"].endswith("/license_expression") and "license_expression" in component and component["license_expression"] != fact["value"]:
                raise ValueError("component licence label differs from its bound expression")
        if component["role"] == "host-generator-source" and not component.get("facts"):
            raise ValueError("host generator needs explicit bound role facts")
        components.append({key: value for key, value in component.items() if key not in {"source_ids", "package_names"}} | {
            "artifact_ids": [name + suffix for name in sorted(scoped) for suffix in sorted(artifact_suffixes)],
            "bound_source_graphs": bound_graphs,
            "material_ids": [m["id"] for m in materials if m["source_id"] in refs]})

    recipe = select_recipe({"artifacts": artifacts, "sources": list(sources.values()), "materials": materials},
                           {**DRAFT, "components": components})
    for path, expected in observed.items():
        if collector.file_digest(path) != expected:
            raise ValueError("observed input changed before assembly")
    output.mkdir(parents=True, exist_ok=False)
    recipe_path = output / "recipe.json"
    recipe_path.write_text(json.dumps(recipe, indent=2, sort_keys=True) + "\n")
    collector.assemble(recipe_path, output / "payload", {s["id"]: inputs[s["id"]] for s in recipe["sources"]})
    verification = collector.verify(recipe_path, output / "payload", {a["id"]: inputs[a["id"]] for a in artifacts})
    for path, expected in observed.items():
        if collector.file_digest(path) != expected:
            raise ValueError("observed input changed during assembly")
    result = {"schema": "mga-remaining-native-notice-build-v1", **DRAFT,
              "packages": sorted(selected_names), "artifact_count": len(artifacts),
              "source_count": len(recipe["sources"]), "material_count": len(recipe["materials"]),
              "all_observed_inputs_unchanged": True, "candidate_code_executed": False, "network_used": False,
              "helper_sha256": collector.file_digest(Path(__file__)),
              "collector_sha256": collector.file_digest(Path(collector.__file__)),
              "source_selector_sha256": collector.file_digest(Path(select_recipe.__code__.co_filename)),
              "recipe_sha256": collector.file_digest(recipe_path), "verification": verification,
              "inputs": [{"root": "repo" if p.is_relative_to(repo) else "evidence",
                          "path": p.relative_to(repo if p.is_relative_to(repo) else evidence).as_posix(), "sha256": h}
                         for p, h in observed.items()]}
    (output / "build-receipt.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    """Expose read-only input adaptation and exclusive draft output creation."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "repo-root", "evidence-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--package", action="append")
    args = parser.parse_args()
    try:
        result = build(args.selection.resolve(), args.repo_root.resolve(), args.evidence_root.resolve(), args.output.resolve(), args.package)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Remaining notice adaptation refused: {exc}\n")
    print(json.dumps({k: result[k] for k in ("packages", "artifact_count", "source_count", "material_count", "all_observed_inputs_unchanged")}, sort_keys=True))


if __name__ == "__main__":
    main()
