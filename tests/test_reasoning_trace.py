"""Reasoning-trace analysis over the DBTL provenance manifests.

The manifests already record the campaign's reasoning as structured, falsifiable
data: generative activities (interpretation / recommendation, with model
attribution and human review) and `claims` that carry evidence, a falsification
test, and a SUPPORTED/REFUTED/CONTESTED/SUPERSEDED status. These tests pin the
extraction of that reasoning and the metrics computed over it, against a small
inline fixture so they run without the local-only manifests. A guarded test
exercises the real round-1/round-2 manifests when they are present.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from microgrowagents.analysis import reasoning_trace as rt

REPO_ROOT = Path(__file__).resolve().parents[1]


def _fixture_round(round_id: str, round_number: int) -> dict:
    """A minimal manifest carrying one generative step and two claims."""
    return {
        "round_id": round_id,
        "round": {"round_id": round_id, "round_number": round_number},
        "activities": [
            {
                "activity_id": f"act:{round_id}_interpretation",
                "label": "Interpret results",
                "activity_type": "INTERPRETATION",
                "determinism": "NONDETERMINISTIC_GENERATIVE",
                "dbtl_phase": "LEARN",
                "description": "Read the stats as nutrient-limited.",
                "used": ["ent:stats"],
                "generated": ["ent:report"],
                "nondeterminism": {
                    "kind": "LLM_GENERATION",
                    "llm_invocation": {
                        "inferred_model": {"model_id": "claude-sonnet-4-5", "confidence": "HIGH"},
                        "human_review": {"decision": "APPROVED"},
                    },
                },
            },
            {
                # A deterministic step — NOT a reasoning step, must be excluded.
                "activity_id": f"act:{round_id}_stats",
                "label": "Compute statistics",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "generated": ["ent:stats"],
            },
        ],
        "claims": [
            {
                "claim_id": f"claim:{round_id}_a",
                "claim_text": "A is true.",
                "claim_type": "RESULT",
                "status": "SUPPORTED",
                "confidence": "HIGH",
                "asserted_by": f"act:{round_id}_interpretation",
                "evidence": [
                    {"description": "e1", "entity_ref": "ent:report", "evidence_strength": "HIGH"},
                    {"description": "e2", "entity_ref": "ent:stats", "evidence_strength": "MEDIUM"},
                ],
                "falsifiable": True,
                "falsification_test": "measure X",
                "human_reviewed": True,
            },
            {
                "claim_id": f"claim:{round_id}_b",
                "claim_text": "B is true.",
                "claim_type": "MECHANISM",
                "status": "REFUTED",
                "confidence": "LOW",
                "asserted_by": f"act:{round_id}_interpretation",
                "evidence": [{"description": "e3", "entity_ref": None, "evidence_strength": "LOW"}],
                "expert_priors": [{"source": "expert", "judgement": "plausible"}],
                "falsifiable": True,
                "falsification_test": "measure Y",
                "refuted_by_activity": f"act:{round_id}_stats",
                "refutation_note": "r=+0.23",
                "human_reviewed": True,
            },
        ],
    }


@pytest.fixture()
def trace() -> rt.ReasoningTrace:
    r1 = _fixture_round("DBTL1", 1)
    # A round-2 claim that supersedes a round-1 claim, to exercise cross-round links.
    r2 = _fixture_round("DBTL2", 2)
    r2["claims"][0]["supersedes"] = "claim:DBTL1_a"
    r1["claims"][0]["superseded_by"] = "claim:DBTL2_a"
    return rt.build_reasoning_trace([r1, r2])


def test_generative_steps_exclude_deterministic_activities(trace):
    steps = trace.rounds[0].generative_steps
    ids = {s.activity_id for s in steps}
    assert "act:DBTL1_interpretation" in ids
    assert "act:DBTL1_stats" not in ids, "a DETERMINISTIC step is not reasoning"


def test_generative_step_carries_model_and_human_review(trace):
    step = next(s for s in trace.rounds[0].generative_steps if "interpretation" in s.activity_id)
    assert step.model_id == "claude-sonnet-4-5"
    assert step.model_confidence == "HIGH"
    assert step.human_review_decision == "APPROVED"
    assert step.dbtl_phase == "LEARN"


def test_claims_extracted_with_status_and_evidence(trace):
    claims = {c.claim_id: c for c in trace.rounds[0].claims}
    a = claims["claim:DBTL1_a"]
    assert a.status == "SUPPORTED"
    assert len(a.evidence) == 2
    assert a.falsifiable is True and a.falsification_test == "measure X"
    b = claims["claim:DBTL1_b"]
    assert b.status == "REFUTED"
    assert b.refuted_by_activity == "act:DBTL1_stats"
    assert b.n_expert_priors == 1


def test_summary_metrics(trace):
    s = rt.summarize(trace)
    overall = s["overall"]
    assert overall["n_claims"] == 4
    assert overall["status_counts"]["SUPPORTED"] == 2
    assert overall["status_counts"]["REFUTED"] == 2
    # refutation rate = refuted / (claims that reached a verdict)
    assert overall["refuted"] == 2
    assert 0.0 < overall["refutation_rate"] <= 1.0
    # evidence density: (2 + 1) per round × 2 rounds / 4 claims = 1.5
    assert overall["evidence_density"] == pytest.approx(1.5)
    assert overall["falsifiable_fraction"] == pytest.approx(1.0)
    assert overall["human_review_coverage"] == pytest.approx(1.0)
    assert overall["n_generative_steps"] == 2


def test_cross_round_supersession_link(trace):
    links = rt.cross_round_links(trace)
    supersedes = [x for x in links if x["kind"] == "SUPERSEDES"]
    assert any(
        x["from_claim"] == "claim:DBTL2_a" and x["to_claim"] == "claim:DBTL1_a"
        for x in supersedes
    )


def test_markdown_names_claims_and_status(trace):
    md = rt.render_markdown(trace, rt.summarize(trace))
    assert "DBTL1" in md and "DBTL2" in md
    assert "REFUTED" in md and "SUPPORTED" in md
    assert "claim:DBTL1_b" in md


def test_json_round_trips(trace):
    doc = rt.render_json(trace, rt.summarize(trace))
    assert doc["rounds"][0]["round_id"] == "DBTL1"
    assert doc["summary"]["overall"]["n_claims"] == 4
    import json

    json.dumps(doc)  # must be serialisable


# --------------------------------------------------------------------------
# Model attribution from either place a model is recorded (#1781).
# --------------------------------------------------------------------------

_DATED = "model-2025-09-29"
_OTHER = "model-2026-02-01"
_ATTESTED = "model-attested"


def _step(activity_id: str, *, slot: object = None, agents: tuple = (), agent_ref: str | None = None,
          determinism: str = "NONDETERMINISTIC_GENERATIVE") -> dict:
    """One reasoning step, with an optional retrospective slot, agents and agent reference."""
    activity: dict = {"activity_id": activity_id, "label": activity_id,
                      "activity_type": "INTERPRETATION", "determinism": determinism,
                      "was_associated_with": list(agents)}
    invocation: dict = {}
    if slot is not None:
        invocation["inferred_model"] = {"model_id": slot, "confidence": "HIGH"}
    if agent_ref is not None:
        invocation["agent_ref"] = agent_ref
    if invocation:
        activity["nondeterminism"] = {"llm_invocation": invocation}
    return activity


_ATTRIBUTION_AGENTS = [
    {"agent_id": "agent:dated", "agent_type": "LANGUAGE_MODEL", "model_id": _DATED},
    {"agent_id": "agent:other", "agent_type": "LANGUAGE_MODEL", "model_id": _OTHER},
    {"agent_id": "agent:padded", "agent_type": "LANGUAGE_MODEL", "model_id": f"  {_DATED} "},
    {"agent_id": "agent:placeholder", "agent_type": "LANGUAGE_MODEL",
     "model_id": "not recorded per-session"},
    {"agent_id": "agent:placeholder_spelled", "agent_type": "LANGUAGE_MODEL",
     "model_id": " Not Recorded Per-Session "},
    {"agent_id": "agent:numbered", "agent_type": "LANGUAGE_MODEL", "model_id": 45},
    {"agent_id": "agent:software", "agent_type": "SOFTWARE", "model_id": "not-a-language-model"},
    {"agent_id": "agent:person", "agent_type": "PERSON"},
]


def _steps(*activities: dict) -> dict[str, rt.GenerativeStep]:
    manifest = {"round_id": "DBTL9", "round": {"round_number": 9},
                "agents": _ATTRIBUTION_AGENTS, "activities": list(activities), "claims": []}
    return {s.activity_id: s for s in rt.extract_generative_steps(manifest)}


def _one(activity: dict) -> rt.GenerativeStep:
    return next(iter(_steps(activity).values()))


def test_a_slot_only_step_takes_its_model_and_confidence_from_the_slot():
    step = _one(_step("act:slot", slot=_ATTESTED, agents=("agent:placeholder", "agent:person")))
    assert (step.model_id, step.model_source, step.model_confidence) == (
        _ATTESTED, "RETROSPECTIVE_SLOT", "HIGH")
    assert (step.inferred_model_id, step.inferred_model_confidence) == (_ATTESTED, "HIGH")
    assert step.agent_model_id is None


def test_an_agent_only_step_takes_its_model_from_the_agent_and_has_no_confidence():
    step = _one(_step("act:agent", agents=("agent:person", "agent:dated")))
    assert (step.model_id, step.model_source) == (_DATED, "AGENT_RECORD")
    assert step.model_confidence is None, "an agent record carries no confidence"
    assert (step.inferred_model_id, step.inferred_model_confidence) == (None, None)
    assert step.agent_model_id == _DATED


def test_with_both_sources_the_agent_is_shown_and_the_slot_keeps_its_own_fields():
    step = _one(_step("act:both", slot=_ATTESTED, agents=("agent:dated",)))
    assert (step.model_id, step.model_source) == (_DATED, "AGENT_RECORD")
    assert step.model_confidence is None, "the slot's confidence is not the shown model's"
    assert (step.inferred_model_id, step.inferred_model_confidence) == (_ATTESTED, "HIGH")
    assert step.agent_model_id == _DATED


@pytest.mark.parametrize("agents, agent_ref, expected", [
    (("agent:dated", "agent:other"), None, _DATED),                 # list order
    (("agent:other", "agent:dated"), None, _OTHER),                 # list order, reversed
    (("agent:dated", "agent:other"), "agent:other", _OTHER),        # the reference wins
    (("agent:placeholder", "agent:dated"), None, _DATED),           # a placeholder is skipped
    (("agent:dated",), "agent:placeholder", _DATED),                # a placeholder reference falls back
    (("agent:person",), "agent:dated", _DATED),                     # the reference need not be listed
    (("agent:padded",), None, _DATED),                              # returned trimmed
    (("agent:software", "agent:person"), None, None),               # not language models
    (("agent:placeholder",), None, None),
    (("agent:placeholder_spelled",), None, None),                   # another spelling, same value
    (("agent:numbered",), None, None),                              # not a string
    (("agent:not_in_this_manifest",), "agent:nor_this", None),
    ((["not", "hashable"], {"nor": "this"}, None), None, None),     # malformed entries are skipped
    ((), None, None),
])
def test_which_agent_names_the_model(agents, agent_ref, expected):
    step = _one(_step("act:x", agents=agents, agent_ref=agent_ref))
    assert step.agent_model_id == expected
    assert step.model_id == expected


@pytest.mark.parametrize("slot", ["not recorded per-session", " NOT RECORDED PER-SESSION ", "", "   ", 45,
                                  ["model"], {"model": "x"}])
def test_a_slot_that_names_no_specific_model_is_no_model(slot):
    step = _one(_step("act:x", slot=slot, agents=("agent:person",)))
    assert step.inferred_model_id is None
    assert step.inferred_model_confidence is None
    assert (step.model_id, step.model_source, step.model_confidence) == (None, None, None)


def test_a_slot_model_is_returned_trimmed():
    assert _one(_step("act:x", slot=f" {_ATTESTED}  ")).inferred_model_id == _ATTESTED


def test_a_human_judgement_step_with_a_dated_agent_is_counted():
    """A model that assisted a judgement is still a recorded model of that step."""
    step = _one(_step("act:human", agents=("agent:person", "agent:dated"), determinism="HUMAN_JUDGEMENT"))
    assert (step.model_id, step.model_source) == (_DATED, "AGENT_RECORD")
    alone = _one(_step("act:human", agents=("agent:person",), determinism="HUMAN_JUDGEMENT"))
    assert alone.model_id is None


def test_an_activity_with_no_agent_fields_is_handled():
    manifest = {"round_id": "DBTL9", "activities": [
        {"activity_id": "act:bare", "determinism": "NONDETERMINISTIC_GENERATIVE"}]}
    assert [s.model_id for s in rt.extract_generative_steps(manifest)] == [None]


def _asymmetric_manifest() -> dict:
    """Seven steps: 3 with a slot, 2 with an agent record, 1 of them with both, 3 with neither."""
    return {
        "round_id": "DBTL9", "round": {"round_number": 9}, "agents": _ATTRIBUTION_AGENTS, "claims": [],
        "activities": [
            _step("act:slot_a", slot=_ATTESTED, agents=("agent:placeholder",)),
            _step("act:slot_b", slot=_ATTESTED),
            _step("act:both", slot=_ATTESTED, agents=("agent:dated",)),
            _step("act:agent", agents=("agent:other",)),
            _step("act:placeholder", agents=("agent:placeholder",)),
            _step("act:software", agents=("agent:software",)),
            _step("act:human", agents=("agent:person",), determinism="HUMAN_JUDGEMENT"),
        ],
    }


def test_summary_counts_each_source_and_each_step_once():
    overall = rt.summarize(rt.build_reasoning_trace([_asymmetric_manifest()]))["overall"]
    assert overall["n_generative_steps"] == 7
    assert overall["n_model_attributed"] == 4
    assert overall["n_model_from_retrospective_slot"] == 3
    assert overall["n_model_from_agent_record"] == 2
    assert overall["n_model_from_both"] == 1
    assert overall["model_attribution_coverage"] == pytest.approx(4 / 7, abs=1e-4)


def test_rendering_reports_both_sources():
    trace = rt.build_reasoning_trace([_asymmetric_manifest()])
    summary = rt.summarize(trace)
    by_id = {s["activity_id"]: s for s in rt.render_json(trace, summary)["rounds"][0]["generative_steps"]}
    assert by_id["act:agent"] == by_id["act:agent"] | {
        "model_id": _OTHER, "model_source": "AGENT_RECORD", "model_confidence": None,
        "agent_model_id": _OTHER, "inferred_model_id": None, "inferred_model_confidence": None}
    assert by_id["act:both"] == by_id["act:both"] | {
        "model_id": _DATED, "model_source": "AGENT_RECORD", "model_confidence": None,
        "agent_model_id": _DATED, "inferred_model_id": _ATTESTED, "inferred_model_confidence": "HIGH"}
    assert by_id["act:slot_a"] == by_id["act:slot_a"] | {
        "model_id": _ATTESTED, "model_source": "RETROSPECTIVE_SLOT", "model_confidence": "HIGH"}
    assert by_id["act:placeholder"]["model_source"] is None

    md = rt.render_markdown(trace, summary)
    assert ("4 of 7 name a specific model: 2 on an agent record, 3 in the retrospective slot "
            "(1 in both)") in md
    assert f"`act:agent` [?, INTERPRETATION] — model {_OTHER} (agent record)" in md
    assert f"`act:slot_a` [?, INTERPRETATION] — model {_ATTESTED} (retrospective slot, HIGH)" in md
    assert (f"`act:both` [?, INTERPRETATION] — model {_DATED} (agent record; the retrospective slot "
            f"names {_ATTESTED}, HIGH)") in md


def test_the_narrative_says_nothing_of_an_overlap_when_there_is_none():
    manifest = _asymmetric_manifest()
    manifest["activities"] = [a for a in manifest["activities"] if a["activity_id"] != "act:both"]
    trace = rt.build_reasoning_trace([manifest])
    md = rt.render_markdown(trace, rt.summarize(trace))
    assert "3 of 6 name a specific model: 1 on an agent record, 2 in the retrospective slot\n" in md
    assert "in both" not in md


# --------------------------------------------------------------------------
# Against the real manifests, when they are present (local-only per repo policy).
# --------------------------------------------------------------------------

_MANIFESTS = REPO_ROOT / "data" / "provenance"
_NEEDS_MANIFESTS = pytest.mark.skipif(
    not (_MANIFESTS / "round1_manifest.yaml").exists(),
    reason="provenance manifests are local-only — run `just build-provenance-manifest`",
)


@_NEEDS_MANIFESTS
def test_real_rounds_produce_a_nonempty_trace():
    trace = rt.build_reasoning_trace_from_dir([1, 2], _MANIFESTS)
    summary = rt.summarize(trace)
    assert summary["overall"]["n_claims"] > 0
    assert summary["overall"]["n_generative_steps"] > 0
    # round 2 records the refuted precipitation claim, so at least one refutation exists.
    assert summary["overall"]["refuted"] >= 1
    # rendering must not raise on real data.
    assert rt.render_markdown(trace, summary)


@_NEEDS_MANIFESTS
@pytest.mark.skipif(
    not (_MANIFESTS / "round0_manifest.yaml").exists(),
    reason="DBTL0 manifest not built",
)
def test_dbtl0_contributes_the_design_reasoning():
    """DBTL0 (the MP_plus design) is a design-only round: its one generative
    step is the medium design, and it carries no interpretive claims."""
    trace = rt.build_reasoning_trace_from_dir([0, 1, 2], _MANIFESTS)
    r0 = next(r for r in trace.rounds if r.round_id == "DBTL0")
    step_ids = {s.activity_id for s in r0.generative_steps}
    assert "act:r0_mp_plus_design" in step_ids
    design = next(s for s in r0.generative_steps if s.activity_id == "act:r0_mp_plus_design")
    assert design.dbtl_phase == "DESIGN"
    assert r0.claims == ()  # a design round makes no falsifiable claims


@_NEEDS_MANIFESTS
@pytest.mark.skipif(
    not (_MANIFESTS / "round0_manifest.yaml").exists(),
    reason="DBTL0 manifest not built",
)
def test_real_manifests_keep_the_placeholder_agent_out_of_the_model_count():
    """The generic coding-agent record carries no model; a step it is the only
    language-model agent of has a model only if the retrospective slot names one."""
    import yaml

    for number in (0, 1, 2):
        manifest = yaml.safe_load((_MANIFESTS / f"round{number}_manifest.yaml").read_text())
        agents = {a["agent_id"]: a for a in manifest.get("agents", [])}
        assert agents["agent:claude_code"]["model_id"] in rt.UNRECORDED_MODEL_VALUES
        for step in rt.extract_generative_steps(manifest):
            activity = next(a for a in manifest["activities"] if a["activity_id"] == step.activity_id)
            language_models = [i for i in activity.get("was_associated_with") or []
                               if agents.get(i, {}).get("agent_type") == "LANGUAGE_MODEL"]
            if language_models == ["agent:claude_code"]:
                assert step.agent_model_id is None
                assert step.model_id == step.inferred_model_id
