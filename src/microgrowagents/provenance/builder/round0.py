"""Versioned DBTL0 provenance definition."""

from __future__ import annotations

from typing import Any

from .assembly import assemble
from .historical_interpretation import MODEL_AGENT_ID, dated_model_agent
from .runtime import activity, common_agents, entity, load_gap_records

ROUND_DEFINITION_VERSION = "1.0.0"


def build_round0() -> dict[str, Any]:
    """DBTL0 — the knowledge-driven medium design that produced ctrl_media (#518).

    MP_plus is an agent-driven design of 2026-01-24 (four days before the round-1
    v10 design), whose standard point IS ctrl_media — the recipe every round-1 and
    round-2 plate carries as its control. Until now the campaign provenance began at
    DBTL1 and modelled ctrl_media only as a control, never as the designed artifact
    it is (gap:dbtl0_design_step_unrepresented). This round represents that Design
    step: a single boundary-class DESIGN_GENERATION activity that FREEZES its output
    (the ctrl_media recipe) under a SHA256, exactly as the schema requires of a
    generative activity. It has no data-driven Build/Test/Learn of its own — by
    construction, not omission — so its deterministic closure is empty.
    """
    entities: list[dict[str, Any]] = []
    activities: list[dict[str, Any]] = []
    E = entities.append
    A = activities.append

    # The reference medium MP_plus enriched FROM. Published MP (methanol-only, no
    # PQQ, ~3.3 mM phosphate, 8 mM ammonium); the design departs from these values.
    E(
        entity(
            "ent:published_mp_reference",
            "Published MP minimal-medium reference (ingredient properties table)",
            "CURATED_INPUT",
            path="data/raw/mp_medium_ingredient_properties.csv",
            description=(
                "The literature M. extorquens minimal medium and its ingredient "
                "properties/citations — the starting point the MP_plus (DBTL0) design "
                "enriched. Published MP is methanol-only (no succinate), carries no added "
                "PQQ, ~3.3 mM phosphate and 8 mM ammonium; the ctrl_media recipe below "
                "differs on exactly those axes."
            ),
            media_type="text/csv",
            retention_tier="ARCHIVAL",
        )
    )
    # The frozen DESIGN output: the ctrl_media recipe. The design RECORD (rationale,
    # incl. the evidence-cited PQQ increase) is VERSION_HISTORY.md; the six-factor
    # recipe it yields is pinned here in the description and independently checkable
    # against the plate files, and is instantiated in scripts/generate_v10_maxpro_design_long.py.
    E(
        entity(
            "ent:ctrl_media_recipe",
            "ctrl_media recipe — the MP_plus (DBTL0) standard formulation",
            "DESIGN",
            path="data/designs/MP_plus/VERSION_HISTORY.md",
            generated_by="act:r0_mp_plus_design",
            derived_from=["ent:published_mp_reference"],
            frozen=True,
            freeze_rationale=(
                "Output of an agent-driven medium design (LLM reasoning + human judgement) "
                "with no data-driven loop of its own; it cannot be re-derived by replay, so "
                "its bytes are frozen. The six-factor recipe (Total_Phosphate 25 mM, "
                "(NH4)2SO4 50 mM, CoCl2 1 uM, Succinate 15 mM, Methanol 125 mM, PQQ 1 uM) is "
                "the MP_plus standard carried unchanged as the control on every DBTL1 and "
                "DBTL2 plate; it is NOT published MP. VERSION_HISTORY.md is the design record; "
                "the recipe is operationalised in scripts/generate_v10_maxpro_design_long.py "
                "and is checkable against the round-1/2 plate files."
            ),
            description=(
                "MP_plus's stated goal was >95% Nd depletion while maintaining robust growth "
                "(on an MP-Nd-10 base); ctrl_media was therefore designed to grow well AND "
                "deplete Nd, and is a designed reference rather than a naive baseline. On the "
                "48-well validation ctrl_media alone is +76.7% above published MP on the primary "
                "robust-peak OD600 estimator (0.5624 vs 0.3182), so that gain is DBTL0's; the "
                "DBTL1/2 loop added +23.2% over ctrl_media on the SAME estimator (MPOB_008, "
                "Holm p=0.0019) (#496). Quote both halves on one metric: the earlier "
                "'~70% (peak) / +23%' pairing took its first number from od_final (endpoint, "
                "+69.7%) and its second from robust peak - see "
                "gap:dbtl0_design_step_unrepresented."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:mp_plus_design_record",
            "MP_plus design record (2026-01-24 implementation summary)",
            "LOG",
            path="data/designs/MP_plus/IMPLEMENTATION_SUMMARY_2026-01-24.md",
            generated_by="act:r0_mp_plus_design",
            frozen=True,
            freeze_rationale=(
                "The dated record of the agent-driven design run — the enhancement categories "
                "(XoxF-MDH / lanthanide targeting), the evidence-cited PQQ increase, and the "
                "rationale. It is what lets the DBTL0 step be audited at all."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r0_mp_plus_design",
            "MP_plus medium design (produces ctrl_media)",
            "DESIGN_GENERATION",
            "NONDETERMINISTIC_GENERATIVE",
            dbtl_phase="DESIGN",
            description=(
                "Agent-driven design (2026-01-24) enriching published MP into the MP_plus "
                "formulation whose standard point is ctrl_media: boosted N/P, succinate added "
                "as a co-substrate, and PQQ added for XoxF-MDH / lanthanide-dependent methanol "
                "oxidation. Knowledge/reasoning-driven, with human judgement — a DBTL0 Design "
                "with no Build/Test/Learn of its own; the recommendation was carried into DBTL1 "
                "as the v10 control. Closes gap:dbtl0_design_step_unrepresented (#518). The "
                "recovered native sessions of 2026-01-24 record the dated model on the parent "
                "session's delegation and on the child session's recommendations write "
                "(provenance/historical_recovery/2026-09-13.json, events r0_delegate and "
                "r0_recommendations_write), so the step names that model's agent, not the "
                "generic placeholder (#1823)."
            ),
            started_at="2026-01-24T00:00:00",
            used=["ent:published_mp_reference"],
            generated=["ent:ctrl_media_recipe", "ent:mp_plus_design_record"],
            was_associated_with=["agent:mga", MODEL_AGENT_ID, "agent:analyst"],
            nondeterminism={
                "kind": "LLM_GENERATION",
                "description": (
                    "Which enhancements the agent proposes, the concentrations it chooses, and "
                    "how it argues them come from a language model plus human judgement and are "
                    "not reproducible at fixed inputs. Partial native prompt and model evidence "
                    "is documented in docs/HISTORICAL_ACTIVITY_RECOVERY.md; complete historical "
                    "input versions and accumulated context remain unresolved "
                    "(gap:missing_llm_invocation_detail)."
                ),
                "verification_strategy": (
                    "The design record names the enhancement categories, the target mechanisms "
                    "and the evidence DOIs, and the resulting recipe is pinned and checkable "
                    "against the plate files. What cannot be reproduced is the generative choice "
                    "of exactly these six concentrations."
                ),
                "frozen_outputs": ["ent:ctrl_media_recipe", "ent:mp_plus_design_record"],
            },
        )
    )

    gaps = load_gap_records("round0")

    return assemble(
        manifest_id="microgrow:dbtl0_provenance_manifest",
        round_id="DBTL0",
        round_meta={
            "round_id": "DBTL0",
            "round_number": 0,
            "design_version": "MP_plus",
            "phases_covered": ["DESIGN"],
            "executed_start": "2026-01-24",
            "executed_end": "2026-01-24",
            "summary": (
                "Knowledge-driven medium design (MP_plus) that produced ctrl_media, the "
                "control every DBTL1/2 plate carries. A single boundary-class Design activity "
                "with its output frozen under SHA256; no data-driven loop, so nothing here is "
                "replayable and nothing needs to be. Formalised 2026-01-24 design, recorded as "
                "a round 2026-08-12 (#518)."
            ),
        },
        agents=common_agents() + [dated_model_agent()],
        entities=entities,
        activities=activities,
        modalities=[],
        corrections=[],
        claims=[],
        gaps=gaps,
        derived_from=None,
        statement=(
            "DBTL0 is a Design-only boundary round: its one agent-driven design activity "
            "freezes its outputs (the ctrl_media recipe and the design record) under SHA256, "
            "so nothing in it is data-driven replayable — by construction, not omission. It "
            "exists so the medium the DBTL1/2 loop optimises from is on record as a DESIGNED "
            "artifact rather than appearing only as an unexplained control, and so the +76.7% "
            "robust-peak growth gain of MP_plus over published MP has a round to attribute it "
            "to (#518)."
        ),
    )
