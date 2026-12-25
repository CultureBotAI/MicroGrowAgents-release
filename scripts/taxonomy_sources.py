#!/usr/bin/env python3
"""Verify the recorded taxonomy inputs and install only approved, pinned sources."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import ssl
import sys
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypedDict
from urllib.request import urlopen

import certifi

from microgrowagents.utils.checksums import compute_sha256

MANIFEST = Path(__file__).resolve().parents[1] / "provenance/taxonomy/run_of_record.json"


@dataclass(frozen=True)
class Source:
    """One immutable taxonomy file and its permitted distribution path."""

    key: str
    filename: str
    size_bytes: int
    sha256: str
    distribution: str
    url: str | None
    reason: str


class FileResult(TypedDict):
    """Read-only verification result for one recorded path."""

    key: str
    path: str
    state: str
    reason: str


class Report(TypedDict):
    """Separate full-record identity from availability of complete pinned sources."""

    run_of_record_matches: bool
    complete_pinned_sources: list[str]
    files: list[FileResult]


def load_manifest() -> list[Source]:
    """Read the committed inventory without modifying any provenance manifest."""
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sources = [Source(**entry) for entry in data["sources"]]
    if {source.key for source in sources} != {"gtdb_ar53", "gtdb_bac120", "lpsn", "ncbi"}:
        raise ValueError("Taxonomy manifest must describe exactly the four recorded sources")
    if len(sources) != 4 or len({source.filename for source in sources}) != 4:
        raise ValueError("Taxonomy manifest contains duplicate sources or paths")
    for source in sources:
        if Path(source.filename).name != source.filename or source.filename in {".", ".."}:
            raise ValueError("Taxonomy filenames must be plain file names")
    return sources


def _target(source: Source, root: Path) -> Path:
    root = root.absolute()
    paths = [root, root / "data", root / "data/taxonomy", root / "data/taxonomy" / source.filename]
    for path in paths:
        if path.is_symlink():
            raise FileExistsError(f"Refusing symlink destination: {path}")
    return paths[-1]


def _matches(path: Path, source: Source) -> bool:
    return (path.is_file() and path.stat().st_size == source.size_bytes
            and compute_sha256(path, chunk_size=1024 * 1024) == source.sha256)


def verify(root: Path, sources: list[Source] | None = None) -> Report:
    """Report unavailable, drifted or unreadable inputs without changing them."""
    if sources is None:
        sources = load_manifest()
    files: list[FileResult] = []
    for source in sources:
        result: FileResult = {"key": source.key, "path": f"data/taxonomy/{source.filename}",
                              "state": "match", "reason": "Recorded size and SHA256 match"}
        try:
            path = _target(source, root)
            if not path.exists():
                result["state"] = "withheld" if source.distribution == "withheld" else "missing"
                result["reason"] = source.reason
            elif not _matches(path, source):
                result["state"] = "drifted"
                result["reason"] = "Does not match the recorded regular file, size and SHA256"
        except OSError as error:
            result["state"] = "unreadable"
            result["reason"] = str(error)
        files.append(result)
    matching = {item["key"] for item in files if item["state"] == "match"}
    groups = {"GTDB": {"gtdb_ar53", "gtdb_bac120"}, "LPSN": {"lpsn"}, "NCBI": {"ncbi"}}
    return {"run_of_record_matches": len(matching) == 4,
            "complete_pinned_sources": [name for name, required in groups.items() if required <= matching],
            "files": files}


class _ByteReader(Protocol):
    def read(self, size: int = -1, /) -> bytes: ...


class _ByteWriter(Protocol):
    def write(self, data: bytes, /) -> int: ...


def _copy_bounded(reader: _ByteReader, writer: _ByteWriter, expected_size: int) -> None:
    """Bound decompression by the expected output size, then require the exact size."""
    total = 0
    while chunk := reader.read(min(1024 * 1024, expected_size - total + 1)):
        total += len(chunk)
        if total > expected_size:
            raise ValueError("Taxonomy size mismatch: input exceeds its recorded size")
        writer.write(chunk)
    if total != expected_size:
        raise ValueError(f"Taxonomy size mismatch: expected {expected_size}, received {total}")


def _download_ssl_context() -> ssl.SSLContext:
    """Use bundled public roots while respecting explicit OpenSSL trust settings."""
    context = ssl.create_default_context()
    if not any(name in os.environ for name in ("SSL_CERT_FILE", "SSL_CERT_DIR")):
        # python.org macOS installs can have no default roots until their
        # Install Certificates.command runs. Retain system roots where present.
        context.load_verify_locations(cafile=certifi.where())
    return context


def install(source: Source, root: Path, local_file: Path | None = None) -> str:
    """Verify bytes before atomic no-overwrite installation; retain matching targets."""
    if source.distribution == "withheld":
        raise ValueError(f"Source {source.key} is withheld; no installation is provided")
    if source.distribution not in {"upstream", "bundle"}:
        raise ValueError(f"Unsupported distribution method: {source.distribution}")
    if source.distribution == "bundle" and local_file is None:
        raise ValueError("The approved bundle's local file is required")
    if source.distribution == "upstream" and (source.url is None or local_file is not None):
        raise ValueError("An upstream source requires its pinned URL, not a local override")
    target = _target(source, root)
    if target.exists():
        if _matches(target, source):
            return "already matching"
        raise FileExistsError(f"Refusing different existing taxonomy file: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    staged: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w+b", dir=target.parent,
                                         prefix=f".{source.filename}.", delete=False) as output:
            staged = Path(output.name)
            if local_file is not None:
                with local_file.open("rb") as reader:
                    _copy_bounded(reader, output, source.size_bytes)
            else:
                assert source.url is not None
                with urlopen(source.url, timeout=60, context=_download_ssl_context()) as response:
                    with gzip.GzipFile(fileobj=response) as decompressed:
                        _copy_bounded(decompressed, output, source.size_bytes)
            output.flush()
            os.fsync(output.fileno())
        if not _matches(staged, source):
            raise ValueError(f"Taxonomy SHA256 mismatch for {source.filename}; nothing installed")
        _target(source, root)  # Recheck symlinks after the potentially slow transfer.
        # Unlike rename/replace, hard-link creation fails if a concurrent writer
        # created the destination. The staged file lives on the same filesystem.
        os.link(staged, target)
        return "installed"
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def install_ncbi_bundle(archive: Path, root: Path) -> dict[str, str]:
    """Check the complete published bundle before installing its nodes and notice."""
    source = next(item for item in load_manifest() if item.key == "ncbi")
    bundle = json.loads(MANIFEST.read_text(encoding="utf-8"))["ncbi_bundle"]
    notice = Source("ncbi_notice", bundle["notice_filename"], bundle["notice_size_bytes"],
                    bundle["notice_sha256"], "bundle", None, "Bundled NCBI source terms")
    if (Path(notice.filename).name != notice.filename or notice.filename in {".", "..", source.filename}
            or bundle["notice_member"] != "SOURCES_AND_LICENSES.txt"):
        raise ValueError("Invalid NCBI notice member or destination")
    members = {source.filename: source, bundle["notice_member"]: notice}

    def preflight() -> None:
        for item in members.values():
            target = _target(item, root)
            if target.exists() and not _matches(target, item):
                raise FileExistsError(f"Refusing different existing taxonomy file: {target}")

    preflight()
    if archive.is_symlink():
        raise FileExistsError(f"Refusing a taxonomy archive symlink: {archive}")
    if (not archive.is_file() or archive.stat().st_size != bundle["archive_size_bytes"]
            or compute_sha256(archive) != bundle["archive_sha256"]):
        raise ValueError("NCBI bundle size/SHA256 mismatch; nothing installed")
    with tarfile.open(archive, "r:gz") as stream:
        entries = stream.getmembers()
        if len(entries) != len(members) or {entry.name for entry in entries} != set(members):
            raise ValueError("NCBI bundle must contain exactly its two approved members")
        for entry in entries:
            item = members[entry.name]
            if not entry.isfile() or entry.sparse is not None or entry.size != item.size_bytes:
                raise ValueError(f"Invalid NCBI bundle member: {entry.name}")
            reader = stream.extractfile(entry)
            if reader is None:
                raise ValueError(f"Unreadable NCBI bundle member: {entry.name}")
            digest = hashlib.sha256()
            with reader:
                while chunk := reader.read(1024 * 1024):
                    digest.update(chunk)
            if digest.hexdigest() != item.sha256:
                raise ValueError(f"NCBI bundle member SHA256 mismatch: {entry.name}")

    # Nothing above creates a destination directory or writes any output. Stage
    # only fully validated members, then recheck all destinations before adoption.
    destination = _target(source, root).parent
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ncbi-bundle-", dir=destination) as temporary:
        staged = Path(temporary)
        with tarfile.open(archive, "r:gz") as stream:
            for member, item in members.items():
                reader = stream.extractfile(member)
                if reader is None:
                    raise ValueError(f"Unreadable NCBI bundle member: {member}")
                with reader, (staged / item.filename).open("xb") as output:
                    _copy_bounded(reader, output, item.size_bytes)
                if not _matches(staged / item.filename, item):
                    raise ValueError(f"NCBI bundle member SHA256 changed during staging: {member}")
        preflight()
        return {item.filename: install(item, root, local_file=staged / item.filename)
                for item in members.values()}


def main(argv: list[str] | None = None) -> int:
    """Run read-only verification or explicitly selected approved installations."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("verify", "fetch-gtdb", "install-ncbi"):
        subparser = commands.add_parser(command)
        subparser.add_argument("--root", type=Path, required=True,
                               help="Fresh clone root; never overwrite the maintainer's inputs")
        if command == "fetch-gtdb":
            subparser.add_argument("--source", choices=("ar53", "bac120"), required=True)
        elif command == "install-ncbi":
            inputs = subparser.add_mutually_exclusive_group(required=True)
            inputs.add_argument("--file", type=Path,
                                help="Pinned nodes file extracted from the approved bundle")
            inputs.add_argument("--bundle", type=Path,
                                help="Published archive; verify both members and install the source notice")
    args = parser.parse_args(argv)
    try:
        sources = load_manifest()
        if args.command == "verify":
            report = verify(args.root, sources)
            print(json.dumps(report, indent=2))
            return 0 if report["run_of_record_matches"] else 1
        if args.command == "install-ncbi" and args.bundle is not None:
            print(json.dumps(install_ncbi_bundle(args.bundle, args.root), indent=2))
            return 0
        key = f"gtdb_{args.source}" if args.command == "fetch-gtdb" else "ncbi"
        source = next(item for item in sources if item.key == key)
        state = install(source, args.root, local_file=getattr(args, "file", None))
        print(f"{source.filename}: {state} (SHA256 {source.sha256})")
        return 0
    except (OSError, ValueError, EOFError, tarfile.TarError) as error:
        print(f"Taxonomy operation refused: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
