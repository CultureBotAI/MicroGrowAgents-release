"""gap:od600_is_a_placeholder_name did not list act:r1_v14_recommendation (#585 follow-up).

Investigating #585 found act:r1_v14_recommendation's Sobol input
(sensitivity_sobol_absolute.csv in the arsenazo/Nd optimization directory) reads exactly the
data this gap describes: growth-shaped columns literally named 'OD600' that actually hold the
Nd/arsenazo arm's values (the placeholder-name pattern this gap tracks, and the same file
#176 documents as degenerately all-zero). The gap's affected_activities list carried
act:r1_analysis but not this activity, even though it reads output one hop downstream of the
exact same placeholder-named column.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402

GAP_PATH = REPO_ROOT / "provenance" / "gaps" / "od600_is_a_placeholder_name.yaml"


def test_gap_record_lists_the_v14_recommendation_activity():
    record = yaml.safe_load(GAP_PATH.read_text())
    assert "act:r1_v14_recommendation" in record["affected_activities"]


@pytest.fixture(scope="module")
def round1() -> dict:
    return builder.build_round1(builder.build_round0())


def test_the_referenced_activity_actually_exists_in_round1(round1):
    acts = {a["activity_id"] for a in round1["activities"]}
    assert "act:r1_v14_recommendation" in acts, (
        "gap:od600_is_a_placeholder_name now names act:r1_v14_recommendation in "
        "affected_activities; that id must resolve or the gap-reference gate fails"
    )
