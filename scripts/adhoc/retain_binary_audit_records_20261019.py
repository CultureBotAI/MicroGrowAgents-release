#!/usr/bin/env python3
"""Retain portable audit records for #1457, 2026-10-19.

Inputs: explicitly named JSON receipts under an owned worktree and a local
evidence root. Outputs: new JSON copies with root placeholders, hashes/URLs in
place of upstream document text, and a manifest binding original and portable
bytes. No binaries or original files are modified.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any


def digest(content: bytes) -> str:
    """Return the content digest used to bind raw and portable records."""
    return hashlib.sha256(content).hexdigest()


def portable(value: Any, replacements: list[tuple[str, str]]) -> Any:
    """Replace paths and omit full upstream document text, retaining its digest."""
    if isinstance(value, str):
        for original, replacement in replacements:
            value = value.replace(original, replacement)
        return value
    if isinstance(value, list):
        return [portable(item, replacements) for item in value]
    if isinstance(value, dict):
        if {"url", "sha256", "text"} <= value.keys():
            if digest(value["text"].encode()) != value["sha256"]:
                raise ValueError("Upstream document text does not match its retained digest")
            value = {key: item for key, item in value.items() if key != "text"}
            value["text_retention"] = "Full upstream text retained locally; retrieve the immutable URL and verify SHA256."
        return {portable(key, replacements): portable(item, replacements) for key, item in value.items()}
    return value


def main() -> None:
    """Retain only explicit JSON inputs, refusing an existing destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("records", nargs="+", help="Worktree-relative JSON paths")
    args = parser.parse_args()
    worktree = args.worktree.resolve()
    evidence_root = args.evidence_root.resolve()
    replacements = [(str(worktree), "${AUDIT_WORKTREE}"), (str(evidence_root), "${EVIDENCE_ROOT}"),
                    (str(Path.home()), "${USER_HOME}")]
    replacements.sort(key=lambda pair: len(pair[0]), reverse=True)
    prepared = []
    for relative in args.records:
        path = (worktree / relative).resolve()
        if not path.is_relative_to(worktree) or path.suffix != ".json":
            raise ValueError(f"Not a worktree JSON record: {relative}")
        original = path.read_bytes()
        content = (json.dumps(portable(json.loads(original), replacements), indent=2, sort_keys=True) + "\n").encode()
        prepared.append((path.relative_to(worktree), original, content))
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for relative, original, content in prepared:
        # A nested tmp directory would be ignored by the repository's tmp/ rule.
        portable_path = Path(*relative.parts[1:]) if relative.parts[0] == "tmp" else relative
        target = args.output / portable_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)
        records.append({"source": str(relative), "source_sha256": digest(original),
                        "portable_path": str(portable_path),
                        "portable_sha256": digest(content), "portable_size": len(content)})
    receipt = {
        "issue": 1457, "created_utc": datetime.now(timezone.utc).isoformat(),
        "script_sha256": digest(Path(__file__).read_bytes()),
        "transformation": "JSON serialization, root-prefix placeholders, and full upstream document text replaced by verified hash/URL references; raw receipts remain local.",
        "records": records,
    }
    with (args.output / "retention.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
