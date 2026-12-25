"""Install the retained ingredient mapping without regenerating or replacing data."""

from __future__ import annotations

from contextlib import ExitStack
import errno
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat


SOURCE = Path("provenance/ingredient_cofactor_mapping/ingredient_cofactor_mapping.csv")
MANIFEST = SOURCE.with_name("manifest.json")
DESTINATION = Path("data/processed/ingredient_cofactor_mapping.csv")


def _no_symlinks(path: Path) -> None:
    for part in (path, *path.parents):
        if part.is_symlink():
            raise FileExistsError(f"Refusing a symlink in the ingredient mapping path: {part}")


def _regular_bytes(path: Path, limit: int) -> bytes:
    _no_symlinks(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    info = os.fstat(descriptor)
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        os.close(descriptor)
        raise ValueError(f"Ingredient mapping source must be a bounded regular file: {path}")
    with os.fdopen(descriptor, "rb") as stream:
        return stream.read(limit + 1)


def _payload(root: Path) -> bytes:
    record = json.loads(_regular_bytes(root / MANIFEST, 64 * 1024))
    if not isinstance(record, dict) or record.get("schema_version") != 1:
        raise ValueError("Unsupported ingredient mapping manifest schema")
    artifact = record.get("artifact")
    if (not isinstance(artifact, dict)
            or artifact.get("source_path") != SOURCE.as_posix()
            or artifact.get("destination") != DESTINATION.as_posix()):
        raise ValueError("Unexpected ingredient mapping source or destination")
    size, digest = artifact.get("size_bytes"), artifact.get("sha256")
    if (type(size) is not int or not 0 < size <= 1024 * 1024
            or not isinstance(digest, str) or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)):
        raise ValueError("Invalid ingredient mapping size or SHA256 pin")
    payload = _regular_bytes(root / SOURCE, size)
    if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Historical ingredient mapping source size/SHA256 mismatch")
    return payload


def _directory(parent: int, name: str) -> int:
    try:
        os.mkdir(name, dir_fd=parent)
    except FileExistsError:
        pass
    try:
        return os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise FileExistsError(f"Refusing an ingredient mapping directory or symlink: {name}") from exc
        raise


def _existing(parent: int, name: str, payload: bytes) -> bool:
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    except FileNotFoundError:
        return False
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise FileExistsError(f"Refusing an ingredient mapping destination symlink: {name}") from exc
        raise
    info = os.fstat(descriptor)
    if not stat.S_ISREG(info.st_mode):
        os.close(descriptor)
        raise FileExistsError(f"Refusing a non-file ingredient mapping destination: {name}")
    with os.fdopen(descriptor, "rb") as stream:
        if info.st_size != len(payload) or stream.read(len(payload) + 1) != payload:
            raise FileExistsError(f"Refusing to overwrite a differing ingredient mapping: {name}")
    try:
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError as exc:
        raise FileExistsError(f"Ingredient mapping destination changed during verification: {name}") from exc
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(current, field) != getattr(info, field) for field in fields):
        raise FileExistsError(f"Ingredient mapping destination changed during verification: {name}")
    return True


def _same_directory(path: Path, descriptor: int) -> None:
    _no_symlinks(path)
    actual, opened = path.stat(), os.fstat(descriptor)
    if (actual.st_dev, actual.st_ino) != (opened.st_dev, opened.st_ino):
        raise FileExistsError(f"Ingredient mapping directory changed during installation: {path}")


def install_ingredient_cofactor_mapping(root: Path) -> int:
    """Verify the tracked historical CSV, then install it exclusively; return 0 or 1.

    Identical destinations retain their bytes and timestamps. Differing files and
    symlinks fail without replacement. Directory descriptors keep publication inside
    the checked directories if another process changes a path during installation.
    The scientific producer and the frozen input manifests are never invoked or edited.
    """
    root = root.absolute()
    payload = _payload(root)
    _no_symlinks(root)
    with ExitStack() as stack:
        parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        stack.callback(os.close, parent)
        directories = [(root, parent)]
        path = root
        for name in DESTINATION.parts[:-1]:
            parent = _directory(parent, name)
            stack.callback(os.close, parent)
            path /= name
            directories.append((path, parent))
        for path, descriptor in directories:
            _same_directory(path, descriptor)
        if _existing(parent, DESTINATION.name, payload):
            for path, directory in directories:
                _same_directory(path, directory)
            return 0
        staged = ".ingredient-cofactor-" + secrets.token_hex(12)
        descriptor = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o644, dir_fd=parent)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(payload)
            for path, directory in directories:
                _same_directory(path, directory)
            installed = 1
            try:
                os.link(staged, DESTINATION.name, src_dir_fd=parent, dst_dir_fd=parent,
                        follow_symlinks=False)
            except FileExistsError:
                installed = 0
            if not _existing(parent, DESTINATION.name, payload):
                raise FileExistsError("Ingredient mapping destination disappeared during installation")
            for path, directory in directories:
                _same_directory(path, directory)
        finally:
            os.unlink(staged, dir_fd=parent)
    return installed
