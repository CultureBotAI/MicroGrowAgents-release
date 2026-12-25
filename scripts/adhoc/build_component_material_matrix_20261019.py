"""Join retained component/notice evidence for #1462 without electing licences.

Inputs: fixed tracked audit records and their pinned inventory. Outputs: a new
passive evidence matrix/receipt/report. Date: 2026-10-19. No candidate execution.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

from assemble_notice_collection_1462 import verify as verify_collection
from index_incorporation_records_20261019 import ALIASES, EXPECTED, build_index

Json = dict[str, Any]
AUDIT = "provenance/license_audit/20261019"
SOURCE_COMMIT = "53e949fab8d3cfb22021cf3d1bd489c7d00f900b"
INPUT_BINDINGS_SHA256 = "3277b378b1060021d5a99c6f4b0844481df3cf83776fee10d9226e74b6597d60"
LINUX = "linux-aarch64-cp313"
MACOS = "macos-arm64-cp313"
RECIPES = ("notice-collection", "header-package-notices", "remaining-native-notices")
NUMERICAL = ("numpy", "scipy", "scikit-learn")
# These are investigation scopes, not assertions that every enclosed source was used.
SUPPLEMENTS: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {
    "numerical-source-notices": (NUMERICAL, (LINUX, MACOS), "source-specific grants; platform evidence differs"),
    "ryu-source-notice": (("scipy",), (LINUX, MACOS), "publisher/import Boost choice; alternatives remain unelected here"),
    "openblas-link-lineage": (("numpy", "scipy"), (LINUX,), "retained source/object/archive evidence; final section survival unresolved"),
    "flang-package-lineage": (("scipy",), (MACOS,), "matching package/runtime bytes; complete historical linkage unresolved"),
    "flang-runtime-sources": (("scipy",), (MACOS,), "source/name candidates; quadmath conditional, compiler-rt provider unresolved"),
    "flang-runtime-symbols": (("scipy",), (MACOS,), "passive symbol observations; not full source closure"),
    "flang-helper-correspondence": (("scipy",), (MACOS,), "bounded differing helper spans; no provider identity conclusion"),
    "llvm-source-signature": (("scipy",), (MACOS,), "source archive authenticity; not historical consumption"),
    "macos-publisher-lineage": (("scikit-learn",), (MACOS,), "publisher/runtime correlation; historical installed inputs unresolved"),
    "libxau-lineage": (("pillow",), (LINUX,), "RPM/source and payload correlation; signature and historical invocation limits retained"),
    "pillow-build-metadata": (("pillow",), (LINUX, MACOS), "historical cache identity remains incomplete"),
    "debian-headers": (NUMERICAL, (LINUX,), "package-correlated external headers; not original installed-byte equality"),
    "debian-signatures": (NUMERICAL, (LINUX,), "descriptor signatures; not binary/package or historical-header proof"),
    "header-crosswalk": (NUMERICAL, (LINUX,), "source-specific header declarations; final code survival unresolved"),
    "header-symlink-targets": (NUMERICAL, (LINUX,), "same-package symlink targets; historical bytes unresolved"),
}
ROOT_FILES = (
    "incorporation-index.json", "audit-scope.json",
    "custom-acquisition-plan.md", "custom-acquisition-contract/manifest.json",
    "custom-acquisition-contract/receipt.json",
)
DIRECTORIES = ("incorporation", "notice-review", *RECIPES, *SUPPLEMENTS)
COMPONENT_LISTS = (
    "/components", "/package_components", "/compiler_runtime_components",
    "/component_license_and_incorporation_map", "/libavif_static_recipe/components",
    "/compiler_and_runtime/additional_components",
    "/compiler_and_runtime/standard_library/inlined_source_components",
    "/compiler_and_runtime/standard_library/per_file_exceptions",
)
COMPONENT_OBJECTS = (
    "/compiler_and_runtime/standard_library",
    "/compiler_and_runtime/standard_library/compiler_builtins",
)
CONTEXT_FIELDS = (
    "compiler_and_python_header_closure", "generated_source_review", "graph_resolution",
    "remaining_evidence_needed", "compiler_and_runtime", "source_selection",
    "release_build", "selection", "unresolved", "evidence_limitations", "runtime_map",
)


def sha(raw: bytes) -> str:
    """Return the exact-byte SHA256."""
    return hashlib.sha256(raw).hexdigest()


def unique(pairs: list[tuple[str, Any]]) -> Json:
    """Refuse duplicate JSON keys, including conflicting source declarations."""
    result: Json = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(raw: bytes) -> Json:
    """Load a nonempty object without silently dropping duplicate keys."""
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict) or not value:
        raise ValueError("nonempty JSON object required")
    return value


def json_bytes(value: Any) -> bytes:
    """Serialize deterministic evidence; no timestamps or host paths are introduced."""
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode()


def relative_path(value: str) -> PurePosixPath:
    """Reject absolute, traversal and noncanonical retained paths."""
    path = PurePosixPath(value)
    if (
        not value or path.is_absolute() or "\\" in value
        or any(part in ("", ".", "..") for part in value.split("/"))
        or path.as_posix() != value
    ):
        raise ValueError(f"unsafe relative path: {value}")
    return path


def safe_path(path: Path) -> None:
    """Refuse every symlink component before reading or creating evidence."""
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError(f"symlink refused: {part}")


def bound_file(root: Path, relative: str, record: dict[str, Any]) -> bytes:
    """Verify a safe retained input before using it."""
    path = root / relative_path(relative)
    safe_path(path)
    if not path.is_file():
        raise ValueError(f"missing regular input: {relative}")
    raw = path.read_bytes()
    if sha(raw) != record["sha256"] or ("bytes" in record and len(raw) != record["bytes"]):
        raise ValueError(f"input hash/size mismatch: {relative}")
    return raw


def at(value: Any, pointer: str) -> Any:
    """Read an exact JSON pointer; missing fields are never inferred from a name."""
    for part in pointer.split("/")[1:]:
        token = part.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def hashes(value: Any, pointer: str = "") -> list[Json]:
    """Index explicit SHA256 fields as byte evidence, not semantic licence matches."""
    result = []
    if isinstance(value, dict):
        for key, child in value.items():
            location = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
            if isinstance(child, str) and re.fullmatch(r"[a-f0-9]{64}", child) and "sha256" in key:
                result.append({"pointer": location, "sha256": child})
            else:
                result.extend(hashes(child, location))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            result.extend(hashes(child, f"{pointer}/{index}"))
    return result


def component_containers(value: Any, pointer: str = "") -> set[str]:
    """Find all explicit component inventory fields, including new schema additions."""
    result: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            location = f"{pointer}/{key}"
            if key == "components" or key.endswith("_components") or key == "component_license_and_incorporation_map":
                if key != "named_software_components":  # Publisher SBOM counts are context, not source-selection inventories.
                    result.add(location)
            result.update(component_containers(child, location))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            result.update(component_containers(child, f"{pointer}/{index}"))
    return result


def component_rows(record: dict[str, Any], ledger: str) -> list[dict[str, Any]]:
    """Enumerate declared component records without promoting their scope."""
    rows: list[Json] = []
    unhandled = component_containers(record) - set(COMPONENT_LISTS)
    if unhandled:
        raise ValueError(f"unhandled component inventory: {ledger}: {sorted(unhandled)}")
    roots = [(path, True) for path in COMPONENT_LISTS] + [(path, False) for path in COMPONENT_OBJECTS]
    for root, is_list in roots:
        try:
            value = at(record, root)
        except KeyError:
            continue
        if is_list and not isinstance(value, list):
            raise ValueError(f"component container must be a list: {ledger}:{root}")
        entries: list[tuple[int | None, Any]] = list(enumerate(value)) if is_list else [(None, value)]
        for index, entry in entries:
            pointer = root if index is None else f"{root}/{index}"
            if not isinstance(entry, (dict, str)):
                raise ValueError(f"invalid component: {ledger}:{pointer}")
            item = entry if isinstance(entry, dict) else {"name": entry}
            declarations = {
                key: value for key, value in item.items()
                if isinstance(value, (str, int, bool)) or value is None
                or key in ("selected_license_terms", "notice_actions", "features", "roles")
            }
            rows.append({
                "id": f"{ledger}#{pointer}", "ledger": ledger, "pointer": pointer,
                "name": item.get("name", item.get("component", item.get("path", pointer))),
                "source_declarations": declarations,
                "complete_source_record_sha256": sha(json_bytes(entry)),
                "summary_scope": "Selected scalar declarations only; the complete bound source pointer remains authoritative.",
                "source_hashes": hashes(item, pointer),
                "target_scope": item.get("selected_for_targets"),
                "reviewer_disposition": "pending", "elected_license": None,
            })
    if not rows:
        raise ValueError(f"no component records enumerated: {ledger}")
    return rows


def join_materials(
    component: dict[str, Any], materials: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return byte-evidence joins within overlapping artifact investigation scope."""
    result = []
    for source in component["source_hashes"]:
        for material in materials:
            common = sorted(set(component["artifact_ids"]) & set(material["artifact_ids"]))
            if not common:
                continue
            for field in ("sha256", "source_member_sha256"):
                if source["sha256"] == material.get(field):
                    result.append({
                        "material_id": material["id"], "artifact_ids": common,
                        "source_pointer": source["pointer"], "matched_field": field,
                        "sha256": source["sha256"],
                        "meaning": "equal retained bytes within artifact investigation scope; applicability pending",
                    })
                    break
    return result


def declared_component_links(component: Json, recipes: list[Json]) -> list[Json]:
    """Join only retained exact component-name/pointer selectors, without fuzzy matching."""
    prefix = f"{AUDIT}/{component['ledger']}:"
    pointer = component["pointer"]
    named = f"components[{component['name']}]"
    result = []
    for row in recipes:
        common = sorted(set(component["artifact_ids"]) & set(row["artifact_ids"]))
        if not common:
            continue
        for locator in row["source_locators"]:
            if not locator.startswith(prefix):
                continue
            suffix = locator[len(prefix):]
            if suffix == pointer or suffix.startswith(pointer + "/") or (
                pointer.startswith("/components/") and suffix == named
            ):
                result.append({
                    "notice_component_id": row["id"], "source_locator": locator,
                    "recipe_pointer": row.get("pointer"),
                    "recipe_evidence": row.get("evidence"),
                    "artifact_ids": common, "material_ids": row["material_ids"],
                    "meaning": "retained recipe source selector; applicability pending",
                })
    return result


def validate_declared_selectors(components: list[Json], recipes: list[Json]) -> None:
    """Refuse missing/ambiguous exact selectors; broad source locators remain context."""
    for row in recipes:
        for locator in row["source_locators"]:
            if not locator.startswith(f"{AUDIT}/incorporation/") or ":" not in locator:
                continue
            filename, selector = locator.split(":", 1)
            ledger = filename[len(AUDIT) + 1:]
            if selector.startswith("components[") and selector.endswith("]"):
                matches = [
                    item for item in components
                    if item["ledger"] == ledger and item["pointer"].startswith("/components/")
                    and item["name"] == selector[len("components["):-1]
                ]
            elif any(selector == root or selector.startswith(root + "/") for root in (*COMPONENT_LISTS, *COMPONENT_OBJECTS)) and re.search(r"/\d+(?:/|$)", selector):
                candidates = [
                    item for item in components
                    if item["ledger"] == ledger
                    and (selector == item["pointer"] or selector.startswith(item["pointer"] + "/"))
                ]
                # The most specific component owns a selector nested under a parent context.
                matches = [
                    item for item in candidates
                    if len(item["pointer"]) == max(len(candidate["pointer"]) for candidate in candidates)
                ]
            else:
                continue
            if len(matches) != 1:
                raise ValueError(f"missing or ambiguous declared component selector: {locator}")


def validate_artifacts(
    artifacts: list[dict[str, Any]], expected: set[tuple[str, str]]
) -> None:
    """Refuse incomplete or ambiguous native artifact coverage."""
    if not expected or not artifacts:
        raise ValueError("empty artifact coverage")
    identities = [(row["package"], row["profile"]) for row in artifacts]
    if len(identities) != len(set(identities)) or set(identities) != expected:
        raise ValueError("missing, duplicate or unexpected package/profile coverage")
    for row in artifacts:
        profile = row["profile"]
        filename = row["filename"]
        if (
            profile == LINUX and ("manylinux" not in filename or "aarch64" not in filename)
            or profile == MACOS and ("macosx" not in filename or not any(x in filename for x in ("arm64", "universal2")))
            or profile not in (LINUX, MACOS)
        ):
            raise ValueError("wheel/platform mismatch")
        if not re.fullmatch("[a-f0-9]{64}", row["sha256"]):
            raise ValueError("invalid wheel SHA256")
        members = row["native_members"]
        if not members or len(members) != len({item["member"] for item in members}):
            raise ValueError("empty or duplicate native member inventory")
        for item in members:
            relative_path(item["member"])
            if not re.fullmatch("[a-f0-9]{64}", item["sha256"]):
                raise ValueError("invalid native member SHA256")


def input_paths(repo: Path) -> list[str]:
    """Enumerate bounded inputs including ignored/hidden files and refuse surprises."""
    audit = repo / AUDIT
    paths = {f"{AUDIT}/{item}" for item in ROOT_FILES}
    for directory in DIRECTORIES:
        base = audit / directory
        safe_path(base)
        for path in base.rglob("*"):
            safe_path(path)
            if path.is_file():
                paths.add(path.relative_to(repo).as_posix())
    return sorted(paths)


def capture_inputs(repo: Path) -> Json:
    """Bind current input bytes to the explicit base revision, without changing Git."""
    paths = input_paths(repo)
    listing = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-rz", SOURCE_COMMIT, "--", AUDIT],
        check=True, capture_output=True,
    ).stdout
    objects = {}
    for line in listing.split(b"\0"):
        if line:
            metadata, raw_name = line.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            if kind != "blob" or mode not in ("100644", "100755"):
                raise ValueError("nonregular tracked audit input")
            objects[raw_name.decode()] = oid
    entries = []
    for name in paths:
        raw = (repo / name).read_bytes()
        git_digest = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if objects.get(name) != git_digest:
            raise ValueError(f"input differs from recorded source revision: {name}")
        entries.append({"path": name, "sha256": sha(raw), "bytes": len(raw), "git_blob": git_digest})
    original_completeness = subprocess.run(
        ["git", "-C", str(repo), "show", f"{SOURCE_COMMIT}:{AUDIT}/completeness-ledger.json"],
        check=True, capture_output=True,
    ).stdout
    requirement_binding = {
        "path": f"{AUDIT}/completeness-ledger.json", "pointer": "/requirements",
        "original_source_file_sha256": sha(original_completeness),
        "selected_value_sha256": sha(json_bytes(read_json(original_completeness)["requirements"])),
        "meaning": "Only the selected field must match now; original whole-file identity is historical provenance.",
    }
    verify_field(repo, requirement_binding)
    return {
        "schema_version": 1, "issue": 1462, "source_revision": SOURCE_COMMIT,
        "inventory_method": "bounded Path.rglob includes ignored/hidden inputs; every file equals the recorded Git blob",
        "files": entries,
        "field_bindings": [requirement_binding],
    }


def verify_field(repo: Path, binding: Json) -> Any:
    """Verify a selected field without claiming unchanged surrounding document bytes."""
    path = repo / relative_path(binding["path"])
    safe_path(path)
    value = at(read_json(path.read_bytes()), binding["pointer"])
    if sha(json_bytes(value)) != binding["selected_value_sha256"]:
        raise ValueError("selected field hash mismatch")
    return value


class Inputs:
    """Read only independently listed, exact-byte evidence records."""

    def __init__(self, repo: Path, binding_path: Path) -> None:
        self.repo = repo
        safe_path(binding_path)
        self.binding_bytes = binding_path.read_bytes()
        if sha(self.binding_bytes) != INPUT_BINDINGS_SHA256:
            raise ValueError("unreviewed input bindings")
        self.binding = read_json(self.binding_bytes)
        if self.binding["source_revision"] != SOURCE_COMMIT:
            raise ValueError("wrong source revision")
        rows = self.binding["files"]
        self.entries = {row["path"]: row for row in rows}
        if not rows or len(rows) != len(self.entries) or set(self.entries) != set(input_paths(repo)):
            raise ValueError("input inventory differs, empty or duplicate")
        self.consumed: set[str] = set()

    def raw(self, path: str) -> bytes:
        """Verify a listed source file and record its use."""
        if path not in self.entries:
            raise ValueError(f"unbound input: {path}")
        raw = bound_file(self.repo, path, self.entries[path])
        self.consumed.add(path)
        return raw

    def json(self, relative: str) -> Json:
        """Read an audit-relative JSON or gzip record."""
        raw = self.raw(f"{AUDIT}/{relative}")
        return read_json(gzip.decompress(raw) if relative.endswith(".gz") else raw)

    def requirements(self) -> list[Json]:
        """Read the independently bound requirements field."""
        bindings = self.binding["field_bindings"]
        if len(bindings) != 1 or bindings[0]["path"] != f"{AUDIT}/completeness-ledger.json" or bindings[0]["pointer"] != "/requirements":
            raise ValueError("invalid requirements field binding")
        value = verify_field(self.repo, bindings[0])
        if not isinstance(value, list) or not value:
            raise ValueError("empty requirements")
        return value

    def recheck(self) -> None:
        """Check every input again before writing a result."""
        for path in self.entries:
            self.raw(path)
        self.requirements()


def artifact_rows(record: Json, package: str, ledger: str, inputs: Inputs) -> list[Json]:
    """Adapt documented ledger schemas, retaining exact wheel/native bindings."""
    rows: list[tuple[str, Json, list[Json]]] = []
    if "binary_profiles" in record:
        for profile in record["binary_profiles"]:
            rows.append((ALIASES[profile["profile"]], profile, profile["native_members"]))
    elif "wheels" in record:
        for wheel in record["wheels"]:
            profile = LINUX if "manylinux" in wheel["filename"] else MACOS
            rows.append((profile, wheel, wheel["native_members"]))
    elif "profile" in record:
        if record["profile"] == LINUX:
            wheel = record["build_receipt"]["wheels"]["candidate"]
            details = inputs.json("incorporation/" + record["details"]["file"])
            members = [
                {"member": name, "sha256": digest}
                for name, digest in details["native_members.json"]["candidate"].items()
            ]
        else:
            wheel, members = record["wheel"], record["native_members"]
        rows.append((record["profile"], wheel, members))
    elif isinstance(record["profiles"], dict):
        for name, profile in record["profiles"].items():
            rows.append((ALIASES[name], profile, profile["native_members_verified"]))
    else:
        for profile in record["profiles"]:
            rows.append((ALIASES[profile["profile"]], profile, profile["native_members"]))
    result = []
    for profile, wheel, members in rows:
        filename = wheel.get("filename", wheel.get("wheel", wheel.get("path")))
        if not isinstance(filename, str):
            raise ValueError(f"wheel filename missing: {ledger}")
        result.append({
            "id": f"{package}:{profile}", "package": package, "profile": profile,
            "filename": PurePosixPath(filename).name,
            "sha256": wheel.get("wheel_sha256", wheel.get("sha256")),
            "evidence": f"{AUDIT}/{ledger}",
            "native_members": sorted([
                {**item, "member": item.get("member", item.get("path"))}
                for item in members
            ], key=lambda item: item["member"]),
            "identity_scope": "retained recorded wheel/native hashes; candidate binaries were not reopened",
        })
    return result


def recipe_rows(inputs: Inputs, artifacts: list[Json]) -> tuple[list[Json], list[Json]]:
    """Validate existing recipes/payloads and retain their platform-qualified claims."""
    known = {(item["package"], item["profile"]): item for item in artifacts}
    materials, components = [], []
    for packet in RECIPES:
        recipe = inputs.json(f"{packet}/recipe.json")
        # The established collector verifies complete payload files, receipt and hashes.
        verify_collection(inputs.repo / AUDIT / packet / "recipe.json", inputs.repo / AUDIT / packet / "payload", {})
        local_artifacts = {}
        for row in recipe["artifacts"]:
            package = row["package"].lower().replace("_", "-")
            expected = known[(package, row["platform"])]
            if (row["filename"], row["sha256"]) != (expected["filename"], expected["sha256"]):
                raise ValueError(f"recipe artifact mismatch: {packet}:{row['id']}")
            if row["id"] in local_artifacts:
                raise ValueError("duplicate recipe artifact")
            local_artifacts[row["id"]] = expected["id"]
        local_materials = {row["id"]: row for row in recipe["materials"]}
        if len(local_materials) != len(recipe["materials"]):
            raise ValueError("duplicate material")
        used: set[str] = set()
        scopes: dict[str, set[str]] = {name: set() for name in local_materials}
        for component_index, row in enumerate(recipe["components"]):
            if not row["artifact_ids"] or not row["material_ids"]:
                raise ValueError("empty recipe component association")
            ids = [local_artifacts[name] for name in row["artifact_ids"]]
            for material_id in row["material_ids"]:
                if material_id not in local_materials:
                    raise ValueError("unknown material reference")
                scopes[material_id].update(ids)
                used.add(material_id)
            components.append({
                "id": f"{packet}:{row['id']}", "kind": "notice-recipe-component",
                "pointer": f"/components/{component_index}",
                "evidence": f"{AUDIT}/{packet}/recipe.json",
                "artifact_ids": sorted(ids),
                "material_ids": [f"{packet}:{name}" for name in row["material_ids"]],
                "applicability": row["applicability"], "open_actions": row["open_actions"],
                "source_locators": row["evidence_locators"],
                "source_declarations": {
                    key: value for key, value in row.items()
                    if key not in ("id", "artifact_ids", "material_ids", "applicability", "open_actions", "evidence_locators")
                },
                "reviewer_disposition": "pending", "elected_license": None,
            })
        if used != set(local_materials):
            raise ValueError("unassigned recipe material")
        for name, row in local_materials.items():
            path = f"{AUDIT}/{packet}/payload/{row['output']}"
            raw = inputs.raw(path)
            if sha(raw) != row["sha256"] or len(raw) != row["bytes"]:
                raise ValueError("recipe material hash mismatch")
            materials.append({
                "id": f"{packet}:{name}", "path": path, "sha256": row["sha256"],
                "bytes": row["bytes"], "source_member_sha256": row["member_sha256"],
                "source_id": row["source_id"], "source_member": row["member"],
                "selection": row["selection"], "artifact_ids": sorted(scopes[name]),
                "role": "retained notice-recipe material; approved delivery pending",
                "evidence": f"{AUDIT}/{packet}/recipe.json",
            })
    return materials, components


def supplement_rows(inputs: Inputs, artifacts: list[Json]) -> tuple[list[Json], list[Json]]:
    """Index existing bounded supplements without recasting context as incorporation."""
    materials, contexts = [], []
    for packet, (packages, profiles, limitation) in SUPPLEMENTS.items():
        ids = sorted(row["id"] for row in artifacts if row["package"] in packages and row["profile"] in profiles)
        prefix = f"{AUDIT}/{packet}/"
        paths = [path for path in inputs.entries if path.startswith(prefix)]
        material_ids = []
        for path in paths:
            name = path[len(prefix):]
            # JSON/gzip receipts and README are bound as evidence context, not notice text.
            if name == "README.md" or name.endswith((".json", ".json.gz", ".gz")):
                continue
            raw = inputs.raw(path)
            key = f"{packet}:{name}"
            material_ids.append(key)
            materials.append({
                "id": key, "path": path, "sha256": sha(raw), "bytes": len(raw),
                "source_member_sha256": None, "artifact_ids": ids,
                "selection": {"kind": "existing-retained-material"},
                "role": "source/context material; exact purpose and scope in originating packet",
                "evidence": f"{AUDIT}/{packet}/README.md",
            })
        contexts.append({
            "id": packet, "kind": "supplement-investigation-context",
            "artifact_ids": ids, "material_ids": sorted(material_ids),
            "evidence_files": paths,
            "scope": limitation, "incorporation_asserted": False,
            "reviewer_disposition": "pending",
        })
    return materials, contexts


def exception_rows(materials: list[Json], notice_components: list[Json]) -> list[Json]:
    """Retain three separate conditional reviews, never a blanket exemption."""
    by_id = {row["id"]: row for row in materials}
    bison = [row for row in notice_components if row["id"] == "notice-collection:bison-generated-parser-exception"]
    gcc_path = f"{AUDIT}/debian-headers/libstdc++-14-dev/source-notices/debian/copyright"
    gcc = [row for row in materials if row["path"] == gcc_path]
    llvm_paths = {
        f"{AUDIT}/flang-runtime-sources/selected-source-materials/compiler-rt/LICENSE.TXT",
        f"{AUDIT}/flang-runtime-sources/selected-source-materials/flang-rt/LICENSE.TXT",
        f"{AUDIT}/macos-publisher-lineage/notices/openmp-11.1.0-LICENSE.txt",
    }
    llvm_materials = {row["id"] for row in materials if row["path"] in llvm_paths}
    llvm_components = [
        row for row in notice_components
        if "LLVM-exception" in row["source_declarations"].get("license_expression", "")
    ]
    for row in llvm_components:
        llvm_materials.update(row["material_ids"])
    if len(bison) != 1 or len(gcc) != 1 or len(llvm_materials) < 3:
        raise ValueError("required independent exception evidence missing")
    definitions = [
        (
            "BISON-PARSER",
            bison[0]["material_ids"],
            [bison[0]["id"]],
            "GPL-2.0-or-later WITH Bison-exception-2.2 in the retained generated parser skeleton.",
            "Confirm the exception for the actual larger work and delivery form; preserve the original grant/exception and distinguish parser-generator distribution. It does not cover GCC, LLVM or unrelated source.",
        ),
        (
            "GCC-RUNTIME-HEADERS",
            [gcc[0]["id"]],
            [],
            "The retained GCC source-package copyright includes Runtime Library Exception 3.1; individual header notices and eligible-compilation conditions still need review.",
            "Assess the exact file grants, eligible compilation and actual incorporated material; correlated Debian header versions do not establish historical installed-byte equality or satisfaction of exception conditions.",
        ),
        (
            "LLVM-EMBEDDED-OBJECTS",
            sorted(llvm_materials),
            [row["id"] for row in llvm_components],
            "Source-specific Apache-2.0 WITH LLVM-exception texts and compiler-builtins conjunctions remain distinct.",
            "Assess each retained source grant and the conditional embedded-object provisions for its actual integration. Preserve conjunctive and file-specific terms; this is not a compiler-wide exemption.",
        ),
    ]
    result = []
    for identity, ids, component_ids, declaration, action in definitions:
        result.append({
            "id": identity, "source_declaration": declaration,
            "material_bindings": [
                {"id": name, "path": by_id[name]["path"], "sha256": by_id[name]["sha256"]}
                for name in ids
            ],
            "notice_component_ids": component_ids,
            "review_action": action, "exception_applicability": "pending",
            "satisfied": False, "elected_license": None,
        })
    return result


def build_matrix(inputs: Inputs, only_package: str | None = None) -> Json:
    """Construct complete pointer coverage first, then optionally select a canary view."""
    inputs.recheck()
    index = inputs.json("incorporation-index.json")
    actual_index = build_index(inputs.repo / AUDIT / "incorporation")
    if index != actual_index:
        raise ValueError("incorporation index differs from complete current ledger inventory")
    artifacts, components, contexts = [], [], []
    for indexed in index["ledger_records"]:
        ledger = "incorporation/" + indexed["file"]
        record = inputs.json(ledger)
        local_artifacts = artifact_rows(record, indexed["package"], ledger, inputs)
        artifacts.extend(local_artifacts)
        rows = component_rows(record, ledger)
        for row in rows:
            row["artifact_ids"] = sorted(item["id"] for item in local_artifacts)
            row["association_meaning"] = "investigation scope; use retained target/selection limits, not proof of incorporation"
            # Pillow's map identifies source archive keys rather than embedding notices.
            source_key = row["source_declarations"].get("source")
            if source_key in record.get("source_archives", {}):
                row["source_hashes"].extend(hashes(record["source_archives"][source_key], f"/source_archives/{source_key}"))
        components.extend(rows)
        contexts.append({
            "id": ledger, "kind": "ledger-context",
            "artifact_ids": sorted(row["id"] for row in local_artifacts),
            "source_fields": [f"{AUDIT}/{ledger}#/{key}" for key in CONTEXT_FIELDS if key in record],
            "reason": "Compiler/header/SDK/generator/exclusion limits remain authoritative at these exact bound fields.",
        })
    expected = {(package, profile) for package, profiles in EXPECTED.values() for profile in profiles}
    validate_artifacts(artifacts, expected)
    materials, recipe_components = recipe_rows(inputs, artifacts)
    validate_declared_selectors(components, recipe_components)
    supplements, supplement_contexts = supplement_rows(inputs, artifacts)
    materials.extend(supplements)
    exceptions = exception_rows(materials, recipe_components)
    for row in components:
        row["material_byte_joins"] = join_materials(row, materials)
        row["declared_notice_links"] = declared_component_links(row, recipe_components)
        row["material_binding_status"] = (
            "retained-byte-or-selector-evidence; semantic/applicability review pending"
            if row["material_byte_joins"] or row["declared_notice_links"]
            else "unresolved-no-direct-byte-or-exact-selector-join"
        )
    acquisition = inputs.json("custom-acquisition-contract/manifest.json")
    requests = [row for row in acquisition["artifacts"] if row["distribution"] == "requests"]
    if len(requests) != 1:
        raise ValueError("custom Requests boundary missing or ambiguous")
    for row in acquisition["artifacts"]:
        if row["distribution"] == "requests":
            continue
        matches = [item for item in artifacts if item["package"] == row["distribution"] and item["profile"] in row["profiles"]]
        if len(matches) != len(row["profiles"]) or any(
            (item["filename"], item["sha256"]) != (row["filename"], row["sha256"]) for item in matches
        ):
            raise ValueError("custom acquisition/native artifact disagreement")
    all_components = [row["id"] for row in components]
    if len(all_components) != len(set(all_components)):
        raise ValueError("duplicate component pointer")
    if only_package is not None:
        if only_package not in {row["package"] for row in artifacts}:
            raise ValueError("unknown or empty canary selection")
        artifacts = [row for row in artifacts if row["package"] == only_package]
        ids = {row["id"] for row in artifacts}
        components = [row for row in components if ids.intersection(row["artifact_ids"])]
        recipe_components = [row for row in recipe_components if ids.intersection(row["artifact_ids"])]
        materials = [row for row in materials if ids.intersection(row["artifact_ids"])]
        contexts = [row for row in contexts if ids.intersection(row["artifact_ids"])]
        supplement_contexts = [row for row in supplement_contexts if ids.intersection(row["artifact_ids"])]
    inputs.recheck()
    return {
        "schema_version": 1, "issue": 1462, "status": "draft-review-matrix",
        "source_revision": SOURCE_COMMIT, "input_bindings_sha256": sha(inputs.binding_bytes),
        "generator_sha256": sha(Path(__file__).read_bytes()),
        "approval": "pending", "elected_licenses": None, "legal_clearance": False,
        "incorporation_complete": False, "release_accompaniment_complete": False,
        "view": {"canary_package": only_package, "full_inventory_validated_before_selection": True},
        "coverage": {
            "packages": len({row["package"] for row in artifacts}),
            "native_artifact_profiles": len(artifacts),
            "native_members": sum(len(row["native_members"]) for row in artifacts),
            "ledger_component_records": len(components),
            "full_component_pointer_set": all_components,
            "component_byte_join_unresolved": sum(not row["material_byte_joins"] for row in components),
            "component_binding_unresolved": sum(not row["material_byte_joins"] and not row["declared_notice_links"] for row in components),
            "notice_recipe_components": len(recipe_components), "materials": len(materials),
        },
        "artifacts": sorted(artifacts, key=lambda row: row["id"]),
        "components": components, "notice_components": recipe_components,
        "materials": sorted(materials, key=lambda row: row["id"]),
        "evidence_contexts": contexts + supplement_contexts,
        "exception_reviews": exceptions,
        "release_decisions": [
            {
                "id": "DELIVERY-MATERIALS", "status": "pending",
                "action": "Approve actual accompanying material placement, licence texts, attributions, modification summaries and any source-delivery requirements for the selected release artifacts.",
                "evidence": f"{AUDIT}/notice-review/technical-obligation-inventory.md",
            },
            {
                "id": "FREETYPE", "status": "pending",
                "action": "Disposition the retained FTL/GPL alternatives and file-specific exceptions; if the FTL route is chosen, review its acknowledgment and other conditions against actual delivery.",
                "notice_component_ids": [
                    row["id"] for row in recipe_components
                    if "freetype" in row["id"].lower()
                ],
            },
            {
                "id": "QHULL", "status": "pending",
                "action": "Review the retained modifications/overlay and applicable attribution, modification marking and source-availability conditions for actual delivery.",
                "notice_component_ids": [
                    row["id"] for row in recipe_components if "qhull" in row["id"].lower()
                ],
            },
            {
                "id": "SOURCE-SELECTION", "status": "pending",
                "action": "Resolve or explicitly disposition missing historical invocation, generated code, compiler/SDK/CPython headers, source patches and final static-source selection. Missing linker maps alone do not establish incompatibility or inability to rebuild.",
                "evidence": f"{AUDIT}/completeness-ledger.json",
            },
            {
                "id": "RELEASE-AUTHORIZATION", "status": "pending",
                "action": "The acquisition route is selected, but URLs, publisher identity, trust anchor, approved artifacts/materials and release authorization remain unfinished; this draft is not installable.",
                "evidence": f"{AUDIT}/custom-acquisition-contract/manifest.json",
            },
        ],
        "delivery_boundary": {
            "selected_plan": "separate project-hosted hash-pinned downloads",
            "evidence": f"{AUDIT}/custom-acquisition-plan.md",
            "native_matrix_is_complete_python_profile": False,
            "out_of_native_scope": [{
                "package": "requests", "filename": requests[0]["filename"],
                "sha256": requests[0]["sha256"], "profiles": requests[0]["profiles"],
                "evidence": f"{AUDIT}/custom-acquisition-contract/manifest.json#/artifacts/0",
                "status": "pure-Python custom artifact; source/notice/release review remains separate",
            }],
            "release_install_specification": "pending; draft contract is non-installable",
            "historical_packet_route_wording": "Preserved; the current owner-selected plan supersedes older undecided-route wording.",
        },
        "open_requirements": inputs.requirements(),
        "requirements_field_binding": inputs.binding["field_bindings"][0],
        "limits": [
            "Coverage counts known investigation records, not exhaustive binary-source or licence closure.",
            "Each component keeps the source declaration, exact pointer and target roles; host tools and excluded crates are not promoted to target code.",
            "Historical audit proposals such as selected_route are preserved as source declarations, not adopted as distributor elections.",
            "A byte join shows equal retained material within artifact investigation scope, not semantic equivalence or an applicability decision.",
            "Supplement scope is navigational and conditional; its original receipt and limits remain authoritative.",
            "Candidate wheels, source archives and historical runs were not executed, rebuilt or re-acquired.",
            "Customer-provided Python/OS does not remove incorporated headers, templates, generated code or compiler/runtime material from review.",
            "No source delivery, change summary, acknowledgment, approved notice placement or exception condition is deemed fulfilled by this matrix.",
        ],
    }


def report(result: Json) -> str:
    """Render a short navigation matrix rather than a new licence determination."""
    counts = result["coverage"]
    lines = [
        "# Component and retained-material review matrix",
        "",
        "Draft for #1462. No licence election, legal clearance or approved release accompaniment.",
        f"Bound to source revision `{SOURCE_COMMIT}`. This view covers {counts['packages']} native packages, "
        f"{counts['native_artifact_profiles']} artifact profiles and {counts['ledger_component_records']} ledger components.",
        "The complete machine-readable rows are indexed by `matrix.json` in bounded plain JSON shards; exact notice/source bytes remain in their original packets.",
        "",
        "| Package | Profiles | Native members | Ledger components | No direct byte/selector join |",
        "|---|---:|---:|---:|---:|",
    ]
    for package in sorted({row["package"] for row in result["artifacts"]}):
        artifacts = [row for row in result["artifacts"] if row["package"] == package]
        ids = {row["id"] for row in artifacts}
        components = [row for row in result["components"] if ids.intersection(row["artifact_ids"])]
        lines.append(
            f"| {package} | {len(artifacts)} | {sum(len(row['native_members']) for row in artifacts)} | "
            f"{len(components)} | {sum(not row['material_byte_joins'] and not row['declared_notice_links'] for row in components)} |"
        )
    lines.extend([
        "",
        "A missing direct join is an explicit review item, not a finding that the upstream package omitted a required notice. "
        "An exact retained recipe selector or byte join does not close applicability, final incorporation or delivery obligations.",
        "",
        "The current acquisition plan is separate project-hosted, hash-pinned downloads. Custom Requests is recorded "
        "outside the native inventory; this is not a complete notice matrix for every Python dependency. "
        "Historical packets retain their earlier route wording.",
        "",
        "Review still needs the actual release's material placement, applicable source delivery and modification summaries, "
        "FreeType acknowledgment/alternative conditions, Qhull modification and source-availability conditions, and all "
        "source-specific copyright, attribution, disclaimer and notice requirements. Retained alternatives are unelected.",
        "",
        "Bison parser-skeleton, GCC runtime/header and LLVM embedded-object exceptions require separate component-specific "
        "condition checks. No compiler name or blanket exception clears unrelated source. Compiler/CPython/SDK headers, "
        "generated source, host tools, static archives and unresolved historical selection remain in the linked evidence.",
        "",
        "| Exception review | Retained material bindings | Applicability |",
        "|---|---:|---|",
        *[
            f"| {row['id']} | {len(row['material_bindings'])} | Pending source-specific review |"
            for row in result["exception_reviews"]
        ],
        "",
        "Ryu's new packet retains SciPy's publisher/import Boost declaration and the recovered full Apache alternative; "
        "that source evidence is not a new distributor election or proof of historical binary consumption.",
        "",
        "All original completeness requirements and all reviewer dispositions remain open/pending.",
    ])
    return "\n".join(lines) + "\n"


def matrix_shards(result: Json, max_bytes: int = 1024 * 1024) -> dict[str, bytes]:
    """Retain plain JSON fields in bounded shards without changing logical content."""
    files: dict[str, bytes] = {}
    fields: Json = {}
    for key, value in sorted(result.items()):
        if not re.fullmatch("[a-z][a-z0-9_]*", key):
            raise ValueError("noncanonical matrix field")
        if not isinstance(value, list):
            fields[key] = {"inline": value}
            continue
        groups: list[list[Any]] = []
        group: list[Any] = []
        for row in value:
            if len(json_bytes({"rows": [row]})) > max_bytes:
                raise ValueError(f"individual matrix row exceeds shard bound: {key}")
            if group and len(json_bytes({"rows": group + [row]})) > max_bytes:
                groups.append(group)
                group = []
            group.append(row)
        if group:
            groups.append(group)
        descriptors = []
        for number, rows in enumerate(groups, 1):
            name = f"shards/{key}-{number:04d}.json"
            raw = json_bytes({"rows": rows})
            files[name] = raw
            descriptors.append({"path": name, "sha256": sha(raw), "bytes": len(raw), "rows": len(rows)})
        fields[key] = {"rows": len(value), "shards": descriptors}
    index = {
        "schema_version": 1, "encoding": "component-material-matrix-json-shards-v1",
        "logical_matrix_sha256": sha(json_bytes(result)), "fields": fields,
    }
    files["matrix.json"] = json_bytes(index)
    if len(files["matrix.json"]) > 1024 * 1024:
        raise ValueError("matrix index exceeds shard bound")
    return files


def read_packet_matrix(output: Path) -> Json:
    """Reconstruct exact logical data, refusing missing, repeated or altered shards."""
    safe_path(output / "matrix.json")
    index = read_json((output / "matrix.json").read_bytes())
    if index.get("encoding") != "component-material-matrix-json-shards-v1":
        raise ValueError("unsupported matrix encoding")
    result: Json = {}
    seen: set[str] = set()
    for key, field in index["fields"].items():
        if not re.fullmatch("[a-z][a-z0-9_]*", key):
            raise ValueError("noncanonical matrix field")
        if set(field) == {"inline"}:
            result[key] = field["inline"]
            continue
        if set(field) != {"rows", "shards"}:
            raise ValueError("ambiguous matrix field encoding")
        rows = []
        for number, descriptor in enumerate(field["shards"], 1):
            name = descriptor["path"]
            relative_path(name)
            if name in seen or name != f"shards/{key}-{number:04d}.json":
                raise ValueError("duplicate or noncanonical shard path")
            seen.add(name)
            payload = read_json(bound_file(output, name, descriptor))
            if set(payload) != {"rows"} or not isinstance(payload["rows"], list):
                raise ValueError("invalid shard payload")
            if len(payload["rows"]) != descriptor["rows"]:
                raise ValueError("shard row count differs")
            rows.extend(payload["rows"])
        if len(rows) != field["rows"]:
            raise ValueError("matrix field row count differs")
        result[key] = rows
    if sha(json_bytes(result)) != index["logical_matrix_sha256"]:
        raise ValueError("logical matrix hash differs")
    return result


def packet_files(result: Json) -> dict[str, bytes]:
    """Compute deterministic output files and their binding receipt."""
    files = matrix_shards(result)
    files["MATRIX.md"] = report(result).encode()
    receipt = {
        "schema_version": 1, "issue": 1462, "approval": "pending",
        "input_bindings_sha256": result["input_bindings_sha256"],
        "generator_sha256": result["generator_sha256"],
        "files": {name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in files.items()},
        "candidate_executed": False, "source_acquisition_replayed": False,
        "all_bound_inputs_rechecked": True,
    }
    files["receipt.json"] = json_bytes(receipt)
    return files


def write_packet(output: Path, result: Json) -> None:
    """Write only a new owned output directory after all source verification."""
    safe_path(output)
    if output.exists():
        raise FileExistsError(output)
    files = packet_files(result)
    output.mkdir(parents=True)
    for name, raw in files.items():
        (output / name).parent.mkdir(parents=True, exist_ok=True)
        (output / name).write_bytes(raw)


def verify_packet(output: Path, result: Json) -> None:
    """Compare the entire packet with fresh derivation, not its mutable self-receipt."""
    safe_path(output)
    expected = packet_files(result)
    found = set()
    for path in output.rglob("*"):
        safe_path(path)
        if path.is_file():
            found.add(path.relative_to(output).as_posix())
    if found != set(expected):
        raise ValueError("packet file inventory differs")
    for name, raw in expected.items():
        if (output / name).read_bytes() != raw:
            raise ValueError(f"packet differs from bound derivation: {name}")


def output_scope(repo: Path, output: Path) -> None:
    """Keep CLI writes in owned scratch or the new matrix packet, never prior evidence."""
    safe_path(output)
    try:
        relative = output.absolute().relative_to(repo.absolute()).as_posix()
    except ValueError as error:
        raise ValueError("output scope must be inside the owned repository") from error
    relative_path(relative)
    if not (
        relative.startswith("tmp/")
        or relative.startswith(f"{AUDIT}/component-material-matrix/")
    ):
        raise ValueError("output scope must be owned tmp or the new component-material-matrix packet")


def main() -> None:
    """Capture immutable source bindings or generate a new passive matrix."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("capture", "build", "verify"))
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--bindings", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--package")
    args = parser.parse_args()
    output_scope(args.repo, args.output)
    if args.operation != "verify" and args.output.exists():
        raise FileExistsError(args.output)
    if args.operation == "capture":
        result = capture_inputs(args.repo)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(json_bytes(result))
        print(f"Captured {len(result['files'])} immutable input bindings")
    else:
        if args.bindings is None:
            parser.error("--bindings required")
        result = build_matrix(Inputs(args.repo, args.bindings), args.package)
        if args.operation == "verify":
            verify_packet(args.output, result)
        else:
            write_packet(args.output, result)
        print(json.dumps({key: value for key, value in result["coverage"].items() if key != "full_component_pointer_set"}, sort_keys=True))


if __name__ == "__main__":
    main()
