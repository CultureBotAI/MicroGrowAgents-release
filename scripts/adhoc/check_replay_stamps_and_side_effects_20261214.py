"""Report replay stamps, the coverage step's code binding, and checksum-log blocks.

Purpose: evidence for issues #2225 and #2226 and for the 2026-12-14 report on replaying
the 12 stale round-1/round-2 receipts after PR #2199.
Inputs (main checkout, read only): data/provenance/round{0,1,2}_manifest.yaml,
data/provenance/replay_results.json, data/checksums.txt.
Outputs: stdout only.
  1. replay stamp counts per round, with every non-VERIFIED activity and its reason;
  2. for act:r2_design_coverage_delivered, what `_script_paths`, `_script_records` and
     `command_code_sha256` return for the recorded command;
  3. blocks in data/checksums.txt for the two round-1 input directories, counted by
     whether they predate 2026-12-14.
Date: 2026-12-14.
"""

from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

import yaml

from microgrowagents.provenance import replay_code

ROOT = Path.cwd()
ROUND1_DIRS = (
    "data/experimental/plate_designs_v10_maxprooptblock_long__results",
    "data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran",
)


def stamps() -> None:
    """Count verification stamps per round and name the ones not VERIFIED."""
    for name in ("round0", "round1", "round2"):
        manifest = yaml.safe_load((ROOT / f"data/provenance/{name}_manifest.yaml").read_text())
        counts: collections.Counter[str] = collections.Counter()
        for activity in manifest["activities"]:
            spec = activity.get("replay")
            if not spec:
                continue
            counts[spec.get("verification_status")] += 1
            if spec.get("verification_status") != "VERIFIED":
                reasons = [o for o in spec.get("known_obstacles") or [] if o.startswith("Replay")]
                print(f"  not VERIFIED: {activity['activity_id']}: {reasons}")
        print(f"{name}: {dict(counts)}")


def coverage_binding() -> None:
    """Show where the coverage step's script digest comes out as None."""
    receipt = json.loads((ROOT / "data/provenance/replay_results.json").read_text())
    command = receipt["act:r2_design_coverage_delivered"]["command"]
    paths = replay_code._script_paths(command, ROOT)
    print("tokens ending .py:", [t for t in command.split() if t.strip("\"'").endswith(".py")])
    # Before #2226 the pinned token came back as a Path in the checkout; since #2226 it is
    # a PinnedScript read from the object store. Show either without assuming the type.
    for item in paths or []:
        if isinstance(item, Path):
            print("_script_paths -> file", item.relative_to(ROOT), "exists:", item.exists())
        else:
            print("_script_paths -> pinned", item)
    if paths is None:
        print("_script_paths -> None")
    records = replay_code._script_records(command, ROOT)
    print("_script_records ->", None if records is None else [
        (name, hashlib.sha256(content).hexdigest()[:12]) for name, content in records])
    print("command_code_sha256 ->", replay_code.command_code_sha256(command, ROOT))


def checksum_blocks() -> None:
    """Count checksum-log blocks for the round-1 inputs, before and on 2026-12-14."""
    counts: collections.Counter[tuple[str, str]] = collections.Counter()
    dates: dict[str, list[str]] = collections.defaultdict(list)
    timestamp = ""
    for line in (ROOT / "data/checksums.txt").read_text().splitlines():
        if line.startswith("Timestamp:"):
            timestamp = line.split()[1][:10]
        elif line.startswith("Data Directory:"):
            directory = line.split(maxsplit=2)[2]
            if directory in ROUND1_DIRS:
                when = "on 2026-12-14" if timestamp == "2026-12-14" else "before"
                counts[(directory.rsplit("/", 1)[1], when)] += 1
                if when == "before":
                    dates[directory].append(timestamp)
    for key, value in sorted(counts.items()):
        print(f"{key[0]} {key[1]}: {value}")
    for directory, seen in dates.items():
        print(f"  {directory.rsplit('/', 1)[1]}: {min(seen)} to {max(seen)}")


if __name__ == "__main__":
    stamps()
    print()
    coverage_binding()
    print()
    checksum_blocks()
