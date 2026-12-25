#!/usr/bin/env python3
"""Read the CLI version and model stamped on each model-bearing event of the recovered sessions.

Purpose: the dated model agent's record (historical_interpretation.dated_model_agent) names
the sessions that observe the model and the CLI versions they ran. Before #1823 the record
named one version (2.1.27) for all of them, with no source in the repository. This script
checks each native session file against the hash the recovery receipt recorded, then, for
every event the receipt lists with a model, checks that record's own hash and reads the
`version` and `model` fields of the native record. It reads and writes no message content.

The receipt hashes a record as its line's bytes with the newline, lines counted from one;
on 2026-12-01 (UTC) that reading reproduced the receipt's hash for all eight model events,
and any other reading is reported as a failure.

Input:  provenance/historical_recovery/2026-09-13.json and the local native session files it
        names (a private archive; the script fails if one is missing or changed).
Output: one line per event on stdout. With --write PATH, also a JSON record of the events,
        their record hashes, versions and models, and the receipt's own hash (no local path);
        PATH must not exist. Exit 1 if a file is missing, a hash differs, or a record's model
        disagrees with the receipt; nothing is written then.
Serves: #1823. Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RECEIPT = "provenance/historical_recovery/2026-09-13.json"
METHOD = (
    "scripts/adhoc/check_native_session_versions_1823.py read each native session file the "
    "receipt names and checked its SHA-256 against the receipt; for each event the receipt "
    "lists with a model it read that line, checked the line's SHA-256 (with its newline) "
    "against the receipt's record_sha256, and read the record's `version` and "
    "`message.model` fields."
)


def read_events(receipt: dict) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Each model event's version and model, read from its verified native record."""
    failures: list[str] = []
    lines_by_source: dict[str, list[bytes]] = {}
    for name, source in receipt["sources"].items():
        if not name.startswith(("r0_", "r1_")):
            continue
        path = Path(source["local_path"]).expanduser()
        if not path.is_file():
            failures.append(f"{name}: the native file is not available here")
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != source["sha256_at_audit"]:
            failures.append(f"{name}: the native file's hash differs from the receipt")
            continue
        lines_by_source[name] = data.splitlines(keepends=True)
    events: dict[str, dict[str, str]] = {}
    for key, event in sorted(receipt["events"].items(), key=lambda kv: kv[1]["timestamp_utc"]):
        if not event.get("model"):
            continue
        if event["source"] not in lines_by_source:
            failures.append(f"{key}: its session {event['source']} was not read")
            continue
        raw = lines_by_source[event["source"]][int(event["line"]) - 1]
        if hashlib.sha256(raw).hexdigest() != event["record_sha256"]:
            failures.append(f"{key}: the record's hash differs from the receipt")
            continue
        record = json.loads(raw)
        model = (record.get("message") or {}).get("model")
        if model != event["model"]:
            failures.append(f"{key}: the record names {model!r}, the receipt {event['model']!r}")
        events[key] = {
            "source": event["source"],
            "timestamp_utc": event["timestamp_utc"],
            "record_sha256": event["record_sha256"],
            "version": str(record.get("version")),
            "model": str(model),
        }
    return events, failures


def main(argv: list[str] | None = None) -> int:
    """Verify the sources, print each model event's version, optionally write the record."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", type=Path, help="write the JSON record here (must not exist)")
    args = parser.parse_args(argv)
    receipt_bytes = (REPO / RECEIPT).read_bytes()
    events, failures = read_events(json.loads(receipt_bytes))
    for key, event in events.items():
        print(
            f"{key:28s} {event['source']:18s} {event['timestamp_utc']}  "
            f"version={event['version']!r}  model={event['model']!r}"
        )
    for failure in failures:
        print("FAIL:", failure)
    if failures:
        return 1
    if args.write:
        if args.write.exists():
            print(f"FAIL: {args.write} exists; not overwritten")
            return 1
        record = {
            "schema_version": 1,
            "made_utc": "2026-12-01",
            "issue": "#1823",
            "method": METHOD,
            "receipt": {"path": RECEIPT, "sha256": hashlib.sha256(receipt_bytes).hexdigest()},
            "events": events,
        }
        args.write.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.write}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
