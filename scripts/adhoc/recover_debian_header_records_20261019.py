#!/usr/bin/env python3
"""Recover correlated Debian header/source records for #1457, 2026-10-19.

Inputs: retained package inventory, Linux build-detail headers, official snapshot API.
Outputs: exclusive owned raw downloads, matching header/notices, and a recovery receipt.
No package installation/execution/build. Package versions do not prove original bytes.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import ssl
import tarfile
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import urlopen

import certifi


API = "https://snapshot.debian.org"
PACKAGES = {
    "libclang-common-19-dev": ("1:19.1.7-3+b1", "arm64"),
    "libc6-dev": ("2.41-12+deb13u4", "arm64"),
    "linux-libc-dev": ("6.12.111-1", "all"),
    "libstdc++-14-dev": ("14.2.0-19", "arm64"),
}
LIMIT = 100_000_000


def sha(data: bytes) -> str:
    """Hash exact recovered bytes, without claiming historical equality."""
    return hashlib.sha256(data).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def safe_member(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"unsafe archive member: {name}")
    return str(path)


def safe_filename(name: str) -> str:
    """Require a plain basename before any metadata-controlled filesystem write."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+_~-]*", name):
        raise ValueError("unsafe download filename")
    return name


def ar_members(data: bytes) -> dict[str, bytes]:
    """Read ordinary Debian ar members without extraction or native tools."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("not an ar archive")
    cursor = 8
    members: dict[str, bytes] = {}
    while cursor < len(data):
        header = data[cursor:cursor + 60]
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("truncated or invalid ar header")
        name = header[:16].decode("ascii").strip().removesuffix("/")
        if not name or "/" in name or name in members:
            raise ValueError("unsafe or duplicate ar member")
        size = int(header[48:58].decode("ascii").strip())
        start, end = cursor + 60, cursor + 60 + size
        if size < 0 or end > len(data):
            raise ValueError("truncated ar payload")
        members[name] = data[start:end]
        cursor = end + size % 2
        if cursor > len(data):
            raise ValueError("truncated ar padding")
    return members


def control_fields(data: bytes) -> dict[str, str]:
    """Read one Debian control paragraph, preserving continuation field values."""
    result: dict[str, str] = {}
    key: str | None = None
    for line in data.decode("utf-8").splitlines():
        if line.startswith((" ", "\t")) and key:
            result[key] += "\n" + line.strip()
        elif ":" in line:
            key, value = line.split(":", 1)
            if key in result:
                raise ValueError("duplicate control field")
            result[key] = value.strip()
    return result


def check_identity(fields: dict[str, str], package: str, version: str, arch: str) -> tuple[str, str]:
    """Require exact binary identity and retain the separately declared source version."""
    if (fields.get("Package"), fields.get("Version"), fields.get("Architecture")) != (package, version, arch):
        raise ValueError("binary package identity differs from retained selection")
    source = fields.get("Source", package)
    match = re.fullmatch(r"([a-z0-9+.-]+)(?: \(([^)]+)\))?", source)
    if match is None:
        raise ValueError("unrecognized source identity")
    return match[1], match[2] or version


def select_binary(metadata: dict[str, Any], arch: str) -> str:
    matches = [row["hash"] for row in metadata["result"] if row["architecture"] == arch]
    if len(matches) != 1 or not re.fullmatch(r"[0-9a-f]{40}", matches[0]):
        raise ValueError("expected one binary for selected architecture")
    return str(matches[0])


def tar_members(data: bytes) -> dict[str, tuple[bytes | None, str | None]]:
    """Read archive bytes; retain links as links without following them on disk."""
    members: dict[str, tuple[bytes | None, str | None]] = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for item in archive:
            if item.isdir():
                continue
            name = safe_member(item.name)
            if name in members:
                raise ValueError("duplicate tar member")
            if item.isfile():
                stream = archive.extractfile(item)
                assert stream is not None
                members[name] = (stream.read(), None)
            elif item.issym() or item.islnk():
                members[name] = (None, item.linkname)
            else:
                raise ValueError("unsupported special tar member")
    return members


def select_sources(records: list[dict[str, Any]], source: str, version: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Require one correctly named DSC and Debian patch archive, with no duplicates."""
    if not records or len({row["name"] for row in records}) != len(records):
        raise ValueError("empty or duplicate source file inventory")
    if len({row["snapshot_sha1"] for row in records}) != len(records):
        raise ValueError("duplicate source file identities")
    for row in records:
        safe_filename(row["name"])
        if not isinstance(row["bytes"], int) or row["bytes"] <= 0:
            raise ValueError("invalid source file size")
    prefix = f"{source}_{version.split(':', 1)[-1]}"
    descriptors = [row for row in records if row["name"].endswith(".dsc")]
    patches = [row for row in records if ".debian.tar." in row["name"]]
    if len(descriptors) != 1 or descriptors[0]["name"] != prefix + ".dsc" or len(patches) != 1:
        raise ValueError("source descriptor or patch selection does not match expected identity")
    if not re.fullmatch(re.escape(prefix) + r"\.debian\.tar\.(xz|gz|bz2|zst)", patches[0]["name"]):
        raise ValueError("source patch filename does not match expected identity")
    originals = [row for row in records if row is not descriptors[0] and row is not patches[0]]
    upstream = version.split(":", 1)[-1].rsplit("-", 1)[0]
    original_pattern = re.escape(f"{source}_{upstream}") + r"\.orig(?:-[A-Za-z0-9.+~-]+)?\.tar\.(xz|gz|bz2|zst)"
    if not originals or any(not re.fullmatch(original_pattern, row["name"]) for row in originals):
        raise ValueError("original source archive selection does not match expected identity")
    return descriptors[0], patches[0]


def verify_dsc(data: bytes, source: str, version: str) -> dict[str, dict[str, Any]]:
    """Verify DSC identity and checksums without claiming PGP signature verification."""
    body = data.decode("utf-8")
    if body.startswith("-----BEGIN PGP SIGNED MESSAGE-----"):
        parts = body.split("\n\n", 1)
        if len(parts) != 2 or "\n-----BEGIN PGP SIGNATURE-----" not in parts[1]:
            raise ValueError("invalid clear-signed DSC envelope")
        body = parts[1].split("\n-----BEGIN PGP SIGNATURE-----", 1)[0]
        body = "\n".join(line.removeprefix("- ") for line in body.splitlines())
    fields = control_fields(body.encode())
    if (fields.get("Source"), fields.get("Version")) != (source, version):
        raise ValueError("DSC Source/Version differs from binary source identity")
    result: dict[str, dict[str, Any]] = {}
    for line in fields.get("Checksums-Sha256", "").splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]) or not parts[1].isdigit():
            raise ValueError("invalid DSC Checksums-Sha256 record")
        digest, size, name = parts
        safe_filename(name)
        if name in result or int(size) <= 0:
            raise ValueError("duplicate or invalid DSC checksum entry")
        result[name] = {"sha256": digest, "bytes": int(size)}
    if not result:
        raise ValueError("empty DSC Checksums-Sha256 inventory")
    return result


def bind_source_files(records: list[dict[str, Any]], descriptor: str, checksums: dict[str, dict[str, Any]]) -> None:
    """Require the API archive set and sizes to equal the DSC's complete source set."""
    files = {row["name"]: row for row in records if row["name"] != descriptor}
    if len(files) != len(records) - 1 or set(files) != set(checksums):
        raise ValueError("source file set differs from DSC checksum inventory")
    if any(row["bytes"] != checksums[name]["bytes"] for name, row in files.items()):
        raise ValueError("source file size differs from DSC checksum inventory")


def verify_source_payload(data: bytes, name: str, checksums: dict[str, dict[str, Any]]) -> dict[str, bytes]:
    """Bind the patch bytes to the DSC and require a nonempty source notice."""
    expected = checksums[name]
    if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
        raise ValueError("source archive size/SHA256 differs from DSC")
    files = tar_members(data)
    notice = files.get("debian/copyright", (None, None))[0]
    if notice is None or not notice.strip():
        raise ValueError("required regular debian/copyright source notice was not recovered")
    return {name: content for name, (content, _) in files.items()
            if content is not None and "copyright" in Path(name).name.lower()}


class Downloads:
    """Bound aggregate downloaded bytes and retain each successful request receipt."""

    def __init__(self, output: Path, cache: Path | None = None) -> None:
        self.output = output
        self.cache = cache
        self.receipts: list[dict[str, Any]] = []
        self.used = sum(p.stat().st_size for p in output.parent.rglob("downloads/*") if p.is_file())
        self.cached: dict[str, dict[str, Any]] = {}
        if cache is not None:
            receipt = json.loads((cache / "receipt.json").read_bytes())
            for entry in receipt["downloads"]:
                if entry["url"] in self.cached:
                    raise ValueError("duplicate URL in retained download receipt")
                self.cached[entry["url"]] = entry

    def fetch(self, url: str, filename: str, maximum: int = 20_000_000) -> bytes:
        safe_filename(filename)
        available = min(maximum, LIMIT - self.used)
        if available <= 0:
            raise ValueError("aggregate download budget exhausted")
        target = self.output / "downloads" / filename
        if not target.resolve().is_relative_to(self.output.resolve()):
            raise ValueError("download filename escapes output directory")
        if target.exists():
            raise FileExistsError(target)
        if self.cache is not None:
            if url not in self.cached:
                raise ValueError("requested URL absent from offline cache; network fallback forbidden")
            entry = self.cached[url]
            cached_path = self.cache / entry["file"]
            if not cached_path.resolve().is_relative_to(self.cache.resolve()):
                raise ValueError("cached download path escapes receipt root")
            data = cached_path.read_bytes()
            if len(data) != entry["bytes"] or sha(data) != entry["sha256"] or len(data) > available:
                raise ValueError("offline cached download checksum/size/budget mismatch")
            write_new(target, data)
            self.used += len(data)
            self.receipts.append({**entry, "file": str(target.relative_to(self.output)), "acquisition": "verified-offline-copy"})
            return data
        context = ssl.create_default_context(cafile=certifi.where())
        with urlopen(url, context=context, timeout=60) as response:
            announced = response.headers.get("Content-Length")
            if announced and int(announced) > available:
                raise ValueError("response exceeds remaining download budget")
            data = response.read(available + 1)
            if len(data) > available:
                raise ValueError("response exceeds download budget")
            resolved = response.url
        self.used += len(data)
        write_new(target, data)
        self.receipts.append({"url": url, "resolved_url": resolved, "file": str(target.relative_to(self.output)),
                              "sha256": sha(data), "bytes": len(data)})
        return data

    def metadata(self, route: str, name: str) -> dict[str, Any]:
        result = json.loads(self.fetch(API + route, name, maximum=2_000_000))
        if not isinstance(result, dict):
            raise ValueError("snapshot metadata must be an object")
        return result

    def file(self, digest: str, filename: str) -> bytes:
        data = self.fetch(f"{API}/file/{digest}", filename)
        if hashlib.sha1(data).hexdigest() != digest:
            raise ValueError("snapshot file SHA1 mismatch")
        return data


def external_headers(worktree: Path) -> tuple[dict[str, list[str]], list[dict[str, str]]]:
    references: dict[str, list[str]] = {}
    bindings = []
    for package in ("numpy", "scipy", "scikit-learn"):
        path = worktree / f"provenance/license_audit/20261019/incorporation/{package}-linux-build-details.json.gz"
        data = path.read_bytes()
        details = json.loads(gzip.decompress(data))
        bindings.append({"path": str(path.relative_to(worktree)), "sha256": sha(data)})
        for record in details["inputs.json"]:
            if record["status"].startswith("external-"):
                references.setdefault(record["historical_path"], []).append(package)
    return references, bindings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", choices=PACKAGES, required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--package-inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offline-cache", type=Path,
                        help="Reverify retained downloads without any network fallback")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    downloads = Downloads(args.output, args.offline_cache)
    version, arch = PACKAGES[args.package]
    retained_inventory = args.package_inventory.read_bytes()
    expected_line = f"{args.package}{':arm64' if arch == 'arm64' else ''}\t{version}"
    if expected_line not in retained_inventory.decode().splitlines():
        raise ValueError("selected package/version absent from retained inventory")
    headers, detail_bindings = external_headers(args.worktree)
    record: dict[str, Any] = {"issue": 1457, "date": "2026-10-19", "package": args.package,
        "retained_version": version, "architecture": arch,
        "package_inventory_sha256": sha(retained_inventory), "input_details": detail_bindings,
        "generator_sha256": sha(Path(__file__).read_bytes()), "status": "incomplete",
        "verification_mode": "offline-reverification" if args.offline_cache else "network-recovery",
        "pgp_signature_verified": False,
        "historical_header_byte_equality_asserted": False, "legal_clearance_asserted": False,
        "limit": "Exact package/version correlation does not prove original installed header bytes or which inline/template code survived linking. Original /usr bytes were not retained. Source package notices do not alone decide compatibility or fulfil release obligations."}
    if args.offline_cache:
        record["prior_receipt"] = {"path": str(args.offline_cache / "receipt.json"),
                                   "sha256": sha((args.offline_cache / "receipt.json").read_bytes())}
    try:
        route = f"/mr/binary/{quote(args.package, safe='')}/{quote(version, safe='')}/binfiles"
        metadata = downloads.metadata(route, "binary-files.json")
        digest = select_binary(metadata, arch)
        info = downloads.metadata(f"/mr/file/{digest}/info", "binary-file-info.json")
        choices = {row["name"] for row in info["result"]}
        if len(choices) != 1:
            raise ValueError("ambiguous Debian binary filename")
        filename = choices.pop()
        payload = downloads.file(digest, filename)
        members = ar_members(payload)
        if members.get("debian-binary") != b"2.0\n":
            raise ValueError("unsupported Debian archive version")
        control_key, = [key for key in members if key.startswith("control.tar")]
        data_key, = [key for key in members if key.startswith("data.tar")]
        controls = tar_members(members[control_key])
        control, link = controls["control"]
        if control is None or link is not None:
            raise ValueError("missing regular package control record")
        fields = control_fields(control)
        source, source_version = check_identity(fields, args.package, version, arch)
        write_new(args.output / "control.txt", control)
        record["binary"] = {"file": filename, "snapshot_sha1": digest, "sha256": sha(payload), "bytes": len(payload)}
        record["source_package"] = {"name": source, "version": source_version}
        recovered = tar_members(members[data_key])
        matching, notices = [], []
        for name, (data, target) in sorted(recovered.items()):
            historical = "/" + name
            if historical in headers:
                entry: dict[str, Any] = {"path": historical, "consumers": sorted(set(headers[historical])),
                                         "historical_sha256": None, "status": "correlated-package-member"}
                if data is not None:
                    entry.update({"recovered_sha256": sha(data), "bytes": len(data)})
                    write_new(args.output / "matched-headers" / name, data)
                else:
                    entry.update({"link_target": target, "status": "package-symlink-unresolved"})
                matching.append(entry)
            if data is not None and name.startswith("usr/share/doc/") and Path(name).name.lower() == "copyright":
                write_new(args.output / "notices" / name, data)
                notices.append({"path": name, "sha256": sha(data), "bytes": len(data)})
        record["matched_external_headers"] = matching
        record["binary_copyright_files"] = notices
        route = f"/mr/package/{quote(source, safe='')}/{quote(source_version, safe='')}/srcfiles"
        source_meta = downloads.metadata(route, "source-files.json")
        source_hashes = [item["hash"] for item in source_meta["result"]]
        if not source_hashes or len(source_hashes) != len(set(source_hashes)) or any(
            not re.fullmatch(r"[0-9a-f]{40}", value) for value in source_hashes
        ):
            raise ValueError("empty, duplicate or invalid source file identities")
        source_files: list[dict[str, Any]] = []
        for number, item in enumerate(source_meta["result"]):
            source_hash = item["hash"]
            info = downloads.metadata(f"/mr/file/{source_hash}/info", f"source-file-info-{number}.json")
            names = {row["name"] for row in info["result"]}
            sizes = {row["size"] for row in info["result"]}
            if len(names) != 1 or len(sizes) != 1:
                raise ValueError("ambiguous source archive metadata")
            name, size = names.pop(), sizes.pop()
            source_files.append({"name": name, "bytes": size, "snapshot_sha1": source_hash, "downloaded": False})
        descriptor, patch = select_sources(source_files, source, source_version)
        dsc = downloads.file(descriptor["snapshot_sha1"], descriptor["name"])
        if len(dsc) != descriptor["bytes"]:
            raise ValueError("DSC file size differs from API metadata")
        checksums = verify_dsc(dsc, source, source_version)
        bind_source_files(source_files, descriptor["name"], checksums)
        descriptor.update({"downloaded": True, "sha256": sha(dsc), "source_version_verified": True})
        payload = downloads.file(patch["snapshot_sha1"], patch["name"])
        source_notices = verify_source_payload(payload, patch["name"], checksums)
        patch.update({"downloaded": True, "sha256": sha(payload), "dsc_sha256_verified": True,
                      "notice_files": [{"path": name, "sha256": sha(value), "bytes": len(value)}
                                       for name, value in sorted(source_notices.items())]})
        for name, value in source_notices.items():
            write_new(args.output / "source-notices" / name, value)
        for source_entry in source_files:
            if not source_entry["downloaded"]:
                source_entry.update({"skip_reason": "original source archive deliberately not downloaded; retained package headers and Debian notices are the bounded audit scope",
                                     "dsc_declared_sha256": checksums[source_entry["name"]]["sha256"],
                                     "archive_bytes_verified": False})
        record["source_files"] = source_files
        record["status"] = "correlated-package-and-source-records; historical-byte-equality-unverified"
    except (HTTPError, URLError, OSError, ValueError, KeyError) as error:
        record["failure"] = {"type": type(error).__name__, "message": str(error)}
    record["downloads"] = downloads.receipts
    write_new(args.output / "receipt.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps({"package": args.package, "status": record["status"], "headers": len(record.get("matched_external_headers", [])),
                      "downloaded_bytes": sum(row["bytes"] for row in downloads.receipts), "failure": record.get("failure")}))
    if "failure" in record:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
