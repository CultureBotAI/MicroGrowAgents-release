#!/usr/bin/env python3
"""Inspect a retained compiler image without running it (#1457, 2026-10-19).

Input: historical image-provenance.json and local Docker metadata. Output: new
JSON receipt containing only image identity and layer digests, never environment.
No image pull, container creation, start, build, or mutation is performed.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--context", help="Explicit existing Docker context; does not change global selection")
    args = parser.parse_args()
    prior = json.loads(args.provenance.read_text())
    command = ["docker", *(["--context", args.context] if args.context else []), "image", "inspect", prior["id"]]
    result = subprocess.run(command,
                            capture_output=True, text=True, check=False)
    record = {"issue": 1457, "prior_sha256": hashlib.sha256(args.provenance.read_bytes()).hexdigest(),
              "requested_image": prior["id"], "context": args.context or "current", "returncode": result.returncode}
    if result.returncode:
        record["error"] = result.stderr.strip()
    else:
        image, = json.loads(result.stdout)
        record["image"] = {key: image.get(key) for key in ["Id", "RepoDigests", "Created", "Architecture", "Os", "RootFS"]}
        if image["Id"] != prior["id"] or image["Architecture"] != prior["architecture"]:
            raise ValueError("Local image does not match historical identity")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
