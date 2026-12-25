#!/usr/bin/env python3
"""Authenticate the retained LLVM 23.1.3 archive for #1457, 2026-10-19.

Inputs: exact retained source archive, small official release metadata/keyset/signature.
Outputs: new owned raw evidence and fingerprint-only receipts. No installation, build,
candidate execution, user keyring, daemon, or claim of historical source consumption.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import time
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

import certifi

from scripts.adhoc.assemble_notice_collection_1462 import digest, file_digest, safe_path

Json = dict[str, Any]
SOURCE_NAME = "llvm-project-23.1.3.src.tar.xz"
SOURCE_SHA = "c44186a7762ed28954be72e5ff6df9808e0779d4f1bf014ecc4e7e211d31ee34"
URLS = {
    "index": "https://releases.llvm.org/",
    "keys": "https://releases.llvm.org/release-keys.asc",
    "release": "https://api.github.com/repos/llvm/llvm-project/releases/tags/llvmorg-23.1.3",
    "signature": "https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.3/" + SOURCE_NAME + ".sig",
}
FILENAMES = {"index": "release-index.html", "keys": "release-keys.asc", "release": "release-metadata.json", "signature": SOURCE_NAME + ".sig"}
BAD_STATUS = {"BADSIG", "ERRSIG", "NO_PUBKEY", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "KEYEXPIRED", "SIGEXPIRED", "KEYREVOKED", "NODATA", "FAILURE", "ERROR", "BADARMOR", "UNEXPECTED", "TRUNCATED"}
LIMITS = [
    "Authenticates only the exact retained source archive against a key in the official LLVM HTTPS-published release key set.",
    "Official HTTPS key publication is the trust basis, not a user keyring ownertrust decision or an independently established personal identity.",
    "Current key metadata is checked separately because gpgv does not itself enforce key expiry or revocation; this is not a complete historical revocation timeline.",
    "Offline replay uses the same retained key response and acquisition time; it checks current expiry without fetching later revocations or key-set changes.",
    "Binary detached signature class 00 covers exact source archive bytes, not the separately hashed signature transport or release metadata.",
    "This does not authenticate Homebrew bottles, prove historical source consumption, select static objects, establish complete incorporation, or elect a licence/delivery route.",
]


def write_new(path: Path, raw: bytes) -> None:
    safe_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def write_json(path: Path, value: Any) -> None:
    write_new(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def fingerprint(value: str) -> str:
    if not re.fullmatch(r"[0-9A-F]{40}", value):
        raise ValueError("complete uppercase v4 fingerprint required")
    return value


def bind_source(path: Path) -> Json:
    observed = file_digest(path)
    if observed != SOURCE_SHA:
        raise ValueError("retained source identity differs from reviewed archive pin")
    return {"filename": SOURCE_NAME, "sha256": observed, "bytes": path.stat().st_size}


def parse_status(status: str, returncode: int, signing: str, primary: str, *, now: int | None = None) -> Json:
    """Require one strong class-00 signature and exact full signing/primary identities."""
    fingerprint(signing)
    fingerprint(primary)
    now = int(time.time()) if now is None else now
    rows = [line[9:].split() for line in status.splitlines() if line.startswith("[GNUPG:] ")]
    if returncode or any(row and row[0] in BAD_STATUS for row in rows):
        raise ValueError("native signature verification failed or reported an invalid status")
    values = [row[1:] for row in rows if row and row[0] == "VALIDSIG"]
    if len(values) != 1 or len(values[0]) not in {9, 10}:
        raise ValueError("exactly one complete VALIDSIG required")
    row = values[0]
    actual_primary = row[9] if len(row) == 10 else row[0]
    if row[0] != signing or actual_primary != primary:
        raise ValueError("signature fingerprint differs from expected official-key binding")
    created, expires = int(row[2]), int(row[3])
    if created <= 0 or created > now or (expires and expires <= now):
        raise ValueError("future or expired signature")
    if row[4] != "4" or row[7] not in {"8", "9", "10", "11"} or row[8] != "00":
        raise ValueError("binary detached class 00, v4 and strong digest required")
    return {"signature_verified": True, "signing_fingerprint": signing, "primary_fingerprint": primary,
            "signature_created_unix": created, "signature_expires_unix": expires, "signature_class": row[8],
            "signature_version": int(row[4]), "public_key_algorithm": int(row[6]), "hash_algorithm": int(row[7]),
            "verification_returncode": returncode, "observed_status_tags": sorted({row[0] for row in rows if row})}


def inspect_keys(listing: str, signing: str, *, now: int | None = None) -> Json:
    """Find one signing key in a multi-primary official key set and check its binding/state."""
    fingerprint(signing)
    now = int(time.time()) if now is None else now
    entries: list[Json] = []
    current: Json | None = None
    primary: str | None = None
    for line in listing.splitlines():
        fields = line.split(":")
        if fields[0] in {"pub", "sub"}:
            if current is not None or len(fields) < 12:
                raise ValueError("incomplete key inventory")
            current = {"kind": fields[0], "validity": fields[1], "created_unix": int(fields[5] or 0),
                       "expires_unix": int(fields[6] or 0), "capabilities": fields[11]}
        elif fields[0] == "fpr" and current is not None:
            key_fingerprint = fingerprint(fields[9])
            if current["kind"] == "pub":
                primary = key_fingerprint
            if primary is None:
                raise ValueError("subkey without primary")
            current.update(fingerprint=key_fingerprint, primary_fingerprint=primary)
            entries.append(current)
            current = None
    if current is not None or len({item["fingerprint"] for item in entries}) != len(entries):
        raise ValueError("incomplete or duplicate key identity")
    selected = [item for item in entries if item["fingerprint"] == signing]
    if len(selected) != 1:
        raise ValueError("official key set lacks exactly one expected signing fingerprint")
    primary = selected[0]["primary_fingerprint"]
    relevant = [item for item in entries if item["fingerprint"] in {primary, signing}]
    for item in relevant:
        if (item["validity"] in {"r", "e", "d", "i"} or "D" in item["capabilities"] or item["created_unix"] <= 0
                or item["created_unix"] > now or (item["expires_unix"] and item["expires_unix"] <= now)):
            raise ValueError("selected signing/primary key is revoked, expired, disabled or invalid")
    if "s" not in selected[0]["capabilities"]:
        raise ValueError("selected key lacks signing capability")
    return {"primary_fingerprint": primary, "signing_fingerprint": signing,
            "signing_key_kind": selected[0]["kind"], "relevant_keys": relevant,
            "key_validity_scope": "self-signature-derived key metadata; no ownertrust or historical membership conclusion"}


def signature_issuer(packet_listing: str) -> str:
    """Read a candidate full issuer identifier; this is not signature authentication."""
    matches = re.findall(r"issuer fpr v4 ([A-F0-9]{40})", packet_listing)
    if len(matches) != 1:
        raise ValueError("signature must claim exactly one complete issuer fingerprint")
    return fingerprint(matches[0])


def require_url(url: str, role: str, *, redirected: bool = False) -> None:
    """Restrict official HTTPS endpoints and GitHub's release-asset redirect service."""
    if role not in URLS:
        raise ValueError("unknown acquisition role")
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.port not in {None, 443} or parts.username or parts.password or parts.fragment):
        raise ValueError("official HTTPS acquisition required")
    if url == URLS[role]:
        return
    if (role == "signature" and redirected and parts.hostname == "release-assets.githubusercontent.com"
            and parts.path.startswith("/github-production-release-asset/")):
        return
    raise ValueError("endpoint or redirect differs from allowed official source")


class RedirectGuard(HTTPRedirectHandler):
    def __init__(self, role: str):
        self.role = role
        super().__init__()

    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Request | None:
        require_url(newurl, self.role, redirected=True)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def decode_response(raw: bytes, encoding: str, limit: int) -> bytes:
    """Decode a declared HTTP representation with a bounded expanded size."""
    if encoding in {"", "identity"}:
        decoded = raw
    elif encoding == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            decoded = stream.read(limit + 1)
    else:
        raise ValueError("unsupported HTTP content encoding")
    if not decoded or len(decoded) > limit:
        raise ValueError("empty or oversized decoded response")
    return decoded


def fetch(role: str, output: Path) -> Json:
    """Retain a bounded primary response, preserving time and hash without signed queries."""
    url = URLS[role]
    require_url(url, role)
    limit = 2_000_000 if role in {"index", "release"} else 500_000
    opener = build_opener(HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where())), RedirectGuard(role))
    with opener.open(Request(url, headers={"User-Agent": "MGA-source-authenticity-audit/1"}), timeout=60) as response:
        require_url(response.geturl(), role, redirected=True)
        wire = response.read(limit + 1)
        if not wire or len(wire) > limit or response.status != 200:
            raise ValueError("empty, oversized or unsuccessful primary response")
        encoding = response.headers.get("Content-Encoding", "identity").lower()
        raw = decode_response(wire, encoding, limit)
        resolved = urlsplit(response.geturl())
        record = {"url": url, "resolved_url_without_query": urlunsplit((resolved.scheme, resolved.netloc, resolved.path, "", "")),
                  "retrieved_utc": datetime.now(timezone.utc).isoformat(), "http_status": response.status,
                  "file": FILENAMES[role], "bytes": len(raw), "sha256": digest(raw),
                  "content_encoding": encoding,
                  "wire": {"file": FILENAMES[role] + ".wire", "bytes": len(wire), "sha256": digest(wire)}}
    write_new(output / FILENAMES[role], raw)
    write_new(output / (FILENAMES[role] + ".wire"), wire)
    write_json(output / (role + "-acquisition.json"), record)
    return record


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self.hrefs.extend(value for key, value in attrs if key == "href" and value is not None)


def validate_acquisition(directory: Path, records: Json) -> Json:
    """Bind official key linkage and the exact selected release asset metadata."""
    if set(records) != set(URLS):
        raise ValueError("complete acquisition role set required")
    for role, row in records.items():
        require_url(row["url"], role)
        require_url(row["resolved_url_without_query"], role, redirected=True)
        if row["file"] != FILENAMES[role] or row["http_status"] != 200:
            raise ValueError("acquisition role/file/status mismatch")
        safe_path(directory / FILENAMES[role])
        raw = (directory / FILENAMES[role]).read_bytes()
        if digest(raw) != row["sha256"] or len(raw) != row["bytes"]:
            raise ValueError("acquisition bytes differ from reviewed response")
        safe_path(directory / (FILENAMES[role] + ".wire"))
        wire = (directory / (FILENAMES[role] + ".wire")).read_bytes()
        if (row["wire"]["file"] != FILENAMES[role] + ".wire" or digest(wire) != row["wire"]["sha256"]
                or len(wire) != row["wire"]["bytes"]
                or decode_response(wire, row["content_encoding"], 2_000_000) != raw):
            raise ValueError("acquisition transport and decoded bytes differ")
    parser = Links()
    parser.feed((directory / FILENAMES["index"]).read_text())
    if not any(href in {URLS["keys"], "release-keys.asc", "/release-keys.asc"} for href in parser.hrefs):
        raise ValueError("official release page lacks expected release-keyset link")
    release = json.loads((directory / FILENAMES["release"]).read_bytes())
    if release["tag_name"] != "llvmorg-23.1.3" or release["draft"] is not False:
        raise ValueError("unexpected release identity")
    selected: Json = {}
    for role, name in (("source", SOURCE_NAME), ("signature", SOURCE_NAME + ".sig")):
        candidates = [item for item in release["assets"] if item["name"] == name]
        if len(candidates) != 1:
            raise ValueError("release requires exactly one selected source/signature asset")
        item = candidates[0]
        expected_url = URLS["signature"] if role == "signature" else URLS["signature"][:-4]
        if item["browser_download_url"] != expected_url:
            raise ValueError("selected asset URL differs from exact release path")
        expected_sha = SOURCE_SHA if role == "source" else records["signature"]["sha256"]
        if item.get("digest") != "sha256:" + expected_sha:
            raise ValueError("release asset digest differs from exact retained bytes")
        if role == "signature" and item["size"] != records["signature"]["bytes"]:
            raise ValueError("release signature size differs")
        selected[role] = {key: item[key] for key in ("id", "name", "size", "digest", "browser_download_url", "created_at", "updated_at")}
    return {"official_keyset_link_verified": True, "release_tag": release["tag_name"], "selected_release_assets": selected}


def run_recorded(command: list[str], output: Path, stem: str) -> subprocess.CompletedProcess[bytes]:
    run = subprocess.run(command, capture_output=True, timeout=120, check=False)
    write_new(output / (stem + ".stdout"), run.stdout)
    write_new(output / (stem + ".stderr"), run.stderr)
    write_json(output / (stem + ".command.json"), {"command": command, "returncode": run.returncode})
    return run


def verify_detached(source: Path, signature: Path, keys: Path, signing: str, primary: str, output: Path, gpgv: str) -> Json:
    """Verify detached bytes using only an explicit keyring in an exclusive owned home."""
    safe_path(output)
    output.mkdir(parents=True, exist_ok=False)
    home = output / "home"
    home.mkdir(mode=0o700)
    run = run_recorded([gpgv, "--homedir", str(home.resolve()), "--keyring", str(keys.resolve()), "--status-fd", "1",
                        str(signature.resolve()), str(source.resolve())], output, "gpgv")
    result = parse_status(run.stdout.decode(), run.returncode, signing, primary)
    result.update(status_sha256=digest(run.stdout), diagnostics_sha256=digest(run.stderr))
    return result


def tool_paths() -> tuple[str, str]:
    gpg, gpgv = shutil.which("gpg"), shutil.which("gpgv")
    if gpg is None or gpgv is None:
        raise ValueError("existing native gpg and gpgv are required; no installation attempted")
    return gpg, gpgv


def acquire(source: Path, output: Path) -> Json:
    """Fetch only small official metadata, public keys and detached signature, once."""
    source_record = bind_source(source)
    safe_path(output)
    output.mkdir(parents=True, exist_ok=False)
    responses = {role: fetch(role, output) for role in URLS}
    links = validate_acquisition(output, responses)
    if links["selected_release_assets"]["source"]["size"] != source_record["bytes"]:
        raise ValueError("source size differs from official release metadata")
    gpg, _ = tool_paths()
    home = output / "inspection-home"
    home.mkdir(mode=0o700)
    inspected = run_recorded([gpg, "--no-options", "--batch", "--no-autostart", "--homedir", str(home.resolve()),
                              "--list-packets", str((output / FILENAMES["signature"]).resolve())], output, "signature-packets")
    if inspected.returncode:
        raise ValueError("signature packet inspection failed; private raw evidence retained")
    issuer = signature_issuer(inspected.stdout.decode())
    if bind_source(source) != source_record:
        raise ValueError("source changed during acquisition")
    receipt = {"schema_version": 1, "issue": 1457, "status": "acquired-not-authenticated", "source": source_record,
               "responses": responses, "linkage": links, "candidate_signing_fingerprint": issuer,
               "candidate_scope": "unverified issuer claim from detached signature; must still verify against official published keys",
               "helper_sha256": file_digest(Path(__file__)), "limits": LIMITS}
    write_json(output / "acquisition.json", receipt)
    return receipt


def verify(source: Path, acquired: Path, acquisition_sha: str, signing: str, output: Path) -> Json:
    """Reverify exact acquired bytes offline without refreshing keys or changing old evidence."""
    source_record = bind_source(source)
    safe_path(acquired)
    safe_path(acquired / "acquisition.json")
    receipt_bytes = (acquired / "acquisition.json").read_bytes()
    if digest(receipt_bytes) != acquisition_sha:
        raise ValueError("acquisition receipt differs from independently reviewed pin")
    acquisition = json.loads(receipt_bytes)
    if acquisition["status"] != "acquired-not-authenticated" or acquisition["source"] != source_record:
        raise ValueError("acquisition source/scope differs")
    linkage = validate_acquisition(acquired, acquisition["responses"])
    if acquisition["candidate_signing_fingerprint"] != fingerprint(signing) or acquisition["linkage"] != linkage:
        raise ValueError("reviewed acquisition fingerprint/linkage differs")
    safe_path(output)
    output.mkdir(parents=True, exist_ok=False)
    gpg, gpgv = tool_paths()
    home = output / "key-inspection-home"
    home.mkdir(mode=0o700)
    base = [gpg, "--no-options", "--batch", "--no-autostart", "--homedir", str(home.resolve())]
    keyring = output / "release-keys.gpg"
    dearmor = run_recorded(base + ["--output", str(keyring.resolve()), "--dearmor", str((acquired / FILENAMES["keys"]).resolve())], output, "dearmor")
    if dearmor.returncode:
        raise ValueError("official keyset decoding failed")
    inspected = run_recorded(base + ["--with-colons", "--fixed-list-mode", "--with-fingerprint", "--with-subkey-fingerprint",
                                    "--show-keys", str(keyring.resolve())], output, "key-inventory")
    if inspected.returncode:
        raise ValueError("official keyset inspection failed")
    binding = inspect_keys(inspected.stdout.decode(), signing)
    result = verify_detached(source, acquired / FILENAMES["signature"], keyring, signing, binding["primary_fingerprint"], output / "verification", gpgv)
    tools = {}
    for name, executable in (("gpg", gpg), ("gpgv", gpgv)):
        reported = run_recorded([executable, "--version"], output, name + "-version")
        if reported.returncode:
            raise ValueError("tool version inspection failed")
        tools[name] = {"invoked_path": executable, "executable_sha256": file_digest(Path(executable).resolve()),
                       "version_line": reported.stdout.decode().splitlines()[0]}
    if bind_source(source) != source_record or validate_acquisition(acquired, acquisition["responses"]) != linkage:
        raise ValueError("source/acquisition changed during verification")
    receipt = {"schema_version": 1, "issue": 1457, "status": "exact-source-signature-verified", "source": source_record,
               "verified_utc": datetime.now(timezone.utc).isoformat(), "acquisition_sha256": acquisition_sha,
               "responses": acquisition["responses"], "linkage": linkage, "key_binding": binding, "verification": result,
               "keyring_sha256": file_digest(keyring), "key_inventory_stdout_sha256": digest(inspected.stdout),
               "tools": tools, "helper_sha256": file_digest(Path(__file__)),
               "reader_sha256": file_digest(Path(__file__).with_name("assemble_notice_collection_1462.py")),
               "input_hashes_unchanged_after_verification": True, "historical_consumption_established": False,
               "incorporation_complete": False, "limits": LIMITS}
    write_json(output / "receipt.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["acquire", "verify"])
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--acquired", type=Path)
    parser.add_argument("--acquisition-sha")
    parser.add_argument("--expected-signing-fingerprint")
    args = parser.parse_args()
    if args.mode == "acquire":
        result = acquire(args.source, args.output)
        print(json.dumps({"status": result["status"], "candidate_signing_fingerprint": result["candidate_signing_fingerprint"],
                          "acquisition_sha256": file_digest(args.output / "acquisition.json")}))
    else:
        if not args.acquired or not args.acquisition_sha or not args.expected_signing_fingerprint:
            parser.error("verify requires acquired directory, independently reviewed acquisition hash and full expected fingerprint")
        result = verify(args.source, args.acquired, args.acquisition_sha, args.expected_signing_fingerprint, args.output)
        print(json.dumps({"status": result["status"], "signing_fingerprint": result["verification"]["signing_fingerprint"],
                          "receipt_sha256": file_digest(args.output / "receipt.json")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
