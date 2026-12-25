"""A gap states its wavelength claims as fields, and the gate checks the fields (#2242).

Reading from free text which measurement a wavelength is asserted for was tried and
withdrawn (#2247): it failed true statements. A gap record can now carry
``wavelength_claims``: each names a modality, the wavelength and the evidence class the
record says it has. The verifier compares each claim with the modality's record, whatever
the record's prose says and whether or not the prose is exempt as history.

The sentences below are the acceptance corpus recorded on #2242.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify_provenance_manifest as v  # noqa: E402

SCHEMA_PATH = REPO_ROOT / "src" / "microgrowagents" / "schema" / "provenance_manifest.yaml"
ATTESTED, RECORDED, INFERRED = "ATTESTED_BY_PARTICIPANT", "RECORDED_BY_INSTRUMENT", "INFERRED_NOT_OBSERVED"

GROWTH_600 = {"modality": "mod:r1_od600", "wavelength_nm": 600.0, "evidence_class": ATTESTED}
ND_660 = {"modality": "mod:r1_nd", "wavelength_nm": 660.0, "evidence_class": ATTESTED}
ND_AT_600 = {"modality": "mod:r1_nd", "wavelength_nm": 600.0, "evidence_class": ATTESTED}

TRUE_SENTENCES = [
    "Round 1 has no export header. Round 2's arsenazo plate was read at a confirmed 600 nm.",
    "Unlike round 1, round-2a's arsenazo plate was read at a confirmed 600 nm.",
    "For round-1 growth and for the arsenazo read the operator confirmed 600 nm and 660 nm respectively.",
    "Round 1's post-growth supernatant was read at a confirmed 660 nm.",
    "Nobody has confirmed 600 nm for the round-1 arsenazo read.",
    "The operator confirmed 600 nm for the round-1 growth reads. The confirmed 660 nm stands",
]
WRONG_MEASUREMENT_SENTENCES = [
    "The operator confirmed 600 nm for the round-1 arsenazo reads.",
    "Round-1 arsenazo: the operator confirmed 600 nm.",
    "The round-1 arsenazo plates were read and the operator confirmed 600 nm.",
    "The round-1 arsenazo plates, cf. the layout sheet, were read at a confirmed 600 nm.",
    "Round-1 arsenazo was read at a confirmed 600 nm and growth at a confirmed 660 nm.",
]


def _modality(modality_id: str, context: str, wavelength: float, evidence_class: str) -> dict:
    return {
        "modality_id": modality_id, "measurement_type": "x", "contexts": [context],
        "wavelength_nm": wavelength,
        "wavelength_evidence": {"evidence_class": evidence_class, "basis": "fixture"},
    }


def _round1_records() -> list[dict]:
    """Round 1's two modalities as the registry declares them today."""
    return [
        _modality("mod:r1_od600", "round1_growth", 600.0, ATTESTED),
        _modality("mod:r1_nd", "round1_nd", 660.0, ATTESTED),
    ]


def _manifest(description: str, claims: list[dict] | None = None, modalities: list[dict] | None = None) -> dict:
    """A manifest with one gap. It declares round 1's two modalities unless told otherwise."""
    if modalities is None:
        modalities = _round1_records()
    gap: dict[str, Any] = {
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN", "description": description,
    }
    if claims is not None:
        gap["wavelength_claims"] = claims
    manifest: dict[str, Any] = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [gap]}
    if modalities:
        manifest["measurement_modalities"] = modalities
    return manifest


def _paths(manifests: list[dict], tmp_path: Path) -> list[Path]:
    paths = []
    for index, manifest in enumerate(manifests):
        path = tmp_path / f"m{index}.yaml"
        path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
        paths.append(path)
    return paths


def _claims_ok(manifests: list[dict], tmp_path: Path) -> bool:
    return v.check_wavelength_claims_across(_paths(manifests, tmp_path))


def _prose_ok(manifests: list[dict], tmp_path: Path) -> bool:
    return v.check_record_self_consistency(_paths(manifests, tmp_path))


# --- the #2242 corpus -------------------------------------------------------------


@pytest.mark.parametrize("sentence", TRUE_SENTENCES)
@pytest.mark.parametrize("claims", [None, [GROWTH_600], [GROWTH_600, ND_660]], ids=["no-field", "one-claim", "two-claims"])
def test_a_true_sentence_passes_with_no_field_and_with_a_correct_one(tmp_path, sentence, claims):
    manifest = _manifest(sentence, claims)
    assert _prose_ok([manifest], tmp_path) is True
    assert _claims_ok([manifest], tmp_path) is True


@pytest.mark.parametrize("sentence", TRUE_SENTENCES + WRONG_MEASUREMENT_SENTENCES)
def test_a_wrong_claim_fails_whatever_the_wording(tmp_path, sentence):
    """The record gives round 1's Nd read 660 nm; a claim of 600 nm for it is wrong."""
    assert _claims_ok([_manifest(sentence, [ND_AT_600])], tmp_path) is False


@pytest.mark.parametrize("sentence", WRONG_MEASUREMENT_SENTENCES)
def test_wrong_prose_beside_a_correct_field_is_a_stated_limit(tmp_path, sentence):
    """Not caught, and recorded here so the limit is not mistaken for coverage.

    The prose gives 600 nm to the arsenazo read. The fields are right, and the gate judges
    the fields; it does not read which measurement a sentence is about (#2247).
    """
    manifest = _manifest(sentence, [GROWTH_600, ND_660])
    assert _claims_ok([manifest], tmp_path) is True
    assert _prose_ok([manifest], tmp_path) is True


# --- what a claim is compared with ------------------------------------------------


def test_a_claim_is_compared_with_the_manifests_own_record(tmp_path):
    assert _claims_ok([_manifest("x", [GROWTH_600])], tmp_path) is True
    assert _claims_ok([_manifest("x", [{**GROWTH_600, "wavelength_nm": 590.0}])], tmp_path) is False
    assert _claims_ok([_manifest("x", [{**GROWTH_600, "evidence_class": RECORDED}])], tmp_path) is False
    assert _claims_ok([_manifest("x", [{**GROWTH_600, "evidence_class": INFERRED}])], tmp_path) is False


@pytest.mark.parametrize(
    "claim",
    [
        GROWTH_600,
        {**GROWTH_600, "evidence_class": RECORDED},
        {**GROWTH_600, "modality": "mod:no_such_modality"},
    ],
    ids=["agrees-with-the-registry", "differs-from-the-registry", "unknown-everywhere"],
)
def test_a_claim_no_supplied_manifest_declares_is_not_checked_and_says_so(tmp_path, capsys, claim):
    """A manifest is held to the records it is verified with, not to the checkout (#2258).

    A frozen manifest verified alone must not fail because the registry moved after it
    was made. The claim is reported as not checked, by modality, so a partial run does
    not read as a full one. `test_every_tracked_claim_agrees_with_the_registry` below is
    what compares the tracked records with the registry.
    """
    assert _claims_ok([_manifest("x", [claim], modalities=[])], tmp_path) is True
    printed = capsys.readouterr().out
    assert "1 claim(s) not checked" in printed and claim["modality"] in printed
    assert "agree" not in printed


def test_a_full_run_fails_on_a_claim_it_cannot_check(tmp_path, capsys):
    """Every round is supplied, so every claim must resolve; a misspelt id fails (#2259)."""
    misspelt = {**GROWTH_600, "modality": "mod:r1_od60O"}
    paths = _paths([_manifest("x", [GROWTH_600, misspelt])], tmp_path)
    assert v.check_wavelength_claims_across(paths) is True
    assert v.check_wavelength_claims_across(paths, every_round_supplied=True) is False
    assert "mod:r1_od60O" in capsys.readouterr().out
    assert v.check_wavelength_claims_across(
        _paths([_manifest("x", [GROWTH_600])], tmp_path), every_round_supplied=True
    ) is True


def test_only_the_default_manifest_list_counts_as_every_round(tmp_path):
    assert v._every_round_supplied(list(v.DEFAULT_MANIFESTS)) is True
    assert v._every_round_supplied(list(v.DEFAULT_MANIFESTS)[:-1]) is False
    assert v._every_round_supplied([tmp_path / "round2_manifest.yaml"]) is False


def test_checked_and_unchecked_claims_are_counted_apart(tmp_path, capsys):
    other_round = {"modality": "mod:r2_nd", "wavelength_nm": 660.0, "evidence_class": ATTESTED}
    assert _claims_ok([_manifest("x", [GROWTH_600, other_round])], tmp_path) is True
    printed = capsys.readouterr().out
    assert "1 claim(s) agree" in printed and "1 claim(s) not checked" in printed and "mod:r2_nd" in printed


@pytest.mark.parametrize("missing", ["modality", "wavelength_nm", "evidence_class"])
def test_an_incomplete_claim_fails(tmp_path, missing):
    claim = {key: value for key, value in GROWTH_600.items() if key != missing}
    assert _claims_ok([_manifest("x", [claim])], tmp_path) is False


def test_the_manifests_own_modality_record_outranks_the_registry(tmp_path):
    """An older manifest that declares the wavelength inferred is held to that (#2243)."""
    own_inferred = [_modality("mod:r1_od600", "round1_growth", 600.0, INFERRED)]
    assert _claims_ok([_manifest("x", [GROWTH_600], own_inferred)], tmp_path) is False
    assert _claims_ok([_manifest("x", [{**GROWTH_600, "evidence_class": INFERRED}], own_inferred)], tmp_path) is True


def test_a_claim_resolves_through_another_supplied_manifest(tmp_path):
    """Round 2's gaps speak of round 1's modalities, whose records sit in round 1's manifest."""
    other = {"manifest_id": "o", "round_id": "R1", "activities": [], "gaps": [],
             "measurement_modalities": [_modality("mod:only_in_the_other", "round1_x", 555.0, RECORDED)]}
    claim = {"modality": "mod:only_in_the_other", "wavelength_nm": 555.0, "evidence_class": RECORDED}
    assert _claims_ok([_manifest("x", [claim]), other], tmp_path) is True
    assert _claims_ok([other, _manifest("x", [{**claim, "evidence_class": ATTESTED}])], tmp_path) is False


def test_other_manifests_that_disagree_about_a_modality_support_no_claim(tmp_path):
    first = {"manifest_id": "a", "round_id": "R1", "activities": [], "gaps": [],
             "measurement_modalities": [_modality("mod:shared", "round1_x", 555.0, RECORDED)]}
    second = {"manifest_id": "b", "round_id": "R1", "activities": [], "gaps": [],
              "measurement_modalities": [_modality("mod:shared", "round1_x", 555.0, INFERRED)]}
    claim = {"modality": "mod:shared", "wavelength_nm": 555.0, "evidence_class": RECORDED}
    assert _claims_ok([_manifest("x", [claim]), first], tmp_path) is True
    assert _claims_ok([_manifest("x", [claim]), first, second], tmp_path) is False


def test_history_wording_does_not_exempt_a_field(tmp_path):
    """A history marker excuses a quotation in the prose, not a claim stated as a field."""
    prose = "CORRECTED 2026-12-15: this previously said the read was at 600 nm."
    assert _prose_ok([_manifest(prose, [ND_AT_600])], tmp_path) is True
    assert _claims_ok([_manifest(prose, [ND_AT_600])], tmp_path) is False


def test_a_closed_gaps_claims_are_checked_too(tmp_path):
    manifest = _manifest("x", [ND_AT_600])
    manifest["gaps"][0]["status"] = "CLOSED"
    assert _claims_ok([manifest], tmp_path) is False


def test_no_claims_anywhere_is_a_pass_that_says_so(tmp_path, capsys):
    assert _claims_ok([_manifest("x")], tmp_path) is True
    assert "no gap declares a wavelength claim" in capsys.readouterr().out


# --- malformed input is reported, not raised (#2257) --------------------------------


@pytest.mark.parametrize(
    "claims",
    [
        [{**GROWTH_600, "wavelength_nm": "600 nm"}],
        [{**GROWTH_600, "modality": {"modality_id": "mod:r1_od600"}}],
        [{**GROWTH_600, "evidence_class": ["ATTESTED_BY_PARTICIPANT"]}],
        GROWTH_600,
        ["mod:r1_od600"],
        "mod:r1_od600 at 600 nm",
    ],
    ids=["text-wavelength", "mapping-modality", "list-class", "one-mapping", "list-of-text", "text"],
)
def test_a_malformed_claim_is_a_reported_problem(tmp_path, capsys, claims):
    manifest = _manifest("x")
    manifest["gaps"][0]["wavelength_claims"] = claims
    assert _claims_ok([manifest], tmp_path) is False
    assert "gap:x" in capsys.readouterr().out


def test_a_modality_its_own_manifest_declares_two_ways_supports_no_claim(tmp_path):
    twice = [
        _modality("mod:r1_od600", "round1_growth", 600.0, INFERRED),
        _modality("mod:r1_od600", "round1_growth", 600.0, ATTESTED),
    ]
    assert _claims_ok([_manifest("x", [GROWTH_600], twice)], tmp_path) is False
    assert _claims_ok([_manifest("x", [{**GROWTH_600, "evidence_class": INFERRED}], twice)], tmp_path) is False
    same_twice = [_modality("mod:r1_od600", "round1_growth", 600.0, ATTESTED)] * 2
    assert _claims_ok([_manifest("x", [GROWTH_600], same_twice)], tmp_path) is True


# --- #2236 is not addressed here ----------------------------------------------------


@pytest.mark.parametrize(
    "sentence",
    [
        "Round 1 has no export header. The 48-well validation was read at a genuine 600 nm.",
        "Round 1's growth wavelength is the operator's statement, not a genuine 600 nm instrument record.",
        "Round-1 growth is a genuine 600 nm reading.",
    ],
    ids=["another-rounds-instrument-record", "negated", "overstated"],
)
def test_the_prose_check_does_not_tell_machine_record_words_apart(tmp_path, sentence):
    """Recorded so the gap is not mistaken for coverage: #2236 is open.

    Round 1's 600 nm is attested, so the third sentence overstates it and still passes.
    A rule that required an instrument record for "genuine", "true", "actual" and "real"
    was drafted and withdrawn (#2256): it failed the first two sentences, which are true.
    A gap states the evidence class as a field instead (#2242).
    """
    assert _prose_ok([_manifest(sentence)], tmp_path) is True


# --- the schema and the tracked records -------------------------------------------


def test_the_schema_declares_the_field():
    schema = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
    slot = schema["classes"]["ProvenanceGap"]["attributes"]["wavelength_claims"]
    assert slot["range"] == "WavelengthClaim" and slot["multivalued"] is True
    assert slot.get("inlined_as_list") is True and not slot.get("required")
    claim = schema["classes"]["WavelengthClaim"]["attributes"]
    assert set(claim) == {"modality", "wavelength_nm", "evidence_class"}
    assert all(attribute.get("required") for attribute in claim.values())
    assert claim["modality"]["range"] == "MeasurementModality"
    assert claim["evidence_class"]["range"] == "EvidenceClassEnum"


def _tracked_claims() -> dict[str, list[dict]]:
    found = {}
    for path in sorted((REPO_ROOT / "provenance" / "gaps").glob("*.yaml")):
        gap = yaml.safe_load(path.read_text(encoding="utf-8"))
        if gap.get("wavelength_claims"):
            found[gap["gap_id"]] = gap["wavelength_claims"]
    return found


def test_the_records_that_state_a_wavelengths_evidence_carry_these_claims():
    """Pinned, so adding or dropping a claim is a deliberate change (#2260).

    Each record claims the modalities whose wavelength evidence its prose states. Nothing
    checks that from the prose; this list is kept by hand.
    """
    claimed = {gap_id: [claim["modality"] for claim in declared] for gap_id, declared in _tracked_claims().items()}
    assert claimed == {
        "gap:missing_instrument_detail": ["mod:r1_od600", "mod:r1_nd", "mod:r2_nd"],
        "gap:od600_is_a_placeholder_name": ["mod:r1_od600", "mod:r1_nd", "mod:r2_growth_740"],
        "gap:r1_growth_nd_pairing_unknown": ["mod:r1_od600"],
    }


def test_every_tracked_claim_agrees_with_the_registry(tmp_path):
    from microgrowagents.provenance.modality import load_registry

    registry = {modality.modality_id: modality for modality in load_registry().modalities()}
    for gap_id, declared in _tracked_claims().items():
        for claim in declared:
            assert claim["modality"] in registry, (gap_id, claim)
            modality = registry[claim["modality"]]
            assert modality.wavelength_nm == claim["wavelength_nm"], (gap_id, claim)
            assert modality.wavelength_evidence.evidence_class == claim["evidence_class"], (gap_id, claim)
