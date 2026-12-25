#!/usr/bin/env python3
"""Derive the 2026-12-24 deposit candidate and its selection record from the 2026-12-23 ones (#2338).

Purpose: the next candidate keeps the 2026-12-23 payload, with two changes.
- The four deposit copies of the provenance manifests, their record and the masked copy of one
  result file are replaced by ones built from new manifests of record. A gap record's text was
  corrected (#2337), and the manifests hold that text.
- One archive is added (owner decision of 2026-12-23): the evaluation reports and receipts of
  the Codex units cohort v1.1, which the cohort's execution account indexes and which neither
  release held. The preservation receipt is in it as a copy with the user name of its one home
  path masked; the original is held.
Every other entry is the 2026-12-23 candidate's, byte for byte.

Steps and inputs (all tracked, except for `carried` and `added`):
  carried    --rows, the output of scripts/adhoc/select_successor_additions_20261201.py run now
             on the local files against this candidate's manifests of record. Its rows must be
             those of the 2026-12-01 selection record, apart from the bytes of the two files
             regenerated for the 2026-12-21 candidate.
  added      --root, the folder that holds the new archive; --data-root, the checkout that holds
             the original of the masked copy. The archive's bytes must be the recorded ones, it
             must be the archive its tracked record describes, the copy in it must be the
             masking of the original, and the selection's content scan must find nothing in its
             files.
  selection  the 2026-12-23 selection record, and the identities pinned below.
  candidate  the 2026-12-23 candidate, the new selection record and the new views record;
             --source-commit, a commit that holds the input candidate.
  ``load_planned_members`` gives the manifest-copy builder every entry that it does not make, and
  ``VIEW_DECISIONS`` the decision the views record states for #1852.
Outputs: provenance/deposit/successor_additions_2026-12-24.json and
         provenance/deposit/candidate_2026-12-24.json, or --output; written only to an absent path.
         With --check nothing is written: the tracked record must equal the one derived now.
Serves:  #2338 (and #2337; deposit #1411). Date: 2026-12-24.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

PREVIOUS = "provenance/deposit/candidate_2026-12-23.json"
PREVIOUS_ADDITIONS = "provenance/deposit/successor_additions_2026-12-23.json"
PREVIOUS_VIEWS = "provenance/deposit/manifest_views_2026-12-22.json"
PREVIOUS_VIEWS_DIR = "data/provenance/deposit_views/2026-12-21"
PREVIOUS_PAGE = "docs/DEPOSIT_CANDIDATE_20261223.md"
PREVIOUS_ID = "mga-deposit-2026-12-23"
PREVIOUS_GENERATOR = "scripts/adhoc/prepare_deposit_candidate_20261223.py"
#: The first record of the files carried since the 2026-12-01 candidate; later records repeat its rows.
FIRST_SELECTION = "provenance/deposit/successor_additions_2026-12-01.json"
OUTPUT = "provenance/deposit/candidate_2026-12-24.json"
ADDITIONS = "provenance/deposit/successor_additions_2026-12-24.json"
VIEWS_RECORD = "provenance/deposit/manifest_views_2026-12-24.json"
VIEWS_DIR = "data/provenance/deposit_views/2026-12-24"
PAGE = "docs/DEPOSIT_CANDIDATE_20261224.md"
GENERATOR = "scripts/adhoc/prepare_deposit_candidate_20261224.py"
CANDIDATE_ID = "mga-deposit-2026-12-24"
RECORDED = "2026-12-24"

#: The manifests of record, built at the merge commit of the gap record's correction (#2337).
#: The views record must name the same.
MANIFESTS_OF_RECORD: dict[str, str] = {
    "round0_manifest.yaml": "1139c6912a47752ff03ca922a5d5c3f9c84fed807cdd623cefa756ce437ce66f",
    "round1_manifest.yaml": "cce7199c611b50b9a03c280f18740720020013c7f783b3a0212fc2a83018f097",
    "round2_manifest.yaml": "0d43a41641ed313dc9b63cb1daeb61f4cd190d4dde90de480252df4e02bdf952",
}
#: The ones the 2026-12-23 selection record was read against.
PREVIOUS_MANIFESTS_OF_RECORD: dict[str, str] = {
    "round0_manifest.yaml": "db218f190127952b0e1f8799dde8a0ac82ac08c450af9367d0ed6d5df161e96d",
    "round1_manifest.yaml": "89f60702e0fb5c3629f162ad254e60867bb7ed8bbb15599d4d9fff5ea0044427",
    "round2_manifest.yaml": "7b12c9a726fb3b8613d904435798cffd09563c770f38da305af2bfdbd89ca8ca",
}

#: The new entry and its tracked record. archive_evaluation_reports_20261224.py packs the archive
#: and writes the record.
ACCOUNT = "provenance/agentic_program_units_v1_1_execution_account.json"
REPORTS_ARCHIVE = "outputs/agentic_evaluation_reports/codex_units_v1_1_evaluation_reports_2026-12-24.zip"
REPORTS_IDENTITY = {
    "sha256": "6008591d323cc9b484a0f99d5f9ecaf7a70482c484241feb6f50b1466398f7f8",
    "size_bytes": 4097919,
}
REPORTS_RECORD = "provenance/deposit/evaluation_reports_archive_2026-12-24.json"
REPORTS_GROUP = "evaluation_reports"
#: The preservation receipt as the execution account indexes it. It is held: it carries a home
#: path, and a copy with the user name masked is in the archive.
RECEIPT = "outputs/913-completed-ladder-preservation-20260915T0546Z.json"
RECEIPT_IDENTITY = {
    "sha256": "2b9f4ad020d62b7ac9f0cde7bfbcb5d6c89cd46d710639a42b25b281e6a19997",
    "size_bytes": 3356915,
}
MODEL_RECORD = "provenance/deposit/art_590_model_objects_2026-12-01.json"
CLEARANCE = "provenance/deposit/deposit_clearance_2026-12-20.json"
HELD_BECAUSE = (
    "carries home_path; a copy with the user name in its one home path replaced ships in its "
    f"place, inside {REPORTS_ARCHIVE} (owner decision of 2026-12-23, #2338)"
)
#: What the selection's content scan finds in the receipt's original, which does not ship.
ORIGINAL_SCAN = {"home_path": 1}
DECIDED_BY = "selected_by_prepare_deposit_candidate_20261224"

#: What the views record says of #1852; build_deposit_manifest_views_20261201.py reads it.
VIEW_DECISIONS = {
    "#1852": (
        "the 590 nm run's three model objects are left out (owner, 2026-12-22); the candidates from "
        "2026-12-01 to 2026-12-21 carried them, by the owner's sign-off of 2026-11-30"
    ),
}

REPORTS_PROFILE: dict[str, Any] = {
    "attribution": (
        "MicroGrowAgents, for the reports, the plots and the receipts; cite the project as in "
        "CITATION.cff. AI models wrote the factor selections that the reports score."
    ),
    "notice_sources": [ADDITIONS, REPORTS_RECORD, CLEARANCE],
    "recorded_terms": (
        "Reports, plots and receipts that the project's code wrote for the Codex units cohort "
        "v1.1: scores, summaries, audits and lists of files with their hashes. They carry the "
        "project's CC BY 4.0 data licence. The factor selections they score were written by AI "
        "models in the trials; like the trial records, those answers are not covered by that "
        "licence (owner decision of 2026-12-03). The owner decided on 2026-12-23 that the items "
        "ship (#2338); the terms here apply the earlier decisions to them. One receipt is in the "
        "archive as a copy with the user name of its home path masked."
    ),
    "required_action": "None.",
}
REPORTS_EXTENSION = (
    "The four report folders and the two receipts that the execution account of the Codex units "
    f"cohort v1.1 indexes, in one archive (#2338); {REPORTS_RECORD} gives each file in it, and "
    "the preservation receipt is in it as a masked copy."
)
REPORTS_SELECTION = (
    "the four report folders and the two receipts that the execution account of the Codex units "
    "cohort v1.1 indexes ship in one archive, the preservation receipt as a copy with the user "
    f"name of its home path masked (owner, 2026-12-23, #2338, {REPORTS_RECORD})"
)
EXCLUDED_REASON = (
    "Holds a home path with a user name; a copy with the name masked ships (owner decision of "
    "2026-12-23, #2338), and the execution account keeps pinning this original."
)
REMOVED = {
    "provenance_manifests": {
        "decision": (
            "the deposit copies of the provenance manifests and their record are replaced by the "
            "ones built for this candidate, from manifests of record that hold the corrected gap "
            "text (#2337)"
        ),
        "payload_items": 5,
    },
    "cited_results": {
        "decision": (
            "the masked copy in the earlier copies' folder is replaced by the one built for this "
            "candidate, with the same bytes (#1778)"
        ),
        "payload_items": 1,
    },
}
SCOPE = (
    "the 2026-12-23 candidate's entries, with new deposit copies of the provenance manifests "
    "(#2337), and with the archive of the evaluation reports and receipts of the Codex units "
    "cohort v1.1 added (#2338). The 2026-12-23 candidate kept "
)
#: Text replaced in every string of the candidate, and how often each is expected.
REPLACEMENTS: dict[str, tuple[str, int]] = {
    PREVIOUS_ADDITIONS: (ADDITIONS, 74),
    PREVIOUS_VIEWS: (VIEWS_RECORD, 12),
    PREVIOUS_VIEWS_DIR: (VIEWS_DIR, 15),
    PREVIOUS_PAGE: (PAGE, 1),
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _replace(node: Any, table: dict[str, tuple[str, int]], counts: Counter[str]) -> Any:
    """`node` with every replacement applied to its strings; counts what was replaced."""
    if isinstance(node, dict):
        return {key: _replace(value, table, counts) for key, value in node.items()}
    if isinstance(node, list):
        return [_replace(value, table, counts) for value in node]
    if isinstance(node, str):
        for old, (new, _) in table.items():
            counts[old] += node.count(old)
            node = node.replace(old, new)
    return node


def replaced(node: Any, table: dict[str, tuple[str, int]]) -> Any:
    """`node` with the replacements; refused if any is not found as often as expected."""
    counts: Counter[str] = Counter()
    new = _replace(node, table, counts)
    expected = {old: count for old, (_, count) in table.items()}
    if dict(counts) != expected:
        raise ValueError(f"replacements differ from those expected: {dict(counts)} != {expected}")
    return new


def _left_out_tool(name: str) -> ModuleType:
    """A script of an earlier candidate, loaded by name when it is used.

    The public tree leaves these scripts out. An import statement would fail its type check there (#2346).
    """
    return importlib.import_module(f"scripts.adhoc.{name}")


def _scan(contents: dict[str, bytes]) -> dict[str, dict[str, int]]:
    """What the selection's content scan finds in each of these files, by name; nothing found is left out."""
    selection = _left_out_tool("select_successor_additions_1778")
    later = _left_out_tool("select_successor_additions_20261126")

    identities = selection.art_identities(REPO) | later.superseded_art_identities(REPO)
    models = json.loads((REPO / MODEL_RECORD).read_text(encoding="utf-8"))["members"]
    identities |= {member["sha256"] for member in models}
    handles = selection.operator_handles(REPO)
    found = {name: selection.scan(content, identities, handles) for name, content in contents.items()}
    return {name: matches for name, matches in found.items() if matches}


def scan_archive(data: bytes) -> dict[str, dict[str, int]]:
    """What the selection's content scan finds, by file of the archive."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return _scan({name: archive.read(name) for name in archive.namelist()})


def check_added(root: Path, data_root: Path) -> None:
    """Refuse the new archive if its bytes, its record, its masked copy or its scan are not the recorded ones."""
    from scripts.adhoc import archive_evaluation_reports_20261224 as reports

    data = (root / REPORTS_ARCHIVE).read_bytes()
    if {"sha256": _sha256(data), "size_bytes": len(data)} != REPORTS_IDENTITY:
        raise ValueError(f"not the recorded bytes: {REPORTS_ARCHIVE}")
    if found := scan_archive(data):
        raise ValueError(f"the scan finds {found}: {REPORTS_ARCHIVE}")
    record = reports.record(data, REPO)
    if reports.render(record) != (REPO / REPORTS_RECORD).read_text(encoding="utf-8"):
        raise ValueError(f"not the archive its record describes: {REPORTS_ARCHIVE}")
    # The copy in the archive against the original, which stays in the development checkout.
    (item,) = [item for item in record["items"] if item["kind"] == "masked_copy"]
    if item["original"] != {"path": RECEIPT, "sha256": RECEIPT_IDENTITY["sha256"]}:
        raise ValueError(f"the record names another original than the one this candidate holds: {RECEIPT}")
    original = (data_root / RECEIPT).read_bytes()
    if {"sha256": _sha256(original), "size_bytes": len(original)} != RECEIPT_IDENTITY:
        raise ValueError(f"not the recorded bytes: {RECEIPT}")
    account = json.loads((REPO / ACCOUNT).read_text(encoding="utf-8"))
    if reports.masked_from(data, account, original) != item["home_paths_masked"]:
        raise ValueError(f"the record counts other masked paths than the original has: {REPORTS_ARCHIVE}")
    if _scan({RECEIPT: original}) != {RECEIPT: ORIGINAL_SCAN}:
        raise ValueError(f"the scan of the original is not the recorded one: {RECEIPT}")


def check_carried(now: dict[str, Any], recorded: dict[str, Any]) -> None:
    """Refuse carried rows that were not read against this candidate's manifests of record.

    Apart from those manifests, the rows must hold what the 2026-12-21 candidate's check asks of
    them: the 2026-12-01 record's rows, with the bytes of the two files regenerated for #2161.
    """
    earlier = _left_out_tool("prepare_deposit_candidate_20261221")
    if now.get("manifests_of_record") != MANIFESTS_OF_RECORD:
        raise ValueError("the rows were not read against this candidate's manifests of record")
    earlier.check_carried({**now, "manifests_of_record": dict(earlier.MANIFESTS_OF_RECORD)}, recorded)


def reports_row() -> dict[str, Any]:
    """The selection record's row for the new entry."""
    return {
        "path": REPORTS_ARCHIVE,
        "group": REPORTS_GROUP,
        "identity": f"matches its record, {REPORTS_RECORD}",
        "pinned_by": REPORTS_RECORD,
        "scan_note": (
            "The scan read each file in the archive and found nothing. It does not read inside the "
            "compressed streams of the two PDF and the two PNG files."
        ),
        "status": "selected",
        **REPORTS_IDENTITY,
    }


def receipt_row() -> dict[str, Any]:
    """The selection record's row for the receipt whose masked copy is in the archive."""
    return {
        "path": RECEIPT,
        "group": REPORTS_GROUP,
        "held_because": HELD_BECAUSE,
        "identity": "matches the execution account's index",
        "pinned_by": f"preservation_receipt in {ACCOUNT}",
        "scan": dict(ORIGINAL_SCAN),
        "shipped_as": REPORTS_ARCHIVE,
        "status": "held",
        **RECEIPT_IDENTITY,
    }


def select(previous: dict[str, Any], previous_bytes: bytes) -> dict[str, Any]:
    """The new selection record."""
    if previous.get("generator") != PREVIOUS_GENERATOR:
        raise ValueError("expected the 2026-12-23 selection record as input")
    if previous["manifests_of_record"] != PREVIOUS_MANIFESTS_OF_RECORD:
        raise ValueError("the 2026-12-23 selection record names other manifests of record")
    lineage = ("derived_from", "supersedes")
    current = replaced(
        {key: copy.deepcopy(value) for key, value in previous.items() if key not in lineage},
        {PREVIOUS_VIEWS_DIR: (VIEWS_DIR, 1)},
    )
    new = [reports_row(), receipt_row()]
    taken = {row["path"] for row in [*current["files"], *current["derived"]]}
    if clash := sorted(taken & {row["path"] for row in new}):
        raise ValueError(f"the 2026-12-23 selection record already has a row for {clash}")
    current["files"] += new
    every = [*current["files"], *current["derived"]]
    selected = [row for row in every if row["status"] == "selected"]
    current["decisions"]["evaluation reports"] = REPORTS_SELECTION
    current.update(
        generator=GENERATOR,
        recorded=RECORDED,
        manifests_of_record=dict(MANIFESTS_OF_RECORD),
        supersedes=PREVIOUS_ADDITIONS,
        totals={
            "by_status": dict(sorted(Counter(row["status"] for row in every).items())),
            "selected_bytes": sum(row["size_bytes"] for row in selected),
            "selected_with_open_items": sum("open_items" in row for row in selected),
        },
        derived_from={
            "path": PREVIOUS_ADDITIONS,
            "sha256": _sha256(previous_bytes),
            "size_bytes": len(previous_bytes),
            "change": (
                "Two rows are added: the archive of the evaluation reports and receipts of the "
                "Codex units cohort v1.1, which is selected, and the preservation receipt as the "
                "execution account indexes it, which is held. The masked copy of the Det-MD "
                "result file is in this candidate's folder. The other rows were read again on "
                f"{RECORDED} against the new manifests of record: same files, sizes, SHA-256 "
                "values, pins and scan results."
            ),
        },
    )
    return current


def from_views(item: dict[str, Any]) -> bool:
    """Whether the manifest-copy builder makes this entry."""
    path = item["repository_path"]
    return path in (PREVIOUS_VIEWS, VIEWS_RECORD) or path.startswith((PREVIOUS_VIEWS_DIR + "/", VIEWS_DIR + "/"))


def reports_item() -> dict[str, Any]:
    """The new entry."""
    return {
        "acquisition_path": REPORTS_ARCHIVE,
        "deposit_path": f"repository_files/{REPORTS_ARCHIVE}",
        "group": REPORTS_GROUP,
        "identity_scope": "pinned_by_a_tracked_record",
        "payload_verification": "not_performed",
        "preparation_decision": DECIDED_BY,
        "repository_path": REPORTS_ARCHIVE,
        "source_refs": [ADDITIONS, REPORTS_RECORD],
        "terms_profile": REPORTS_GROUP,
        **REPORTS_IDENTITY,
    }


def load_planned_members(repo: Path) -> list[dict[str, Any]]:
    """Every payload entry that the manifest-copy builder does not make."""
    previous = json.loads((repo / PREVIOUS).read_text(encoding="utf-8"))
    kept = [copy.deepcopy(item) for item in previous["payload_items"] if not from_views(item)]
    return [*kept, reports_item()]


def copies(views: dict[str, Any], views_bytes: bytes) -> dict[str, tuple[str, int]]:
    """Path -> (SHA-256, size) of what the manifest-copy builder made."""
    found = {
        f"{VIEWS_DIR}/{name}": (row["file_sha256"], row["size_bytes"])
        for name, row in views["copies"].items()
    }
    for row in views["masked_members"]:
        found[f"{VIEWS_DIR}/{row['copy']}"] = (row["copy_sha256"], row["copy_size_bytes"])
    return {**found, VIEWS_RECORD: (_sha256(views_bytes), len(views_bytes))}


def build(
    previous: dict[str, Any],
    previous_bytes: bytes,
    additions: dict[str, Any],
    views: dict[str, Any],
    views_bytes: bytes,
    source_commit: str,
) -> dict[str, Any]:
    """The new candidate."""
    if previous.get("candidate_id") != PREVIOUS_ID:
        raise ValueError("expected the 2026-12-23 candidate as input")
    if additions.get("generator") != GENERATOR:
        raise ValueError("expected the 2026-12-24 selection record")
    if additions["manifests_of_record"] != {
        name: views["manifests_of_record"][name]["file_sha256"] for name in MANIFESTS_OF_RECORD
    }:
        raise ValueError("the selection record and the views record read different manifests of record")
    if views["decisions"]["#1852"] != VIEW_DECISIONS["#1852"]:
        raise ValueError("the views record does not state the decision of 2026-12-22 on #1852")
    dropped = ("derived_from", "removed_from_previous", "replaced_from_previous")
    current = replaced(
        {key: copy.deepcopy(value) for key, value in previous.items() if key not in dropped},
        REPLACEMENTS,
    )
    made = copies(views, views_bytes)
    remade = [item for item in current["payload_items"] if from_views(item)]
    if {item["repository_path"] for item in remade} != set(made):
        raise ValueError("the copies are not the ones the previous candidate carries")
    for item in remade:
        item["sha256"], item["size_bytes"] = made[item["repository_path"]]
    kept = [item for item in current["payload_items"] if not from_views(item)]
    if any(item["repository_path"] == REPORTS_ARCHIVE for item in kept):
        raise ValueError(f"the previous candidate already carries {REPORTS_ARCHIVE}")
    payload = sorted([*remade, *kept, reports_item()], key=lambda item: item["repository_path"])
    current["excluded_originals"].append(
        {
            "disposition": "withheld",
            "reason": EXCLUDED_REASON,
            "repository_path": RECEIPT,
            "sha256": RECEIPT_IDENTITY["sha256"],
            "source_ref": REPORTS_RECORD,
        }
    )
    current["terms_profiles"][REPORTS_GROUP] = copy.deepcopy(REPORTS_PROFILE)
    current["candidate_extensions"][REPORTS_GROUP] = REPORTS_EXTENSION
    current["release_scope"]["payload_items"] = SCOPE + previous["release_scope"]["payload_items"]
    current.update(
        candidate_id=CANDIDATE_ID,
        supersedes_candidate_id=PREVIOUS_ID,
        source_commit=source_commit,
        generator=GENERATOR,
        payload_items=payload,
        derived_from={
            "candidate_id": PREVIOUS_ID,
            "candidate_source_commit": previous["source_commit"],
            "path": PREVIOUS,
            "sha256": _sha256(previous_bytes),
            "size_bytes": len(previous_bytes),
        },
        removed_from_previous=copy.deepcopy(REMOVED),
        renamed_from_previous=[],
        replaced_from_previous=[],
        member_counts={
            "before": dict(previous["member_counts"]["after"]),
            "after": dict(sorted(Counter(item["group"] for item in payload).items())),
        },
        totals={
            "file_count": len(payload),
            "uncompressed_size_bytes": sum(item["size_bytes"] for item in payload),
        },
    )
    return current


def render(record: dict[str, Any]) -> str:
    """A record as written: sorted keys, two-space indent, a final newline."""
    return json.dumps(record, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Check the carried or the added files, or write one of the two records."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("step", choices=("carried", "added", "selection", "candidate"))
    parser.add_argument("--source-commit")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--rows", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.step == "carried":
        if not args.rows:
            parser.error("this step needs --rows")
        check_carried(
            json.loads(args.rows.read_text(encoding="utf-8")),
            json.loads((REPO / FIRST_SELECTION).read_text(encoding="utf-8")),
        )
        print(json.dumps({"carried files": "as recorded, read against this candidate's manifests of record"}))
        return 0
    if args.step == "added":
        if not args.root or not args.data_root:
            parser.error("this step needs --root and --data-root")
        check_added(args.root, args.data_root)
        print(json.dumps({"added files": "as recorded"}))
        return 0
    output = args.output or REPO / (ADDITIONS if args.step == "selection" else OUTPUT)
    if output.exists() and not args.check:
        raise FileExistsError(f"refusing an existing destination: {output}")
    if args.step == "selection":
        data = (REPO / PREVIOUS_ADDITIONS).read_bytes()
        record = select(json.loads(data), data)
    else:
        if not args.source_commit:
            parser.error("the candidate needs --source-commit")
        data, views = (REPO / PREVIOUS).read_bytes(), (REPO / VIEWS_RECORD).read_bytes()
        additions = json.loads((REPO / ADDITIONS).read_text(encoding="utf-8"))
        record = build(json.loads(data), data, additions, json.loads(views), views, args.source_commit)
    if args.check:
        same = output.read_text(encoding="utf-8") == render(record)
        print(json.dumps({args.step: "identical" if same else "different"}))
        return 0 if same else 1
    with output.open("x", encoding="utf-8") as handle:
        handle.write(render(record))
    print(json.dumps({"written": output.name, "totals": record["totals"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
