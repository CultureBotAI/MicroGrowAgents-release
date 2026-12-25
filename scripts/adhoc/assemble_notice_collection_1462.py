"""Assemble/verify exact draft notice bytes from pinned archives for #1462 (2026-10-19).

Inputs: a committed recipe and locally retained source/wheel files. Outputs: a new
notice directory and deterministic receipt. No archive code is executed or installed.
Integrity success is not licensing approval or a complete incorporation audit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

Json = dict[str, Any]
MAX_MEMBER_BYTES = 16 * 1024 * 1024


def digest(raw: bytes) -> str:
    """Return the SHA256 identity of exact bytes."""
    return hashlib.sha256(raw).hexdigest()


def file_digest(path: Path) -> str:
    """Hash a local regular file without following symlinks in its path."""
    safe_path(path)
    if not path.is_file():
        raise ValueError(f"not a regular file: {path}")
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def safe_path(path: Path) -> None:
    """Reject filesystem symlinks, including ancestors."""
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError(f"symlink path refused: {path}")


def relative(value: Any) -> str:
    """Require a canonical, safe POSIX relative path."""
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError(f"invalid relative path: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or str(path) != value or any(p in (".", "..") for p in path.parts) or value == ".":
        raise ValueError(f"unsafe relative path: {value!r}")
    return value


def indexed(items: Any, name: str) -> dict[str, Json]:
    """Index a nonempty record list and reject duplicate or missing identifiers."""
    if not isinstance(items, list) or not items:
        raise ValueError(f"{name} must be a nonempty list")
    result: dict[str, Json] = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            raise ValueError(f"invalid {name} record")
        if item["id"] in result:
            raise ValueError(f"duplicate {name} id: {item['id']}")
        result[item["id"]] = item
    return result


def valid_hash(value: Any) -> None:
    """Require a lowercase SHA256 digest."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("invalid SHA256")


def read_recipe(path: Path) -> Json:
    """Validate draft status, selected artifacts, materials and component joins."""
    safe_path(path)
    recipe: Json = json.loads(path.read_bytes())
    if not isinstance(recipe, dict) or any(recipe.get(k) != v for k, v in {
        "schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending",
        "delivery_route": "undecided", "incorporation_complete": False,
    }.items()):
        raise ValueError("recipe must remain a pending draft, not a release approval")
    artifacts = indexed(recipe.get("artifacts"), "artifacts")
    sources = indexed(recipe.get("sources"), "sources")
    materials = indexed(recipe.get("materials"), "materials")
    components = indexed(recipe.get("components"), "components")
    for item in [*artifacts.values(), *sources.values()]:
        filename = relative(item.get("filename"))
        if "/" in filename:
            raise ValueError("filename must be a basename")
        valid_hash(item.get("sha256"))
    for item in artifacts.values():
        if any(not isinstance(item.get(k), str) or not item[k] for k in ("package", "version", "platform")):
            raise ValueError("artifact package/version/platform required")
    for item in sources.values():
        if item.get("kind") not in ("file", "tar", "zip"):
            raise ValueError("unknown source kind")
    outputs: set[str] = {"receipt.json"}
    for item in materials.values():
        output = relative(item.get("output"))
        if any(output == old or output.startswith(old + "/") or old.startswith(output + "/") for old in outputs):
            raise ValueError("duplicate or overlapping material output")
        outputs.add(output)
        if item.get("source_id") not in sources:
            raise ValueError("unknown source reference")
        source = sources[item["source_id"]]
        if source["kind"] == "file":
            if item.get("member") is not None:
                raise ValueError("plain file cannot name an archive member")
        else:
            relative(item.get("member"))
        valid_hash(item.get("member_sha256"))
        valid_hash(item.get("sha256"))
        if type(item.get("bytes")) is not int or not 0 < item["bytes"] <= MAX_MEMBER_BYTES:
            raise ValueError("invalid material byte count")
        selection = item.get("selection")
        if not isinstance(selection, dict) or selection.get("kind") not in ("whole", "lines"):
            raise ValueError("invalid selection")
        if selection["kind"] == "lines" and (
            type(selection.get("start")) is not int or type(selection.get("end")) is not int
            or not 1 <= selection["start"] <= selection["end"]
        ):
            raise ValueError("invalid line range")
    covered_artifacts: set[str] = set()
    covered_materials: set[str] = set()
    for item in components.values():
        for key, records, covered in (("artifact_ids", artifacts, covered_artifacts), ("material_ids", materials, covered_materials)):
            refs = item.get(key)
            if not isinstance(refs, list) or not refs or any(not isinstance(r, str) or r not in records for r in refs) or len(refs) != len(set(refs)):
                raise ValueError(f"invalid {key} component reference")
            covered.update(refs)
        if not item.get("evidence_locators") or not item.get("applicability") or not isinstance(item.get("open_actions"), list):
            raise ValueError("component evidence, applicability and open actions required")
    if covered_artifacts != set(artifacts) or covered_materials != set(materials):
        raise ValueError("unbound artifact or material")
    if {m["source_id"] for m in materials.values()} != set(sources):
        raise ValueError("unused source")
    return recipe


def read_member(path: Path, source: Json, material: Json) -> bytes:
    """Read one regular archive member, rejecting ambiguous names and links."""
    if source["kind"] == "file":
        if path.stat().st_size > MAX_MEMBER_BYTES:
            raise ValueError("source member exceeds size limit")
        return path.read_bytes()
    name = material["member"]
    if source["kind"] == "tar":
        with tarfile.open(path) as archive:
            matches = [m for m in archive.getmembers() if m.name == name]
            if len(matches) != 1 or not matches[0].isfile() or matches[0].size > MAX_MEMBER_BYTES:
                raise ValueError(f"missing, ambiguous or unsafe tar member: {name}")
            stream = archive.extractfile(matches[0])
            if stream is None:
                raise ValueError(f"unreadable member: {name}")
            with stream:
                return stream.read(MAX_MEMBER_BYTES + 1)
    with zipfile.ZipFile(path) as archive:
        matches_zip = [m for m in archive.infolist() if m.filename == name]
        if len(matches_zip) != 1 or matches_zip[0].is_dir() or stat.S_ISLNK(matches_zip[0].external_attr >> 16) or matches_zip[0].file_size > MAX_MEMBER_BYTES:
            raise ValueError(f"missing, ambiguous or unsafe zip member: {name}")
        with archive.open(matches_zip[0]) as stream:
            return stream.read(MAX_MEMBER_BYTES + 1)


def receipt(recipe_path: Path, recipe: Json) -> Json:
    """Bind portable material joins and draft limits to the exact recipe and helper."""
    return {
        "schema": "mga-draft-notice-collection-v1", "status": "draft", "approval": "pending",
        "recipe_sha256": file_digest(recipe_path), "helper_sha256": file_digest(Path(__file__)),
        "incorporation_complete": False, "delivery_route": "undecided",
        "verification_scope": "retained bytes and bindings; no legal approval or source acquisition replay",
        **{key: recipe[key] for key in ("artifacts", "sources", "materials", "components")},
    }


def check_file(path: Path, record: Json) -> None:
    """Check the expected basename and SHA256 without executing the file."""
    if path.name != record["filename"]:
        raise ValueError(f"filename mismatch: {record['id']}")
    if file_digest(path) != record["sha256"]:
        raise ValueError(f"file hash mismatch: {record['id']}")


def assemble(recipe_path: Path, output: Path, inputs: dict[str, Path]) -> Json:
    """Preflight all sources/materials, then write a new draft notice collection."""
    safe_path(output)
    if output.exists():
        raise FileExistsError(output)
    recipe = read_recipe(recipe_path)
    sources = indexed(recipe["sources"], "sources")
    if set(inputs) != set(sources):
        raise ValueError("input IDs must match all recipe sources exactly")
    for key, source in sources.items():
        check_file(inputs[key], source)
    payload: dict[str, bytes] = {}
    for material in recipe["materials"]:
        key = material["source_id"]
        raw = read_member(inputs[key], sources[key], material)
        if len(raw) > MAX_MEMBER_BYTES or digest(raw) != material["member_sha256"]:
            raise ValueError(f"member hash/size mismatch: {material['id']}")
        selection = material["selection"]
        if selection["kind"] == "lines":
            lines = raw.splitlines(keepends=True)
            if selection["end"] > len(lines):
                raise ValueError(f"line range exceeds member: {material['id']}")
            raw = b"".join(lines[selection["start"] - 1:selection["end"]])
        if len(raw) != material["bytes"] or digest(raw) != material["sha256"]:
            raise ValueError(f"selected material hash/size mismatch: {material['id']}")
        payload[material["output"]] = raw
    # Catch source changes during extraction before writing any destination.
    for key, source in sources.items():
        check_file(inputs[key], source)
    record = receipt(recipe_path, recipe)
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in payload.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    with (output / "receipt.json").open("x") as stream:
        stream.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return record


def verify(recipe_path: Path, output: Path, artifacts: dict[str, Path]) -> Json:
    """Verify draft integrity; optionally recheck supplied selected wheel identities."""
    safe_path(output)
    recipe = read_recipe(recipe_path)
    expected = receipt(recipe_path, recipe)
    paths = list(output.rglob("*"))
    for path in paths:
        safe_path(path)
        if not path.is_file() and not path.is_dir():
            raise ValueError(f"nonregular output: {path}")
    actual_files = {p.relative_to(output).as_posix() for p in paths if p.is_file()}
    expected_files = {m["output"] for m in recipe["materials"]} | {"receipt.json"}
    if actual_files != expected_files:
        raise ValueError("missing or unlisted payload files")
    if json.loads((output / "receipt.json").read_bytes()) != expected:
        raise ValueError("receipt binding mismatch")
    for material in recipe["materials"]:
        path = output / material["output"]
        if path.stat().st_size != material["bytes"] or file_digest(path) != material["sha256"]:
            raise ValueError(f"material hash/size mismatch: {material['id']}")
    known = indexed(recipe["artifacts"], "artifacts")
    if not set(artifacts) <= set(known):
        raise ValueError("unknown artifact ID")
    for key, path in artifacts.items():
        check_file(path, known[key])
    return {"status": "draft-integrity-verified", "approval": "pending", "material_count": len(recipe["materials"]), "artifact_identities_rechecked": sorted(artifacts), "source_acquisition_replayed": False}


def mappings(values: list[str]) -> dict[str, Path]:
    """Parse repeated ID=PATH arguments without allowing duplicates."""
    result: dict[str, Path] = {}
    for value in values:
        key, sep, path = value.partition("=")
        if not key or not sep or not path or key in result:
            raise ValueError("expected unique ID=PATH argument")
        result[key] = Path(path)
    return result


def main() -> int:
    """Expose passive assembly and offline draft verification."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("assemble", "verify"))
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--input", action="append", default=[])
    parser.add_argument("--artifact", action="append", default=[])
    args = parser.parse_args()
    try:
        if args.operation == "assemble":
            if args.artifact:
                raise ValueError("--artifact is for verification")
            assemble(args.recipe, args.output, mappings(args.input))
            result = verify(args.recipe, args.output, {})
        else:
            if args.input:
                raise ValueError("--input is for assembly")
            result = verify(args.recipe, args.output, mappings(args.artifact))
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Notice collection refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
