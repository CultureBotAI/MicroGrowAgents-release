#!/usr/bin/env python3
"""Mark files a public reader does not have as NOT_RELEASED in the deposit manifest copies.

Purpose: owner decision of 2026-11-24 (#1776). The manifests of record mark every file
    that was on the build machine ``IN_REPO``. A public reader has only the public tree and
    the deposit, so in a deposit copy a file that is in neither gets ``NOT_RELEASED``. The
    verifier expects only ``IN_REPO`` and ``GITIGNORED`` files, so it skips these when
    they are absent and a reader with the deposit files gets a pass (#1777). Identity fields
    (hash, size, path) are kept: the copy still says which file an activity used.

    This step is separate from the Round-2 release view. The public copy of the builder
    must build that view (#1756), and a rebuild computes availability from the reader's
    own disk, so the rewrite cannot be part of it.
Inputs (read-only):
    --copies DIR      the four deposit copies (round0/1/2_manifest.yaml, campaign_index.yaml)
    --candidate FILE  the deposit candidate whose members a reader can have
    --repository DIR  this repository; --commit SHA  the commit whose public tree is meant
Outputs: the four rewritten copies under --output (must not exist), with the pins between
    them recomputed, and a JSON summary on stdout. Without --output only the summary is
    printed. No tracked file is written.
Serves: #1776, #1777. Date: 2026-11-24.

Planned, not yet wired: the successor candidate's views script applies the step to each
copy after the release view and before the pins between the copies are rewritten. It
checks the step three ways, as :func:`rewrite_copies` and the command do here: the walk
(:func:`availability_differences`), a comparison of the copy with its input with
availability values and pin digests blanked, and :func:`identity_problems` against a built
public tree. It records the step in its views record. The command below is the same step on finished copies; its output is a
trial result, not a set that can be deposited.

A reader who has regenerated a ``NOT_RELEASED`` file gets it hashed by the verifier: a
match is reported and a difference is a warning, not a failure (#1794).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402

from microgrowagents.provenance.builder.orchestrator import render_yaml  # noqa: E402
from microgrowagents.provenance.manifest import canonical_manifest_sha256  # noqa: E402
from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree  # noqa: E402

#: The value a deposit copy gives a file that is in neither the public tree nor the deposit.
VALUE = "NOT_RELEASED"
#: The values whose files the verifier expects and hashes (``verify_entity_checksums``).
#: It also hashes a ``NOT_RELEASED`` file that is present, without requiring it (#1794).
CHECKED = ("IN_REPO", "GITIGNORED")
ROUNDS = ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml")
INDEX = "campaign_index.yaml"
NAMES = (*ROUNDS, INDEX)


def member_paths(candidate: Path) -> list[str]:
    """The repository paths of a candidate's payload entries."""
    items = json.loads(candidate.read_text()).get("payload_items") or []
    if not items:
        raise ValueError(f"{candidate}: no payload entries")
    return [str(item["repository_path"]) for item in items]


def member_hashes(candidate: Path) -> dict[str, str]:
    """{repository path: SHA-256} of a candidate's payload entries."""
    items = json.loads(candidate.read_text()).get("payload_items") or []
    return {str(item["repository_path"]): str(item["sha256"]) for item in items}


def tree_hasher(
    repository: Path, commit: str, public_tree: Path | None
) -> Callable[[str], str | None]:
    """How to get the SHA-256 a public reader finds at a tree path.

    With a built public tree, the file's bytes there; the tree must be one the builder made
    from ``commit``. Without one, the Git blob at ``commit``: the builder alters some files
    (line filters, withheld identifiers, masked home paths, stripped records), so for those
    the blob is not what a reader gets and a record that names one is not detected.
    """
    if public_tree is not None:
        manifest = public_tree / clean_tree.MANIFEST
        if not manifest.is_file():
            raise ValueError(f"{public_tree} is not a built public tree: no {clean_tree.MANIFEST}")
        built_from = json.loads(manifest.read_text()).get("source_commit")
        if built_from != commit:
            raise ValueError(f"{public_tree} was built from {built_from}, not from {commit}")

    def from_tree(path: str) -> str | None:
        assert public_tree is not None
        target = public_tree / path
        return hashlib.sha256(target.read_bytes()).hexdigest() if target.is_file() else None

    def from_git(path: str) -> str | None:
        try:
            blob = clean_tree._git(repository, "show", f"{commit}:{path}")
        except RuntimeError:  # the builder's Git helper: the path is not in that commit
            return None
        return hashlib.sha256(blob).hexdigest()

    return from_tree if public_tree is not None else from_git


def released_paths(repository: Path, commit: str, members: Iterable[str]) -> frozenset[str]:
    """Every path a public reader can have: the public tree at ``commit`` and the members.

    Run in the development repository only. A built public tree holds none of the paths the
    registry leaves out, so the builder's plan cannot be made from its own commit.
    """
    if (repository / clean_tree.MANIFEST).is_file():
        raise ValueError(
            f"{repository} is a built public tree; compute the released paths in the "
            "development repository"
        )
    resolved = clean_tree._git(repository, "rev-parse", "--verify", f"{commit}^{{commit}}")
    full = clean_tree.resolve_commit(repository, resolved.decode().strip())
    registry = json.loads(clean_tree._git(repository, "show", f"{full}:{clean_tree.REGISTRY}"))
    planned = clean_tree.plan(clean_tree.list_tree(repository, full), registry)
    public = {path for _, _, path in planned["kept"]} | set(planned["added_paths"])
    return frozenset(public | set(members))


def mark_unreleased(
    manifest: dict[str, Any], released: frozenset[str]
) -> tuple[dict[str, Any], list[str]]:
    """Return a copy with ``VALUE`` on each checked file that is not released, and their IDs."""
    marked = copy.deepcopy(manifest)
    changed: list[str] = []
    for entity in marked.get("entities") or []:
        identifier = str(entity.get("entity_id"))
        value = entity.get("availability")
        if value == VALUE:
            raise ValueError(f"a record already carries {VALUE}: {identifier}")
        if value not in CHECKED:
            continue
        path = entity.get("path")
        if not path:
            raise ValueError(f"{identifier} is {value} and has no path; cannot place it")
        if path not in released:
            entity["availability"] = VALUE
            changed.append(identifier)
    return marked, changed


def _by_id(manifest: dict[str, Any], side: str, problems: list[str]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for entity in manifest.get("entities") or []:
        identifier = str(entity.get("entity_id"))
        if identifier in found:
            problems.append(f"{identifier}: listed twice in {side}")
        found[identifier] = entity
    return found


def availability_differences(
    record: dict[str, Any], view: dict[str, Any], released: frozenset[str]
) -> list[str]:
    """Problems in ``view`` against ``record``, judged without the code that made it.

    Allowed: a checked value became ``VALUE`` for a path that is not released. Reported:
    any other change of availability, a released path that carries ``VALUE``, an unreleased
    path left with a checked value, a changed path, hash or size, a record listed twice,
    and a different set of records. The path is read from the record, not from the copy.
    This walk shares the released set with the step; :func:`identity_problems` checks
    that set against what a reader actually gets.
    """
    problems: list[str] = []
    before = _by_id(record, "the manifest of record", problems)
    after = _by_id(view, "the copy", problems)
    problems += [f"{identifier}: not in the manifest of record" for identifier in after
                 if identifier not in before]
    problems += [f"{identifier}: missing from the copy" for identifier in before
                 if identifier not in after]
    for identifier, old in before.items():
        new = after.get(identifier)
        if new is None:
            continue
        for key in ("path", "sha256", "size_bytes"):
            if old.get(key) != new.get(key):
                problems.append(f"{identifier}: {key} changed")
        was, now = old.get("availability"), new.get("availability")
        is_released = old.get("path") in released
        if now == VALUE:
            if was not in CHECKED:
                problems.append(f"{identifier}: {was} became {VALUE}")
            elif is_released:
                problems.append(f"{identifier}: a released path is marked {VALUE}")
        elif was != now:
            problems.append(f"{identifier}: {was} became {now}")
        elif now in CHECKED and not is_released:
            problems.append(f"{identifier}: an unreleased path is left {now}")
    return problems


def identity_problems(
    view: dict[str, Any], members: Mapping[str, str], tree_hash: Callable[[str], str | None]
) -> list[str]:
    """Records left checked whose recorded hash is not what a public reader gets.

    A deposit member must equal the candidate's hash for that path; a tree file must equal
    the hash ``tree_hash`` gives. A record that fails here would give the reader a mismatch.
    """
    problems: list[str] = []
    for entity in view.get("entities") or []:
        if entity.get("availability") not in CHECKED:
            continue
        identifier, path = str(entity.get("entity_id")), str(entity.get("path"))
        expected = members[path] if path in members else tree_hash(path)
        where = "the deposit" if path in members else "the public tree"
        if expected is None:
            problems.append(f"{identifier}: {path} is in neither the deposit nor the public tree")
        elif expected != entity.get("sha256"):
            problems.append(f"{identifier}: its hash differs from the file in {where}")
    return problems


def _masked(structure: dict[str, Any]) -> dict[str, Any]:
    """The structure with the two things the step may change blanked out."""
    masked = copy.deepcopy(structure)
    for entity in masked.get("entities") or []:
        entity["availability"] = "*"
    for key in ("derived_from_manifests", "round_manifests"):
        for pin in masked.get(key) or []:
            pin["sha256"] = "*"
    return masked


def rewrite_copies(
    copies: dict[str, dict[str, Any]], released: frozenset[str]
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, int]]]:
    """Apply the step to finished copies and recompute the pins between them."""
    before = {name: canonical_manifest_sha256(copies[name]) for name in ROUNDS}
    after: dict[str, str] = {}
    rewritten: dict[str, dict[str, Any]] = {}
    summary: dict[str, dict[str, int]] = {}
    for name in NAMES:  # rounds in order, then the index, so each pin sees its upstream copy
        structure, changed = mark_unreleased(copies[name], released)
        pins = (structure.get("derived_from_manifests") if name in ROUNDS
                else structure.get("round_manifests")) or []
        for pin in pins:
            upstream = next((n for n in ROUNDS if before[n] == pin.get("sha256")), None)
            if upstream is None:
                raise ValueError(f"{name}: a pin matches no copy: {pin.get('manifest_id')}")
            if pin.get("manifest_id") != copies[upstream].get("manifest_id"):
                raise ValueError(
                    f"{name}: a pin names {pin.get('manifest_id')} but carries the digest "
                    f"of {copies[upstream].get('manifest_id')}"
                )
            pin["sha256"] = after[upstream]
        problems = availability_differences(copies[name], structure, released)
        if _masked(copies[name]) != _masked(structure):
            problems.append("something other than availability values and pin digests changed")
        if problems:
            raise ValueError(f"{name}: the rewrite went beyond the step: {problems[:5]}")
        rewritten[name] = structure
        if name in ROUNDS:
            after[name] = canonical_manifest_sha256(yaml.safe_load(render_yaml(structure)))
        summary[name] = {"marked": len(changed), "pins_recomputed": len(pins)}
    return rewritten, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--copies", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--public-tree", type=Path,
                        help="a tree built from --commit; tree files are then compared as shipped")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    commit = clean_tree._git(
        args.repository, "rev-parse", "--verify", f"{args.commit}^{{commit}}").decode().strip()
    released = released_paths(args.repository, commit, member_paths(args.candidate))
    copies = {name: yaml.safe_load((args.copies / name).read_text()) for name in NAMES}
    rewritten, summary = rewrite_copies(copies, released)
    hasher = tree_hasher(args.repository, commit, args.public_tree)
    members = member_hashes(args.candidate)
    unverifiable = {name: found for name in ROUNDS
                    if (found := identity_problems(rewritten[name], members, hasher))}
    if unverifiable:
        raise ValueError(f"records left checked that a reader cannot verify: {unverifiable}")
    if args.output is not None:
        args.output.mkdir(parents=True)  # an existing destination is refused
        for name, structure in rewritten.items():
            (args.output / name).write_text(render_yaml(structure))
    candidate = json.loads(args.candidate.read_text())
    print(json.dumps({
        "value": VALUE,
        "commit": commit,
        "candidate": candidate.get("candidate_id"),
        "tree_identities": (
            "the built public tree" if args.public_tree else
            "Git blobs at the commit; a record that names a file the builder alters is NOT "
            "detected this way. Give --public-tree before using the result."),
        "files": summary,
        "marked_records": sum(row["marked"] for row in summary.values()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
