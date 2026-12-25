#!/usr/bin/env python3
"""Probe libXau fetch redirect refusal for #1465; 2026-10-19.

Inputs: the local audit helper and one synthetic final URL. Outputs: a new owned
directory containing the synthetic fetch receipt and a review JSON. No network,
candidate execution, or real source/RPM downloads occur.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from typing import Any


class Response(io.BytesIO):
    """Minimal successful response with an explicitly supplied redirect target."""

    def __init__(self, url: str) -> None:
        super().__init__(b"synthetic audit evidence\n")
        self.url = url
        self.status = 200


def main() -> None:
    """Report whether a redirected response becomes an accepted fetch receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helper", type=Path, required=True)
    parser.add_argument("--final-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("reviewed_libxau_helper", args.helper)
    assert spec is not None and spec.loader is not None
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def synthetic_response(*unused_args: Any, **unused_kwargs: Any) -> Response:
        return Response(args.final_url)

    module.urlopen = synthetic_response
    result = module.fetch(
        "https://repo.almalinux.org/audit-fixture", "evidence.bin", args.output / "fetch"
    )
    report = {
        "issue": 1465,
        "review_helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reviewed_helper_sha256": hashlib.sha256(args.helper.read_bytes()).hexdigest(),
        "synthetic_final_url": args.final_url,
        "accepted": result.get("status") == "retrieved",
        "fetch_result": result,
        "created_files": sorted(
            str(path.relative_to(args.output))
            for path in args.output.rglob("*")
            if path.is_file()
        ),
        "network_performed": False,
        "candidate_executed": False,
    }
    with (args.output / "review.json").open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"accepted": report["accepted"], "created_files": report["created_files"]}))


if __name__ == "__main__":
    main()
