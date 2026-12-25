#!/usr/bin/env python3
"""Recover PostgreSQL notice lineage evidence for #1457/#1462 (2026-10-19).

Inputs: exact retained DuckDB sdist; optional named primary GitHub URLs.
Outputs: exclusive local JSON receipt, hashed parser-member inventory and fetched
primary records. No audited program is imported, built, installed or executed.
Version declarations are source attribution, not proof of compiled inclusion.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import tarfile
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


DUCKDB_SDIST_SHA256 = "fea43e03604c713e25a25211ada87d30cd2a044d8f27afab5deba26ac49e5268"
PREFIX = "duckdb-1.4.3/external/duckdb/third_party/libpg_query/"
DECLARATION = re.compile(
    r"PG_VERSION|PG_MAJORVERSION|POSTGRES_VERSION|REL_[0-9]|"
    r"postgres(?:ql)?.{0,80}(?:version|\b[0-9]{1,2}\.[0-9])|pganalyze/libpg_query",
    re.IGNORECASE,
)


def digest(data: bytes) -> str:
    """Return the identity of retained bytes."""
    return hashlib.sha256(data).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    """Never replace an earlier evidence artifact."""
    with path.open("xb") as stream:
        stream.write(data)


def collect(archive: Path, output: Path, requests: list[list[str]]) -> dict[str, Any]:
    """Collect source declarations and primary records without evaluating them."""
    source = archive.read_bytes()
    if digest(source) != DUCKDB_SDIST_SHA256:
        raise ValueError("DuckDB source archive differs from the retained candidate pin")
    names: set[str] = set()
    for name, url in requests:
        parsed = urlparse(url)
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name) or name in names:
            raise ValueError("Request names must be unique safe lowercase filenames")
        if parsed.scheme != "https" or parsed.netloc not in {
            "api.github.com", "raw.githubusercontent.com",
        }:
            raise ValueError("Only primary HTTPS GitHub evidence URLs are allowed")
        names.add(name)
    output.mkdir(parents=True, exist_ok=False)
    members = []
    declarations = []
    with tarfile.open(archive) as bundle:
        seen: set[str] = set()
        for member in bundle:
            if member.name in seen:
                raise ValueError("Duplicate source archive member")
            seen.add(member.name)
            if not member.isfile() or not member.name.startswith(PREFIX):
                continue
            stream = bundle.extractfile(member)
            assert stream is not None
            data = stream.read()
            members.append({"member": member.name, "sha256": digest(data), "bytes": len(data)})
            for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
                if DECLARATION.search(line):
                    declarations.append({"member": member.name, "line": number, "text": line})
    if not members:
        raise ValueError("No retained parser source members found")
    write_new(output / "source-members.json", (json.dumps(members, indent=2) + "\n").encode())
    fetched = []
    for name, url in requests:
        request = urllib.request.Request(url, headers={"User-Agent": "MGA-passive-notice-audit"})
        with urllib.request.urlopen(request, context=ssl.create_default_context(), timeout=60) as response:
            data = response.read()
            final_url = response.url
        write_new(output / name, data)
        fetched.append({"file": name, "requested_url": url, "resolved_url": final_url,
                        "sha256": digest(data), "bytes": len(data)})
    receipt = {
        "issue": 1462, "parent_issue": 1457, "date": "2026-10-19",
        "script_sha256": digest(Path(__file__).read_bytes()),
        "source_archive_sha256": DUCKDB_SDIST_SHA256,
        "source_member_inventory_sha256": digest((output / "source-members.json").read_bytes()),
        "source_declarations": declarations, "fetched": fetched,
        "candidate_executed": False, "source_to_binary_inclusion_asserted": False,
        "legal_clearance_asserted": False,
        "scope": "Complete retained parser archive-member scan, including normally ignored content; fetched URLs retain their own mutability limits.",
    }
    write_new(output / "receipt.json", (json.dumps(receipt, indent=2) + "\n").encode())
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--request", nargs=2, action="append", default=[], metavar=("NAME", "URL"))
    args = parser.parse_args()
    result = collect(args.archive, args.output, args.request)
    print(json.dumps({"source_declarations": result["source_declarations"],
                      "fetched_files": len(result["fetched"]), "output": str(args.output)}))


if __name__ == "__main__":
    main()
