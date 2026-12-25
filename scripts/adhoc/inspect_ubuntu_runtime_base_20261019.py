"""Inspect one pinned Ubuntu base layer passively for #1457; 2026-10-19.

Inputs: registry index/manifest/config/layer and retained runtime evidence.
Outputs: hash-bound raw metadata and a bounded base-correspondence packet.
No image loading, container execution, package installation or source-modification claim.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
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
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

import certifi

from assemble_notice_collection_1462 import relative, safe_path
from recover_debian_header_records_20261019 import control_fields
from review_header_symlink_targets_20261019 import resolve

Json = dict[str, Any]
INDEX = "534baea6a22c03a63003dbc8dbe78fe34bc0d7e595d9a9dc9834884ff530eb55"
LAYER = "90812e242c93750dbd37ce847c7d3db62c2c53035367d1d89c61184f168f5d37"
DIFF_ID = "1e9178dc90058fa454a60803300219ee8c17e515be8718817ed824b96fa1207b"
VERSION = "14.2.0-4ubuntu2~24.04.1"
BASE = "provenance/license_alternatives/20261014-release-candidate"
SOURCES = {
    "setup/mga-permissive-linux-runtime-image-20261014.log":
        "d7a34baef5358351c838b7663c98f6b3b1bc7693554361098a0495db5ffe258a",
    "linux/aarch64/runtime-system-license-manifest.json":
        "d2fa8879db88bfae31138fdd19e22bfb3ff87e8e9e3e26adb75c240753de471a",
    "linux/aarch64/runtime-system-packages.txt":
        "a7f50d2a56c032dd908b526d0c626deaf3a0353bab8756d7e5a20397e7c81036",
    "linux/aarch64/runtime-image-provenance.json":
        "cbe0032032dee404d5899f95dc7b9dafc3418521aa9532ba9d27ba699fa4f837",
}
PACKAGES = ("libgcc-s1", "libstdc++6")
NATIVES = {
    "libgcc-s1": "usr/lib/aarch64-linux-gnu/libgcc_s.so.1",
    "libstdc++6": "usr/lib/aarch64-linux-gnu/libstdc++.so.6",
}
REGISTRY = "https://registry-1.docker.io/v2/library/ubuntu/"
TOKEN = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/ubuntu:pull"
ACCEPT = ", ".join((
    "application/vnd.oci.image.index.v1+json", "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.docker.distribution.manifest.v2+json",
))
MAX_LAYER = 50 * 1024 * 1024
MAX_EXPANDED = 250 * 1024 * 1024


def sha(raw: bytes) -> str:
    """Hash exact bytes."""
    return hashlib.sha256(raw).hexdigest()


def encoded(value: Any) -> bytes:
    """Serialize deterministic portable metadata."""
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def duplicate_safe(pairs: list[tuple[str, Any]]) -> Json:
    """Refuse ambiguous JSON keys."""
    result: Json = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parsed(raw: bytes) -> Any:
    """Parse without last-key-wins ambiguity."""
    return json.loads(raw, object_pairs_hook=duplicate_safe)


def digest(value: str) -> str:
    """Validate an exact SHA256 descriptor."""
    if not isinstance(value, str) or not re.fullmatch("sha256:[0-9a-f]{64}", value):
        raise ValueError("invalid SHA256 descriptor")
    return value[7:]


def descriptor(raw: bytes, row: Json) -> None:
    """Check payload bytes, never only a registry response header."""
    if sha(raw) != digest(row["digest"]) or len(raw) != row["size"]:
        raise ValueError("descriptor payload hash/size differs")


def arm64(index: Json) -> Json:
    """Select exactly one Linux ARM64 variant without tag or platform fallback."""
    if index.get("schemaVersion") != 2:
        raise ValueError("index schema differs")
    rows = [r for r in index["manifests"] if r.get("platform", {}).get("os") == "linux"
            and r.get("platform", {}).get("architecture") == "arm64"
            and r.get("platform", {}).get("variant", "v8") == "v8"]
    if len(rows) != 1:
        raise ValueError("unique Linux ARM64 descriptor required")
    return rows[0]


def chain(index: bytes, manifest: bytes, config: bytes, index_sha: str,
          layer_sha: str) -> dict[str, Any]:
    """Validate the unique Linux ARM64, single-layer descriptor chain."""
    if sha(index) != index_sha:
        raise ValueError("pinned index identity differs")
    selected = arm64(parsed(index))
    descriptor(manifest, selected)
    m, c = parsed(manifest), parsed(config)
    if m.get("schemaVersion") != 2 or len(m["layers"]) != 1:
        raise ValueError("only the recorded single-layer manifest is supported")
    descriptor(config, m["config"])
    layer = m["layers"][0]
    if (digest(layer["digest"]) != layer_sha or not 0 < layer["size"] <= MAX_LAYER
            or layer["mediaType"] not in (
                "application/vnd.oci.image.layer.v1.tar+gzip",
                "application/vnd.docker.image.rootfs.diff.tar.gzip",
            )):
        raise ValueError("recorded gzip layer identity differs")
    if (c.get("os"), c.get("architecture")) != ("linux", "arm64"):
        raise ValueError("config platform differs")
    if c["rootfs"].get("type") != "layers" or len(c["rootfs"]["diff_ids"]) != 1:
        raise ValueError("only one uncompressed layer diff ID is supported")
    return {"selected_descriptor": selected, "config_descriptor": m["config"],
            "layer_descriptor": layer, "diff_id": digest(c["rootfs"]["diff_ids"][0]),
            "config_created": c.get("created")}


def layer_members(raw: bytes, compressed_sha: str, diff_id: str,
                  names: list[str]) -> dict[str, Any]:
    """Read selected archive-contained regular/link targets without extraction."""
    if len(raw) > MAX_LAYER or sha(raw) != compressed_sha:
        raise ValueError("compressed layer identity differs")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        plain = stream.read(MAX_EXPANDED + 1)
    if len(plain) > MAX_EXPANDED or sha(plain) != diff_id:
        raise ValueError("uncompressed layer diff ID differs")
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        members: dict[str, tarfile.TarInfo] = {}
        for item in archive:
            name = item.name
            while name.startswith("./"):
                name = name[2:]
            if name in ("", ".") and item.isdir():
                continue
            p = PurePosixPath(name)
            if (p.is_absolute() or ".." in p.parts or "\\" in name or "\x00" in name
                    or not p.parts or p.as_posix() in members):
                raise ValueError("unsafe or duplicate layer member")
            if any(part.startswith(".wh.") for part in p.parts):
                raise ValueError("whiteout requires unsupported overlay interpretation")
            members[p.as_posix()] = item
        selected: Json = {}
        if not names or len(set(names)) != len(names):
            raise ValueError("nonempty unique selected members required")
        for name in names:
            target, links = resolve(members, name)
            item = members[target]
            if item.size > 8 * 1024 * 1024:
                raise ValueError("selected member exceeds finite inspection bound")
            source = archive.extractfile(item)
            if source is None:
                raise ValueError("selected regular member unavailable")
            data = source.read()
            if len(data) != item.size:
                raise ValueError("truncated selected member")
            selected[name] = {
                "resolved_member": target, "links": links, "sha256": sha(data),
                "bytes": len(data), "data": data,
            }
        return selected


class RegistryRedirect(HTTPRedirectHandler):
    """Keep transport encrypted and never forward bearer credentials cross-host."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> Any:
        parsed_url = urlsplit(newurl)
        if parsed_url.scheme != "https" or parsed_url.username or parsed_url.password:
            raise ValueError("unencrypted or credential-bearing redirect refused")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is None:
            raise ValueError("unsupported registry redirect")
        if parsed_url.netloc != urlsplit(req.full_url).netloc:
            redirected.remove_header("Authorization")
        return redirected


def portable_url(url: str) -> str:
    """Exclude signed query parameters and credentials from retained acquisition metadata."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.hostname or "", parts.path, "", ""))


class Fetch:
    """Fetch only digest-addressed registry objects; tokens remain in memory."""

    def __init__(self, output: Path, cache: Path | None) -> None:
        self.output, self.cache = output, cache
        self.records: list[Json] = []
        self.token: str | None = None
        self.opener = build_opener(
            RegistryRedirect(), HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where()))
        )

    def get(self, kind: str, expected: str, limit: int) -> bytes:
        """Read one bounded verified object and keep acquisition versus replay distinct."""
        if kind not in ("manifests", "blobs") or not re.fullmatch("[0-9a-f]{64}", expected):
            raise ValueError("invalid fixed registry object")
        filename = expected + (".json" if limit <= 1024 * 1024 else ".tar.gz")
        url = REGISTRY + kind + "/sha256:" + expected
        if self.cache is not None:
            path = self.cache / filename
            safe_path(path)
            if path.stat().st_size > limit:
                raise ValueError("cached registry object exceeds size bound")
            raw = path.read_bytes()
            record = {"mode": "offline-replay", "expected_registry_url": url}
        else:
            if self.token is None:
                with self.opener.open(Request(TOKEN), timeout=60) as response:
                    token_raw = response.read(65537)
                if len(token_raw) > 65536:
                    raise ValueError("token response oversized")
                token = parsed(token_raw)
                self.token = token.get("token", token.get("access_token"))
                if not isinstance(self.token, str) or not self.token:
                    raise ValueError("registry did not return a bearer token")
            req = Request(url, headers={"Authorization": "Bearer " + self.token, "Accept": ACCEPT})
            with self.opener.open(req, timeout=90) as response:
                if urlsplit(response.url).scheme != "https":
                    raise ValueError("registry response is not HTTPS")
                raw = response.read(limit + 1)
                final_url = portable_url(response.url)
            record = {"mode": "registry-acquisition", "requested_url": url,
                      "final_url_without_query": final_url,
                      "retrieved_utc": datetime.now(timezone.utc).isoformat()}
        if len(raw) > limit or sha(raw) != expected:
            raise ValueError("retrieved registry payload hash/size differs")
        with (self.output / filename).open("xb") as stream:
            stream.write(raw)
        self.records.append({**record, "file": filename, "sha256": expected, "bytes": len(raw)})
        return raw


def retained(root: Path) -> tuple[dict[str, bytes], list[Json]]:
    """Bind exact original records without treating recorded versions as native hashes."""
    values, rows = {}, []
    for name, expected in SOURCES.items():
        path = root / BASE / name
        safe_path(path)
        raw = path.read_bytes()
        if sha(raw) != expected:
            raise ValueError("retained runtime record differs")
        values[name] = raw
        rows.append({"path": BASE + "/" + name, "sha256": expected, "bytes": len(raw),
                     "packet_path": "historical-records/" + name})
    return values, rows


def selected_names() -> list[str]:
    """Select only the two runtime libraries and their package records/notices."""
    names = ["var/lib/dpkg/status", *NATIVES.values()]
    for package in PACKAGES:
        names.extend((
            f"usr/share/doc/{package}/copyright",
            f"var/lib/dpkg/info/{package}:arm64.md5sums",
            f"var/lib/dpkg/info/{package}:arm64.list",
        ))
    return names


def package_report(selected: Json, old: dict[str, bytes]) -> tuple[list[Json], dict[str, bytes]]:
    """Relate base package/version/notice bytes without asserting final tested runtime equality."""
    fields = [control_fields(p.encode()) for p in selected["var/lib/dpkg/status"]["data"].decode().split("\n\n") if p.strip()]
    old_notices = parsed(old["linux/aarch64/runtime-system-license-manifest.json"])
    old_packages = dict(line.split("\t") for line in old["linux/aarch64/runtime-system-packages.txt"].decode().splitlines())
    rows, materials = [], {}
    for package in PACKAGES:
        matches = [p for p in fields if p.get("Package") == package]
        if len(matches) != 1:
            raise ValueError("package record missing or ambiguous")
        record = matches[0]
        if (record.get("Version"), record.get("Architecture"), record.get("Status")) != (
                VERSION, "arm64", "install ok installed"):
            raise ValueError("base package identity differs from recorded runtime")
        if old_packages[package + ":arm64"] != VERSION:
            raise ValueError("retained package version differs")
        native, notice = selected[NATIVES[package]], selected[f"usr/share/doc/{package}/copyright"]
        data = native["data"]
        if not (data[:6] == b"\x7fELF\x02\x01" and int.from_bytes(data[18:20], "little") == 183):
            raise ValueError("selected runtime member is not ELF64 little-endian AArch64")
        md5_member = f"var/lib/dpkg/info/{package}:arm64.md5sums"
        md5_rows = [line.split(maxsplit=1) for line in selected[md5_member]["data"].decode().splitlines()]
        matching = [r for r in md5_rows if r[1] == native["resolved_member"]]
        if len(matching) != 1 or matching[0][0] != hashlib.md5(data).hexdigest():
            raise ValueError("native member differs from in-layer package md5 inventory")
        prior = [n for n in old_notices if n["package"] == package]
        if len(prior) != 1 or prior[0]["version"] != VERSION or prior[0]["sha256"] != notice["sha256"]:
            raise ValueError("base copyright differs from retained runtime notice identity")
        notice_name = f"notices/{package}-copyright.txt"
        materials[notice_name] = notice["data"]
        materials[f"package-records/{package}.json"] = encoded(record)
        for suffix in ("md5sums", "list"):
            name = f"var/lib/dpkg/info/{package}:arm64.{suffix}"
            materials[f"package-records/{package}.{suffix}.txt"] = selected[name]["data"]
        rows.append({
            "package": package, "version": VERSION, "architecture": "arm64",
            "source_field": record.get("Source", package),
            "base_native_member": {k: v for k, v in native.items() if k != "data"},
            "requested_native_member": NATIVES[package],
            "base_copyright": {k: v for k, v in notice.items() if k != "data"},
            "notice_output": notice_name, "retained_runtime_notice": prior[0],
            "comparisons": {"package_version": "equal", "copyright_bytes": "equal-by-recorded-sha256",
                            "in_layer_package_md5_inventory": "equal",
                            "final_tested_runtime_native_bytes": "unverified",
                            "unmodified_upstream_gcc_source": "not-established"},
        })
    return rows, materials


def verify_packet(packet: Path, reviewed_receipt_sha: str) -> Json:
    """Check retained bytes against an independently reviewed receipt, without layer replay."""
    safe_path(packet)
    receipt_path = packet / "receipt.json"
    safe_path(receipt_path)
    raw = receipt_path.read_bytes()
    if sha(raw) != reviewed_receipt_sha:
        raise ValueError("independently reviewed receipt differs")
    record = parsed(raw)
    if record["candidate_executed"] is not False or record["legal_clearance"] is not False:
        raise ValueError("passive pending scope differs")
    if record["helper_sha256"] != sha(Path(__file__).read_bytes()):
        raise ValueError("producer differs from reviewed packet")
    found = set()
    for path in packet.rglob("*"):
        safe_path(path)
        if path.is_file():
            found.add(path.relative_to(packet).as_posix())
    if found != set(record["materials"]) | {"receipt.json"}:
        raise ValueError("retained packet inventory differs")
    for name, binding in record["materials"].items():
        relative(name)
        material = packet / name
        if material.stat().st_size != binding["bytes"] or sha(material.read_bytes()) != binding["sha256"]:
            raise ValueError("retained material identity differs")
    for name, expected in record["utility_sha256"].items():
        relative(name)
        if "/" in name or sha(Path(__file__).with_name(name).read_bytes()) != expected:
            raise ValueError("reused inspection utility differs")
    return {"status": "retained-packet-integrity-verified", "layer_bytes_rechecked": False,
            "final_runtime_bytes_verified": False, "legal_clearance": False}


def run(output: Path, evidence_root: Path, cache: Path | None, metadata_only: bool,
        acquisition: Path | None = None, acquisition_sha: str | None = None) -> None:
    """Run a metadata canary or the same finite path with the single layer inspected."""
    safe_path(output)
    if output.exists():
        raise FileExistsError(output)
    old, old_records = retained(evidence_root)
    buildlog = old["setup/mga-permissive-linux-runtime-image-20261014.log"].decode()
    if INDEX not in buildlog or LAYER not in buildlog:
        raise ValueError("retained build log lacks pinned base chain")
    runtime = parsed(old["linux/aarch64/runtime-image-provenance.json"])
    if (len(runtime) != 1 or runtime[0]["Architecture"] != "arm64"
            or runtime[0]["RootFS"]["Layers"][0] != "sha256:" + DIFF_ID):
        raise ValueError("retained runtime first layer correspondence differs")
    output.mkdir(parents=True)
    raw_dir = output / "raw"
    raw_dir.mkdir()
    fetch = Fetch(raw_dir, cache)
    index = fetch.get("manifests", INDEX, 1024 * 1024)
    selected = arm64(parsed(index))
    manifest = fetch.get("manifests", digest(selected["digest"]), 1024 * 1024)
    m = parsed(manifest)
    descriptor(manifest, selected)
    config = fetch.get("blobs", digest(m["config"]["digest"]), 1024 * 1024)
    validated = chain(index, manifest, config, INDEX, LAYER)
    if validated["diff_id"] != DIFF_ID:
        raise ValueError("base config differs from retained final-image first diff ID")
    materials: dict[str, bytes] = {}
    packages: list[Json] = []
    if not metadata_only:
        raw = fetch.get("blobs", LAYER, MAX_LAYER)
        descriptor(raw, validated["layer_descriptor"])
        selected_members = layer_members(raw, LAYER, DIFF_ID, selected_names())
        packages, materials = package_report(selected_members, old)
        materials["package-records/dpkg-status.txt"] = selected_members["var/lib/dpkg/status"]["data"]
    materials.update({
        "registry/index.json": index, "registry/arm64-manifest.json": manifest,
        "registry/config.json": config, "registry/current-read-receipt.json": encoded(fetch.records),
    })
    materials.update({"historical-records/" + name: raw for name, raw in old.items()})
    original_acquisition = None
    if acquisition is not None:
        if cache is None or acquisition_sha is None:
            raise ValueError("original acquisition reuse requires offline cache and independent receipt pin")
        safe_path(acquisition)
        original = acquisition.read_bytes()
        if sha(original) != acquisition_sha:
            raise ValueError("original acquisition receipt differs")
        original_rows = parsed(original)
        if not isinstance(original_rows, list):
            raise ValueError("original acquisition inventory must be a list")
        original_map = {row["file"]: row for row in original_rows}
        if len(original_map) != len(original_rows):
            raise ValueError("ambiguous original acquisition objects")
        for row in fetch.records:
            previous = original_map.get(row["file"], {})
            if (previous.get("sha256"), previous.get("bytes"), previous.get("mode"),
                    previous.get("requested_url")) != (
                        row["sha256"], row["bytes"], "registry-acquisition", row["expected_registry_url"]):
                raise ValueError("original acquisition object differs from rechecked bytes")
        materials["registry/original-acquisition.json"] = original
        original_acquisition = {
            "sha256": acquisition_sha,
            "scope": "recorded original registry retrieval; object bytes rechecked during this offline replay",
        }
    _, unchanged = retained(evidence_root)
    if unchanged != old_records:
        raise ValueError("retained evidence changed")
    packet = output / "packet"
    packet.mkdir()
    for name, data in materials.items():
        target = packet / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    utilities = ("review_header_symlink_targets_20261019.py",
                 "recover_debian_header_records_20261019.py", "assemble_notice_collection_1462.py")
    report = {
        "schema_version": 1, "issue": 1457, "status": "metadata-canary" if metadata_only else "base-image-correspondence",
        "index_sha256": INDEX, "manifest_sha256": sha(manifest), "config_sha256": sha(config),
        "layer_sha256": LAYER, "layer_diff_id": DIFF_ID, "chain": validated,
        "recorded_final_image_first_diff_id_matches_base": True,
        "retained_original_records": old_records, "packages": packages,
        "helper_sha256": sha(Path(__file__).read_bytes()),
        "utility_sha256": {name: sha(Path(__file__).with_name(name).read_bytes()) for name in utilities},
        "acquisition_receipt_sha256": sha(encoded(fetch.records)),
        "original_acquisition": original_acquisition,
        "materials": {name: {"sha256": sha(data), "bytes": len(data)} for name, data in sorted(materials.items())},
        "candidate_executed": False, "legal_clearance": False,
        "limits": [
            "Digest-pinned base-image files are not measurements of the final tested runtime.",
            "Package and copyright correspondence does not prove unmodified upstream GCC source.",
            "In-layer package metadata is not independently authenticated package-source/signature evidence.",
            "Later installation scripts and layer changes remain outside this finite base inspection.",
            "No image was loaded and no native member was executed.",
        ],
        "registry_protocol_sources": [
            "https://docs.docker.com/reference/api/registry/latest/",
            "https://docs.docker.com/reference/api/registry/auth/",
        ],
    }
    (output / "acquisition.json").write_bytes(encoded(fetch.records))
    (packet / "receipt.json").write_bytes(encoded(report))
    print(json.dumps({"status": report["status"], "packages": len(packages),
                      "layer_inspected": not metadata_only,
                      "layer_downloaded": not metadata_only and cache is None,
                      "candidate_executed": False}))


def main() -> None:
    """Read only bounded registry objects and write new owned output paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--metadata-only", action="store_true")
    parser.add_argument("--acquisition-receipt", type=Path)
    parser.add_argument("--acquisition-receipt-sha")
    parser.add_argument("--reviewed-receipt-sha")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    safe_path(args.output)
    output = args.output.absolute()
    if args.reviewed_receipt_sha:
        if any((args.evidence_root, args.cache, args.metadata_only, args.acquisition_receipt,
                args.acquisition_receipt_sha)):
            parser.error("retained verification must be separate from inspection")
        print(json.dumps(verify_packet(output, args.reviewed_receipt_sha), sort_keys=True))
        return
    if args.evidence_root is None:
        parser.error("--evidence-root is required for inspection")
    if bool(args.acquisition_receipt) != bool(args.acquisition_receipt_sha):
        parser.error("original acquisition receipt and pin are required together")
    if not output.is_relative_to(repo / "tmp") or ".." in output.parts:
        raise ValueError("output must be new owned repository scratch")
    try:
        run(output, args.evidence_root, args.cache, args.metadata_only,
            args.acquisition_receipt, args.acquisition_receipt_sha)
    except HTTPError as error:
        raise SystemExit(f"registry HTTP operation failed: status={error.code}") from None
    except URLError as error:
        raise SystemExit(f"registry network operation failed: reason_type={type(error.reason).__name__}") from None


if __name__ == "__main__":
    main()
