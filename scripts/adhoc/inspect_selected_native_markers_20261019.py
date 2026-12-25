#!/usr/bin/env python3
"""Record native marker presence without executing binaries (#1457, 2026-10-19).

Inputs: verified collector receipt/directory and an explicit byte-string pattern.
Output: new JSON hashes and matching printable strings. Presence is an observation;
absence never proves source exclusion or exact source bytes.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--pattern", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pattern = re.compile(args.pattern, re.I)
    receipt_bytes = args.receipt.read_bytes()
    receipt = json.loads(receipt_bytes)
    records = []
    for profile in receipt["binary_profiles"]:
        for native in profile["native_members"]:
            path = args.receipt.parent / profile["profile"] / native["member"]
            if not path.resolve().is_relative_to(args.receipt.parent.resolve()):
                raise ValueError("Unsafe native member")
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != native["sha256"]:
                raise ValueError("Native hash mismatch")
            markers = sorted({value.decode("ascii") for value in re.findall(rb"[\x20-\x7e]{6,}", data)
                              if pattern.search(value.decode("ascii"))})
            records.append({"profile": profile["profile"], "member": native["member"],
                            "sha256": native["sha256"], "markers": markers})
    result = {"issue": 1457, "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
              "pattern": args.pattern, "records": records,
              "limitation": "String presence is not a defined-symbol or complete source-incorporation proof; absence is not an exclusion proof."}
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"native_members": len(records), "matching_strings": sum(len(r["markers"]) for r in records)}))


if __name__ == "__main__":
    main()
