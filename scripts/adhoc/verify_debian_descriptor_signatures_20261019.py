#!/usr/bin/env python3
"""Authenticate retained Debian DSC signatures for #1457, 2026-10-19.

Inputs: pinned recovery receipts/DSCs; exact-fingerprint official Debian key responses.
Outputs: exclusive owned raw verification evidence and fingerprint-only public receipts.
No installation, candidate execution, user keyring, keyserver daemon or historical rebuild.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

import certifi


RECEIPT_BASE = Path("provenance/license_audit/20261019/debian-headers")
PACKAGES = {
    "libc6-dev": ("376aed6043d126dc8fabad653663829e2890f2f990be94b3ec31b4cdaabf5063", "52BC8695BE34F90AD7D40CB81388C0F899E8336B"),
    "libclang-common-19-dev": ("1694158baf129c87bde0e5781b94d20115492e66935b9cca7c9eca3394b3ee02", "B60DB5994D39BEC4D1A95CCF7E6528DA752F1BE1"),
    "libstdc++-14-dev": ("594bcb219d5d0f892d4d1d613204c2c29b0e468bbc3ddc0ca3c1034590eee0e9", "D56571B88A8BBAF140BF63D6BD7EAA60778FA6F5"),
    "linux-libc-dev": ("c3a2c2857e76e8606a476d22f196e0dad3fa3591f0b2384fa559056188dde976", "4644409808C171E05531DDEE054CB8F31343CF44"),
}
REPLAY_RECEIPT_PINS = {
    "db8e56518aeb41c61ff54f3c74430c7bec111d402a2637e60ba3f05cc25912e7",
    "da3123f47545cdf2417eb80610972e06deb5159616950b4b93ff78faa6c25773",
}
BAD_STATUS = {
    "BADSIG", "ERRSIG", "NO_PUBKEY", "EXPSIG", "EXPKEYSIG", "REVKEYSIG",
    "KEYEXPIRED", "SIGEXPIRED", "KEYREVOKED", "NODATA", "FAILURE", "ERROR",
    "BADARMOR", "UNEXPECTED", "TRUNCATED", "DECRYPTION_FAILED",
}
LIMITS = [
    "Authenticates only these exact source descriptors against keys retrieved from the official current Debian developer/maintainer key service over HTTPS.",
    "Current key-service membership does not independently establish historical membership or a complete historical revocation timeline.",
    "Does not verify source archive payloads, Debian binary-package publisher signatures, original installed headers, build execution, or final incorporated source.",
    "Previous recovery receipts remain unchanged; this is a later signature-verification supplement, not a historical build receipt.",
    "The recorded DSC SHA256 binds the entire retained file. OpenPGP authenticates the canonicalized cleartext descriptor/checksum inventory, not every byte of its ASCII armor or transport formatting.",
    "Offline replay retains the original key-acquisition time and response. It checks expiry at replay time but does not refresh later revocations or current Debian keyring membership.",
]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def write_json(path: Path, data: Any) -> None:
    write_new(path, (json.dumps(data, sort_keys=True, indent=2) + "\n").encode())


def require_fingerprint(value: str) -> str:
    if not re.fullmatch(r"[0-9A-F]{40}", value):
        raise ValueError("expected a complete uppercase v4 signing fingerprint")
    return value


def parse_status(status: str, returncode: int, expected_signing: str, expected_primary: str, *, now: int | None = None) -> dict[str, Any]:
    """Accept one strong, current, exact-fingerprint signature and no failure statuses."""
    require_fingerprint(expected_signing)
    require_fingerprint(expected_primary)
    now = int(time.time()) if now is None else now
    records = [line[len("[GNUPG:] "):].split() for line in status.splitlines() if line.startswith("[GNUPG:] ")]
    if returncode != 0 or any(row and row[0] in BAD_STATUS for row in records):
        raise ValueError("GnuPG verification failed or reported an invalid signature/key status")
    valid = [row[1:] for row in records if row and row[0] == "VALIDSIG"]
    if len(valid) != 1 or len(valid[0]) not in {9, 10}:
        raise ValueError("expected exactly one complete VALIDSIG status")
    row = valid[0]
    primary = row[9] if len(row) == 10 else row[0]
    if row[0] != expected_signing or primary != expected_primary:
        raise ValueError("signature fingerprint differs from independently expected key binding")
    created, expires = int(row[2]), int(row[3])
    if created <= 0 or created > now or (expires and expires <= now):
        raise ValueError("future or expired signature")
    if row[4] != "4" or row[7] not in {"8", "9", "10", "11"} or row[8] != "01":
        raise ValueError("unsupported signature version, weak digest or non-text signature class")
    return {
        "signature_verified": True, "signing_fingerprint": row[0],
        "primary_fingerprint": primary, "signature_created_unix": created,
        "signature_expires_unix": expires, "signature_version": int(row[4]),
        "public_key_algorithm": int(row[6]), "hash_algorithm": int(row[7]),
        "signature_class": row[8], "verification_returncode": returncode,
        "observed_status_tags": sorted({item[0] for item in records if item}),
    }


def parse_key_inventory(listing: str, expected: str, *, now: int | None = None) -> dict[str, Any]:
    """Bind the requested signing fingerprint to one returned primary key, without IDs."""
    require_fingerprint(expected)
    now = int(time.time()) if now is None else now
    current: dict[str, Any] | None = None
    entries: list[dict[str, Any]] = []
    primary: str | None = None
    for line in listing.splitlines():
        fields = line.split(":")
        if fields[0] in {"pub", "sub"}:
            if len(fields) < 12:
                raise ValueError("truncated published key inventory")
            current = {"kind": fields[0], "validity": fields[1], "created_unix": int(fields[5] or 0),
                       "expires_unix": int(fields[6] or 0), "capabilities": fields[11]}
        elif fields[0] == "fpr" and current is not None:
            fingerprint = require_fingerprint(fields[9])
            if current["kind"] == "pub":
                if primary is not None:
                    raise ValueError("more than one published primary key")
                primary = fingerprint
            if primary is None:
                raise ValueError("subkey precedes primary key")
            current.update(fingerprint=fingerprint, primary_fingerprint=primary)
            entries.append(current)
            current = None
    matches = [entry for entry in entries if entry["fingerprint"] == expected]
    if len(matches) != 1 or primary is None:
        raise ValueError("published key does not contain exactly the requested signing fingerprint")
    relevant = [entry for entry in entries if entry["fingerprint"] in {primary, expected}]
    for entry in relevant:
        if (entry["validity"] in {"r", "e", "d", "i"} or "D" in entry["capabilities"]
                or entry["created_unix"] > now or (entry["expires_unix"] and entry["expires_unix"] <= now)):
            raise ValueError("published signing/primary key is revoked, expired, disabled or invalid")
    if "s" not in matches[0]["capabilities"]:
        raise ValueError("requested key has no signing capability")
    return {"primary_fingerprint": primary, "signing_fingerprint": expected, "signing_key_kind": matches[0]["kind"], "relevant_keys": relevant}


def require_key_url(url: str, fingerprint: str) -> None:
    """Permit only HTTPS full-fingerprint lookup on the official key service."""
    require_fingerprint(fingerprint)
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname != "keyring.debian.org" or parts.port not in {None, 443}
            or parts.username or parts.password or parts.fragment or parts.path != "/pks/lookup"
            or parse_qs(parts.query) != {"op": ["get"], "search": ["0x" + fingerprint]}):
        raise ValueError("key URL must be the exact official HTTPS full-fingerprint lookup")


class KeyRedirectGuard(HTTPRedirectHandler):
    def __init__(self, fingerprint: str):
        self.fingerprint = fingerprint
        super().__init__()

    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Request | None:
        require_key_url(newurl, self.fingerprint)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_key(fingerprint: str, output: Path) -> dict[str, Any]:
    """Retain bounded official public-key response; no keyring import or key daemon."""
    url = "https://keyring.debian.org/pks/lookup?op=get&search=0x" + require_fingerprint(fingerprint)
    require_key_url(url, fingerprint)
    context = ssl.create_default_context(cafile=certifi.where())
    opener = build_opener(HTTPSHandler(context=context), KeyRedirectGuard(fingerprint))
    with opener.open(Request(url, headers={"User-Agent": "MGA-retained-source-signature-audit/1"}), timeout=60) as response:
        require_key_url(response.geturl(), fingerprint)
        data = response.read(2_000_001)
        if len(data) > 2_000_000 or b"-----BEGIN PGP PUBLIC KEY BLOCK-----" not in data:
            raise ValueError("oversized or non-OpenPGP key response")
        result = {"url": url, "resolved_url": response.geturl(), "http_status": response.status,
                  "retrieved_utc": datetime.now(timezone.utc).isoformat(), "bytes": len(data), "sha256": digest(data),
                  "trust_basis": "HTTPS response from official current Debian developer/maintainer key service; full fingerprint checked separately"}
    write_new(output / "published-key.asc", data)
    write_json(output / "key-acquisition.json", result)
    return result


def replay_key_cache(cache: Path, package: str, fingerprint: str, output: Path) -> dict[str, Any]:
    """Reuse only an exact previously acquired key response bound to a fixed receipt pin."""
    raw = (cache / "receipt.json").read_bytes()
    receipt_hash = digest(raw)
    if receipt_hash not in REPLAY_RECEIPT_PINS:
        raise ValueError("offline acquisition receipt is not an independently pinned first-run receipt")
    prior = json.loads(raw)
    rows = [row for row in prior["packages"] if row["package"] == package]
    if len(rows) != 1 or rows[0]["expected_signing_fingerprint"] != fingerprint:
        raise ValueError("offline key selection differs from expected package/signing fingerprint")
    if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]*", package):
        raise ValueError("unsafe package key-cache path")
    acquisition = dict(rows[0]["key_acquisition"])
    require_key_url(acquisition["url"], fingerprint)
    require_key_url(acquisition["resolved_url"], fingerprint)
    data = (cache / package / "published-key.asc").read_bytes()
    if len(data) != acquisition["bytes"] or digest(data) != acquisition["sha256"]:
        raise ValueError("offline public-key response differs from pinned official acquisition")
    acquisition["offline_replay"] = {
        "source_receipt_sha256": receipt_hash,
        "replayed_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "copied exact earlier HTTPS key response; decoding, key-state inspection and native signature verification are rerun",
    }
    write_new(output / "published-key.asc", data)
    write_json(output / "key-acquisition.json", acquisition)
    return acquisition


def run_recorded(command: list[str], output: Path, stem: str) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(command, capture_output=True, check=False, timeout=60)
    write_new(output / (stem + ".stdout"), result.stdout)
    write_new(output / (stem + ".stderr"), result.stderr)
    write_json(output / (stem + ".command.json"), {"command": command, "returncode": result.returncode})
    return result


def verify_signature(descriptor: Path, keyring: Path, expected: str, primary: str, output: Path, gpgv: str) -> dict[str, Any]:
    """Run native gpgv using only an explicit keyring and an exclusive owned home."""
    output.mkdir(parents=True, exist_ok=False)
    home = output / "home"
    home.mkdir(mode=0o700)
    command = [gpgv, "--homedir", str(home.resolve()), "--keyring", str(keyring.resolve()), "--status-fd", "1", str(descriptor.resolve())]
    result = run_recorded(command, output, "gpgv")
    verified = parse_status(result.stdout.decode("utf-8"), result.returncode, expected, primary)
    verified["status_stdout_sha256"] = digest(result.stdout)
    verified["diagnostic_stderr_sha256"] = digest(result.stderr)
    return verified


def prepare_descriptor(repo: Path, retained: Path, package: str) -> tuple[Path, dict[str, Any]]:
    """Bind descriptor bytes to the reviewed immutable recovery receipt before network."""
    receipt_pin, fingerprint = PACKAGES[package]
    receipt_path = repo / RECEIPT_BASE / package / "receipt.json"
    raw = receipt_path.read_bytes()
    if digest(raw) != receipt_pin:
        raise ValueError("recovery receipt differs from independently pinned bytes")
    receipt = json.loads(raw)
    descriptors = [item for item in receipt["downloads"] if item["file"].endswith(".dsc")]
    if len(descriptors) != 1:
        raise ValueError("expected exactly one retained descriptor")
    row = descriptors[0]
    relative = Path(row["file"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("unsafe descriptor path")
    directory = "libstdcxx-14-dev" if package == "libstdc++-14-dev" else package
    descriptor = retained / directory / relative
    data = descriptor.read_bytes()
    if len(data) != row["bytes"] or digest(data) != row["sha256"]:
        raise ValueError("retained descriptor hash/size differs from reviewed receipt")
    return descriptor, {"package": package, "descriptor": str(Path(directory) / relative),
                        "descriptor_sha256": row["sha256"], "descriptor_bytes": row["bytes"],
                        "recovery_receipt": str(RECEIPT_BASE / package / "receipt.json"),
                        "recovery_receipt_sha256": receipt_pin, "expected_signing_fingerprint": fingerprint}


def verify_package(repo: Path, retained: Path, package: str, output: Path, gpg: str, gpgv: str, key_cache: Path | None = None) -> dict[str, Any]:
    descriptor, row = prepare_descriptor(repo, retained, package)
    output.mkdir(parents=True, exist_ok=False)
    acquisition = (fetch_key(row["expected_signing_fingerprint"], output) if key_cache is None
                   else replay_key_cache(key_cache, package, row["expected_signing_fingerprint"], output))
    home = output / "key-inspection-home"
    home.mkdir(mode=0o700)
    base = [gpg, "--no-options", "--batch", "--no-autostart", "--homedir", str(home.resolve())]
    keyring = output / "published-key.gpg"
    dearmor = run_recorded(base + ["--output", str(keyring.resolve()), "--dearmor", str((output / "published-key.asc").resolve())], output, "dearmor")
    if dearmor.returncode != 0:
        raise ValueError("GnuPG public-key decoding failed; inspect private raw diagnostics")
    listing = run_recorded(base + ["--with-colons", "--fixed-list-mode", "--with-fingerprint", "--with-subkey-fingerprint", "--show-keys", str(keyring.resolve())], output, "key-inventory")
    if listing.returncode != 0:
        raise ValueError("GnuPG public-key inspection failed; inspect private raw diagnostics")
    binding = parse_key_inventory(listing.stdout.decode(), row["expected_signing_fingerprint"])
    result = verify_signature(descriptor, keyring, row["expected_signing_fingerprint"], binding["primary_fingerprint"], output / "verification", gpgv)
    if digest(descriptor.read_bytes()) != row["descriptor_sha256"]:
        raise ValueError("descriptor changed during verification")
    row.update(key_acquisition=acquisition, key_binding=binding, verification=result,
               keyring_sha256=digest(keyring.read_bytes()), status="signature-verified",
               key_state_check="gpg --show-keys machine-readable primary/signing-key revocation, expiry and capabilities checked separately from gpgv",
               signature_scope="OpenPGP canonicalized cleartext descriptor and its declared checksum inventory",
               whole_file_sha256_scope="entire retained DSC, including armor; separate from signature coverage",
               source_archive_payloads_verified_by_this_check=False)
    write_json(output / "public-receipt.json", row)
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--package", action="append", choices=sorted(PACKAGES), required=True)
    parser.add_argument("--key-cache", type=Path, help="Offline replay of a pinned original canary/remaining raw run; never arbitrary key material")
    args = parser.parse_args()
    if len(args.package) != len(set(args.package)):
        parser.error("duplicate package selection")
    gpg, gpgv = shutil.which("gpg"), shutil.which("gpgv")
    if gpg is None or gpgv is None:
        parser.error("existing gpg and gpgv are required; no tools are installed by this helper")
    args.output.mkdir(parents=True, exist_ok=False)
    result: dict[str, Any] = {"schema_version": 1, "issue": 1457, "status": "incomplete", "limits": LIMITS,
                              "started_utc": datetime.now(timezone.utc).isoformat(), "helper_sha256": digest(Path(__file__).read_bytes()),
                              "packages": [], "rpm_signatures_verified": False}
    for executable in (gpg, gpgv):
        version = run_recorded([executable, "--version"], args.output, Path(executable).name + "-version")
        if version.returncode:
            raise ValueError("verification tool version inspection failed")
        result[Path(executable).name] = {"path": executable, "sha256": digest(Path(executable).read_bytes()),
                                       "version": version.stdout.decode().splitlines()[0]}
    try:
        for package in args.package:
            result["packages"].append(verify_package(args.repo_root, args.retained_root, package, args.output / package, gpg, gpgv, args.key_cache))
        result["status"] = "selected-descriptor-signatures-verified"
    finally:
        result["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(args.output / "receipt.json", result)
    print(json.dumps({"status": result["status"], "packages": [row["package"] for row in result["packages"]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
