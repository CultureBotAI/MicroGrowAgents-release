"""#1832: the bench operator is a named agent in every round (owner's sign-off of 2026-11-29).

`gap:missing_operator_attribution` asked for author sign-off before the role placeholder
`agent:wet_lab_operator` could be merged into the named agent `agent:expert_naseem`. The owner
gave it on 2026-11-29 for Rounds 1 and 2, and the same day for Round 3. No agent or activity
cites the placeholder any more; the closed gap keeps the original finding in its text. The
named agent is in the manifests whose activities cite it, and nowhere else.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import yaml

from microgrowagents.provenance import builder

REPO_ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER = "agent:wet_lab_operator"
OPERATOR = "agent:expert_naseem"
GAP = "gap:missing_operator_attribution"
# The public clean tree leaves builder/round3.py out (#1670). Look for the file rather than
# catching an error, so that a real failure inside the Round-3 builder still fails here.
HAS_ROUND3 = importlib.util.find_spec("microgrowagents.provenance.builder.round3") is not None
# The activities that cited the placeholder on 2026-11-29, before the change, by manifest.
FORMERLY_PLACEHOLDER = {
    "round1_manifest.yaml": ["act:r1_wet_lab", "act:r1_measurement"],
    "round2_manifest.yaml": [
        "act:r2_wet_lab",
        "act:r2_measurement_growth",
        "act:r2_measurement_nd",
        "act:r2_validation_48well_measurement",
        "act:r2_art_590_run",
    ],
    "round3_manifest.yaml": [
        "act:r3_well_assignment",
        "act:r3_bench_build_plating",
        "act:r3_odin_kinetics_measurement",
        "act:r3_deepwell_growth_measurement",
        "act:r3_arsenazo_measurement",
        "act:r3_operator_deepwell_processing",
    ],
}


@pytest.fixture(scope="module")
def built() -> dict[str, dict]:
    manifests = dict(builder.build_all())
    if HAS_ROUND3:
        manifests["round3_manifest.yaml"] = builder.build_round3(manifests["round2_manifest.yaml"])
    return manifests


def _citation_orcid(family: str) -> str:
    citation = yaml.safe_load((REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    (author,) = [a for a in citation["authors"] if a.get("family-names") == family]
    return author["orcid"]


def test_no_agent_or_activity_cites_the_placeholder(built: dict[str, dict]) -> None:
    for name, manifest in built.items():
        assert PLACEHOLDER not in json.dumps(manifest.get("agents", [])), name
        assert PLACEHOLDER not in json.dumps(manifest.get("activities", [])), name


@pytest.mark.parametrize(
    "name",
    ["round1_manifest.yaml", "round2_manifest.yaml", "round3_manifest.yaml"],
)
def test_the_operator_is_one_named_agent_with_the_citation_orcid(
    built: dict[str, dict], name: str
) -> None:
    if name not in built:
        assert not HAS_ROUND3, name
        pytest.skip("the Round-3 builder is left out of the public clean tree (#1670)")
    found = [a for a in built[name]["agents"] if a["agent_id"] == OPERATOR]
    assert len(found) == 1, (name, len(found))
    (agent,) = found
    assert agent["agent_type"] == "PERSON" and agent["name"] == "Saad Naseem"
    assert agent["orcid"] == _citation_orcid("Naseem")
    assert "#1832" in agent["description"]


def test_every_activity_that_cited_the_placeholder_now_cites_the_operator(
    built: dict[str, dict],
) -> None:
    for name, activity_ids in FORMERLY_PLACEHOLDER.items():
        if name not in built:
            continue
        activities = {a["activity_id"]: a for a in built[name]["activities"]}
        for activity_id in activity_ids:
            assert OPERATOR in activities[activity_id]["was_associated_with"], activity_id


def test_the_gap_is_closed_with_the_sign_off(built: dict[str, dict]) -> None:
    for name in ("round1_manifest.yaml", "round2_manifest.yaml"):
        (gap,) = [g for g in built[name]["gaps"] if g["gap_id"] == GAP]
        assert gap["status"] == "CLOSED", name
        assert gap["description"].startswith("RESOLVED 2026-11-29 (#1832)")
        assert "tests/test_provenance_operator_1832.py" in gap["remediation"]


def test_manifests_whose_activities_do_not_cite_the_operator_leave_it_out(
    built: dict[str, dict],
) -> None:
    for name, manifest in built.items():
        cited = OPERATOR in json.dumps(manifest.get("activities", []))
        listed = any(a["agent_id"] == OPERATOR for a in manifest.get("agents", []))
        assert cited == listed, (name, cited, listed)
    assert all(a["agent_id"] != OPERATOR for a in builder.common_agents())
