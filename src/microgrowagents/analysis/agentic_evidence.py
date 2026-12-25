"""Immutable, inventoried evidence bundles for prospective evaluations (#728)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any


def digest(path: Path) -> str:
    """Compute SHA-256 without loading large evidence inputs into memory."""
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def _safe_relative(name: str) -> Path:
    path = PurePosixPath(name)
    if (
        path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or not path.parts
        or name == "MANIFEST.json"
    ):
        raise ValueError(f"bundle member must be a safe relative path: {name}")
    return Path(*path.parts)


def freeze_files(
    files: Mapping[str, Path], destination: Path, *, metadata: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Freeze exact bytes in a new directory; never overwrite an existing bundle."""
    names = {name: _safe_relative(name) for name in files}
    if not files:
        raise ValueError("an evidence bundle cannot be empty")
    destination.mkdir(parents=True, exist_ok=False)
    rows = []
    for name in sorted(files):
        source = files[name]
        # Read once so the copied bytes and manifest checksum cannot disagree if
        # the source changes concurrently. Input provenance separately pins it.
        data = source.read_bytes()
        target = destination / names[name]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        rows.append(
            {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}
        )
    manifest = {"schema_version": 1, "files": rows, "metadata": dict(metadata or {})}
    (destination / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def verify_bundle(directory: Path) -> list[str]:
    """Return inventory, checksum, and unsafe-path defects without modifying evidence."""
    manifest = json.loads((directory / "MANIFEST.json").read_text(encoding="utf-8"))
    problems = []
    expected = set()
    for row in manifest["files"]:
        name = row["path"]
        relative = _safe_relative(name)
        if name in expected:
            problems.append(f"duplicate member: {name}")
        expected.add(name)
        path = directory / relative
        if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
            problems.append(f"unsafe member: {name}")
        elif not path.is_file():
            problems.append(f"missing member: {name}")
        elif path.stat().st_size != row["size_bytes"] or digest(path) != row["sha256"]:
            problems.append(f"checksum mismatch: {name}")
    actual = {
        path.relative_to(directory).as_posix()
        for path in directory.rglob("*")
        if path.is_file() or path.is_symlink()
    }
    for name in sorted(actual - expected - {"MANIFEST.json"}):
        problems.append(f"unregistered member: {name}")
    return problems
