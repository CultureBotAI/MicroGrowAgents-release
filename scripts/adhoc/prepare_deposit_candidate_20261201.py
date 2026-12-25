#!/usr/bin/env python3
"""Derive the 2026-12-01 deposit candidate from the 2026-11-26 candidate.

Purpose: owner decisions of 2026-11-29 to 2026-12-01 (#1779, #1787, #1831, #1835, #1842,
#1843, #1846, #1847, #1852, #1858, #1859).
- Terms: the person who ran the experiments and ART's 590 nm run stated CC BY 4.0 on
  2026-11-30 (provenance/deposit/operator_terms_2026-11-30.json) for the delivered Round-2
  collection, the Round-1 results, the two 590 nm tables, the run's five files and the two
  Round-1 workbooks; two groups inherit those terms by inference (the cited result files from
  the Round-2 collection, the six plate tables from the workbooks). The attribution text is
  still open (#1411). The data record lists every licence that applies (#1779, owner decision
  of 2026-11-29); #1835: that item cites #1779, not #1782.
- KG members (#1831): CC BY-NC-SA 4.0 with the credit of every source the KG review lists,
  CAS's policy named (decisions 1 and 3); the v2 embedding leaves (decision 2); the two edge
  files ship as cleaned copies, recording both identities (#1842); the cache's metadata.json
  is kept and said to describe a later build (#1843). The embedding gap's coverage follows
  its amendment (#1858, #1859).
- Additions: the Round-1 data (#1846; the two workbooks as copies without a person's name),
  the 590 nm run's five tracked files (#1847), its three saved model objects (#1852, the
  owner's sign-off, an open item), and the derivation records of the copies.
- The deposit copies of the provenance manifests are the ones built for this candidate by
  ``build_deposit_manifest_views_20261201.py``.
Every other entry, byte, hash, size and profile is the 2026-11-26 candidate's. As for every
member, the deposit path is ``repository_files/`` plus the repository path.

Inputs (read only): provenance/deposit/candidate_2026-11-26.json, the selection record
        provenance/deposit/successor_additions_2026-12-01.json, the views record
        provenance/deposit/manifest_views_2026-12-01.json, the two tracked 590 nm tables;
        --source-commit, a commit that holds the input candidate.
Output: provenance/deposit/candidate_2026-12-01.json, or --output; written only to an absent path.
Serves: #1755 (deposit #1411; and the issues above). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

PREVIOUS = "provenance/deposit/candidate_2026-11-26.json"
OUTPUT = "provenance/deposit/candidate_2026-12-01.json"
GENERATOR = "scripts/adhoc/prepare_deposit_candidate_20261201.py"
ADDITIONS = "provenance/deposit/successor_additions_2026-12-01.json"
VIEWS_RECORD = "provenance/deposit/manifest_views_2026-12-01.json"
VIEWS_DIR = "data/provenance/deposit_views/2026-12-01"
TERMS = "provenance/deposit/operator_terms_2026-11-30.json"
KG_REVIEW = "provenance/deposit/kg_embeddings_terms_review_2026-11-29.json"
CANDIDATE_ID = "mga-deposit-2026-12-01"
MANIFEST_NAMES = (
    "campaign_index.yaml",
    "round0_manifest.yaml",
    "round1_manifest.yaml",
    "round2_manifest.yaml",
)
MANIFEST_GROUP = "provenance_manifests"
ART_GROUP = "art_artifacts"
#: The two tables ART's 590 nm run delivered; both are tracked files of this repository.
ART_590 = (
    "provenance/art_590_prediction_errors/inputs/art_cv_590.csv",
    "provenance/art_590_prediction_errors/inputs/art_training_590.csv",
)
#: Groups whose entries come from the selection record's rows, and the profile each gets.
SELECTED_GROUPS = {
    "cited_results": "cited_results",
    "round1_results": "round1_results",
    "curated_inputs": "curated_inputs",
    "round1_data": "round1_data",
    "art_590_run": "art_590_run",
    "derivation_records": "derivation_records",
}
#: Groups of the selection record's derived members, and the profile each gets.
DERIVED_GROUPS = {
    "round1_data": "round1_data",
    "kg_sources": "kg_and_embeddings",
    "art_590_models": "art_590_models",
}
V2 = "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz"
EDGES = (
    "data/raw/kg_microbe_core/merged-kg_edges.tsv",
    "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv",
)
CACHE_RECORD = "data/cache/embeddings/metadata.json"
CACHE_NOTE = (
    "describes the 2026-04-25 v2 embedding's cache build (its source_file and its node counts), "
    "not the 2026-02-01 build that the deposited combined_ingredients.npz was made from; it is "
    "kept as recorded (owner decision of 2026-12-01, #1843)"
)
OPERATOR = (
    "CC BY 4.0, stated by the person who ran the experiments and ART's 590 nm run "
    f"(agent:expert_naseem) on 2026-11-30; {TERMS}"
)
TERMS_PROFILES: dict[str, dict[str, Any]] = {
    ART_GROUP: {
        "attribution": "ART and the 590 nm run, by the person who ran it; the wording is open (#1411).",
        "notice_sources": [
            "provenance/art_590_prediction_errors/README.md",
            "provenance/art_590_prediction_errors/sources.json",
            TERMS,
        ],
        "recorded_terms": (
            f"{OPERATOR} (group art_590_tables). The two tables are ART's 590 nm run's training "
            "table and cross-validated metrics, carried as ART's reported result; nothing here "
            "claims that one model is better than another. ART's earlier run, its "
            "recommendations and index are not part of this release (#1670, #1805)."
        ),
        "required_action": "Keep the attribution; settle its wording (#1411).",
    },
    "round2_delivered_collection": {
        "attribution": "Delivered experimental data, by the person who delivered it; the wording is open (#1411).",
        "notice_sources": ["round2_primary_data_manifest.json#recovery", TERMS],
        "recorded_terms": f"{OPERATOR} (group round2_delivered_collection).",
        "required_action": "Settle the attribution's wording (#1411).",
    },
    "cited_results": {
        "attribution": "MicroGrowAgents analysis outputs; cite the project as in CITATION.cff.",
        "notice_sources": [ADDITIONS, VIEWS_RECORD, TERMS],
        "recorded_terms": (
            "Project-authored result files (#1778). Those that derive from the delivered Round-2 "
            "collection carry its CC BY 4.0, by inference: the person who stated the collection's "
            f"terms did not state them for these files ({TERMS}, inherited group cited_results). "
            "One file ships as a masked copy; the views record maps it to its original."
        ),
        "required_action": "None beyond the Round-2 collection's attribution (#1411).",
    },
    "round1_results": {
        "attribution": "MicroGrowAgents analysis outputs; cite the project as in CITATION.cff.",
        "notice_sources": [ADDITIONS, TERMS],
        "recorded_terms": f"Project-authored result files computed from the Round-1 data. {OPERATOR} (group round1_results).",
        "required_action": "Settle the attribution's wording (#1411).",
    },
    "round1_data": {
        "attribution": "Round-1 (DBTL0) data, by the person who delivered it; the wording is open (#1411).",
        "notice_sources": [ADDITIONS, TERMS, "provenance/deposit/workbooks_redacted_2026-12-01/"],
        "recorded_terms": (
            f"The two workbooks: {OPERATOR} (group round1_data). They ship as copies without a "
            "person's name: the arsenazo workbook's last editor is emptied and both workbooks' "
            "saved-folder user name is masked as <user> (owner decisions of 2026-12-01); the "
            "derivation records give the identity of each original and each copy. The six plate "
            "tables, which this project extracted from the workbooks, carry CC BY 4.0 by inference "
            "(inherited group round1_plate_tables). The marker file tells the Nd tables' reader "
            "what they measure; the five Round-1 results regenerate only with it (#1846)."
        ),
        "required_action": "Settle the attribution's wording (#1411).",
    },
    "art_590_run": {
        "attribution": "ART's 590 nm run, by the person who ran it; the wording is open (#1411).",
        "notice_sources": [
            "provenance/art_590_run/README.md",
            "provenance/art_590_run/sources.json",
            TERMS,
        ],
        "recorded_terms": (
            f"{OPERATOR} (group art_590_run): the run's configuration, state record, excluded "
            "wells, decision record and a package list written after the run. The local change "
            "to ART and the run's archive as it is are left out at the request of the person who "
            "ran it (gap:r2_art_590_run_not_held)."
        ),
        "required_action": "Settle the attribution's wording (#1411).",
    },
    "art_590_models": {
        "attribution": "ART and the 590 nm run, by the person who ran it.",
        "notice_sources": ["provenance/deposit/art_590_model_objects_2026-12-01.json", TERMS],
        "recorded_terms": (
            "CC BY 4.0 by the owner's decision of 2026-11-30 (#1852), carried in this candidate "
            "by the owner's decision of 2026-12-01; an open item: the person who "
            "ran ART gave no terms for these files and said they may be left out, and ART's "
            "academic licence does not mention trained models (#1439). They are pickles: loading "
            "one runs code and needs ART; this repository never loads them and carries them by "
            "SHA-256 and size. The run's checkpoints folder is left out."
        ),
        "required_action": "Ask the person who ran ART for terms, and settle #1439.",
    },
    "derivation_records": {
        "attribution": "MicroGrowAgents provenance records; cite the project as in CITATION.cff.",
        "notice_sources": [ADDITIONS],
        "recorded_terms": (
            "Project-authored records of how each copy was made from its original, with the "
            "identity of both; they hold no name and no identity of the run's archive (#1677)."
        ),
        "required_action": "None.",
    },
    "kg_and_embeddings": {
        "attribution": (
            "KG-Microbe and every upstream source of the graphs and of the 2026-02-01 embedding, "
            f"credited as the attribution of each entry of sources in {KG_REVIEW} gives it."
        ),
        "notice_sources": [
            KG_REVIEW,
            "docs/KG_EMBEDDINGS_TERMS_REVIEW.md",
            "kg_artifacts_manifest.json",
        ],
        "recorded_terms": (
            "CC BY-NC-SA 4.0, with every source's credit (owner decision 1 of 2026-11-29): "
            "BactoTraits is merged into both graph snapshots. CAS, KEGG and Reaxys-family "
            "identifiers appear as cross-references; they are kept, relying on the CC BY 4.0 data "
            "they come through, and CAS's policy is named in the review (decision 3). KG-Microbe "
            "states no data licence for its graph files (decision 4). The two edge files ship as "
            "copies without their stray carriage returns (#1842); "
            "provenance/deposit/kg_edges_cleaned_2026-12-01/ gives the identity of each original, "
            "which kg_artifacts_manifest.json pins, and of each copy. The v2 embedding is not "
            "deposited (decision 2); its identity stays recorded."
        ),
        "required_action": (
            "Await a data licence from KG-Microbe (Knowledge-Graph-Hub/kg-microbe#1900) and the "
            "licences of two upstream repositories (decision 5)."
        ),
    },
}
CURATED_BEFORE = "The licence of the data record is not settled (#1779, #1782)."
CURATED_AFTER = (
    "The data record lists every licence that applies, not one licence for the whole "
    "(owner decision of 2026-11-29, #1779)."
)
EXTENSIONS = {
    ART_GROUP: (
        "ART's 590 nm run is ART's reported result in this release (#1787, #1805): the two "
        "tables it delivered are payload, under the terms the person who ran it stated."
    ),
    "round1_data": (
        "The Round-1 data (#1846): the two workbooks as copies without a person's name, the six "
        "plate tables and the Nd tables' marker file, which the five Round-1 results need."
    ),
    "art_590_run": "The five tracked files of ART's 590 nm run (#1787, #1847).",
    "art_590_models": (
        "The 590 nm run's three saved ART model objects (#1852): the owner's signed-off "
        "exception to keeping ART's files out of the release (#1670), with an open terms item."
    ),
    "derivation_records": "How each copy in this candidate was made, with both identities.",
    "kg_sources": (
        "The 2026-02-01 embedding and the node and edge files of both KG snapshots, the edge "
        "files as cleaned copies (#1842); the v2 embedding is identified, not deposited."
    ),
}
SCOPE_ADDED = [
    "The 2026-04-25 v2 embedding is not deposited (KG review decision 2, 2026-11-29); its size "
    "and SHA-256 stay recorded in provenance/reproduction/embedding_identity_2026-10-06.json.",
    "Of ART's 590 nm run, the local change to ART, the run's archive as it is and its "
    "checkpoints folder are left out (operator, 2026-11-30; owner, 2026-12-01).",
]
UNRESOLVED_ADDED = [
    {
        "decision": "Owner decisions of 2026-11-30 and 2026-12-01 (#1852): the three model objects ship.",
        "missing": [
            "terms from the person who ran ART for its saved model objects",
            "whether ART's licence allows sharing trained models (#1439)",
        ],
        "repository_path": "data/art_590_run/art_output/",
    },
    {
        "decision": "Owner decision of 2026-11-30 (#1846): the Round-1 data ships under the terms the person who delivered it stated.",
        "missing": ["the attribution's wording (#1411)"],
        "repository_path": "data/experimental/plate_designs_v10_maxprooptblock_long__results/",
    },
    {
        "decision": "Owner decisions of 2026-11-29 (#1831): the KG members ship under CC BY-NC-SA 4.0.",
        "missing": [
            "a data licence from KG-Microbe (Knowledge-Graph-Hub/kg-microbe#1900)",
            "the licences of two upstream repositories (KG review decision 5)",
        ],
        "repository_path": "data/raw/kg_microbe_core/",
    },
]
DISPOSITION = {
    "payload_bytes": "not_read_or_copied_by_this_specification",
    "staging_and_archives": "not_created_by_this_specification",
    "scope_of_this_field": (
        "This field describes the specification. A local stage made from it, and the checks run "
        "on that stage, are recorded on the candidate's page (docs/DEPOSIT_CANDIDATE_20261201.md)."
    ),
    "terms_and_content_review": (
        "applied_decisions_through_2026_12_01_operator_terms_of_2026_11_30_kg_review_of_2026_11_29_"
        "pending_attribution_wording_and_model_object_terms"
    ),
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _item(
    repository_path: str,
    sha256: str,
    size: int,
    *,
    group: str,
    profile: str,
    scope: str,
    decision: str,
    refs: list[str],
    acquisition_path: str | None = None,
    open_items: list[str] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "acquisition_path": acquisition_path or repository_path,
        "deposit_path": f"repository_files/{repository_path}",
        "group": group,
        "identity_scope": scope,
        "payload_verification": "not_performed",
        "preparation_decision": decision,
        "repository_path": repository_path,
        "sha256": sha256,
        "size_bytes": size,
        "source_refs": refs,
        "terms_profile": profile,
    }
    if open_items:
        item["open_items"] = list(open_items)
    return item


def _scope(pinned_by: str | None) -> str:
    """What a selected file's recorded identity rests on."""
    if pinned_by is None:
        return "fingerprint_recorded_on_selection"
    if "manifest of record" in pinned_by:
        return "pinned_by_a_manifest_of_record"
    if "fingerprint" in pinned_by:
        return "fingerprint_of_an_earlier_selection_unchanged"
    return "pinned_by_a_tracked_record"


def carried_items(previous: dict[str, Any]) -> list[dict[str, Any]]:
    """The 2026-11-26 entries that stay as they are."""
    remade = {MANIFEST_GROUP, ART_GROUP, *SELECTED_GROUPS}
    return [
        item
        for item in previous["payload_items"]
        if item["group"] not in remade and item["repository_path"] not in (V2, *EDGES)
    ]


def art_590_items(repo: Path) -> list[dict[str, Any]]:
    """The two tracked 590 nm tables, hashed as they are on disk; their terms are stated."""
    items = []
    for path in ART_590:
        data = (repo / path).read_bytes()
        items.append(
            _item(
                path,
                _sha256(data),
                len(data),
                group=ART_GROUP,
                profile=ART_GROUP,
                scope="delivered_table_tracked_in_this_repository",
                decision="retain_delivered_bytes_owner_decision_1787",
                refs=["provenance/art_590_prediction_errors/sources.json", TERMS],
            )
        )
    return items


def addition_items(additions: dict[str, Any]) -> list[dict[str, Any]]:
    """Entries for every row the selection record marks ``selected``."""
    items = []
    for row in additions["files"]:
        if row["status"] != "selected":
            continue
        if row["group"] not in SELECTED_GROUPS:
            raise ValueError(f"{row['path']}: unknown group {row['group']}")
        items.append(
            _item(
                row["path"],
                row["sha256"],
                row["size_bytes"],
                group=row["group"],
                profile=SELECTED_GROUPS[row["group"]],
                scope=_scope(row.get("pinned_by")),
                decision="selected_by_select_successor_additions_20261201",
                refs=[ADDITIONS],
                acquisition_path=row.get("source_path"),
                open_items=row.get("open_items"),
            )
        )
    return items


def derived_items(additions: dict[str, Any]) -> list[dict[str, Any]]:
    """Entries for the selection record's derived members, with both identities."""
    items = []
    for row in additions["derived"]:
        if row["status"] != "selected" or row["group"] not in DERIVED_GROUPS:
            raise ValueError(f"{row['path']}: not a selected derived member")
        item = _item(
            row["path"],
            row["sha256"],
            row["size_bytes"],
            group=row["group"],
            profile=DERIVED_GROUPS[row["group"]],
            scope=(
                "bytes_copied_from_the_runs_archive"
                if row["group"] == "art_590_models"
                else "derived_copy_with_a_derivation_record"
            ),
            decision="selected_by_select_successor_additions_20261201",
            refs=[ADDITIONS, row["derivation_record"]],
            open_items=row.get("open_items"),
        )
        item["derivation_record"] = row["derivation_record"]
        if "path" in row["original"]:
            item["original_path"] = row["original"]["path"]
            item["original_sha256"] = row["original"]["sha256"]
        items.append(item)
    return items


def planned_members(
    previous: dict[str, Any], additions: dict[str, Any], repo: Path
) -> list[dict[str, Any]]:
    """Every payload entry that does not come from the views script (it needs this list)."""
    carried = copy.deepcopy(carried_items(previous))
    for item in carried:
        if item["repository_path"] == CACHE_RECORD:
            item["open_items"] = [*item.get("open_items", []), CACHE_NOTE]
    return [*carried, *art_590_items(repo), *addition_items(additions), *derived_items(additions)]


def load_planned_members(repo: Path) -> list[dict[str, Any]]:
    """``planned_members`` from the tracked records of ``repo``."""
    previous = json.loads((repo / PREVIOUS).read_text(encoding="utf-8"))
    additions = json.loads((repo / ADDITIONS).read_text(encoding="utf-8"))
    return planned_members(previous, additions, repo)


def view_items(views: dict[str, Any], views_bytes: bytes) -> list[dict[str, Any]]:
    """Entries for what the views script made: four copies, its record, the masked copy."""
    decision = "deposit_copy_built_by_build_deposit_manifest_views_20261201"
    items = [
        _item(
            f"{VIEWS_DIR}/{name}",
            views["copies"][name]["file_sha256"],
            views["copies"][name]["size_bytes"],
            group=MANIFEST_GROUP,
            profile=MANIFEST_GROUP,
            scope="deposit_copy_of_manifest_of_record",
            decision=decision,
            refs=[VIEWS_RECORD],
        )
        for name in MANIFEST_NAMES
    ]
    items.append(
        _item(
            VIEWS_RECORD,
            _sha256(views_bytes),
            len(views_bytes),
            group=MANIFEST_GROUP,
            profile=MANIFEST_GROUP,
            scope="views_record",
            decision=decision,
            refs=[VIEWS_RECORD],
        )
    )
    for masked in views["masked_members"]:
        items.append(
            _item(
                f"{VIEWS_DIR}/{masked['copy']}",
                masked["copy_sha256"],
                masked["copy_size_bytes"],
                group="cited_results",
                profile="cited_results",
                scope="masked_deposit_copy_of_a_result_file",
                decision=decision,
                refs=[VIEWS_RECORD, ADDITIONS],
            )
        )
    return items


def reconcile(previous: dict[str, Any], current: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Counts by group, before and after; raise if they do not follow from the stated changes."""

    def by_group(items: list[dict[str, Any]]) -> dict[str, int]:
        found: dict[str, int] = {}
        for item in items:
            found[item["group"]] = found.get(item["group"], 0) + 1
        return found

    before, after = by_group(previous["payload_items"]), by_group(current)
    expected = dict(before)
    expected["kg_sources"] = before["kg_sources"] - 3 + 2  # v2 and two edges out; two copies in
    for group, added in (
        ("round1_data", 9),
        ("art_590_run", 5),
        ("derivation_records", 5),
        ("art_590_models", 3),
    ):
        expected[group] = expected.get(group, 0) + added
    if after != expected:
        raise ValueError(f"member counts do not follow the stated changes: {after} != {expected}")
    return {"before": before, "after": after}


#: Why each group loses entries of the 2026-11-26 candidate, and how many it loses.
REMOVALS = {
    "kg_sources": (
        "KG review decision 2 (2026-11-29): the v2 embedding leaves; #1842 (owner, 2026-12-01): "
        "the two edge files are replaced by cleaned copies",
        3,
    ),
    MANIFEST_GROUP: (
        "the deposit copies of the 2026-11-26 candidate and their record are replaced by the "
        "copies built for this candidate",
        5,
    ),
    "cited_results": (
        "the masked copy of the 2026-11-26 views folder is replaced by the one built for this "
        "candidate (#1778)",
        1,
    ),
}


def removed_from_previous(
    previous: dict[str, Any], payload: list[dict[str, Any]]
) -> dict[str, Any]:
    """The entries of the 2026-11-26 candidate that are not entries here, by group and decision."""
    kept = {item["repository_path"] for item in payload}
    found: dict[str, int] = {}
    for item in previous["payload_items"]:
        if item["repository_path"] not in kept:
            found[item["group"]] = found.get(item["group"], 0) + 1
    expected = {group: count for group, (_, count) in REMOVALS.items()}
    if found != expected:
        raise ValueError(f"removed entries {found} are not the recorded removals {expected}")
    return {
        group: {"decision": REMOVALS[group][0], "payload_items": count}
        for group, count in sorted(found.items())
    }


def build(
    previous: dict[str, Any],
    previous_bytes: bytes,
    additions: dict[str, Any],
    views: dict[str, Any],
    views_bytes: bytes,
    repo: Path,
    source_commit: str,
) -> dict[str, Any]:
    """The new candidate."""
    if previous.get("candidate_id") != "mga-deposit-2026-11-26":
        raise ValueError("expected the 2026-11-26 candidate as input")
    if additions.get("manifests_of_record") != {
        name: views["manifests_of_record"][name]["file_sha256"]
        for name in MANIFEST_NAMES
        if name != "campaign_index.yaml"
    }:
        raise ValueError(
            "the selection record and the views record read different manifests of record"
        )
    current = copy.deepcopy(previous)
    payload = sorted(
        [*planned_members(previous, additions, repo), *view_items(views, views_bytes)],
        key=lambda item: item["repository_path"],
    )
    paths = [item["repository_path"] for item in payload]
    if len(set(paths)) != len(paths):
        raise ValueError("two payload entries share a repository path")
    counts = reconcile(previous, payload)
    current["payload_items"] = payload

    unresolved = []
    for entry in previous["unresolved_items"]:
        path = entry["repository_path"]
        if path in (
            "provenance/art_590_prediction_errors/inputs/",
            "outputs/round1_nd_surrogate_refit/",
        ):
            continue  # terms stated by the operator on 2026-11-30
        entry = copy.deepcopy(entry)
        if path.startswith(
            "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results"
        ):
            entry["missing"] = ["the attribution's wording (#1411)"]
        if path == "data/references/":
            entry["missing"] = [m for m in entry["missing"] if "#1782" not in m]
        unresolved.append(entry)
    current["unresolved_items"] = unresolved + copy.deepcopy(UNRESOLVED_ADDED)

    removed_v2 = [i for i in previous["payload_items"] if i["repository_path"] == V2]
    removed_edges = [i for i in previous["payload_items"] if i["repository_path"] in EDGES]
    if len(removed_v2) != 1 or len(removed_edges) != 2:
        raise ValueError(
            "expected the v2 embedding and the two edge files in the 2026-11-26 candidate"
        )
    current["excluded_originals"] = [
        *previous["excluded_originals"],
        *(
            {
                "disposition": "replaced_by_a_cleaned_copy",
                "repository_path": item["repository_path"],
                "sha256": item["sha256"],
                "source_ref": "provenance/deposit/kg_edges_cleaned_2026-12-01/",
                "reason": "KG-Microbe's bytes carry stray carriage returns (#1842); a copy without them "
                "ships, and kg_artifacts_manifest.json keeps pinning this original.",
            }
            for item in removed_edges
        ),
        *(
            {
                "disposition": "withheld",
                "repository_path": row["original"]["path"],
                "sha256": row["original"]["sha256"],
                "source_ref": row["derivation_record"],
                "reason": "Holds a person's name; a copy without it ships (owner decisions of 2026-12-01).",
            }
            for row in additions["derived"]
            if row["group"] == "round1_data"
        ),
        {
            "disposition": "not_deposited",
            "repository_path": V2,
            "sha256": removed_v2[0]["sha256"],
            "source_ref": KG_REVIEW,
            "reason": "No single licence meets GTDB's and BactoTraits's share-alike terms (KG review "
            "decision 2); its identity stays recorded in provenance/reproduction/embedding_identity_2026-10-06.json.",
        },
    ]

    profiles = current["terms_profiles"]
    for name, profile in TERMS_PROFILES.items():
        profiles[name] = copy.deepcopy(profile)
    profiles[MANIFEST_GROUP] = {
        **copy.deepcopy(profiles[MANIFEST_GROUP]),
        "notice_sources": [VIEWS_RECORD, "docs/PROVENANCE_MANIFEST.md"],
    }
    curated = profiles["curated_inputs"]
    if CURATED_BEFORE not in curated["recorded_terms"]:
        raise ValueError("curated_inputs: the sentence to correct (#1835) is not there")
    curated["recorded_terms"] = curated["recorded_terms"].replace(CURATED_BEFORE, CURATED_AFTER)
    curated["required_action"] = "Confirm the assessment of six IUBMB entries."

    current["doi_gap_coverage"]["gap:r2_embedding_not_distributable"] = {
        "cache_scope": "Retained caches are separate candidate supplements, not required by this gap's five-file source scope.",
        "proposed_groups": ["kg_sources"],
        "scope": (
            "the 2026-02-01 embedding and the node and edge files of both KG snapshots, the "
            "edge files as cleaned copies (#1842); the v2 embedding is identified, not "
            "deposited (gap amended by #1858)"
        ),
        "remaining": [
            "approved DOI deposit",
            "DOI-backed fresh acquisition, each file checked against its recorded identity",
        ],
        # #1859: how each of the five files is checked against its recorded identity.
        "identity_check": (
            "The 2026-02-01 embedding and the two node files are deposited unchanged: "
            "`uv run python scripts/hash_kg_artifacts.py verify --paths <their three paths>` "
            "checks them against kg_artifacts_manifest.json. The two edge files are cleaned "
            "copies: each is checked against the size and SHA-256 that this candidate and its "
            "derivation record under provenance/deposit/kg_edges_cleaned_2026-12-01/ give. "
            "kg_artifacts_manifest.json pins the originals and the v2 embedding, which are not "
            "deposited, so its full verify does not pass on a deposit installation."
        ),
        "status": "not_satisfied",
    }
    current["outside_candidate_scope"] = [*previous["outside_candidate_scope"], *SCOPE_ADDED]
    current["validation_disposition"] = {**previous["validation_disposition"], **DISPOSITION}
    current["candidate_extensions"] = {**previous["candidate_extensions"], **EXTENSIONS}
    current["art_files_shipped_by_decision"] = {
        "decision": (
            "#1852: owner, 2026-11-30 (ship them under CC BY 4.0, without the checkpoints "
            "folder) and 2026-12-01 (in this candidate); a signed-off "
            "exception to keeping ART's files out of the release (#1670). The "
            "exploitation and exploration objects belong to the run's recommendation "
            "stages; the recommendations themselves stay out."
        ),
        "repository_paths": sorted(
            i["repository_path"] for i in payload if i["group"] == "art_590_models"
        ),
    }
    # the stage helper requires exactly these two keys; counts by group are in member_counts
    current["totals"] = {
        "file_count": len(payload),
        "uncompressed_size_bytes": sum(i["size_bytes"] for i in payload),
    }
    current.update(
        candidate_id=CANDIDATE_ID,
        supersedes_candidate_id=previous["candidate_id"],
        source_commit=source_commit,
        generator=GENERATOR,
        derived_from={
            "candidate_id": previous["candidate_id"],
            "candidate_source_commit": previous["source_commit"],
            "path": PREVIOUS,
            "sha256": _sha256(previous_bytes),
            "size_bytes": len(previous_bytes),
        },
        removed_from_previous=removed_from_previous(previous, payload),
        member_counts=counts,
    )
    return current


def main(argv: list[str] | None = None) -> int:
    """Write the candidate."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, default=REPO / OUTPUT)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise FileExistsError(f"refusing an existing destination: {args.output}")
    previous_bytes = (REPO / PREVIOUS).read_bytes()
    views_bytes = (REPO / VIEWS_RECORD).read_bytes()
    candidate = build(
        json.loads(previous_bytes),
        previous_bytes,
        json.loads((REPO / ADDITIONS).read_text(encoding="utf-8")),
        json.loads(views_bytes),
        views_bytes,
        REPO,
        args.source_commit,
    )
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(candidate, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"candidate_id": CANDIDATE_ID, **candidate["totals"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
