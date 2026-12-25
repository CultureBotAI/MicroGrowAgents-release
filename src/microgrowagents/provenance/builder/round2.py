"""Versioned DBTL2 provenance definition."""

from __future__ import annotations

import json
from typing import Any

from .assembly import assemble
from .model_attribution import INFERRED_MODEL_MAY_2026
from microgrowagents.provenance.manifest import canonical_manifest_sha256
from microgrowagents.provenance.modality import manifest_records as _modality_records
from microgrowagents.utils.frozen_distribution import MATCHED_CULTURE_MANIFEST
from .runtime import (
    BIOLOG_RAW,
    DESIGN_DIR,
    PHASE_DESIGNS_OVER_MP_PLUS_PCT,
    PHASE_MP_PLUS_OVER_PUBLISHED_PCT,
    R2_CLUSTER,
    R2_GROWTH,
    R2_GROWTH_OUT,
    R2_ND,
    R2_ND_OUT,
    R2_OUT,
    R2_REDOX_OUT,
    R2_T369_OUT,
    REPO_ROOT,
    _det_md_git_commit,
    activity,
    art_agent,
    common_agents,
    operator_agent,
    describe_git_blob,
    entity,
    load_gap_records,
    replay,
)

ROUND_DEFINITION_VERSION = "1.0.0"

# #2198: the five adapters render their modality sidecars from this registry, which is not
# a command script, so the script binding alone did not mark their receipts STALE when it
# changed. Each adapter declares it as a bound source file.
MODALITY_REGISTRY = "src/microgrowagents/schema/measurement_modalities.yaml"
R2_SAMEWELL_OUT = ("outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                   "_samewell_od600_experimental_analysis_absolute")


def _pinned_sidecar_sha256(sidecar_path: str) -> str:
    """The tracked sha256 of a frozen round-2 sidecar as recorded in July (#2202).

    Read from the replay-inputs contract's ``private_original_sidecars`` rather than from
    the file on disk, so a sidecar re-rendered locally cannot become its own baseline when
    the manifest is rebuilt. A missing pin is an error, not an omission.
    """
    contract = json.loads((REPO_ROOT / MATCHED_CULTURE_MANIFEST).read_text())
    pins = {record["original_path"]: record["original_sha256"]
            for record in contract.get("private_original_sidecars") or []}
    if sidecar_path not in pins:
        raise ValueError(f"{sidecar_path} has no original_sha256 in {MATCHED_CULTURE_MANIFEST}")
    return pins[sidecar_path]


def _sidecar_attribution_exclusion(entity_id: str, sidecar_path: str) -> dict[str, Any]:
    """Leave the two attribution texts out of a frozen sidecar's replay comparison (#2198).

    #2089 rewrote `wavelength_evidence.basis` and `attributed_by` for this modality in the
    registry after the sidecar was recorded. The recorded file stays the frozen record, and
    the registry holds the current text. The comparison is with the file pinned in
    provenance/replay_inputs/matched_culture_pareto.json (#2202). The key list is declared
    here rather than read from that file's `redacted_keys`, which for the Nd sidecar names
    `attributed_by` only.
    """
    return {
        "entity": entity_id,
        "keys": ["wavelength_evidence.basis", "wavelength_evidence.attributed_by"],
        "reason": (
            "#2089 rewrote these two attribution texts in the modality registry after this "
            "sidecar was recorded. The recorded sidecar stays the frozen record and the "
            "registry holds the current text (#2198)."
        ),
        "recorded_sha256": _pinned_sidecar_sha256(sidecar_path),
    }


def build_round2(round1: dict[str, Any]) -> dict[str, Any]:
    entities: list[dict[str, Any]] = []
    activities: list[dict[str, Any]] = []
    E = entities.append
    A = activities.append

    E(
        entity(
            "ent:uv_lock",
            "uv.lock dependency lockfile (CURRENT, not historical)",
            "CONFIG",
            path="uv.lock",
            retention_tier="ARCHIVAL",
            description=(
                "Today's lockfile. env:mga_round2_2026_05 references the historical blob "
                "below instead (#578) - not this, which drifts under it on every future "
                "dependency bump."
            ),
        )
    )
    # #578: same historical blob as round1's ent:uv_lock_2026_02_20 (duplicated per-round,
    # matching this manifest's existing convention for shared pinned inputs like ent:uv_lock
    # itself - each round manifest is self-contained rather than cross-referencing another
    # round's entities, which nothing here currently does or verifies). Commit
    # d416118f6a57dbca53b29d8e68bf1f86b9267cad (2026-02-20) is byte-identical (same git
    # blob) to ee8dffa80c4e52bb631c935b7d9bebc75bce2642 (2026-04-30, the last uv.lock-
    # touching commit before round 2's May window opens) - independently re-hashed here as
    # an implicit cross-check against round1's copy.
    e = entity(
        "ent:uv_lock_2026_02_20",
        "uv.lock as of 2026-04-30 (last change before round 2's window; byte-identical to "
        "the 2026-02-20 v14-window blob referenced by round 1)",
        "CONFIG",
        retention_tier="ARCHIVAL",
        media_type="application/toml",
        description=(
            "Commit ee8dffa80c4e52bb631c935b7d9bebc75bce2642 (2026-04-30) - the last "
            "uv.lock-touching commit before round 2's May-June window opens. Same git blob "
            "as d416118f6a57dbca53b29d8e68bf1f86b9267cad (2026-02-20, round 1's v14 "
            "window) - the lock did not change across that whole span. The next change "
            "after this (6aa141ad7524b2ddc589e1dcfa5160a29cb06342, 2026-05-16, mid-round-2) "
            "added pypdf/python-pptx and did not move the numerical stack (NumPy, SciPy, "
            "pandas, scikit-learn, Matplotlib versions unchanged) - verified 2026-08-19."
        ),
    )
    e.update(
        describe_git_blob("ee8dffa80c4e52bb631c935b7d9bebc75bce2642", "uv.lock")
    )
    E(e)
    E(
        entity(
            "ent:r2_design_matrix",
            "Later v10 design matrix (150 mM methanol bound)",
            "DESIGN",
            path=f"{DESIGN_DIR}/design_matrix_v10.csv",
            frozen=True,
            freeze_rationale=(
                "Carried over from DBTL1 as a pinned input; see the round-1 manifest for how it "
                "was generated."
            ),
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_v15_ranges",
            "v15 proposed factor ranges (round-1 output)",
            "RECOMMENDATION",
            path="outputs/recommendations/proposed_ranges_v15.yaml",
            frozen=True,
            freeze_rationale="Round-1 recommendation consumed as a round-2 design input.",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_design_adoption",
            "Adopt the v10 design for round 2 with minor adjustments",
            "DESIGN_GENERATION",
            "HUMAN_JUDGEMENT",
            dbtl_phase="DESIGN",
            description=(
                "Round 2 re-used the v10 condition IDS rather than generating new ones, but NOT the "
                "v10 factor levels - over the 69 shared ids not one of the six factors "
                "matches round 1 (CORRECTED 2026-07-31; this said Round 2 repeated the "
                "v10 condition set). So "
                "that the assay change could be assessed against a known layout. The v15 range "
                "proposals were deferred to round 3."
            ),
            used=["ent:r2_design_matrix", "ent:r2_v15_ranges"],
            generated=[],
            was_associated_with=["agent:analyst"],
            nondeterminism={
                "kind": "HUMAN_DECISION",
                "description": "Choice to repeat rather than re-optimise the design.",
                "verification_strategy": (
                    "The decision is checkable against its consequence: the round-2 condition set "
                    "carries the same Condition_IDs as the round-1 design matrix, which is checksummed "
                "here - but NOT the same factor levels. CORRECTED 2026-07-31: this said the "
                "two were byte-identical, which is refuted by the executed recipes."
                ),
                "frozen_outputs": [],
                "downstream_determinism_restored": True,
                "human_decision": {
                    "decision": "Repeat the v10 condition set; defer v15 ranges to round 3.",
                    "rationale": (
                        "Changing both the design space and the measurement modality in one round "
                        "would have made the two effects inseparable."
                    ),
                    "alternatives_considered": [
                        "Execute the v15 expanded ranges immediately",
                        "Split the plate between v10 and v15 conditions",
                    ],
                    "decided_by": "agent:analyst",
                    "review_status": "REVIEWED_ACCEPTED",
                },
            },
        )
    )

    # --- BUILD / TEST -----------------------------------------------------
    for idx, path in enumerate(BIOLOG_RAW, start=1):
        E(
            entity(
                f"ent:r2_biolog_raw_{idx}",
                f"Biolog PM08 raw reads, plate {idx}",
                "RAW_MEASUREMENT",
                path=path,
                generated_by="act:r2_measurement_growth",
                frozen=True,
                freeze_rationale="Instrument export; the physical run cannot be replayed.",
                media_type="text/csv",
                retention_tier="ARCHIVAL",
                measurement_modality="mod:r2_growth_740",
            )
        )
    E(
        entity(
            "ent:r2_well_assignment",
            "Round-2 well-to-condition assignment",
            "CONFIG",
            path=f"{R2_GROWTH}/well_assignment.xlsx",
            frozen=True,
            freeze_rationale="Collaborator-supplied layout key; pinned so the adapter is reproducible.",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_condition_rollup",
            "Round-2 per-condition kinetic rollup (collaborator)",
            "PROCESSED_DATA",
            path=f"{R2_GROWTH}/condition_design_outputs_merged.csv",
            generated_by="act:r2_measurement_growth",
            frozen=True,
            freeze_rationale=(
                "Pre-computed by the collaborator with a pipeline outside this repository; "
                "trusted as-is and pinned. See gap:r2_external_rollup_pipeline."
            ),
            retention_tier="ARCHIVAL",
            measurement_modality="mod:r2_growth_740",
        )
    )
    A(
        activity(
            "act:r2_wet_lab",
            "Round-2 wet-lab execution (Biolog PM08)",
            "WET_LAB_EXECUTION",
            "PHYSICAL_EXECUTION",
            dbtl_phase="BUILD",
            description=(
                "Re-use of the v10 condition IDs with DIFFERENT factor levels (not a design "
                "repeat) in STANDARD 96-well plates read on the Biolog Odin (PM08 export "
                "format; not Biolog phenotype/PM microarray plates, no tetrazolium dye - "
                "owner 2026-08-05), May 2026. Format "
                "verified from the raw Biolog exports (columns A01-H12) and from "
                "well_assignment.xlsx (96 distinct wells, rows A-H, columns 1-12; 340 assigned "
                "wells across 4 plates). A separate orthogonal validation was run in 48-well "
                "shaken microplates — see act:r2_validation_48well_measurement."
            ),
            used=["ent:r2_design_matrix"],
            generated=[],
            was_associated_with=["agent:expert_naseem"],
            wet_lab={
                "operator": "agent:expert_naseem",
                "plate_format": "standard 96-well (A01-H12), read on the Biolog Odin (PM08 export)",
                "n_plates": 4,
                "executed_start": "2026-05-01",
                "instruments": ["agent:biolog_reader"],
                "deviations": [
                    {
                        "deviation_id": "dev:r2_abiotic_controls_partial",
                        "description": (
                            "Paired abiotic (no-cell) controls were read only at t1 and t2, not at "
                            "t3."
                        ),
                        "impact": (
                            "t3 has no paired abiotic control, so chemistry-versus-biology "
                            "attribution is not possible there. CORRECTED 2026-08-04 (#177): "
                            "this read 'attribution is only possible at t2, which is why t2 was "
                            "adopted as the canonical analysis endpoint'. t1 and t2 BOTH carry "
                            "paired controls (340/340 non-null each), so pairing cannot single "
                            "out t2; t2 was adopted because t1's arsenazo calibration is "
                            "recorded as unequilibrated and biased."
                        ),
                        "remediation": "Read abiotic controls at every timepoint in round 3.",
                        "severity": "MAJOR",
                    }
                ],
            },
            nondeterminism={
                "kind": "PHYSICAL_PROCESS",
                "description": "Biological and handling variation; a repeat is a new experiment.",
                "verification_strategy": (
                    "Replicate structure and control wells make run-to-run variation measurable; "
                    "per-well Nd uncertainties (1 sigma) are reported by the collaborator and "
                    "propagated in the Monte-Carlo Pareto analysis."
                ),
                "frozen_outputs": [],
                "downstream_determinism_restored": True,
            },
        )
    )
    A(
        activity(
            "act:r2_measurement_growth",
            "Round-2 growth measurement (Biolog 740 nm and 590 nm, 144 timepoints)",
            "MEASUREMENT",
            "PHYSICAL_EXECUTION",
            dbtl_phase="TEST",
            used=["ent:r2_well_assignment"],
            generated=[f"ent:r2_biolog_raw_{i}" for i in range(1, 5)] + ["ent:r2_condition_rollup"],
            was_associated_with=["agent:expert_naseem", "agent:biolog_reader"],
            nondeterminism={
                "kind": "PHYSICAL_PROCESS",
                "description": "Kinetic instrument readout of physical plates.",
                "verification_strategy": (
                    "Raw per-timepoint reads are retained and checksummed alongside the "
                    "collaborator's rollup, so the rollup can be independently recomputed."
                ),
                "frozen_outputs": [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)]
                + ["ent:r2_condition_rollup"],
                "downstream_determinism_restored": True,
            },
        )
    )

    E(
        entity(
            "ent:r2_nd_predictions",
            "Round-2 calibrated Nd predictions (arsenazo III)",
            "PROCESSED_DATA",
            path=f"{R2_ND}/master_wide_with_nd_predictions.csv",
            generated_by="act:r2_measurement_nd",
            frozen=True,
            freeze_rationale="Collaborator-calibrated Nd concentrations with per-well 1 sigma; pinned as-is.",
            retention_tier="ARCHIVAL",
            measurement_modality="mod:r2_nd",
        )
    )
    E(
        entity(
            "ent:r2_nd_abiotic",
            "Round-2 Nd predictions with paired abiotic absorbance",
            "PROCESSED_DATA",
            path=f"{R2_ND}/master_wide_with_nd_predictions_with_abs660_abiotic.csv",
            generated_by="act:r2_measurement_nd",
            frozen=True,
            freeze_rationale=(
                "Superset delivered 2026-05-15 adding paired abiotic controls at t1 and t2; "
                "the basis for all chemistry-versus-biology analysis."
            ),
            retention_tier="ARCHIVAL",
            measurement_modality="mod:r2_nd",
        )
    )
    A(
        activity(
            "act:r2_measurement_nd",
            "Round-2 Nd measurement (arsenazo III, 660 nm, calibrated)",
            "MEASUREMENT",
            "PHYSICAL_EXECUTION",
            dbtl_phase="TEST",
            description=(
                "Arsenazo III colorimetric assay with 48 in-plate calibration standards, "
                "converted to uM by the collaborator's calibration model."
            ),
            used=[],
            generated=["ent:r2_nd_predictions", "ent:r2_nd_abiotic"],
            # CORRECTED 2026-08-08 (#254): previously agent:biolog_reader. The arsenazo
            # plates are a separate set from the Odin biomass plates (sibling cultures,
            # different machines — owner 2026-08-05) and the Odin's channels
            # are 590+740 nm only. No source named the arsenazo reader then, so the agent
            # record carried an unresolved identity rather than an invented one; the
            # operator named it on 2026-12-10 and 2026-12-11 (#2075). Caught by
            # check_instrument_assay_records.py's registry cross-check.
            was_associated_with=["agent:expert_naseem", "agent:arsenazo_plate_reader"],
            nondeterminism={
                "kind": "PHYSICAL_PROCESS",
                "description": (
                    "Physical assay plus an externally-fitted calibration model whose fitting "
                    "code is not in this repository."
                ),
                "verification_strategy": (
                    "The delivered file retains the 48 calibration standards alongside the sample "
                    "wells, so the calibration curve can be independently refitted and the "
                    "predictions checked."
                ),
                "frozen_outputs": ["ent:r2_nd_predictions", "ent:r2_nd_abiotic"],
                "downstream_determinism_restored": True,
            },
        )
    )

    # --- LEARN: adaptation + statistics ----------------------------------
    E(
        entity(
            "ent:r2_growth_statistics",
            "Round-2 growth replicate statistics (absolute)",
            "STATISTIC",
            path=f"{R2_OUT}/v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv",
            generated_by="act:r2_adapt_growth",
            derived_from=["ent:r2_condition_rollup", "ent:r2_well_assignment"]
            + [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            retention_tier="ARCHIVAL",
            schema_ref="src/microgrowagents/schema/experimental_analysis_outputs_schema.yaml",
            schema_target_class="AnalysisOutput",
        )
    )
    E(
        entity(
            "ent:r2_growth_processed",
            "Round-2 growth processed per-well data",
            "PROCESSED_DATA",
            path=f"{R2_OUT}/v10_maxprooptblock_long__round2_results_processed_data_absolute.tsv",
            generated_by="act:r2_adapt_growth",
            derived_from=["ent:r2_condition_rollup"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_growth_controls",
            "Round-2 growth control statistics",
            "STATISTIC",
            path=f"{R2_OUT}/v10_maxprooptblock_long__round2_results_control_statistics.tsv",
            generated_by="act:r2_adapt_growth",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_adapt_growth",
            "Adapt round-2 Biolog growth data into the round-1 analysis schema",
            "DATA_ADAPTATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Joins the per-condition rollup to the well assignment and rebuilds the "
                "processed/replicate/control TSV schema the round-1 pipeline expects."
            ),
            # Raw CSVs added with #101 (PR #394 review): build_growth() reads them on
            # every variant — each OD value in the statistics comes from the raw
            # exports — and the redox/t369 siblings already declared them, so this
            # activity asserting a different input set for the same code path made
            # "what depends on the Biolog raw exports?" miss the primary growth axis.
            used=["ent:r2_condition_rollup", "ent:r2_well_assignment"]
            + [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            generated=["ent:r2_growth_statistics", "ent:r2_growth_processed",
                       "ent:r2_growth_controls", "ent:r2_growth_modality"],
            was_associated_with=["agent:mga"],
            replay=replay(
                # BOTH steps, matching `just analyze-experimental-round2`. The postprocess
                # call was added on 2026-07-29 (issue #84) to rename the generic OD600_*
                # columns to Abs740_*, and omitting it here would leave a replay that runs
                # cleanly and reproduces the wrong artifact — the failure mode a replay
                # exists to detect, reintroduced by the replay itself. Caught because
                # verify-provenance-replay went red the first time it ran after the change.
                f"uv run python scripts/build_round2_replicate_statistics.py growth {R2_GROWTH}"
                " && uv run python scripts/postprocess_measurement_data.py"
                f" {R2_GROWTH_OUT} {R2_GROWTH_OUT}",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_growth_statistics", "ent:r2_growth_processed",
                                  "ent:r2_growth_modality"],
                bound_source_files=[MODALITY_REGISTRY],
            ),
        )
    )

    E(
        entity(
            "ent:r2_nd_statistics",
            "Round-2 Nd replicate statistics (absolute)",
            "STATISTIC",
            path=f"{R2_ND_OUT}/v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv",
            generated_by="act:r2_adapt_nd",
            derived_from=["ent:r2_nd_predictions"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_nd_processed",
            "Round-2 per-well Nd (arsenazo), processed",
            "PROCESSED_DATA",
            path=f"{R2_ND_OUT}/v10_maxprooptblock_long__round2_results_asezuran_processed_data_absolute.tsv",
            generated_by="act:r2_adapt_nd",
            derived_from=["ent:r2_nd_predictions"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_adapt_nd",
            "Adapt round-2 Nd predictions into the round-1 analysis schema",
            "DATA_ADAPTATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description="Drops the 48 calibration-standard wells and rebuilds per-condition Nd statistics and per-well processed data.",
            used=["ent:r2_nd_predictions"],
            generated=["ent:r2_nd_statistics", "ent:r2_nd_processed", "ent:r2_nd_modality"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/build_round2_replicate_statistics.py nd {R2_ND} "
                f"&& uv run python scripts/postprocess_measurement_data.py {R2_ND} {R2_ND_OUT}",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_nd_statistics", "ent:r2_nd_processed", "ent:r2_nd_modality"],
                key_exclusions=[_sidecar_attribution_exclusion(
                    "ent:r2_nd_modality", f"{R2_ND_OUT}/measurement_modality.yaml")],
                bound_source_files=[MODALITY_REGISTRY],
            ),
        )
    )

    # --- #101: the two adapter outputs that were generated by no recorded activity.
    # Both are real inputs to published analyses (three_way_pareto_round2.py reads the
    # redox statistics as its Abs590 objective; compare_round2_growth_axis.py reads the
    # t369 statistics as axis B), yet were produced by commands existing only in shell
    # history until they were reconstructed and re-run while closing #99. All three
    # growth-adapter variants run the same build_growth() and all three read the Biolog
    # raw CSVs — the per-well OD values, the wavelength filter (590 vs 740) and the
    # resampled timepoints all come from the raw exports — so all three declare them.
    E(
        entity(
            "ent:r2_redox_growth_stats",
            "Round-2 growth replicate statistics from the Biolog 590 nm channel",
            "STATISTIC",
            path=f"{R2_REDOX_OUT}/v10_maxprooptblock_long__round2_results_redox_replicate_statistics_absolute.tsv",
            generated_by="act:r2_adapt_redox",
            derived_from=["ent:r2_condition_rollup", "ent:r2_well_assignment"]
            + [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_redox_processed",
            "Round-2 per-well growth (Biolog 590 nm channel), processed",
            "PROCESSED_DATA",
            path=f"{R2_REDOX_OUT}/v10_maxprooptblock_long__round2_results_redox_processed_data_absolute.tsv",
            generated_by="act:r2_adapt_redox",
            derived_from=["ent:r2_condition_rollup"],
            retention_tier="ARCHIVAL",
        )
    )
    # #396: the secondary adapter TSVs, for parity with the base growth dir's
    # ent:r2_growth_controls — regenerated by the same bytewise-verified replay.
    E(
        entity(
            "ent:r2_redox_growth_controls",
            "Round-2 590 nm channel control statistics",
            "STATISTIC",
            path=f"{R2_REDOX_OUT}/v10_maxprooptblock_long__round2_results_redox_control_statistics.tsv",
            generated_by="act:r2_adapt_redox",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_redox_processed_raw",
            "Round-2 per-well growth (590 nm), raw pre-rename processed data",
            "PROCESSED_DATA",
            path=f"{R2_REDOX_OUT}/v10_maxprooptblock_long__round2_results_redox_processed_data_raw.tsv",
            generated_by="act:r2_adapt_redox",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_adapt_redox",
            "Adapt the round-2 Biolog 590 nm channel into the round-1 analysis schema",
            "DATA_ADAPTATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Same adapter as act:r2_adapt_growth but filtered to the 590 nm Biolog "
                "channel — a 2nd biomass OD wavelength on standard plates with no dye; "
                "'redox'/'_redox' are legacy names kept only because the directory and "
                "file names carry them (#263). Emits the sibling output directory the "
                "three-way Pareto reads as its Abs590 objective."
            ),
            used=["ent:r2_condition_rollup", "ent:r2_well_assignment"]
            + [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            generated=["ent:r2_redox_growth_stats", "ent:r2_redox_processed",
                       "ent:r2_redox_growth_controls", "ent:r2_redox_processed_raw",
                       "ent:r2_redox_modality"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/build_round2_replicate_statistics.py growth-redox "
                f"{R2_GROWTH}"
                " && uv run python scripts/postprocess_measurement_data.py"
                f" {R2_REDOX_OUT} {R2_REDOX_OUT}",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_redox_growth_stats", "ent:r2_redox_processed",
                                  "ent:r2_redox_growth_controls",
                                  "ent:r2_redox_processed_raw",
                                  "ent:r2_redox_modality"],
                bound_source_files=[MODALITY_REGISTRY],
            ),
        )
    )

    E(
        entity(
            "ent:r2_t369_growth_stats",
            "Round-2 growth replicate statistics, time-aligned to 3/6/9 h (740 nm)",
            "STATISTIC",
            path=f"{R2_T369_OUT}/v10_maxprooptblock_long__round2_results_t369_replicate_statistics_absolute.tsv",
            generated_by="act:r2_adapt_growth_t369",
            derived_from=["ent:r2_condition_rollup", "ent:r2_well_assignment"]
            + [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_t369_processed",
            "Round-2 per-well growth (740 nm), resampled at 3/6/9 h, processed",
            "PROCESSED_DATA",
            path=f"{R2_T369_OUT}/v10_maxprooptblock_long__round2_results_t369_processed_data_absolute.tsv",
            generated_by="act:r2_adapt_growth_t369",
            derived_from=["ent:r2_condition_rollup"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_t369_growth_controls",
            "Round-2 t369 time-aligned control statistics",
            "STATISTIC",
            path=f"{R2_T369_OUT}/v10_maxprooptblock_long__round2_results_t369_control_statistics.tsv",
            generated_by="act:r2_adapt_growth_t369",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_t369_processed_raw",
            "Round-2 per-well growth (t369), raw pre-rename processed data",
            "PROCESSED_DATA",
            path=f"{R2_T369_OUT}/v10_maxprooptblock_long__round2_results_t369_processed_data_raw.tsv",
            generated_by="act:r2_adapt_growth_t369",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_adapt_growth_t369",
            "Rebuild round-2 Biolog growth resampled at 3/6/9 h (arsenazo time base)",
            "DATA_ADAPTATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Same adapter as act:r2_adapt_growth with --target-hours 3 6 9 and "
                "--output-suffix _t369: resamples the Biolog 740 nm reads at the arsenazo "
                "run's own t1/t2/t3 (3/6/9 h) so the two time bases stop colliding under "
                "the same labels. Its statistics are axis B of the growth-axis comparison "
                "(compare_round2_growth_axis.py) — the analysis that established which "
                "growth axis the manuscript reports."
            ),
            used=["ent:r2_condition_rollup", "ent:r2_well_assignment"]
            + [f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            generated=["ent:r2_t369_growth_stats", "ent:r2_t369_processed",
                       "ent:r2_t369_growth_controls", "ent:r2_t369_processed_raw",
                       "ent:r2_t369_modality"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/build_round2_replicate_statistics.py growth "
                f"{R2_GROWTH} --target-hours 3 6 9 --output-suffix _t369"
                " && uv run python scripts/postprocess_measurement_data.py"
                f" {R2_T369_OUT} {R2_T369_OUT}",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_t369_growth_stats", "ent:r2_t369_processed",
                                  "ent:r2_t369_growth_controls",
                                  "ent:r2_t369_processed_raw",
                                  "ent:r2_t369_modality"],
                bound_source_files=[MODALITY_REGISTRY],
            ),
        )
    )

    E(
        entity(
            "ent:r2_clusters",
            "Round-2 growth cluster assignments",
            "STATISTIC",
            path=f"{R2_CLUSTER}/v10_maxprooptblock_long__round2_results_cluster_assignments_growth.csv",
            generated_by="act:r2_clustering",
            derived_from=["ent:r2_growth_statistics"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_clustering",
            "Hierarchical clustering of round-2 growth profiles",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Replay corrected 2026-08-08 (#403): previously recorded as `just "
                "cluster-experimental`, which cannot pass --source-data-id — the id "
                "detector fails for every outputs/-rooted stats file, so that command "
                "writes unknown_experiment_* names and could never emit this entity's "
                "v10_-prefixed filename; its VERIFIED stamp was the harness's vacuous "
                "pass against the untouched recorded file (the blind spot #403 tracks). "
                "Scratch-dir canary of the corrected direct invocation reproduces both "
                "the exact names and bytes."
            ),
            used=["ent:r2_growth_statistics"],
            generated=["ent:r2_clusters"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/cluster_heatmap_replicates.py {R2_OUT}/"
                "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv "
                f"--output-dir {R2_CLUSTER} --mode absolute --source-data-id "
                "plate_designs_v10_maxprooptblock_long__round2_results",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_clusters"],
            ),
        )
    )

    # --- #396: the two sibling clustering runs that had no recorded activity
    # (the residual scoped out of #101's closure). Same recipe as
    # act:r2_clustering, different statistics inputs. The samewell run's files
    # carry an "unknown_experiment_" prefix — the source-data-id detection
    # failed on that invocation; recorded as delivered, and the replay must
    # reproduce exactly those names or the reconstruction is wrong.
    E(
        entity(
            "ent:r2_nd_clusters",
            "Round-2 Nd-statistics cluster assignments (arsenazo plate; the "
            "'growth' filename suffix is the script's feature_type default, a "
            "naming artifact — the clustered features are Nd_uM)",
            "STATISTIC",
            path=(
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_experimental_analysis_clustering_absolute/"
                "v10_maxprooptblock_long__round2_results_asezuran"
                "_cluster_assignments_growth.csv"
            ),
            generated_by="act:r2_clustering_nd",
            derived_from=["ent:r2_nd_statistics"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_clustering_nd",
            "Hierarchical clustering of round-2 Nd profiles (arsenazo plate)",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "The replay invokes cluster_heatmap_replicates.py DIRECTLY with an "
                "explicit --source-data-id: the `just cluster-experimental` recipe "
                "cannot express one, and without it the id detector (which requires a "
                "literal 'experimental' path component) fails for every outputs/-rooted "
                "stats file and writes unknown_experiment_* names — the PR #402 review "
                "proved the recipe-based reconstruction could never emit this entity's "
                "v10_..._asezuran_ filename (#396). Scratch-dir canary: the recorded "
                "command reproduces both the exact names and bytes."
            ),
            used=["ent:r2_nd_statistics"],
            generated=["ent:r2_nd_clusters"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/cluster_heatmap_replicates.py {R2_ND_OUT}/"
                "v10_maxprooptblock_long__round2_results_asezuran"
                "_replicate_statistics_absolute.tsv "
                "--output-dir "
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_experimental_analysis_clustering_absolute "
                "--mode absolute --source-data-id "
                "plate_designs_v10_maxprooptblock_long__round2_results_asezuran",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_nd_clusters"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_samewell_clusters",
            "Round-2 same-well growth cluster assignments (600 nm, arsenazo plate)",
            "STATISTIC",
            path=(
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_samewell_od600_experimental_analysis_clustering_absolute/"
                "unknown_experiment_cluster_assignments_growth.csv"
            ),
            generated_by="act:r2_clustering_samewell",
            derived_from=["ent:r2_samewell_growth_stats"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_clustering_samewell",
            "Hierarchical clustering of round-2 same-well growth profiles",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "The output files carry an 'unknown_experiment_' prefix: the source-"
                "data-id detector requires a literal 'experimental' path COMPONENT, so "
                "it fails for every outputs/-rooted stats file — this run simply was "
                "not given an explicit --source-data-id, unlike the sibling nd run "
                "(act:r2_clustering_nd), whose delivered names prove it was. The "
                "artifacts are recorded exactly as delivered rather than renamed after "
                "the fact, and the replay reproduces exactly these names."
            ),
            used=["ent:r2_samewell_growth_stats"],
            generated=["ent:r2_samewell_clusters"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "just cluster-experimental "
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_samewell_od600_experimental_analysis_absolute/"
                "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
                "_replicate_statistics_absolute.tsv "
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_samewell_od600_experimental_analysis_clustering_absolute absolute",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_samewell_clusters"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_kinetic_fits",
            "Round-2 per-well Gompertz kinetic fits (740 nm)",
            "STATISTIC",
            path="outputs/round2_kinetic_fits/per_well_gompertz_740nm.tsv",
            generated_by="act:r2_kinetic_fits",
            derived_from=[f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            retention_tier="ARCHIVAL",
            description=(
                "RE-RECORDED 2026-09-10 (#754). #691/#695 (2026-09-07) added the column "
                "max_slope_od_per_h to disambiguate the two quantities called mu_max, and "
                "the artifact of record was not regenerated with it, so every replay since "
                "failed on shape (292x17 -> 292x18). Re-recorded from the recorded command: "
                "all 17 pre-existing columns identical within rtol 1e-6, one column added, "
                "no value moved. The sibling per_condition_compare table gained two columns "
                "the same way, also value-identical."
            ),
        )
    )
    A(
        activity(
            "act:r2_kinetic_fits",
            "Fit Gompertz growth curves to round-2 kinetic reads",
            "MODELING",
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="LEARN",
            used=[f"ent:r2_biolog_raw_{i}" for i in range(1, 5)] + ["ent:r2_well_assignment"],
            generated=["ent:r2_kinetic_fits"],
            was_associated_with=["agent:mga"],
            replay=replay(
                f"uv run python scripts/fit_kinetic_curves.py {R2_GROWTH}",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_kinetic_fits"],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-06,
                absolute_tolerance=1e-09,
                obstacles=[
                    "Non-linear least squares converges to within solver tolerance; the last "
                    "significant digits depend on the SciPy version.",
                    "#754: the producer gained a column in #691/#695 without this record "
                    "being re-recorded, and the harness fails on shape before it compares "
                    "values -- a column added by a reviewed change looked identical to a "
                    "drifted result. Re-recorded 2026-09-10 with every shared value "
                    "verified unchanged first.",
                ],
            ),
        )
    )

    # The 590 nm sibling: the per-well fits the pairwise response-surface grid (Figure 7)
    # is built from (#595). Unregistered until #720 registered its consumer. Re-recorded
    # 2026-09-10 the same way as the 740 nm table: the 2026-09-03 file predated #691/#695,
    # the current producer adds max_slope_od_per_h, all 17 shared columns identical within
    # rtol 1e-6 (checked before the overwrite), and the grid's outputs are byte-identical
    # before and after.
    E(
        entity(
            "ent:r2_kinetic_fits_590",
            "Round-2 per-well Gompertz kinetic fits (590 nm)",
            "STATISTIC",
            path="outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv",
            generated_by="act:r2_kinetic_fits_590",
            derived_from=[f"ent:r2_biolog_raw_{i}" for i in range(1, 5)],
            retention_tier="ARCHIVAL",
            description=(
                "Same fitter as ent:r2_kinetic_fits on the 590 nm channel the project reports "
                "as primary: 292 wells, 18 columns (17 shared with the 740 nm table plus "
                "max_slope_od_per_h since #691). Input to act:r2_response_surface_grid_nested_cv."
            ),
        )
    )
    A(
        activity(
            "act:r2_kinetic_fits_590",
            "Fit Gompertz growth curves to round-2 kinetic reads at 590 nm",
            "MODELING",
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="LEARN",
            used=[f"ent:r2_biolog_raw_{i}" for i in range(1, 5)] + ["ent:r2_well_assignment"],
            generated=["ent:r2_kinetic_fits_590"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "wavelength", "value": "590", "source": "fit_kinetic_curves.py --wavelength"},
            ],
            replay=replay(
                f"uv run python scripts/fit_kinetic_curves.py {R2_GROWTH} "
                "--wavelength 590 --output outputs/round2_kinetic_fits_590",
                "env:mga_current_2026_07",
                expected_outputs=["ent:r2_kinetic_fits_590"],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-06,
                absolute_tolerance=1e-09,
                obstacles=[
                    "Non-linear least squares converges to within solver tolerance; the last "
                    "significant digits depend on the SciPy version.",
                ],
            ),
        )
    )

    # --- LEARN: multi-objective analysis ---------------------------------
    E(
        entity(
            "ent:r2_pareto_3way",
            "Round-2 three-way Pareto frontier (t2 endpoint)",
            "STATISTIC",
            path="outputs/round2_3way_pareto/pareto_3way.tsv",
            generated_by="act:r2_pareto",
            derived_from=["ent:r2_growth_statistics", "ent:r2_nd_statistics"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_joined_t2",
            "Round-2 joined per-condition means at t2",
            "STATISTIC",
            path="outputs/round2_3way_pareto/joined_t2_means.tsv",
            generated_by="act:r2_pareto",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_pareto",
            "Compute the round-2 three-way Pareto frontier",
            "OPTIMIZATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description="Non-dominated sorting over growth, Nd depletion and the 590 nm OD channel at the t2 endpoint (this three-way frontier was later RETIRED; 590 nm is a plain OD channel, not redox).",
            # ent:r2_redox_growth_stats added with #101: the third objective (Abs590)
            # is read from the redox-named directory, which previously had no entity.
            used=["ent:r2_growth_statistics", "ent:r2_nd_statistics",
                  "ent:r2_redox_growth_stats"],
            generated=["ent:r2_pareto_3way", "ent:r2_joined_t2"],
            was_associated_with=["agent:mga"],
            parameters=[
                {
                    "name": "endpoint_timepoint",
                    "value": "t2",
                    "source": "CLI flag --endpoint-timepoint",
                    "note": "t2 (6 h) chosen because t1 is unequilibrated. CORRECTED 2026-08-03: t1 and t2 BOTH have paired abiotic controls (340/340 each); only t3 lacks one.",
                }
            ],
            replay=replay(
                # --allow-mismatched-axes is REQUIRED here and is not a workaround. This activity
                # produced the RETRACTED three-way frontier, which paired Biolog biomass with
                # arsenazo Nd across two plates and two time bases. The script now refuses that
                # pairing by default so nobody reproduces it by accident; replaying this
                # historical activity is the one case where reproducing it is the point, so the
                # intent is stated in the command rather than left implicit.
                "uv run python scripts/three_way_pareto_round2.py --endpoint-timepoint t2 "
                "--allow-mismatched-axes",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_pareto_3way", "ent:r2_joined_t2"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_mc_membership",
            "Monte-Carlo Pareto membership frequencies",
            "STATISTIC",
            path="outputs/round2_mc_pareto/mc_pareto_membership.tsv",
            generated_by="act:r2_mc_pareto",
            derived_from=["ent:r2_pareto_3way"],
            retention_tier="ARCHIVAL",
        )
    )
    # ---------------------------------------------------------------
    # Corrected growth axis (2026-07-27). The published frontier paired 24 h
    # Biolog biomass with 6 h arsenazo Nd; the wet-lab operator confirmed the
    # correct pairing is the arsenazo plate's OWN 600 nm read, same culture, same
    # timepoints. These activities are the corrected analysis and supersede the
    # ones above.
    # ---------------------------------------------------------------

    # Modality sidecars. ADDED 2026-07-29 (issue #99): these existed on disk for one of
    # five adapter output directories and no gate noticed, because they were in no
    # activity's expected_outputs — so "25 of 25 VERIFIED" said nothing about whether the
    # declaration that lets a reader resolve a column to a wavelength was present at all.
    # A missing sidecar degrades silently to "no declaration", which is the state issue #84
    # existed to end, so it has to be an artifact of record like the data beside it.
    for _eid, _label, _dir, _act in (
        ("ent:r2_growth_modality", "Round-2 growth modality sidecar (740 nm)",
         R2_OUT, "act:r2_adapt_growth"),
        ("ent:r2_nd_modality", "Round-2 Nd modality sidecar (660 nm arsenazo)",
         R2_ND_OUT, "act:r2_adapt_nd"),
        ("ent:r2_samewell_modality", "Round-2 same-well growth modality sidecar (600 nm)",
         R2_SAMEWELL_OUT, "act:r2_adapt_growth_samewell"),
        # #101: the last two of the five adapter directories, previously unmodelled.
        ("ent:r2_redox_modality", "Round-2 590 nm channel modality sidecar",
         R2_REDOX_OUT, "act:r2_adapt_redox"),
        ("ent:r2_t369_modality", "Round-2 t369 time-aligned growth modality sidecar (740 nm)",
         R2_T369_OUT, "act:r2_adapt_growth_t369"),
    ):
        E(
            entity(
                _eid,
                _label,
                "MANIFEST",
                path=f"{_dir}/measurement_modality.yaml",
                generated_by=_act,
                retention_tier="ARCHIVAL",
            )
        )

    E(
        entity(
            "ent:r2_samewell_growth_stats",
            "Round-2 growth statistics from the arsenazo plate's own 600 nm read",
            "PROCESSED_DATA",
            path=(
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_samewell_od600_experimental_analysis_absolute/"
                "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
                "_replicate_statistics_absolute.tsv"
            ),
            generated_by="act:r2_adapt_growth_samewell",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_samewell_growth_processed",
            "Round-2 per-well growth (arsenazo plate 600 nm OD600), processed",
            "PROCESSED_DATA",
            path=(
                "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_samewell_od600_experimental_analysis_absolute/"
                "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
                "_processed_data_absolute.tsv"
            ),
            generated_by="act:r2_adapt_growth_samewell",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_adapt_growth_samewell",
            "Build growth statistics from the arsenazo plate's own OD600_net",
            "DATA_ADAPTATION",
            "DETERMINISTIC",
            dbtl_phase="TEST",
            description=(
                "Emits per-condition growth statistics from OD600_net on the arsenazo plate - "
                "the same source culture and the same 3/6/9 h timepoints as the Nd readout, "
                "split into two preparations (the 660 nm read is dye-processed, the 600 nm "
                "one is not) - which is what 'same-well' is shorthand for. The Biolog "
                "path reads a different physical plate on a different time base, and the "
                "operator confirmed the two are also differently aerated (the Biolog Odin does "
                "not shake; the arsenazo plate was shaken), so their early growth is not "
                "comparable even at matched timepoints."
            ),
            used=["ent:r2_nd_predictions"],
            generated=["ent:r2_samewell_growth_stats", "ent:r2_samewell_growth_processed", "ent:r2_samewell_modality"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/build_round2_replicate_statistics.py growth-samewell "
                "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_samewell_growth_stats", "ent:r2_samewell_growth_processed", "ent:r2_samewell_modality"],
                key_exclusions=[_sidecar_attribution_exclusion(
                    "ent:r2_samewell_modality", f"{R2_SAMEWELL_OUT}/measurement_modality.yaml")],
                bound_source_files=[MODALITY_REGISTRY],
            ),
        )
    )

    E(
        entity(
            "ent:r2_mc_membership_samewell",
            "Monte-Carlo Pareto membership on the corrected same-well growth axis",
            "STATISTIC",
            path="outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv",
            generated_by="act:r2_mc_pareto_samewell",
            derived_from=["ent:r2_samewell_growth_stats", "ent:r2_nd_statistics"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_mc_pareto_samewell",
            "Monte-Carlo Pareto analysis on the corrected same-well growth axis",
            "OPTIMIZATION",
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "The published Monte-Carlo analysis recomputed with growth and Nd taken from "
                "the same culture at the same timepoints. This SUPERSEDES act:r2_mc_pareto. The "
                "sole stable winner changes: MPOB_058 falls 0.922 -> 0.278 and is displaced by "
                "MPOB_020 (0.076 -> 0.871). MPOB_008 is unchanged (0.677 -> 0.667) and is the "
                "one robust carry-over. The baseline reproduced byte-for-byte before the "
                "recomputation, so the difference is attributable to the growth axis alone."
            ),
            used=["ent:r2_samewell_growth_stats", "ent:r2_nd_statistics"],
            generated=["ent:r2_mc_membership_samewell"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "n_samples", "value": "1000", "source": "CLI default --n-samples"},
                {"name": "endpoint_timepoint", "value": "t2", "source": "CLI default"},
                {
                    "name": "growth_axis",
                    "value": "same-well OD600_net (600 nm), arsenazo plate",
                    "source": "Operator confirmation 2026-07-27",
                },
            ],
            replay=replay(
                "uv run python scripts/mc_pareto_round2.py --seed 0 --n-samples 1000 "
                "--endpoint-timepoint t2 --no-abs590 "
                "--od600 outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran"
                "_samewell_od600_experimental_analysis_absolute/"
                "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600"
                "_replicate_statistics_absolute.tsv "
                "--output-dir outputs/round2_mc_pareto_samewell",
                "env:mga_round2_2026_05",
                seeds=[
                    {
                        "name": "mc_perturbation",
                        "value": 0,
                        "scope": "numpy.random.default_rng",
                        "note": "CLI default --seed 0.",
                    }
                ],
                expected_outputs=["ent:r2_mc_membership_samewell"],
            ),
            supersedes="act:r2_mc_pareto",
            supersession_reason=(
                "The superseded run paired 24 h Biolog biomass with 6 h arsenazo Nd. The "
                "wet-lab operator confirmed on 2026-07-27 that growth must come from the same "
                "sample as the Nd: 'when analyzing arsenazo assay, please use OD600 values that "
                "come from the same sample.'"
            ),
        )
    )

    # #101 (PR #394 review): the axis-B Monte-Carlo run. compare_round2_growth_axis.py
    # reads outputs/round2_mc_pareto_t369biolog/mc_pareto_membership.tsv as one of its
    # three MC inputs, but the run that produced it existed only in shell history — the
    # exact defect class this issue is about, one level up the graph.
    E(
        entity(
            "ent:r2_mc_membership_t369",
            "Monte-Carlo Pareto membership on the time-aligned Biolog 740 nm axis (axis B)",
            "STATISTIC",
            path="outputs/round2_mc_pareto_t369biolog/mc_pareto_membership.tsv",
            generated_by="act:r2_mc_pareto_t369",
            derived_from=["ent:r2_t369_growth_stats", "ent:r2_nd_statistics"],
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_mc_pareto_t369",
            "Monte-Carlo Pareto analysis on the time-aligned Biolog 740 nm axis",
            "OPTIMIZATION",
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "The Monte-Carlo analysis run on axis B of the growth-axis comparison: "
                "Biolog 740 nm biomass resampled at the arsenazo run's 3/6/9 h time base "
                "(ent:r2_t369_growth_stats) against the same Nd statistics. One of the "
                "three MC inputs act:r2_growth_axis_comparison reads; it does not "
                "supersede anything — it exists so the axis decision compares like with "
                "like across all three candidate growth axes. ARTIFACT REGENERATED "
                "2026-08-07 (#101/PR #394): the original membership file predated the "
                "#84 column rename — its header read OD600_* while holding 740 nm data, "
                "the exact contradiction #84 exists to end. A scratch-dir canary showed "
                "every data value byte-identical under the recorded command; only the "
                "header changed (now Abs740_*). Its sole recorded consumer reads only "
                "Condition_ID and pareto_frequency, and the downstream growth-axis "
                "report replays byte-identical after the regeneration."
            ),
            used=["ent:r2_t369_growth_stats", "ent:r2_nd_statistics"],
            generated=["ent:r2_mc_membership_t369"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "n_samples", "value": "1000", "source": "CLI default --n-samples"},
                {"name": "endpoint_timepoint", "value": "t2", "source": "CLI default"},
                {
                    "name": "growth_axis",
                    "value": "Biolog 740 nm resampled at 3/6/9 h (axis B)",
                    "source": "compare_round2_growth_axis.py GROWTH_AXES",
                },
            ],
            replay=replay(
                "uv run python scripts/mc_pareto_round2.py --seed 0 --n-samples 1000 "
                "--endpoint-timepoint t2 --no-abs590 "
                f"--od600 {R2_T369_OUT}/"
                "v10_maxprooptblock_long__round2_results_t369"
                "_replicate_statistics_absolute.tsv "
                "--output-dir outputs/round2_mc_pareto_t369biolog",
                "env:mga_round2_2026_05",
                seeds=[
                    {
                        "name": "mc_perturbation",
                        "value": 0,
                        "scope": "numpy.random.default_rng",
                        "note": "CLI default --seed 0.",
                    }
                ],
                expected_outputs=["ent:r2_mc_membership_t369"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_growth_axis_report",
            "Growth-axis comparison: which cell-density measurement pairs with Nd",
            "REPORT",
            path="outputs/round2_growth_axis_comparison/GROWTH_AXIS_REPORT.md",
            generated_by="act:r2_growth_axis_comparison",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_growth_axis_comparison",
            "Compare the three candidate growth axes against the Nd readout",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Quantifies why the same-well axis is the correct one. CORRECTED 2026-07-27: "
                "an earlier version of this activity claimed the Biolog 740 nm carries NO "
                "condition signal at 6-9 h, citing F = 0.70 / 0.76. That statistic was not an "
                "F - it ignored replicate counts and mixed the 16-replicate control in with "
                "4-replicate conditions. Proper one-way ANOVA on per-well data shows the "
                "Biolog signal is WEAK BUT REAL on absolute absorbance (6 h F(68,207) = 1.70, "
                "p = 0.0025) and STRONG on the within-well increment 6h-3h (F = 16.30, "
                "p = 1.4e-54), because the Biolog exports are raw and unblanked so absolute "
                "740 nm is dominated by media background. The same-well OD600_net is preferred "
                "because it is physically paired with the Nd readout and because the operator "
                "instructed that pairing - NOT because the Biolog is empty. The deeper finding "
                "is unchanged: round 2 never measured growth and Nd together at a timepoint "
                "where growth had developed."
            ),
            used=[
                "ent:r2_growth_statistics",
                # ent:r2_t369_growth_stats and ent:r2_mc_membership_t369 added with
                # #101: axis B reads the time-aligned t369 statistics and its MC
                # membership, neither of which previously had an entity.
                "ent:r2_t369_growth_stats",
                "ent:r2_samewell_growth_stats",
                "ent:r2_mc_membership",
                "ent:r2_mc_membership_t369",
                "ent:r2_mc_membership_samewell",
            ],
            generated=["ent:r2_growth_axis_report"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/compare_round2_growth_axis.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_growth_axis_report"],
            ),
        )
    )

    for eid, label, rel in (
        ("ent:r2_metric_definitions",
         "Metric-sensitivity table: the measures and their principledness scores",
         "outputs/round2_metric_sensitivity/metric_definitions.tsv"),
        ("ent:r2_metric_ranks",
         "Metric-sensitivity: per-condition rank under every measure",
         "outputs/round2_metric_sensitivity/condition_ranks_by_metric.tsv"),
        ("ent:r2_metric_concordance",
         "Metric-sensitivity: Kendall tau between every pair of measures",
         "outputs/round2_metric_sensitivity/kendall_concordance.tsv"),
        ("ent:r2_metric_jaccard",
         "Metric-sensitivity: top-5 winner-set overlap between measures",
         "outputs/round2_metric_sensitivity/top5_jaccard.tsv"),
        ("ent:r2_metric_report",
         "Metric-sensitivity report (manuscript-facing)",
         "outputs/round2_metric_sensitivity/METRIC_SENSITIVITY_REPORT.md"),
        # The per-condition table behind the CONFIRMATORY result. Added 2026-07-31: the
        # report carrying the aggregate count was pinned and the table underneath it was
        # not, so the number a reader would check against was outside the provenance graph.
        ("ent:r2_primary_dunnett",
         "Per-condition Dunnett vs own-plate control on the primary endpoint",
         "outputs/round2_metric_sensitivity/primary_endpoint_dunnett.tsv"),
        # NOTE metric_sensitivity_baseline.json is deliberately NOT modelled here. It is
        # tracked at the repo root, and the replay harness backs up the DIRECTORY
        # containing each expected output — so listing a root-level file makes it attempt
        # to copy the entire working tree (it fails on the repo's dangling
        # copilot-instructions symlinks). The unmodelled-write concern that prompted this
        # is instead fixed at the source: the analysis no longer writes the baseline unless
        # asked with --write-baseline, which the `just metric-sensitivity` recipe passes and
        # the replay command does not. The replay therefore writes only under outputs/.
    ):
        E(
            entity(
                eid, label,
                # STATISTIC, not an invented "ANALYSIS_OUTPUT" — these are computed
                # summary statistics over the campaign's measurements. The schema's enum
                # rejected the made-up value, which is the gate doing its job.
                "REPORT" if rel.endswith(".md") else "STATISTIC",
                path=rel,
                generated_by="act:r2_metric_sensitivity",
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_metric_sensitivity",
            "Rank round-2 media under every available growth measure",
            "STATISTICAL_ANALYSIS",
            # SEEDED_STOCHASTIC since 2026-07-31, not DETERMINISTIC. The confirmatory
            # Dunnett integrates the multivariate-t null by Monte Carlo; unseeded it moved
            # MPOB_019's p between 0.001 and 0.002 between runs and broke bytewise replay.
            # It is seeded (DUNNETT_SEED = 20260731 in analysis/metric_sensitivity.py), so
            # it replays exactly -- but declaring it DETERMINISTIC would claim reproducibility
            # that comes from the seed rather than from the computation.
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "The sensitivity panel for gap:metric_heterogeneity_across_layers: fourteen "
                "measures ranked over the round-2 field - NOT one common universe, since "
                "the R2 >= 0.9 gate drops three conditions from the two fitted measures "
                "(7 measures rank 69, 2 rank 66, 5 rank only the 6 in the 48-well check). "
                "Said 'the same 69 conditions' until 2026-07-29. Agreement is reported per "
                "candidate universe and each measure scored against an explicit rubric. "
                "Registered as a REPLAYABLE activity on 2026-07-29 in response to issue #91, "
                "which observed that its outputs are manuscript-facing but live under "
                "gitignored outputs/ with nothing verifying them - so a fresh checkout could "
                "not reproduce the quoted values and nothing would notice if they changed. "
                "SEEDED_STOCHASTIC, corrected 2026-07-31 - this description said "
                "'Deterministic despite containing Monte-Carlo work' and the class agreed "
                "until the confirmatory Dunnett was added. Two seeded RNGs now: "
                "tier_robustness, and scipy's multivariate-t integration inside "
                "dunnett_vs_control. Both are seeded precisely so the numbers the report "
                "quotes do not move between runs - but reproducibility that comes from a "
                "seed is not determinism, and calling it that hides what a reader would "
                "need to re-derive the result. "
                "NOTE the corrections this activity has already undergone, all from the PR #88 "
                "review: it ranked on a raw unblanked integral, presented a fitted slope as a "
                "specific growth rate, pooled concordance across incomparable candidate "
                "universes, and reported a weights-only robustness check whose result was an "
                "algebraic identity. A replay verifies the CURRENT definitions reproduce; it "
                "says nothing about whether they are the right ones, which is what review is "
                "for."
            ),
            used=[
                "ent:r2_kinetic_fits",
                "ent:r2_kinetic_fits_590",
                "ent:r2_samewell_growth_stats",
                "ent:r2_48well_validation_table",
                "ent:r2_condition_rollup",
            ],
            generated=[
                "ent:r2_metric_definitions",
                "ent:r2_metric_ranks",
                "ent:r2_metric_concordance",
                "ent:r2_metric_jaccard",
                "ent:r2_metric_report",
                "ent:r2_primary_dunnett",
            ],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/build_metric_sensitivity_table.py",
                "env:mga_round2_2026_05",
                seeds=[
                    {
                        "name": "dunnett_multivariate_t_integration",
                        "value": 20260731,
                        "scope": "numpy.random.default_rng passed to scipy.stats.dunnett",
                        "note": (
                            "DUNNETT_SEED in src/microgrowagents/analysis/"
                            "metric_sensitivity.py. scipy integrates the multivariate-t "
                            "null by Monte Carlo; unseeded, MPOB_019's p moved between "
                            "0.001 and 0.002 across runs and broke bytewise replay. The "
                            "verifier refused to accept SEEDED_STOCHASTIC without this "
                            "record, which is the schema doing its job."
                        ),
                    }
                ],
                # ALL generated artifacts, including the manuscript-facing report and the
                # tracked baseline. The replay harness derives both its comparison set and
                # its backup/restore set from this list, so anything omitted is neither
                # verified nor protected — and the baseline is a tracked root file.
                expected_outputs=[
                    "ent:r2_metric_definitions",
                    "ent:r2_metric_ranks",
                    "ent:r2_metric_concordance",
                    "ent:r2_metric_jaccard",
                    "ent:r2_metric_report",
                    "ent:r2_primary_dunnett",
                ],
            ),
        )
    )

    E(
        entity(
            "ent:r2_mc_report",
            "Monte-Carlo Pareto stability report",
            "REPORT",
            path="outputs/round2_mc_pareto/MC_PARETO_REPORT.md",
            generated_by="act:r2_mc_pareto",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_mc_pareto",
            "Uncertainty-aware Monte-Carlo Pareto analysis",
            "OPTIMIZATION",
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "Perturbs each condition's measurements by its replicate sigma and recomputes the "
                "frontier, reporting how often each condition remains non-dominated."
            ),
            used=["ent:r2_growth_statistics", "ent:r2_nd_statistics", "ent:r2_pareto_3way"],
            generated=["ent:r2_mc_membership", "ent:r2_mc_report"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "n_samples", "value": "1000", "source": "CLI default --n-samples"},
                {"name": "endpoint_timepoint", "value": "t2", "source": "CLI default"},
            ],
            status="SUPERSEDED",
            replay=replay(
                "uv run python scripts/mc_pareto_round2.py --seed 0 --n-samples 1000 "
                "--endpoint-timepoint t2 --no-abs590",
                "env:mga_round2_2026_05",
                seeds=[
                    {
                        "name": "mc_perturbation",
                        "value": 0,
                        "scope": "numpy.random.default_rng",
                        "note": "CLI default --seed 0; drives every replicate-sigma draw.",
                    }
                ],
                expected_outputs=["ent:r2_mc_membership"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_precipitation_risk",
            "Per-condition NdPO4 precipitation-risk scores",
            "STATISTIC",
            path="outputs/round2_precipitation_risk/per_condition_risk.tsv",
            generated_by="act:r2_precipitation_model",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_expert_prior_ln_phosphate",
            "Expert prior: lanthanide-phosphate precipitation in the medium",
            "CURATED_INPUT",
            external_location=(
                "Email thread 'REE toxicity limits', message from N. Cecilia Martinez-Gomez, "
                "2026-03-18 (project correspondence, not archived in this repository)"
            ),
            availability="EXTERNAL",
            frozen=True,
            freeze_rationale=(
                "A judgement delivered once, in correspondence. Immutable by nature, and held "
                "outside this repository - but the underlying claim is now CHECKABLE against a "
                "citable publication (Oliva et al. 2024, DOI 10.3390/microorganisms12081531; "
                "NdPO4 solubility in Poitrasson et al. 2004, DOI 10.1016/j.gca.2003.12.010), "
                "so gap:r2_expert_priors_uncheckable is CLOSED. The correspondence itself "
                "remains external; the science it asserts no longer rests on this record alone."
            ),
            description=(
                "Warned that higher lanthanide concentrations form phosphate precipitates in the "
                "medium. This is the origin of the precipitation hypothesis; it predates the "
                "Q/Ksp model by roughly two months."
            ),
        )
    )
    E(
        entity(
            "ent:r2_nd_pqq_reference",
            "Archived citation: lanthanide-PQQ precipitation (DOI 10.1002/chem.202002653)",
            "CURATED_INPUT",
            path="data/references/nd_pqq_precipitation_reference.yaml",
            frozen=True,
            freeze_rationale=(
                "Citation record archived 2026-07-25 so the Nd-PQQ expert prior is checkable "
                "from the repository rather than only from correspondence."
            ),
            retention_tier="ARCHIVAL",
            description=(
                "DOI, URL, verbatim abstract excerpt, and the provenance of how the reference "
                "entered the project. A citation record rather than the PDF: the repository does "
                "not track PDFs and the article is paywalled. Records that Nd is an EARLY "
                "lanthanide, the class the paper reports as preferentially complexing with PQQ."
            ),
        )
    )
    E(
        entity(
            "ent:r2_expert_prior_nd_pqq",
            "Expert prior: Nd-PQQ precipitation crosstalk",
            "CURATED_INPUT",
            external_location=(
                "Email thread 'discussing concentration range revisions', message from the "
                "bench operator, 2026-04-08, citing a published Nd-PQQ precipitation study "
                "(project correspondence, not archived in this repository)"
            ),
            availability="EXTERNAL",
            frozen=True,
            freeze_rationale="As above — correspondence, external to this repository.",
            description=(
                "Flagged published evidence of lanthanide precipitation with PQQ, raising the "
                "possibility of Nd x PQQ crosstalk in the medium."
            ),
        )
    )
    A(
        activity(
            "act:r2_precipitation_hypothesis",
            "Adopt lanthanide-precipitation as a candidate explanation for Nd depletion",
            "CURATION",
            "HUMAN_JUDGEMENT",
            dbtl_phase="LEARN",
            description=(
                "Domain-expert correspondence raised lanthanide-phosphate precipitation, and "
                "Nd x PQQ crosstalk, as chemical confounds for the arsenazo Nd readout. The "
                "decision to formalise this as a Q/Ksp screen — rather than treat depletion as "
                "biological by default — was taken on that basis."
            ),
            started_at="2026-03-18T00:00:00",
            ended_at="2026-04-08T00:00:00",
            used=["ent:r2_expert_prior_ln_phosphate", "ent:r2_expert_prior_nd_pqq"],
            generated=[],
            was_associated_with=[
                "agent:expert_martinez_gomez",
                "agent:expert_naseem",
                "agent:analyst",
            ],
            nondeterminism={
                "kind": "HUMAN_DECISION",
                "description": (
                    "Expert judgement about which chemical confound is worth modelling. Another "
                    "expert might have prioritised a different mechanism, or none."
                ),
                "verification_strategy": (
                    "Both priors are general solution-chemistry claims that are independently "
                    "checkable against the published literature, and the second cites a specific "
                    "paper. Neither depends on this project's data, so a reviewer can assess them "
                    "without the correspondence itself."
                ),
                "frozen_outputs": [],
                "downstream_determinism_restored": True,
                "human_decision": {
                    "decision": (
                        "Treat lanthanide precipitation as a candidate explanation for Nd "
                        "depletion and screen it with a Q/Ksp solubility model."
                    ),
                    "rationale": (
                        "Two independent expert signals — Ln-phosphate precipitation at elevated "
                        "Nd, and Nd-PQQ crosstalk — indicated that medium depletion could be "
                        "chemical rather than biological."
                    ),
                    "alternatives_considered": [
                        "Attribute all Nd depletion to biological uptake",
                        "Defer the question until cell-pellet ICP-MS is available",
                        "Model Nd-PQQ crosstalk instead of Nd-phosphate",
                    ],
                    "decided_by": "agent:analyst",
                    "decided_at": "2026-04-08T00:00:00",
                    "review_status": "REVIEWED_ACCEPTED",
                    "evidence_refs": [
                        "ent:r2_expert_prior_ln_phosphate",
                        "ent:r2_expert_prior_nd_pqq",
                    ],
                },
                "expected_variation": "Which confound is prioritised is expert-dependent.",
            },
        )
    )
    # NOTE (#313): PRECIPITATION_RISK_REPORT.md is NOT modeled as an entity here. It is a
    # hand-authored narrative summary (gitignored, recovered from git history), NOT an output
    # of this deterministic Q/Ksp model — the model writes per_condition_risk.tsv +
    # pareto_winner_risk_table.md (see analyze_round2_precipitation_risk.py). Declaring it
    # generated_by a DETERMINISTIC activity let the replay pass without ever producing it.
    A(
        activity(
            "act:r2_precipitation_model",
            "Predict NdPO4 precipitation risk from a Q/Ksp solubility model",
            "MODELING",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description="Ion-product-over-solubility-product scoring of each condition's phosphate and Nd levels.",
            used=["ent:r2_joined_t2", "ent:r2_design_matrix"],
            generated=["ent:r2_precipitation_risk"],
            informed_by=["act:r2_precipitation_hypothesis"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/analyze_round2_precipitation_risk.py --endpoint-timepoint t2",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_precipitation_risk"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_abiotic_diagnostics",
            "Per-condition abiotic drift diagnostics",
            "STATISTIC",
            path="outputs/round2_abiotic_correction/per_condition_abiotic_diagnostics.tsv",
            generated_by="act:r2_abiotic_correction",
            derived_from=["ent:r2_nd_abiotic"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_abiotic_report",
            "Abiotic-correction diagnostic report",
            "REPORT",
            path="outputs/round2_abiotic_correction/ABIOTIC_DIAGNOSTIC_REPORT.md",
            generated_by="act:r2_abiotic_correction",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_abiotic_correction",
            "Test the precipitation model against paired abiotic controls",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Correlates observed t1-to-t2 abiotic absorbance drift against the model's "
                "predicted precipitation-risk ranking."
            ),
            used=["ent:r2_nd_abiotic", "ent:r2_precipitation_risk"],
            generated=["ent:r2_abiotic_diagnostics", "ent:r2_abiotic_report"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/analyze_round2_abiotic_correction.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_abiotic_diagnostics"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_t2_biology",
            "Per-condition paired biology signal at t2",
            "STATISTIC",
            path="outputs/round2_t2_paired_biology/per_condition_signal.tsv",
            generated_by="act:r2_t2_paired_biology",
            derived_from=["ent:r2_nd_abiotic"],
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_t2_biology_report",
            "Paired-biology report at t2",
            "REPORT",
            path="outputs/round2_t2_paired_biology/T2_PAIRED_BIOLOGY_REPORT.md",
            generated_by="act:r2_t2_paired_biology",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_t2_paired_biology",
            "Compute (biotic - abiotic) Nd depletion at t2",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description="Subtracts the paired no-cell control from each condition to isolate the biological signal.",
            used=["ent:r2_nd_abiotic", "ent:r2_mc_membership"],
            generated=["ent:r2_t2_biology", "ent:r2_t2_biology_report"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/analyze_round2_t2_paired_biology.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_t2_biology"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_double_winners",
            "Same-well cross-cluster double winners (observed wells)",
            "STATISTIC",
            path="outputs/round2_double_winners/double_winners.tsv",
            generated_by="act:r2_double_winners",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_double_winners",
            "Same-well per-well intersection of top-growth and top-Nd clusters (#241)",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "SAME-WELL, on OBSERVED wells (#241; rewritten per #301/#302). Reads the "
                "arsenazo plate's own 600 nm OD600 per-well processed data "
                "(ent:r2_samewell_growth_processed) and its arsenazo Nd per-well processed data "
                "(ent:r2_nd_processed), merges them 1:1 on (Condition_ID, Replicate, Plate, "
                "Well), clusters each modality's observed wells internally (deterministic Ward), "
                "and counts a condition's wells that are in the top growth cluster AND the top Nd "
                "cluster at the SAME well. Compares against the same-well deterministic Pareto "
                "winners (ent:r2_mc_membership_samewell), not the retired cross-plate pareto_3way. "
                "The prior version used ent:r2_clusters (synthetic replicates) + ent:r2_pareto_3way "
                "and is withdrawn."
            ),
            used=[
                "ent:r2_samewell_growth_processed",
                "ent:r2_nd_processed",
                "ent:r2_mc_membership_samewell",
            ],
            generated=["ent:r2_double_winners"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/join_round2_double_winners.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_double_winners"],
                comparison_method="SET_EQUALITY",
            ),
        )
    )

    E(
        entity(
            "ent:r2_round_comparison",
            "Round-1 vs round-2 growth comparison table",
            "STATISTIC",
            path="outputs/round1_vs_round2/growth_compare.tsv",
            generated_by="act:r2_round_comparison",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_reproducibility_report",
            "Round-1 vs round-2 reproducibility report",
            "REPORT",
            path="outputs/round1_vs_round2/REPRODUCIBILITY_REPORT.md",
            generated_by="act:r2_round_comparison",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_round_comparison",
            "Compare round-1 and round-2 condition rankings",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description="Rank correlation of per-condition growth and Nd values across the two rounds.",
            used=["ent:r2_growth_statistics", "ent:r2_nd_statistics"],
            generated=["ent:r2_round_comparison", "ent:r2_reproducibility_report"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/compare_round1_vs_round2.py --endpoint-timepoint t2 "
                # Added 2026-07-29 with the wavelength join guard. This comparison
                # deliberately crosses 600 nm (round 1) and 740 nm (round 2 Biolog);
                # the guard now requires that to be stated rather than assumed, and
                # only the rank statistics from it are quoted.
                "--allow-cross-wavelength",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_round_comparison"],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-09,
            ),
        )
    )

    # --- LEARN: interpretation and next-round recommendations ------------
    E(
        entity(
            "ent:r2_48well_raw",
            "Orthogonal 48-well validation — raw plate-reader export",
            "RAW_MEASUREMENT",
            path="data/experimental/round2_validation/48well/05222026_top5_media_dbtl1.xlsx",
            generated_by="act:r2_validation_48well_measurement",
            frozen=True,
            freeze_rationale=(
                "Unmodified instrument export; the physical run cannot be replayed. Supplied by "
                "the wet-lab team 2026-07-26 and deposited at the path REPRODUCIBILITY.md had "
                "always cited."
            ),
            retention_tier="ARCHIVAL",
            description=(
                "OD600 kinetics, 145 timepoints over ~48 h at 30 C, single 48-well plate. Seven "
                "conditions x 3 wells, the wells of a condition inoculated from one preculture, "
                "plus 8 wells used as blanks. The operator's notes record those 8 wells as left "
                "empty (answers of 2026-12-08); the delivered README calls them media-only "
                "blanks. Obtained from "
                "github.com/saadnaseem/mga_experimental_data_V1 at commit "
                "4f299a769e152561b17ab84e8fda4c72a85667c1."
            ),
            measurement_modality="mod:r2_validation_48well",
        )
    )
    A(
        activity(
            "act:r2_validation_48well_measurement",
            "Orthogonal 48-well shaken-microplate validation",
            "MEASUREMENT",
            "PHYSICAL_EXECUTION",
            dbtl_phase="TEST",
            description=(
                "An independent cultivation-format check on the top MaxPro media: 48-well shaken "
                "microplates rather than the 96-well Biolog PM08 static format. Its purpose is "
                "orthogonality — agreement across formats argues the ranking is not an artefact "
                "of the Biolog cultivation geometry."
            ),
            used=[],
            generated=["ent:r2_48well_raw"],
            was_associated_with=["agent:expert_naseem"],
            wet_lab={
                "operator": "agent:expert_naseem",
                "plate_format": "48-well plate, 6 rows x 8 cols (static read - see note)",
                "instruments": [],
                "deviations": [],
            },
            nondeterminism={
                "kind": "PHYSICAL_PROCESS",
                "description": (
                    "Physical cultivation in a second plate format; not re-executable in silico."
                ),
                "verification_strategy": (
                    "CORRECTED 2026-07-31. This said 'WEAK. The only surviving artifact is a "
                    "rendered figure panel', which stopped being true when the raw workbook "
                    "arrived on 2026-07-26 and gap:r2_48well_raw_data_missing was CLOSED. The "
                    "gap record was updated; this activity was not, so the manifest carried "
                    "both states at once. CURRENT: the raw workbook "
                    "05222026_top5_media_dbtl1.xlsx is held and checksummed, the cleaned CSVs "
                    "regenerate BYTEWISE via act:r2_48well_clean, and Figure 7 is rebuilt from "
                    "data rather than reused as a rendered panel. The cultivation itself "
                    "remains a physical process and so is not re-executable, which is the only "
                    "sense in which this is still unverifiable."
                ),
                "frozen_outputs": [],
                "downstream_determinism_restored": True,
                "expected_variation": "Biological and handling variation between cultivation formats.",
            },
        )
    )
    for eid, label, fname, role in (
        ("ent:r2_48well_clean_script", "48-well cleaning script (collaborator)",
         "clean_omics.py", "CONFIG"),
        ("ent:r2_48well_long", "48-well per-well tidy kinetics",
         "omics_growth_long.csv", "PROCESSED_DATA"),
        ("ent:r2_48well_summary", "48-well per-condition kinetic summary",
         "omics_growth_summary_per_condition.csv", "STATISTIC"),
        ("ent:r2_48well_platemap", "48-well plate map", "plate_map.csv", "CONFIG"),
        ("ent:r2_48well_readme", "48-well data README (collaborator)", "README.md", "REPORT"),
    ):
        E(
            entity(
                eid, label, role,
                path=f"data/experimental/round2_validation/48well/{fname}",
                generated_by=("act:r2_48well_clean" if fname.endswith(".csv") else None),
                derived_from=(["ent:r2_48well_raw"] if fname.endswith(".csv") else None),
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_48well_clean",
            "Clean the 48-well export into tidy kinetics (collaborator script)",
            "DATA_ADAPTATION",
            "DETERMINISTIC",
            dbtl_phase="TEST",
            description=(
                "Blank-subtracts each timepoint against the mean of the 8 blank wells, which the "
                "operator's notes record as left empty (answers of 2026-12-08) and the delivered "
                "README calls media-only, maps wells "
                "to conditions, and derives per-condition kinetics. Verified 2026-07-26: all four "
                "delivered CSVs regenerate BYTEWISE from the raw xlsx."
            ),
            used=["ent:r2_48well_raw", "ent:r2_48well_clean_script"],
            generated=["ent:r2_48well_long", "ent:r2_48well_summary", "ent:r2_48well_platemap"],
            was_associated_with=["agent:expert_naseem"],
            replay=replay(
                "cd data/experimental/round2_validation/48well && uv run python clean_omics.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_48well_long", "ent:r2_48well_summary"],
            ),
        )
    )
    for eid, label, fname, role in (
        ("ent:r2_48well_validation_table", "48-well validation vs control (endpoint + peak)",
         "validation_vs_control.csv", "STATISTIC"),
        ("ent:r2_48well_validation_wells", "48-well per-well endpoint/peak metrics",
         "per_well_metrics.csv", "STATISTIC"),
        ("ent:r2_48well_validation_figure", "48-well validation figure (regenerated)",
         "figure_48well_validation.png", "FIGURE"),
    ):
        E(
            entity(
                eid, label, role,
                path=f"outputs/round2_48well_validation/{fname}",
                generated_by="act:r2_48well_validation",
                derived_from=["ent:r2_48well_long"],
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_48well_validation",
            "Reproduce the 48-well validation figure and percent-change table",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Rebuilds the manuscript's Figure 7 content from raw data for the first time. "
                "Compares each medium against the ctrl_media wells on the same plate (Welch, "
                "n=3). PRIMARY metric is PEAK biomass - the quantity of interest, and what the "
                "v16 recommendation ranked on (max_delta_740_mean) - computed as a spike-robust "
                "peak (max of a centred 5-point rolling median). The raw peak is unusable: "
                "ctrl_media well D6 spikes to 0.869 at ONE of 145 timepoints, giving the control "
                "a peak SD of 0.172. The robust statistic is applied uniformly to every well "
                "rather than dropping the replicate - D6's endpoint is normal, so the well is "
                "sound and only its peak is artefactual. Control peak SD falls 0.172 -> 0.012. "
                "Raw peak and endpoint are also computed so the metric's effect stays visible."
            ),
            used=["ent:r2_48well_long"],
            generated=[
                "ent:r2_48well_validation_table",
                "ent:r2_48well_validation_wells",
                "ent:r2_48well_validation_figure",
            ],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/analyze_round2_48well_validation.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_48well_validation_table"],
            ),
        )
    )
    E(
        entity(
            "ent:r2_figure7_source_image",
            "Supplied composite image for the 48-well validation panel",
            "FIGURE",
            path="outputs/figure5_split/in/image8.png",
            frozen=True,
            freeze_rationale=(
                "A supplied raster with no in-repo generating pipeline; pinned by checksum so the "
                "figure derived from it is at least reproducible from a fixed input."
            ),
            retention_tier="ARCHIVAL",
            description=(
                "Composite of 48-well validation curves plus a percent-change table. ORIGIN "
                "ESTABLISHED 2026-07-25: this is the Figure 5C panel of the MicroGrowAgents "
                "manuscript Google Doc, exported from that document (hence the imageN.png "
                "naming, shared with image3.png). It is author-supplied artwork, NOT script "
                "output. REPRODUCIBILITY.md's attribution to "
                "'scripts/analyze_round2_t2_paired_biology.py --validation-only' is wrong — that "
                "script has no such flag and no validation code path. See "
                "gap:r2_reproducibility_doc_misattributes_figure7."
            ),
        )
    )
    for eid, fmt in (("ent:r2_figure7_png", "png"), ("ent:r2_figure7_pdf", "pdf")):
        E(
            entity(
                eid,
                f"Figure 7 — orthogonal 48-well validation panel ({fmt.upper()})",
                "FIGURE",
                path=f"outputs/figure5_split/figure7_48well_only.{fmt}",
                generated_by="act:r2_figure7_assembly",
                derived_from=["ent:r2_figure7_source_image"],
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_figure7_assembly",
            "Crop the 48-well validation panel into Figure 7",
            "VALIDATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Splits the supplied composite into a standalone figure. This step is fully "
                "reproducible; what precedes it is not."
            ),
            used=["ent:r2_figure7_source_image"],
            generated=["ent:r2_figure7_png", "ent:r2_figure7_pdf"],
            was_associated_with=["agent:mga"],
            replay=replay(
                "uv run python scripts/figures/split_figure5_further.py",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_figure7_png"],
                obstacles=[
                    "The PDF writer (Pillow) stamps a wall-clock /CreationDate, so "
                    "figure7_48well_only.pdf can never match bytewise and is excluded from "
                    "expected_outputs. The PNG carries the same pixels and is checked."
                ],
            ),
        )
    )
    for eid, label, fname, role in (
        ("ent:r2_nd_within_plate_t2", "Within-plate Nd contrast vs ctrl_media (t2)",
         "nd_within_plate_t2.tsv", "STATISTIC"),
        ("ent:r2_nd_within_plate_report", "Within-plate Nd contrast report (t2)",
         "ND_WITHIN_PLATE_REPORT_t2.md", "REPORT"),
    ):
        E(
            entity(
                eid, label, role,
                path=f"outputs/round2_nd_within_plate/{fname}",
                generated_by="act:r2_nd_within_plate",
                derived_from=["ent:r2_nd_predictions"],
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_nd_within_plate",
            "Re-express round-2 Nd as within-plate contrasts against ctrl_media",
            "STATISTICAL_ANALYSIS",
            # Corrected 2026-07-31 from DETERMINISTIC. Its tertiary per-plate Dunnett calls
            # scipy.stats.dunnett, which integrates the multivariate-t null by simulation.
            # The script has seeded it since it was written (DUNNETT_SEED, line ~194) and
            # says so in a comment, but the manifest still classed the activity as
            # deterministic — so the record disagreed with the code it describes.
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "All 69 designed conditions sit on one plate each, so condition and plate are "
                "perfectly confounded and the published absolute-scale ranking cannot separate a "
                "treatment effect from a plate offset. This tests each condition against the "
                "ctrl_media wells on its OWN plate. The primary test runs on raw abs660, which "
                "is calibration-free: the per-plate absorbance-to-uM conversion is a monotone "
                "transform applied identically to every well on the plate, so it cancels in a "
                "within-plate difference. Benjamini-Hochberg across all 69 conditions."
            ),
            used=["ent:r2_nd_predictions"],
            generated=["ent:r2_nd_within_plate_t2", "ent:r2_nd_within_plate_report"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "control_condition", "value": "ctrl_media", "source": "script constant"},
                {"name": "fdr_method", "value": "benjamini-hochberg", "source": "script constant"},
                {"name": "fdr_alpha", "value": "0.10", "source": "script constant"},
                {"name": "primary_scale", "value": "abs660 (calibration-free)",
                 "source": "script design"},
                {"name": "primary_estimator",
                 "value": "PLATE-LOCAL pooled-variance t (per-plate residual SD 0.00438/0.00499/0.00409/0.00540 on 57/54/54/54 df, plates 1-4) + BH. Corrected 2026-07-31: this recorded the GLOBAL pooled model (219 df), which the analysis reports as SECONDARY and which rests on the equal variance across plates that Levene rejects at p = 5.7e-4.",
                 "source": "script design",
                 "note": "corrected 2026-07-26; per-condition Welch had 3-6 df and an unstable denominator"},
                {"name": "dunnett_seed", "value": "20260726", "source": "DUNNETT_SEED constant",
                 "note": "scipy.stats.dunnett integrates by simulation and is stochastic unless seeded"},
            ],
            replay=replay(
                "uv run python scripts/analyze_round2_nd_within_plate.py --timepoint t2",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_nd_within_plate_t2"],
                seeds=[
                    {
                        "name": "dunnett_multivariate_t_integration",
                        "value": 20260726,
                        "scope": "numpy.random.default_rng passed to scipy.stats.dunnett",
                        "note": (
                            "DUNNETT_SEED in scripts/analyze_round2_nd_within_plate.py. The "
                            "seed was in the code from the start and noted in `parameters`, "
                            "but was not recorded as a random_seed on the replay spec, so "
                            "the activity could be - and was - classed DETERMINISTIC. NOTE "
                            "this is a DIFFERENT value from the metric-sensitivity seed "
                            "(20260731); they are independent analyses and neither should "
                            "be changed to match the other."
                        ),
                    }
                ],
            ),
        )
    )
    # ---------------------------------------------------------------
    # Robustness checks alongside (never replacing) the within-plate contrast and
    # the published MC-Pareto analyses, per STATUS.md's hard constraint. #732/#733,
    # registered with ReplaySpecs per #737's requirement (the same rigor #552's
    # audit imposed on Det-MD).
    # ---------------------------------------------------------------
    for eid, label, fname, role in (
        ("ent:r2_plate_blocked_response_surface_t2",
         "Plate-blocked response-surface contrasts vs the within-plate estimator (t2)",
         "plate_blocked_response_surface_t2.tsv", "STATISTIC"),
        ("ent:r2_plate_blocked_response_surface_report",
         "Plate-blocked response-surface report (t2)",
         "PLATE_BLOCKED_RESPONSE_SURFACE_REPORT_t2.md", "REPORT"),
    ):
        E(
            entity(
                eid, label, role,
                path=f"outputs/round2_plate_blocked_response_surface/{fname}",
                generated_by="act:r2_plate_blocked_response_surface",
                derived_from=["ent:r2_nd_predictions"],
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_plate_blocked_response_surface",
            "OLS response surface (six factors + C(Plate)) alongside the within-plate Nd contrast",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "act:r2_nd_within_plate compares each condition only to its own plate's "
                "ctrl_media, using that condition's 4 wells and its own plate's 4 controls. This "
                "fits abs660 ~ six z-scored factors + C(Plate) on all 292 wells at once, so a "
                "condition's estimated effect borrows information from every other condition's "
                "wells too, through the six shared factor coefficients -- the classical "
                "equivalent of a reviewer-proposed GP additive kernel (factors + plate block). "
                "R^2 = 0.329; joint F-test that Plate matters at all, p = 0.86 (no residual "
                "plate effect once factors are in the model). Under the plate-additive model, "
                "6 of 69 conditions beat ctrl_media at q < 0.10 (all favorable), against 0 of 69 "
                "under the pre-designated within-plate primary test; two of the six (MPOB_020, "
                "MPOB_024) are published same-well MC-Pareto winners (act:r2_mc_pareto_samewell). "
                "Complementary, not a replacement: the design still cannot identify a "
                "condition-specific plate interaction, since no condition sits on more than one "
                "plate."
            ),
            used=["ent:r2_nd_predictions"],
            generated=[
                "ent:r2_plate_blocked_response_surface_t2",
                "ent:r2_plate_blocked_response_surface_report",
            ],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "model", "value": "abs660 ~ Phosphates_z + NH4SO4_z + CoCl2_z + "
                 "Succinate_z + Methanol_z + PQQ_z + C(Plate)", "source": "script design"},
                {"name": "factor_scaling", "value": "z-score per factor",
                 "source": "script design",
                 "note": "unscaled condition number was 1.65e5"},
                {"name": "fdr_method", "value": "benjamini-hochberg", "source": "script constant"},
                {"name": "fdr_alpha", "value": "0.10", "source": "script constant"},
            ],
            replay=replay(
                "uv run python scripts/analyze_round2_plate_blocked_response_surface.py "
                "--timepoint t2",
                "env:mga_round2_2026_05",
                expected_outputs=["ent:r2_plate_blocked_response_surface_t2"],
            ),
        )
    )

    for eid, label, fname, role in (
        ("ent:r2_mc_pareto_se_corrected_t2",
         "MC-Pareto SD-vs-SE resampling-scale comparison, published same-well axis (t2)",
         "se_corrected_t2.tsv", "STATISTIC"),
        ("ent:r2_mc_pareto_se_corrected_report",
         "MC-Pareto SD-vs-SE resampling-scale report (t2)",
         "SE_CORRECTED_REPORT_t2.md", "REPORT"),
    ):
        E(
            entity(
                eid, label, role,
                path=f"outputs/round2_mc_pareto_corrected_resampling/{fname}",
                generated_by="act:r2_mc_pareto_se_corrected",
                derived_from=["ent:r2_samewell_growth_stats", "ent:r2_nd_statistics"],
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_mc_pareto_se_corrected",
            "Re-run the published same-well MC-Pareto with SD/sqrt(n) (SE) resampling noise",
            "OPTIMIZATION",
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "act:r2_mc_pareto_samewell samples each condition's (biomass, Nd) from "
                "independent normals scaled by the replicate SD. The activity's own stated "
                "question -- how reliable is the estimated MEAN -- is the textbook SE "
                "(SD/sqrt(Replicate_count)) use case; SD overstates that uncertainty by "
                "sqrt(n) (~2x at n=4). Same files, seed, and sample count as "
                "act:r2_mc_pareto_samewell; only the noise scale differs. Result: MPOB_008 "
                "(0.667 -> 0.827) and MPOB_019 (0.416 -> 0.811) cross the 0.8 stability "
                "threshold under the SE scale; 2/70 conditions overall change classification. "
                "Refuses (raises) if --od600 is pointed at a biomass file from a different "
                "plate run than --nd, the exact mistake outputs/round2_mc_pareto/"
                "RETRACTED_PAIRING.md documents (#737)."
            ),
            used=["ent:r2_samewell_growth_stats", "ent:r2_nd_statistics"],
            generated=["ent:r2_mc_pareto_se_corrected_t2", "ent:r2_mc_pareto_se_corrected_report"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "n_samples", "value": "1000", "source": "CLI default --n-samples"},
                {"name": "endpoint_timepoint", "value": "t2", "source": "CLI default"},
                {"name": "noise_scale", "value": "SD/sqrt(Replicate_count) (SE)",
                 "source": "script design",
                 "note": "computed alongside the original SD scale for direct comparison"},
            ],
            replay=replay(
                "uv run python scripts/mc_pareto_round2_corrected_resampling.py "
                "--mode se-corrected --seed 0 --n-samples 1000 --endpoint-timepoint t2",
                "env:mga_round2_2026_05",
                seeds=[
                    {
                        "name": "mc_perturbation",
                        "value": 0,
                        "scope": "numpy.random.default_rng",
                        "note": "CLI default --seed 0.",
                    }
                ],
                expected_outputs=["ent:r2_mc_pareto_se_corrected_t2"],
            ),
        )
    )

    for eid, label, fname, role in (
        ("ent:r2_mc_pareto_paired_bootstrap_t2",
         "MC-Pareto well-paired nonparametric bootstrap, same-well axis (t2)",
         "paired_bootstrap_t2.tsv", "STATISTIC"),
        ("ent:r2_mc_pareto_paired_bootstrap_report",
         "MC-Pareto well-paired nonparametric bootstrap report (t2)",
         "PAIRED_BOOTSTRAP_REPORT_t2.md", "REPORT"),
    ):
        E(
            entity(
                eid, label, role,
                path=f"outputs/round2_mc_pareto_corrected_resampling/{fname}",
                generated_by="act:r2_mc_pareto_paired_bootstrap",
                derived_from=["ent:r2_nd_predictions"],
                retention_tier="ARCHIVAL",
            )
        )
    A(
        activity(
            "act:r2_mc_pareto_paired_bootstrap",
            "Well-paired nonparametric bootstrap for MC-Pareto stability, same-well axis",
            "OPTIMIZATION",
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "act:r2_mc_pareto_samewell already discloses its independent-per-axis-normal "
                "draw as conservative (not silently wrong). This is the direct answer to that "
                "caveat: resample each condition's own OD600_net + Nd_uM well pairs, from the "
                "SAME rows of ent:r2_nd_predictions, with replacement, and recompute both "
                "metrics from the SAME resampled wells -- no independence assumption (real "
                "correlation, if any, is preserved) and no normality assumption. Deterministic "
                "winner set matches act:r2_mc_pareto_samewell's exactly (MPOB_020/008/019/024). "
                "MPOB_019 and MPOB_008 rise to just under 0.8 under the bootstrap; none cross "
                "it. Reads OD600_net_t2, matching the published axis; an earlier version of "
                "this activity read the un-corrected OD600_biotic_t2 (#737)."
            ),
            used=["ent:r2_nd_predictions"],
            generated=[
                "ent:r2_mc_pareto_paired_bootstrap_t2",
                "ent:r2_mc_pareto_paired_bootstrap_report",
            ],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "n_samples", "value": "1000", "source": "CLI default --n-samples"},
                {"name": "endpoint_timepoint", "value": "t2", "source": "CLI default"},
                {"name": "biomass_column", "value": "OD600_net_t2", "source": "script design",
                 "note": "abiotic-subtracted, matching act:r2_mc_pareto_samewell's growth_axis"},
            ],
            replay=replay(
                "uv run python scripts/mc_pareto_round2_corrected_resampling.py "
                "--mode paired-bootstrap --seed 0 --n-samples 1000 --endpoint-timepoint t2",
                "env:mga_round2_2026_05",
                seeds=[
                    {
                        "name": "well_bootstrap",
                        "value": 0,
                        "scope": "numpy.random.default_rng",
                        "note": "CLI default --seed 0.",
                    }
                ],
                expected_outputs=["ent:r2_mc_pareto_paired_bootstrap_t2"],
            ),
        )
    )

    E(
        entity(
            "ent:r2_interpretation",
            "Round-2 biological interpretation report",
            "REPORT",
            path=f"{R2_OUT}/INTERPRETATION_REPORT.md",
            generated_by="act:r2_interpretation",
            derived_from=["ent:r2_growth_statistics", "ent:r2_clusters"],
            frozen=True,
            freeze_rationale="Language-model-authored prose; pinned by checksum.",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_interpretation_evidence",
            "Round-2 interpretation evidence appendix",
            "REPORT",
            path=f"{R2_OUT}/INTERPRETATION_EVIDENCE.md",
            generated_by="act:r2_interpretation",
            frozen=True,
            freeze_rationale="Cited-evidence appendix backing the interpretation.",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_interpretation",
            "Interpret round-2 results",
            "INTERPRETATION",
            "NONDETERMINISTIC_GENERATIVE",
            dbtl_phase="LEARN",
            started_at="2026-05-10T00:00:00",
            used=[
                "ent:r2_growth_statistics",
                "ent:r2_clusters",
                "ent:r2_pareto_3way",
                "ent:r2_mc_membership",
                "ent:r2_abiotic_diagnostics",
                "ent:r2_t2_biology",
                "ent:r2_reproducibility_report",
            ],
            generated=["ent:r2_interpretation", "ent:r2_interpretation_evidence"],
            was_associated_with=["agent:claude_code", "agent:analyst"],
            nondeterminism={
                "kind": "LLM_GENERATION",
                "description": (
                    "Narrative synthesis across seven deterministic analyses. Which findings are "
                    "foregrounded, and how strongly they are worded, is model-dependent."
                ),
                "verification_strategy": (
                    "An evidence appendix pins every quantitative statement to the artifact it "
                    "came from, and each resulting claim is recorded in this manifest with its "
                    "evidence and falsification test. The refuted precipitation claim is retained "
                    "rather than deleted, so the reasoning history is auditable."
                ),
                "frozen_outputs": ["ent:r2_interpretation", "ent:r2_interpretation_evidence"],
                "downstream_determinism_restored": True,
                "llm_invocation": {
                    "agent_ref": "agent:claude_code",
                    "interface": "Claude Code CLI",
                    "inferred_model": INFERRED_MODEL_MAY_2026,
                    "human_review": {
                        "decision": "Accept, subject to the abiotic-refutation caveat being stated prominently.",
                        "rationale": "The precipitation model was refuted after the first draft and the memo was revised.",
                        "decided_by": "agent:analyst",
                        "review_status": "REVIEWED_MODIFIED",
                    },
                },
                "expected_variation": "Wording, ordering and emphasis.",
                "reproducibility_note": (
                    "Partial user instructions and session IDs are retained; native assistant/tool "
                    "records and full input/context versions remain unresolved. See "
                    "docs/HISTORICAL_ACTIVITY_RECOVERY.md and gap:missing_llm_invocation_detail."
                ),
            },
        )
    )

    for eid, label, filename, note in (
        (
            "ent:r2_v16_design_recommendation",
            "v16 design recommendation (superseded for factor selection)",
            "v16_design_recommendation.md",
            "Original 2026-05-10 synthesis from the t2-endpoint Pareto analysis. FROZEN as "
            "delivered; its 'clean biology' phrasing predates the #292/#305 terminology "
            "correction and should be read per docs/INSTRUMENT_ASSAY_MAP.md Terminology "
            "(arsenazo = soluble-Nd depletion, not confirmed biology) (#307). Its 'OD600' growth "
            "response is the Biolog Abs740 (740 nm) axis - relabeled Abs740 in the tracked docs "
            "(#306); read the 'OD600' biomass values as 740 nm. Its cross-round framing "
            "'measurement-modality drift, not biology drift' (lines 42-43) is WITHDRAWN as "
            "an attribution (#378): claim:r2_modality_drift is CONTESTED - round 2 also "
            "changed the MEDIA, so the comparison is confounded at the design level and "
            "neither modality nor biology can be isolated; anchor-on-round-2-winners "
            "survives on the confounding rationale alone. Its ICP-MS phrasings (lines 164, "
            "193, 207, 218: 'ICP-MS confirmation', 'ICP-MS ... would settle it') are "
            "SUPERSEDED by the #292 terminology correction (#373): an unfractionated "
            "cell-pellet ICP-MS "
            "does not discriminate biology from precipitation; only the paired FRACTIONATED "
            "mass balance attributes the loss (docs/INSTRUMENT_ASSAY_MAP.md Terminology).",
        ),
        (
            "ent:r2_v16_revised_recommendation",
            "v16 revised design recommendation (Option B factors, authoritative — but its LanM assay recommendation is SUPERSEDED, #272)",
            "v16_revised_recommendation.md",
            (
                "⚠️ Authoritative for the FACTOR SELECTION (Option B) only. Its round-3 Nd ASSAY "
                "recommendation (LanM) is SUPERSEDED: the owner chose ARSENAZO for round-3 Nd "
                "(2026-08-06, #272), and its rationale that LanM 'removes' the PQQ constraint is "
                "also wrong (#281) - the PQQ-Nd confound is precipitation that lowers soluble Nd, "
                "so no soluble-only assay (LanM or arsenazo) escapes it; KEEP PQQ variable and "
                "detect precipitation via the paired fractionated ICP-MS mass balance (#275). "
                "2026-05-19 revision integrating Odin's 12 unused kinetic columns (AUC, mu_max, "
                "doubling time at 740/590 nm). Surfaces 7 kinetic-winner conditions the "
                "Pareto-endpoint approach missed, notably MPOB_041, and expands the anchor "
                "allocation from the 13-well base to 19 wells - the base plus MPOB_041, "
                "MPOB_045 and MPOB_068 at 2 reps each. CORRECTED 2026-07-28: this said 22 "
                "wells, which is OPTION C's number. Option C ('keep the current design, "
                "expand anchors only') was NOT chosen; the design was regenerated with Option "
                "B factors. See v16_revised_recommendation.md:233 for the recommendation and "
                ":214,229 for the 22 that belongs to Option C. This is the factor set the "
                "deployed v16 design follows."
            ),
        ),
        (
            "ent:r2_v16_bo_seeds",
            "v16 Bayesian-optimisation seed candidates",
            "v16_bo_seeds.md",
            "10 BO suggestions; 5 recommended as 2-rep anchor wells. FROZEN as delivered; its "
            "'OD600' response ('top predicted OD600 = 0.268') is the Biolog Abs740 (740 nm) axis "
            "the BO was fit on - relabeled Abs740 in the tracked README/STATUS (#306). Read the "
            "predicted 'OD600' values as 740 nm.",
        ),
    ):
        E(
            entity(
                eid,
                label,
                "RECOMMENDATION",
                path=f"outputs/round2_recommendations/{filename}",
                generated_by="act:r2_v16_recommendation",
                derived_from=[
                    "ent:r2_pareto_3way",
                    "ent:r2_mc_membership",
                    "ent:r2_t2_biology",
                    "ent:r2_kinetic_fits",
                ],
                frozen=True,
                freeze_rationale=(
                    "Agentic synthesis of the round-2 analyses into a next-round design; pinned "
                    "as the round-2 recommendation of record."
                ),
                retention_tier="ARCHIVAL",
                description=(
                    note + " Recovered 2026-07-25 from git history (commit 4f161b3^)."
                ),
            )
        )
    E(
        entity(
            "ent:r2_nd_assay_alternatives",
            "Nd assay alternatives report",
            "REPORT",
            path="outputs/round3_recommendations/nd_assay_alternatives_report.md",
            generated_by="act:r2_v16_recommendation",
            frozen=True,
            freeze_rationale="Assay-selection recommendation for round 3; pinned as delivered.",
            retention_tier="ARCHIVAL",
            description=(
                "Recommends lanmodulin (LanM) fluorescence as the primary high-throughput readout "
                "plus cell-pellet ICP-MS on the anchor subset. Circulated to the wet-lab team by "
                "email on 2026-05-15. Recovered 2026-07-25 from git history. FROZEN as delivered; "
                "two claims in it are SUPERSEDED and the corrections live here, not in the pinned "
                "file: (1) ASSAY - the owner chose ARSENAZO for round-3 Nd, not LanM (2026-08-06, "
                "#272). (2) SCIENCE - its assay table (line 248) credits LanM with 'no precipitation "
                "false-positive'. That is WRONG (#281): the PQQ-Nd confound is complexation/"
                "precipitation that lowers SOLUBLE Nd, so a soluble-only assay (LanM AND arsenazo "
                "alike) cannot distinguish precipitation from biological uptake - LanM does not "
                "avoid it. What can attribute the loss is a paired FRACTIONATED ICP-MS mass balance "
                "(input, supernatant, washed pellet, vessel/precipitate); pellet Nd is cell-associated, "
                "not necessarily intracellular. NOTE the report itself recommends only UNFRACTIONATED "
                "cell-pellet ICP-MS on the anchors (and wrongly calls that a precipitation/uptake "
                "discriminator, line 250) - the fractionation is the correction, not the report's."
            ),
        )
    )
    A(
        activity(
            "act:r2_v16_recommendation",
            "Synthesise round-2 analyses into the v16 (round-3) design recommendation",
            "RECOMMENDATION_GENERATION",
            "NONDETERMINISTIC_GENERATIVE",
            dbtl_phase="LEARN",
            description=(
                "Converted the Pareto, MC-stability, paired-biology and kinetic analyses into a "
                "v16 factor-range proposal, an anchor-well allocation, BO seed candidates, and an "
                "assay-selection recommendation. Revised on 2026-05-19 after the unused Odin "
                "kinetic columns were incorporated. TAINTED INPUTS (recorded 2026-07-27): two of "
                "the entities in the used list below - ent:r2_pareto_3way and ent:r2_mc_membership "
                "- carry the RETRACTED growth-vs-Nd pairing (24 h Biolog 740 nm biomass against "
                "6 h arsenazo Nd, two plates on two time bases). They are deliberately left in "
                "the used list because they are what this activity actually consumed; rewriting "
                "them to the corrected entities would falsify the lineage. Everything downstream "
                "of this activity that depends on the JOINT growth-Nd interpretation - the "
                "anchor-well allocation above all - is therefore provisional and is marked ON "
                "HOLD in STATUS.md. The factor RANGES and the assay-selection recommendation "
                "rest on growth-only and kinetic evidence and are not affected. NOTE the scope "
                "limit: no deployed design is inverted by this - "
                "pipetting_protocol_v16.csv contains 70 condition IDs at a uniform 4 replicates "
                "and ZERO anchor rows, so the 4-vs-1 allocation exists only in the proposal."
            ),
            started_at="2026-05-10T00:00:00",
            ended_at="2026-05-19T00:00:00",
            used=[
                "ent:r2_pareto_3way",
                "ent:r2_mc_membership",
                "ent:r2_t2_biology",
                "ent:r2_abiotic_diagnostics",
                "ent:r2_kinetic_fits",
                "ent:r2_interpretation",
            ],
            generated=[
                "ent:r2_v16_design_recommendation",
                "ent:r2_v16_revised_recommendation",
                "ent:r2_v16_bo_seeds",
                "ent:r2_nd_assay_alternatives",
            ],
            was_associated_with=["agent:claude_code", "agent:analyst"],
            nondeterminism={
                "kind": "LLM_GENERATION",
                "description": (
                    "The mapping from analysis outputs to specific factor ranges and per-condition "
                    "replicate counts is an agentic judgement, not a formula."
                ),
                "verification_strategy": (
                    "Each recommended range and anchor allocation cites the deterministic analysis "
                    "that motivated it, and the superseding relationship between the original and "
                    "revised documents is stated in the documents themselves. The deployed v16 "
                    "design matrix is checksummed, so what was actually built can be diffed "
                    "against what was recommended."
                ),
                "frozen_outputs": [
                    "ent:r2_v16_design_recommendation",
                    "ent:r2_v16_revised_recommendation",
                    "ent:r2_v16_bo_seeds",
                    "ent:r2_nd_assay_alternatives",
                ],
                "downstream_determinism_restored": True,
                "llm_invocation": {
                    "agent_ref": "agent:claude_code",
                    "interface": "Claude Code CLI",
                    "inferred_model": INFERRED_MODEL_MAY_2026,
                    "human_review": {
                        "decision": (
                            "Adopt the revised Option B factor set and its 19-well anchor "
                            "allocation (13-well base plus MPOB_041, MPOB_045 and MPOB_068 at "
                            "2 reps each). CORRECTED 2026-07-28: this decision was recorded as "
                            "adopting a 22-WELL allocation. 22 is Option C's number and Option "
                            "C was not chosen, so the manifest was attributing to a human a "
                            "decision for an option the rest of the record says was rejected. "
                            "The 13-vs-14 base count remains genuinely unresolved and is a "
                            "separate question for the bench (gap:r2_status_doc_stale)."
                        ),
                        "rationale": (
                            "The kinetic columns revealed MPOB_041 as a rate winner that the "
                            "endpoint-only Pareto analysis had missed."
                        ),
                        "alternatives_considered": [
                            "Keep the original t2-Pareto factor set and 13-well allocation",
                            "Defer round 3 pending ICP-MS",
                        ],
                        "decided_by": "agent:analyst",
                        "review_status": "REVIEWED_MODIFIED",
                    },
                },
                "reproducibility_note": (
                    "Recovered from git history 2026-07-25; see gap:r2_missing_recommendation_outputs."
                ),
            },
        )
    )


    # The 590 nm ART run (#1787). The owner decided on 2026-11-24 that it replaces the
    # earlier ART run as ART's reported result. Recorded from the delivered text files and
    # from this repository's own check of the delivery; nothing is carried over from the
    # earlier run's record. Only files that are tracked here have a record: the two tables,
    # and since #1847 the five run files under provenance/art_590_run/.
    E(
        entity(
            "ent:r2_art_590_training_table",
            "ART training table at 590 nm (288 wells of 69 designs)",
            "PROCESSED_DATA",
            path="provenance/art_590_prediction_errors/inputs/art_training_590.csv",
            generated_by="act:r2_art_590_run",
            frozen=True,
            freeze_rationale="Delivered input of a fit made outside this repository; pinned by checksum.",
            retention_tier="ARCHIVAL",
            measurement_modality="mod:r2_od_590",
            description=(
                "One row per well: six factor concentrations and AUC_590 (net of the first "
                "read, 48 h). Design MPOB_001 (4 wells) is absent by the delivered run's own "
                "decision. AUC_590 of all 288 wells was recalculated here from the raw reads, "
                "once, and agreed to floating-point rounding "
                "(scripts/adhoc/verify_art_590_delivery_1787.py, which needs the delivered "
                "archive and so cannot be repeated from the release)."
            ),
        )
    )
    E(
        entity(
            "ent:r2_art_590_cv_metrics",
            "ART 10-fold cross-validated metrics at 590 nm",
            "MODEL_METRIC",
            path="provenance/art_590_prediction_errors/inputs/art_cv_590.csv",
            generated_by="act:r2_art_590_run",
            frozen=True,
            freeze_rationale="Held-out performance of a fit made outside this repository; pinned by checksum.",
            retention_tier="ARCHIVAL",
            description=(
                "Sixteen models, each with a held-out prediction for every well and its MAE, "
                "MSE and R2. Ensemble cross-validated R2 = 0.616 over 288 wells (run of "
                "November 2026; design MPOB_001 left out); every replicate of a design "
                "carries the same held-out prediction."
            ),
        )
    )
    # The five run files the person who ran it released on 2026-11-30 (#1787, #1847). They
    # are unchanged copies of their origins (provenance/art_590_run/sources.json). The state
    # record is the run's output and the configuration one of its inputs; the package list
    # and the decision record were written after the run, outside any activity this
    # manifest records.
    art_590_run_file = (
        "Delivered by the person who ran the fit, unchanged from its origin "
        "(provenance/art_590_run/sources.json); pinned by checksum."
    )
    E(
        entity(
            "ent:r2_art_590_config",
            "Configuration of the ART 590 nm run",
            "CONFIG",
            path="provenance/art_590_run/config_used.json",
            frozen=True,
            freeze_rationale=art_590_run_file,
            retention_tier="ARCHIVAL",
            media_type="application/json",
            description=(
                "The configuration the run loaded: the response, the numbers of models, the "
                "cross-validation partitions and the seed. The run's state record "
                "fingerprints the canonical JSON of the configuration it loaded, and this "
                "file gives the same fingerprint "
                "(scripts/adhoc/check_art590_decision_record_20261130.py)."
            ),
        )
    )
    E(
        entity(
            "ent:r2_art_590_state_record",
            "State record of the ART 590 nm run",
            "LOG",
            path="provenance/art_590_run/state.json",
            generated_by="act:r2_art_590_run",
            frozen=True,
            freeze_rationale=art_590_run_file,
            retention_tier="ARCHIVAL",
            media_type="application/json",
            description=(
                "The run's own record of its seven stages, its start and completion times, "
                "and the fingerprints of its inputs: the configuration, the training table, "
                "the search bounds, ART's commit and the local change to ART. The search "
                "bounds and the local change are not held here "
                "(gap:r2_art_590_run_not_held); the times it gives are not checked."
            ),
        )
    )
    E(
        entity(
            "ent:r2_art_590_excluded_wells",
            "Wells left out of the ART 590 nm run",
            "CURATED_INPUT",
            path="provenance/art_590_run/excluded_wells.csv",
            frozen=True,
            freeze_rationale=art_590_run_file,
            retention_tier="ARCHIVAL",
            media_type="text/csv",
            description=(
                "The four wells of design MPOB_001, which the run left out of training and "
                "scoring because the design's replicates diverge (its decision record). They "
                "are exactly MPOB_001's wells in the well assignment, and the training table "
                "has no well of MPOB_001 "
                "(scripts/adhoc/check_art590_decision_record_20261130.py). The run's state "
                "record does not fingerprint this file."
            ),
        )
    )
    E(
        entity(
            "ent:r2_art_590_package_list",
            "Package list of the ART image, read after the 590 nm run",
            "LOG",
            path="provenance/art_590_run/environment_freeze.txt",
            frozen=True,
            freeze_rationale=art_590_run_file,
            retention_tier="ARCHIVAL",
            media_type="text/plain",
            description=(
                "A package list read on 2026-11-28, after the run, from the ART Docker image "
                "that the person who ran it identifies as the run's. The run did not record "
                "the image's id, and it imported ART itself from a mounted copy of ART's "
                "repository, so the list's line for ART describes the copy installed in the "
                "image, not the one the run used. No activity recorded here generated it."
            ),
        )
    )
    E(
        entity(
            "ent:r2_art_590_decision_record",
            "Decision record of the ART 590 nm run",
            "REPORT",
            path="provenance/art_590_run/DECISION_RECORD.md",
            frozen=True,
            freeze_rationale=art_590_run_file,
            retention_tier="ARCHIVAL",
            media_type="text/markdown",
            description=(
                "The decisions behind the run, written by the person who ran it and sent on "
                "2026-11-30, after the run: its settings and why design MPOB_001 was left "
                "out. Its figures and settings are compared with the tracked files by "
                "scripts/adhoc/check_art590_decision_record_20261130.py. No activity "
                "recorded here generated it."
            ),
        )
    )
    A(
        activity(
            "act:r2_art_590_run",
            "Train ART on the round-2 wells at 590 nm (delivered run of November 2026)",
            "MODELING",
            "NONDETERMINISTIC_COMPUTATIONAL",
            dbtl_phase="LEARN",
            description=(
                "Automated Recommendation Tool fit to AUC_590 of the round-2 wells, six "
                "factors, no Nd factor. Its settings were decided on 2026-11-22 and it ran from "
                "06:57 to 10:43 UTC on 2026-11-23, as its decision record and its state record "
                "give, after the round-2 analyses, outside this repository. It is attributed to "
                "the person who ran "
                "it (#1787), who is also the bench operator (agent:expert_naseem), named by the "
                "owner on 2026-11-29 (#1832). The "
                "delivered run left design MPOB_001 out of training and scoring because its "
                "replicates diverge, so it covers 288 wells of 69 designs. The dates, the "
                "reason for the exclusion and the parameters below are as the run's own files "
                "state them; since 2026-11-30 its configuration, its state record, its excluded "
                "wells and its decision record are tracked under provenance/art_590_run/ "
                "(#1787). Nothing here checks that the run used the partition count and the "
                "seed its configuration gives, or the dates its state record gives. The "
                "coefficient of variation the decision record gives for the excluded design is "
                "checked: recalculated from the raw reads, its four wells give 40 %; the shape "
                "of their growth curves is not checked. The response, the absent design and the "
                "model list are checked from the two tracked tables. The inputs listed are an "
                "equivalence, not an observation of what the run read: the delivered training "
                "table equals a recalculation from these raw reads and this well assignment, and "
                "the canonical JSON of the configuration gives the fingerprint the run's state "
                "record holds for the configuration it loaded (#1847)."
            ),
            used=[
                "ent:r2_biolog_raw_1",
                "ent:r2_biolog_raw_2",
                "ent:r2_biolog_raw_3",
                "ent:r2_biolog_raw_4",
                "ent:r2_well_assignment",
                "ent:r2_art_590_config",
            ],
            generated=[
                "ent:r2_art_590_training_table",
                "ent:r2_art_590_cv_metrics",
                "ent:r2_art_590_state_record",
            ],
            was_associated_with=["agent:art", "agent:expert_naseem"],
            parameters=[
                {"name": "response", "value": "AUC_590", "source": "provenance/art_590_run/config_used.json"},
                {"name": "num_sklearn_models", "value": "7", "source": "provenance/art_590_run/config_used.json"},
                {"name": "num_tpot_models", "value": "8", "source": "provenance/art_590_run/config_used.json"},
                {"name": "cross_val_partitions", "value": "10", "source": "provenance/art_590_run/config_used.json"},
                {"name": "seed", "value": "10", "source": "provenance/art_590_run/config_used.json"},
                {"name": "excluded_design", "value": "MPOB_001", "source": "provenance/art_590_run/DECISION_RECORD.md"},
            ],
            model_fit=[
                {
                    "metric_name": "R2",
                    "value": 0.616,
                    "evaluation_scheme": "10-fold CV",
                    "is_optimistic": False,
                    "target_variable": "AUC_590",
                    "note": (
                        "Ensemble, over 288 wells. Recomputed from the delivered prediction "
                        "array by scripts/summarize_art_590_prediction_errors.py. Whether "
                        "ART chose its models and ensemble weights inside each partition: "
                        "the person who ran it states that it did "
                        "(gap:r2_art_590_run_not_held). The run's log shows the search and "
                        "the ensemble fit repeated ten times in cross-validation, but that "
                        "each used only its partition's training designs is not checked here; "
                        "if it did not, this is optimistic."
                    ),
                },
            ],
            nondeterminism={
                "kind": "EXTERNAL_EXECUTION",
                "description": (
                    "The fit was run outside this repository. Its model files, its software "
                    "image, its decision log and its intermediate files are not held here, so "
                    "it cannot be run again from this repository. Its configuration, its state "
                    "record and a package list written afterwards from the ART image that the "
                    "person who ran it identifies as the run's are tracked under "
                    "provenance/art_590_run/ (#1787). The delivered configuration sets seed 10; whether a refit under that seed "
                    "gives the same ensemble was not tested. The person who ran it states "
                    "that a rerun will not reproduce the result to the last digit, because "
                    "TPOT limits each pipeline evaluation to five minutes, so its results "
                    "depend on machine load (gap:r2_art_590_run_not_held)."
                ),
                "verification_strategy": (
                    "The delivered training table and cross-validated metric table are pinned. "
                    "The training table's AUC_590 was recalculated from the raw reads for all "
                    "288 wells, and its well-to-design mapping was compared with the "
                    "well-assignment workbook. Each stated MAE, MSE and R2 is recomputed from "
                    "its own prediction array on every run of the summary script. The fit "
                    "itself is not checked."
                ),
                "frozen_outputs": [
                    "ent:r2_art_590_training_table",
                    "ent:r2_art_590_cv_metrics",
                    "ent:r2_art_590_state_record",
                ],
                "downstream_determinism_restored": True,
                "expected_variation": "A refit may give a different ensemble and different held-out predictions.",
            },
        )
    )

    agents = common_agents() + [
        {
            "agent_id": "agent:biolog_reader",
            "agent_type": "INSTRUMENT",
            "name": "Biolog Odin kinetic plate reader (PM08 export format)",
            "model": "Biolog PM08 custom (SN1)",
            "description": (
                "Kinetic absorbance reader used on STANDARD plates (owner, 2026-08-05: not "
                "Biolog phenotype/PM microarray plates, so NO tetrazolium dye). Both 590 nm "
                "and 740 nm are plain OD (cell-density) channels — NEITHER is a redox "
                "readout; 590 nm is the reporting channel per the owner. 144 timepoints. "
                "Serial and firmware not recorded; see gap:missing_instrument_detail. "
                "Instrument-map: docs/INSTRUMENT_ASSAY_MAP.md."
            ),
        },
        {
            "agent_id": "agent:arsenazo_plate_reader",
            "agent_type": "INSTRUMENT",
            "name": "Reader of the round-2 arsenazo assay plates — BioTek Synergy H4 (operator, 2026-12-10 and 2026-12-11)",
            "model": "BioTek Synergy H4",
            "description": (
                "Added 2026-08-08 (#254). Reads the arsenazo assay plates: 600 nm OD "
                "(undyed preparation, the same-source-culture biomass axis of #241) and "
                "660 nm arsenazo Nd (dyed preparation). The data arrived as a processed "
                "wide table, not an instrument export; the device is named by the "
                "operator's answers of 2026-12-10 ('SYNERGY-H4 BIOTEK') and 2026-12-11 "
                "('yes', to whether it was the Synergy H4 for both rounds' arsenazo "
                "reads, which the record reads as confirming the reader; #2075). Those "
                "answers name the reader of the arsenazo reads. The device of the undyed "
                "600 nm preparation is named by the operator's reply of 2026-12-14: round "
                "2's OD600 biomass read 'was done on the same Synergy H4 reader as the "
                "arsenazo read' (#2234). Until that reply the preparation sat on this "
                "record because the plan pairs the two preparations as one "
                "source-culture split, with no source saying one device read both "
                "(#2105). Serial, "
                "firmware and read settings remain unrecorded "
                "(gap:missing_instrument_detail). The arsenazo cultures are the SHAKEN "
                "sibling set, incubated apart from the Odin's static set. Structured "
                "record: provenance/instruments/arsenazo_plate_reader.yaml "
                "(identity_status: ATTESTED). Round 3's reads have their own record, "
                "agent:arsenazo_plate_reader_r3, which no answer covers (#2095)."
            ),
        },
        {
            # #2115: mod:r2_validation names this agent; it was recorded in
            # provenance/instruments/plate_reader_48well.yaml but declared in no manifest.
            "agent_id": "agent:plate_reader_48well",
            "agent_type": "INSTRUMENT",
            "name": "BioTek Synergy H1, serial 201105D (round-2b orthogonal growth validation)",
            "model": "BioTek Synergy H1",
            "serial_number": "201105D",
            "description": (
                "Reader of the round-2b 48-well growth-validation plates: 600 nm OD only, "
                "no arsenazo or Nd column. Model, serial and settings are machine-recorded "
                "in the Gen5 header of the delivered workbook (Gen5 3.10.06, 30 C, 48 h at "
                "20-minute intervals, double orbital continuous shaking at 807 cpm). Not "
                "the Odin (owner, 2026-08-05). Structured record: "
                "provenance/instruments/plate_reader_48well.yaml."
            ),
        },
        {
            "agent_id": "agent:expert_martinez_gomez",
            "agent_type": "PERSON",
            "name": "N. Cecilia Martinez-Gomez",
            "role": "Domain expert — methylotroph physiology and lanthanide biology",
            "affiliation": "University of California, Berkeley",
            "description": (
                "Collaborating domain expert. Raised lanthanide-phosphate precipitation as a "
                "confound for the Nd readout before any precipitation model existed."
            ),
        },
        operator_agent(),
        art_agent(),
    ]

    # Modalities are NOT defined here. They are read from the tracked registry at
    # src/microgrowagents/schema/measurement_modalities.yaml, so that the wavelength
    # a caption prints and the wavelength this manifest records cannot drift apart,
    # and so that correcting an INFERRED wavelength is one edit rather than two.
    # Round 2 gained mod:r2_arsenazo_od600 on 2026-07-29: the 600 nm same-well biomass channel,
    # which had no record at all despite being the axis Figure 8 reports.
    modalities: list[dict[str, Any]] = [
        m for m in _modality_records() if m["modality_id"].startswith("mod:r2_")
    ]

    claims = [
        {
            "claim_id": "claim:r2_modality_drift",
            "claim_text": (
                "(CONTESTED 2026-08-02) The near-zero rank correlation between round-1 and "
                "round-2 condition rankings reflects a change in measurement modality, "
                "not a failure of biological reproducibility."
            ),
            "claim_type": "CAVEAT",
            "status": "CONTESTED",
            "confidence": "LOW",
            "confidence_basis": (
                "DOWNGRADED 2026-08-02 from SUPPORTED/MEDIUM. The modality change is real - both "
                "readouts changed at once (600 nm endpoint OD to 740 nm kinetic AUC; raw abs660 to "
                "calibrated uM) - but it is not the only change, and this claim named it as THE "
                "explanation. Round 2 reuses round 1's 69 Condition_IDs with DIFFERENT FACTOR "
                "LEVELS: across the six factors, zero conditions match round 1 on even one factor "
                "(methanol alone reaches 499.9 mM against 149.3 mM). No DESIGNED condition is "
                "replicated - though ctrl_media is, at an identical six-factor recipe "
                "(25 / 50 / 0.001 / 15 / 125 / 0.001), so the control IS comparable across "
                "rounds and a cross-round check of it is the one such check these data "
                "support. For the 69 designed conditions the comparison is confounded at "
                "the DESIGN level, so it cannot attribute their decorrelation to modality "
                "nor assess their biological reproducibility, "
                "which is a stronger caveat than the one this claim was making. STATUS.md has "
                "described round 2 as 'not a design repeat' throughout; this claim did not."
            ),
            "asserted_by": "act:r2_interpretation",
            "derived_from_activities": ["act:r2_round_comparison"],
            "evidence": [
                {
                    "description": "Spearman rank correlation of per-condition growth across rounds is approximately zero.",
                    "entity_ref": "ent:r2_round_comparison",
                    "statistic_name": "spearman_rho",
                    "statistic_value": 0.0,
                    "evidence_strength": "MEDIUM",
                }
            ],
            "falsifiable": True,
            "falsification_test": (
                "Read the same plates at both 600 nm endpoint and 740 nm kinetic AUC. If the two "
                "readouts rank conditions consistently, modality change cannot explain the "
                "decorrelation and the cause is biological."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
        {
            "claim_id": "claim:r2_precipitation_risk",
            "claim_text": (
                "Seven of the eight Pareto winners are at high risk of NdPO4 precipitation, so "
                "their apparent Nd depletion is chemistry rather than biology."
            ),
            "claim_type": "MECHANISTIC_HYPOTHESIS",
            "status": "REFUTED",
            "confidence": "LOW",
            "confidence_basis": (
                "The per-condition ranking rested entirely on an uncalibrated Q/Ksp model with no "
                "empirical check at the time. The underlying chemical premise came from domain "
                "experts and is not itself refuted — see expert_priors and refutation_note."
            ),
            "asserted_by": "act:r2_precipitation_model",
            "derived_from_activities": [
                "act:r2_precipitation_hypothesis",
                "act:r2_precipitation_model",
            ],
            "evidence": [
                {
                    "description": "Q/Ksp scores classify 7 of 8 Pareto winners as HIGH risk.",
                    "entity_ref": "ent:r2_precipitation_risk",
                    "evidence_strength": "LOW",
                }
            ],
            "expert_priors": [
                {
                    "decision": (
                        "Lanthanide-phosphate precipitation is a live confound for the Nd readout "
                        "at elevated Nd concentrations."
                    ),
                    "rationale": (
                        "Raised from methylotroph/lanthanide domain expertise on 2026-03-18, "
                        "roughly two months before the Q/Ksp model was built. General "
                        "solution-chemistry claim, independent of this project's data."
                    ),
                    "decided_by": "agent:expert_martinez_gomez",
                    "decided_at": "2026-03-18T00:00:00",
                    "review_status": "REVIEWED_ACCEPTED",
                    "evidence_refs": ["ent:r2_expert_prior_ln_phosphate"],
                },
                {
                    "decision": "Nd and PQQ may precipitate together, adding a second chemical confound.",
                    "rationale": (
                        "Raised 2026-04-08 citing a published Nd-PQQ precipitation study. "
                        "Independently checkable against that publication."
                    ),
                    "decided_by": "agent:expert_naseem",
                    "decided_at": "2026-04-08T00:00:00",
                    "review_status": "REVIEWED_ACCEPTED",
                    "evidence_refs": ["ent:r2_expert_prior_nd_pqq", "ent:r2_nd_pqq_reference"],
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "Paired abiotic controls should show absorbance drift ranked in agreement with "
                "the Q/Ksp risk scores."
            ),
            "refuted_by_activity": "act:r2_abiotic_correction",
            "refutation_note": (
                "What is refuted is the model's PER-CONDITION RANKING, not the experts' chemical "
                "premise. Observed abiotic drift correlates with the ranking at r = +0.23 — too "
                "weak, and 54 of 62 model-HIGH-risk conditions show stable abiotic signal. "
                "MPOB_058, predicted MEDIUM, shows the strongest chemistry signal. Two "
                "explanations remain open and the record does not distinguish them: the Q/Ksp "
                "model is mis-calibrated, OR precipitation completed before t1 and is therefore "
                "invisible in the t1-to-t2 window. The second would leave the expert priors "
                "intact while still refuting the ranking, so this refutation must not be read as "
                "evidence that lanthanide precipitation does not occur."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
        {
            "claim_id": "claim:r2_mc_stability",
            "claim_text": (
                "SUPERSEDED. As asserted: 'Of the deterministic Pareto winners, only MPOB_008 "
                "and MPOB_058 remain non-dominated under Monte-Carlo perturbation by replicate "
                "sigma (frequency >= 0.8).' Two things were wrong. Arithmetically, only ONE "
                "condition reached 0.8 at t2, not two - MPOB_008 is 0.677. More seriously, the "
                "growth axis was mismatched: biomass came from the Biolog plate at 24 h and Nd "
                "from the arsenazo plate at 6 h. Superseded by claim:r2_mc_stability_samewell."
            ),
            "claim_type": "FINDING",
            "status": "SUPERSEDED",
            "confidence": "LOW",
            "confidence_basis": (
                "Retired 2026-07-27. The procedure was sound - seeded resampling over measured "
                "replicate variance - but it was applied to two objectives measured on different "
                "plates at different times, so its output does not describe a trade-off any "
                "single culture exhibited."
            ),
            "superseded_by": "claim:r2_mc_stability_samewell",
            "asserted_by": "act:r2_mc_pareto",
            "derived_from_activities": ["act:r2_mc_pareto", "act:r2_pareto"],
            "evidence": [
                {
                    "description": "Pareto membership frequency over 1000 perturbed draws.",
                    "entity_ref": "ent:r2_mc_membership",
                    "statistic_name": "membership_frequency_threshold",
                    "statistic_value": 0.8,
                    "n": 1000,
                    "evidence_strength": "HIGH",
                }
            ],
            "falsifiable": True,
            "falsification_test": (
                "Additional replicates that shrink the per-condition sigma should either promote "
                "further conditions to stability or keep these two stable; a different stable set "
                "at higher n refutes the finding."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
        {
            "claim_id": "claim:r2_mc_stability_samewell",
            "claim_text": (
                "With growth and Nd taken from the same source culture at the same timepoints - "
                "split into two preparations, the 660 nm read dye-processed and the 600 nm "
                "one not, which is what 'same-well' is shorthand for (see "
                "act:r2_samewell_growth) - the "
                "growth-vs-Nd ordering is MPOB_020 > MPOB_008 > MPOB_058. On ABSOLUTE OD600 at "
                "t2, MPOB_020 is the sole Monte-Carlo stable condition at 0.871, MPOB_058 - the "
                "previously published sole stable winner - falls to 0.278, and MPOB_008 is "
                "essentially unchanged at 0.667. WEAKENED 2026-07-27: the stability of that "
                "result does NOT survive a change in the definition of growth. The round-2 data "
                "README recommends growth = OD600_net_t3 - OD600_net_t1; on the analogous "
                "increment OD600_net_t2 - OD600_net_t1 against the same 6 h Nd, MPOB_020 falls "
                "to 0.69 (0.73 in an independent recomputation over a slightly different "
                "condition set), MPOB_008 to 0.63, MPOB_058 to 0.26, and NO condition reaches "
                "the 0.8 stability threshold. What is robust across both definitions is the "
                "ORDERING and the reversal relative to the retracted Biolog result; the "
                "'sole MC-stable condition' framing is an artifact of the absolute-endpoint "
                "choice and should not be reported as a finding."
            ),
            "claim_type": "FINDING",
            "status": "CONTESTED",
            "confidence": "LOW",
            "reporting_decision": (
                "AUTHORS' DECISION 2026-07-29: the manuscript reports the ABSOLUTE OD600 "
                "at t2 endpoint, on which MPOB_020 is the sole MC-stable condition at "
                "0.871. The claim REMAINS CONTESTED - deciding what to report does not "
                "settle the science, and the endpoint sensitivity is a fact about the "
                "data rather than an open question. Figure 8 and Table 1 must therefore "
                "carry the sensitivity in their captions: on the increment definition "
                "that the round-2 data README itself recommends, no condition reaches "
                "the 0.8 threshold. A reader should meet that from us. The ordering "
                "MPOB_020 > MPOB_008 > MPOB_058 is robust to the endpoint choice and is "
                "the part that does not depend on this decision."
            ),
            "confidence_basis": (
                "The pairing is now correct and confirmed by the wet-lab operator, and the "
                "baseline reproduced byte-for-byte before recomputation, so the change relative "
                "to the retracted result is attributable to the growth axis alone. Confidence "
                "was lowered from MEDIUM to LOW on 2026-07-27 for three compounding reasons. "
                "(1) ENDPOINT SENSITIVITY: the stable-winner conclusion does not survive the "
                "increment definition of growth that the data README itself recommends - "
                "nothing is stable at 0.8 under it. (2) EARLY ENDPOINT: the arsenazo plate is "
                "followed only to 9 h, so this is a trade-off between EARLY growth and Nd, not "
                "between developed biomass and Nd. (3) CONFOUNDING: all 69 designed conditions "
                "occur on exactly one plate each, so condition and plate are not separable, and "
                "in the within-plate Nd comparison neither MPOB_020 (-0.087 uM, pooled p = "
                "0.812) nor MPOB_058 (-0.270 uM, p = 0.498) differs significantly from its own "
                "plate control. This should be reported as an EXPLORATORY 6 h same-well "
                "biomass-Nd frontier, not as evidence that MPOB_020 is an optimised medium."
            ),
            "asserted_by": "act:r2_mc_pareto_samewell",
            "derived_from_activities": [
                "act:r2_mc_pareto_samewell",
                "act:r2_adapt_growth_samewell",
                "act:r2_growth_axis_comparison",
            ],
            "supersedes": "claim:r2_mc_stability",
            "evidence": [
                {
                    "description": (
                        "Pareto membership frequency over 1000 perturbed draws, same-well axis."
                    ),
                    "entity_ref": "ent:r2_mc_membership_samewell",
                    "statistic_name": "membership_frequency_threshold",
                    "statistic_value": 0.8,
                    "n": 1000,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": (
                        "RETRACTED AND REPLACED 2026-07-27. The retracted version claimed the "
                        "Biolog carries no condition signal at 6-9 h (F = 0.70 / 0.76) and that "
                        "time-aligning it is therefore not a valid repair. The statistic was "
                        "not an F. Proper one-way ANOVA on per-well data: Biolog absolute 740 nm "
                        "at 6 h F(68,207) = 1.70, p = 0.0025 - weak but present; Biolog "
                        "increment 6h-3h F = 16.30, p = 1.4e-54 - strong. The Biolog exports "
                        "are raw and unblanked, which is why absolute absorbance looks flat. "
                        "Time-alignment is therefore a DEFENSIBLE alternative repair that this "
                        "project has not adopted; the same-well axis is preferred on physical "
                        "pairing and operator instruction, not on the Biolog being signal-free."
                    ),
                    "entity_ref": "ent:r2_growth_axis_report",
                    "statistic_name": "anova_F_condition_effect_biolog_740nm_absolute_6h",
                    "statistic_value": 1.696,
                    "evidence_strength": "MEDIUM",
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "Read the arsenazo assay at a later timepoint (24 h or 48 h) so growth and Nd are "
                "both developed and both measured on the same plate at the same timepoints. "
                "If MPOB_020 does not hold up "
                "there, this claim describes an early-growth artefact rather than a real "
                "trade-off."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
        {
            "claim_id": "claim:r2_t2_endpoint",
            "claim_text": (
                "t2 (6 h) is the only defensible analysis endpoint for round 2, because it is the "
                "timepoint whose absolute values are defensible - CORRECTED 2026-08-03, "
                "this said the only timepoint with a paired abiotic control, but t1 has one too."
            ),
            "claim_type": "CAVEAT",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "asserted_by": "act:r2_t2_paired_biology",
            "derived_from_activities": ["act:r2_t2_paired_biology", "act:r2_abiotic_correction"],
            "evidence": [
                {
                    "description": (
                        "At t2 the three-way frontier collapses from 8 conditions to 3; the five "
                        "conditions that drop out won at t3 on depletion occurring in a window "
                        "with no paired control."
                    ),
                    "entity_ref": "ent:r2_pareto_3way",
                    "evidence_strength": "HIGH",
                }
            ],
            "falsifiable": True,
            "falsification_test": "Adding a t3 abiotic control that reproduces the t3 frontier would restore t3 as usable.",
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        },
        {
            "claim_id": "claim:r2_mpob008_biology",
            "superseded_by": "claim:r2_nd_no_condition_beats_control",
            "claim_text": (
                "MPOB_008 is the strongest convergent candidate for genuine biological Nd uptake: "
                "Monte-Carlo stable, chemistry-quiet, and showing a clear paired biology signal at t2."
            ),
            "claim_type": "FINDING",
            "status": "SUPERSEDED",
            "confidence": "LOW",
            "confidence_basis": (
                "SUPERSEDED 2026-07-26 by claim:r2_nd_no_condition_beats_control. Each of the "
                "three converging filters failed on re-examination: the MC-stability input was a "
                "stale t3 frequency (0.97) where the current t2 value is 0.677, below the stated "
                "0.8 threshold (gap:r2_t2_paired_biology_stale); the paired-biology endpoint is "
                "-0.0197 +/- 0.0225 at n=4 (p = 0.18); and against the ctrl_media wells on its "
                "own plate MPOB_008 leaves MORE Nd, not less (+0.13 uM, q = 0.82 by the Welch "
                "test used in that original reasoning; the primary plate-local q for the same "
                "contrast is 0.74 - see claim:r2_nd_no_condition_beats_control). Retained "
                "rather than deleted so the reasoning history stays auditable."
            ),
            "asserted_by": "act:r2_interpretation",
            "derived_from_activities": [
                "act:r2_mc_pareto",
                "act:r2_abiotic_correction",
                "act:r2_t2_paired_biology",
            ],
            "evidence": [
                {
                    "description": "Positive (biotic - abiotic) Nd depletion at t2.",
                    "entity_ref": "ent:r2_t2_biology",
                    "evidence_strength": "MEDIUM",
                },
                {
                    "description": "Pareto membership frequency above the stability threshold.",
                    "entity_ref": "ent:r2_mc_membership",
                    "evidence_strength": "MEDIUM",
                },
            ],
            "supports": ["claim:r2_mc_stability"],
            "falsifiable": True,
            "falsification_test": (
                "Cell-pellet ICP-MS on MPOB_008 showing no cell-associated Nd enrichment over "
                "control would be strong evidence against biological uptake (a paired "
                "fractionated mass balance is needed to attribute it positively)."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
            "generative_contribution": (
                "The 'convergent candidate' synthesis across three analyses was authored by the "
                "language model; each constituent analysis is deterministic."
            ),
        },
        {
            "claim_id": "claim:r2_nd_no_condition_beats_control",
            "claim_text": (
                "When each condition is tested against the ctrl_media wells on its OWN plate, no "
                "published Nd Pareto winner shows any advantage (t2 plate-local q = 0.62 / "
                "0.56 / 0.74 for MPOB_058 / _019 / _008; Dunnett p >= 0.999 for all three), and "
                "MPOB_008 is directionally WORSE than its own control (+0.13 uM). Under the "
                "primary PLATE-LOCAL test NO condition of 69 removes more Nd than the "
                "unoptimised baseline (0 better, 47 worse; MPOB_035 is the closest at "
                "q = 0.108, above the 0.10 threshold). The secondary global pooled-variance "
                "test puts MPOB_035 at q = 0.065, and this record previously quoted that "
                "number while calling the pooled test 'primary' — the same plate-local "
                "versus pooled confusion corrected elsewhere in this campaign. MPOB_035 "
                "also does not survive the more conservative within-plate Dunnett "
                "many-to-one correction (p = 0.51). The round-2 data does not support a "
                "claim that any "
                "designed medium enhances Nd removal relative to the baseline."
            ),
            "claim_type": "FINDING",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "confidence_basis": (
                "The test is calibration-free by construction: within a plate Nd_uM = "
                "(abs660 - b)/m is affine with fixed b and m, so the contrast has exactly the "
                "same t and p on either scale. It therefore does not depend on the ~1.3 uM "
                "calibration uncertainty that dominates absolute Nd values. Corrected 2026-07-26 "
                "after review: the primary estimator is a PLATE-LOCAL pooled-variance model "
                "(per-plate residual SD 0.00438/0.00499/0.00409/0.00540 on 57/54/54/54 df, "
                "plates 1-4) rather than per-condition Welch, which had only 3-6 df and an "
                "unstable denominator. NARROWED 2026-07-31: this read 'a POOLED-variance model "
                "(residual SD 0.00474 on 219 df)', which is the GLOBAL pooled model - reported "
                "as secondary, and resting on the equal variance across plates that Levene "
                "rejects at p = 5.7e-4. "
                "unstable denominator - under Welch, MPOB_024 appeared significant (q = 0.019) "
                "purely because its four wells agreed unusually tightly; it collapses to q = 0.28 "
                "pooled and p = 0.93 under Dunnett. Three estimators are reported so the "
                "sensitivity is visible."
            ),
            "asserted_by": "act:r2_nd_within_plate",
            "derived_from_activities": ["act:r2_nd_within_plate"],
            "evidence": [
                {
                    "description": (
                        "Plate-local primary test vs own-plate control at t2: MPOB_008 +0.13 uM "
                        "(q = 0.7370, Dunnett p = 1.00); MPOB_058 -0.27 uM (q = 0.6166, "
                        "Dunnett p = 1.00); MPOB_019 -0.24 uM (q = 0.5604, Dunnett p = 0.999). "
                        "Global pooled-variance sensitivity for the same contrasts: q = 0.7591 / "
                        "0.5687 / 0.5687, respectively."
                    ),
                    "entity_ref": "ent:r2_nd_within_plate_t2",
                    "statistic_name": "benjamini_hochberg_q_plate_local",
                    "statistic_value": 0.7370,
                    "n": 69,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": (
                        "Estimator sensitivity, same data: MPOB_024 q = 0.019 under per-condition "
                        "Welch, 0.281 pooled, 0.930 under Dunnett. Its apparent significance came "
                        "from a 4-well variance about a quarter of the pooled residual, not from "
                        "effect size."
                    ),
                    "entity_ref": "ent:r2_nd_within_plate_t2",
                    "evidence_strength": "HIGH",
                },
                {
                    "description": (
                        "The design intended otherwise: replicate_mapping_v9.csv spreads all four "
                        "replicates of every condition across 3 plates 'to enable plate-to-plate "
                        "variation measurement'. The executed layout placed all four on one plate "
                        "for all 69 conditions, which is what makes condition and plate "
                        "inseparable."
                    ),
                    "evidence_strength": "HIGH",
                },
            ],
            "contradicts": ["claim:r2_mpob008_biology"],
            "falsifiable": True,
            "falsification_test": (
                "Restore the v9 design's own 3-plate replicate layout in round 3, or run "
                "cell-pellet ICP-MS on a condition alongside its own plate control. Either tests "
                "the effect directly rather than through a plate-confounded medium measurement."
            ),
            "generative_contribution": (
                "None - a direct readout of a deterministic, replayable analysis. Note one "
                "correction to the original framing: the 0.94 uM ctrl_media spread across plates "
                "is largely an artefact of the per-plate calibration, not a plate effect. On raw "
                "absorbance the between-plate SD is 0.0020 against a within-plate replicate SD of "
                "0.0053 - the plates agree better than replicates do. The within-plate contrast "
                "is still correct, but because condition and plate are not separable, not because "
                "the plates disagree."
            ),
            "human_reviewed": False,
        },
    ]

    _det_md_commit, _det_md_commit_source = _det_md_git_commit()
    _det_md_commit_short = _det_md_commit[:7]

    # ---------------------------------------------------------------------
    # Det-MD / MediaDive ablation (retrospective, reviewer-driven). Registered
    # 2026-08-15 after the manifest<->manuscript correspondence audit (#552) found
    # the "recovers four of the six factors" result present in the manuscript
    # (Summary + Results + SI Note S6) and on disk (outputs/ablation_det_md/), yet
    # absent from the provenance record. Deterministic and git-clean, so it carries
    # a runnable ReplaySpec; its script is scripts/ablation/det_md_baseline.py.
    # ---------------------------------------------------------------------
    # #557 lineage note (revised, #565): the Det-MD ablation's MediaDive+KG DuckDB
    # (data/processed/microgrow.duckdb) is deliberately NOT registered as a checksummed
    # entity. tests/conftest.py BUILDS that DuckDB during the test session, so an entity
    # pointing at it flips availability NOT_RETAINED->IN_REPO between the nightly's
    # setup build and the staleness preflight, making the manifest non-deterministic
    # (the #565 nightly failure). The DuckDB input is recorded in the activity's replay
    # obstacles instead. The benchmark's merged CSV input is the EXISTING
    # ent:r2_condition_rollup (same file), referenced in used= rather than duplicated.
    E(
        entity(
            "ent:r2_det_md_results",
            "Det-MD ablation results (M1-M5 metrics + selected factors per arm)",
            "STATISTIC",
            path="outputs/ablation_det_md/RESULTS.json",
            generated_by="act:r2_det_md_ablation",
            retention_tier="ARCHIVAL",
            description=(
                "Det-MD-A (methylotroph-organism filter: 15 genera, 3,116 organisms, 37 media) "
                "recovers 4 of 6 MGA factors, factor-set Jaccard 0.50; Det-MD-B (C1-substrate "
                "filter, 301 media) recovers 3, Jaccard 0.333. Embeds the git commit "
                f"({_det_md_commit_short}, clean) at which the pre-registered filters were locked. "
                "#718: the Det-MD-B count here rests on the pre-registered canonicalizer folding "
                "NH4Cl into (NH4)2SO4 by an ordering accident; under chemical identity it is 2 "
                "shared / Jaccard 0.20 (ent:r2_det_md_chemical_identity_metrics). This archived "
                "file is left as reported."
            ),
        )
    )
    E(
        entity(
            "ent:r2_det_md_factor_a",
            "Det-MD-A selected factors and descriptive ranges",
            "PROCESSED_DATA",
            path="outputs/ablation_det_md/factor_Det_MD_A.json",
            generated_by="act:r2_det_md_ablation",
            retention_tier="ARCHIVAL",
            description=(
                "Six top factors by organism-frequency ranking; ranges descriptive only "
                "(heterogeneous MediaDive units)."
            ),
        )
    )
    E(
        entity(
            "ent:r2_det_md_factor_b",
            "Det-MD-B selected factors and descriptive ranges",
            "PROCESSED_DATA",
            path="outputs/ablation_det_md/factor_Det_MD_B.json",
            generated_by="act:r2_det_md_ablation",
            retention_tier="ARCHIVAL",
            description="Six top factors under the C1-substrate filter; robustness arm.",
        )
    )
    E(
        entity(
            "ent:r2_det_md_figure_s2",
            "Earlier drawing of Figure S2 - Det-MD vs MGA factor selection",
            "FIGURE",
            path="outputs/ablation_det_md/figure_s2_factor_selection.png",
            generated_by="act:r2_det_md_ablation",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_det_md_ablation",
            "Deterministic literature/MediaDive baseline (Det-MD) factor-selection ablation",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Non-agentic baseline that selects design factors from MediaDive media records "
                "plus the MP-base ingredient list alone (no LLM in the loop), then compares the "
                "recovered factor set to MGA's actual choice. Two arms: Det-MD-A (methylotroph "
                "organism filter, primary) and Det-MD-B (C1-carbon-source filter, robustness). "
                "Isolates the agentic contribution to the catalog-invisible factors (succinate, PQQ)."
            ),
            used=["ent:r2_design_matrix"],
            generated=[
                "ent:r2_det_md_results",
                "ent:r2_det_md_factor_a",
                "ent:r2_det_md_factor_b",
                "ent:r2_det_md_figure_s2",
            ],
            was_associated_with=["agent:analyst"],
            parameters=[
                {"name": "methylotroph_genera", "value": "15", "source": "det_md_baseline.py"},
                {"name": "top_n_factors", "value": "6", "source": "det_md_baseline.py"},
                {"name": "prereg_tag", "value": "ablation-prereg-v1", "source": "git"},
                {
                    "name": "git_commit",
                    "value": _det_md_commit,
                    "source": _det_md_commit_source,
                },
            ],
            replay=replay(
                "python scripts/ablation/det_md_baseline.py --output-dir outputs/ablation_det_md",
                "env:mga_current_2026_07",
                expected_outputs=["ent:r2_det_md_factor_a", "ent:r2_det_md_factor_b"],
                comparison_method="BYTEWISE",
                obstacles=[
                    "Requires the populated MediaDive DuckDB (local-only production DB).",
                    "RESULTS.json embeds the git commit, so it is not bytewise-stable; the "
                    "factor_Det_MD_{A,B}.json outputs are pure data and are the compared artifacts.",
                    "#718: since 2026-09-10 the script canonicalizes NH4Cl and (NH4)2SO4 as "
                    "distinct compounds, so re-running this command reproduces the factor "
                    "SELECTION bytewise but writes chemical-identity comparison metrics "
                    "(Det-MD-B Jaccard 0.20) into RESULTS.json, not the archived 0.333. The "
                    "archived directory is not regenerated; the corrected run lives alongside it "
                    "under act:r2_det_md_ablation_chemical_identity.",
                ],
            ),
        )
    )

    # ---------------------------------------------------------------------
    # #718 (external review 2026-09-08): factor_canonical() had `n == "nh4cl"` inside
    # the (NH4)2SO4 branch, ahead of its own NH4Cl branch, so Det-MD-B's NH4Cl was
    # counted as shared with MGA's (NH4)2SO4. Ammonium chloride and ammonium sulfate
    # are different compounds. Computed ALONGSIDE the archived run (hard constraint):
    # same pre-registered filters, same selection (factor_Det_MD_{A,B}.json byte-
    # identical), only the comparison metric corrected -- and the functional-bucket
    # reading that reproduces the archived 0.333 is reported beside it, named.
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r2_det_md_chemical_identity_metrics",
            "Det-MD comparison metrics under chemical identity (pure data, no git hash)",
            "STATISTIC",
            path="outputs/ablation_det_md_chemical_identity/METRICS.json",
            generated_by="act:r2_det_md_ablation_chemical_identity",
            retention_tier="ARCHIVAL",
            description=(
                "Det-MD-A: 4 shared, Jaccard 0.50 (unchanged; its salt is genuinely (NH4)2SO4). "
                "Det-MD-B: 2 shared (methanol, phosphate), Jaccard 0.20 by chemical identity; "
                "3 shared, Jaccard 0.333 under the named ammonium_source functional bucket "
                "(M1_functional_bucket_jaccard), which is the reading the archived number "
                "accidentally implemented. RE-RECORDED 2026-09-11 (#742): the bucket reading "
                "gained its own contingency (M2_functional_bucket_contingency, keyed by bucket "
                "name -- Det-MD-B ammonium_source true beside M2_contingency (NH4)2SO4 false) "
                "and coverage count (n_covered_of_6_functional_bucket: Det-MD-B 3 beside "
                "n_covered_of_6 2; Det-MD-A 4 both ways); every pre-existing key and value "
                "verified identical before the overwrite. The archived manuscript directory "
                "is untouched."
            ),
        )
    )
    E(
        entity(
            "ent:r2_det_md_chemical_identity_results",
            "Det-MD ablation RESULTS.json re-run under chemical identity (embeds git commit)",
            "STATISTIC",
            path="outputs/ablation_det_md_chemical_identity/RESULTS.json",
            generated_by="act:r2_det_md_ablation_chemical_identity",
            retention_tier="ARCHIVAL",
        )
    )
    E(
        entity(
            "ent:r2_det_md_chemical_identity_figure_s2",
            "Figure S2 re-rendered under chemical identity (Det-MD-B (NH4)2SO4 row flips to no)",
            "FIGURE",
            path="outputs/ablation_det_md_chemical_identity/figure_s2_factor_selection.png",
            generated_by="act:r2_det_md_ablation_chemical_identity",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_det_md_ablation_chemical_identity",
            "Det-MD ablation re-run with NH4Cl and (NH4)2SO4 canonicalized as distinct compounds (#718)",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Identical pre-registered filters and selection to act:r2_det_md_ablation; only "
                "factor_canonical() is corrected so ammonium chloride is not folded into ammonium "
                "sulfate. Reports the chemical-identity Jaccard as the primary metric and the "
                "ammonium_source functional-bucket Jaccard beside it, bucket named, so the "
                "authors can choose which question the manuscript's Det-MD-B number answers."
            ),
            # #745: RESULTS.json is NOT an input here -- this run recomputes it. The
            # archived<->corrected link lives in claim:r2_det_md_recovers_four (both
            # activities in derived_from_activities) and in each record's prose.
            used=["ent:r2_design_matrix"],
            generated=[
                "ent:r2_det_md_chemical_identity_metrics",
                "ent:r2_det_md_chemical_identity_results",
                "ent:r2_det_md_chemical_identity_figure_s2",
            ],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "methylotroph_genera", "value": "15", "source": "det_md_baseline.py"},
                {"name": "top_n_factors", "value": "6", "source": "det_md_baseline.py"},
                {"name": "functional_buckets", "value": "ammonium_source=[(NH4)2SO4, NH4Cl]", "source": "det_md_baseline.py"},
            ],
            replay=replay(
                "python scripts/ablation/det_md_baseline.py --output-dir outputs/ablation_det_md_chemical_identity",
                "env:mga_current_2026_07",
                expected_outputs=["ent:r2_det_md_chemical_identity_metrics"],
                comparison_method="BYTEWISE",
                obstacles=[
                    "Requires the populated MediaDive DuckDB (local-only production DB).",
                    "METRICS.json is the compared artifact; RESULTS.json embeds the git commit.",
                ],
            ),
        )
    )
    claims.append(
        {
            "claim_id": "claim:r2_det_md_recovers_four",
            "claim_text": (
                "The deterministic literature/MediaDive baseline (Det-MD-A) recovers four of the "
                "six MGA-chosen design factors - Total_Phosphate, (NH4)2SO4, CoCl2 and methanol - "
                "from MediaDive organism-frequency ranking alone, with no agentic step (factor-set "
                "Jaccard 0.50); succinate and PQQ are MGA-only. Det-MD-B (C1-substrate filter, 301 "
                "media) recovers two by chemical identity (methanol, phosphate; Jaccard 0.20) -- "
                "three (Jaccard 0.333) only if NH4Cl and (NH4)2SO4 are bucketed as one ammonium "
                "source, which is what the archived run did by accident (#718). This locates the "
                "agentic contribution in the two catalog-invisible factors and in the audit "
                "trail, not in autonomous factor discovery."
            ),
            "claim_type": "FINDING",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "confidence_basis": (
                f"Deterministic and git-clean (commit {_det_md_commit_short}), with the genus "
                "list, fixed-ingredient pattern and top-N cutoff pre-registered under git tag "
                "ablation-prereg-v1 BEFORE the comparison. Factor SELECTION is the primary "
                "metric; concentration ranges are descriptive only, because MediaDive units are "
                "heterogeneous and the DuckDB molecular_weight column is a 100.0 g/mol sentinel."
            ),
            "asserted_by": "act:r2_det_md_ablation",
            "derived_from_activities": [
                "act:r2_det_md_ablation",
                "act:r2_det_md_ablation_chemical_identity",
            ],
            "evidence": [
                {
                    "description": (
                        "Det-MD-A recovers 4 of 6 MGA factors from 37 methylotroph media "
                        "(3,116 organisms, 15 genera); factor-set Jaccard 0.50."
                    ),
                    "entity_ref": "ent:r2_det_md_results",
                    "statistic_name": "factor_jaccard",
                    "statistic_value": 0.5,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": (
                        "Det-MD-B recovers 2 of 6 from 301 C1-substrate media by chemical "
                        "identity (methanol, phosphate); Jaccard 0.20. Its ammonium salt is "
                        "NH4Cl, not MGA's (NH4)2SO4 (#718)."
                    ),
                    "entity_ref": "ent:r2_det_md_chemical_identity_metrics",
                    "statistic_name": "factor_jaccard",
                    "statistic_value": 0.2,
                    "evidence_strength": "MEDIUM",
                },
                {
                    "description": (
                        "Det-MD-B recovers 3 of 6 under the named ammonium_source functional "
                        "bucket (NH4Cl and (NH4)2SO4 counted as one factor); Jaccard 0.333. This "
                        "is the archived number: the pre-registered canonicalizer implemented "
                        "this reading by an ordering accident, not by design (#718)."
                    ),
                    "entity_ref": "ent:r2_det_md_chemical_identity_metrics",
                    "statistic_name": "functional_bucket_jaccard",
                    "statistic_value": 0.3333,
                    "evidence_strength": "MEDIUM",
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "Re-run det_md_baseline.py at the pre-registered genus/C1 filters on the pinned "
                "MediaDive snapshot; a different recovered factor set would refute the "
                "four-of-six count."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        }
    )

    # ---------------------------------------------------------------------
    # #929: retain the earlier mixed-version rendering as a superseded artifact.
    # Its apparent overflow came from using the later 150 mM candidate pool; the
    # recovered January archive matches the delivered coordinates at reported precision.
    # ---------------------------------------------------------------------
    # These round-1 files are also read by the delivered-coverage renderer. Keep
    # round-local frozen records, as for ent:r2_design_matrix, so every replay
    # input is represented and the tracked baseline can detect later drift (#836).
    for eid, label, filename, role in [
        ("ent:r2_design_candidate_points", "v10 planned candidate points", "candidate_points_v10.csv", "INTERMEDIATE"),
        ("ent:r2_design_block_assignments", "v10 planned block assignments", "block_assignments_v10.csv", "DESIGN"),
        ("ent:r2_design_factor_ranges", "v10 factor declarations and units", "factors_v10.json", "CONFIG"),
    ]:
        E(
            entity(
                eid,
                label,
                role,
                path=f"{DESIGN_DIR}/{filename}",
                frozen=True,
                freeze_rationale=(
                    "Retained round-1 design input consumed by the round-2 delivered "
                    "coverage renderer; pinned without regenerating the design."
                ),
                retention_tier="ARCHIVAL",
            )
        )
    E(
        entity(
            "ent:r2_design_coverage_delivered",
            "Round-2 design coverage rendered from the AS-DISPENSED coordinates (#725)",
            "FIGURE",
            path=(
                "outputs/round2_design_coverage_delivered/"
                "scatterplot_matrix_v10_delivered_coordinates.png"
            ),
            generated_by="act:r2_design_coverage_delivered",
            retention_tier="ARCHIVAL",
            superseded=True,
            superseded_by="ent:r2_design_coverage_matched_20260129",
            description=(
                "Superseded pairs grid mixing delivered coordinates with the later "
                "150 mM candidate pool. The apparent 45-condition methanol overflow is a "
                "source-version mismatch, not evidence of a dispensing deviation (#929). "
                "The original output is retained; its replay uses the original producer."
            ),
        )
    )
    A(
        activity(
            "act:r2_design_coverage_delivered",
            "Design-coverage figure re-rendered from the delivered round-2 coordinates (#725)",
            "VALIDATION",
            "DETERMINISTIC",
            dbtl_phase="LEARN",
            description=(
                "Historical delivered-coordinate rendering with an incompatible candidate "
                "background. Retained for audit; the maintained generator now produces "
                "act:r2_design_coverage_matched_20260129 in a separate directory."
            ),
            used=[
                "ent:r2_condition_rollup",
                "ent:r2_design_matrix",
                "ent:r2_nd_predictions",
                "ent:r2_design_candidate_points",
                "ent:r2_design_block_assignments",
                "ent:r2_design_factor_ranges",
            ],
            generated=["ent:r2_design_coverage_delivered"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "coordinates", "value": "delivered", "source": "regenerate_v10_scatterplot_matrix.py --coordinates"},
                {"name": "conditions_plotted", "value": "69", "source": "condition_design_outputs_merged.csv (ctrl_media excluded)"},
                {"name": "outside_incompatible_methanol_pool", "value": "45", "source": "historical mixed-version render; corrected by #929"},
            ],
            replay=replay(
                "bash -o pipefail -c 'git show "
                "e4fc73ce0651bd583d92080064210fc744e857d4:scripts/regenerate_v10_scatterplot_matrix.py "
                "| uv run python - --coordinates delivered --quiet'",
                "env:mga_current_2026_07",
                expected_outputs=["ent:r2_design_coverage_delivered"],
                comparison_method="BYTEWISE",
                obstacles=[
                    "The PNG is bytewise-stable in a fixed environment but embeds "
                    "matplotlib's version string; the sibling PDF is not registered because "
                    "its embedded CreationDate churns every run.",
                    "Requires git history containing the immutable pre-929 producer commit "
                    "e4fc73ce0651bd583d92080064210fc744e857d4. This reproduces the superseded "
                    "source mismatch for audit; it is not the current coverage analysis.",
                ],
            ),
        )
    )

    for eid, label, path, role in [
        ("ent:r2_delivered_design_archive", "Matching January v10 design archive (500 mM methanol bound)",
         "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz", "DESIGN"),
        ("ent:r2_delivered_design_source_binding", "Delivered coverage archive/member hash binding",
         "provenance/v10_delivered_source.json", "CONFIG"),
    ]:
        E(entity(eid, label, role, path=path, frozen=True,
                 freeze_rationale="Recovered matching design source; exact archive and member hashes are checked before rendering (#929).",
                 retention_tier="ARCHIVAL"))
    E(entity(
        "ent:r2_design_coverage_matched_20260129", "Delivered coverage over the matching January candidate pool",
        "FIGURE", path="outputs/round2_design_coverage_matched_20260129/scatterplot_matrix_v10_delivered_coordinates.png",
        generated_by="act:r2_design_coverage_matched_20260129", retention_tier="ARCHIVAL",
        description="69 reported conditions over 1,147 archived candidates; four executed plate histograms. "
                    "Exact archived selection membership and both coordinate reporting steps are validated. "
                    "The sibling render JSON records source hashes, coordinate checks and PNG/PDF output hashes.",
    ))
    A(activity(
        "act:r2_design_coverage_matched_20260129", "Validate source binding and render matched delivered coverage (#929)",
        "VALIDATION", "DETERMINISTIC", dbtl_phase="LEARN",
        used=["ent:r2_delivered_design_archive", "ent:r2_delivered_design_source_binding",
              "ent:r2_condition_rollup", "ent:r2_nd_predictions"],
        generated=["ent:r2_design_coverage_matched_20260129"], was_associated_with=["agent:mga"],
        parameters=[
            {"name": "delivered_precision", "value": "half the last recorded decimal unit per cell", "source": "condition rollup CSV tokens"},
            {"name": "well_precision_mM", "value": "0.0000005", "source": "six-decimal executed well table"},
            {"name": "well_to_archive_precision", "value": "sum of successive reporting half-units", "source": "coordinate validation"},
        ],
        replay=replay(
            "uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates delivered --no-title --quiet",
            "env:mga_current_2026_07", expected_outputs=["ent:r2_design_coverage_matched_20260129"],
            comparison_method="BYTEWISE", obstacles=[
                "Requires the retained local January archive; acquisition and optional extraction are documented in docs/V10_DELIVERED_COVERAGE.md.",
                "PNG identity requires the same Matplotlib environment; the PDF creation timestamp and its sidecar hash vary across runs.",
            ],
        ),
    ))

    # ---------------------------------------------------------------------
    # Held-out ML benchmark at 740 nm. #552: the manuscript validates the
    # six-factor DESIGN SPACE (not the agentic layer) with a leave-one-condition
    # -out benchmark whose outputs (outputs/table_s2_benchmark/) were unregistered.
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r2_benchmark_results",
            "Held-out ML benchmark at 740 nm: per-model LOO R2 / Precision@5",
            "STATISTIC",
            path="outputs/table_s2_benchmark/benchmark_results.tsv",
            generated_by="act:r2_held_out_benchmark",
            retention_tier="ARCHIVAL",
            description=(
                "Leave-one-condition-out over 70 round-2 conditions at 740 nm: RandomForest "
                "R2=0.472, GradientBoosting 0.584, GaussianProcess 0.523 vs 0.000 naive; "
                "Precision@5 0.60 / 0.60 / 1.00. #717: the naive row is the GLOBAL mean "
                "including the held-out condition (R2 = 0 by construction, a leak); the "
                "held-out floor is -0.029 (ent:r2_benchmark_results_590). Archived as reported."
            ),
        )
    )
    A(
        activity(
            "act:r2_held_out_benchmark",
            "Held-out (leave-one-condition-out) ML benchmark of the six design factors (740 nm, archived)",
            "STATISTICAL_ANALYSIS",
            # #717: REPLAY_NOTE.md beside the artifact has said since 2026-08-04 that this
            # replays to a tolerance (GradientBoosting 0.5839 -> 0.5820, scikit-learn drift),
            # while the record here said SEEDED_STOCHASTIC + BYTEWISE and so FAILED every
            # replay. The record now says what the note says.
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="LEARN",
            description=(
                "Predicts each held-out condition's integrated biomass (AUC_740) from its six "
                "factor concentrations with gradient boosting, random forests and Gaussian-process "
                "regression (tree models seeded random_state=0), against a naive mean baseline. "
                "Tests whether the DESIGN FACTORS carry learnable signal - not the agentic layer. "
                "#717: this is the 740 nm channel; the project reports 590 nm as primary, and the "
                "manuscript-side copy of the script moved to AUC_590 on 2026-08-19 -- see "
                "act:r2_held_out_benchmark_590 for that run from this repository. "
                "The archived run also read the training-fit metric table of ART's earlier "
                "run and printed its first eight rows in its report, under a heading that "
                "calls it cross-validation; the script's heading was corrected on 2026-11-25. "
                "No benchmark figure is computed from that table, and the release carries no "
                "file of that run (#1670, #1805, #1812)."
            ),
            # #557: the benchmark's real inputs — the merged condition/design table it
            # trains on (the EXISTING ent:r2_condition_rollup, same file), plus the design
            # matrix and growth statistics. The development record also lists the
            # training-fit metric record of ART's earlier run, which the script read
            # (scripts/benchmark/run_dry_benchmark.py reads metric_<channel>.csv); the
            # release view prunes it, and the description above says what was read. Until
            # 2026-11-25 this list named that run's cross-validated record instead, which
            # the script never read (#1812).
            used=[
                "ent:r2_design_matrix",
                "ent:r2_growth_statistics",
                "ent:r2_condition_rollup",
            ],
            generated=["ent:r2_benchmark_results"],
            was_associated_with=["agent:analyst"],
            parameters=[
                {"name": "cv", "value": "leave-one-condition-out", "source": "run_dry_benchmark.py"},
                {"name": "n_estimators", "value": "300", "source": "run_dry_benchmark.py"},
                {"name": "random_state", "value": "0", "source": "run_dry_benchmark.py"},
            ],
            replay=replay(
                "python scripts/benchmark/run_dry_benchmark.py --target AUC_740_mean "
                "--naive global --output-dir outputs/table_s2_benchmark",
                "env:mga_current_2026_07",
                seeds=[
                    {
                        "name": "model_random_state",
                        "value": 0,
                        "scope": "sklearn random_state",
                        "note": "random_state=0 for RandomForest and GradientBoosting.",
                    }
                ],
                expected_outputs=["ent:r2_benchmark_results"],
                comparison_method="NUMERIC_TOLERANCE",
                absolute_tolerance=0.003,
                obstacles=[
                    "Reads the merged round-2 condition/design CSV; tree models are seeded so "
                    "the table is reproducible up to library drift.",
                    "GradientBoosting R2 0.5839 (archived) vs 0.5820 here and MAE 0.2795 vs "
                    "0.2808: scikit-learn version drift, byte-identical across consecutive runs "
                    "(outputs/table_s2_benchmark/REPLAY_NOTE.md). absolute_tolerance 0.003 covers it.",
                    "#717: `--naive global` reproduces the archived leaky naive row on purpose; "
                    "the script's default is the fold-wise held-out mean.",
                    "#743: the archived GaussianProcess row was produced UNSEEDED (no "
                    "random_state on GaussianProcessRegressor, whose n_restarts_optimizer drew "
                    "from the global numpy RNG), so it is one draw of a distribution: over 12 "
                    "draws R2 ranged 0.4989-0.5616 and Precision@5 fell 1.00->0.80 once. The "
                    "script now seeds it (random_state=0), which pins the MODAL optimum and "
                    "reproduces the archived row exactly -- so this replay is stable now, but "
                    "the archived number was not a reproducible quantity when it was recorded.",
                ],
            ),
        )
    )

    # ---------------------------------------------------------------------
    # #717 (external review 2026-09-08): the released benchmark targeted AUC_740 while
    # the manuscript-side copy (hardcoding one laptop's path) had moved to AUC_590,
    # the channel this campaign reports as primary; and the naive baseline was the
    # global mean INCLUDING the held-out condition, forcing R2 = 0 by construction.
    # Computed ALONGSIDE the archived 740 run (hard constraint): same script, target
    # parameterised, naive baseline fold-wise (R2 = 1 - (n/(n-1))^2 = -0.029 at n=70).
    # No ART metric table existed for 590 when this ran, so its report has no ART section.
    # The 590 nm ART run of November 2026 is act:r2_art_590_run (#1787).
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r2_benchmark_results_590",
            "Held-out ML benchmark at 590 nm, fold-wise naive baseline (#717)",
            "STATISTIC",
            path="outputs/table_s2_benchmark_590/benchmark_results.tsv",
            generated_by="act:r2_held_out_benchmark_590",
            retention_tier="ARCHIVAL",
            description=(
                "Leave-one-condition-out over 70 round-2 conditions at 590 nm: RandomForest "
                "R2=0.510, GradientBoosting 0.588, GaussianProcess 0.608 vs -0.029 for the "
                "fold-wise naive mean; Precision@5 0.60 / 0.60 / 1.00. Matches the "
                "manuscript-side 590 table (RF 0.5101, GB 0.5874, GP 0.6075) to library drift. "
                "At 740 nm with the same fold-wise baseline the learned models are unchanged "
                "(0.472 / 0.582 / 0.523) and the naive row is likewise -0.029."
            ),
        )
    )
    E(
        entity(
            "ent:r2_benchmark_run_metadata_590",
            "Benchmark run metadata: target channel, naive mode, library versions",
            "STATISTIC",
            path="outputs/table_s2_benchmark_590/RUN_METADATA.json",
            generated_by="act:r2_held_out_benchmark_590",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_held_out_benchmark_590",
            "Held-out ML benchmark of the six design factors at 590 nm with a held-out naive baseline (#717)",
            "STATISTICAL_ANALYSIS",
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="LEARN",
            description=(
                "act:r2_held_out_benchmark re-run from this repository on the 590 nm channel the "
                "project reports as primary, with the naive baseline computed per fold from "
                "training conditions only. Same models, seeds and CV split; the target is named "
                "in the outputs (RUN_METADATA.json, table title)."
            ),
            # #745: the archived 740 nm table is NOT an input -- this run recomputes the
            # same quantity on the other channel. Their correspondence is carried by
            # claim:r2_factors_carry_learnable_signal, which cites both activities.
            used=[
                "ent:r2_design_matrix",
                "ent:r2_growth_statistics",
                "ent:r2_condition_rollup",
            ],
            generated=["ent:r2_benchmark_results_590", "ent:r2_benchmark_run_metadata_590"],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "target", "value": "AUC_590_mean", "source": "run_dry_benchmark.py --target"},
                {"name": "naive_baseline", "value": "fold-wise training mean", "source": "run_dry_benchmark.py --naive fold"},
                {"name": "cv", "value": "leave-one-condition-out", "source": "run_dry_benchmark.py"},
                {"name": "n_estimators", "value": "300", "source": "run_dry_benchmark.py"},
                {"name": "random_state", "value": "0", "source": "run_dry_benchmark.py (all three estimators, incl. the GP since #743)"},
            ],
            replay=replay(
                "python scripts/benchmark/run_dry_benchmark.py --target AUC_590_mean "
                "--naive fold --output-dir outputs/table_s2_benchmark_590",
                "env:mga_current_2026_07",
                seeds=[
                    {
                        "name": "model_random_state",
                        "value": 0,
                        "scope": "sklearn random_state",
                        "note": "random_state=0 for RandomForest and GradientBoosting.",
                    }
                ],
                expected_outputs=["ent:r2_benchmark_results_590"],
                comparison_method="NUMERIC_TOLERANCE",
                absolute_tolerance=0.003,
                obstacles=[
                    "GradientBoosting moves in the third decimal across scikit-learn versions "
                    "(see act:r2_held_out_benchmark); the same tolerance is declared here.",
                    "#743: all three estimators are seeded here (the GP was not, before this "
                    "run), so this table is invariant to the process's global numpy RNG. Its GP "
                    "row is the modal optimum -- 9 of 12 unseeded draws at 590 nm -- with the "
                    "others spanning R2 0.5988-0.6290, all at Precision@5 1.00.",
                ],
            ),
        )
    )
    claims.append(
        {
            "claim_id": "claim:r2_factors_carry_learnable_signal",
            "claim_type": "FINDING",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "claim_text": (
                "The six designed factors carry learnable signal about round-2 growth: "
                "leave-one-condition-out gradient boosting, random forests and Gaussian-process "
                "regression predict held-out integrated biomass at R2 = 0.51-0.61 on the primary "
                "590 nm channel (0.47-0.58 on the archived 740 nm run) against -0.03 for the "
                "held-out naive mean (#717: the archived table's 0.00 naive row used the global "
                "mean including the held-out condition), recovering 3-5 of the 5 highest-growth "
                "conditions (Precision@5 0.60-1.00) on both channels. This validates the FACTOR "
                "SPACE - the six variables and their ranges - not the agentic interpretation "
                "layer, which is tested separately by the Det-MD ablation "
                "(claim:r2_det_md_recovers_four)."
            ),
            "confidence_basis": (
                "All three estimators seeded (random_state=0) over a fixed "
                "leave-one-condition-out split. ART, fitted separately at 590 nm in November "
                "2026 without design MPOB_001 (act:r2_art_590_run), reaches a 10-fold "
                "cross-validated R2 of 0.616 over 288 wells; on the 69 condition means it "
                "shares with this benchmark its R2 is 0.665 beside 0.49-0.59 for the three "
                "models, and the differences in error lie within or at the edge of their "
                "resampling uncertainty. That comparison and the paired differences are recorded "
                "outside this manifest, in provenance/art_590_prediction_errors/results. It "
                "agrees that the factors carry signal; no model is claimed to predict better "
                "than another. "
                "Data-driven surrogates, "
                "not mechanistic FBA, capture the ranking structure. #743: the GP was UNSEEDED "
                "when the archived 740 nm table was produced, so its row there is one draw "
                "(modal, but drawn) of a distribution spanning R2 0.4989-0.5616 with "
                "Precision@5 1.00 in 11 of 12 draws and 0.80 in one. The conclusion is "
                "unaffected -- every learned model clears the held-out floor by a wide margin "
                "on both channels under every draw -- but the GP's exact R2 and its "
                "Precision@5 1.00 should not be quoted as reproducible to the digit."
            ),
            "asserted_by": "act:r2_held_out_benchmark",
            "derived_from_activities": [
                "act:r2_held_out_benchmark",
                "act:r2_held_out_benchmark_590",
            ],
            "evidence": [
                {
                    "description": (
                        "590 nm (primary channel), fold-wise naive baseline: GaussianProcess LOO "
                        "R2 0.608 (best); GB 0.588; RF 0.510; naive -0.029 (#717)."
                    ),
                    "entity_ref": "ent:r2_benchmark_results_590",
                    "statistic_name": "loo_r2_gaussian_process_590",
                    "statistic_value": 0.6075,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": (
                        "740 nm (archived run): GradientBoosting LOO R2 0.584 (best of the "
                        "naive-beating models); RF 0.472; GP 0.523; naive 0.000 -- the global "
                        "mean including the held-out condition (#717); fold-wise it is -0.029 "
                        "and the learned models are unchanged."
                    ),
                    "entity_ref": "ent:r2_benchmark_results",
                    "statistic_name": "loo_r2_gradient_boosting",
                    "statistic_value": 0.5839,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": (
                        "Held-out naive floor at n = 70: R2 = 1 - (70/69)^2 = -0.029 on either "
                        "channel; the archived 0.000 is a leak, not a property of the predictor."
                    ),
                    "entity_ref": "ent:r2_benchmark_results_590",
                    "statistic_name": "loo_r2_naive_fold_mean",
                    "statistic_value": -0.0292,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": "Precision@5 recovers 3-5 of the top-5 growth conditions (GP 1.00, RF/GB 0.60).",
                    "entity_ref": "ent:r2_benchmark_results",
                    "statistic_name": "precision_at_5_gp",
                    "statistic_value": 1.0,
                    "evidence_strength": "MEDIUM",
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "Refit on permuted growth values; if held-out R2 stays above the naive baseline "
                "the signal is an artefact of the CV procedure."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        }
    )

    # ---------------------------------------------------------------------
    # #720 (external review 2026-09-08): the pairwise response-surface grid (Figure 7)
    # chose its RBF smoothing by leave-one-out and printed that same loop's RMSE and R2
    # as the surfaces' skill -- a tuning score, not a held-out estimate. Computed
    # ALONGSIDE (hard constraint): the first-version grid in
    # outputs/round2_response_surface_grid/ is untouched and unregistered; this run
    # writes to a new directory, reports a NESTED leave-one-out skill (smoothing chosen
    # on the other n-1 conditions for every held-out one), keeps the tuning score in its
    # own column, and adds a plate-referenced variant beside the raw one.
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r2_response_surface_skill",
            "Response-surface skill table: nested held-out vs smoothing-selection scores (#720)",
            "STATISTIC",
            path="outputs/round2_response_surface_grid_nested_cv/response_surface_grid_590nm_skill.tsv",
            generated_by="act:r2_response_surface_grid_nested_cv",
            retention_tier="ARCHIVAL",
            description=(
                "One row per metric, reference mode, and control arm (#772). Reported fits "
                "and held-out skill retain ctrl_media; control-excluded rows are diagnostics "
                "with their own condition counts. Raw, control included: AUC above baseline held-out "
                "R2 0.645 (tuning 0.648, optimism +0.003); fitted maximum slope held-out 0.698 "
                "(tuning 0.731, optimism +0.033). Plate-referenced (each well minus its own "
                "plate's ctrl_media mean): AUC 0.588 (tuning 0.592); slope 0.704 (tuning 0.719). "
                "So the first version's ~0.65 / ~0.73 were tuning scores; the held-out figures "
                "are ~0.65 / ~0.70, and referencing to plate lowers the AUC surface's skill "
                "by ~0.06 while leaving the slope surface's unchanged."
            ),
        )
    )
    E(
        entity(
            "ent:r2_response_surface_grid_nested_cv",
            "Pairwise response-surface grid at 590 nm, nested held-out skill in the title (#720)",
            "FIGURE",
            path="outputs/round2_response_surface_grid_nested_cv/response_surface_grid_590nm.png",
            generated_by="act:r2_response_surface_grid_nested_cv",
            retention_tier="ARCHIVAL",
            description=(
                "The Figure 7 grid re-rendered with the nested leave-one-out RMSE and R2 as "
                "the skill figure and the smoothing-selection R2 named as a tuning score. The "
                "title states that the surfaces carry no pointwise uncertainty band; the "
                "per-condition held-out residuals are in the sibling _conditions.tsv."
            ),
        )
    )
    E(
        entity(
            "ent:r2_response_surface_grid_plate_referenced",
            "Pairwise response-surface grid at 590 nm on plate-referenced metrics (#720)",
            "FIGURE",
            path="outputs/round2_response_surface_grid_nested_cv/response_surface_grid_590nm_plate_referenced.png",
            generated_by="act:r2_response_surface_grid_nested_cv",
            retention_tier="ARCHIVAL",
            description=(
                "Same grid on each well's metric minus the mean of its own plate's ctrl_media "
                "wells, so the surfaces are fitted on within-plate contrasts and plate offsets "
                "cancel by construction. Condition and plate are confounded in round 2, so "
                "this is the comparison that is identifiable; it is reported beside the raw "
                "grid, not instead of it."
            ),
        )
    )
    A(
        activity(
            "act:r2_response_surface_grid_nested_cv",
            "Pairwise response-surface grid with nested held-out skill and a plate-referenced variant (#720)",
            "STATISTICAL_ANALYSIS",
            "TOLERANCE_REPRODUCIBLE",
            dbtl_phase="LEARN",
            description=(
                "Thin-plate-spline RBF surfaces over the six designed factors, one per "
                "kinetic metric (AUC above baseline on every well; fitted maximum slope on "
                "fit_quality_ok wells). Smoothing chosen by leave-one-out over "
                "(0.01, 0.03, 0.1, 0.3, 1, 3, 10); skill reported as the NESTED leave-one-out "
                "RMSE, each condition predicted by a surface whose smoothing was chosen "
                "without it. Both reference modes rendered from one command."
            ),
            used=["ent:r2_kinetic_fits_590", "ent:r2_condition_rollup"],
            generated=[
                "ent:r2_response_surface_skill",
                "ent:r2_response_surface_grid_nested_cv",
                "ent:r2_response_surface_grid_plate_referenced",
            ],
            was_associated_with=["agent:mga"],
            parameters=[
                {"name": "reference_condition", "value": "MPOB_008", "source": "regenerate_response_surface_grid.py --reference"},
                {"name": "reference_mode", "value": "both", "source": "regenerate_response_surface_grid.py --reference-mode"},
                {"name": "kernel", "value": "thin_plate_spline", "source": "regenerate_response_surface_grid.py --kernel"},
                {"name": "skill_estimator", "value": "nested leave-one-condition-out", "source": "regenerate_response_surface_grid.py (#720)"},
            ],
            replay=replay(
                "uv run python scripts/regenerate_response_surface_grid.py "
                "--reference MPOB_008 --wavelength 590 --reference-mode both "
                "--output-dir outputs/round2_response_surface_grid_nested_cv",
                "env:mga_current_2026_07",
                expected_outputs=["ent:r2_response_surface_skill"],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=1e-06,
                absolute_tolerance=1e-09,
                obstacles=[
                    "The RBF fit is a dense linear solve; results are stable to solver "
                    "round-off across BLAS builds. The two PNGs are not compared: they embed "
                    "matplotlib's version string and font rasterisation.",
                ],
            ),
        )
    )

    # ---------------------------------------------------------------------
    # 48-well independent reproduction (Figure 8): the phase decomposition. #552.
    # The +76.7% / +23.2% split is stated in round0/campaign_index but its
    # generating experiment (outputs/round2_48well_validation/) was unregistered.
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r2_48well_validation",
            "48-well reproduction vs control (per-metric percent change)",
            "STATISTIC",
            path="outputs/round2_48well_validation/validation_vs_control.csv",
            generated_by="act:r2_48well_reproduction",
            retention_tier="ARCHIVAL",
            description=(
                "Robust-peak, raw-peak, endpoint and AUC change vs the MP_plus control for the "
                "top-five designs plus published MP, in a shaken 48-well reproduction (n=3)."
            ),
        )
    )
    E(
        entity(
            "ent:r2_48well_figure",
            "Figure 8 - 48-well independent reproduction",
            "FIGURE",
            path="outputs/round2_48well_validation/figure_48well_validation.png",
            generated_by="act:r2_48well_reproduction",
            retention_tier="ARCHIVAL",
        )
    )
    A(
        activity(
            "act:r2_48well_reproduction",
            "Independent 48-well shaken-microplate reproduction of the top-five designs",
            "STATISTICAL_ANALYSIS",
            "DETERMINISTIC",
            dbtl_phase="TEST",
            description=(
                "Analyses the orthogonal 48-well shaken reproduction (larger volume, fresh "
                "inocula, abs600, one plate so condition and plate are not confounded) of the "
                "top-five MaxPro designs against both the MP_plus control and published MP, using "
                "an outlier-robust 5-read centred-median peak."
            ),
            used=["ent:r2_design_matrix"],
            generated=["ent:r2_48well_validation", "ent:r2_48well_figure"],
            was_associated_with=["agent:analyst"],
            parameters=[
                {
                    "name": "peak_estimator",
                    "value": "5-read centred median (spike-robust)",
                    "source": "analyze_round2_48well_validation.py",
                },
                {"name": "n_wells", "value": "3", "source": "analyze_round2_48well_validation.py"},
            ],
            replay=replay(
                "python scripts/analyze_round2_48well_validation.py",
                "env:mga_current_2026_07",
                expected_outputs=["ent:r2_48well_validation"],
                comparison_method="BYTEWISE",
                obstacles=["Reads the 48-well plate export from data/experimental."],
            ),
        )
    )
    claims.append(
        {
            "claim_id": "claim:r2_phase_decomposition",
            "claim_type": "FINDING",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "claim_text": (
                "In an independent 48-well shaken-microplate reproduction (Figure 8), the two "
                "contributions separate cleanly on one plate: the knowledge-derived MP_plus "
                "control alone reaches +76.7% robust-peak OD over published MP (0.5624 vs 0.3182 - "
                "this gain is DBTL0's), and the data-driven designs then add a further +23.2% over "
                "MP_plus (MPOB_008, Holm p=0.0019; MPOB_068 +22.9%, MPOB_045 +17.1%, MPOB_058 "
                "+7.5%, MPOB_041 -20.4%). The result is metric-dependent: MPOB_058 is +7.5% on "
                "robust peak and -35.7% on endpoint OD."
            ),
            "confidence_basis": (
                "Deterministic analysis; the only experiment here where condition and plate are "
                "not confounded (all seven conditions and both comparators on one plate). The "
                "robust-peak estimator was adopted after a single control-well excursion and is a "
                "retrospective choice; the raw-peak sensitivity is in the same output. It "
                "reproduces the media's performance, not the field's ranking (Spearman rho=-0.20 "
                "vs the screen order). The DBTL0 attribution of the +76.7% half is in round0."
            ),
            "asserted_by": "act:r2_48well_reproduction",
            "derived_from_activities": ["act:r2_48well_reproduction"],
            "evidence": [
                {
                    "description": "MP_plus vs published MP: +76.7% robust-peak (0.5624 vs 0.3182).",
                    "entity_ref": "ent:r2_48well_validation",
                    "statistic_name": "mp_plus_over_published_mp_pct",
                    "statistic_value": PHASE_MP_PLUS_OVER_PUBLISHED_PCT,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": "MPOB_008 vs MP_plus control: +23.2% robust-peak, Holm p=0.0019.",
                    "entity_ref": "ent:r2_48well_validation",
                    "statistic_name": "mpob008_over_mp_plus_pct",
                    "statistic_value": PHASE_DESIGNS_OVER_MP_PLUS_PCT,
                    "evidence_strength": "HIGH",
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "A reproduction at larger n or a different robust-peak window that collapses "
                "either the +76.7% or the +23.2% gain would refute the decomposition."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        }
    )

    # ---------------------------------------------------------------------
    # Named-response Sobol recompute (#544): the sensitivity ranking is
    # response-dependent. The published table was fit to an unnamed
    # max-across-timepoints fallback; outputs/sobol_named_response/ was unregistered.
    # ---------------------------------------------------------------------
    E(
        entity(
            "ent:r2_sobol_named_canary",
            "Named-response Sobol - canary (max_Abs740, reproduces published)",
            "STATISTIC",
            path="outputs/sobol_named_response/CANARY_r2_max740_rerun/sensitivity_sobol_named_response.csv",
            generated_by="act:r2_sobol_named_response",
            retention_tier="ARCHIVAL",
            description=(
                "Seeded recompute against the PUBLISHED response (max_Abs740): Phosphate ST 0.665, "
                "PQQ 0.057 - within +-0.012 of the published table, rank-identical."
            ),
        )
    )
    E(
        entity(
            "ent:r2_sobol_named_canary_indices",
            "Named-response Sobol - canary indices only (the replay-compared artifact, #754)",
            "STATISTIC",
            path="outputs/sobol_named_response/CANARY_r2_max740_rerun/sobol_indices.csv",
            generated_by="act:r2_sobol_named_response",
            retention_tier="ARCHIVAL",
            description=(
                "ingredient / S1 / ST from the canary, without the bootstrap confidence "
                "columns. Seeded S1/ST reproduce to the digit across processes; S1_conf/"
                "ST_conf did not, because SALib 1.5.2's analyze(seed=) does not reach its "
                "bootstrap resampling (measured: two seeded calls, ST equal, ST_conf 28% "
                "apart). The claim rests on the indices, so the replay compares these."
            ),
        )
    )
    E(
        entity(
            "ent:r2_sobol_named_600peak",
            "Named-response Sobol - 600 nm peak (response flips)",
            "STATISTIC",
            path="outputs/sobol_named_response/r2_600_peak/sensitivity_sobol_named_response.csv",
            generated_by="act:r2_sobol_named_response",
            retention_tier="ARCHIVAL",
            description=(
                "On max_OD600 (same-culture 600 nm) NH4 (0.515) and succinate (0.473) lead and "
                "phosphate falls to 0.122 - the opposite ordering from 740 nm."
            ),
        )
    )
    A(
        activity(
            "act:r2_sobol_named_response",
            "Recompute Sobol sensitivity against explicitly named responses (#544)",
            "STATISTICAL_ANALYSIS",
            "SEEDED_STOCHASTIC",
            dbtl_phase="LEARN",
            description=(
                "Recomputes Sobol total-order indices against an EXPLICITLY NAMED response instead "
                "of the unnamed max-across-timepoints fallback the published table was fit to. GP "
                "config held identical to the producer; sampler seeded. One cell per named "
                "response (740 peak/AUC, 600 peak/AUC, round 1)."
            ),
            used=["ent:r2_growth_statistics"],
            generated=[
                "ent:r2_sobol_named_canary",
                "ent:r2_sobol_named_canary_indices",
                "ent:r2_sobol_named_600peak",
            ],
            was_associated_with=["agent:analyst"],
            parameters=[
                {"name": "seed", "value": "0", "source": "recompute_sobol_named_response.py"},
                {"name": "n_samples", "value": "1024", "source": "recompute_sobol_named_response.py"},
                {
                    "name": "gp",
                    "value": "isotropic RBF, alpha=1e-6, 10 restarts, normalize_y",
                    "source": "recompute_sobol_named_response.py",
                },
            ],
            replay=replay(
                # #754: this used to write to `T=$(mktemp -d) ... --out-dir $T/canary` so as
                # not to clobber the recorded cell (#556). That made the spec self-defeating:
                # the recorded path was never written, so every replay tripped the #403
                # vacuous-pass guard ("command exited 0 but did not write this path") and
                # the activity FAILED continuously from registration. The harness backs up
                # and restores every write target, which is the protection #556 wanted; the
                # script's own refusal is lifted with --force for exactly that reason.
                "python scripts/recompute_sobol_named_response.py "
                "--stats outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/"
                "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv "
                "--response max_Abs740_absolute --wavelength 740 --evidence RECORDED_BY_INSTRUMENT "
                "--elapsed 'max over 3.00/24.00/47.67 h' "
                "--out-dir outputs/sobol_named_response/CANARY_r2_max740_rerun --force "
                "--seed 0 --n-samples 1024",
                "env:mga_current_2026_07",
                seeds=[
                    {
                        "name": "sobol_sampler",
                        "value": 0,
                        "scope": "SALib.sample.sobol seed",
                        "note": "CLI --seed 0; sampler seeded so the table is reproducible.",
                    }
                ],
                # The compared artifact is the indices file, not the full table (#754):
                # S1_conf/ST_conf come from a bootstrap that SALib 1.5.2's analyze(seed=)
                # does not seed, so the recorded CIs were one draw and cannot reproduce
                # (28% apart on ST_conf between runs); S1/ST reproduce to the digit.
                expected_outputs=["ent:r2_sobol_named_canary_indices"],
                comparison_method="NUMERIC_TOLERANCE",
                relative_tolerance=0.012,
                obstacles=[
                    "Requires the round-2 replicate-statistics TSV (local-only outputs/).",
                    "The full sensitivity_sobol_named_response.csv is regenerated too but is "
                    "not compared: its confidence columns were an unseeded bootstrap when "
                    "recorded (#754). The script now seeds the global RNG before analyze(), "
                    "so runs from 2026-09-10 on reproduce those columns as well -- against "
                    "each other, not against the recorded draw.",
                ],
            ),
        )
    )
    claims.append(
        {
            "claim_id": "claim:r2_sobol_response_dependent",
            "claim_type": "FINDING",
            "status": "SUPPORTED",
            "confidence": "HIGH",
            "claim_text": (
                "Sobol total-order sensitivity is RESPONSE-DEPENDENT. On the 740 nm readout "
                "phosphate leads (ST 0.665 on peak, 0.646 on the integrated run), but on the "
                "same-culture 600 nm axis (NH4)2SO4 (0.515) and succinate (0.473) lead while "
                "phosphate falls to 0.122. PQQ is robustly bottom-2 on every response tested (last "
                "on 740 nm, 5th of 6 on 600 nm). The published 'phosphate is most sensitive' "
                "statement is therefore only true of the 740 nm response, which the original table "
                "never named."
            ),
            "confidence_basis": (
                "The GP configuration is held identical to the producer and the sampler is seeded, "
                "so the movement is attributable to the RESPONSE choice, not to a model or sampler "
                "change; the canary reproduces the published max_Abs740 table within +-0.012, "
                "rank-identical. Root cause (unnamed-response fallback + keyless GP cache) fixed in "
                "generate_optimization_report.py (#545/#547)."
            ),
            "asserted_by": "act:r2_sobol_named_response",
            "derived_from_activities": ["act:r2_sobol_named_response"],
            "evidence": [
                {
                    "description": "740 nm peak: Phosphate ST 0.665 (#1), PQQ 0.057 (#6).",
                    "entity_ref": "ent:r2_sobol_named_canary",
                    "statistic_name": "sobol_st_phosphate_740peak",
                    "statistic_value": 0.665,
                    "evidence_strength": "HIGH",
                },
                {
                    "description": "600 nm peak: NH4 0.515 (#1), succinate 0.473 (#2), phosphate 0.122 (#3).",
                    "entity_ref": "ent:r2_sobol_named_600peak",
                    "statistic_name": "sobol_st_nh4_600peak",
                    "statistic_value": 0.515,
                    "evidence_strength": "HIGH",
                },
            ],
            "falsifiable": True,
            "falsification_test": (
                "Recompute at a different seed; a 740-vs-600 top-factor reversal that survives "
                "reseeding confirms it is a response effect, while one that vanishes refutes it."
            ),
            "human_reviewed": True,
            "reviewed_by": "agent:analyst",
        }
    )

    gaps = load_gap_records("round2")

    derived_from = [
        {
            "manifest_id": round1["manifest_id"],
            "path": "data/provenance/round1_manifest.yaml",
            "round_id": round1["round_id"],
            "sha256": canonical_manifest_sha256(round1),
            "relationship": "PRECEDING_ROUND",
        }
    ]

    return assemble(
        manifest_id="microgrow:dbtl2_provenance_manifest",
        round_id="DBTL2",
        round_meta={
            "round_id": "DBTL2",
            "round_number": 2,
            # CORRECTED 2026-07-31. Said "v10 (repeat)". It is NOT a repeat: over the 69
            # shared Condition_IDs not one of the six factors matches round 1 on any
            # condition, and round-2 methanol reaches 499.94 mM against round-1's 149.28 mM.
            # Section 2.2 of repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md has said so since
            # 2026-07; the manifest had not been updated, so the record that is supposed to
            # be authoritative was the one still asserting the refuted version.
            "design_version": "v10 condition IDs, DIFFERENT factor levels (not a repeat)",
            "phases_covered": ["DESIGN", "BUILD", "TEST", "LEARN"],
            "executed_start": "2026-05-01",
            "executed_end": "2026-06-30",
            "preceding_round": "DBTL1",
            "n_conditions": 69,
            "n_plates": 4,
            "summary": (
                "Re-use of the v10 CONDITION IDS with different factor levels - NOT a repeat "
                "of the v10 design, since no condition matches round 1 on any of the six "
                "factors - in 96-well Biolog PM08 plates with kinetic "
                "740/590 nm readout and calibrated arsenazo III Nd, plus an orthogonal validation "
                "in 48-well shaken microplates. Introduced paired abiotic controls at t1 and t2, "
                "which refuted the precipitation-risk model and forced t2 as the canonical "
                "endpoint. ART, an external tool, was fitted to this round's data outside "
                "this repository."
            ),
        },
        agents=agents,
        entities=entities,
        activities=activities,
        modalities=modalities,
        corrections=[],
        claims=claims,
        gaps=gaps,
        derived_from=derived_from,
        statement=(
            "Round-2 provenance is reproducible from the pinned collaborator deliverables forward: "
            "the adapters, replicate statistics, clustering, Pareto, precipitation model, abiotic "
            "diagnostics, paired-biology analysis and cross-round comparison are all deterministic "
            "and replayable, and the Monte-Carlo Pareto analysis is seeded. Kinetic curve fitting "
            "is reproducible within the stated tolerance. Five kinds of step sit outside that set: the "
            "decision to re-use the v10 condition IDs with new factor levels (CORRECTED 2026-07-31 "
                "from 'repeat the v10 design'), wet-lab execution, the two instrument measurements, "
            "the language-model-authored interpretation, and ART's model fitting. Each freezes the "
            "outputs it records under a SHA256. ART's fitting is where the chain breaks: it was done "
            "outside this repository, in an environment that is not held here, so a fit cannot be "
            "repeated from this record, and only the files recorded as its outputs are pinned "
            "(CORRECTED 2026-11-25, #1811: this passage said that ART's model and recommendations "
            "were unpinned; it predated the 590 nm ART run). "
            "The collaborator's arsenazo calibration code is likewise external "
            "(gap:r2_external_rollup_pipeline), though the inputs to refit it are retained here "
            "(gap:r2_arsenazo_calibration_not_reimplemented) and the kinetic rollup's "
            "per-condition ordering has been independently reproduced."
        ),
    )


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------
