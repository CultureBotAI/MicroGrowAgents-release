"""Install the approved curated-input archive without overwriting local state."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tarfile
import tempfile
from typing import NamedTuple

from microgrowagents.utils.checksums import compute_sha256


class MemberSpec(NamedTuple):
    """Expected content, with exact size when the pinned record supplies one."""

    sha256: str
    size_bytes: int | None


def _relative(name: str) -> Path:
    relative = Path(name)
    if (relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name
            or not relative.parts or relative.parts[0] != "data"):
        raise ValueError(f"Curated archive has an unsafe path: {name}")
    return relative


def expected_members(root: Path) -> dict[str, MemberSpec]:
    """Derive archive pins from the immutable manifest and separate distribution policy."""
    checksums = json.loads((root / "input_data_manifest.json").read_text())["checksums"]
    policy = json.loads((root / "provenance/input_availability.json").read_text())
    if policy.get("schema_version") != 1:
        raise ValueError("Unsupported curated availability schema")
    unavailable = policy["files"]
    expected: dict[str, MemberSpec] = {}

    def add(name: str, digest: str, size: int | None = None) -> None:
        _relative(name)
        if name in expected:
            raise ValueError(f"Curated distribution has a duplicate path: {name}")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"Invalid SHA256 for curated distribution path: {name}")
        expected[name] = MemberSpec(digest, size)

    for name in policy["public_originals"]:
        if name in unavailable:
            raise ValueError(f"Cannot distribute an unavailable or withheld original: {name}")
        pin = checksums[name]
        add(name, pin["sha256"], pin["size_bytes"])
    for name, entry in unavailable.items():
        if entry["sha256"] != checksums[name]["sha256"]:
            raise ValueError(f"Availability metadata differs from the original pin: {name}")
        derivative = entry.get("derivative")
        if derivative is not None:
            add(derivative["path"], derivative["sha256"])
            add(derivative["record_path"], derivative["record_sha256"])
    for basename in ("NOTICE.md", "ERRATA.json"):
        name = f"data/references/{basename}"
        notice = policy["notices"][name]
        template_path = f"provenance/curated_inputs/{basename}"
        if notice["source_path"] != template_path:
            raise ValueError(f"Unexpected tracked template path for curated notice: {name}")
        template = root / template_path
        if (compute_sha256(template) != notice["sha256"]
                or template.stat().st_size != notice["size_bytes"]):
            raise ValueError(f"Tracked notice template hash differs from its distribution pin: {name}")
        add(name, notice["sha256"], notice["size_bytes"])
    return expected


def _read_payload(archive: Path, expected: dict[str, MemberSpec]) -> dict[str, bytes]:
    payload: dict[str, bytes] = {}
    if archive.is_symlink():
        raise FileExistsError(f"Refusing a curated archive symlink: {archive}")
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            name = member.name
            _relative(name)
            if name not in expected:
                raise ValueError(f"Curated archive has an unexpected member: {name}")
            if name in payload:
                raise ValueError(f"Curated archive has a duplicate member: {name}")
            if not member.isfile() or member.sparse is not None:
                raise ValueError(f"Curated archive members must be regular files: {name}")
            spec = expected[name]
            if member.size < 0 or member.size > 16 * 1024 * 1024:
                raise ValueError(f"Curated archive member exceeds its size bound: {name}")
            if spec.size_bytes is not None and member.size != spec.size_bytes:
                raise ValueError(f"Curated archive member size/hash mismatch: {name}")
            extracted = stream.extractfile(member)
            if extracted is None:
                raise ValueError(f"Curated archive member is unreadable: {name}")
            with extracted:
                content = extracted.read(member.size + 1)
            if len(content) != member.size or hashlib.sha256(content).hexdigest() != spec.sha256:
                raise ValueError(f"Curated archive member hash mismatch: {name}")
            payload[name] = content
        missing = set(expected) - set(payload)
        if missing:
            raise ValueError(f"Curated archive missing expected members: {', '.join(sorted(missing))}")
    return payload


def _destination_exists(root: Path, name: str, digest: str) -> bool:
    relative = _relative(name)
    parent = root
    for component in ("", *relative.parts[:-1]):
        parent /= component
        if parent.is_symlink():
            raise FileExistsError(f"Refusing a symlink in the curated destination: {parent}")
    target = root / relative
    if target.is_symlink():
        raise FileExistsError(f"Refusing a curated destination symlink: {target}")
    if target.exists():
        if not target.is_file() or compute_sha256(target) != digest:
            raise FileExistsError(f"Refusing to overwrite a differing curated destination: {target}")
        return True
    return False


def install_curated_bundle(archive: Path, root: Path) -> int:
    """Validate the entire payload and existing files, then publish missing files exclusively.

    The archive is retained. Identical installed files keep their bytes and timestamps;
    differing files, links and unsafe members fail before installation. A concurrent
    differing destination also fails, without replacing it or previously installed files.
    """
    expected = expected_members(root)
    payload = _read_payload(archive, expected)
    absent = [name for name in payload if not _destination_exists(root, name, expected[name].sha256)]
    installed = 0
    for name in absent:
        if _destination_exists(root, name, expected[name].sha256):
            continue
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        staged: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".curated-input-", delete=False) as stream:
                staged = Path(stream.name)
                stream.write(payload[name])
            try:
                os.link(staged, target)
            except FileExistsError:
                if not _destination_exists(root, name, expected[name].sha256):
                    raise
            else:
                installed += 1
        finally:
            if staged is not None:
                staged.unlink()
    return installed
