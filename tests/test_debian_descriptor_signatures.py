"""Fail-closed Debian descriptor authentication; synthetic keys never leave fixtures."""

import base64
import hashlib
import json
from pathlib import Path
import shutil
import time
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
import pytest

from scripts.adhoc.verify_debian_descriptor_signatures_20261019 import (
    parse_key_inventory,
    parse_status,
    prepare_descriptor,
    require_key_url,
    verify_signature,
)


FINGERPRINT = "A" * 40
PRIMARY = "B" * 40


def valid_status(fingerprint: str = FINGERPRINT, primary: str = PRIMARY, timestamp: int = 1700000000) -> str:
    return (
        "[GNUPG:] NEWSIG\n[GNUPG:] GOODSIG " + fingerprint[-16:] + " fixture\n"
        f"[GNUPG:] VALIDSIG {fingerprint} 2023-11-14 {timestamp} 0 4 0 1 8 01 {primary}\n"
    )


def test_valid_signature_requires_exact_signing_and_primary_fingerprints() -> None:
    result = parse_status(valid_status(), 0, FINGERPRINT, PRIMARY, now=1800000000)
    assert result["signing_fingerprint"] == FINGERPRINT
    assert result["primary_fingerprint"] == PRIMARY
    assert result["signature_verified"] is True
    for signing, primary in [(PRIMARY, PRIMARY), (FINGERPRINT, FINGERPRINT)]:
        with pytest.raises(ValueError, match="fingerprint"):
            parse_status(valid_status(), 0, signing, primary, now=1800000000)


@pytest.mark.parametrize("failure", [
    "BADSIG", "ERRSIG", "NO_PUBKEY", "EXPSIG", "EXPKEYSIG", "REVKEYSIG",
    "KEYEXPIRED", "SIGEXPIRED", "KEYREVOKED", "NODATA", "FAILURE", "ERROR",
])
def test_failure_status_is_not_overridden_by_validsig(failure: str) -> None:
    with pytest.raises(ValueError, match="status"):
        parse_status(valid_status() + f"[GNUPG:] {failure} fixture\n", 0,
                     FINGERPRINT, PRIMARY, now=1800000000)


@pytest.mark.parametrize("status,code", [
    ("", 0), (valid_status(), 1), (valid_status() * 2, 0),
    (valid_status(timestamp=1900000000), 0),
    (valid_status().replace(" 0 4 0 1 8 01 ", " 1750000000 4 0 1 8 01 "), 0),
    (valid_status().replace(" 1 8 01 ", " 1 2 01 "), 0),
])
def test_empty_failed_multiple_future_expired_or_weak_signatures_refuse(status: str, code: int) -> None:
    with pytest.raises(ValueError):
        parse_status(status, code, FINGERPRINT, PRIMARY, now=1800000000)


def test_key_inventory_binds_signing_subkey_to_published_primary_without_ids() -> None:
    listing = (
        "pub:-:4096:1:1111111111111111:1600000000:0:::::sc:\n"
        f"fpr:::::::::{PRIMARY}:\nuid:-::::::::fixture:\n"
        "sub:-:4096:1:2222222222222222:1600000000:0:::::s:\n"
        f"fpr:::::::::{FINGERPRINT}:\n"
    )
    result = parse_key_inventory(listing, FINGERPRINT, now=1800000000)
    assert result["primary_fingerprint"] == PRIMARY
    assert "fixture" not in str(result)
    with pytest.raises(ValueError, match="signing fingerprint"):
        parse_key_inventory(listing, "C" * 40, now=1800000000)
    with pytest.raises(ValueError, match="expired|revoked"):
        parse_key_inventory(listing.replace("sub:-:", "sub:r:"), FINGERPRINT, now=1800000000)


@pytest.mark.parametrize("kind", ["pub", "sub"])
@pytest.mark.parametrize("change", ["revoked", "expired-state", "expired-time", "disabled", "disabled-capability"])
def test_key_validity_does_not_depend_on_gpgv_reporting_revocation_or_expiry(kind: str, change: str) -> None:
    listing = (
        f"pub:-:4096:1:1111111111111111:1600000000:0:::::sc:\nfpr:::::::::{PRIMARY}:\n"
        f"sub:-:4096:1:2222222222222222:1600000000:0:::::s:\nfpr:::::::::{FINGERPRINT}:\n"
    )
    if change == "expired-time":
        lines = listing.splitlines()
        position = 0 if kind == "pub" else 2
        lines[position] = lines[position].replace(":1600000000:0:", ":1600000000:1750000000:")
        listing = "\n".join(lines)
    elif change == "disabled-capability":
        capability = "sc" if kind == "pub" else "s"
        listing = listing.replace(":" + capability + ":", ":" + capability + "D:")
    else:
        state = {"revoked": "r", "expired-state": "e", "disabled": "d"}[change]
        listing = listing.replace(kind + ":-:", kind + ":" + state + ":")
    # gpgv can succeed cryptographically while ignoring these key-validity conditions.
    assert parse_status(valid_status(), 0, FINGERPRINT, PRIMARY, now=1800000000)["signature_verified"]
    with pytest.raises(ValueError, match="revoked|expired|disabled"):
        parse_key_inventory(listing, FINGERPRINT, now=1800000000)


def test_descriptor_and_prior_receipt_are_independently_pinned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.adhoc.verify_debian_descriptor_signatures_20261019 as helper

    receipt_path = tmp_path / helper.RECEIPT_BASE / "demo" / "receipt.json"
    receipt_path.parent.mkdir(parents=True)
    descriptor = tmp_path / "retained/demo/downloads/demo.dsc"
    descriptor.parent.mkdir(parents=True)
    descriptor.write_bytes(b"signed fixture")
    data = {"downloads": [{"file": "downloads/demo.dsc", "bytes": 14,
                           "sha256": hashlib.sha256(descriptor.read_bytes()).hexdigest()}]}
    receipt_path.write_text(json.dumps(data))
    pin = hashlib.sha256(receipt_path.read_bytes()).hexdigest()
    monkeypatch.setattr(helper, "PACKAGES", {"demo": (pin, FINGERPRINT)})
    assert prepare_descriptor(tmp_path, tmp_path / "retained", "demo")[0] == descriptor
    descriptor.write_bytes(b"other data....")
    with pytest.raises(ValueError, match="descriptor hash"):
        prepare_descriptor(tmp_path, tmp_path / "retained", "demo")
    data["downloads"][0]["sha256"] = hashlib.sha256(descriptor.read_bytes()).hexdigest()
    receipt_path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="receipt"):
        prepare_descriptor(tmp_path, tmp_path / "retained", "demo")


def test_offline_key_replay_requires_pinned_receipt_and_exact_response(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.adhoc.verify_debian_descriptor_signatures_20261019 as helper

    cache = tmp_path / "cache"
    (cache / "demo").mkdir(parents=True)
    key = cache / "demo/published-key.asc"
    key.write_bytes(b"synthetic fixture bytes")
    url = "https://keyring.debian.org/pks/lookup?op=get&search=0x" + FINGERPRINT
    receipt: dict[str, Any] = {"packages": [{"package": "demo", "expected_signing_fingerprint": FINGERPRINT,
                            "key_acquisition": {"url": url, "resolved_url": url, "http_status": 200,
                                                "retrieved_utc": "2026-10-19T20:00:00+00:00",
                                                "bytes": len(key.read_bytes()), "sha256": hashlib.sha256(key.read_bytes()).hexdigest()}}]}
    path = cache / "receipt.json"
    path.write_text(json.dumps(receipt))
    pin = hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(helper, "REPLAY_RECEIPT_PINS", {pin})
    result = helper.replay_key_cache(cache, "demo", FINGERPRINT, tmp_path / "good")
    assert result["retrieved_utc"] == "2026-10-19T20:00:00+00:00"
    assert result["offline_replay"]["source_receipt_sha256"] == pin
    assert (tmp_path / "good/published-key.asc").read_bytes() == key.read_bytes()
    key.write_bytes(b"altered")
    with pytest.raises(ValueError, match="response"):
        helper.replay_key_cache(cache, "demo", FINGERPRINT, tmp_path / "bad-key")
    receipt["packages"][0]["key_acquisition"]["sha256"] = hashlib.sha256(key.read_bytes()).hexdigest()
    receipt["packages"][0]["key_acquisition"]["bytes"] = len(key.read_bytes())
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="receipt"):
        helper.replay_key_cache(cache, "demo", FINGERPRINT, tmp_path / "altered-claims")


@pytest.mark.parametrize("url", [
    "http://keyring.debian.org/pks/lookup?op=get&search=0x" + FINGERPRINT,
    "https://example.org/pks/lookup?op=get&search=0x" + FINGERPRINT,
    "https://keyring.debian.org.evil.example/pks/lookup?op=get&search=0x" + FINGERPRINT,
    "https://keyring.debian.org/pks/lookup?op=get&search=0x" + PRIMARY,
])
def test_key_acquisition_requires_exact_official_full_fingerprint_lookup(url: str) -> None:
    with pytest.raises(ValueError):
        require_key_url(url, FINGERPRINT)


def mpi(value: int) -> bytes:
    return value.bit_length().to_bytes(2, "big") + value.to_bytes((value.bit_length() + 7) // 8, "big")


def packet(tag: int, body: bytes) -> bytes:
    return bytes([0xC0 | tag, 255]) + len(body).to_bytes(4, "big") + body


def signature(private: rsa.RSAPrivateKey, fingerprint: bytes, payload: bytes, kind: int, timestamp: int) -> bytes:
    """Construct a test-only RFC 4880 v4 RSA signature without a GnuPG agent."""
    subpackets = b"\x05\x02" + timestamp.to_bytes(4, "big") + b"\x16\x21\x04" + fingerprint
    header = bytes([4, kind, 1, 8]) + len(subpackets).to_bytes(2, "big") + subpackets
    message = payload + header + b"\x04\xff" + len(header).to_bytes(4, "big")
    signed = private.sign(message, padding.PKCS1v15(), hashes.SHA256())
    unhashed = b"\x09\x10" + fingerprint[-8:]
    body = header + len(unhashed).to_bytes(2, "big") + unhashed + hashlib.sha256(message).digest()[:2]
    return packet(2, body + mpi(int.from_bytes(signed, "big")))


def real_fixture(directory: Path) -> tuple[Path, Path, str]:
    """Make an artificial key, self-certification and signed descriptor, never a daemon."""
    directory.mkdir()
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = private.public_key().public_numbers()
    timestamp = int(time.time()) - 60
    keybody = b"\x04" + timestamp.to_bytes(4, "big") + b"\x01" + mpi(numbers.n) + mpi(numbers.e)
    keyprefix = b"\x99" + len(keybody).to_bytes(2, "big") + keybody
    fingerprint = hashlib.sha1(keyprefix).digest()
    uid = b"Synthetic fixture only"
    certification = signature(private, fingerprint, keyprefix + b"\xb4" + len(uid).to_bytes(4, "big") + uid, 0x13, timestamp)
    keyring = directory / "keyring.gpg"
    keyring.write_bytes(packet(6, keybody) + packet(13, uid) + certification)
    content = b"Format: 3.0 (quilt)\nSource: synthetic-fixture\nVersion: 1.0-1"
    signed = signature(private, fingerprint, content.replace(b"\n", b"\r\n"), 1, timestamp)
    armor = base64.b64encode(signed)
    descriptor = directory / "fixture.dsc"
    descriptor.write_bytes(
        b"-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n" + content
        + b"\n-----BEGIN PGP SIGNATURE-----\n\n" + armor
        + b"\n-----END PGP SIGNATURE-----\n"
    )
    return descriptor, keyring, fingerprint.hex().upper()


def test_real_gpgv_accepts_signature_and_refuses_tampering_or_wrong_key(tmp_path: Path) -> None:
    gpgv = shutil.which("gpgv")
    if gpgv is None:
        pytest.skip("gpgv is required for the native verification regression")
    descriptor, keyring, fingerprint = real_fixture(tmp_path / "first")
    result = verify_signature(descriptor, keyring, fingerprint, fingerprint, tmp_path / "good", gpgv)
    assert result["signature_verified"] is True
    assert not list(tmp_path.rglob("S.gpg-agent*"))
    descriptor.write_bytes(descriptor.read_bytes().replace(b"Version: 1.0-1", b"Version: 1.0-2"))
    with pytest.raises(ValueError):
        verify_signature(descriptor, keyring, fingerprint, fingerprint, tmp_path / "tampered", gpgv)
    other, _, _ = real_fixture(tmp_path / "second")
    with pytest.raises(ValueError):
        verify_signature(other, keyring, fingerprint, fingerprint, tmp_path / "wrong-key", gpgv)


def test_committed_signature_receipts_preserve_reviewed_scope_and_pins() -> None:
    import scripts.adhoc.verify_debian_descriptor_signatures_20261019 as helper

    root = Path(__file__).resolve().parents[1]
    packet_root = root / "provenance/license_audit/20261019/debian-signatures"
    reviewed = {
        "canary.json": "a375661a8046e2ab419a4b5e9776ea33cda9c004fc068a4aa980141ea3a1031d",
        "remaining.json": "b6987f684f702e5e562426ec97c01163b6f51b3d94266c8a2eb52b238eb8342c",
    }
    observed = []
    helper_file = helper.__file__
    assert helper_file is not None
    helper_hash = hashlib.sha256(Path(helper_file).read_bytes()).hexdigest()
    for name, expected in reviewed.items():
        raw = (packet_root / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        receipt = json.loads(raw)
        assert receipt["helper_sha256"] == helper_hash
        assert receipt["rpm_signatures_verified"] is False
        assert receipt["status"] == "selected-descriptor-signatures-verified"
        assert "@" not in raw.decode()
        for row in receipt["packages"]:
            package = row["package"]
            observed.append(package)
            pin, fingerprint = helper.PACKAGES[package]
            assert row["recovery_receipt_sha256"] == pin
            assert hashlib.sha256((root / row["recovery_receipt"]).read_bytes()).hexdigest() == pin
            assert row["expected_signing_fingerprint"] == fingerprint
            assert row["verification"]["signing_fingerprint"] == fingerprint
            assert row["verification"]["primary_fingerprint"] == row["key_binding"]["primary_fingerprint"]
            assert row["verification"]["signature_verified"] is True
            assert row["source_archive_payloads_verified_by_this_check"] is False
            helper.require_key_url(row["key_acquisition"]["url"], fingerprint)
            assert row["key_acquisition"]["offline_replay"]["source_receipt_sha256"] in helper.REPLAY_RECEIPT_PINS
    assert len(observed) == len(set(observed))
    assert set(observed) == set(helper.PACKAGES)
