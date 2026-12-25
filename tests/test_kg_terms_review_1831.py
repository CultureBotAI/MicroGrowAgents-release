"""#1831, #1845: the terms review of the deposit's KG and embedding members.

The review must account for every source the files draw on, give each a class and, where
the class needs one, a credit. Every quoted statement must carry its page and retrieval date.
Its member identities must be the candidate's, and the owner's six decisions must be recorded.
"""

from __future__ import annotations

import json
from pathlib import Path

from tests.release_tree import unless_shipped

REPO = Path(__file__).resolve().parents[1]
RECORD = REPO / "provenance/deposit/kg_embeddings_terms_review_2026-11-29.json"
#: The candidate the review read (2026-11-26), and the current one the registry names: the
#: review's members must be accounted for in both (#1862, finding 2).
REVIEWED = json.loads(RECORD.read_text(encoding="utf-8"))["candidate"]
REGISTRY = REPO / "provenance/deposit/release_scope_2026-11-16.json"
NEEDS_CREDIT = {
    "attribution",
    "attribution_with_request",
    "permissive_notice",
    "attribution_sharealike",
    "attribution_noncommercial_sharealike",
    "registry_label_only",
}


def _record() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def _candidate_members(candidate: Path) -> dict[str, dict]:
    found: dict[str, dict] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if node.get("terms_profile") == "kg_and_embeddings" and "repository_path" in node:
                found[node["repository_path"]] = node
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(candidate.read_text(encoding="utf-8")))
    return found


def test_every_source_is_classed_and_every_quoted_statement_is_sourced() -> None:
    record = _record()
    for source in record["sources"]:
        assert source["class"] in record["classes"], source["id"]
        assert source["terms"], source["id"]
        if source["class"] == "not_fetched":
            assert not source["statement"] and not source["url"], source["id"]
            continue
        assert source["url"].startswith("https://"), source["id"]
        assert source["retrieved"] == "2026-11-29", source["id"]
        if source["class"] != "no_stated_terms":
            assert source["statement"], source["id"]


def test_every_source_whose_terms_ask_for_credit_has_one() -> None:
    for source in _record()["sources"]:
        if source["class"] in NEEDS_CREDIT:
            assert source["attribution"].strip(), source["id"]


def test_every_edge_source_value_maps_to_a_recorded_source() -> None:
    record = _record()
    ids = {source["id"] for source in record["sources"]}
    mapping = record["knowledge_source_map"]
    for label, edges in record["edges"].items():
        for value in edges["primary_knowledge_source"]:
            assert value in mapping, (label, value)
            target = mapping[value]
            if value == "(empty)":
                continue
            for part in target.split("+"):
                assert part in ids, (label, value, part)
        assert edges["bacdive_record_values"]["rows"] > 0
        assert mapping["bacdive:<record id>"] in ids


def test_the_merged_sources_and_other_inputs_each_have_terms_recorded() -> None:
    record = _record()
    ids = {source["id"] for source in record["sources"]}
    named = {"rhea_mappings": "rhea"}
    for merged in record["graph_sources"]["merged"] + record["graph_sources"]["other_inputs"]:
        assert named.get(merged, merged) in ids, merged


@unless_shipped(REVIEWED)
def test_the_member_identities_are_the_reviewed_candidates() -> None:
    record = _record()
    members = {m["repository_path"]: m for m in record["members"]}
    assert len(members) == 8
    assert all(m["size_bytes"] > 0 and len(m["sha256"]) == 64 for m in members.values())
    recorded = _candidate_members(REPO / REVIEWED)
    assert set(recorded) == set(members)
    for path, member in members.items():
        assert (member["size_bytes"], member["sha256"]) == (
            recorded[path]["size_bytes"],
            recorded[path]["sha256"],
        ), path


def test_every_reviewed_member_is_accounted_for_in_the_current_candidate() -> None:
    """Each reviewed file is a member with its bytes, or an original the candidate records.

    The current candidate drops the v2 embedding (decision 2) and carries the two edge files
    as cleaned copies (#1842); both kinds stay recorded under ``excluded_originals``, and each
    copy names its original's SHA-256. Runs in the public tree, where the current one ships.
    """
    current = json.loads(
        (REPO / json.loads(REGISTRY.read_text(encoding="utf-8"))["deposit_candidate"]["current"])
        .read_text(encoding="utf-8")
    )
    payload = {item["repository_path"]: item for item in current["payload_items"]}
    excluded = {entry["repository_path"]: entry for entry in current["excluded_originals"]}
    copies = {
        item["original_path"]: item for item in current["payload_items"] if "original_path" in item
    }
    dispositions = []
    for member in _record()["members"]:
        path = member["repository_path"]
        if path in payload:
            assert (payload[path]["size_bytes"], payload[path]["sha256"]) == (
                member["size_bytes"],
                member["sha256"],
            ), path
            assert payload[path]["terms_profile"] == "kg_and_embeddings", path
            continue
        assert excluded[path]["sha256"] == member["sha256"], path
        dispositions.append(excluded[path]["disposition"])
        if excluded[path]["disposition"] == "replaced_by_a_cleaned_copy":
            assert copies[path]["original_sha256"] == member["sha256"], path
            assert copies[path]["terms_profile"] == "kg_and_embeddings", path
    assert sorted(dispositions) == ["not_deposited", *["replaced_by_a_cleaned_copy"] * 2]


def test_the_six_owner_decisions_are_recorded() -> None:
    record = _record()
    decisions = record["decisions"]
    assert decisions["date"] == "2026-11-29" and len(decisions["items"]) == 6
    answers = " ".join(item["answer"] for item in decisions["items"])
    assert "CC BY-NC-SA 4.0" in answers and "Leave it out" in answers
    assert "Knowledge-Graph-Hub/kg-microbe#1900" in answers
    classes = {source["id"]: source["class"] for source in record["sources"]}
    assert classes["bactotraits"] == "attribution_noncommercial_sharealike"
    assert classes["gtdb"] == "attribution_sharealike"
    assert classes["micromediaparam"] == "permissive_notice"
