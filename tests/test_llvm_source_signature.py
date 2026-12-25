"""Bound detached LLVM archive authentication to official keys and exact bytes."""

import hashlib
import gzip
import json
from pathlib import Path
import shutil
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
import pytest

from scripts.adhoc.verify_llvm_source_signature_20261019 import (
    bind_source,
    decode_response,
    inspect_keys,
    parse_status,
    require_url,
    signature_issuer,
    verify_detached,
    validate_acquisition,
)

SIGNING = "A" * 40
PRIMARY = "B" * 40


def test_http_decoding_retains_exact_payload_and_bounds_expansion() -> None:
    content = b"<a href='release-keys.asc'>keys</a>"
    assert decode_response(gzip.compress(content), "gzip", 100) == content
    assert decode_response(content, "identity", 100) == content
    with pytest.raises(ValueError):
        decode_response(gzip.compress(b"x" * 1000), "gzip", 100)
    with pytest.raises(ValueError):
        decode_response(content, "unsupported", 100)


def valid_status(kind: str = "00") -> str:
    return f"[GNUPG:] VALIDSIG {SIGNING} 2023-11-14 1700000000 0 4 0 1 8 {kind} {PRIMARY}\n"


def test_requires_binary_detached_class_and_exact_fingerprints() -> None:
    verified = parse_status(valid_status(), 0, SIGNING, PRIMARY, now=1800000000)
    assert verified["signature_class"] == "00"
    for actual in (valid_status("01"), valid_status().replace(SIGNING, "C" * 40), valid_status().replace(PRIMARY, SIGNING)):
        with pytest.raises(ValueError):
            parse_status(actual, 0, SIGNING, PRIMARY, now=1800000000)


@pytest.mark.parametrize("tag", ["BADSIG", "ERRSIG", "NO_PUBKEY", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "KEYEXPIRED", "SIGEXPIRED", "KEYREVOKED", "FAILURE", "ERROR", "NODATA"])
def test_failure_cannot_be_overridden_by_validsig(tag: str) -> None:
    with pytest.raises(ValueError):
        parse_status(valid_status() + f"[GNUPG:] {tag} fixture\n", 0, SIGNING, PRIMARY, now=1800000000)


@pytest.mark.parametrize("status,code", [
    ("", 0), (valid_status(), 1), (valid_status() * 2, 0),
    (valid_status().replace("1700000000", "1900000000"), 0),
    (valid_status().replace(" 0 4 0 1 8", " 1750000000 4 0 1 8"), 0),
    (valid_status().replace(" 1 8 00", " 1 2 00"), 0),
])
def test_invalid_multiple_weak_or_expired_signature_refuses(status: str, code: int) -> None:
    with pytest.raises(ValueError):
        parse_status(status, code, SIGNING, PRIMARY, now=1800000000)


def key_listing() -> str:
    return (f"pub:-:4096:1:1111111111111111:1600000000:0:::::sc:\nfpr:::::::::{PRIMARY}:\n"
            f"sub:-:4096:1:2222222222222222:1600000000:0:::::s:\nfpr:::::::::{SIGNING}:\n"
            f"pub:e:4096:1:3333333333333333:1500000000:1600000001:::::sc:\nfpr:::::::::{'C' * 40}:\n")


def test_keyset_selection_preserves_primary_subkey_binding_and_excludes_ids() -> None:
    binding = inspect_keys(key_listing() + "uid:-::::::::Synthetic fixture only:\n", SIGNING, now=1800000000)
    assert binding["primary_fingerprint"] == PRIMARY
    assert binding["signing_fingerprint"] == SIGNING
    assert "Synthetic" not in str(binding)
    with pytest.raises(ValueError):
        inspect_keys(key_listing(), "D" * 40, now=1800000000)


@pytest.mark.parametrize("kind", ["pub", "sub"])
@pytest.mark.parametrize("mutation", ["r", "e", "d", "i", "capability-D", "expired", "future"])
def test_key_validity_checked_separately_from_successful_gpgv(kind: str, mutation: str) -> None:
    rows = key_listing().splitlines()
    pos = 0 if kind == "pub" else 2
    if mutation == "capability-D":
        rows[pos] = rows[pos][:-1] + "D:"
    elif mutation == "expired":
        rows[pos] = rows[pos].replace(":1600000000:0:", ":1600000000:1750000000:")
    elif mutation == "future":
        rows[pos] = rows[pos].replace(":1600000000:", ":1900000000:")
    else:
        rows[pos] = rows[pos].replace(":-:", ":" + mutation + ":")
    assert parse_status(valid_status(), 0, SIGNING, PRIMARY, now=1800000000)["signature_verified"]
    with pytest.raises(ValueError):
        inspect_keys("\n".join(rows), SIGNING, now=1800000000)


@pytest.mark.parametrize("url", ["http://releases.llvm.org/release-keys.asc", "https://example.org/release-keys.asc", "https://releases.llvm.org.evil.example/release-keys.asc", "https://releases.llvm.org/other.asc"])
def test_keyset_redirect_must_remain_exact_official_https(url: str) -> None:
    with pytest.raises(ValueError):
        require_url(url, "keys")


def test_signature_asset_redirect_is_constrained() -> None:
    require_url("https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.3/llvm-project-23.1.3.src.tar.xz.sig", "signature")
    require_url("https://release-assets.githubusercontent.com/github-production-release-asset/123/file?token=short-lived", "signature", redirected=True)
    for url in ("http://release-assets.githubusercontent.com/file", "https://github.com/other/repo/releases/file", "https://example.org/file"):
        with pytest.raises(ValueError):
            require_url(url, "signature", redirected=True)


def test_exact_archive_hash_is_required_before_verification(tmp_path: Path) -> None:
    path = tmp_path / "source.tar.xz"
    path.write_bytes(b"retained archive fixture")
    with pytest.raises(ValueError, match="identity"):
        bind_source(path)


def test_signature_issuer_is_only_candidate_not_authentication() -> None:
    result = signature_issuer(f":signature packet: algo 1, keyid {SIGNING[-16:]}\n\thashed subpkt 33 len 21 (issuer fpr v4 {SIGNING})\n")
    assert result == SIGNING
    for value in ("", f"issuer fpr v4 {SIGNING}\nissuer fpr v4 {PRIMARY}"):
        with pytest.raises(ValueError):
            signature_issuer(value)


def acquisition_fixture(directory: Path) -> dict[str, dict[str, object]]:
    """Small real files exercise official linkage and acquisition identity joins."""
    import scripts.adhoc.verify_llvm_source_signature_20261019 as helper

    directory.mkdir()
    signature_bytes = b"synthetic detached transport"
    assets: list[dict[str, object]] = []
    for name, sha, size in ((helper.SOURCE_NAME, helper.SOURCE_SHA, 179220548),
                            (helper.SOURCE_NAME + ".sig", hashlib.sha256(signature_bytes).hexdigest(), len(signature_bytes))):
        assets.append({"id": len(assets) + 1, "name": name, "size": size, "digest": "sha256:" + sha,
                       "browser_download_url": helper.URLS["signature"].rsplit("/", 1)[0] + "/" + name,
                       "created_at": "2026-10-06T00:00:00Z", "updated_at": "2026-10-06T00:00:00Z"})
    contents = {"index": b'<a href="release-keys.asc">keys</a>', "keys": b"synthetic public key transport",
                "release": json.dumps({"tag_name": "llvmorg-23.1.3", "draft": False, "assets": assets}).encode(),
                "signature": signature_bytes}
    rows: dict[str, dict[str, object]] = {}
    for role, raw in contents.items():
        name = helper.FILENAMES[role]
        (directory / name).write_bytes(raw)
        (directory / (name + ".wire")).write_bytes(raw)
        rows[role] = {"url": helper.URLS[role], "resolved_url_without_query": helper.URLS[role], "file": name,
                      "http_status": 200, "retrieved_utc": "2026-10-19T20:00:00Z", "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(), "content_encoding": "identity",
                      "wire": {"file": name + ".wire", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}}
    return rows


@pytest.mark.parametrize("mutation", ["missing-role", "wrong-host", "changed-key", "changed-wire", "duplicate-asset", "wrong-source-hash", "unlinked-keyset"])
def test_acquisition_binding_refuses_mutated_official_evidence(tmp_path: Path, mutation: str) -> None:
    import scripts.adhoc.verify_llvm_source_signature_20261019 as helper

    directory = tmp_path / "acquired"
    rows = acquisition_fixture(directory)
    assert validate_acquisition(directory, rows)["official_keyset_link_verified"]
    if mutation == "missing-role":
        del rows["keys"]
    elif mutation == "wrong-host":
        rows["keys"]["url"] = "https://example.org/key.asc"
    elif mutation in {"changed-key", "changed-wire"}:
        name = helper.FILENAMES["keys"] + (".wire" if mutation == "changed-wire" else "")
        (directory / name).write_bytes(b"changed bytes")
    else:
        role = "index" if mutation == "unlinked-keyset" else "release"
        if role == "release":
            obj = json.loads((directory / helper.FILENAMES[role]).read_bytes())
            if mutation == "duplicate-asset":
                obj["assets"].append(obj["assets"][0])
            else:
                obj["assets"][0]["digest"] = "sha256:" + "0" * 64
            raw = json.dumps(obj).encode()
        else:
            raw = b'<a href="https://example.org/key.asc">other</a>'
        for name in (helper.FILENAMES[role], helper.FILENAMES[role] + ".wire"):
            (directory / name).write_bytes(raw)
        rows[role]["sha256"], rows[role]["bytes"] = hashlib.sha256(raw).hexdigest(), len(raw)
        rows[role]["wire"] = {"file": helper.FILENAMES[role] + ".wire", "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    with pytest.raises(ValueError):
        validate_acquisition(directory, rows)


def test_acquisition_does_not_follow_symlink_even_when_bytes_match(tmp_path: Path) -> None:
    directory = tmp_path / "acquired"
    rows = acquisition_fixture(directory)
    path = directory / "release-keys.asc"
    elsewhere = tmp_path / "outside-key.asc"
    path.rename(elsewhere)
    path.symlink_to(elsewhere)
    with pytest.raises(ValueError, match="symlink"):
        validate_acquisition(directory, rows)


def mpi(value: int) -> bytes:
    return value.bit_length().to_bytes(2, "big") + value.to_bytes((value.bit_length() + 7) // 8, "big")


def packet(tag: int, body: bytes) -> bytes:
    return bytes([0xC0 | tag, 255]) + len(body).to_bytes(4, "big") + body


def signature(private: rsa.RSAPrivateKey, fingerprint: bytes, payload: bytes, kind: int, timestamp: int) -> bytes:
    """Create a synthetic OpenPGP signature without GnuPG key generation or an agent."""
    subpackets = b"\x05\x02" + timestamp.to_bytes(4, "big") + b"\x16\x21\x04" + fingerprint
    header = bytes([4, kind, 1, 8]) + len(subpackets).to_bytes(2, "big") + subpackets
    message = payload + header + b"\x04\xff" + len(header).to_bytes(4, "big")
    signed = private.sign(message, padding.PKCS1v15(), hashes.SHA256())
    unhashed = b"\x09\x10" + fingerprint[-8:]
    body = header + len(unhashed).to_bytes(2, "big") + unhashed + hashlib.sha256(message).digest()[:2]
    return packet(2, body + mpi(int.from_bytes(signed, "big")))


def real_fixture(directory: Path) -> tuple[Path, Path, Path, str]:
    directory.mkdir()
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = private.public_key().public_numbers()
    timestamp = int(time.time()) - 60
    keybody = b"\x04" + timestamp.to_bytes(4, "big") + b"\x01" + mpi(numbers.n) + mpi(numbers.e)
    prefix = b"\x99" + len(keybody).to_bytes(2, "big") + keybody
    fingerprint = hashlib.sha1(prefix).digest()
    uid = b"Synthetic fixture only"
    certification = signature(private, fingerprint, prefix + b"\xb4" + len(uid).to_bytes(4, "big") + uid, 0x13, timestamp)
    keyring = directory / "keys.gpg"
    keyring.write_bytes(packet(6, keybody) + packet(13, uid) + certification)
    source = directory / "source.bin"
    source.write_bytes(b"exact binary payload\x00\xff\n\r\n")
    detached = directory / "source.bin.sig"
    detached.write_bytes(signature(private, fingerprint, source.read_bytes(), 0, timestamp))
    return source, detached, keyring, fingerprint.hex().upper()


def test_real_gpgv_verifies_binary_payload_and_refuses_tamper_and_wrong_key(tmp_path: Path) -> None:
    gpgv = shutil.which("gpgv")
    if gpgv is None:
        pytest.skip("native detached-signature regression requires gpgv")
    source, detached, keys, fingerprint = real_fixture(tmp_path / "one")
    assert verify_detached(source, detached, keys, fingerprint, fingerprint, tmp_path / "good", gpgv)["signature_class"] == "00"
    source.write_bytes(source.read_bytes() + b"changed")
    with pytest.raises(ValueError):
        verify_detached(source, detached, keys, fingerprint, fingerprint, tmp_path / "tampered", gpgv)
    other_source, other_sig, _, _ = real_fixture(tmp_path / "two")
    with pytest.raises(ValueError):
        verify_detached(other_source, other_sig, keys, fingerprint, fingerprint, tmp_path / "wrong-key", gpgv)
    assert not list(tmp_path.rglob("S.gpg-agent*"))


def test_committed_receipts_bind_reviewed_authentication_scope() -> None:
    import scripts.adhoc.verify_llvm_source_signature_20261019 as helper

    root = Path(__file__).resolve().parents[1]
    packet_root = root / "provenance/license_audit/20261019/llvm-source-signature"
    receipt_raw = (packet_root / "receipt.json").read_bytes()
    acquisition_raw = (packet_root / "acquisition.json").read_bytes()
    receipt_sha = "40b104e511fe801675f37cd07a0df340c7c9211ee23c230143ad38d0ad64c89a"
    acquisition_sha = "c01ce64324a4a0981cdee4c49e7878bb4c413d4b90c2b59c9f59eda529d5ffa3"
    assert hashlib.sha256(receipt_raw).hexdigest() == receipt_sha
    assert hashlib.sha256(acquisition_raw).hexdigest() == acquisition_sha
    receipt = json.loads(receipt_raw)
    acquisition = json.loads(acquisition_raw)
    helper_file = helper.__file__
    assert helper_file is not None
    assert receipt["helper_sha256"] == hashlib.sha256(Path(helper_file).read_bytes()).hexdigest()
    assert receipt["reader_sha256"] == hashlib.sha256(Path(helper_file).with_name("assemble_notice_collection_1462.py").read_bytes()).hexdigest()
    assert receipt["acquisition_sha256"] == acquisition_sha
    assert receipt["responses"] == acquisition["responses"]
    assert receipt["source"] == acquisition["source"]
    assert receipt["source"]["sha256"] == helper.SOURCE_SHA
    assert receipt["source"]["bytes"] == 179220548
    signing = "D574BD5D1D0E98895E3BF90044F2485E45D59042"
    assert receipt["verification"]["signing_fingerprint"] == signing
    assert receipt["verification"]["primary_fingerprint"] == receipt["key_binding"]["primary_fingerprint"] == signing
    assert receipt["verification"]["signature_class"] == "00"
    assert receipt["verification"]["signature_verified"] is True
    assert receipt["input_hashes_unchanged_after_verification"] is True
    assert receipt["historical_consumption_established"] is False
    assert receipt["incorporation_complete"] is False
    assert acquisition["status"] == "acquired-not-authenticated"
    assert set(receipt["responses"]) == set(helper.URLS)
    assert "@" not in (receipt_raw + acquisition_raw).decode()
    assert all(private not in (receipt_raw + acquisition_raw).decode() for private in ("/Users/", "/private/", "/home/"))
