"""The current deposit candidate's records name only files that ship (#1869).

The 2026-12-01 candidate named three 2026-11-26 records that the public clean tree leaves
out: text carried forward from the previous candidate and never updated, the same kind of
defect as #1866. This test follows the release-scope registry's current candidate, so every
later candidate meets the same rule. Every repository path under ``provenance/``, ``docs/`` or
``scripts/`` must exist here and not be left out of the public tree. The paths checked are those
that the candidate, its selection record and its record-type members (the views record, the
derivation records) name. Paths elsewhere (root-level records such as manifests, ``tests/``) are
not read, and existence is checked in this working tree; in the public tree that is what ships.

Two kinds of field are exempt, each for a stated reason:
- the identities of deposit members and of withheld originals, whose files the deposit
  carries or withholds by decision, whether or not the public tree has them;
- lineage pointers to the previous candidate's records, which stay in the development
  repository with that candidate (#1713).

It also checks that no string of the release-scope registry calls a superseded candidate the
current one (#1748, #1875).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree
from tests.release_tree import unless_shipped

REPO = Path(__file__).resolve().parents[1]
REGISTRY = json.loads(
    (REPO / "provenance/deposit/release_scope_2026-11-16.json").read_text(encoding="utf-8")
)
CURRENT = REGISTRY["deposit_candidate"]["current"]

#: A repository path in running text, without trailing punctuation or a template's `<...>`;
#: not the tail of a longer path such as `data/provenance/...`.
PATH = re.compile(r"(?<![A-Za-z0-9_./-])(?:provenance|docs|scripts)/[A-Za-z0-9_./-]*[A-Za-z0-9_/]")

#: Fields that name deposit members or withheld originals, not records (list indices as []).
MEMBER_FIELDS = {
    ".payload_items[].repository_path",
    ".payload_items[].acquisition_path",
    ".payload_items[].deposit_path",
    ".excluded_originals[].repository_path",
    ".art_files_shipped_by_decision.repository_paths[]",
    ".art_references_kept[].repository_path",
    ".unresolved_items[].repository_path",
    ".files[].path",
    ".derived[].path",
    ".derived[].original.path",
}
#: Lineage pointers to earlier candidates' records, which stay in the development repository
#: (#1713): what a record derives from or supersedes, and where a selection row's fingerprint
#: was first taken when no manifest pins the file (the row itself repeats the fingerprint). Only
#: a pin in that form is lineage; any other pin is checked (#1875).
LINEAGE_FIELDS = {".derived_from.path", ".supersedes", ".files[].pinned_by (fingerprint)"}
FINGERPRINT_PIN = re.compile(r"the fingerprint the selection of \d{4}-\d{2}-\d{2} took of this file \(")


def named_paths(record: Any) -> dict[str, set[str]]:
    """Each repository path that `record` names, with the fields that name it."""
    found: dict[str, set[str]] = {}

    def walk(node: Any, field: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, f"{field}.{key}")
        elif isinstance(node, list):
            for value in node:
                walk(value, f"{field}[]")
        elif isinstance(node, str):
            if field == ".files[].pinned_by" and FINGERPRINT_PIN.match(node):
                field = ".files[].pinned_by (fingerprint)"
            for match in PATH.findall(node):
                found.setdefault(match, set()).add(field)

    walk(record, "")
    return found


def left_out(path: str) -> str | None:
    """The rule that leaves `path` out of the public tree, as the builder applies it, or None."""
    clean = REGISTRY.get("clean_tree", {})
    publication = clean.get("publication_exclusions", [])
    rules = ([(rule, "follow_up_paper") for rule in REGISTRY["follow_up_paper"]["tracked_paths"]]
             + [(rule, "dependent") for rule in clean.get("dependent_exclusions", [])]
             + [(rule, "publication") for rule in publication])
    kept = {keep["path"] for rule in publication for keep in rule.get("keep", [])}
    # A named directory is left out when a rule covers the files inside it.
    probe = path + "_" if path.endswith("/") else path
    for rule, why in rules:
        if clean_tree._matches(probe, rule):
            if why == "publication" and path in kept:
                return None
            return f"{why}: {rule['path']}"
    return None


def problems(record: Any) -> list[str]:
    """Paths in `record` that are absent or left out of the public tree, outside exempt fields."""
    found = []
    for path, fields in sorted(named_paths(record).items()):
        checked = fields - MEMBER_FIELDS - LINEAGE_FIELDS
        if not checked:
            continue
        where = ", ".join(sorted(checked))
        if not (REPO / path).exists():
            found.append(f"{path}: absent <- {where}")
        elif (rule := left_out(path)) is not None:
            found.append(f"{path}: left out ({rule}) <- {where}")
    return found


def _records() -> list[str]:
    """The current candidate, its selection record and its record-type members."""
    candidate = json.loads((REPO / CURRENT).read_text(encoding="utf-8"))
    paths = {CURRENT}
    for path, fields in named_paths(candidate).items():
        if re.fullmatch(r"provenance/deposit/successor_additions_[0-9-]+\.json", path) and (
            fields - LINEAGE_FIELDS
        ):
            paths.add(path)
    for item in candidate["payload_items"]:
        if item["repository_path"].startswith("provenance/deposit/"):
            paths.add(item["repository_path"])
    return sorted(paths)


@pytest.mark.parametrize("record", _records())
def test_every_path_a_current_record_names_ships(record: str) -> None:
    """No field outside the exempt ones names a file that is absent or left out (#1869)."""
    assert problems(json.loads((REPO / record).read_text(encoding="utf-8"))) == []


@unless_shipped("provenance/deposit/candidate_2026-12-01.json")
def test_the_check_finds_what_1869_found() -> None:
    """The 2026-12-01 candidate's fields that named 2026-11-26 records are found (#1869).

    It runs where that candidate is kept, the development repository.
    """
    earlier = REPO / "provenance/deposit/candidate_2026-12-01.json"
    found = "\n".join(problems(json.loads(earlier.read_text(encoding="utf-8"))))
    for field in (".candidate_extensions.cited_results", ".candidate_extensions.curated_inputs",
                  ".candidate_extensions.provenance_manifests",
                  ".terms_profiles.curated_inputs.notice_sources[]"):
        assert field in found, field
    assert "provenance/deposit/successor_additions_2026-11-26.json" in found
    assert "provenance/deposit/manifest_views_2026-11-26.json" in found


def test_exempt_fields_are_still_read() -> None:
    """An exempt field does not hide the same path named elsewhere in the record."""
    record = {
        "derived_from": {"path": "provenance/deposit/no_such_record.json"},
        "terms_profiles": {"x": {"notice_sources": ["provenance/deposit/no_such_record.json"]}},
    }
    assert problems(record) == [
        "provenance/deposit/no_such_record.json: absent <- .terms_profiles.x.notice_sources[]"
    ]


#: A sentence that calls a dated candidate the current one, in the present tense; the date is the
#: one nearest the claim (no other date between them).
CALLED_CURRENT = re.compile(
    r"(\d{4}-\d{2}-\d{2}) candidate\b(?:(?!\d{4}-\d{2}-\d{2})[^.;()])*?\bis the current one"
    r"|candidate of (\d{4}-\d{2}-\d{2}), the current one"
)


def test_no_registry_string_calls_a_superseded_candidate_current() -> None:
    """Only the registry's current candidate may be called the current one (#1748, #1875).

    Each dated note keeps the state of its day, so a note written when a candidate was current
    has to move to the past tense when the next one replaces it; seven had not (#1875).
    """
    current = re.search(r"candidate_(\d{4}-\d{2}-\d{2})\.json", CURRENT)
    assert current is not None
    called = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, str):
            for match in CALLED_CURRENT.finditer(node):
                if (match.group(1) or match.group(2)) != current.group(1):
                    called.append(match.group(0))

    walk(REGISTRY)
    assert called == []


def test_a_fingerprint_pin_is_lineage_and_any_other_pin_is_checked() -> None:
    """Only the documented fingerprint form of a pin is exempt (#1875, finding 10)."""
    lineage = ("the fingerprint the selection of 2026-11-26 took of this file (no manifest "
               "records it; provenance/deposit/no_such_selection.json)")
    other = "provenance/deposit/no_such_pin.json"
    record = {"files": [{"pinned_by": lineage}, {"pinned_by": other}]}
    assert problems(record) == ["provenance/deposit/no_such_pin.json: absent <- .files[].pinned_by"]
