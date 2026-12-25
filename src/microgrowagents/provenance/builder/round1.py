"""Versioned DBTL1 provenance definition."""

from __future__ import annotations

from typing import Any

from .assembly import assemble
from .historical_interpretation import MODEL_AGENT_ID, interpretation_records, template_activity
from microgrowagents.provenance.manifest import canonical_manifest_sha256
from microgrowagents.provenance.modality import ModalityRegistry, registry_from_records
from microgrowagents.provenance.modality import manifest_records as _modality_records
from .runtime import (
    DESIGN_DIR,
    R1_GROWTH,
    R1_ND,
    R1_ND_OUT,
    R1_OUT,
    activity,
    common_agents,
    operator_agent,
    describe_git_blob,
    entity,
    load_gap_records,
    replay,
)

ROUND_DEFINITION_VERSION = "1.0.0"


def measurement_description(registry: ModalityRegistry) -> str:
    """``act:r1_measurement``'s description, each wavelength as declared (#2132, #2164)."""
    return (
        "Endpoint absorbance readout: growth at "
        f"{registry.get('mod:r1_od600').describe_wavelength()} and "
        "arsenazo III Nd at "
        f"{registry.get('mod:r1_nd').describe_wavelength()}."
    )


def build_round1(round0: dict[str, Any]) -> dict[str, Any]:
    entities: list[dict[str, Any]] = []
    activities: list[dict[str, Any]] = []
    E = entities.append
    A = activities.append

    # The declaration is read once per build: the manifest's modality records below and
    # the wavelength phrases in act:r1_measurement come from the same records, so one
    # build cannot record one wavelength and describe another (#2159).
    modalities: list[dict[str, Any]] = [
        m for m in _modality_records() if m["modality_id"].startswith("mod:r1_")
    ]
    r1_registry = registry_from_records(modalities)

    recovered_entities, original_interpretation, historical_model = interpretation_records()
    entities.extend(recovered_entities)
    A(original_interpretation)
    A(template_activity())

    # --- pinned inputs ---------------------------------------------------
    E(
        entity(
            "ent:uv_lock",
            "uv.lock dependency lockfile (CURRENT, not historical)",
            "CONFIG",
            path="uv.lock",
            retention_tier="ARCHIVAL",
            media_type="application/toml",
            description=(
                "Today's lockfile. Used by env:mga_current_2026_07, which is honest about "
                "being a post-hoc proxy. Round-1/round-2 environments reference the "
                "historical blobs below instead (#578) - not this, which drifts under them "
                "on every future dependency bump."
            ),
        )
    )
    # #578: historical uv.lock blobs, contemporaneous with each round rather than today's
    # file. uv.lock has been git-tracked since 2025-12-26 (63a162a7); read via git plumbing
    # (describe_git_blob), never materialised, so the historical content is never confused
    # with today's on-disk uv.lock. For Python 3.13/darwin both blobs below resolve
    # identical determinism-relevant versions (NumPy 2.2.6, SciPy 1.16.3, pandas 2.3.3,
    # scikit-learn 1.8.0, Matplotlib 3.10.8) to each other AND to today's live uv.lock -
    # verified 2026-08-19 - so pinning the blob changes WHAT IS ASSERTED (a contemporaneous
    # fact vs. a proxy), not the resolved versions themselves.
    e = entity(
        "ent:uv_lock_2026_02_20",
        "uv.lock as of 2026-02-20 (v14 window; unchanged through round-1's v13 window "
        "5 days earlier, and still current when round 2 began in May)",
        "CONFIG",
        retention_tier="ARCHIVAL",
        media_type="application/toml",
        description=(
            "Commit d416118f6a57dbca53b29d8e68bf1f86b9267cad (2026-02-20), the v14-window "
            "lock - byte-identical (same git blob) to commit ee8dffa80c4e52bb631c935b7d9be"
            "bc75bce2642 (2026-04-30, the last uv.lock-touching commit before round 2's "
            "window opens), so this one entity is contemporaneous evidence for BOTH the "
            "late round-1 (v14 recommendation) and the round-2-start environments. The "
            "commit reachable 5 days earlier at round-1's v13 window (389dc87e02bdafc7ac14"
            "78cabf703ff725af5e83, 2026-02-15) resolves the identical determinism-relevant "
            "package set. The next uv.lock change after this (6aa141ad7524b2ddc589e1dcfa51"
            "60a29cb06342, 2026-05-16, mid-round-2) added pypdf/python-pptx and likewise "
            "did not move the numerical stack."
        ),
    )
    e.update(
        describe_git_blob("d416118f6a57dbca53b29d8e68bf1f86b9267cad", "uv.lock")
    )
    E(e)
    # ---------------------------------------------------------------
    # Knowledge graph and embeddings. These were checksummed in
    # kg_artifacts_manifest.json but modelled nowhere, so the closure could not
    # reach them and the manifest could not say which snapshot fed the agentic
    # layer. Round 1 spans BOTH KG snapshots and cannot be attributed to one:
    # the v10 design was generated 2026-01-30, before the 01-31 snapshot existed,
    # while the v13 agentic run (02-17) and v14 (02-23) postdate it.
    #
    # Round 2 needs no equivalent: its recommendations tuned the high-throughput
    # design (concentrations, space-filling, plate layout) rather than the medium
    # or its ingredients, so no KG reasoning was involved. Design v9 and v10 carry
    # an identical factor set, which corroborates that.
    # ---------------------------------------------------------------
    E(
        entity(
            "ent:kg_microbe_0124",
            "KG-Microbe core, 2026-01-24 snapshot (design-time graph)",
            "CURATED_INPUT",
            path="data/raw/kg_microbe_core/historical/merged-kg_nodes.tsv",
            description=(
                "The only KG snapshot that existed when the v10 design was generated "
                "(2026-01-30T11:58:07). Distributed as "
                "gdrive:withheld-1602-06-not-public. NOT a subset of the 01-31 "
                "snapshot: it holds 22 nodes the newer one lacks and its edges file is the "
                "larger of the two, so the choice between them is not inconsequential."
            ),
            media_type="text/tab-separated-values",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:kg_microbe_0131",
            "KG-Microbe core, 2026-01-31 snapshot",
            "CURATED_INPUT",
            path="data/raw/kg_microbe_core/merged-kg_nodes.tsv",
            description=(
                "In force for the v13 agentic run (2026-02-17) and the v14 recommendation "
                "(2026-02-23). Confirmed by content — not by upload date — to be the snapshot "
                "distributed as gdrive:withheld-1602-11-not-public. Adds 2,302 nodes "
                "over the 01-24 snapshot."
            ),
            media_type="text/tab-separated-values",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:deepwalk_embedding_0201",
            "DeepWalk/SkipGram 512-dim embedding, 2026-02-01",
            "CURATED_INPUT",
            path=(
                "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512"
                "_2026-02-01_05_54_01.tsv.gz"
            ),
            description=(
                "The only embedding that existed at the v13 agentic run, so the "
                "208,811-node index that run recorded was derived from this file. "
                "Postdates the 01-31 KG snapshot."
            ),
            media_type="application/gzip",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_v13_embedding_index",
            "Embedding index read by the v13 agentic run (208,811 nodes)",
            "INTERMEDIATE",
            path=(
                "data/cache/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512"
                "_2026-02-01_05_54_01/combined_ingredients.npz"
            ),
            description=(
                "REGENERATED 2026-07-27. The index v13 actually read lived at "
                "data/cache/kg_microbe/combined_ingredients.npz and was destroyed by an "
                "in-place cache rebuild on 2026-05-04. Rebuilt from ent:deepwalk_embedding_0201 "
                "with the node-type prefixes recorded in the cache metadata, reproducing "
                "exactly 208,811 nodes — matching record_count in "
                "recommendations_v13_agentic.yaml. The original was never checksummed, so this "
                "is strong evidence of equivalence, NOT proof of byte-identity."
            ),
            derived_from=["ent:deepwalk_embedding_0201"],
            media_type="application/octet-stream",
            retention_tier="ARCHIVAL",
        )
    )

    E(
        entity(
            "ent:ingredient_properties",
            "MP medium ingredient properties (curated)",
            "CURATED_INPUT",
            path="data/raw/mp_medium_ingredient_properties.csv",
            description="158 ingredients x 68 columns with DOI-cited concentration bounds.",
            media_type="text/csv",
            retention_tier="ARCHIVAL",
            schema_ref="src/microgrowagents/schema/mp_medium_schema.yaml",
            schema_target_class="MPMediumDataset",
            validation_status="PASS",
        )
    )
    E(
        entity(
            "ent:input_data_manifest",
            "Curated-input checksum manifest",
            "MANIFEST",
            path="input_data_manifest.json",
            description="SHA256 of every manuscript-critical curated input, plus a combined fingerprint.",
            media_type="application/json",
            retention_tier="ARCHIVAL",
        )
    )

    # --- DESIGN: factor-range selection ----------------------------------
    E(
        entity(
            "ent:r1_factor_ranges",
            "v10 factor ranges and excluded components",
            "RECOMMENDATION",
            path=f"{DESIGN_DIR}/factors_v10.json",
            generated_by="act:r1_range_selection",
            derived_from=["ent:ingredient_properties"],
            frozen=True,
            freeze_rationale=(
                "Range selection was a human judgement over cited literature bounds; the chosen "
                "ranges are pinned here so the design step that consumes them is reproducible."
            ),
            media_type="application/json",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_design_criteria",
            "v10 design criteria memo",
            "REPORT",
            path=f"{DESIGN_DIR}/DESIGN_CRITERIA_v10.md",
            generated_by="act:r1_range_selection",
            frozen=True,
            freeze_rationale="Narrative record of the judgement; not regenerable.",
            media_type="text/markdown",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_range_selection",
            "Select v10 factor ranges and excluded components",
            "RECOMMENDATION_GENERATION",
            "HUMAN_JUDGEMENT",
            dbtl_phase="DESIGN",
            description=(
                "Chose six varied factors and their bounds from curated literature ranges, and "
                "excluded CaCl2, citrate and vitamins to avoid precipitation and confounding."
            ),
            used=["ent:ingredient_properties", "ent:kg_microbe_0124"],
            generated=["ent:r1_factor_ranges", "ent:r1_design_criteria"],
            was_associated_with=["agent:analyst"],
            nondeterminism={
                "kind": "HUMAN_DECISION",
                "description": (
                    "Bound selection and component exclusion are expert judgements. A different "
                    "analyst reading the same literature could justify different bounds."
                ),
                "verification_strategy": (
                    "Every bound traces to a DOI-cited value in the curated ingredient table, "
                    "which is itself checksummed in input_data_manifest.json. A reviewer can "
                    "check each chosen bound against its citation without re-deriving the choice."
                ),
                "frozen_outputs": ["ent:r1_factor_ranges", "ent:r1_design_criteria"],
                "downstream_determinism_restored": True,
                "human_decision": {
                    "decision": "Vary 6 factors; exclude CaCl2, citrate and vitamins; fix Mg/Fe/trace elements.",
                    "rationale": (
                        "Citrate chelates lanthanides and would confound the Nd readout; CaCl2 "
                        "risks phosphate precipitation at the upper phosphate bound."
                    ),
                    "alternatives_considered": [
                        "Vary all MP components",
                        "Retain citrate at reduced concentration",
                        "Literature-default ranges without expansion",
                    ],
                    "decided_by": "agent:analyst",
                    "review_status": "REVIEWED_ACCEPTED",
                    "evidence_refs": ["ent:ingredient_properties"],
                },
                "expected_variation": "Bounds could shift by a factor of ~2 under a different reading.",
            },
        )
    )

    # --- DESIGN: MaxPro generation ---------------------------------------
    # One script writes every design artifact — matrix, mappings, a pipetting
    # protocol the bench did not use, stock recipes, quality metrics and the
    # validation report — so this is a single activity rather than a chain of them.
    design_outputs = [
        ("ent:r1_design_matrix", "v10 design matrix", "design_matrix_v10.csv", "DESIGN"),
        ("ent:r1_design_quality", "v10 design quality metrics", "design_quality_metrics_v10.yaml", "STATISTIC"),
        ("ent:r1_candidate_points", "v10 MaxPro candidate points", "candidate_points_v10.csv", "INTERMEDIATE"),
        ("ent:r1_block_assignments", "v10 block assignments", "block_assignments_v10.csv", "DESIGN"),
        ("ent:r1_replicate_mapping", "v10 replicate mapping", "replicate_mapping_v10.csv", "DESIGN"),
        ("ent:r1_control_mapping", "v10 control well mapping", "control_mapping_v10.csv", "DESIGN"),
        ("ent:r1_pipetting_protocol", "v10 pipetting protocol", "pipetting_protocol_v10.csv", "DESIGN"),
        ("ent:r1_stock_solutions", "v10 stock solution recipes", "stock_solutions_v10.tsv", "DESIGN"),
        ("ent:r1_design_validation", "v10 design schema-validation report", "validation_report_v10.yaml", "REPORT"),
    ]
    for eid, label, filename, role in design_outputs:
        E(
            entity(
                eid,
                label,
                role,
                path=f"{DESIGN_DIR}/{filename}",
                generated_by="act:r1_design_generation",
                derived_from=["ent:r1_factor_ranges"],
                retention_tier="ARCHIVAL",
            )
        )

    A(
        activity(
            "act:r1_design_generation",
            "Generate v10 MaxPro OptBlock design, protocols and validation report",
            "DESIGN_GENERATION",
            "SEEDED_STOCHASTIC",
            dbtl_phase="DESIGN",
            description=(
                "MaxPro optimal design with block assignment, 4 replicates per condition and "
                "in-design media controls, across 3 plates. The same run also writes a "
                "pipetting protocol (pipetting_protocol_v10.csv), stock-solution recipes and "
                "the schema-validation report. The bench did not use that protocol: the "
                "operator built Hamilton Vantage files from the concentration design (answer "
                "4-bis, docs/EXPERIMENTALIST_QS_RESOLVED.md)."
            ),
            started_at="2026-01-30T11:58:07",
            duration_seconds=106.0,
            used=["ent:r1_factor_ranges"],
            generated=[eid for eid, _, _, _ in design_outputs],
            was_associated_with=["agent:mga", "agent:analyst"],
            parameters=[
                {"name": "n_unique_conditions", "value": "69", "source": "script constant"},
                {"name": "n_replicates", "value": "4", "source": "script constant"},
                {"name": "n_plates", "value": "3", "source": "script constant"},
            ],
            design_spec={
                "design_id": "v10_maxprooptblock_long",
                "design_method": "MaxPro Optimal with replicates and controls (OptBlock)",
                "n_unique_conditions": 69,
                "n_replicates": 4,
                "n_control_runs": 12,
                "n_total_runs": 288,
                "n_plates": 3,
                "optimality_criterion_name": "MaxPro criterion",
                "optimality_criterion_value": 0.9615377417536678,
                "optimization_converged": True,
                "optimization_iterations": 13,
                "constraint_satisfaction": "100%",
                "control_types": ["ctrl_media"],
                "control_strategy": (
                    "4 ctrl_media wells per plate in-design; ctrl_negative/ctrl_positive split-plate; "
                    "ctrl_blank on separate dummy plates. Note (#518): ctrl_media is the MP_plus "
                    "standard recipe (25/50/0.001/15/125/0.001) - an agent-designed medium (2026-01-24), "
                    "not a naive baseline and not published MP; its role as the DBTL1/2 optimisation "
                    "reference is separate from its designed DBTL0 origin, now modelled as "
                    "act:r0_mp_plus_design -> ent:ctrl_media_recipe in round0_manifest.yaml."
                ),
                "excluded_components": ["CaCl2", "Citrate", "Vitamins (Biotin, Thiamin)"],
                "fixed_components": [
                    {"name": "MgSO4_7H2O", "value": "1", "unit": "mM"},
                    {"name": "FeSO4_7H2O", "value": "0.01", "unit": "mM"},
                    {"name": "trace_elements", "value": "Zn, Mn, Cu, Mo, W (MP standard)"},
                ],
                "factor_ranges": [
                    {"factor_name": "Total_Phosphate", "minimum_value": 0.5, "maximum_value": 50.0, "unit": "mM"},
                    {"factor_name": "(NH4)2SO4", "minimum_value": 1.0, "maximum_value": 100.0, "unit": "mM"},
                    {"factor_name": "CoCl2", "minimum_value": 0.0002, "maximum_value": 0.1, "unit": "mM"},
                    {"factor_name": "Succinate", "minimum_value": 0.4, "maximum_value": 150.0, "unit": "mM"},
                    {"factor_name": "Methanol", "minimum_value": 15.0, "maximum_value": 150.0, "unit": "mM"},
                    {"factor_name": "PQQ", "minimum_value": 5.0e-05, "maximum_value": 0.005, "unit": "mM"},
                ],
            },
            replay=replay(
                "uv run python scripts/generate_v10_maxpro_design_long.py",
                "env:mga_round1_2026_02",
                seeds=[
                    {
                        "name": "sobol_candidate_pool",
                        "value": 42,
                        "scope": "scipy.stats.qmc.Sobol(scramble=True)",
                        "note": (
                            "SEED constant in generate_v10_maxpro_design_long.py, passed to "
                            "CandidateSetGenerator.generate_sobol. Draws the scrambled Sobol "
                            "pool the design is selected from (2,048 points, 1,402 after the "
                            "MP-medium constraint filter); the script draws the same pool "
                            "again to write candidate_points_v10.csv."
                        ),
                    },
                    {
                        "name": "exchange_optimiser",
                        "value": 42,
                        "scope": "numpy.random.seed",
                        "note": (
                            "The same SEED, set before the 69-point initial design is drawn "
                            "from the pool. The exchange optimiser's stochastic candidate "
                            "sampling (400 candidates for each design point it tries to "
                            "improve) continues that global stream."
                        ),
                    },
                    {
                        "name": "control_well_placement",
                        "value": 42,
                        "scope": "numpy.random.seed",
                        "note": (
                            "The same SEED, set again in generate_control_samples to choose "
                            "four ctrl_media well positions, which the generated layout uses "
                            "on each of its three plates: 12 wells in all "
                            "(ent:r1_control_mapping). The bench did not use these "
                            "positions: its ctrl_media wells are A1-D1 on each plate "
                            "(plate{1,2,3}.tsv)."
                        ),
                    },
                    {
                        "name": "experimental_well_positions",
                        "value": 142,
                        "scope": "numpy.random.seed",
                        "note": (
                            "SEED + 100, set in assign_randomized_wells. Seeds only the "
                            "experimental well positions of the generated layout, which the "
                            "bench did not use: the operator built Hamilton Vantage files "
                            "from the concentration design."
                        ),
                    },
                ],
                expected_outputs=[eid for eid, _, _, _ in design_outputs],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-09,
                absolute_tolerance=1e-12,
                obstacles=[
                    "Verified 2026-07-25: two independent regenerations agree with each other "
                    "bytewise and reproduce the recorded MaxPro criterion exactly "
                    "(0.9615377417536678). The design VALUES match the recorded matrix to "
                    "rtol 1e-9, but the CSV bytes differ because the writer emits a different "
                    "float repr than the February run did. Compared numerically for that reason, "
                    "not because the optimisation is unstable."
                ],
            ),
        )
    )

    E(
        entity(
            "ent:r1_protocol_docx",
            "Round-1 wet-lab protocol (Media Optimization Protocol AM1 dmxaF)",
            "CONFIG",
            path="data/experimental/Media_Optimization_Protocol_AM1_\u0394mxaF.docx",
            frozen=True,
            freeze_rationale=(
                "The bench protocol of record, dated 2026-02-07. Pinned so the transcribed "
                "wet-lab parameters in this manifest can be checked against their source."
            ),
            retention_tier="ARCHIVAL",
            description=(
                "Transcribed into act:r1_wet_lab on 2026-07-25. Carries an inline reviewer "
                "commentary block whose self-flagged gaps are recorded as deviations and as "
                "gap:r1_plate_incubation_unstated."
            ),
        )
    )

    # --- BUILD + TEST: wet lab and measurement ---------------------------
    E(
        entity(
            "ent:r1_raw_workbook",
            "Round-1 plate reader workbook (BER CMM results v1)",
            "RAW_MEASUREMENT",
            path=f"{R1_GROWTH}/BER_CMM_results_v1.xlsx",
            generated_by="act:r1_measurement",
            frozen=True,
            freeze_rationale=(
                "Hand-assembled workbook of plate-reader readings, not an instrument export "
                "(mod:r1_od600; #2142); the physical run cannot be replayed."
            ),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            retention_tier="ARCHIVAL",
            measurement_modality="mod:r1_od600",
        )
    )
    E(
        entity(
            "ent:r1_nd_workbook",
            "Round-1 arsenazo III workbook",
            "RAW_MEASUREMENT",
            path=f"{R1_ND}/plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx",
            generated_by="act:r1_measurement",
            frozen=True,
            freeze_rationale=(
                "Hand-assembled workbook of plate-reader readings, not an instrument export "
                "(mod:r1_nd; #2142); the physical run cannot be replayed."
            ),
            retention_tier="ARCHIVAL",
            measurement_modality="mod:r1_nd",
        )
    )
    A(
        activity(
            "act:r1_wet_lab",
            "Round-1 wet-lab execution (v10, 3 plates)",
            "WET_LAB_EXECUTION",
            "PHYSICAL_EXECUTION",
            dbtl_phase="BUILD",
            description=(
                "Media preparation, inoculation and incubation of the v10 design across three "
                "96-well plates. Format verified from the delivered plate files: each of "
                "plate{1,2,3}.tsv carries exactly 96 distinct wells spanning rows A-H and "
                "columns 1-12, for 288 wells total. The arsenazo Nd readout used the same "
                "96-well layout."
            ),
            # #1264: the generator's per-level stock recipes are not the bench's stocks; the
            # protocol of record is linked as wet_lab.protocol_ref.
            used=["ent:r1_design_matrix"],
            generated=[],
            was_associated_with=["agent:expert_naseem"],
            wet_lab={
                "protocol_ref": "ent:r1_protocol_docx",
                "protocol_version": "v10 (protocol dated 2026-02-07)",
                "operator": "agent:expert_naseem",
                "plate_format": "96-DEEP-well plates (A-H x 1-12), Hamilton Vantage liquid handling",
                "n_plates": 3,
                "inoculum_description": (
                    "Overnight preculture of M. extorquens AM1 dmxaF in 50 mL MP minimal medium "
                    "supplemented with succinate, 30 C, 200 rpm shaking. The protocol notes 50 mL "
                    "was insufficient and recommends 100 mL going forward, and self-flags a "
                    "missing wash step to remove residual succinate carryover."
                ),
                # The three conditions gap:r1_wet_lab_conditions existed for. All were
                # absent from the protocol and are recorded here from the operator's
                # direct answers, 2026-08-03 (docs/EXPERIMENTALIST_QS_RESOLVED.md SS0,
                # SS0a). Without these the round-1 cultivation could not be repeated from
                # this manifest, and growth values could not be normalised to a starting
                # biomass.
                "inoculation_od": 0.1,           # C1: "starting inocculation OD is 0.1"
                "incubation_temperature_c": 30.0,  # operator: "CATCH: 30C shaking incubator"
                "incubation_shaking_rpm": 200.0,  # A1: "200 rpm shaking of the plates"
                "incubation_duration_hours": 46.0,
                "instruments": ["agent:plate_reader_r1", "agent:hamilton_vantage"],
                "deviations": [
                    {
                        "deviation_id": "dev:r1_volume_math_unreconciled",
                        "description": (
                            "The protocol's own review flags unreconciled volume arithmetic: "
                            "final volume is stated as 1 mL per well, but also as 975 uL split "
                            "into 2 x 487.5 uL, plus 25 uL inoculum."
                        ),
                        "impact": "Per-well working volume is uncertain by ~2.5%.",
                        "remediation": "Reconcile and restate the volume in the round-3 protocol.",
                        "severity": "MINOR",
                    },
                    {
                        "deviation_id": "dev:r1_cell_clumping",
                        "description": (
                            "Cell clumping and settling were observed and recorded in the "
                            "protocol's self-review; no surfactant or resuspension step was used."
                        ),
                        "impact": (
                            "Adds variance to OD600 reads and may bias them low where cells "
                            "settled out of the light path."
                        ),
                        "remediation": (
                            "Protocol proposes 0.01% Tween-20, intermittent shaking, or "
                            "resuspension by pipetting before reads."
                        ),
                        "severity": "MAJOR",
                    },
                ],
            },
            parameters=[
                {"name": "timepoint_t1", "value": "17", "unit": "hours post-inoculation",
                 "source": "protocol section 6 (Experimental Timeline)"},
                {"name": "timepoint_t2", "value": "30", "unit": "hours post-inoculation",
                 "source": "protocol section 6"},
                {"name": "timepoint_t3", "value": "46", "unit": "hours post-inoculation",
                 "source": "protocol section 6"},
                {"name": "measurements_per_timepoint", "value": "OD600 + Arsenazo III",
                 "source": "protocol section 6"},
                {"name": "well_working_volume", "value": "1", "unit": "mL",
                 "source": "protocol header", "note": "see dev:r1_volume_math_unreconciled"},
                {"name": "preculture_temperature", "value": "30", "unit": "C",
                 "source": "protocol section 4 (Inoculum Preparation)",
                 "note": "PRECULTURE only - plate incubation temperature is not stated anywhere"},
                {"name": "preculture_shaking", "value": "200", "unit": "rpm",
                 "source": "protocol section 4",
                 "note": "PRECULTURE only - plate shaking is not stated anywhere"},
            ],
            nondeterminism={
                "kind": "PHYSICAL_PROCESS",
                "description": (
                    "Biological and pipetting variation. Re-running produces a new experiment, "
                    "not a reproduction: replicate CV is the scale of expected variation."
                ),
                "verification_strategy": (
                    "Replicate structure (4 reps/condition) and in-design ctrl_media wells make "
                    "run-to-run variation measurable from the data itself; control statistics are "
                    "reported alongside every analysis."
                ),
                "frozen_outputs": [],
                "downstream_determinism_restored": True,
                "expected_variation": "Within-condition replicate CV as reported in control_statistics.",
            },
        )
    )
    A(
        activity(
            "act:r1_measurement",
            "Round-1 measurement: OD600 growth and arsenazo III Nd",
            "MEASUREMENT",
            "PHYSICAL_EXECUTION",
            dbtl_phase="TEST",
            # The phrases come from the declaration, so each wavelength carries its
            # evidence and a bench answer reaches this record by itself (#2132).
            description=measurement_description(r1_registry),
            used=[],
            generated=["ent:r1_raw_workbook", "ent:r1_nd_workbook"],
            was_associated_with=["agent:expert_naseem", "agent:plate_reader_r1"],
            nondeterminism={
                "kind": "PHYSICAL_PROCESS",
                "description": "Instrument readout of a physical plate; not re-executable in silico.",
                "verification_strategy": (
                    "Raw workbooks are retained and checksummed, so every downstream number can "
                    "be traced back to the workbook it came from. The round-1 workbooks are "
                    "hand-assembled, not instrument exports, and record no wavelength setting "
                    "(mod:r1_od600; #2131)."
                ),
                "frozen_outputs": ["ent:r1_raw_workbook", "ent:r1_nd_workbook"],
                "downstream_determinism_restored": True,
            },
        )
    )

    # --- TEST: sheet extraction + the label correction --------------------
    for idx in (1, 2, 3):
        E(
            entity(
                f"ent:r1_plate{idx}_incorrect",
                f"Round-1 growth plate {idx} (dated archive; label-error premise refuted)",
                "PROCESSED_DATA",
                path=f"{R1_GROWTH}/plate{idx}_INCORRECT_LABELS_20260223_122500.tsv",
                generated_by="act:r1_sheet_extraction",
                derived_from=["ent:r1_raw_workbook"],
                superseded=True,
                superseded_by=f"ent:r1_plate{idx}",
                retention_tier="ARCHIVAL",
                description="Archive of the original plate sheet; byte-identical to the authoritative current TSV.",
            )
        )
    A(
        activity(
            "act:r1_sheet_extraction",
            "Extract plate sheets from the round-1 workbooks",
            "DATA_ADAPTATION",
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="TEST",
            description=(
                "CORRECTED 2026-08-10 (#412): the previous replay extracted plate{N}.tsv "
                "into the data directory — paths that TODAY hold the authoritative "
                "files — while expecting the datestamped INCORRECT_LABELS archives, "
                "which the command never writes; its VERIFIED stamp was the harness's "
                "vacuous pass. The replay now extracts to a scratch directory and "
                "copies onto the recorded archive paths, so the guard sees them "
                "written. Class moved DETERMINISTIC -> TOLERANCE_REPRODUCIBLE with "
                "NUMERIC comparison: extraction is value-deterministic, but float "
                "SERIALIZATION drifted since February (today's pandas emits 17 "
                "significant digits where the archives carry 16 — values equal to "
                "~1e-16), so bytes differ across environments while numbers do not."
            ),
            used=["ent:r1_raw_workbook"],
            generated=[f"ent:r1_plate{i}_incorrect" for i in (1, 2, 3)],
            was_associated_with=["agent:mga"],
            replay=replay(
                'T=$(mktemp -d) && uv run python scripts/extract_plate_sheets_to_tsv.py '
                f"{R1_GROWTH}/BER_CMM_results_v1.xlsx $T"
                + "".join(
                    f' && cp "$T/plate{i}.tsv" '
                    f'"{R1_GROWTH}/plate{i}_INCORRECT_LABELS_20260223_122500.tsv"'
                    for i in (1, 2, 3)
                )
                + ' && rm -rf "$T"',
                "env:mga_round1_2026_02",
                expected_outputs=[f"ent:r1_plate{i}_incorrect" for i in (1, 2, 3)],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-09,
                absolute_tolerance=1e-12,
            ),
            status="SUPERSEDED",
        )
    )

    for idx in (1, 2, 3):
        E(
            entity(
                f"ent:r1_plate{idx}",
                f"Round-1 growth plate {idx} (authoritative labels)",
                "PROCESSED_DATA",
                path=f"{R1_GROWTH}/plate{idx}.tsv",
                generated_by="act:r1_label_correction",
                derived_from=[f"ent:r1_plate{idx}_incorrect"],
                frozen=True,
                freeze_rationale=(
                    "Retained after the label-adjudication decision was reversed; pinned so "
                    "analysis is reproducible from a fixed input."
                ),
                retention_tier="ARCHIVAL",
                measurement_modality="mod:r1_od600",
            )
        )
    E(
        entity(
            "ent:r1_label_mismatch_report",
            "Plate-vs-protocol mismatch report",
            "REPORT",
            path=f"{R1_GROWTH}/PLATE_PROTOCOL_COMPARISON_REPORT.md",
            generated_by="act:r1_label_correction",
            frozen=True,
            freeze_rationale="Documents the mismatch that led to the subsequently refuted label-error claim.",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_label_correction",
            "Round-1 label adjudication (subsequently reversed)",
            "DATA_CORRECTION",
            "HUMAN_JUDGEMENT",
            dbtl_phase="TEST",
            description=(
                "A mismatch with a generated protocol prompted a label-remapping decision. "
                "The operator refuted its premise: the protocol was never executed. The "
                "retained current plates and dated archives have identical bytes."
            ),
            started_at="2026-02-23T12:25:00",
            status="SUPERSEDED",
            used=[f"ent:r1_plate{i}_incorrect" for i in (1, 2, 3)] + ["ent:r1_pipetting_protocol"],
            generated=[f"ent:r1_plate{i}" for i in (1, 2, 3)] + ["ent:r1_label_mismatch_report"],
            was_associated_with=["agent:analyst", "agent:mga"],
            nondeterminism={
                "kind": "HUMAN_DECISION",
                "description": (
                    "Deciding which mapping was correct required judgement about what the lab "
                    "actually executed; the detection script reports mismatches but does not "
                    "determine which side is authoritative."
                ),
                "verification_strategy": (
                    "The mismatch report enumerates every affected well, and both pre- and "
                    "post-correction files are retained and checksummed, so the correction is "
                    "diffable cell-by-cell."
                ),
                "frozen_outputs": [f"ent:r1_plate{i}" for i in (1, 2, 3)]
                + ["ent:r1_label_mismatch_report"],
                "downstream_determinism_restored": True,
                "human_decision": {
                    "decision": (
                        "REVERSED 2026-07-27 by the wet-lab operator; recorded here because a "
                        "decision that was acted on and later refuted is provenance, and "
                        "deleting it would leave the corrected files unexplained. AS TAKEN "
                        "(2026-02-23, by agent:analyst): treat the pipetting protocol as "
                        "authoritative and remap plate labels to match. AS REVERSED: the "
                        "premise was wrong. The operator states 'discard pipetting protocol "
                        "that was suggested by claude. I used the concentration designs and "
                        "built my own hamilton vantage files' - so pipetting_protocol_v10.tsv "
                        "never drove the liquid handling and cannot be authoritative about it. "
                        "plate{1,2,3}.tsv, which carries the OD600 measurements, is "
                        "authoritative; see the README beside those files and "
                        "gap:r1_factor_identity_unresolved. NOTE the analyses were run on "
                        "plate{1,2,3}.tsv throughout, so no scientific output depends on the "
                        "reversed decision - what was wrong was the record, not the numbers."
                    ),
                    "rationale": (
                        "AS TAKEN: the protocol was believed to drive the physical liquid "
                        "handling, with sheet labels transcribed afterwards. That belief is "
                        "what the operator's answer refutes."
                    ),
                    "alternatives_considered": [
                        "Treat sheet labels as authoritative",
                        "Discard the affected plates",
                    ],
                    "decided_by": "agent:analyst",
                    "review_status": "REVIEWED_REJECTED",
                    "evidence_refs": ["ent:r1_label_mismatch_report"],
                },
            },
        )
    )

    # --- LEARN -----------------------------------------------------------
    E(
        entity(
            "ent:r1_analysis_manifest",
            "Round-1 absolute analysis output manifest",
            "MANIFEST",
            path=f"{R1_OUT}/analysis_manifest.yaml",
            generated_by="act:r1_analysis",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_input_checksums",
            "Round-1 analysis input checksums",
            "MANIFEST",
            path=f"{R1_OUT}/input_data_checksums.json",
            generated_by="act:r1_analysis",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_replicate_statistics",
            "Round-1 replicate statistics (absolute)",
            "STATISTIC",
            path=f"{R1_OUT}/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv",
            generated_by="act:r1_analysis",
            derived_from=[f"ent:r1_plate{i}" for i in (1, 2, 3)],
            retention_tier="EPHEMERAL",
            description=(
                "Regenerable from pinned plate files; cleaned from the working tree under the "
                "artifact retention policy."
            ),
        )
    )
    A(
        activity(
            "act:r1_analysis",
            "Round-1 replicate statistics and visualisation (absolute mode)",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            used=[f"ent:r1_plate{i}" for i in (1, 2, 3)],
            generated=[
                "ent:r1_analysis_manifest",
                "ent:r1_input_checksums",
                "ent:r1_replicate_statistics",
            ],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"just analyze-experimental-absolute {R1_GROWTH}",
                "env:mga_round1_2026_02",
                expected_outputs=["ent:r1_replicate_statistics"],
            ),
        )
    )

    # #576: the round-1 Nd (asezuran) replicate statistics were never registered as an
    # entity, so ent:r1_pareto_frontier's derived_from listed only its growth input — a
    # two-objective (OD600 x Nd) frontier with a one-objective provenance record. The
    # artifact's own header (Nd_uM_t1/t2/t3_*, Replicate_count_Nd_uM) disproves the old
    # single-input claim. Canary-verified (2026-08-19): analyze_plate_replicates.py
    # --mode absolute against R1_ND, then postprocess_measurement_data.py (renaming the
    # generic OD600_* placeholder columns to Nd_uM_* per the .measurement_type marker),
    # reproduces this file BYTEWISE (sha256 c52734ea...).
    E(
        entity(
            "ent:r1_nd_statistics",
            "Round-1 Nd (asezuran) replicate statistics (absolute)",
            "STATISTIC",
            path=f"{R1_ND_OUT}/v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv",
            generated_by="act:r1_nd_analysis",
            derived_from=["ent:r1_nd_workbook"],
            retention_tier="EPHEMERAL",
            description=(
                "Regenerable from the pinned Nd workbook; cleaned from the working tree "
                "under the artifact retention policy."
            ),
        )
    )
    A(
        activity(
            "act:r1_nd_analysis",
            "Round-1 Nd replicate statistics and visualisation (absolute mode)",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Mirrors act:r1_analysis for the Nd (asezuran) assay: replicate "
                "statistics from the raw workbook, then column-renamed from the generic "
                "OD600_* placeholder to Nd_uM_* via the .measurement_type marker "
                "(postprocess_measurement_data.py) — the same rename step round 2's Nd "
                "pipeline uses."
            ),
            used=["ent:r1_nd_workbook"],
            generated=["ent:r1_nd_statistics"],
            was_associated_with=["agent:mga"],
            replay=replay(
                # No --output-dir (matching act:r1_analysis's own convention): omitting
                # it lets the script auto-derive outputs/{data_dir.name}_experimental_
                # analysis_{mode}/ == R1_ND_OUT, the REAL registered path, rather than a
                # scratch dir the replay harness's mtime-based check could never see.
                # ent:r1_nd_statistics is EPHEMERAL/regenerable, not frozen, so
                # overwriting it in place with a byte-identical copy is safe.
                f"uv run python scripts/analyze_plate_replicates.py {R1_ND} --mode absolute "
                f"&& uv run python scripts/postprocess_measurement_data.py {R1_ND} {R1_ND_OUT}",
                "env:mga_round1_2026_02",
                expected_outputs=["ent:r1_nd_statistics"],
                comparison_method="BYTEWISE",
            ),
        )
    )

    # #588: act:r1_v14_recommendation's used= named ent:r1_sobol/ent:r1_bo_suggestions -
    # the GROWTH directory's optimization outputs (act:r1_optimization, below) - but its own
    # verified, bytewise-reproducible replay reads scripts/recommend_v14_design.py against
    # the ASEZURAN directory instead. Confirmed these are different files with different
    # content: the growth Sobol table has real signal (ST 0.21-0.52, #585); the asezuran one
    # is the degenerate all-zero table #176/#585/#586 document, and the two BO suggestion
    # files differ in both column names (OD600_predicted/std vs Nd_uM_predicted/std) and
    # every suggested-condition row. Registers the actual files read, mirroring
    # act:r1_optimization/ent:r1_sobol/ent:r1_bo_suggestions for the asezuran arm.
    E(
        entity(
            "ent:r1_nd_sobol",
            "Round-1 Nd (asezuran) Sobol sensitivity indices",
            "STATISTIC",
            path=f"{R1_ND_OUT}/optimization/sensitivity_sobol_absolute.csv",
            generated_by="act:r1_nd_optimization",
            derived_from=["ent:r1_nd_statistics"],
            frozen=True,
            freeze_rationale=(
                "What act:r1_v14_recommendation actually read, not ent:r1_sobol. CONTENT "
                "CHANGED 2026-08-27 (#638), recorded here 2026-09-10 (#754): this rationale "
                "used to describe the February file -- measurement column reading OD600 "
                "(gap:od600_is_a_placeholder_name) and every S1/ST exactly 0.0, a degenerate "
                "table (#176). #638's `optimization-report-asezuran` recipe regenerated the "
                "directory: the measurement column now reads Nd_uM, the six factors carry "
                "S1/ST ~1e-8, and a SEVENTH row is the response itself, max_Nd_uM_absolute, "
                "at ST~1.0 -- the response-as-factor leak #643 fixed in the producer on "
                "2026-09-01, so this file is the pre-#643 output and is degenerate in a new "
                "way. It was frozen in the manifest but absent from frozen_baseline.json, "
                "which is how the overwrite of a frozen artifact went unnoticed for two "
                "weeks and why act:r1_v14_recommendation can no longer replay. No claim "
                "cites this file. It is now in the baseline as the record of what exists. "
                "REGENERATION ATTEMPTED AND REFUSED 2026-09-10 (#762): `just "
                "optimization-report-asezuran` with the #643-clean producer computed S1 and "
                "ST EXACTLY 0.0 for all six factors, and the #176 guard "
                "(assert_sensitivity_is_not_degenerate) refused to write them -- 'a failed "
                "surrogate fit, not a null result'. So the February 2026 all-zero table was "
                "this pipeline's honest output on this data; the 'real, varied values' of "
                "2026-08-27 were entirely the response leaking in as a factor; and this "
                "pipeline AS CONFIGURED cannot produce a non-degenerate Nd Sobol table. The "
                "mechanism, measured: the response varies (68 unique values, sd 7.3) but the "
                "producer's isotropic-RBF GP fits length_scale~0.022 with R2(train)=1.0 -- it "
                "memorises the 69 design points and is constant between them, so the Sobol "
                "sample sees no variance. A surrogate failure under this kernel, not proof "
                "the factors carry no Nd information (#770). The directory was restored "
                "byte-for-byte from its pre-attempt backup. This file stays frozen as the "
                "record of what exists."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_nd_bo_suggestions",
            "Round-1 Nd (asezuran) Bayesian-optimisation next experiments",
            "RECOMMENDATION",
            path=f"{R1_ND_OUT}/optimization/next_experiments_bayesian_absolute.csv",
            generated_by="act:r1_nd_optimization",
            derived_from=["ent:r1_nd_statistics"],
            frozen=True,
            freeze_rationale=(
                "Predicts Nd_uM (columns Nd_uM_predicted/Nd_uM_std), not OD600 - a different "
                "acquisition target and a different set of suggested conditions than "
                "ent:r1_bo_suggestions' OD600_predicted/OD600_std. This is what "
                "act:r1_v14_recommendation actually read. CONTENT CHANGED 2026-08-27 (#638), "
                "recorded 2026-09-10 (#754): regenerated with its sibling ent:r1_nd_sobol; "
                "like it, this is the pre-#643 output, and the response max_Nd_uM_absolute "
                "appears as an INPUT column of every suggested experiment (fixed at "
                "32.98 uM, i.e. the response predicting itself). Frozen in the manifest but "
                "not in frozen_baseline.json until now. The 2026-09-10 regeneration attempt "
                "(#762) DID produce a clean BO table with the response column gone before "
                "the Sobol step refused; it was not kept, because a directory holding a "
                "2026-09-10 BO file beside a 2026-08-27 Sobol file would be a third, mixed "
                "generation. The clean file is reproducible from the recipe whenever the "
                "Sobol refusal is resolved or bypassed on purpose."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_nd_optimization",
            "Round-1 Nd (asezuran) sensitivity analysis and Bayesian optimisation",
            "OPTIMIZATION",
            "NONDETERMINISTIC_COMPUTATIONAL",
            dbtl_phase="LEARN",
            description=(
                "Mirrors act:r1_optimization for the Nd (asezuran) assay: same script "
                "(generate_optimization_report.py) and the same UNSEEDED_STOCHASTIC Sobol "
                "sampling, run against the asezuran replicate statistics instead of the "
                "growth ones. This is the run act:r1_v14_recommendation actually consumed - "
                "not act:r1_optimization, whose outputs live in a sibling directory under "
                "the same generic filenames (#588)."
            ),
            used=["ent:r1_nd_statistics"],
            generated=["ent:r1_nd_sobol", "ent:r1_nd_bo_suggestions"],
            was_associated_with=["agent:mga"],
            nondeterminism={
                "kind": "UNSEEDED_STOCHASTIC",
                "description": (
                    "SALib Sobol sampling (sensitivity grid, BO candidate pool) is "
                    "scrambled without a seed in generate_optimization_report.py; "
                    "re-running produces different sensitivity indices and different "
                    "suggested experiments — matching act:r1_optimization's own "
                    "characterization of the identical script."
                ),
                "verification_strategy": (
                    "Qualitative audit: rerun generate_optimization_report.py and compare "
                    "the ingredient set and shape of the sensitivity table. #585's "
                    "counterfactual ran the SAME script against the sibling growth "
                    "directory and got REAL signal (ST 0.21-0.52) instead of all-zero — "
                    "confirming the degeneracy here is about this arm's data, not a script "
                    "bug that would also need explaining on the growth side. CONFIRMED AGAIN "
                    "2026-09-10 (#762): re-run with the #643-clean producer, the Sobol step "
                    "computed exact zeros for all six factors and the #176 guard refused to "
                    "write them (DegenerateSensitivityError). The 2026-08-27 generation's "
                    "apparent signal was the response leaking in as a seventh factor, not "
                    "data; the frozen files are that leaked generation and are recorded as "
                    "such, since the pipeline as configured cannot produce a replacement. "
                    "'About this arm's data' should be read as 'about this response under "
                    "this kernel': the response varies, but the unregularised RBF collapses "
                    "to a memorising interpolant on it (length_scale~0.022, R2(train)=1.0, "
                    "constant between points) -- a surrogate failure, #770. DECIDED 2026-09-11 "
                    "(#770, act:r1_nd_surrogate_refit): three kernel families refit beside this "
                    "run -- the producer's, an isotropic RBF with a length-scale floor and a "
                    "noise term, and its ARD form -- and none has held-out skill (leave-one-"
                    "condition-out R2 -0.03, -0.03, -0.20 against a null of -0.03; folds fitted with "
                    "the reported fit's restarts, #803). The arm is "
                    "not worth a surrogate; the six-factor refit's producer diagnostic "
                    "has zero indices from the memorising kernel. The frozen August "
                    "seven-row response-as-factor table is a distinct artifact and "
                    "remains unchanged."
                ),
                "frozen_outputs": ["ent:r1_nd_sobol", "ent:r1_nd_bo_suggestions"],
                "downstream_determinism_restored": True,
            },
        )
    )

    # ---------------------------------------------------------------------
    # #770: the six-factor zero diagnostic is a surrogate failure, distinct from the
    # frozen August response-as-factor table. Computed ALONGSIDE (hard
    # constraint): three kernels refit on six designed factors and the Nd response, with the
    # held-out skill the producer never measured, so the decision that this arm is not
    # worth a surrogate rests on numbers in the record, not on a review comment.
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r1_nd_surrogate_comparison",
            "Round-1 Nd surrogate refit: three kernels, held-out skill, flatness, Sobol (#770)",
            "STATISTIC",
            path="outputs/round1_nd_surrogate_refit/surrogate_comparison.csv",
            generated_by="act:r1_nd_surrogate_refit",
            derived_from=["ent:r1_nd_statistics"],
            retention_tier="ARCHIVAL",
            description=(
                "One row per arm on max_Nd_uM_absolute over the six factors (n=69): producer "
                "kernel R2(train) 1.000 / LOO R2 -0.030 / spread over the box 4e-16 / Sobol "
                "degenerate; isotropic RBF with length-scale floor 0.1 + WhiteKernel 0.471 / "
                "-0.030 / 4e-5 (flat surrogate); ARD form 1.000 / -0.197 / 4.5 (non-degenerate "
                "but predicts worse than the mean). No arm has held-out skill; the null LOO "
                "R2 at n=69 is -0.030. Sibling sobol_<arm>.csv tables are written for the "
                "record; the flat arm's indices are numerical noise."
            ),
        )
    )
    A(
        activity(
            "act:r1_nd_surrogate_refit",
            "Refit the round-1 Nd surrogate under kernels that cannot memorise, beside the frozen run (#770)",
            "STATISTICAL_ANALYSIS",
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="LEARN",
            description=(
                "scripts/refit_r1_nd_surrogate.py: the producer's isotropic RBF (bounds "
                "1e-2..1e2, no noise), an isotropic RBF with a 0.1 length-scale floor plus a "
                "WhiteKernel, and the ARD form of the latter, each fitted to the same Nd "
                "statistics and response as act:r1_nd_optimization, selecting the six "
                "designed factors explicitly and excluding the response from X, with the same "
                "random_state; leave-one-condition-out R2, prediction spread at the design "
                "points and over 2000 random box points, and seeded Sobol S1/ST with the #176 "
                "degeneracy check reported as a column. Outcome: no held-out skill under any "
                "arm; decision recorded in docs/ROUND1_ND_SURROGATE_REFIT.md."
            ),
            used=["ent:r1_nd_statistics"],
            generated=["ent:r1_nd_surrogate_comparison"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "response", "value": "max_Nd_uM_absolute", "source": "refit_r1_nd_surrogate.py --response"},
                {"name": "arms", "value": "producer, noise_floor, noise_floor_ard", "source": "refit_r1_nd_surrogate.py kernels()"},
                {"name": "random_state", "value": "42", "source": "refit_r1_nd_surrogate.py SEED (the producer's)"},
                {"name": "skill_estimator", "value": "leave-one-condition-out R2", "source": "refit_r1_nd_surrogate.py"},
            ],
            replay=replay(
                "uv run python scripts/refit_r1_nd_surrogate.py --output-dir outputs/round1_nd_surrogate_refit",
                "env:mga_current_2026_07",
                seeds=[{"name": "random_state", "value": 42, "scope": "sklearn GP restarts, SALib sample and analyze, box sampling",
                        "note": "np.random.seed(42) before sobol.analyze because SALib 1.5.2's seed= does not seed its bootstrap."}],
                expected_outputs=["ent:r1_nd_surrogate_comparison"],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-4,
                absolute_tolerance=1e-6,
                obstacles=[
                    "GP hyper-parameter optimisation is seeded but runs L-BFGS-B; the last digits "
                    "of the fitted kernel and of LOO R2 depend on the BLAS build. The fitted_kernel "
                    "column is text and is not compared; the numeric columns are, to tolerance.",
                ],
            ),
        )
    )

    E(
        entity(
            "ent:r1_pareto_frontier",
            "Round-1 OD600 x Nd Pareto frontier",
            "STATISTIC",
            path=f"{R1_OUT}/response_surfaces/pareto_frontier_absolute.csv",
            generated_by="act:r1_response_surfaces",
            derived_from=["ent:r1_replicate_statistics", "ent:r1_nd_statistics"],
            retention_tier="ARCHIVAL",
            frozen=True,
        )
    )
    E(
        entity(
            "ent:r1_gp_models",
            "Round-1 fitted Gaussian-process models",
            "MODEL",
            path=f"{R1_OUT}/response_surfaces/gp_models_absolute.pkl",
            generated_by="act:r1_response_surfaces",
            derived_from=["ent:r1_replicate_statistics"],
            # ARCHIVAL, not TEMPORARY (#428/3): a frozen boundary output whose
            # retention tier licenses the cleanup policy to delete it would
            # leave the freeze guarantee dangling.
            retention_tier="ARCHIVAL",
            frozen=True,
        )
    )
    A(
        activity(
            "act:r1_response_surfaces",
            "Fit round-1 GP response surfaces and Pareto frontier",
            "MODELING",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Gaussian-process regression per measurement (seeded random_state=42), "
                "followed by non-dominated sorting over the predicted joint surface. "
                "RECLASSIFIED 2026-08-19 (#576): an external audit re-tested the "
                "'inputs superseded, cannot regenerate' diagnosis of 2026-08-10 (#412) "
                "and REFUTED it. Both inputs are present and pinned today; the "
                "2026-08-10 diagnosis paired the round-1 growth stats with the WRONG "
                "Nd file (round-2's, not round-1's asezuran stats) and reported the "
                "resulting nonsense (Nd_uM_t2_std 0.47 recorded vs 52.3 'reproduced') "
                "as evidence of irreproducibility. The recorded artifact regenerates "
                "BYTEWISE from the correct pair of inputs. The genuine defect was a "
                "second, separate one: the response-column auto-fallback in "
                "analyze_response_surfaces.py tries t2 before t3, and round-1 stats "
                "carry BOTH — an un-pinned replay silently reproduces a DIFFERENT "
                "(6-condition, t2-based) frontier. Fixed by adding an explicit "
                "--endpoint flag (#576); this ReplaySpec pins --endpoint t3. See "
                "gap:r1_pareto_inputs_superseded (CLOSED)."
            ),
            used=["ent:r1_replicate_statistics", "ent:r1_nd_statistics"],
            generated=["ent:r1_pareto_frontier", "ent:r1_gp_models"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/analyze_response_surfaces.py {R1_OUT} "
                "--mode absolute --measurements OD600 Nd_uM "
                "--objectives OD600:maximize Nd_uM:minimize --endpoint t3 "
                "--measurement-files "
                f"OD600:{R1_OUT}/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv "
                f"Nd_uM:{R1_ND_OUT}/v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv",
                "env:mga_round1_2026_02",
                expected_outputs=["ent:r1_pareto_frontier"],
                comparison_method="BYTEWISE",
                obstacles=[
                    "--endpoint t3 is REQUIRED: the default t2>t3>max_ auto-fallback "
                    "silently picks t2 (round-1 stats carry both) and reproduces a "
                    "different, 6-condition frontier instead of the pinned 7-condition "
                    "one (#576).",
                ],
            ),
        )
    )

    E(
        entity(
            "ent:r1_sobol",
            "Round-1 Sobol sensitivity indices",
            "STATISTIC",
            path=f"{R1_OUT}/optimization/sensitivity_sobol_absolute.csv",
            generated_by="act:r1_optimization",
            frozen=True,
            derived_from=["ent:r1_gp_models"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_bo_suggestions",
            "Round-1 Bayesian-optimisation next experiments",
            "RECOMMENDATION",
            path=f"{R1_OUT}/optimization/next_experiments_bayesian_absolute.csv",
            generated_by="act:r1_optimization",
            frozen=True,
            derived_from=["ent:r1_gp_models"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_optimization_report",
            "Round-1 optimisation report",
            "REPORT",
            path=f"{R1_OUT}/optimization/OPTIMIZATION_REPORT_absolute.md",
            generated_by="act:r1_optimization",
            frozen=True,
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_optimization",
            "Round-1 sensitivity analysis and Bayesian optimisation",
            "OPTIMIZATION",
            "NONDETERMINISTIC_COMPUTATIONAL",
            dbtl_phase="LEARN",
            description=(
                "Sobol variance decomposition and expected-improvement acquisition "
                "over the fitted GPs. RECLASSIFIED 2026-08-08/10 (#412): the previous "
                "record was wrong on three axes. (1) The recorded command "
                "(analyze_response_surfaces.py without --measurements) does not write "
                "optimization/*.csv at all — those come from "
                "generate_optimization_report.py — so the replay verified untouched "
                "files vacuously. (2) The SEEDED_STOCHASTIC class and its "
                "'sobol_sequence seed 0' record were unsupported: the true producer "
                "seeds only the GP (random_state=42) while SALib's Sobol sampling is "
                "scrambled UNSEEDED — two fresh runs differ from each other "
                "(demonstrated 2026-08-10; BO suggestion rows differ in kind, Sobol "
                "indices by up to 62% relative). (3) Outputs are therefore FROZEN as "
                "the historical record rather than carrying a fabricated seed."
            ),
            used=["ent:r1_gp_models", "ent:r1_replicate_statistics"],
            generated=["ent:r1_sobol", "ent:r1_bo_suggestions", "ent:r1_optimization_report"],
            was_associated_with=["agent:mga"],
            nondeterminism={
                "kind": "UNSEEDED_STOCHASTIC",
                "description": (
                    "SALib Sobol sampling (sensitivity grid, BO candidate pool) is "
                    "scrambled without a seed in generate_optimization_report.py; "
                    "re-running produces different sensitivity indices and different "
                    "suggested experiments."
                ),
                "verification_strategy": (
                    "Qualitative audit: rerun generate_optimization_report.py and "
                    "compare the ingredient RANKING of Sobol indices and the factor "
                    "ranges of suggested experiments — the shapes and keys of the "
                    "sensitivity table are stable across runs even though values move."
                ),
                "frozen_outputs": ["ent:r1_sobol", "ent:r1_bo_suggestions",
                                   "ent:r1_optimization_report"],
                "downstream_determinism_restored": True,
            },
        )
    )

    E(
        entity(
            "ent:r1_growth_improvement",
            "Round-1 growth improvement over baseline",
            "STATISTIC",
            path="outputs/plate_designs_v10_maxprooptblock_long__results_growth_improvement/"
            "growth_improvement_analysis.tsv",
            generated_by="act:r1_growth_improvement",
            derived_from=["ent:r1_replicate_statistics"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_growth_improvement",
            "Quantify round-1 growth improvement over the control baseline",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            used=["ent:r1_replicate_statistics"],
            generated=["ent:r1_growth_improvement"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/calculate_growth_improvement.py",
                "env:mga_round1_2026_02",
                expected_outputs=["ent:r1_growth_improvement"],
            ),
        )
    )

    # --- LEARN: next-round recommendations --------------------------------
    E(
        entity(
            "ent:r1_v14_recommendations",
            "v14 optimisation-driven factor recommendations",
            "RECOMMENDATION",
            path="outputs/recommendations/recommendations_v14.yaml",
            generated_by="act:r1_v14_recommendation",
            # #577: NOT ent:r1_pareto_frontier. The script's own contemporaneous record
            # (v14_generation_provenance.json's data_sources) names exactly one input
            # directory - the Nd/asezuran optimization dir - which holds no Pareto
            # artifact; recommend_v14_design.py's loader silently skips the (absent)
            # pareto_experimental_*/pareto_predicted_*.csv it looks for. Verified by
            # replay: re-running against the real named input reproduces
            # v14_factor_recommendations.csv BYTEWISE with no Pareto file present.
            # CORRECTED 2026-08-20 (#588): was ["ent:r1_sobol", "ent:r1_bo_suggestions"] -
            # the GROWTH directory's optimization outputs. The named input directory is
            # the asezuran one; ent:r1_nd_sobol/ent:r1_nd_bo_suggestions are what actually
            # lives there.
            derived_from=["ent:r1_nd_sobol", "ent:r1_nd_bo_suggestions"],
            frozen=True,
            # CORRECTED 2026-08-20 (#585): was "Encodes accepted human/agentic range
            # judgements" - false. repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8 and
            # proposed_ranges_v14.yaml's own plate_design_status ("NOT YET GENERATED")
            # independently establish this automated output was correctly never
            # executed; see ent:r1_v14_proposed_ranges for what actually was.
            freeze_rationale=(
                "Frozen as the historical record of the automated (never-executed) "
                "recommendation, not as an accepted judgement - see "
                "ent:r1_v14_proposed_ranges for the hand-derived design that v15 "
                "actually revises."
            ),
            retention_tier="ARCHIVAL",
            schema_ref="src/microgrowagents/schema/mp_plus_schema.yaml",
            schema_target_class="MPPlusRecommendationSet",
        )
    )
    # #585: the automated recommendation above was correctly never executed
    # (repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8) - proposed_ranges_v14.yaml's own
    # plate_design_status field says "NOT YET GENERATED". A separate, hand-derived
    # design - informed by real v10 results, v11's expand-downward recommendation and
    # literature (Lumpe et al. 2020 on PQQ-Nd precipitation) - is what v15 actually
    # revises (proposed_ranges_v15.yaml: "supersedes: v14", "traceable to v10
    # experimental data (non-asezuran replicate statistics)"; its own phosphate
    # sobol_ST: 0.326 matches the NON-degenerate growth table, not the 0.0 asezuran
    # one the automated step above read). That hand-derived file was never registered
    # at all until now, so ent:r1_v15_ranges.derived_from pointed at the wrong,
    # never-executed ancestor.
    E(
        entity(
            "ent:r1_v14_proposed_ranges",
            "v14 hand-derived proposed factor ranges",
            "RECOMMENDATION",
            path="outputs/recommendations/proposed_ranges_v14.yaml",
            generated_by="act:r1_v14_proposed_ranges",
            derived_from=["ent:r1_replicate_statistics"],
            frozen=True,
            freeze_rationale=(
                "Hand-derived design, informed by v10 experimental results and "
                "literature (not the automated, never-executed ent:r1_v14_recommendations) "
                "- this is what v15 actually revises."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_v14_proposed_ranges",
            "Hand-derive v14 concentration ranges from v10 results and literature",
            "RECOMMENDATION_GENERATION",
            "HUMAN_JUDGEMENT",
            dbtl_phase="LEARN",
            description=(
                "An analyst-authored design (proposed_ranges_v14.yaml), not the output of "
                "recommend_v14_design.py - it cites v10 experimental results, v11's "
                "expand-downward recommendation, a v13 range comparison, and Lumpe et al. "
                "2020 (doi:10.1002/chem.202002653) for the PQQ upper-bound reduction (PQQ "
                "forms 1:1 precipitating complexes with early lanthanides, confounding the "
                "arsenazo III Nd-depletion assay at high PQQ). Its own plate_design_status "
                "field ('NOT YET GENERATED') shows no plate was ever built from it directly - "
                "it was itself superseded by v15 before execution."
            ),
            used=["ent:r1_replicate_statistics"],
            generated=["ent:r1_v14_proposed_ranges"],
            was_associated_with=["agent:analyst"],
            nondeterminism={
                "kind": "HUMAN_DECISION",
                "description": (
                    "Range choices reflect analyst judgement over v10 boundary effects, the "
                    "v11 recommendation and literature constraints, not a formula."
                ),
                "verification_strategy": (
                    "Every stated range change is checkable against the v10 replicate "
                    "statistics (comparison_v10 fields) and the cited literature (PQQ "
                    "rationale)."
                ),
                "frozen_outputs": ["ent:r1_v14_proposed_ranges"],
                "downstream_determinism_restored": True,
                "human_decision": {
                    "decision": "Adopt v14 hand-derived ranges as the working design space.",
                    "rationale": (
                        "v10-scale ranges with targeted corrections (CoCl2/PQQ/succinate "
                        "bounds) and the PQQ ceiling reduced to avoid an Nd-precipitation "
                        "assay confound."
                    ),
                    "decided_by": "agent:analyst",
                    "review_status": "REVIEWED_MODIFIED",
                },
            },
            supersedes="act:r1_v14_recommendation",
            supersession_reason=(
                "act:r1_v14_recommendation's automated output was driven by a degenerately "
                "all-zero Sobol table read from the arsenazo/Nd optimization directory under "
                "the generic 'OD600' placeholder name (gap:od600_is_a_placeholder_name; #176; "
                "repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8) and was correctly never "
                "executed. This hand-derived design is what v15 actually revises."
            ),
        )
    )
    E(
        entity(
            "ent:r1_v14_table",
            "v14 factor recommendation table",
            "RECOMMENDATION",
            path="outputs/recommendations/v14_factor_recommendations.csv",
            generated_by="act:r1_v14_recommendation",
            frozen=True,
            freeze_rationale="Tabular form of the frozen v14 recommendations.",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_v14_provenance",
            "v14 recommendation script's own decision-log dump",
            "LOG",
            path="outputs/recommendations/v14_generation_provenance.json",
            # #577: was generated_by="act:r1_interpretation" - WRONG. This file is written
            # by recommend_v14_design.py's own generate_provenance_json() (a mechanical
            # json.dump of recommendation_set['metadata']['provenance']), i.e. by
            # act:r1_v14_recommendation, not by the separate LLM-authored interpretation
            # (ent:r1_interpretation_original_report). Confirmed by canary: re-running
            # the script writes this exact file (module timestamps aside).
            generated_by="act:r1_v14_recommendation",
            # NOT ent:r1_pareto_frontier: the file's own data_sources field names one
            # directory only, and that directory holds no Pareto artifact (#577). Its
            # 'rationale' text DOES say "based on Pareto frontier..." but that sentence is
            # a hardcoded string template in the script (recommend_v14_design.py:461-465),
            # emitted verbatim on every run regardless of input - not evidence of a read.
            # CORRECTED 2026-08-20 (#588): was ["ent:r1_sobol", "ent:r1_bo_suggestions"] -
            # the GROWTH directory's optimization outputs, not the asezuran ones this
            # activity actually read.
            derived_from=["ent:r1_nd_sobol", "ent:r1_nd_bo_suggestions"],
            frozen=True,
            freeze_rationale=(
                "The generating script's own decision-log dump: the adjustments made, their "
                "templated rationale text, and the alternatives considered. NOT the "
                "human/LLM interpretation itself - see ent:r1_interpretation_original_report."
            ),
            retention_tier="ARCHIVAL",
            schema_ref="src/microgrowagents/schema/mp_plus_schema.yaml",
            schema_target_class="ProvenanceMetadata",
        )
    )
    for entity_id, filename, label in (
        ("ent:r1_interpretation_report", "INTERPRETATION_REPORT.md", "Retained round-1 interpretation template"),
        ("ent:r1_interpretation_evidence", "INTERPRETATION_EVIDENCE.md", "Retained round-1 evidence template"),
    ):
        E(
            entity(
                entity_id, label, "REPORT",
                path=f"outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/{filename}",
                generated_by="act:r1_interpretation_template",
                derived_from=[],
                frozen=True,
                freeze_rationale="Retained template bytes; historical source/input versions are not fully established.",
                retention_tier="ARCHIVAL",
                description=(
                    "Recovered from Git in July 2026. This is not the original model output "
                    "recovered from the native February 13 session (#847). Preserve this path "
                    "and its checksum, including the original frozen #727 comparison target. "
                    "See ent:r1_interpretation_original_report and "
                    "ent:r1_interpretation_original_evidence for the distinct model outputs."
                ),
            )
        )
    # ---------------------------------------------------------------
    # v13 agentic run (2026-02-17). This consumed the KG and the embedding index
    # and produced the AnalogyReasoningAgent output the manuscript includes — and
    # it was absent from this manifest entirely until 2026-07-27. An earlier fix
    # attached the embedding index to act:r1_v14_recommendation as a proxy, which
    # named the wrong consumer.
    # ---------------------------------------------------------------
    E(
        entity(
            "ent:r1_v13_alternates",
            "AnalogyReasoningAgent alternate-ingredient recommendations (v13)",
            "RECOMMENDATION",
            path="data/designs/MP_plus/MP_plus_v13_agentic/recommendations_alternates_v13.tsv",
            generated_by="act:r1_v13_agentic",
            derived_from=["ent:r1_v13_embedding_index"],
            frozen=True,
            freeze_rationale=(
                "Output of an agentic run over a knowledge-graph embedding. Re-running would "
                "not reproduce it: the index it read was destroyed and regenerated, and the "
                "agent's own selection among near-threshold similarities is not deterministic."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_v13_decision_log",
            "v13 agentic decision log",
            "LOG",
            path="data/designs/MP_plus/MP_plus_v13_agentic/recommendations_v13_agentic.yaml",
            generated_by="act:r1_v13_agentic",
            frozen=True,
            freeze_rationale=(
                "The only record of which sources, skills and parameters the v13 run used. It "
                "is what let the embedding index be identified at all - it names the index path "
                "and its 208,811 record count."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_v13_agentic",
            "v13 agentic ingredient reasoning over the KG embedding",
            "RECOMMENDATION_GENERATION",
            "NONDETERMINISTIC_GENERATIVE",
            dbtl_phase="LEARN",
            description=(
                "AnalogyReasoningAgent, 5 invocations at similarity thresholds 0.70-0.898 over "
                "a 208,811-node CHEBI + mediadive embedding index, querying citrate, PQQ, "
                "cobalt, ammonium and methanol for chelator/cofactor analogs. Found EDTA at "
                "0.951 and PQQH2 at 0.898. This is the manuscript-included AnalogyReasoning "
                "contribution. The recovered native session of 2026-02-18 UTC records the "
                "dated model on its delegation and on its recommendations write "
                "(provenance/historical_recovery/2026-09-13.json, events v13_delegate and "
                "v13_recommendations_write), so the step names that model's agent, not the "
                "generic placeholder (#1823)."
            ),
            started_at="2026-02-17T23:41:58",
            used=[
                "ent:kg_microbe_0131",
                "ent:r1_v13_embedding_index",
                "ent:ingredient_properties",
            ],
            generated=["ent:r1_v13_alternates", "ent:r1_v13_decision_log"],
            was_associated_with=["agent:mga", MODEL_AGENT_ID],
            nondeterminism={
                "kind": "LLM_GENERATION",
                "description": (
                    "Embedding similarity is deterministic given a fixed index, but which "
                    "candidates the agent surfaces and how it phrases their rationale is not. "
                    "The index itself is a REGENERATED artifact - the original was destroyed - "
                    "so even the deterministic half rests on an equivalence argument rather "
                    "than on the original bytes."
                ),
                "verification_strategy": (
                    "The decision log names the index, its record count, the query nodes, the "
                    "similarity thresholds and the invocation count, so the search can be "
                    "re-run against the regenerated index and the reported similarities "
                    "checked. What cannot be verified is that the regenerated index is "
                    "byte-identical to the one used."
                ),
                "frozen_outputs": ["ent:r1_v13_alternates", "ent:r1_v13_decision_log"],
            },
        )
    )

    A(
        activity(
            "act:r1_v14_recommendation",
            "Derive v14 factor-range recommendations from round-1 optimisation",
            "RECOMMENDATION_GENERATION",
            # RECLASSIFIED 2026-09-10 (#754): DETERMINISTIC -> NONDETERMINISTIC_COMPUTATIONAL
            # with nondeterminism.kind INPUT_SUPERSEDED, the schema's own case for "the
            # recorded inputs were later reprocessed, so a deterministic code path cannot
            # be repeated against them". The replay below was VERIFIED bytewise on
            # 2026-08-19/20 (#577/#588). On 2026-08-27, #638 deliberately regenerated the
            # whole asezuran optimization directory (its new `just
            # optimization-report-asezuran` recipe, fixing the OD600 mislabel) -- and this
            # downstream output was never re-recorded. The February inputs are gone
            # (gitignored, overwritten; the only 2026-02-23 copies on disk are the GROWTH
            # directory's). The frozen outputs are the historical record of what was
            # recommended from inputs that no longer exist in that form; regenerating from
            # today's inputs would produce a DIFFERENT recommendation (measured: every
            # range moves, and the response itself appears as a seventh "factor" at ST=1.0
            # because the regenerated inputs predate #643's response-leak fix), so it is
            # not a reproduction and is not done.
            "NONDETERMINISTIC_COMPUTATIONAL",
            dbtl_phase="LEARN",
            description=(
                "recommend_v14_design.py converts Sobol, Bayesian-optimisation and "
                "boundary-effect signals (all from ONE named optimization directory) into "
                "six factor-range adjustments (CONTRACT, driven by Sobol ST) via a fixed "
                "threshold formula - NOT an agentic judgement. RECLASSIFIED 2026-08-19 "
                "(#577): was NONDETERMINISTIC_GENERATIVE/LLM_GENERATION, on the premise "
                "that 'the mapping from optimisation signals to specific numeric range "
                "adjustments is an agentic judgement, not a formula'. Verified false by "
                "replay: re-running the script against its named input reproduces "
                "v14_factor_recommendations.csv BYTEWISE, with no LLM call in the "
                "computation. It also previously claimed ent:r1_pareto_frontier as an "
                "input - the script's own contemporaneous record (its one data_sources "
                "entry) names no Pareto file, and none exists in the directory it names; "
                "the frontier lives elsewhere (in the growth analysis directory) and is "
                "never read here. CORRECTED 2026-08-20 (#585): this previously also said "
                "'A human DID review and accept the six adjustments afterward', citing "
                "claim:r1_expand_ranges - false. That acceptance describes "
                "ent:r1_v15_ranges (which genuinely tracks boundary effects and expands "
                "some bounds upward), not this activity's output, whose adjustment_type "
                "is CONTRACT (narrow) for all six factors with boundary_effect: NONE "
                "throughout. This automated output was correctly never executed - see "
                "ent:r1_v14_proposed_ranges and repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8. "
                "CORRECTED 2026-08-20 (#588): used= previously named ent:r1_sobol and "
                "ent:r1_bo_suggestions - the GROWTH directory's optimization outputs "
                "(act:r1_optimization). The named input directory is the asezuran one; "
                "ent:r1_nd_sobol/ent:r1_nd_bo_suggestions (act:r1_nd_optimization) are what "
                "actually lives there and what the verified replay read. INPUTS SUPERSEDED "
                "2026-08-27 (#754): #638 regenerated that directory after the 2026-08-19/20 "
                "bytewise verification; the code path is still deterministic, but the "
                "inputs it was verified against no longer exist, so this record is a frozen "
                "historical output rather than a replayable one."
            ),
            started_at="2026-02-23T14:41:39",
            used=["ent:r1_nd_sobol", "ent:r1_nd_bo_suggestions"],
            generated=["ent:r1_v14_recommendations", "ent:r1_v14_table", "ent:r1_v14_provenance"],
            was_associated_with=["agent:mga"],
            nondeterminism={
                "kind": "INPUT_SUPERSEDED",
                "description": (
                    "The script is a fixed threshold formula and was verified to reproduce "
                    "v14_factor_recommendations.csv BYTEWISE on 2026-08-19/20 against the "
                    "inputs then on disk. On 2026-08-27 (#638) the input directory was "
                    "regenerated in full and its February contents were overwritten; the "
                    "pinned checksums on ent:r1_nd_sobol / ent:r1_nd_bo_suggestions are those "
                    "of the 2026-08-27 generation, which is not what this activity consumed. "
                    "Re-running today yields a different table (all six ranges move; a "
                    "seventh row, the response max_Nd_uM_absolute, appears at ST=1.0 because "
                    "the regenerated inputs predate #643's response-leak fix)."
                ),
                "verification_strategy": (
                    "The frozen outputs are checkable against frozen_baseline.json and the "
                    "script's own v14_generation_provenance.json still names the one input "
                    "directory and record_count 6 (six factor rows -- consistent with the "
                    "February inputs, not the seven-row 2026-08-27 table). What cannot be "
                    "re-executed is the run against inputs that no longer exist; nothing "
                    "reported rests on this output (no claim cites it), which is why the "
                    "loss is recorded rather than worked around."
                ),
                "frozen_outputs": [
                    "ent:r1_v14_recommendations",
                    "ent:r1_v14_table",
                    "ent:r1_v14_provenance",
                ],
            },
        )
    )

    E(
        entity(
            "ent:r1_v15_ranges",
            "v15 proposed factor ranges",
            "RECOMMENDATION",
            path="outputs/recommendations/proposed_ranges_v15.yaml",
            generated_by="act:r1_v15_plan",
            # CORRECTED 2026-08-20 (#585): was ["ent:r1_v14_recommendations"] - the
            # automated, never-executed output. proposed_ranges_v15.yaml's own metadata
            # ("supersedes: v14", "Evidence-grounded revision of v14... traceable to v10
            # experimental data (non-asezuran replicate statistics)") and
            # repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8 both establish v15 revises the
            # hand-derived ent:r1_v14_proposed_ranges instead.
            derived_from=["ent:r1_v14_proposed_ranges"],
            frozen=True,
            freeze_rationale="Human-adjudicated ranges taken forward; pinned as the round-2 design input.",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r1_v15_plan",
            "v15 concentration plan",
            "RECOMMENDATION",
            path="outputs/recommendations/v15_concentration_plan.tsv",
            generated_by="act:r1_v15_plan",
            frozen=True,
            freeze_rationale="Bench-ready form of the frozen v15 ranges.",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r1_v15_plan",
            "Adjudicate v15 concentration plan for the next round",
            "RECOMMENDATION_GENERATION",
            "HUMAN_JUDGEMENT",
            dbtl_phase="LEARN",
            description=(
                "Reconciled the v14 proposals with stock-solution feasibility and precipitation "
                "risk to produce the bench-ready concentration plan."
            ),
            # CORRECTED 2026-08-20 (#585): was ["ent:r1_v14_recommendations", ...] - the
            # automated, never-executed output. The "v14 proposals" this reconciles are
            # ent:r1_v14_proposed_ranges, the hand-derived design (#585).
            used=["ent:r1_v14_proposed_ranges", "ent:r1_stock_solutions"],
            generated=["ent:r1_v15_ranges", "ent:r1_v15_plan"],
            was_associated_with=["agent:analyst"],
            nondeterminism={
                "kind": "HUMAN_DECISION",
                "description": "Feasibility trade-offs against solubility and stock-preparation limits.",
                "verification_strategy": (
                    "The plan is checkable against the stock solution recipes and the solubility "
                    "columns of the curated ingredient table, both of which are checksummed."
                ),
                "frozen_outputs": ["ent:r1_v15_ranges", "ent:r1_v15_plan"],
                "downstream_determinism_restored": True,
                "human_decision": {
                    "decision": "Adopt v15 ranges as the working design space.",
                    "rationale": "v14 upper bounds were partly unreachable at practical stock concentrations.",
                    "decided_by": "agent:analyst",
                    "review_status": "REVIEWED_MODIFIED",
                },
            },
        )
    )

    agents = common_agents() + [
        operator_agent(),
        historical_model,
        {
            "agent_id": "agent:hamilton_vantage",
            "agent_type": "INSTRUMENT",
            "name": "Hamilton Vantage liquid handler",
            "model": "Hamilton Vantage",
            "description": (
                "Automated liquid handling for round-1 plate preparation, named in the protocol "
                "header. Also one of only two instruments listed in the manuscript Key Resources "
                "Table."
            ),
        },
        {
            "agent_id": "agent:plate_reader_r1",
            "agent_type": "INSTRUMENT",
            "name": "Round-1 reader — BioTek Synergy H4 (operator, 2026-12-11)",
            "model": "BioTek Synergy H4",
            "description": (
                "Endpoint absorbance reader used for OD600 and arsenazo III. The owner "
                "named the Hamilton system on 2026-08-05 ('round1 - hamilton'; 'for "
                "hamilton we used 600nm'); asked on 2026-12-11 which plate reader that "
                "was, the operator answered 'Synergy H4' (#2075), and on 2026-12-14 the "
                "operator stated that round 1's growth was read at 600 nm on the Synergy "
                "H4 (#2234). A reader of another "
                "maker, so it stays separate from the Hamilton Vantage liquid handler "
                "(agent:hamilton_vantage, listed beside this agent in the round-1 "
                "instruments). That the Synergy H4 also took the round-1 arsenazo reads "
                "is the record's reading of the operator's 'yes' of 2026-12-11 to that "
                "question (answer 2 of that date), not of the reply of 2026-12-14. "
                "Serial, firmware and read settings still unrecorded; see "
                "gap:missing_instrument_detail and provenance/instruments/plate_reader_r1.yaml."
            ),
        }
    ]

    # Modalities are NOT defined here. They are read from the tracked registry at
    # src/microgrowagents/schema/measurement_modalities.yaml, so that the wavelength
    # a caption prints and the wavelength this manifest records cannot drift apart,
    # and so that correcting an INFERRED wavelength is one edit rather than two.
    # The workbook is a hand-assembled Excel file with no instrument metadata in any XML
    # part. Both wavelengths are ATTESTED_BY_PARTICIPANT: the 660 nm arsenazo wavelength
    # since the operator's answer of 2026-12-11 (#2075), the 600 nm growth wavelength since
    # the reply of 2026-12-14 (#2234).
    # `modalities` is read at the top of build_round1 (#2159).

    corrections = [
        {
            "correction_id": "corr:r1_plate_label_swap",
            "description": (
                "REFUTED: the February 23 comparison treated a generated pipetting protocol "
                "as the executed layout. The wet-lab operator subsequently confirmed that "
                "the protocol was never used. Retained as a record of the reversed decision, "
                "not an assertion that the plate labels were wrong."
            ),
            "detected_at": "2026-02-23T12:19:08",
            "detected_by": "agent:mga",
            "correction_activity": "act:r1_label_correction",
            "evidence_ref": "ent:r1_label_mismatch_report",
            "impact_assessment": (
                "No label change is present: each current plate TSV is byte-identical to "
                "its dated INCORRECT_LABELS archive, rechecked 2026-09-13 (#847). The "
                "pre-February-23 invalidation claim is REFUTED. This establishes plate "
                "identity, not the versions of every later analysis output."
            ),
            "severity": "MINOR",
        }
    ]

    claims = [
        {
            "claim_id": "claim:r1_nutrient_limited",
            "claim_text": (
                "Growth in the v10 design space is nutrient-limited, with the best-performing "
                "conditions occurring at the upper boundaries of several factor ranges."
            ),
            "claim_type": "FINDING",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "confidence_basis": (
                "Boundary-peaking is visible in replicate statistics and in the fitted response "
                "surfaces. Briefly downgraded to PROVISIONAL on 2026-07-27 when an audit "
                "observed that the factor mapping was disputed; restored the same day once the "
                "wet-lab operator confirmed plate{1,2,3}.tsv is authoritative and the "
                "transposed pipetting protocol was a generated suggestion never used at the "
                "bench (gap:r1_factor_identity_unresolved, CLOSED). The analysis was computed "
                "from the authoritative file throughout, so the finding was never actually at "
                "risk - but that could not be known before the operator answered."
            ),
            "asserted_by": "act:r1_interpretation",
            "derived_from_activities": [
                "act:r1_analysis",
                "act:r1_growth_improvement",
                "act:r1_response_surfaces",
                "act:r1_optimization",
            ],
            "evidence": [
                {
                    "description": "Best conditions cluster at upper factor bounds in the replicate statistics.",
                    "entity_ref": "ent:r1_replicate_statistics",
                    "evidence_strength": "MEDIUM",
                },
                {
                    "description": "Improvement over the control baseline is largest at the upper bounds.",
                    "entity_ref": "ent:r1_growth_improvement",
                    "evidence_strength": "MEDIUM",
                },
                {
                    "description": "Fitted GP surfaces are monotonically increasing toward the upper bound for phosphate and methanol.",
                    "entity_ref": "ent:r1_pareto_frontier",
                    "evidence_strength": "MEDIUM",
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "Expanding the ranges upward should move the optimum; if growth plateaus or "
                "declines at the expanded bounds, the design space was not nutrient-limited."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
            "generative_contribution": (
                "The 'nutrient-limited' framing was authored by the language model; the "
                "underlying boundary-peaking observation is deterministic."
            ),
        },
        {
            "claim_id": "claim:r1_expand_ranges",
            "claim_type": "RECOMMENDATION",
            "claim_text": "Expand factor ranges upward in the next round to locate the true optimum.",
            "status": "SUPPORTED",
            "confidence": "MEDIUM",
            "confidence_basis": (
                "Restored 2026-07-27 with claim:r1_nutrient_limited once the factor mapping was "
                "settled by the wet-lab operator. Confidence stays MEDIUM for the original "
                "reason - a recommendation to expand ranges is an extrapolation beyond the "
                "sampled space - not because of the mapping."
            ),
            # CORRECTED 2026-08-20 (#585): was asserted_by="act:r1_v14_recommendation"
            # with entity_ref="ent:r1_v14_table" - wrong direction. That automated
            # file's adjustment_type is CONTRACT (narrow) for all six factors with
            # boundary_effect: NONE throughout - the opposite of "expand ranges
            # upward". The genuine upward expansions this claim describes (e.g.
            # phosphate 50->75 mM tracking a "v10 boundary effect") are in
            # proposed_ranges_v15.yaml's own change_from_v14 list.
            "asserted_by": "act:r1_v15_plan",
            "derived_from_activities": ["act:r1_interpretation", "act:r1_optimization"],
            "evidence": [
                {
                    "description": (
                        "Factor-range adjustments derived from boundary effects and Sobol "
                        "indices, expanding phosphate and methanol upper bounds beyond v14's "
                        "hand-derived proposal."
                    ),
                    "entity_ref": "ent:r1_v15_ranges",
                    "evidence_strength": "MEDIUM",
                }
            ],
            "supports": ["claim:r1_nutrient_limited"],
            "falsifiable": True,
            "falsification_test": "Round-2 results at expanded ranges fail to exceed round-1 best growth.",
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
        {
            "claim_id": "claim:r1_pre_correction_invalid",
            "claim_type": "CAVEAT",
            "claim_text": (
                "REFUTED 2026-07-31. AS ASSERTED: any round-1 result generated before "
                "2026-02-23 rests on swapped condition labels and must not be cited. That "
                "does not hold. The operator stated the generated pipetting protocol was "
                "never used - 'discard pipetting protocol that was suggested by claude. I "
                "used the concentration designs and built my own hamilton vantage files' - "
                "so the well-by-well mismatch this was inferred from compares an executed "
                "record against one that was never executed. Confirmed on the bytes: each "
                "current plate{1,2,3}.tsv is BYTE-IDENTICAL to its own "
                "_INCORRECT_LABELS_20260223_122500.tsv archive, so nothing was relabelled "
                "by that decision. This does not establish the version of each analysis output. The "
                "superseding activity and the closed gap already recorded that no scientific "
                "output was affected; this claim had not been updated to match, and it was "
                "the one carrying BLOCKING severity."
            ),
            "status": "REFUTED",
            "confidence": "HIGH",
            "asserted_by": "act:r1_label_correction",
            "derived_from_activities": ["act:r1_label_correction"],
            "evidence": [
                {
                    "description": "Mismatch with the generated protocol, which the operator confirmed was never executed.",
                    "entity_ref": "ent:r1_label_mismatch_report",
                    "evidence_strength": "HIGH",
                }
            ],
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
    ]

    gaps = load_gap_records("round1")

    derived_from = [
        {
            "manifest_id": round0["manifest_id"],
            "path": "data/provenance/round0_manifest.yaml",
            "round_id": round0["round_id"],
            "sha256": canonical_manifest_sha256(round0),
            "relationship": "PRECEDING_ROUND",
        }
    ]

    return assemble(
        manifest_id="microgrow:dbtl1_provenance_manifest",
        round_id="DBTL1",
        round_meta={
            "round_id": "DBTL1",
            "round_number": 1,
            "design_version": "v10",
            "phases_covered": ["DESIGN", "BUILD", "TEST", "LEARN"],
            "executed_start": "2026-02-01",
            "executed_end": "2026-03-31",
            "n_conditions": 69,
            "n_replicates": 4,
            "n_plates": 3,
            "n_wells_total": 288,
            "summary": (
                "First execution of the v10 MaxPro+OptBlock design. Endpoint OD600 growth and "
                "arsenazo III Nd readouts. A condition-label swap applied on 2026-02-23 was "
                "reverted the same day, and the claim that it invalidated earlier round-1 "
                "results is REFUTED (corr:r1_plate_label_swap, #1263). Results feed the v14/v15 "
                "range recommendations."
            ),
        },
        agents=agents,
        entities=entities,
        activities=activities,
        modalities=modalities,
        corrections=corrections,
        claims=claims,
        gaps=gaps,
        derived_from=derived_from,
        statement=(
            "Round-1 provenance is reproducible from the pinned plate files forward for the "
            "deterministic slice: the design step is seeded and replayable, statistical "
            "analysis is deterministic, and the sheet extraction reproduces within numeric "
            "tolerance. CORRECTED 2026-08-10 (#412): this statement previously said 'GP "
            "fitting and Bayesian optimisation are reproducible within the stated numeric "
            "tolerance' — they are NOT. The #403 guard exposed both replays as vacuous: the "
            "optimisation pipeline's Sobol sampling is unseeded (two fresh runs differ), and "
            "the Pareto frontier's February inputs were later reprocessed and are not "
            "recoverable (gap:r1_pareto_inputs_superseded) — both activities are now "
            "boundary-class with sha-frozen outputs. Six steps sit outside the reproducible "
            "set — factor-range selection, wet-lab execution and measurement, the label "
            "correction, the GP/Pareto fit, the sensitivity/BO step, and the "
            "language-model-authored interpretation and v14/v15 recommendations. Each "
            "freezes its outputs under a SHA256, so every downstream computational step "
            "remains replayable."
        ),
    )


# ---------------------------------------------------------------------------
