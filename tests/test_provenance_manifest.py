"""Tests for the standardized DBTL provenance manifest.

Covers three layers:

1. **Schema** — the LinkML schema at
   ``src/microgrowagents/schema/provenance_manifest.yaml`` defines the classes,
   slots and enums the manifest standard promises.
2. **Instances** — the round-1 and round-2 manifests in ``data/provenance/``
   validate against that schema and describe the real campaign.
3. **Semantics** — the reproducibility model (deterministic closure, boundary
   freezing, replay plan, integrity checks) behaves as specified.

The semantics layer is where "reproducible up to but excluding nondeterministic
steps" is made operational: a manifest only earns that claim if every
nondeterministic activity freezes its outputs under a checksum, so downstream
deterministic activities can be replayed from pinned inputs.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import os

import pytest
import yaml

from microgrowagents.provenance.manifest import (
    REPLAYABLE_DETERMINISM_CLASSES,
    IntegrityIssue,
    boundary_activities,
    build_replay_plan,
    check_manifest_integrity,
    deterministic_closure,
    load_manifest,
    summarize_reproducibility,
    unacknowledged_errors,
    verify_entity_checksums,
)
from microgrowagents.utils.distribution_availability import combined_frozen_availability
from tests.release_tree import unless_shipped

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = REPO_ROOT / "src" / "microgrowagents" / "schema" / "provenance_manifest.yaml"
MANIFEST_DIR = REPO_ROOT / "data" / "provenance"
ROUND1_MANIFEST = MANIFEST_DIR / "round1_manifest.yaml"
ROUND2_MANIFEST = MANIFEST_DIR / "round2_manifest.yaml"
CAMPAIGN_INDEX = MANIFEST_DIR / "campaign_index.yaml"


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


#: The manifests describe local-only data (``data/`` is not tracked, per the
#: 2026-06-15 policy), so they are generated artifacts rather than checked-in
#: fixtures. Instance-layer tests skip where they have not been built.
MANIFESTS_BUILT = ROUND1_MANIFEST.exists() and ROUND2_MANIFEST.exists()

#: The environment variable that means "this job promised to build the manifests".
#: Deliberately NOT the generic `CI`. Issue #94: gating on `CI` made *any* job that sets
#: it — including ones with nothing to do with provenance — fail at COLLECTION when the
#: manifests were absent. The intent was to stop the suite silently shrinking, and that
#: intent is preserved; only the blast radius changes. Set in .github/workflows/main.yaml
#: on the pytest step that follows `just build-provenance-manifest`.
REQUIRE_MANIFESTS_ENV = "MGA_REQUIRE_PROVENANCE_MANIFESTS"


def manifests_required(env: Mapping[str, str]) -> bool:
    """Whether this run PROMISED to have built the manifests."""
    return env.get(REQUIRE_MANIFESTS_ENV, "").strip().lower() in {"1", "true", "yes"}


def check_manifest_expectation(manifests_built: bool, env: Mapping[str, str]) -> None:
    """Raise when a job that promised manifests does not have them.

    Extracted from module scope so both branches are unit-testable — the previous version
    could only be exercised by arranging a whole CI run, which is why the over-broad `CI`
    gate went unnoticed until a review read it.
    """
    if manifests_required(env) and not manifests_built:
        raise RuntimeError(
            f"provenance manifests are absent although {REQUIRE_MANIFESTS_ENV} is set. "
            "The workflow must run `just build-provenance-manifest` before pytest. "
            "Skipping here would report green on an unexercised layer, which is what "
            "issue #87 was about. If this is not a provenance job, unset the variable "
            "rather than gating on the generic CI (issue #94)."
        )


check_manifest_expectation(MANIFESTS_BUILT, os.environ)

_NEEDS_BUILD = pytest.mark.skipif(
    not MANIFESTS_BUILT,
    reason="provenance manifests not built locally — run `just build-provenance-manifest`",
)

#: Some instance checks need local campaign artifacts, not merely built manifests.
#: This directory-level marker is retained for those checks, but is not proof that
#: every artifact is installed. The clustering and boundary checks below inspect
#: their actual inputs because partial downloads can create data/experimental/
#: while leaving local-only or withheld originals absent (#1202).
_NEEDS_LOCAL_ARTIFACTS = pytest.mark.skipif(
    not (REPO_ROOT / "data" / "experimental").exists(),
    reason=(
        "requires local data/ artifacts to hash — these are local-only by repo policy, "
        "so this assertion cannot run on a fresh checkout (see issue #87)"
    ),
)


@pytest.fixture(scope="module")
def round1() -> dict:
    if not ROUND1_MANIFEST.exists():
        pytest.skip("run `just build-provenance-manifest`")
    return load_manifest(ROUND1_MANIFEST)


@pytest.fixture(scope="module")
def round2() -> dict:
    if not ROUND2_MANIFEST.exists():
        pytest.skip("run `just build-provenance-manifest`")
    return load_manifest(ROUND2_MANIFEST)


@pytest.fixture(params=["round1", "round2"])
def manifest(request, round1, round2) -> dict:
    """Both real manifests, parametrized."""
    return {"round1": round1, "round2": round2}[request.param]


def _minimal_manifest(activities: list[dict], entities: list[dict]) -> dict:
    """Build a synthetic manifest skeleton for semantics tests."""
    return {
        "manifest_id": "test:manifest",
        "schema_version": "1.0.0",
        "round_id": "TEST",
        "campaign": {"campaign_id": "test:campaign", "title": "test"},
        "entities": entities,
        "activities": activities,
    }


# --------------------------------------------------------------------------
# 1. Schema layer — MOVED to tests/test_provenance_schema.py (#230): those
# tests need only the tracked schema, so they run in the fast tier while this
# module (instance + semantics layers, build/hash-dependent) stays excluded
# via tests/slow_modules.txt.
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# 2. Instance layer
# --------------------------------------------------------------------------


@_NEEDS_BUILD
def test_build_produces_the_full_manifest_set():
    """A build emits both rounds plus the campaign index."""
    assert ROUND1_MANIFEST.exists()
    assert ROUND2_MANIFEST.exists()
    assert CAMPAIGN_INDEX.exists()


@_NEEDS_BUILD
@pytest.mark.skipif(shutil.which("linkml-validate") is None, reason="linkml-validate not installed")
@pytest.mark.parametrize("path", [ROUND1_MANIFEST, ROUND2_MANIFEST])
def test_manifest_validates_against_schema(path):
    """Authoritative check: linkml-validate accepts the manifest."""
    result = subprocess.run(
        [
            "linkml-validate",
            "--schema",
            str(SCHEMA_PATH),
            "--target-class",
            "ProvenanceManifest",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"{path.name} failed validation:\n{result.stdout}\n{result.stderr}"


def test_round_manifests_cover_the_three_requested_scopes(manifest):
    """Each round must carry recommendations, design, and interpretation lineage."""
    types = {a["activity_type"] for a in manifest["activities"]}
    assert "DESIGN_GENERATION" in types
    assert "INTERPRETATION" in types
    assert types & {"RECOMMENDATION_GENERATION", "OPTIMIZATION"}


def test_round_manifests_cover_all_dbtl_phases(manifest):
    phases = {a["dbtl_phase"] for a in manifest["activities"] if a.get("dbtl_phase")}
    assert {"DESIGN", "BUILD", "TEST", "LEARN"} <= phases


@_NEEDS_LOCAL_ARTIFACTS
def test_manifests_have_no_silent_integrity_errors(manifest):
    """A break in the chain is allowed; an *undeclared* break is not."""
    errors = unacknowledged_errors(manifest)
    assert errors == [], "\n".join(str(e) for e in errors)


def test_declared_gap_acknowledges_an_integrity_error():
    """A break covered by a declared gap is reported but tolerated.

    Exercised synthetically rather than against the real manifests: as of
    2026-07-25 both rounds are free of integrity errors, and a test that
    depended on a real break would silently invert its meaning the moment the
    break was fixed.
    """
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:external_model",
                "activity_type": "MODELING",
                "determinism": "NONDETERMINISTIC_COMPUTATIONAL",
                "used": [],
                "generated": ["ent:model"],
                "nondeterminism": {"kind": "UNSEEDED_STOCHASTIC", "verification_strategy": "x"},
            }
        ],
        entities=[{"entity_id": "ent:model", "generated_by": "act:external_model"}],
    )
    unacknowledged = [i for i in check_manifest_integrity(m) if i.code == "UNFROZEN_BOUNDARY_OUTPUT"]
    assert unacknowledged and not unacknowledged[0].acknowledged
    assert unacknowledged_errors(m), "an undeclared break must fail the gate"

    m["gaps"] = [
        {
            "gap_id": "gap:model_unpinnable",
            "gap_type": "UNAVAILABLE_ARTIFACT",
            "severity": "BLOCKING",
            "description": "model held off-repo",
            "remediation": "copy it in",
            "status": "OPEN",
            "affected_entities": ["ent:model"],
            "acknowledges": ["UNFROZEN_BOUNDARY_OUTPUT"],
        }
    ]
    acknowledged = [i for i in check_manifest_integrity(m) if i.code == "UNFROZEN_BOUNDARY_OUTPUT"]
    assert acknowledged and acknowledged[0].acknowledged
    assert not unacknowledged_errors(m), "a declared break must pass the gate"


def test_blocking_gaps_are_actionable(manifest):
    """A BLOCKING gap is allowed — it must name what it blocks and how to unblock it.

    Deliberately not an assertion that zero blocking gaps exist: a real campaign
    acquires them (round 2's 48-well validation has no raw data), and a test that
    forbade them would pressure the record toward hiding rather than declaring.
    """
    for gap in manifest.get("gaps", []):
        if gap["severity"] != "BLOCKING":
            continue
        assert gap["status"] == "OPEN", "a BLOCKING gap that is CLOSED should be downgraded"
        assert gap.get("consequence"), f"{gap['gap_id']} must say what it blocks"
        assert gap.get("remediation"), f"{gap['gap_id']} must say how to unblock it"
        assert gap.get("affected_activities") or gap.get("affected_entities"), (
            f"{gap['gap_id']} must name what it affects, so the checker can acknowledge it"
        )


def test_every_round2_adapter_output_dir_is_generated_by_a_recorded_activity(round2):
    """#101: five round-2 adapter output directories exist; only three were modelled.

    The ``_redox_`` (590 nm channel) and ``_t369_`` (time-aligned 3/6/9 h) directories
    are real inputs to published analyses — ``three_way_pareto_round2.py`` reads the
    redox statistics as its Abs590 objective, and ``compare_round2_growth_axis.py``
    reads the t369 statistics as axis B of the growth-axis decision — yet until #101
    they were produced by commands existing only in shell history. Every adapter
    directory must be generated by a recorded activity carrying a runnable ReplaySpec,
    with at least one generated entity whose path lives inside that directory.
    """
    acts = {a["activity_id"]: a for a in round2["activities"]}
    ents = round2["entities"]
    # Deliberately enumerative: these five are the adapter directories that exist
    # today, so a missing entry names the exact regression. The sweep test below
    # catches adapter variants this list has never heard of.
    expected = {
        "act:r2_adapt_growth": "_round2_results_experimental_analysis_absolute/",
        "act:r2_adapt_nd": "_round2_results_asezuran_experimental_analysis_absolute/",
        "act:r2_adapt_growth_samewell": (
            "_asezuran_samewell_od600_experimental_analysis_absolute/"
        ),
        "act:r2_adapt_redox": "_round2_results_redox_experimental_analysis_absolute/",
        "act:r2_adapt_growth_t369": "_round2_results_t369_experimental_analysis_absolute/",
    }
    for act_id, dir_marker in expected.items():
        assert act_id in acts, f"{act_id} is not recorded in the round-2 manifest (#101)"
        act = acts[act_id]
        assert act.get("replay"), f"{act_id} carries no ReplaySpec — not replayable (#101)"
        generated = set(act.get("generated", []))
        paths = [e.get("path", "") for e in ents if e.get("entity_id") in generated]
        assert any(dir_marker in p for p in paths), (
            f"{act_id} generates no entity inside its output directory "
            f"(*{dir_marker}): {paths}"
        )


def test_round2_axis_and_pareto_consumers_declare_their_inputs(round2):
    """#101 follow-through: registering the entities is not enough — the recorded
    activities that READ them must declare that use, or the provenance graph still
    shows figure-supporting inputs arriving from nowhere."""
    acts = {a["activity_id"]: a for a in round2["activities"]}
    for act_id, ent_id, why in (
        ("act:r2_growth_axis_comparison", "ent:r2_t369_growth_stats",
         "axis B reads the t369 statistics "
         "(compare_round2_growth_axis.py GROWTH_AXES['B_timealigned_biolog740_6h'])"),
        ("act:r2_growth_axis_comparison", "ent:r2_mc_membership_t369",
         "the axis comparison reads the t369 MC membership "
         "(compare_round2_growth_axis.py MC_RUNS['B_timealigned_biolog740_6h'])"),
        ("act:r2_pareto", "ent:r2_redox_growth_stats",
         "the three-way Pareto reads the redox (Abs590) statistics as its third "
         "objective (three_way_pareto_round2.py)"),
    ):
        assert act_id in acts, f"{act_id} is not recorded in the round-2 manifest"
        assert ent_id in acts[act_id].get("used", []), (
            f"{act_id} does not declare {ent_id} as an input, but {why}"
        )


@_NEEDS_LOCAL_ARTIFACTS
def test_no_round2_adapter_output_dir_on_disk_lacks_a_generating_activity(round2):
    """The sweep the enumerative test above cannot do: any adapter output directory
    actually present under outputs/ must be generated by some recorded activity.

    A sixth adapter variant (a new ``--output-suffix``) would recreate #101 without
    failing the five-entry test; this catches it on any machine that built the
    variant. Clustering directories are analysis outputs of act:r2_clustering-class
    activities, not adapter outputs, and the PRE_NESTED_RENAME directory is a
    datestamped backup copy, not a generated output — both excluded by name.
    """
    ents = round2["entities"]
    entity_dirs = {str(Path(e["path"]).parent) for e in ents if e.get("path")}
    base = Path("outputs")
    adapter_dirs = sorted(
        d for d in base.glob(
            "plate_designs_v10_maxprooptblock_long__round2_results*"
            "_experimental_analysis_absolute"
        )
        if "_clustering_" not in d.name and "PRE_NESTED_RENAME" not in d.name
    )
    assert adapter_dirs, "no round-2 adapter output directories found locally"
    unmodelled = [str(d) for d in adapter_dirs if str(d) not in entity_dirs]
    assert not unmodelled, (
        f"round-2 adapter output directories with no entity (and so no generating "
        f"activity) in the manifest: {unmodelled} (#101)"
    )


def test_no_round2_clustering_dir_on_disk_lacks_a_generating_activity(round2):
    """#396 (the residual scoped out of #101): clustering directories present on
    disk must also map to a recorded activity — 'no round-2 output directory of
    any kind by an unrecorded command' is the full-strength DONE-WHEN."""
    ents = round2["entities"]
    activities = {a["activity_id"]: a for a in round2["activities"]}
    entity_dirs = {
        str(Path(e["path"]).parent)
        for e in ents
        if e.get("path")
        and e["entity_id"] in activities.get(e.get("generated_by"), {}).get("generated", [])
    }
    clustering_dirs = sorted(
        d.relative_to(REPO_ROOT) for d in (REPO_ROOT / "outputs").glob(
            "plate_designs_v10_maxprooptblock_long__round2_results*"
            "_experimental_analysis_clustering_absolute"
        )
        if d.is_dir()
    )
    if not clustering_dirs:
        pytest.skip("no round-2 clustering directories found locally; local lineage sweep unavailable")
    unmodelled = [str(d) for d in clustering_dirs if str(d) not in entity_dirs]
    assert not unmodelled, (
        f"round-2 clustering directories with no entity linked to a generating activity: "
        f"{unmodelled} (#396)"
    )


def test_closed_gaps_record_how_they_were_resolved(manifest):
    for gap in manifest.get("gaps", []):
        if gap["status"] == "CLOSED":
            assert "RESOLVED" in gap["description"], (
                f"{gap['gap_id']} is CLOSED but does not say how it was resolved"
            )


def test_every_boundary_activity_freezes_its_outputs(manifest):
    """The core guarantee: nondeterminism is fenced by checksummed artifacts.

    Declared open gaps are covered by :func:`test_round2_art_break_is_declared_not_hidden`.
    A partial installation may lack local-only or withheld originals. Check all
    inspectable records before reporting that limitation, so a missing original
    cannot hide a malformed present output. Distribution policy does not excuse
    missing checksums for an original that is present.
    """
    entities = {e["entity_id"]: e for e in manifest["entities"]}
    excused = {
        eid
        for gap in manifest.get("gaps", [])
        if gap.get("status") != "CLOSED"
        for eid in gap.get("affected_entities", [])
    }
    absent = []
    for activity in boundary_activities(manifest):
        for entity_id in activity.get("generated", []):
            if entity_id in excused:
                continue
            entity = entities[entity_id]
            assert entity.get("frozen") is True, (
                f"{activity['activity_id']} is {activity['determinism']} but output "
                f"{entity_id} is not frozen — downstream replay is not guaranteed"
            )
            path = entity.get("path")
            if (entity.get("availability") == "NOT_RETAINED" and path
                    and not entity.get("sha256")
                    and not (REPO_ROOT / path).exists()
                    and not (REPO_ROOT / path).is_symlink()):
                absent.append((entity_id, path))
                continue
            assert entity.get("sha256"), f"frozen entity {entity_id} lacks a sha256"
    if absent:
        availability = combined_frozen_availability(
            REPO_ROOT, REPO_ROOT / "provenance/input_availability.json",
        )
        reasons = [
            f"{entity_id} ({availability.get(path, {}).get('status', 'NOT_RETAINED')}): {path}"
            for entity_id, path in absent
        ]
        pytest.skip("boundary checksum verification incomplete; local originals absent: "
                    + "; ".join(reasons))


def test_every_boundary_activity_documents_its_nondeterminism(manifest):
    for activity in boundary_activities(manifest):
        record = activity.get("nondeterminism")
        assert record, f"{activity['activity_id']} lacks a NondeterminismRecord"
        assert record.get("kind")
        assert record.get("verification_strategy"), (
            f"{activity['activity_id']} must say how a third party checks this step "
            "without replaying it"
        )


def test_seeded_activities_record_their_seeds(manifest):
    for activity in manifest["activities"]:
        if activity["determinism"] == "SEEDED_STOCHASTIC":
            seeds = activity.get("replay", {}).get("random_seeds", [])
            assert seeds, f"{activity['activity_id']} is seeded but records no seed"
            assert all("value" in s for s in seeds)


def test_replayable_activities_carry_an_executable_command(manifest):
    for activity in manifest["activities"]:
        if activity["determinism"] in REPLAYABLE_DETERMINISM_CLASSES:
            replay = activity.get("replay") or {}
            assert replay.get("command"), f"{activity['activity_id']} has no replay command"
            assert replay.get("environment_ref"), f"{activity['activity_id']} has no environment"


def test_replay_commands_reference_real_scripts_and_recipes(manifest):
    """A replay command naming a script that doesn't exist is worthless."""
    justfile = (REPO_ROOT / "justfile").read_text()
    recipes = {
        line.split(":")[0].split()[0]
        for line in justfile.splitlines()
        if line and not line[0].isspace() and ":" in line and not line.startswith("#")
    }

    for activity in manifest["activities"]:
        command = (activity.get("replay") or {}).get("command")
        if not command:
            continue
        tokens = command.replace("&&", " ").split()
        for token in tokens:
            if token.startswith("scripts/") and token.endswith(".py"):
                assert (REPO_ROOT / token).exists(), (
                    f"{activity['activity_id']} replay references missing script {token}"
                )
        for index, token in enumerate(tokens):
            if token == "just" and index + 1 < len(tokens):
                recipe = tokens[index + 1]
                assert recipe in recipes, (
                    f"{activity['activity_id']} replay references unknown just recipe {recipe!r}"
                )


def test_plate_formats_are_recorded_for_every_physical_step(manifest):
    """Cultivation format is a real experimental variable, not incidental metadata."""
    formats = {
        a["wet_lab"]["plate_format"]
        for a in manifest["activities"]
        if a.get("wet_lab", {}).get("plate_format")
    }
    assert formats, "every round must record the plate format it was run in"
    assert any("96" in f for f in formats), "the main experiments were run in 96-well plates"
    if manifest["round_id"] == "DBTL2":
        assert any("48" in f for f in formats), (
            "round 2 also ran an orthogonal 48-well shaken-microplate validation"
        )


def test_wet_lab_execution_is_marked_physical(manifest):
    wet = [a for a in manifest["activities"] if a["activity_type"] == "WET_LAB_EXECUTION"]
    assert wet, "each round must record its wet-lab execution"
    for activity in wet:
        assert activity["determinism"] == "PHYSICAL_EXECUTION"


def test_interpretation_claims_are_evidence_backed(manifest):
    claims = manifest.get("claims", [])
    assert claims, "interpretation must produce claims"
    entity_ids = {e["entity_id"] for e in manifest["entities"]}
    for claim in claims:
        if claim["status"] in ("SUPPORTED", "REFUTED"):
            assert claim.get("evidence"), f"{claim['claim_id']} has status but no evidence"
        for ev in claim.get("evidence", []):
            if ev.get("entity_ref"):
                assert ev["entity_ref"] in entity_ids


def test_expert_priors_are_attributed_and_sourced(manifest):
    """A prior that motivated a claim must name who held it and cite its source."""
    entity_ids = {e["entity_id"] for e in manifest["entities"]}
    agent_ids = {a["agent_id"] for a in manifest["agents"]}
    found = 0
    for claim in manifest.get("claims", []):
        for prior in claim.get("expert_priors", []):
            found += 1
            assert prior.get("decision") and prior.get("rationale")
            assert prior.get("decided_by") in agent_ids, (
                f"{claim['claim_id']} prior has no resolvable author"
            )
            assert prior.get("evidence_refs"), "a prior must cite where it came from"
            for ref in prior["evidence_refs"]:
                assert ref in entity_ids
    if manifest["round_id"] == "DBTL2":
        assert found >= 2, "round 2's precipitation claim rests on two expert priors"


def test_refuted_claim_separates_model_from_prior(round2):
    """Refuting a model's ranking must not be recorded as refuting its premise."""
    claim = next(c for c in round2["claims"] if c["claim_id"] == "claim:r2_precipitation_risk")
    assert claim["status"] == "REFUTED"
    assert claim.get("expert_priors"), "the prior behind the hypothesis must be recorded"
    note = claim["refutation_note"]
    assert "PER-CONDITION RANKING" in note
    assert "before t1" in note, "the competing explanation must stay on the record"


def test_claims_declare_falsification_tests(manifest):
    """Falsifiable findings must say what would refute them."""
    for claim in manifest.get("claims", []):
        if claim.get("falsifiable"):
            assert claim.get("falsification_test")


def test_round1_records_the_reversed_plate_label_decision(round1):
    """Retain the historical decision without asserting the refuted label swap."""
    correction = next(c for c in round1["corrections"] if c["correction_id"] == "corr:r1_plate_label_swap")
    assert "REFUTED" in correction["description"]
    assert not correction.get("superseded_entities")
    assert not correction.get("corrected_entities")
    event = next(a for a in round1["activities"] if a["activity_id"] == correction["correction_activity"])
    assert event["status"] == "SUPERSEDED"
    assert set(event["used"]) == {
        "ent:r1_pipetting_protocol", *(f"ent:r1_plate{i}_incorrect" for i in (1, 2, 3))
    }
    assert {f"ent:r1_plate{i}" for i in (1, 2, 3)} <= set(event["generated"])
    assert event["nondeterminism"]["human_decision"]["review_status"] == "REVIEWED_REJECTED"


def test_round2_records_measurement_modality_drift(round2):
    """Round-2 changed wavelengths/assays; comparability must be explicit."""
    modalities = round2.get("measurement_modalities", [])
    assert modalities
    wavelengths = {m.get("wavelength_nm") for m in modalities}
    assert 740 in wavelengths, "round 2 growth was read at 740 nm"
    assert any(m.get("comparability_note") for m in modalities)


def test_round2_links_back_to_round1(round2):
    upstream = round2.get("derived_from_manifests", [])
    assert upstream, "round 2 must declare its upstream manifest"
    assert any(ref.get("round_id") == "DBTL1" for ref in upstream)
    assert all(ref.get("sha256") for ref in upstream), "upstream manifests must be pinned"


@_NEEDS_BUILD
def test_campaign_index_references_all_rounds():
    index = yaml.safe_load(CAMPAIGN_INDEX.read_text())
    rounds = {r["round_id"] for r in index["round_manifests"]}
    assert rounds == {"DBTL0", "DBTL1", "DBTL2"}
    assert all(r.get("sha256") for r in index["round_manifests"])


def test_gaps_are_declared_not_hidden(manifest):
    """Unknowns are recorded as gaps rather than invented."""
    for gap in manifest.get("gaps", []):
        assert gap.get("description")
        assert gap.get("severity") in ("BLOCKING", "MAJOR", "MINOR")
        assert gap.get("remediation")


def test_no_blocking_gaps_left_undocumented(manifest):
    blocking = [g for g in manifest.get("gaps", []) if g["severity"] == "BLOCKING"]
    for gap in blocking:
        assert gap.get("status") in ("OPEN", "CLOSED", "WONTFIX")


def test_in_repo_entity_checksums_match_disk(manifest):
    """Recorded SHA256s must still describe the files on disk."""
    report = verify_entity_checksums(manifest, REPO_ROOT)
    mismatches = [r for r in report if r.status == "MISMATCH"]
    assert mismatches == [], f"checksum drift: {[m.entity_id for m in mismatches]}"


def test_reproducibility_summary_is_consistent(manifest):
    """The stored summary must match what the model computes."""
    computed = summarize_reproducibility(manifest)
    stored = manifest["reproducibility"]
    assert set(stored["deterministic_closure"]) == set(computed["deterministic_closure"])
    assert set(stored["boundary_activities"]) == set(computed["boundary_activities"])
    assert stored["activity_counts_by_determinism"] == computed["activity_counts_by_determinism"]


# --------------------------------------------------------------------------
# 3. Semantics layer
# --------------------------------------------------------------------------


def test_closure_includes_deterministic_chain_from_pinned_input():
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:analyze",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:raw"],
                "generated": ["ent:stats"],
                "replay": {"command": "python analyze.py", "environment_ref": "env:x"},
            }
        ],
        entities=[
            {"entity_id": "ent:raw", "sha256": "a" * 64, "availability": "IN_REPO"},
            {"entity_id": "ent:stats", "generated_by": "act:analyze"},
        ],
    )
    assert deterministic_closure(m) == ["act:analyze"]


def test_closure_excludes_activity_whose_input_is_unpinned():
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:analyze",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:raw"],
                "generated": ["ent:stats"],
                "replay": {"command": "python analyze.py", "environment_ref": "env:x"},
            }
        ],
        entities=[
            {"entity_id": "ent:raw", "availability": "IN_REPO"},  # no sha256
            {"entity_id": "ent:stats", "generated_by": "act:analyze"},
        ],
    )
    assert deterministic_closure(m) == []


def test_frozen_boundary_output_restores_downstream_determinism():
    """An LLM step's frozen output makes the downstream step replayable."""
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:interpret",
                "activity_type": "INTERPRETATION",
                "determinism": "NONDETERMINISTIC_GENERATIVE",
                "used": [],
                "generated": ["ent:report"],
            },
            {
                "activity_id": "act:tabulate",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:report"],
                "generated": ["ent:table"],
                "replay": {"command": "python tabulate.py", "environment_ref": "env:x"},
            },
        ],
        entities=[
            {
                "entity_id": "ent:report",
                "generated_by": "act:interpret",
                "frozen": True,
                "sha256": "b" * 64,
            },
            {"entity_id": "ent:table", "generated_by": "act:tabulate"},
        ],
    )
    assert deterministic_closure(m) == ["act:tabulate"]
    assert [a["activity_id"] for a in boundary_activities(m)] == ["act:interpret"]


def test_unfrozen_boundary_output_breaks_downstream_replay():
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:interpret",
                "activity_type": "INTERPRETATION",
                "determinism": "NONDETERMINISTIC_GENERATIVE",
                "used": [],
                "generated": ["ent:report"],
            },
            {
                "activity_id": "act:tabulate",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:report"],
                "generated": ["ent:table"],
                "replay": {"command": "python tabulate.py", "environment_ref": "env:x"},
            },
        ],
        entities=[
            {"entity_id": "ent:report", "generated_by": "act:interpret"},
            {"entity_id": "ent:table", "generated_by": "act:tabulate"},
        ],
    )
    assert deterministic_closure(m) == []
    issues = check_manifest_integrity(m)
    assert any(i.code == "UNFROZEN_BOUNDARY_OUTPUT" for i in issues)


def test_integrity_flags_dangling_entity_reference():
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:a",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:missing"],
                "generated": [],
                "replay": {"command": "x", "environment_ref": "env:x"},
            }
        ],
        entities=[],
    )
    issues = check_manifest_integrity(m)
    assert any(i.code == "DANGLING_REFERENCE" for i in issues)


def test_integrity_flags_seeded_activity_without_seed():
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:design",
                "activity_type": "DESIGN_GENERATION",
                "determinism": "SEEDED_STOCHASTIC",
                "used": [],
                "generated": [],
                "replay": {"command": "x", "environment_ref": "env:x"},
            }
        ],
        entities=[],
    )
    issues = check_manifest_integrity(m)
    assert any(i.code == "MISSING_SEED" for i in issues)


def test_integrity_flags_cycle():
    m = _minimal_manifest(
        activities=[
            {
                "activity_id": "act:a",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:b"],
                "generated": ["ent:a"],
                "replay": {"command": "x", "environment_ref": "env:x"},
            },
            {
                "activity_id": "act:b",
                "activity_type": "STATISTICAL_ANALYSIS",
                "determinism": "DETERMINISTIC",
                "used": ["ent:a"],
                "generated": ["ent:b"],
                "replay": {"command": "x", "environment_ref": "env:x"},
            },
        ],
        entities=[
            {"entity_id": "ent:a", "generated_by": "act:a"},
            {"entity_id": "ent:b", "generated_by": "act:b"},
        ],
    )
    issues = check_manifest_integrity(m)
    assert any(i.code == "CYCLE" for i in issues)


@_NEEDS_LOCAL_ARTIFACTS
def test_replay_plan_is_topologically_ordered(round2):
    plan = build_replay_plan(round2)
    produced: set[str] = set()
    pinned = {e["entity_id"] for e in round2["entities"] if e.get("sha256")}
    for step in plan:
        for entity_id in step.uses:
            assert entity_id in produced or entity_id in pinned, (
                f"{step.activity_id} consumes {entity_id} before it is available"
            )
        produced.update(step.generates)
    assert plan, "round 2 must have a non-empty replay plan"


def test_replay_plan_contains_only_closure_activities(round2):
    closure = set(deterministic_closure(round2))
    assert {s.activity_id for s in build_replay_plan(round2)} == closure


def test_integrity_issue_is_readable():
    issue = IntegrityIssue(code="MISSING_SEED", severity="ERROR", subject="act:x", message="no seed")
    assert "MISSING_SEED" in str(issue)
    assert "act:x" in str(issue)


# --------------------------------------------------------------------------
# Doctests
# --------------------------------------------------------------------------


def test_module_doctests():
    import doctest

    from microgrowagents.provenance import manifest as manifest_module

    results = doctest.testmod(manifest_module, verbose=False)
    assert results.failed == 0, f"{results.failed} doctest failures"


# --------------------------------------------------------------------------
# Builder round-trip
# --------------------------------------------------------------------------


MANIFEST_FILENAMES = ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml", "campaign_index.yaml")


def _build_into(directory: Path) -> None:
    """Run the builder, writing manifests into `directory`."""
    script = REPO_ROOT / "scripts" / "build_provenance_manifest.py"
    assert script.exists()
    result = subprocess.run(
        [sys.executable, str(script), "--output-dir", str(directory)],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stderr


def _content_of(path: Path) -> dict:
    """Manifest content with the per-run assembly stamp removed."""
    data = yaml.safe_load(path.read_text())
    data.pop("generated_at", None)
    return data


def test_builder_is_deterministic(tmp_path):
    """Same repository state must always yield the same manifest content.

    Runs without any prior build, so it holds on a fresh checkout too.
    """
    first, second = tmp_path / "a", tmp_path / "b"
    _build_into(first)
    _build_into(second)
    for name in MANIFEST_FILENAMES:
        assert _content_of(first / name) == _content_of(second / name), (
            f"{name} differs between two builds of identical state"
        )


@_NEEDS_BUILD
def test_local_manifests_are_not_stale(tmp_path):
    """`build_provenance_manifest.py` is the single source of truth.

    The manifests are local-only generated artifacts (``data/`` is untracked),
    so this checks the built copy still matches what the builder produces from
    current repository state.
    """
    _build_into(tmp_path)
    for name in MANIFEST_FILENAMES:
        assert _content_of(tmp_path / name) == _content_of(MANIFEST_DIR / name), (
            f"{name} is stale — re-run `just build-provenance-manifest`"
        )


# --------------------------------------------------------------------------
# Issue #94: the manifest expectation must not fire on unrelated CI jobs
# --------------------------------------------------------------------------


def test_generic_ci_no_longer_demands_manifests():
    """A job that merely sets CI=true is not making a promise about provenance.

    This is the regression itself. Gating on `CI` meant any job setting it — a docs build,
    a lint job, anything — failed at COLLECTION when data/provenance/ was absent, which is
    gitignored on every fresh checkout. The error was about provenance; the job need not
    have been.
    """
    check_manifest_expectation(False, {"CI": "true"})
    check_manifest_expectation(False, {"CI": "1", "GITHUB_ACTIONS": "true"})


def test_a_job_that_promised_manifests_fails_loudly_without_them():
    """The behaviour issue #87 added, preserved exactly — only its trigger narrowed."""
    with pytest.raises(RuntimeError, match="absent"):
        check_manifest_expectation(False, {REQUIRE_MANIFESTS_ENV: "1"})

    for truthy in ("1", "true", "TRUE", "yes", " true "):
        with pytest.raises(RuntimeError):
            check_manifest_expectation(False, {REQUIRE_MANIFESTS_ENV: truthy})


def test_the_promise_is_satisfied_when_the_manifests_are_there():
    check_manifest_expectation(True, {REQUIRE_MANIFESTS_ENV: "1"})


def test_falsey_and_absent_values_do_not_demand_manifests():
    for falsey in ("", "0", "false", "no"):
        check_manifest_expectation(False, {REQUIRE_MANIFESTS_ENV: falsey})
    check_manifest_expectation(False, {})


def test_the_error_names_the_variable_and_the_build_command():
    """A collection-time failure is only useful if it says what to do about it."""
    with pytest.raises(RuntimeError) as exc:
        check_manifest_expectation(False, {REQUIRE_MANIFESTS_ENV: "1"})
    message = str(exc.value)
    assert REQUIRE_MANIFESTS_ENV in message
    assert "just build-provenance-manifest" in message


@unless_shipped(".github/workflows/main.yaml")
def test_the_workflow_that_builds_manifests_sets_the_variable():
    """Binds the test file to the workflow. Without this the gate is dead code in CI.

    Either half alone is silently useless: the variable set by nothing means the provenance
    layer can go unexercised again (issue #87), and the gate removed from the workflow that
    does build them means the same. So assert the workflow actually carries it.
    """
    workflow = (REPO_ROOT / ".github" / "workflows" / "main.yaml").read_text()
    assert REQUIRE_MANIFESTS_ENV in workflow, (
        f"{REQUIRE_MANIFESTS_ENV} must be set on the pytest step that follows "
        "`just build-provenance-manifest`, or the provenance suite can silently shrink"
    )
    assert "just build-provenance-manifest" in workflow


# --------------------------------------------------------------------------
# Predecessor pins must RESOLVE, not merely exist
# --------------------------------------------------------------------------


@_NEEDS_BUILD
def test_predecessor_pin_recomputes_to_the_manifest_it_names():
    """The pin is a claim about identity; an unrecomputed hash is decoration.

    The builder recorded this while assembling round 2 and then mutated round 1 in a
    later assembly step (the since-retired shared-gap reconciliation, removed by #219),
    so the pin described a manifest state that was never written to disk. Every existing
    check confirmed the FIELD was present and well-formed, which is why it survived —
    the one thing nobody did was recompute it.
    """
    from microgrowagents.provenance.manifest import canonical_manifest_sha256

    round1 = load_manifest(ROUND1_MANIFEST)
    round2 = load_manifest(ROUND2_MANIFEST)
    pins = [e for e in (round2.get("derived_from_manifests") or [])
            if e.get("relationship") == "PRECEDING_ROUND"]
    assert pins, "round 2 records no preceding-round pin at all"
    expected = canonical_manifest_sha256(round1)
    for pin in pins:
        assert pin["sha256"] == expected, (
            f"pin {pin['sha256'][:16]}… does not match round 1's actual "
            f"{expected[:16]}… — was it taken before a later mutation?"
        )


@_NEEDS_BUILD
def test_the_pin_is_taken_last_in_the_assembly_sequence():
    """Binds the fix to the build order, since that is what made the pin wrong.

    Asserting only that the hashes match would pass again the moment someone reorders
    the assembly, because a fresh build would simply re-pin the wrong value
    consistently. The original mutator (reconcile_shared_gaps) is retired — #219 made
    shared gaps single-source, so there is nothing to reconcile — but the invariant it
    violated outlives it: no statement in build_all() may mutate round 1 after
    _repin_predecessor has recorded its hash.
    """
    src = (
        REPO_ROOT
        / "src/microgrowagents/provenance/builder/orchestrator.py"
    ).read_text()

    # Looks inside build_all(), not main(), in the orchestration owner (#608).
    assert "def build_all()" in src, (
        "build_all() has been renamed — this test must follow the assembly sequence, "
        "not assert against whichever function happens to be searched"
    )
    body = src[src.index("def build_all()"):]
    body = body[: body.index("def main() -> int:")]

    repin = body.index("_repin_predecessor(round2, round1)")
    after = body[repin + len("_repin_predecessor(round2, round1)"):]
    # Everything after the re-pin must be pure assembly of the index and the return.
    # A ban on assignment patterns alone would miss the historical mutator, which was a
    # function CALL (`reconcile_shared_gaps(round1, round2)`) mutating round 1 in place
    # — so instead every remaining mention of round1 must be one of the known reads.
    # A new line touching round1 after the pin fails here and must either move above
    # `_repin_predecessor` or be whitelisted as a proven non-mutating read.
    allowed = {
        "index = build_campaign_index(round0, round1, round2)",
        '("round1_manifest.yaml", round1),',
    }
    mentions = {line.strip() for line in after.splitlines() if "round1" in line}
    unexpected = sorted(mentions - allowed)
    assert not unexpected, (
        "statements touch round 1 after _repin_predecessor has recorded its hash — "
        "an in-place mutation there makes the pin describe a manifest state never "
        f"written to disk: {unexpected}"
    )


# --------------------------------------------------------------------------
# #111 — a vanished checksummed artifact must FAIL, an unbuilt tree must not
# --------------------------------------------------------------------------


def _c(entity_id, path, status):
    from collections import namedtuple

    return namedtuple("C", "entity_id path status")(entity_id, path, status)


def test_lost_artifact_is_distinguished_from_an_unbuilt_workspace():
    """The whole point of #111's fix, in one assertion pair.

    Both surface as MISSING. Only one is a defect. `outputs/` is gitignored, so every CI
    checkout is missing all 67 entities under it — failing there would make the check
    decorative in the one place it runs unattended.
    """
    from microgrowagents.provenance.manifest import classify_missing

    lost = classify_missing([_c("a", "outputs/x/1.tsv", "MISSING"),
                             _c("b", "outputs/x/2.tsv", "MATCH")])
    assert lost.failed and lost.lost == ("a",) and lost.unbuilt_roots == ()

    unbuilt = classify_missing([_c("a", "outputs/x/1.tsv", "MISSING"),
                                _c("b", "outputs/x/2.tsv", "MISSING")])
    assert not unbuilt.failed and unbuilt.unbuilt_roots == ("outputs",)


def test_roots_are_judged_independently():
    """A built data/ must not excuse a hole in outputs/, or vice versa."""
    from microgrowagents.provenance.manifest import classify_missing

    v = classify_missing([
        _c("d1", "data/a.csv", "MATCH"), _c("d2", "data/b.csv", "MISSING"),
        _c("o1", "outputs/a.tsv", "MISSING"), _c("o2", "outputs/b.tsv", "MISSING"),
    ])
    assert v.lost == ("d2",)              # data/ is populated, so d2 was lost
    assert v.unbuilt_roots == ("outputs",)  # outputs/ absent wholesale
    assert v.failed


def test_nothing_missing_is_not_a_failure():
    """Mirror — otherwise `failed` could be hardcoded True and pass the tests above."""
    from microgrowagents.provenance.manifest import classify_missing

    v = classify_missing([_c("a", "data/x.csv", "MATCH"), _c("b", "data/y.csv", "MATCH")])
    assert not v.failed and v.lost == () and v.unbuilt_roots == ()


@_NEEDS_BUILD
def test_hiding_a_real_checksummed_artifact_makes_the_verifier_exit_nonzero():
    """End-to-end, against the real command — the regression #111 asks for.

    A unit test on `classify_missing` would pass even if the verifier still ignored its
    verdict, which is precisely the bug: detection worked all along and the pass/fail
    decision dropped it.
    """
    import subprocess

    art = MANIFEST_DIR.parent.parent / "outputs/round2_precipitation_risk/per_condition_risk.tsv"
    if not art.exists():
        pytest.skip("local-only artifact absent")

    hidden = art.with_suffix(art.suffix + ".TESTHIDDEN")
    art.rename(hidden)
    try:
        proc = subprocess.run(
            ["uv", "run", "python", "scripts/verify_provenance_manifest.py"],
            cwd=MANIFEST_DIR.parent.parent, capture_output=True, text=True,
        )
        assert proc.returncode != 0, (
            "verifier still passes with a checksummed artifact absent (#111)\n"
            + proc.stdout[-1500:]
        )
        assert "MISSING_FILE" in proc.stdout
    finally:
        hidden.rename(art)


def test_a_vanished_top_level_file_is_lost_not_unbuilt():
    """#185 — the #111 defect, reproduced inside the #111 fix and now closed.

    A file at the repository root is its own path root, so "every entity under this root is
    missing" is trivially true the moment it disappears. That classified a vanished
    `input_data_manifest.json` — the SHA256 baseline for every curated manuscript input — as
    an unbuilt workspace, and passed it.

    A root can only be "not yet built" if it is a DIRECTORY; the repository itself always
    exists.
    """
    from microgrowagents.provenance.manifest import classify_missing

    v = classify_missing([_c("a", "input_data_manifest.json", "MISSING"),
                          _c("b", "data/x.csv", "MATCH")])
    assert v.failed and v.lost == ("a",) and v.unbuilt_roots == ()

    # ...while a genuinely unbuilt DIRECTORY is still tolerated.
    v2 = classify_missing([_c("a", "outputs/x/1.tsv", "MISSING"),
                           _c("b", "outputs/x/2.tsv", "MISSING")])
    assert not v2.failed and v2.unbuilt_roots == ("outputs",)


def test_a_lone_top_level_file_missing_on_its_own_still_fails():
    """The degenerate shape: one entity, one root, no siblings to compare against."""
    from microgrowagents.provenance.manifest import classify_missing

    v = classify_missing([_c("only", "uv.lock", "MISSING")])
    assert v.failed and v.lost == ("only",)


@_NEEDS_BUILD
def test_every_ledger_gap_reference_resolves_to_a_real_gap(round1: dict, round2: dict) -> None:
    """The loss ledger's `gap` field must name a gap that exists.

    `build_current_gaps.py` renders this field as "**Tracked as:** `gap:...`" whenever it
    is truthy, and nothing checks that the id is real. A typo, or a gap id renamed in the
    manifests, would therefore publish a confident cross-reference to nothing — the
    reader is told the loss is tracked, follows the id, and finds no such record.

    Three of the eight entries set it, and the field had no test at all until 2026-08-04.
    That is the shape of defect this repo keeps finding: not a check that fails, but a
    check that was never there while the output looked authoritative.
    """
    from scripts.build_current_gaps import LOSSES  # noqa: PLC0415

    known = {g["gap_id"] for m in (round1, round2) for g in m.get("gaps", [])}
    assert known, "no gap ids loaded — the fixture would make this test vacuous"

    referenced = {e["gap"] for e in LOSSES if e.get("gap")}
    assert referenced, "no ledger entry references a gap — this test would prove nothing"

    dangling = sorted(referenced - known)
    assert not dangling, (
        f"loss-ledger entries reference gap ids that no manifest defines: {dangling}. "
        f"Either the gap was renamed and the ledger not updated, or the id is a typo. "
        f"{len(known)} gap ids are defined across both manifests."
    )


def test_summary_records_pin_coverage():
    """#467: 'N in deterministic closure (100% of replayable)' silently
    depended on which local artifacts existed — a worktree without outputs/
    computed 23/96% where main computed 24/100%, and neither figure said so.
    The summary now carries entities_pinned / entities_pinnable, so a number
    computed on an incomplete artifact set is self-evidently incomplete."""
    from microgrowagents.provenance.manifest import summarize_reproducibility

    m = _minimal_manifest(
        activities=[{"activity_id": "act:a", "determinism": "DETERMINISTIC",
                     "used_entities": ["ent:p"], "generated_entities": [],
                     "replay": {"command": "true"}}],
        entities=[
            {"entity_id": "ent:p", "path": "x.csv", "sha256": "ab" * 32},
            {"entity_id": "ent:absent", "path": "gone.csv"},          # pinnable, unpinned
            {"entity_id": "ent:external", "label": "no path at all"},  # not pinnable
        ],
    )
    s = summarize_reproducibility(m)
    assert s["entities_pinned"] == 1
    assert s["entities_pinnable"] == 2, "path-carrying entities are the pinnable set"


# ---------------------------------------------------------------------------
# #1794: a NOT_RELEASED file is hashed when the reader has it
# ---------------------------------------------------------------------------
#
# Owner decision of 2026-11-24. A deposit copy marks a file that is in neither the public
# tree nor the deposit NOT_RELEASED (#1776). A reader can regenerate some of those files.
# When one is present the verifier hashes it: a match counts as verified; a difference is
# a warning and never a failure, because many of these files come from steps that do not
# reproduce byte for byte. Absent, the file is skipped as before.


def _unreleased_manifest(sha: str) -> dict:
    return {
        "manifest_id": "m:test",
        "entities": [
            {"entity_id": "ent:kept", "path": "data/kept.csv", "availability": "IN_REPO",
             "sha256": sha, "generated_by": None},
            {"entity_id": "ent:regen", "path": "outputs/a/table.tsv",
             "availability": "NOT_RELEASED", "sha256": sha},
            {"entity_id": "ent:absent", "path": "outputs/a/other.tsv",
             "availability": "NOT_RELEASED", "sha256": sha},
        ],
        "activities": [
            {"activity_id": "act:make", "determinism": "TOLERANCE_REPRODUCIBLE",
             "generated": ["ent:regen", "ent:absent"]},
        ],
    }


def _write(root, relative: str, data: bytes) -> None:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def test_an_unreleased_file_is_hashed_when_present_and_skipped_when_absent(tmp_path):
    import hashlib

    data = b"regenerated\n"
    sha = hashlib.sha256(data).hexdigest()
    _write(tmp_path, "data/kept.csv", data)
    _write(tmp_path, "outputs/a/table.tsv", data)
    status = {r.entity_id: r.status
              for r in verify_entity_checksums(_unreleased_manifest(sha), tmp_path)}
    assert status == {"ent:kept": "MATCH", "ent:regen": "REGENERATED_MATCH",
                      "ent:absent": "SKIPPED"}


def test_an_unreleased_file_that_differs_is_reported_as_such_not_as_a_mismatch(tmp_path):
    import hashlib

    data = b"regenerated\n"
    sha = hashlib.sha256(data).hexdigest()
    _write(tmp_path, "data/kept.csv", data)
    _write(tmp_path, "outputs/a/table.tsv", b"slightly different\n")
    results = {r.entity_id: r for r in verify_entity_checksums(_unreleased_manifest(sha), tmp_path)}
    assert results["ent:regen"].status == "REGENERATED_DIFFERS"
    assert results["ent:regen"].recorded_sha256 == sha
    assert results["ent:regen"].actual_sha256 != sha
    assert results["ent:kept"].status == "MATCH"


def test_a_released_file_that_differs_is_still_a_mismatch(tmp_path):
    import hashlib

    sha = hashlib.sha256(b"recorded\n").hexdigest()
    _write(tmp_path, "data/kept.csv", b"changed\n")
    status = {r.entity_id: r.status
              for r in verify_entity_checksums(_unreleased_manifest(sha), tmp_path)}
    assert status["ent:kept"] == "MISMATCH"


def test_a_regenerated_file_does_not_make_an_absent_sibling_count_as_lost():
    """Without this, regenerating one output would turn every absent deposit member under
    the same folder into a failure."""
    from microgrowagents.provenance.manifest import classify_missing

    verdict = classify_missing([
        _c("ent:regen", "outputs/a/table.tsv", "REGENERATED_MATCH"),
        _c("ent:differs", "outputs/a/other.tsv", "REGENERATED_DIFFERS"),
        _c("ent:member", "outputs/art/metrics.csv", "MISSING"),
    ])
    assert verdict.lost == () and verdict.unbuilt_roots == ("outputs",)
    assert not verdict.failed


def _differing(tmp_path, manifest: dict) -> list[str]:
    """The notes for a manifest whose one regenerated file differs."""
    from microgrowagents.provenance.manifest import regenerated_notes

    _write(tmp_path, "outputs/a/table.tsv", b"other\n")
    return regenerated_notes(manifest, verify_entity_checksums(manifest, tmp_path))


_NEVER = "A NOT_RELEASED file never fails this check"
_BYTES = "; its step is expected to give the same bytes, so it is worth a look"
_FROZEN = "; it is frozen, so it cannot be regenerated and a different file here is worth a look"
_INPUT = "; it is an input, so a different file here is worth a look"


def _two_steps(m: dict) -> None:
    m["activities"].append({"activity_id": "act:second", "determinism": "DETERMINISTIC",
                            "generated": "ent:regen"})


def _other_step_by_reference(m: dict) -> None:
    m["activities"] = [{"activity_id": "act:other", "determinism": "NONDETERMINISTIC_COMPUTATIONAL"}]
    m["entities"][1]["generated_by"] = "act:other"


def _real_shape(m: dict) -> None:
    """Listed by one step and carrying an agreeing generated_by: 133 of the 147 real records."""
    m["entities"][1]["generated_by"] = "act:make"
    m["activities"][0]["determinism"] = "DETERMINISTIC"


def _tolerance_replay(m: dict) -> None:
    m["activities"][0].update(determinism="SEEDED_STOCHASTIC",
                              replay={"comparison_method": "NUMERIC_TOLERANCE"})


def _bytewise_replay(m: dict) -> None:
    m["activities"][0].update(determinism="SEEDED_STOCHASTIC",
                              replay={"comparison_method": "BYTEWISE"})


def _dangling(m: dict) -> None:
    m["activities"] = []
    m["entities"][1]["generated_by"] = "act:gone"


def _unnamed(m: dict) -> None:
    del m["activities"][0]["activity_id"]


def _step_listed_twice(m: dict) -> None:
    m["activities"][0]["generated"] = ["ent:regen", "ent:regen"]
    m["activities"].append(dict(m["activities"][0]))


def _number_reference(m: dict) -> None:
    m["entities"][1]["generated_by"] = 7


@pytest.mark.parametrize(
    ("change", "expected_tail"),
    [
        pytest.param(lambda m: m["activities"][0].update(determinism="DETERMINISTIC"),
                     f"it was generated by act:make (DETERMINISTIC). {_NEVER}{_BYTES}",
                     id="deterministic"),
        pytest.param(lambda m: m["activities"][0].update(determinism="SEEDED_STOCHASTIC"),
                     f"it was generated by act:make (SEEDED_STOCHASTIC). {_NEVER}{_BYTES}",
                     id="seeded"),
        pytest.param(_bytewise_replay,
                     f"it was generated by act:make (SEEDED_STOCHASTIC). {_NEVER}{_BYTES}",
                     id="seeded-compared-bytewise"),
        # the manifest itself accepts a difference within tolerance for this step (#1808)
        pytest.param(_tolerance_replay,
                     f"it was generated by act:make (SEEDED_STOCHASTIC). {_NEVER}; its replay "
                     "is compared by NUMERIC_TOLERANCE, so it need not be the same bytes",
                     id="seeded-compared-by-tolerance"),
        # a frozen file is a boundary output: the reason is said, whatever the class (#1808)
        pytest.param(lambda m: m["entities"][1].update(frozen=True),
                     f"it was generated by act:make (TOLERANCE_REPRODUCIBLE). {_NEVER}{_FROZEN}",
                     id="frozen"),
        pytest.param(lambda m: m.update(activities=[]),
                     f"the manifest names no step that generated it. {_NEVER}{_INPUT}",
                     id="no-step"),
        pytest.param(_other_step_by_reference,
                     f"it was generated by act:other (NONDETERMINISTIC_COMPUTATIONAL). {_NEVER}",
                     id="generated_by-only"),
        pytest.param(_real_shape,
                     f"it was generated by act:make (DETERMINISTIC). {_NEVER}{_BYTES}",
                     id="listed-and-generated_by-agree"),
        pytest.param(_two_steps,
                     "it was generated by act:make (TOLERANCE_REPRODUCIBLE) and act:second "
                     f"(DETERMINISTIC). {_NEVER}{_BYTES}",
                     id="two-steps"),
        pytest.param(_step_listed_twice,
                     f"it was generated by act:make (TOLERANCE_REPRODUCIBLE). {_NEVER}",
                     id="a-step-named-once"),
        pytest.param(lambda m: m["activities"][0].pop("determinism"),
                     f"it was generated by act:make (class not recorded). {_NEVER}",
                     id="no-class"),
        pytest.param(_dangling,
                     f"it was generated by act:gone (not a step of this manifest). {_NEVER}",
                     id="dangling-generated_by"),
        pytest.param(_unnamed,
                     f"it was generated by an unnamed step (TOLERANCE_REPRODUCIBLE). {_NEVER}",
                     id="unnamed-step"),
        # not a valid manifest, but the notes must not raise where the verifier does not (#1808)
        pytest.param(_number_reference,
                     "it was generated by act:make (TOLERANCE_REPRODUCIBLE) and 7 (not a step "
                     f"of this manifest). {_NEVER}",
                     id="a-reference-that-is-not-a-string"),
    ],
)
def test_the_warning_says_how_the_file_was_made_and_when_to_look(tmp_path, change, expected_tail):
    import hashlib

    manifest = _unreleased_manifest(hashlib.sha256(b"regenerated\n").hexdigest())
    change(manifest)
    notes = _differing(tmp_path, manifest)
    assert notes == [
        "[WARNING] REGENERATED_DIFFERS ent:regen: outputs/a/table.tsv differs from the "
        "recorded file; " + expected_tail
    ]


def test_a_directory_at_an_unreleased_path_is_not_a_regenerated_file(tmp_path):
    import hashlib

    sha = hashlib.sha256(b"x").hexdigest()
    (tmp_path / "outputs/a/table.tsv").mkdir(parents=True)
    status = {r.entity_id: r.status
              for r in verify_entity_checksums(_unreleased_manifest(sha), tmp_path)}
    assert status["ent:regen"] == "SKIPPED"


def test_an_unreleased_record_without_a_hash_is_skipped_even_if_present(tmp_path):
    manifest = _unreleased_manifest("0" * 64)
    del manifest["entities"][1]["sha256"]
    _write(tmp_path, "outputs/a/table.tsv", b"x")
    status = {r.entity_id: r.status for r in verify_entity_checksums(manifest, tmp_path)}
    assert status["ent:regen"] == "SKIPPED"


def test_the_entity_filter_applies_to_unreleased_files_too(tmp_path):
    import hashlib

    data = b"regenerated\n"
    manifest = _unreleased_manifest(hashlib.sha256(data).hexdigest())
    _write(tmp_path, "outputs/a/table.tsv", data)
    results = verify_entity_checksums(manifest, tmp_path, entity_ids=["ent:regen"])
    assert [(r.entity_id, r.status) for r in results] == [("ent:regen", "REGENERATED_MATCH")]


def test_the_report_counts_regenerated_files_apart():
    import hashlib

    from microgrowagents.provenance.manifest import ChecksumResult, ManifestReport

    summary = {"total_activities": 1, "deterministic_closure": [], "closure_coverage_fraction": 0.0,
               "boundary_activities": [], "frozen_entities": [],
               "activity_counts_by_determinism": []}
    sha = hashlib.sha256(b"x").hexdigest()
    rendered = ManifestReport("m:test", summary, [], [
        ChecksumResult("ent:kept", "data/kept.csv", "MATCH", sha, sha),
        ChecksumResult("ent:regen", "outputs/a/t.tsv", "REGENERATED_MATCH", sha, sha),
        ChecksumResult("ent:differs", "outputs/a/o.tsv", "REGENERATED_DIFFERS", sha, "0" * 64),
    ]).render()
    assert "checksums: 1 match, 0 mismatch, 0 missing" in rendered
    assert "unreleased files found here: 1 match, 1 differ" in rendered
    plain = ManifestReport("m:test", summary, [], [
        ChecksumResult("ent:kept", "data/kept.csv", "MATCH", sha, sha)]).render()
    assert "unreleased files" not in plain, "nothing is said when none was found"


def test_the_verifier_names_how_a_differing_regenerated_file_was_made(tmp_path):
    import hashlib

    from microgrowagents.provenance.manifest import regenerated_notes

    data = b"regenerated\n"
    sha = hashlib.sha256(data).hexdigest()
    manifest = _unreleased_manifest(sha)
    _write(tmp_path, "data/kept.csv", data)
    _write(tmp_path, "outputs/a/table.tsv", b"other\n")
    notes = regenerated_notes(manifest, verify_entity_checksums(manifest, tmp_path))
    assert notes == [
        "[WARNING] REGENERATED_DIFFERS ent:regen: outputs/a/table.tsv differs from the "
        "recorded file; it was generated by act:make (TOLERANCE_REPRODUCIBLE). A "
        "NOT_RELEASED file never fails this check"
    ]
    _write(tmp_path, "outputs/a/table.tsv", data)
    notes = regenerated_notes(manifest, verify_entity_checksums(manifest, tmp_path))
    assert notes == ["[INFO] REGENERATED_MATCH ent:regen: outputs/a/table.tsv equals the "
                     "recorded file"]
