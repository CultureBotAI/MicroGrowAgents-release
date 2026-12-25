#!/usr/bin/env python3
"""Build the deposit copies of the provenance manifests for the 2026-12-01 candidate (#1755).

Purpose: owner decisions of 2026-11-20 to 2026-11-25. The deposit carries the Round-0,
Round-1 and Round-2 manifests and the campaign index. Each copy is its manifest of record
with four kinds of change, made in this order, and nothing else:

1. **Release view (Round 2 only; #1670, #1745, #1787, #1805).** The records listed in
   ``provenance/deposit/round2_release_view_records.json`` are dropped and every reference
   to them is pruned, by ``round2_release_view_1805.release_view``. A kept record that
   would lose every reference in a list is refused (#1754). ART's 590 nm run and its two
   tables stay; ART's earlier run, its files and ART's recommendations do not.
2. **Availability (#1776).** A file that is in neither the public tree nor the deposit is
   marked ``NOT_RELEASED``, by ``deposit_copy_availability_1776.mark_unreleased``. Hash,
   size and path are kept, so the copy still says which file an activity used.
3. **Pins.** A round's ``derived_from_manifests`` digest and the campaign index's per-round
   digests are rewritten to the copies' own canonical digests, so the set verifies alone.
4. **Masking (#1602, #1732, #1733).** Private Drive IDs get the placeholders the public
   tree uses, and user names in home paths are masked.

Since 2026-12-01 the views record also maps every member that records an original to that
original (``derived_members``): the 48-well workbook's redacted view, carried from earlier
candidates, and the copies made by saved producers, each with a derivation record (the two
Round-1 workbooks without a person's name, and the two KG edge files without their stray
carriage returns, #1842). It checks that each original is released neither as it is nor by
its own path, and that any entity pinning it has the recorded hash.

The script also writes one masked member (#1778, owner decision of 2026-11-24): a copy of
``outputs/ablation_det_md/RESULTS.json`` in which the user name of its one home path is
replaced, by a substitution in the file's bytes. The Round-2 copy keeps the original's
record, marked ``NOT_RELEASED``; the views record maps the copy to the original.

Inputs:
  --records DIR      round0/1/2_manifest.yaml and campaign_index.yaml as built (read only).
  --repository DIR   this repository. The placeholders and the public tree's file list are
                     computed from its registry at --commit with the clean-tree builder's
                     own functions. The deposit's members are the planned members of
                     ``prepare_deposit_candidate_20261201.py``, or of the script that
                     --candidate-module names (since 2026-12-04, for later candidates).
  --commit SHA       the commit whose public tree is meant.
  --data-root DIR    the checkout that holds the original of the masked member.
  --public-tree DIR  a public tree built from --commit. Required to write; with it, every
                     record left checked is compared with the bytes a reader gets.
  --output DIR       where the copies and the masked member are written (must not exist),
                     or, with --check, where they are (gitignored).
  --record FILE      where the views record is written (must not exist), or, with --check,
                     read (tracked: provenance/deposit/manifest_views_2026-12-24.json).
  --commit must be the commit the repository has checked out: the planned members and the
  two tracked ART tables are read from the working tree, so another commit would mix two
  states.
With --check: rebuild in memory at --commit and exit 1 if any file on disk differs, or if
the rebuild is refused. The record names no commit of the tree, so the same content is
identical at a later commit; a commit that changes the placeholders or which files are
released makes the check fail.

What a copy depends on, beyond its manifest of record: the private-ID set, the public
tree's file list, the deposit's member list, and the bytes of every file it leaves checked.
A tracked file a copy leaves checked (the views record lists each with its path and hash)
must still have those bytes at the release commit, or the released verifier reports a
mismatch to every reader. Only a check with --public-tree compares them.

Every output is refused unless: no withheld Drive ID, no unmasked home path, no dropped ID
(beyond listed free-text mentions), none of the dropped files' SHA-256 values or paths is
in any copy; each copy equals its manifest of record plus only the allowed changes, by a
walk of the two structures that shares no code with the steps (``residual_differences``);
the availability step changed nothing but availability values
(``availability_differences`` and a comparison with those values blanked); and, with a
built public tree, no record left checked differs from what a reader gets and no file
marked ``NOT_RELEASED`` is in that tree. (From this command a marked file cannot be a
member: every member is in the released set. ``build_views`` checks it for other callers.)

Run in the development repository: the planned members are read from the 2026-11-26
candidate and the 2026-12-01 selection record.

Serves: #1755 (and #1601, #1602, #1732, #1733, #1754, #1776, #1778, #1805, #1842, #1846).
Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping
import copy
import hashlib
import importlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402

from microgrowagents.provenance.builder.orchestrator import render_yaml  # noqa: E402
from microgrowagents.provenance.manifest import (  # noqa: E402
    canonical_manifest_sha256,
    summarize_reproducibility,
)
from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree  # noqa: E402
from scripts.adhoc import deposit_copy_availability_1776 as availability  # noqa: E402
from scripts.adhoc import round2_release_view_1805 as release  # noqa: E402

GENERATOR = "scripts/adhoc/build_deposit_manifest_views_20261201.py"
RECORD = "deposit_manifest_views.json"
ROUNDS = ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml")
INDEX = "campaign_index.yaml"
NAMES = (*ROUNDS, INDEX)
VIEW_OF = "round2_manifest.yaml"
SECTIONS = release.SECTIONS
#: The result file that ships as a masked copy, and the copy's file name (#1778).
MASKED_ORIGINAL = "outputs/ablation_det_md/RESULTS.json"
MASKED_COPY = "ablation_det_md_RESULTS.json"
#: The tracked record that pins the KG files, among them the originals of the edge copies.
KG_MANIFEST = "kg_artifacts_manifest.json"
ART_WORD = re.compile(r"\bART\b")
#: A path into the output directory of ART's earlier run, as kept prose may still name one.
ART_DIR_PATH = re.compile(r"outputs/round3_recommendations/art_dbtl3/")
NOTES = (
    "ART's 590 nm run is ART's reported result in this release (owner decisions of 2026-11-24 "
    "and 2026-11-25, #1787, #1805). The view keeps that run, its two tables and the gap about "
    "what of it is not held, and drops ART's earlier run, the records of its files, the closed "
    "gap about those files and the three claims about ART's recommendations.",
    "Prose is kept as recorded. art_prose_kept lists every field that says ART, and "
    "art_directory_paths_kept every field that names a path into the output directory of "
    "ART's earlier run.",
    "A record marked NOT_RELEASED keeps its hash, size and path: they identify a file the "
    "development repository holds and this release does not.",
)


def art_prose(view: dict[str, Any], pattern: re.Pattern[str] = ART_WORD) -> list[dict[str, Any]]:
    """Where the view's text matches ``pattern``: record, field and number of mentions."""
    found: dict[tuple[str, str], int] = {}

    def walk(node: Any, owner: str, path: list[str]) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, owner, [*path, str(key)])
        elif isinstance(node, list):
            for item in node:
                walk(item, owner, path)
        elif isinstance(node, str) and pattern.search(node):
            key = (owner, ".".join(path))
            found[key] = found.get(key, 0) + len(pattern.findall(node))

    for key, value in view.items():
        if key in SECTIONS:
            for record in value or []:
                identifier = record.get(SECTIONS[key])
                walk(record, identifier if isinstance(identifier, str) else key, [])
        else:
            walk(value, key, [key])
    return [
        {"record": owner, "field": field, "mentions": count}
        for (owner, field), count in found.items()
    ]


def mask_strings(node: Any, replacements: dict[str, str], counts: dict[str, int]) -> Any:
    """Every string with withheld Drive IDs and home-path user names replaced."""
    if isinstance(node, dict):
        return {
            mask_strings(k, replacements, counts): mask_strings(v, replacements, counts)
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [mask_strings(item, replacements, counts) for item in node]
    if not isinstance(node, str):
        return node
    text = node
    for identifier in sorted(replacements, key=len, reverse=True):
        if identifier in text:
            counts["drive_ids"] += text.count(identifier)
            text = text.replace(identifier, replacements[identifier])
    placeholder = r"\g<1>" + clean_tree.USER_PLACEHOLDER
    text, slashed = clean_tree.HOME_PATH.subn(placeholder, text)
    text, dashed = clean_tree.HOME_PATH_DASHED.subn(placeholder, text)
    counts["home_paths"] += slashed + dashed
    return text


def placeholder_map(repository: Path, commit: str) -> dict[str, str]:
    """The withheld-ID placeholders the public clean tree built from ``commit`` uses."""
    registry = json.loads(clean_tree._git(repository, "show", f"{commit}:{clean_tree.REGISTRY}"))
    chosen = {
        "drive_withholding": registry["clean_tree"]["drive_withholding"],
        "kept": clean_tree.list_tree(repository, commit),
    }
    return clean_tree._replacements(repository, chosen)


def residual_differences(
    record: Any,
    view: Any,
    *,
    dropped: tuple[str, ...],
    replacements: dict[str, str],
    recomputed: list[str],
    released: frozenset[str],
    pin_digests: dict[str, str] | None = None,
    summary: dict[str, Any] | None = None,
) -> list[str]:
    """Where a copy differs from its manifest of record beyond the allowed changes.

    Allowed, and nothing else:
    - a record of a section whose own ID is in ``dropped`` is absent, and a list item equal
      to a dropped ID is absent;
    - an entity's ``availability`` is ``NOT_RELEASED`` where the record has a checked value
      and the record's path is not in ``released``; a checked value left on a path that is
      not released is reported too;
    - a string differs only by the masking (this reuses ``mask_strings``; the rest of the
      walk shares no code with what made the copy);
    - a pin digest under ``derived_from_manifests`` or ``round_manifests`` equals
      ``pin_digests[record digest]``, the upstream copy's digest;
    - a ``recomputed`` key of ``reproducibility`` equals ``summary[key]``, computed from the
      copy itself.
    Values must also have the same type, so ``True`` does not pass for ``1``.
    """
    out: list[str] = []
    checked = ("IN_REPO", "GITIGNORED")

    def gone(item: Any, path: list[str]) -> bool:
        if isinstance(item, str):
            return item in dropped
        own = SECTIONS.get(path[0]) if len(path) == 1 else None
        return own is not None and isinstance(item, dict) and item.get(own) in dropped

    def walk(a: Any, b: Any, path: list[str]) -> None:
        where = ".".join(path)
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted({*a, *b}, key=str):
                here = ".".join([*path, str(key)])
                if key not in a or key not in b:
                    out.append(here + " (missing)")
                    continue
                if path == ["reproducibility"] and key in recomputed:
                    if summary is None or b[key] != summary.get(key):
                        out.append(here)
                    continue
                if (
                    key == "sha256"
                    and path
                    and path[0] in ("derived_from_manifests", "round_manifests")
                ):
                    if pin_digests is None or b[key] != pin_digests.get(a[key]):
                        out.append(here)
                    continue
                if key == "availability" and len(path) == 2 and path[0] == "entities":
                    unreleased = a[key] in checked and a.get("path") not in released
                    if b[key] != ("NOT_RELEASED" if unreleased else a[key]):
                        out.append(here)
                    continue
                walk(a[key], b[key], [*path, str(key)])
        elif isinstance(a, list) and isinstance(b, list):
            kept = [item for item in a if not gone(item, path)]
            if len(kept) != len(b):
                out.append(f"{where} (length)")
                return
            for index, (x, y) in enumerate(zip(kept, b)):
                walk(x, y, [*path, str(index)])
        elif isinstance(a, str) and isinstance(b, str):
            if mask_strings(a, replacements, {"drive_ids": 0, "home_paths": 0}) != b:
                out.append(where)
        elif type(a) is not type(b) or a != b:
            out.append(where)

    walk(record, view, [])
    return out


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def masked_copy(data: bytes) -> tuple[bytes, int]:
    """The file's bytes with the user name of each home path replaced, and how many.

    A substitution in the bytes, not a reload: nothing else of the file changes. The file
    must be UTF-8 text.
    """
    text = data.decode("utf-8")
    placeholder = r"\g<1>" + clean_tree.USER_PLACEHOLDER
    text, slashed = clean_tree.HOME_PATH.subn(placeholder, text)
    text, dashed = clean_tree.HOME_PATH_DASHED.subn(placeholder, text)
    return text.encode("utf-8"), slashed + dashed


def _survivors(text: str) -> list[str]:
    """What a shipped text must not carry, whatever map or rule was applied to it."""
    found = []
    bare = text.replace(clean_tree.USER_PLACEHOLDER, "")
    if clean_tree.HOME_PATH.search(bare) or clean_tree.HOME_PATH_DASHED.search(bare):
        found.append("home path with a user name")
    # A locator the registry does not list is not in the placeholder map, so search by shape
    # and by position as the clean-tree builder's survivor check does (#1751).
    tokens = {
        token
        for token in clean_tree.drive_ids(text) | set(clean_tree.POSITIONED_ID.findall(text))
        if not token.startswith("withheld-")
    }
    if tokens:
        found.append(f"{len(tokens)} Drive ID(s) the placeholder map does not know")
    return found


def build_views(
    records: dict[str, str],
    replacements: dict[str, str],
    released: frozenset[str],
    members: Mapping[str, str],
    *,
    masked_original: bytes,
    tree_hash: Callable[[str], str | None] | None = None,
    view_records: dict[str, Any] | None = None,
    derived: tuple[dict[str, Any], ...] = (),
    kg_pins: Mapping[str, str] | None = None,
    decisions: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return {file name: text or bytes} for the four copies, the masked member and the record.

    ``released`` is every path a public reader can have; ``members`` maps a deposit member's
    repository path to its SHA-256. With ``tree_hash``, every record left checked is compared
    with the bytes a reader gets (``identity_problems``). ``kg_pins`` maps a path to the
    SHA-256 that ``kg_artifacts_manifest.json`` pins; a derived member whose original no
    manifest entity pins must have its original pinned there, with the same bytes (#1862).
    ``decisions`` replaces entries of the record's list of decisions, for a candidate that
    was made after one of them was changed; no copy depends on it.
    """
    loaded = {name: yaml.safe_load(records[name]) for name in NAMES}
    built_at = sorted(
        {
            str(agent["git_commit"])
            for name in ROUNDS
            for agent in loaded[name].get("agents") or []
            if agent.get("agent_id") == "agent:mga" and agent.get("git_commit")
        }
    )
    if len(built_at) != 1:
        raise ValueError(
            f"the manifests of record must name one build commit (agent:mga); found {built_at}"
        )
    original_digest = {name: canonical_manifest_sha256(loaded[name]) for name in ROUNDS}

    view2, changes = release.release_view(loaded[VIEW_OF], view_records)
    dropped = tuple(changes["dropped_records"])
    gone_entities = [
        e for e in loaded[VIEW_OF].get("entities") or [] if e.get("entity_id") in dropped
    ]
    gone_hashes = sorted({str(e["sha256"]) for e in gone_entities if e.get("sha256")})
    gone_paths = sorted({str(e["path"]) for e in gone_entities if e.get("path")})
    mentions = changes["free_text_mentions_kept"]

    structures = {**loaded, VIEW_OF: view2}
    texts: dict[str, str] = {}
    view_digest: dict[str, str] = {}
    counts: dict[str, dict[str, int]] = {}
    marked: dict[str, list[str]] = {}
    left_checked: dict[str, list[dict[str, str]]] = {}
    rewritten: list[dict[str, str]] = []
    for name in NAMES:  # rounds in order, then the index, so each pin sees its upstream copy
        structure = copy.deepcopy(structures[name])
        if name in ROUNDS:
            before = structure
            structure, marked[name] = availability.mark_unreleased(before, released)
            problems = availability.availability_differences(before, structure, released)
            if availability._masked(before) != availability._masked(structure):
                problems.append("something other than availability values changed")
            if problems:
                raise ValueError(f"{name}: the availability step went too far: {problems[:5]}")
            if tree_hash is not None:
                unverifiable = availability.identity_problems(structure, members, tree_hash)
                if unverifiable:
                    raise ValueError(
                        f"{name}: records left checked that a reader cannot verify: {unverifiable[:5]}"
                    )
                # The other direction: a marked file must be absent for a reader. The step and
                # its two checks share ``released``; this asks the tree and the deposit.
                held = [
                    str(entity.get("entity_id"))
                    for entity in structure.get("entities") or []
                    if entity.get("availability") == availability.VALUE
                    and (
                        entity.get("path") in members
                        or tree_hash(str(entity.get("path"))) is not None
                    )
                ]
                if held:
                    raise ValueError(
                        f"{name}: marked {availability.VALUE} but a reader has the file: {held[:5]}"
                    )
            left_checked[name] = [
                {
                    "entity": str(entity.get("entity_id")),
                    "in": "the deposit" if entity.get("path") in members else "the public tree",
                    "path": str(entity.get("path")),
                    "sha256": str(entity.get("sha256")),
                }
                for entity in structure.get("entities") or []
                if entity.get("availability") in availability.CHECKED
            ]
        pins = (
            structure.get("derived_from_manifests")
            if name in ROUNDS
            else structure.get("round_manifests")
        )
        for pin in pins or []:
            upstream = next((n for n in ROUNDS if original_digest[n] == pin.get("sha256")), None)
            if upstream is None:
                raise ValueError(
                    f"{name}: a pin matches no manifest of record: {pin.get('manifest_id')}"
                )
            rewritten.append(
                {
                    "in": name,
                    "manifest_id": str(pin.get("manifest_id")),
                    "record_digest": pin["sha256"],
                    "view_digest": view_digest[upstream],
                }
            )
            pin["sha256"] = view_digest[upstream]
        counts[name] = {"drive_ids": 0, "home_paths": 0}
        texts[name] = render_yaml(mask_strings(structure, replacements, counts[name]))
        if name in ROUNDS:
            view_digest[name] = canonical_manifest_sha256(yaml.safe_load(texts[name]))

    # Each copy must be its manifest of record plus only the allowed changes.
    for name in NAMES:
        final = yaml.safe_load(texts[name])
        differences = residual_differences(
            loaded[name],
            final,
            dropped=dropped if name == VIEW_OF else (),
            replacements=replacements,
            recomputed=changes["summary_keys_recomputed"] if name == VIEW_OF else [],
            released=released,
            pin_digests={row["record_digest"]: row["view_digest"] for row in rewritten},
            summary=summarize_reproducibility(final) if name == VIEW_OF else None,
        )
        if differences:
            raise ValueError(
                f"{name} differs from its record beyond the allowed changes: {differences[:5]}"
            )

    for name, text in texts.items():
        leaks = [
            label
            for label, needles in (
                ("withheld Drive ID", list(replacements)),
                ("SHA-256 of a dropped file", gone_hashes),
                ("path of a dropped file", gone_paths),
            )
            if any(needle in text for needle in needles)
        ]
        leaks += _survivors(text)
        # A dropped ID may remain only where it is a listed free-text mention.
        allowed = len([m for m in mentions for _ in m["names"]]) if name == VIEW_OF else 0
        named = sum(text.count(identifier) for identifier in dropped)
        if named > allowed:
            leaks.append(
                f"dropped IDs named {named} time(s), {allowed} listed as free-text mentions"
            )
        if leaks:
            raise ValueError(f"{name} still carries: {leaks}")

    # The masked member: the pinned original with the user name of its home path replaced.
    pin = next(
        (e for e in loaded[VIEW_OF].get("entities") or [] if e.get("path") == MASKED_ORIGINAL),
        None,
    )
    if pin is None or pin.get("sha256") != _sha256(masked_original):
        raise ValueError(f"{MASKED_ORIGINAL}: the bytes given are not the file Round 2 pins")
    if MASKED_ORIGINAL in released:
        raise ValueError(f"{MASKED_ORIGINAL} is released as it is; the masked copy replaces it")
    masked_bytes, masked_count = masked_copy(masked_original)
    if masked_count < 1 or _survivors(masked_bytes.decode("utf-8")):
        raise ValueError(f"{MASKED_ORIGINAL}: the masked copy is not clean")
    if any(identifier in masked_bytes.decode("utf-8") for identifier in replacements):
        raise ValueError(f"{MASKED_ORIGINAL}: the masked copy carries a withheld Drive ID")

    # The derived copies: each a deposit member with its derivation record; its original
    # is neither released nor a member, and an entity that pins the original has its hash.
    derived_rows = []
    for item in derived:
        copy_path, original = str(item["repository_path"]), str(item["original_path"])
        if members.get(copy_path) != item["sha256"]:
            raise ValueError(f"{copy_path}: not a deposit member with the recorded hash")
        if original in released or original in members:
            raise ValueError(f"{original}: released as it is; its copy replaces it")
        pins = [
            (name, entity)
            for name in ROUNDS
            for entity in loaded[name].get("entities") or []
            if entity.get("path") == original
        ]
        if any(entity.get("sha256") != item["original_sha256"] for _, entity in pins):
            raise ValueError(f"{original}: an entity pins other bytes than the derivation record")
        if not pins and (kg_pins or {}).get(original) != item["original_sha256"]:
            raise ValueError(
                f"{original}: no manifest entity pins it, and {KG_MANIFEST} does not pin the "
                "bytes its derivation record names"
            )
        derived_rows.append(
            {
                "copy": copy_path,
                "copy_sha256": item["sha256"],
                "copy_size_bytes": item["size_bytes"],
                "derivation_record": item["derivation_record"],
                "original_path": original,
                "original_sha256": item["original_sha256"],
                "pinned_by": sorted(f"{entity['entity_id']} in {name}" for name, entity in pins)
                or [f"{KG_MANIFEST} (no manifest entity has this path)"],
            }
        )

    stated = {
        "#1601": "the manifests ship as deposit payload entries (owner, 2026-11-20)",
        "#1733": "deposit copies carry the public tree's Drive-ID placeholders (owner, 2026-11-22)",
        "#1732": "user names in home paths are masked (owner, 2026-11-22)",
        "#1670": "ART's recommendations are not part of this release (owner, 2026-11-19)",
        "#1776": "a file in neither the public tree nor the deposit is marked NOT_RELEASED (owner, 2026-11-24)",
        "#1778": "one held result file ships as a masked copy (owner, 2026-11-24)",
        "#1787": "ART's 590 nm run is ART's reported result (owner, 2026-11-24)",
        "#1805": "ART's earlier run is dropped from the release view (owner, 2026-11-25)",
        "#1842": "the two KG edge files ship as cleaned copies (owner, 2026-12-01)",
        "#1846": "the Round-1 data ships; the two workbooks as copies without a person's name (owner, 2026-11-30 and 2026-12-01)",
        "#1847": "the five tracked files of ART's 590 nm run ship, with their Round-2 records (owner, 2026-11-30)",
        "#1852": "the 590 nm run's three model objects ship, by the owner's sign-off (2026-11-30)",
    }
    unknown = sorted(set(decisions or {}) - set(stated))
    if unknown:
        raise ValueError(f"no such decision in the views record: {unknown}")
    record = {
        "schema_version": 3,
        "generator": GENERATOR,
        "decisions": {**stated, **(decisions or {})},
        "built_from": {
            "manifests_of_record_commit": built_at[0],
            "public_tree": (
                "The placeholders and the list of released files are computed at the commit "
                "given to the command. No commit is recorded: a check at a later commit "
                "rebuilds every copy and compares every byte."
            ),
        },
        "placeholder": clean_tree._placeholder_prefix({"decision": "#1602"})
        + "NN"
        + clean_tree.PLACEHOLDER_SUFFIX,
        "manifests_of_record": {
            name: {
                "file_sha256": _sha256(records[name].encode("utf-8")),
                "size_bytes": len(records[name].encode("utf-8")),
                **({"canonical_sha256": original_digest[name]} if name in ROUNDS else {}),
            }
            for name in NAMES
        },
        "copies": {
            name: {
                "file_sha256": _sha256(texts[name].encode("utf-8")),
                "size_bytes": len(texts[name].encode("utf-8")),
                **({"canonical_sha256": view_digest[name]} if name in ROUNDS else {}),
                "masked": counts[name],
            }
            for name in NAMES
        },
        "pins_rewritten": rewritten,
        "availability": {
            "value": availability.VALUE,
            "rule": (
                "a file the manifest of record marks IN_REPO or GITIGNORED is marked "
                "NOT_RELEASED unless its path is in the public tree or is a deposit member"
            ),
            "identities_compared_with_a_built_public_tree": tree_hash is not None,
            "by_copy": {
                name: {
                    "marked": len(marked[name]),
                    "left_checked": left_checked[name],
                }
                for name in ROUNDS
            },
        },
        "masked_members": [
            {
                "copy": MASKED_COPY,
                "copy_sha256": _sha256(masked_bytes),
                "copy_size_bytes": len(masked_bytes),
                "home_paths_masked": masked_count,
                "original_path": MASKED_ORIGINAL,
                "original_sha256": _sha256(masked_original),
                "original_size_bytes": len(masked_original),
                "pinned_by": str(pin.get("entity_id")),
                "what_changed": (
                    "the user name in each home path, replaced in the file's bytes; nothing else"
                ),
            }
        ],
        "derived_members": derived_rows,
        "round2_release_view": {
            **changes,
            "art_prose_kept": art_prose(view2),
            "art_directory_paths_kept": art_prose(view2, ART_DIR_PATH),
            "notes": list(NOTES),
            "dropped_file_identities": (
                "the dropped file records carried SHA-256 values and paths; none appears in any copy"
            ),
        },
    }
    return {
        **texts,
        MASKED_COPY: masked_bytes,
        RECORD: json.dumps(record, indent=2, sort_keys=True) + "\n",
    }


def head_commit(repository: Path) -> str:
    """The full commit ``repository`` has checked out."""
    return clean_tree._git(repository, "rev-parse", "HEAD").decode().strip()


def _bytes(value: str | bytes) -> bytes:
    return value if isinstance(value, bytes) else value.encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--data-root", type=Path, default=REPO)
    parser.add_argument("--public-tree", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--candidate-module", default="prepare_deposit_candidate_20261201")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not args.check and args.public_tree is None:
        parser.error("--public-tree is required to write the copies")

    candidate = importlib.import_module(f"scripts.adhoc.{args.candidate_module}")
    commit = clean_tree.resolve_commit(args.repository, args.commit)
    checked_out = head_commit(args.repository)
    if checked_out != commit:
        raise ValueError(
            f"--commit {commit} is not the commit {args.repository} has checked out "
            f"({checked_out}); the members are read from the working tree"
        )
    records = {name: (args.records / name).read_text(encoding="utf-8") for name in NAMES}
    planned = candidate.load_planned_members(args.repository)
    members = {str(item["repository_path"]): str(item["sha256"]) for item in planned}
    derived = tuple(item for item in planned if "original_path" in item)
    kg_checksums = json.loads((args.repository / KG_MANIFEST).read_text(encoding="utf-8"))
    kg_pins = {path: str(entry["sha256"]) for path, entry in kg_checksums["checksums"].items()}
    try:
        outputs = build_views(
            records,
            placeholder_map(args.repository, commit),
            availability.released_paths(args.repository, commit, members),
            members,
            masked_original=(args.data_root / MASKED_ORIGINAL).read_bytes(),
            derived=derived,
            kg_pins=kg_pins,
            decisions=getattr(candidate, "VIEW_DECISIONS", None),
            tree_hash=(
                availability.tree_hasher(args.repository, commit, args.public_tree)
                if args.public_tree is not None
                else None
            ),
        )
    except ValueError as error:
        if not args.check:
            raise
        # A refused rebuild is a difference: the copies on disk cannot be made at this commit.
        print(json.dumps({"check": "differ", "files": [], "refused": str(error)}))
        return 1
    targets = {name: (args.record if name == RECORD else args.output / name) for name in outputs}
    if args.check:
        on_disk = json.loads(args.record.read_text()) if args.record.is_file() else {}
        compared = (on_disk.get("availability") or {}).get(
            "identities_compared_with_a_built_public_tree"
        )
        if args.public_tree is None and compared is True:
            # The record says the identities were compared when it was written; this check
            # has no tree, so it rebuilds the record as it was written and says so.
            rebuilt = json.loads(outputs[RECORD])
            rebuilt["availability"]["identities_compared_with_a_built_public_tree"] = True
            outputs[RECORD] = json.dumps(rebuilt, indent=2, sort_keys=True) + "\n"
        differ = [
            name
            for name, content in outputs.items()
            if not targets[name].is_file() or targets[name].read_bytes() != _bytes(content)
        ]
        print(
            json.dumps(
                {
                    "check": "differ" if differ else "identical",
                    "files": differ,
                    "identities": (
                        "compared with the built public tree"
                        if args.public_tree is not None
                        else "not compared in this run (no --public-tree)"
                    ),
                }
            )
        )
        return 1 if differ else 0
    if args.output.exists() or args.record.exists():
        raise FileExistsError(
            f"output exists: {args.output if args.output.exists() else args.record}"
        )
    args.output.mkdir(parents=True)
    args.record.parent.mkdir(parents=True, exist_ok=True)
    for name, content in outputs.items():
        targets[name].write_bytes(_bytes(content))
    print(
        json.dumps({name: _sha256(_bytes(content)) for name, content in outputs.items()}, indent=2)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
