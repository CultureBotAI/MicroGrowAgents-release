"""The round-1 Pareto frontier's Nd input and ReplaySpec must be registered (#576).

An external forensic audit found two provenance-record defects behind
gap:r1_pareto_inputs_superseded's "cannot be regenerated" claim: ent:r1_pareto_frontier
and act:r1_response_surfaces omitted the Nd (asezuran) input entirely — a two-objective
(OD600 x Nd) frontier with a one-objective record — and act:r1_response_surfaces carried
no ReplaySpec at all. The audit's own re-test REFUTED the "cannot regenerate" claim: the
frontier regenerates BYTEWISE from present, pinned inputs, once the response-column
endpoint (t2 vs t3) is pinned explicitly. This module pins the fix.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402


@pytest.fixture(scope="module")
def round1() -> dict:
    return builder.build_round1(builder.build_round0())


def _by_id(items, key):
    return {i[key]: i for i in items}


def test_nd_statistics_entity_is_registered(round1):
    ents = _by_id(round1["entities"], "entity_id")
    assert "ent:r1_nd_statistics" in ents, "the round-1 Nd statistics must be a manifest entity"
    e = ents["ent:r1_nd_statistics"]
    assert "asezuran_replicate_statistics_absolute.tsv" in e["path"]
    assert e["generated_by"] == "act:r1_nd_analysis"


def test_nd_analysis_activity_has_a_deterministic_replay(round1):
    acts = _by_id(round1["activities"], "activity_id")
    assert "act:r1_nd_analysis" in acts
    a = acts["act:r1_nd_analysis"]
    assert a["determinism"] == "DETERMINISTIC"
    assert a.get("replay"), "a DETERMINISTIC activity must carry a runnable ReplaySpec"
    command = a["replay"]["command"]
    assert "analyze_plate_replicates.py" in command
    assert "postprocess_measurement_data.py" in command
    # Regression guard: a scratch mktemp dir writes somewhere the replay harness's
    # mtime-based verification can never see, which is exactly what made the FIRST
    # cut of this fix fail `just verify-provenance-replay` (command exits 0 but
    # "did not write this path"). The real registered path must be targeted directly.
    assert "mktemp" not in command


def test_pareto_frontier_derives_from_both_objectives(round1):
    ents = _by_id(round1["entities"], "entity_id")
    frontier = ents["ent:r1_pareto_frontier"]
    assert "ent:r1_replicate_statistics" in frontier["derived_from"]
    assert "ent:r1_nd_statistics" in frontier["derived_from"], (
        "a two-objective (OD600 x Nd) frontier must derive from both objectives' inputs"
    )
    # The frozen artifact itself is untouched by this fix — only its provenance record.
    # sha256 is only populated when the local-only outputs/ tree is present (describe_file
    # returns NOT_RETAINED with no sha256 on a fresh CI checkout) — check it when available,
    # rather than assuming dev-machine state.
    assert frontier["frozen"] is True
    if frontier["availability"] == "IN_REPO":
        assert frontier["sha256"] == "150cdf2b361c72cc0690b85db49ae8cd81e7817d5d00bd318bc69647a3e3144c"


def test_response_surfaces_activity_is_deterministic_with_a_verified_replay(round1):
    acts = _by_id(round1["activities"], "activity_id")
    a = acts["act:r1_response_surfaces"]
    assert a["determinism"] == "DETERMINISTIC", (
        "refuted: the artifact regenerates bytewise from present inputs, it is not "
        "NONDETERMINISTIC_COMPUTATIONAL/INPUT_SUPERSEDED"
    )
    assert "nondeterminism" not in a
    assert "ent:r1_nd_statistics" in a["used"]
    assert "ent:r1_replicate_statistics" in a["used"]
    replay = a["replay"]
    assert "--endpoint t3" in replay["command"], (
        "the default t2>t3>max_ auto-fallback silently picks t2 (round-1 stats carry "
        "both) and reproduces a DIFFERENT frontier; the endpoint must be pinned"
    )
    assert replay["comparison_method"] == "BYTEWISE"


def test_gap_r1_pareto_inputs_superseded_is_closed(round1):
    gaps = _by_id(round1["gaps"], "gap_id")
    assert "gap:r1_pareto_inputs_superseded" in gaps
    g = gaps["gap:r1_pareto_inputs_superseded"]
    assert g["status"] == "CLOSED"
    assert "REFUTED" in g["description"]
