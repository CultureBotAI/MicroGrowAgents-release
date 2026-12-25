#!/usr/bin/env python3
"""Stage exact selected deposit bytes; inputs: candidate/source map; outputs: local stage/receipts.

Issues #1411, #1413 and #1414, 2026-10-13. No scientific execution, source updates, or publication.
Source mappings and candidate identities stay fixed across explicit resumable batches.
Archives are deterministic uncompressed POSIX tar files containing only selected payloads.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tarfile
from typing import IO, Any, BinaryIO
from uuid import uuid4

from microgrowagents.utils import directory_publication
from microgrowagents.utils.directory_publication import rename_exclusively


DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
WRITE_FLAGS = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
OWNER = ".deposit-binding.json"
SCRATCH = ".deposit-scratch"
METADATA_LIMIT = 2 * 1024 * 1024
CHUNK = 1024 * 1024
PRESERVED = ("st_mode", "st_ino", "st_dev", "st_nlink", "st_uid", "st_gid", "st_size",
             "st_mtime_ns", "st_ctime_ns")


def _fields(value: os.stat_result) -> dict[str, int]:
    return {name: getattr(value, name) for name in PRESERVED}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _relative(value: Any) -> PurePosixPath:
    _require(isinstance(value, str), "Relative path must be text")
    path = PurePosixPath(value)
    _require(bool(path.parts) and not path.is_absolute() and ".." not in path.parts
             and "\\" not in value and str(path) == value, "Unsafe relative path")
    return path


def _absolute(value: str | Path) -> Path:
    path = Path(value)
    _require(path.is_absolute() and ".." not in path.parts, "An absolute path without traversal is required")
    return path


def _directories(path: Path, handles: ExitStack, *, create: bool = False) -> int:
    path = _absolute(path)
    current = os.open(path.anchor, DIRECTORY_FLAGS)
    try:
        for part in path.parts[1:]:
            try:
                child = os.open(part, DIRECTORY_FLAGS, dir_fd=current)
            except FileNotFoundError:
                if not create:
                    raise
                try:
                    os.mkdir(part, 0o700, dir_fd=current)
                except FileExistsError:
                    pass
                child = os.open(part, DIRECTORY_FLAGS, dir_fd=current)
            os.close(current)
            current = child
    except OSError:
        os.close(current)
        raise
    handles.callback(os.close, current)
    return current


def _canonical(path: Path, descriptor: int) -> None:
    with ExitStack() as handles:
        current = os.fstat(_directories(path, handles))
        bound = os.fstat(descriptor)
        _require((current.st_dev, current.st_ino) == (bound.st_dev, bound.st_ino),
                 "Directory identity changed during operation")


def _regular(parent: int, name: str, handles: ExitStack) -> BinaryIO:
    descriptor = os.open(name, READ_FLAGS, dir_fd=parent)
    stream = handles.enter_context(os.fdopen(descriptor, "rb"))
    _require(stat.S_ISREG(os.fstat(descriptor).st_mode), "Expected a regular file")
    return stream


def _hash(stream: IO[bytes], size: int) -> str:
    stream.seek(0)
    digest, total = hashlib.sha256(), 0
    while True:
        chunk = stream.read(min(CHUNK, size + 1 - total))
        if not chunk:
            break
        digest.update(chunk)
        total += len(chunk)
        _require(total <= size, "File size exceeds recorded identity")
    _require(total == size, "File size differs from recorded identity")
    return digest.hexdigest()


def _verify_open(stream: BinaryIO, parent: int, name: str, pin: dict[str, Any]) -> dict[str, Any]:
    before = os.fstat(stream.fileno())
    _require(stat.S_ISREG(before.st_mode) and before.st_size == pin["size_bytes"],
             "File type or size differs from recorded identity")
    digest = _hash(stream, pin["size_bytes"])
    _require(digest == pin["sha256"], "File hash differs from recorded identity")
    after = os.fstat(stream.fileno())
    current = os.stat(name, dir_fd=parent, follow_symlinks=False)
    _require(_fields(before) == _fields(after) == _fields(current),
             "File identity or metadata changed while verifying")
    return {"sha256": digest, "size_bytes": before.st_size, "metadata": _fields(after)}


def _observe(path: Path, pin: dict[str, Any]) -> dict[str, Any]:
    with ExitStack() as handles:
        parent = _directories(path.parent, handles)
        stream = _regular(parent, path.name, handles)
        observed = _verify_open(stream, parent, path.name, pin)
        _canonical(path.parent, parent)
        return observed


def _metadata(path: Path) -> bytes:
    with ExitStack() as handles:
        parent = _directories(path.parent, handles)
        stream = _regular(parent, path.name, handles)
        before = os.fstat(stream.fileno())
        _require(before.st_size <= METADATA_LIMIT, "Metadata file exceeds size bound")
        content = stream.read(METADATA_LIMIT + 1)
        _require(len(content) == before.st_size, "Metadata changed while reading")
        current = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        _require(_fields(before) == _fields(os.fstat(stream.fileno())) == _fields(current),
                 "Metadata identity changed while reading")
        _canonical(path.parent, parent)
        return content


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        _require(key not in result, "Duplicate JSON mapping key")
        result[key] = value
    return result


def _json(content: bytes) -> Any:
    return json.loads(content, object_pairs_hook=_unique_pairs)


def _code_hashes() -> dict[str, str]:
    return {
        "helper_sha256": hashlib.sha256(_metadata(Path(__file__).absolute())).hexdigest(),
        "publication_helper_sha256": hashlib.sha256(
            _metadata(Path(directory_publication.__file__).absolute())
        ).hexdigest(),
    }


# Schema 2 (candidates from 2026-11-16 on) adds record-level fields; the member fields read here
# (repository_path, deposit_path, sha256, size_bytes), totals and excluded_originals are unchanged.
CANDIDATE_SCHEMAS = frozenset({1, 2})

def _inputs(candidate: Path, source_map: Path, code_commit: str) -> tuple[dict, dict, dict]:
    _require(re.fullmatch(r"[0-9a-f]{40}", code_commit) is not None, "Code commit must be a full SHA1")
    candidate_bytes, map_bytes = _metadata(candidate), _metadata(source_map)
    spec, mapping = _json(candidate_bytes), _json(map_bytes)
    _require(isinstance(spec, dict) and type(spec.get("schema_version")) is int
             and spec["schema_version"] in CANDIDATE_SCHEMAS, "Invalid candidate schema")
    _require(isinstance(spec.get("candidate_id"), str) and bool(spec["candidate_id"]), "Missing candidate ID")
    _require(re.fullmatch(r"[0-9a-f]{40}", spec.get("source_commit", "")) is not None,
             "Invalid candidate source commit")
    _require(isinstance(spec.get("payload_items"), list) and bool(spec["payload_items"]), "Empty candidate")
    items = {}
    excluded = {row["repository_path"] for row in spec.get("excluded_originals", [])}
    for item in spec["payload_items"]:
        _require(isinstance(item, dict), "Invalid candidate item")
        name = str(_relative(item.get("repository_path")))
        deposit = str(_relative(item.get("deposit_path")))
        _require(deposit == "repository_files/" + name, "Candidate destination differs from explicit layout")
        _require(name not in items and name not in excluded, "Duplicate or excluded candidate member")
        _require(isinstance(item.get("sha256"), str)
                 and re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is not None, "Invalid candidate hash")
        _require(type(item.get("size_bytes")) is int and item["size_bytes"] >= 0, "Invalid candidate size")
        items[name] = item
    paths = {PurePosixPath(name) for name in items}
    _require(not any(parent in paths for path in paths for parent in path.parents), "Conflicting candidate paths")
    _require(spec.get("totals") == {"file_count": len(items),
                                   "uncompressed_size_bytes": sum(item["size_bytes"] for item in items.values())},
             "Candidate totals do not match full inventory")
    digest = hashlib.sha256(candidate_bytes).hexdigest()
    _require(isinstance(mapping, dict) and mapping.get("schema_version") == 1
             and mapping.get("candidate_sha256") == digest, "Source map candidate binding mismatch")
    files = mapping.get("files")
    _require(isinstance(files, dict) and files.keys() == items.keys(), "Source map must name the full candidate")
    for entry in files.values():
        _require(isinstance(entry, dict), "Invalid source mapping")
        _absolute(entry["root"])
        _relative(entry.get("relative_path"))
        revision = entry.get("source_commit")
        _require(revision is None or (isinstance(revision, str)
                 and re.fullmatch(r"[0-9a-f]{40}", revision) is not None), "Invalid source commit")
        _require(isinstance(entry.get("ownership_evidence"), str) and bool(entry["ownership_evidence"]),
                 "Source mapping requires ownership evidence")
    binding = {"candidate_sha256": digest, "source_map_sha256": hashlib.sha256(map_bytes).hexdigest(),
               "candidate_id": spec["candidate_id"], "candidate_source_commit": spec["source_commit"],
               **_code_hashes()}
    return items, files, binding


def _absent(path: Path) -> None:
    with ExitStack() as handles:
        parent = _directories(path.parent, handles)
        try:
            os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise FileExistsError(f"Refusing existing destination: {path}")


def _new_json(path: Path, value: dict) -> None:
    content = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with ExitStack() as handles:
        parent = _directories(path.parent, handles)
        descriptor = os.open(path.name, WRITE_FLAGS, 0o600, dir_fd=parent)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        _observe(path, {"sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content)})
        _canonical(path.parent, parent)


def _stage_root(path: Path, binding: dict, code_commit: str, handles: ExitStack, *, resume: bool) -> tuple[int, dict]:
    parent = _directories(path.parent, handles)
    _canonical(path.parent, parent)
    if not resume:
        os.mkdir(path.name, 0o700, dir_fd=parent)
    root = _directories(path, handles)
    if not resume:
        owner = {"schema_version": 1, "binding": binding, "initial_code_commit": code_commit}
        _new_json(path / OWNER, owner)
        os.mkdir(SCRATCH, 0o700, dir_fd=root)
    else:
        owner = _json(_metadata(path / OWNER))
        _require(isinstance(owner, dict) and owner.get("schema_version") == 1
                 and owner.get("binding") == binding, "Stage binding differs; refusing resume")
        _require(re.fullmatch(r"[0-9a-f]{40}", owner.get("initial_code_commit", "")) is not None,
                 "Stage owner has no initial code commit")
    _canonical(path, root)
    return root, owner


def _listing(directory: int, prefix: str = "") -> tuple[set[str], set[str]]:
    files, directories = set(), set()
    for name in os.listdir(directory):
        relative = prefix + name
        status = os.stat(name, dir_fd=directory, follow_symlinks=False)
        if stat.S_ISDIR(status.st_mode):
            child = os.open(name, DIRECTORY_FLAGS, dir_fd=directory)
            try:
                child_files, child_directories = _listing(child, relative + "/")
                files.update(child_files)
                directories.update(child_directories)
                directories.add(relative)
            finally:
                os.close(child)
        else:
            _require(stat.S_ISREG(status.st_mode), "Stage contains a link or nonregular entry")
            files.add(relative)
    return files, directories


def _scan(path: Path, root: int, items: dict) -> tuple[list[str], list[str]]:
    allowed_root = {OWNER, SCRATCH, "repository_files"}
    _require(set(os.listdir(root)) <= allowed_root, "Stage contains an unowned root entry")
    allowed_files = {row["deposit_path"] for row in items.values()}
    allowed_dirs = {str(parent) for name in allowed_files for parent in PurePosixPath(name).parents
                    if str(parent) != "."}
    try:
        payload = os.open("repository_files", DIRECTORY_FLAGS, dir_fd=root)
    except FileNotFoundError:
        actual_files, actual_dirs = set(), set()
    else:
        try:
            files, directories = _listing(payload, "repository_files/")
            actual_files, actual_dirs = files, directories | {"repository_files"}
        finally:
            os.close(payload)
    _require(actual_files <= allowed_files and actual_dirs <= allowed_dirs,
             "Stage contains an unexpected payload path")
    verified = []
    for name, item in sorted(items.items()):
        if item["deposit_path"] in actual_files:
            _observe(path / item["deposit_path"], item)
            verified.append(name)
    _canonical(path, root)
    return verified, sorted(set(items) - set(verified))


def _space(path: Path, needed: int) -> None:
    _require(shutil.disk_usage(path).free >= needed + 16 * 1024 * 1024,
             "Insufficient free space for the remaining stage and archive")


def _copy_stream(source: BinaryIO, target: BinaryIO, size: int) -> str:
    source.seek(0)
    digest, total = hashlib.sha256(), 0
    while True:
        block = source.read(min(CHUNK, size + 1 - total))
        if not block:
            break
        total += len(block)
        _require(total <= size, "Source size changed while copying")
        digest.update(block)
        target.write(block)
    _require(total == size, "Source size changed while copying")
    return digest.hexdigest()


def _copy_one(destination: Path, root: int, name: str, item: dict, mapping: dict) -> dict:
    source_path = Path(mapping["root"]) / mapping["relative_path"]
    _require(not source_path.is_relative_to(destination), "Source cannot be inside staging")
    target_path = destination / item["deposit_path"]
    with ExitStack() as handles:
        source_parent = _directories(source_path.parent, handles)
        source = _regular(source_parent, source_path.name, handles)
        before = _verify_open(source, source_parent, source_path.name, item)
        _canonical(source_path.parent, source_parent)
        target_parent = _directories(target_path.parent, handles, create=True)
        _canonical(destination, root)
        try:
            os.stat(target_path.name, dir_fd=target_parent, follow_symlinks=False)
        except FileNotFoundError:
            scratch = _directories(destination / SCRATCH, handles)
            temporary = "copy-" + uuid4().hex
            descriptor = os.open(temporary, WRITE_FLAGS, 0o600, dir_fd=scratch)
            with os.fdopen(descriptor, "w+b") as output:
                digest = _copy_stream(source, output, item["size_bytes"])
                _require(digest == item["sha256"], "Source hash changed while copying")
                output.flush()
                os.fsync(output.fileno())
                written = _verify_open(output, scratch, temporary, item)
                _canonical(destination / SCRATCH, scratch)
                _canonical(target_path.parent, target_parent)
                _canonical(destination, root)
                os.link(temporary, target_path.name, src_dir_fd=scratch,
                        dst_dir_fd=target_parent, follow_symlinks=False)
                current = os.stat(temporary, dir_fd=scratch, follow_symlinks=False)
                published = os.stat(target_path.name, dir_fd=target_parent, follow_symlinks=False)
                expected_identity = (written["metadata"]["st_dev"], written["metadata"]["st_ino"])
                _require((current.st_dev, current.st_ino) == expected_identity
                         and (published.st_dev, published.st_ino) == expected_identity,
                         "Private or published copy identity changed before cleanup")
                os.unlink(temporary, dir_fd=scratch)
            copied = True
        else:
            copied = False
        staged = _observe(target_path, item)
        after = _verify_open(source, source_parent, source_path.name, item)
        _require(before == after, "Source changed across staging")
        _canonical(source_path.parent, source_parent)
        _canonical(destination, root)
        return {"repository_path": name, "source_mapping": mapping, "copied": copied,
                "source_before": before, "source_after": after, "staged": staged}


def stage(candidate: Path, source_map: Path, destination: Path, receipt: Path, *,
          code_commit: str, selected: list[str] | None = None, resume: bool = False) -> dict[str, Any]:
    """Copy explicit batches while every report retains the full candidate denominator."""
    candidate, source_map = _absolute(candidate), _absolute(source_map)
    destination, receipt = _absolute(destination), _absolute(receipt)
    _require(not receipt.is_relative_to(destination), "Receipt must be outside staging")
    _absent(receipt)
    items, files, binding = _inputs(candidate, source_map, code_commit)
    selection = sorted(items) if selected is None else sorted(selected)
    _require(bool(selection) and len(set(selection)) == len(selection)
             and set(selection) <= set(items), "Empty, duplicate or unknown batch selection")
    report: dict[str, Any] = {
        "schema_version": 1, "operation": "stage", "binding": binding, "code_commit": code_commit,
        "candidate_count": len(items), "selected": selection, "complete": False,
        "copied_count": 0, "verified_count": 0, "pending": sorted(items), "files": [],
        "source_map": files, "terms_status": "pending; local byte staging assigns no licence",
    }
    try:
        with ExitStack() as handles:
            root, owner = _stage_root(destination, binding, code_commit, handles, resume=resume)
            report["initial_code_commit"] = owner["initial_code_commit"]
            verified, pending = _scan(destination, root, items)
            total = sum(item["size_bytes"] for item in items.values())
            _space(destination, total + sum(items[name]["size_bytes"] for name in pending))
            for name in selection:
                item_report = _copy_one(destination, root, name, items[name], files[name])
                report["files"].append(item_report)
                report["copied_count"] += int(item_report["copied"])
            verified, pending = _scan(destination, root, items)
            _require(_code_hashes() == {key: binding[key] for key in _code_hashes()},
                     "Execution helper changed during staging")
            report.update(verified_count=len(verified), pending=pending, complete=not pending,
                          status="complete" if not pending else "incomplete")
    except (OSError, ValueError) as error:
        report.update(status="failed", complete=False, error_type=type(error).__name__, error=str(error))
        _new_json(receipt, report)
        raise
    _new_json(receipt, report)
    return report


def _verify_tar(stream: BinaryIO, items: dict) -> list[dict]:
    stream.seek(0)
    expected = {row["deposit_path"]: row for row in items.values()}
    records, seen = [], set()
    with tarfile.open(fileobj=stream, mode="r:") as archive_stream:
        for member in archive_stream:
            name = str(_relative(member.name))
            _require(name in expected and name not in seen, "Unexpected or duplicate archive member")
            pin = expected[name]
            _require(member.isfile() and member.type == tarfile.REGTYPE and member.sparse is None
                     and member.size == pin["size_bytes"], "Unsafe archive member type or size")
            _require((member.uid, member.gid, member.mtime, member.uname, member.gname, member.mode) ==
                     (0, 0, 0, "", "", 0o644), "Noncanonical archive metadata")
            _require(set(member.pax_headers) <= {"path"}, "Unexpected archive extended metadata")
            extracted = archive_stream.extractfile(member)
            _require(extracted is not None, "Unreadable archive member")
            assert extracted is not None
            with extracted:
                digest = _hash(extracted, pin["size_bytes"])
            _require(digest == pin["sha256"], "Archive member hash mismatch")
            seen.add(name)
            records.append({"path": name, "sha256": digest, "size_bytes": member.size})
    _require(seen == set(expected), "Archive is missing candidate members")
    _require([record["path"] for record in records] == sorted(expected), "Archive order is not canonical")
    return records


def archive(candidate: Path, source_map: Path, destination: Path, output: Path,
            receipt: Path, *, code_commit: str) -> dict[str, Any]:
    """Seal a complete stage into an exclusively published deterministic uncompressed tar."""
    candidate, source_map = _absolute(candidate), _absolute(source_map)
    destination, output, receipt = _absolute(destination), _absolute(output), _absolute(receipt)
    _require(not output.is_relative_to(destination) and not receipt.is_relative_to(destination)
             and output != receipt, "Archive and receipt must be distinct paths outside staging")
    _absent(receipt)
    _absent(output)
    items, _, binding = _inputs(candidate, source_map, code_commit)
    report: dict[str, Any] = {
        "schema_version": 1, "operation": "archive", "binding": binding, "code_commit": code_commit,
        "candidate_count": len(items), "complete": False, "archive_verified": False,
        "format": "uncompressed POSIX PAX tar; regular payload files only; normalized metadata",
        "terms_status": "pending; local archive preparation is not publication approval",
    }
    try:
        with ExitStack() as handles:
            root, owner = _stage_root(destination, binding, code_commit, handles, resume=True)
            report["initial_code_commit"] = owner["initial_code_commit"]
            _, pending = _scan(destination, root, items)
            _require(not pending, "Candidate stage is incomplete")
            _space(output.parent, sum(row["size_bytes"] for row in items.values()) + len(items) * 4096)
            parent = _directories(output.parent, handles)
            temporary = ".deposit-archive-" + uuid4().hex + ".tar"
            descriptor = os.open(temporary, WRITE_FLAGS, 0o600, dir_fd=parent)
            with os.fdopen(descriptor, "w+b") as target:
                with tarfile.open(fileobj=target, mode="w", format=tarfile.PAX_FORMAT) as tar:
                    for item in sorted(items.values(), key=lambda row: row["deposit_path"]):
                        path = destination / item["deposit_path"]
                        with ExitStack() as member_handles:
                            file_parent = _directories(path.parent, member_handles)
                            source = _regular(file_parent, path.name, member_handles)
                            before = _verify_open(source, file_parent, path.name, item)
                            source.seek(0)
                            member = tarfile.TarInfo(item["deposit_path"])
                            member.size, member.mode = item["size_bytes"], 0o644
                            member.uid = member.gid = member.mtime = 0
                            member.uname = member.gname = ""
                            tar.addfile(member, source)
                            _require(_verify_open(source, file_parent, path.name, item) == before,
                                     "Staged member changed during archiving")
                            _canonical(path.parent, file_parent)
                target.flush()
                os.fsync(target.fileno())
                proof_metadata = _fields(os.fstat(target.fileno()))
                report["members"] = _verify_tar(target, items)
                size = os.fstat(target.fileno()).st_size
                pin = {"size_bytes": size, "sha256": _hash(target, size)}
                before_publish = _verify_open(target, parent, temporary, pin)
                _require(before_publish["metadata"] == proof_metadata,
                         "Archive metadata changed across member verification and hashing")
                _canonical(output.parent, parent)
                _canonical(destination, root)
                rename_exclusively(parent, temporary, output.name)
                _canonical(output.parent, parent)
                final = _observe(output, pin)
                _require((final["metadata"]["st_dev"], final["metadata"]["st_ino"]) ==
                         (before_publish["metadata"]["st_dev"], before_publish["metadata"]["st_ino"]),
                         "Published archive identity changed")
                published = _regular(parent, output.name, handles)
                published_members = _verify_tar(published, items)
                _require(_verify_open(published, parent, output.name, pin) == final,
                         "Published archive changed across member verification")
                _require(published_members == report["members"],
                         "Published archive member proof changed")
                _canonical(output.parent, parent)
                _require(_code_hashes() == {key: binding[key] for key in _code_hashes()},
                         "Execution helper changed during archiving")
                report.update(status="complete", complete=True, archive_verified=True,
                              archive_path=str(output), archive_identity=pin)
    except (OSError, ValueError, tarfile.TarError) as error:
        report.update(status="failed", complete=False, error_type=type(error).__name__, error=str(error))
        _new_json(receipt, report)
        raise
    _new_json(receipt, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("operation", choices=("stage", "archive"))
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--source-map", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--select", action="append")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--archive-output", type=Path)
    args = parser.parse_args(argv)
    repository = Path(__file__).resolve().parents[2]
    git_environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    git_environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                           GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    commit = subprocess.run(["git", "-C", str(repository), "rev-parse", "--verify", "HEAD^{commit}"],
                            env=git_environment, capture_output=True, text=True, check=True).stdout.strip()
    if args.operation == "stage":
        if args.archive_output is not None:
            parser.error("--archive-output is only for archive")
        result = stage(args.candidate.absolute(), args.source_map.absolute(), args.destination.absolute(),
                       args.receipt.absolute(), code_commit=commit, selected=args.select, resume=args.resume)
    else:
        if args.archive_output is None or args.select or args.resume:
            parser.error("archive requires --archive-output and does not accept --select/--resume")
        result = archive(args.candidate.absolute(), args.source_map.absolute(), args.destination.absolute(),
                         args.archive_output.absolute(), args.receipt.absolute(), code_commit=commit)
    print(json.dumps({"status": result["status"], "complete": result["complete"],
                      "candidate_count": result["candidate_count"]}, sort_keys=True))
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
