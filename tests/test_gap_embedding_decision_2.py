"""gap:r2_embedding_not_distributable follows the decisions that change the next deposit.

The gap planned to deposit both embeddings and both KG snapshots, to verify them with
`just verify-kg-artifacts`, and to close when every artifact comes from a citable identifier.
Two owner decisions change that deposit. Decision 2 of the KG terms review of 2026-11-29
leaves the v2 embedding out of the next dated candidate, since GTDB's CC BY-SA 4.0 and
BactoTraits's CC BY-NC-SA 4.0 cannot both be met. On 2026-12-01 the owner decided that the
deposit carries cleaned copies of the two edge files (#1842). As the owner chose on 2026-12-01
(#1858), the gap's remediation records both and says what closes the gap before the next
candidate's manifests are frozen. The earlier text stays as history and the gap stays open.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import yaml

from microgrowagents.provenance import builder

REPO = Path(__file__).resolve().parents[1]
GAP = REPO / "provenance/gaps/r2_embedding_not_distributable.yaml"
GAP_ID = "gap:r2_embedding_not_distributable"
REVIEW = "provenance/deposit/kg_embeddings_terms_review_2026-11-29.json"
IDENTITY = "provenance/reproduction/embedding_identity_2026-10-06.json"
MANIFEST = "kg_artifacts_manifest.json"
V2 = "DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz"
#: the five files the amended plan deposits
FIVE = (
    "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz",
    "data/raw/kg_microbe_core/merged-kg_nodes.tsv",
    "data/raw/kg_microbe_core/merged-kg_edges.tsv",
    "data/raw/kg_microbe_core/historical/merged-kg_nodes.tsv",
    "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv",
)


def _remediation() -> str:
    return " ".join(yaml.safe_load(GAP.read_text(encoding="utf-8"))["remediation"].split())


def _records(value: Any) -> Iterator[dict]:
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _records(item)
    elif isinstance(value, list):
        for item in value:
            yield from _records(item)


def test_the_gap_records_both_decisions_and_cites_their_records() -> None:
    text = _remediation()
    assert "decision 2" in text and REVIEW in text and IDENTITY in text
    assert "no single licence meets both share-alike terms" in text
    assert "cleaned copies of the two edge files" in text and "#1842" in text
    assert "as the owner chose that day (#1858)" in text
    # what the sources support, and no more (review of #1858)
    assert "out of the next dated candidate" in text
    assert "is not deposited" in text and "not distributed" not in text
    assert "no released result uses it" not in text


def test_the_licences_and_the_identity_it_names_match_their_records() -> None:
    text = _remediation()
    review = json.loads((REPO / REVIEW).read_text(encoding="utf-8"))
    terms = {source["id"]: source["terms"] for source in review["sources"]}
    assert terms["gtdb"] == "CC BY-SA 4.0" and "GTDB (CC BY-SA 4.0)" in text
    assert terms["bactotraits"].startswith("CC BY-NC-SA 4.0")
    assert "BactoTraits (CC BY-NC-SA 4.0)" in text
    (decision,) = [item for item in review["decisions"]["items"] if item["id"] == 2]
    assert decision["answer"].startswith("Leave it out of the next dated candidate")
    (member,) = [m for m in review["members"] if m["repository_path"].endswith(V2)]
    identity = json.loads((REPO / IDENTITY).read_text(encoding="utf-8"))
    observed = [
        r
        for r in _records(identity)
        if str(r.get("path", "")).endswith(V2) and "observed_sha256" in r
    ]
    assert observed, "the identity record observes the v2 embedding"
    for record in observed:
        assert record["observed_sha256"] == member["sha256"]
        assert record["bytes_read"] == member["size_bytes"]


def test_the_steps_name_checks_that_exist() -> None:
    text = _remediation()
    assert "python scripts/hash_kg_artifacts.py verify --paths" in text
    assert '"--paths"' in (REPO / "scripts/hash_kg_artifacts.py").read_text(encoding="utf-8")
    pinned = json.loads((REPO / MANIFEST).read_text(encoding="utf-8"))["checksums"]
    # the scoped check can name each of the five, and the v2 embedding stays pinned there
    assert set(FIVE) <= set(pinned)
    assert any(path.endswith(V2) for path in pinned)


def test_the_gap_says_what_closes_it_now() -> None:
    text = _remediation()
    # the original closing condition stays as history; the amendment says what replaces it
    assert "DONE WHEN: a fresh clone obtains every artifact from a citable identifier" in text
    assert (
        "a fresh clone obtains those five files from a citable identifier and each matches its "
        "recorded identity"
    ) in text
    assert yaml.safe_load(GAP.read_text(encoding="utf-8"))["status"] == "OPEN"


def test_the_built_round2_manifest_carries_the_amendment() -> None:
    round2 = dict(builder.build_all())["round2_manifest.yaml"]
    (gap,) = [g for g in round2["gaps"] if g["gap_id"] == GAP_ID]
    assert "decision 2" in gap["remediation"] and "#1842" in gap["remediation"]
    assert gap["status"] == "OPEN"
