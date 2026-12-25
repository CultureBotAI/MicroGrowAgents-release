#!/usr/bin/env python3
"""Review #1457 Debian key-state handling and replay retained proofs, 2026-10-19.

Inputs: committed signature receipts, retained raw key proofs and source descriptors.
Outputs: new owned review JSON/native logs; no network, installs or candidate execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from scripts.adhoc.verify_debian_descriptor_signatures_20261019 import parse_key_inventory


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raw-canary", type=Path, default=Path("tmp/debian-signatures-canary"))
    parser.add_argument("--raw-remaining", type=Path, default=Path("tmp/debian-signatures-remaining"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    args.output.mkdir(parents=True, exist_ok=False)
    gpgv = shutil.which("gpgv")
    if gpgv is None:
        raise RuntimeError("Existing native gpgv is required")
    rows = []
    for group in ("canary", "remaining"):
        receipt = json.loads((root / "provenance/license_audit/20261019/debian-signatures" / (group + ".json")).read_bytes())
        for row in receipt["packages"]:
            raw_root = args.raw_canary if group == "canary" else args.raw_remaining
            original = root / raw_root / row["package"]
            keyring = original / "published-key.gpg"
            descriptor = args.retained_root / row["descriptor"]
            assert hashlib.sha256(keyring.read_bytes()).hexdigest() == row["keyring_sha256"]
            assert hashlib.sha256(descriptor.read_bytes()).hexdigest() == row["descriptor_sha256"]
            assert hashlib.sha256((original / "published-key.asc").read_bytes()).hexdigest() == row["key_acquisition"]["sha256"]
            home = args.output / row["package"]
            home.mkdir(mode=0o700)
            result = subprocess.run([gpgv, "--homedir", str(home.resolve()), "--keyring", str(keyring.resolve()), "--status-fd", "1", str(descriptor.resolve())], capture_output=True, timeout=60, check=False)
            (home / "status.txt").write_bytes(result.stdout)
            (home / "diagnostic.txt").write_bytes(result.stderr)
            valid = [line.split() for line in result.stdout.decode().splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
            assert result.returncode == 0 and len(valid) == 1
            assert valid[0][2] == row["expected_signing_fingerprint"]
            assert valid[0][-1] == row["key_binding"]["primary_fingerprint"]
            rows.append({"package": row["package"], "returncode": result.returncode, "signature_verified": True})
    primary, signing = "B" * 40, "A" * 40
    listing = f"pub:-:4096:1:1111111111111111:1600000000:0:::::scD:\nfpr:::::::::{primary}:\nsub:-:4096:1:2222222222222222:1600000000:0:::::s:\nfpr:::::::::{signing}:\n"
    try:
        parse_key_inventory(listing, signing, now=1800000000)
    except ValueError:
        disabled_refused = True
    else:
        disabled_refused = False
    report = {"issue": 1457, "offline_native_replays": rows, "disabled_capability_D_refused": disabled_refused}
    (args.output / "review.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if disabled_refused else 1


if __name__ == "__main__":
    raise SystemExit(main())
