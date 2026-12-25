#!/usr/bin/env python3
"""Make the Round-2 release view: the Round-2 manifest without the records the release drops.

Purpose: owner decisions of 2026-11-19 to 2026-11-25 (#1670, #1745, #1787, #1805). The
    release carries ART's 590 nm run as ART's reported result. It does not carry ART's
    recommendations, the files of the earlier ART run, that run's record, or the closed gap
    about that run's files. ``provenance/deposit/round2_release_view_records.json`` lists
    the dropped records with the decision for each. Two things read that list: the tree
    builder, which strips the public copy of the Round-2 manifest builder, and this module,
    which makes the same view from a built manifest. A test compares the two results.
Inputs:  a built Round-2 manifest (a mapping); the tracked list of dropped records.
Outputs: ``release_view`` returns the view and a record of what was done. As a command it
    reads a manifest file and prints that record as JSON; it writes no file.
Serves: #1805 (and #1754: a kept record left with an empty reference list is refused).
Date: 2026-11-25.

What is done to make the view:
    - a dropped record is removed;
    - a list item that equals a dropped ID is removed and listed (a pruned reference);
    - a single-valued field that equals a dropped ID is refused: a kept record depends on it;
    - a list of a kept record that pruning empties is refused (#1754): the record has lost
      all it referred to there, so it must be dropped or kept by a decision, not in silence;
    - a dropped ID inside free text stays as written and is listed;
    - the derived keys of the stored reproducibility summary are recomputed from the view.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from microgrowagents.provenance.manifest import summarize_reproducibility  # noqa: E402

RECORDS = "provenance/deposit/round2_release_view_records.json"
#: Manifest sections and the key that holds a record's ID.
SECTIONS = {
    "agents": "agent_id",
    "activities": "activity_id",
    "entities": "entity_id",
    "claims": "claim_id",
    "gaps": "gap_id",
    "measurement_modalities": "modality_id",
    "environments": "environment_id",
}


def load_records(repo: Path = REPO) -> dict[str, Any]:
    """The tracked list: ``dropped_records`` (ID -> decision) and ``kept_art_records``."""
    data = json.loads((repo / RECORDS).read_text(encoding="utf-8"))
    dropped = data.get("dropped_records")
    if not isinstance(dropped, dict) or not dropped:
        raise ValueError(f"{RECORDS} names no dropped record")
    for identifier, entry in dropped.items():
        if not all(str(entry.get(key, "")).strip() for key in ("decision", "decided", "reason")):
            raise ValueError(f"{RECORDS}: {identifier} needs a decision, its date and a reason")
    overlap = sorted(set(dropped) & set(data.get("kept_art_records") or []))
    if overlap:
        raise ValueError(f"{RECORDS}: both dropped and kept: {overlap}")
    return data


def dropped_ids(repo: Path = REPO) -> tuple[str, ...]:
    """The IDs of the dropped records, in the order the list gives them."""
    return tuple(load_records(repo)["dropped_records"])


def _record_id(record: dict[str, Any], section: str) -> str | None:
    value = record.get(SECTIONS[section])
    return value if isinstance(value, str) else None


def drop_and_prune(
    manifest: dict[str, Any], dropped: tuple[str, ...]
) -> tuple[dict[str, Any], list[dict[str, str]], list[dict[str, Any]]]:
    """The manifest without the dropped records; the pruned references; the mentions kept."""
    view = copy.deepcopy(manifest)
    found: set[str] = set()
    for section in SECTIONS:
        if section not in view:
            continue
        kept = []
        for record in view[section] or []:
            identifier = _record_id(record, section)
            if identifier in dropped:
                found.add(str(identifier))
            else:
                kept.append(record)
        view[section] = kept
    missing = sorted(set(dropped) - found)
    if missing:
        raise ValueError(f"dropped IDs absent from the manifest (a stale list): {missing}")

    pruned: list[dict[str, str]] = []
    mentions: list[dict[str, Any]] = []

    def walk(node: Any, owner: str, path: list[str]) -> Any:
        if isinstance(node, dict):
            return {key: walk(value, owner, [*path, str(key)]) for key, value in node.items()}
        if isinstance(node, list):
            out = []
            for item in node:
                if isinstance(item, str) and item in dropped:
                    pruned.append({"record": owner, "field": ".".join(path), "removed": item})
                    continue
                out.append(walk(item, owner, path))
            if node and not out:
                raise ValueError(
                    f"{owner} {'.'.join(path)} holds only dropped IDs; pruning would leave it "
                    "empty, so the record must be dropped or kept by a decision (#1754)"
                )
            return out
        if isinstance(node, str):
            if node in dropped:
                raise ValueError(f"{owner} {'.'.join(path)} is a dropped ID; the record depends on it")
            hits = [identifier for identifier in dropped if identifier in node]
            if hits:
                mentions.append({"record": owner, "field": ".".join(path), "names": hits})
        return node

    for key in list(view):
        if key in SECTIONS:
            view[key] = [walk(record, _record_id(record, key) or key, []) for record in view[key]]
        else:
            view[key] = walk(view[key], key, [key])
    return view, pruned, mentions


def release_view(
    manifest: dict[str, Any], records: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The Round-2 release view of a built manifest, and what was done to make it."""
    records = records or load_records()
    dropped = tuple(records["dropped_records"])
    view, pruned, mentions = drop_and_prune(manifest, dropped)
    stored = view.get("reproducibility") or {}
    computed = summarize_reproducibility(view)
    recomputed = sorted(key for key in stored if key in computed and stored[key] != computed[key])
    for key in recomputed:
        stored[key] = computed[key]
    present = {
        str(record.get(key)) for section, key in SECTIONS.items() for record in view.get(section) or []
    }
    kept = list(records.get("kept_art_records") or [])
    absent = sorted(set(kept) - present)
    if absent:
        raise ValueError(f"kept ART records absent from the manifest (a stale list): {absent}")
    return view, {
        "dropped_records": list(dropped),
        "pruned_references": pruned,
        "free_text_mentions_kept": mentions,
        "summary_keys_recomputed": recomputed,
        "art_records_kept": kept,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("manifest", type=Path, help="a built round2_manifest.yaml")
    args = parser.parse_args(argv)
    import yaml

    manifest = json.loads(json.dumps(yaml.safe_load(args.manifest.read_text(encoding="utf-8")), default=str))
    _, done = release_view(manifest)
    json.dump(done, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
