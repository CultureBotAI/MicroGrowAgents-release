"""Tests for the measurement-modality registry — wavelength as declared metadata.

`OD600_t1/t2/t3` was a generic placeholder carrying a different physical quantity in
each of four contexts. The obvious fix — rename the columns to `Abs740` / `Abs660` —
is the wrong one, because when the design was chosen on 2026-07-29, two of the
wavelengths then declared (mod:r1_od600 and mod:r1_nd) were INFERRED rather than observed:
round 1's workbook is a hand-assembled Excel file with no instrument metadata in any XML
part. Baking `Abs660` into ~69 files would have stated an inference as confident fact and
made revising it a second migration of the same size. A confident unverified label is
worse than an obviously-generic one. (The operator's answers of 2026-12-11 attested round
1's arsenazo wavelength, mod:r1_nd, and the answer of 2026-12-14 attested round 1's growth
wavelength, mod:r1_od600, so no declared wavelength is INFERRED today. #2134, #2158, #2160,
#2234.)

So the wavelength lives in ONE declaration carrying an evidence class, and everything
else resolves against it. These tests defend the two properties that make that worth
doing:

1. **An inferred wavelength can never be mistaken for an observed one.** Every declared
   wavelength carries its evidence class, and an entry moves up the evidence ladder only
   when the bench says so (round 1's arsenazo entry did on 2026-12-11, its growth entry on
   2026-12-14) — a quiet upgrade to RECORDED is the failure this prevents.
2. **A join across differing wavelengths is refused.** `compare_round1_vs_round2.py`
   joined round-1 600 nm to round-2 740 nm on a shared `OD600_t2` NAME. The name is
   gone, but the class of error is what matters: the guard tests the declared
   wavelengths, not the strings.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from microgrowagents.provenance.modality import (
    REGISTRY_PATH,
    Modality,
    ModalityRegistry,
    WavelengthEvidence,
    WavelengthMismatchError,
    load_registry,
)

# --------------------------------------------------------------------------
# The registry is tracked, and must stay so
# --------------------------------------------------------------------------


def test_registry_is_tracked_not_generated():
    """It must NOT live under data/provenance/, which is gitignored.

    The whole point of design item 3 is one place to revise. A declaration that only
    exists after `just build-provenance-manifest` cannot be read by a fresh checkout,
    by CI, or by the caption-generating code — so the single source of truth would
    silently become "whatever the last local build produced".
    """
    assert REGISTRY_PATH.exists(), REGISTRY_PATH
    assert "data/provenance" not in REGISTRY_PATH.as_posix()


@pytest.fixture(scope="module")
def registry() -> ModalityRegistry:
    return load_registry()


# --------------------------------------------------------------------------
# Evidence class — the property the rename would have destroyed
# --------------------------------------------------------------------------


def test_every_declared_wavelength_carries_an_evidence_class(registry):
    """A wavelength without an evidence class asserts an observation it may not have."""
    undeclared = [
        m.modality_id
        for m in registry.modalities()
        if m.wavelength_nm is not None and m.wavelength_evidence is None
    ]
    assert undeclared == [], undeclared


def test_round1_growth_wavelength_is_attested_by_the_operator(registry):
    """The operator stated round 1's 600 nm on 2026-12-14, so the class is ATTESTED (#2234).

    The question of 2026-12-13 named no wavelength (#2112), and that rule was settled
    before the answer came: an answer of 600 nm moves the class. It is an attestation,
    not a machine record: the round-1 workbook's docProps/app.xml reads "Microsoft
    Macintosh Excel", and no part of it is an instrument export that records the
    wavelength setting, so the class must not drift on to RECORDED.
    """
    ev = registry.get("mod:r1_od600").wavelength_evidence
    assert ev.evidence_class == "ATTESTED_BY_PARTICIPANT", ev.evidence_class
    attributed = ev.attributed_by or ""
    assert "operator" in attributed and "2026-12-14" in attributed, attributed
    assert '"For Round 1, growth was also read at 600 nm on the Synergy H4."' in ev.basis, (
        "the basis must give the operator's words"
    )
    # How the answer was obtained travels with it: the question named no wavelength, but
    # two neighbouring statements had given 600 nm (#2234).
    assert "named no wavelength" in ev.basis, "the basis must say the question named no wavelength"
    assert '"OD600"' in ev.basis and "2026-12-11" in ev.basis, (
        "the basis must record the two neighbouring statements that gave 600 nm"
    )
    assert "not an instrument export" in ev.basis, "the basis must say why this is not RECORDED"
    note = ev.revision_note or ""
    assert "ATTESTED on 2026-12-14" in note, "the note must record the move and its date"
    assert "2026-12-11" in note, "the note must keep why the answer of 2026-12-11 had left it"


def test_round1_growth_basis_records_the_owners_600nm_statement(registry):
    """The owner stated 600 nm for the Hamilton system on 2026-08-05 (#2112).

    The class stayed INFERRED by the owner's decision of 2026-12-12 until the operator
    answered an open question on the round-1 growth wavelength (2026-12-14, #2234). The
    basis must still name the owner's statement beside the operator's, and the note must
    keep the decision and its rule.
    """
    ev = registry.get("mod:r1_od600").wavelength_evidence
    assert "2026-08-05" in ev.basis, "the basis must record the owner's statement of 2026-08-05"
    # Speaker and words together: the same words from the operator would change the class (#2140).
    assert 'The owner wrote "for hamilton we used 600nm"' in ev.basis, (
        "the basis must give the owner's words, attributed to the owner (#2121, #2140)"
    )
    assert "EVIDENCE_241_axis_decision.md, section 8" in ev.basis, (
        "the words must cite the section where they are verbatim (#2116, #2125)"
    )
    assert "No primary source states it" not in ev.basis, "the owner's statement is a source"
    assert "No instrument record states it" not in ev.basis, (
        "plate_reader_r1.yaml is an instrument record and lists the 600 nm (#2143)"
    )
    assert "Asked directly on 2026-12-10" in ev.basis, (
        "the basis must record the earlier direct question, which left growth unanswered (#2144)"
    )
    note = ev.revision_note or ""
    # Text only the decision paragraph holds; the 2026-07-29 paragraph's pointer also
    # names the date, so the date alone would survive the paragraph's deletion (#2128).
    assert "KEPT INFERRED on 2026-12-12" in note, "the note must record why the class stays"
    assert "names no wavelength" in note, "the note must keep the rule that the question names no wavelength"
    assert "sent on 2026-12-13" in note, "the note must say the question has been asked (#2138)"
    assert "the answer is awaited" not in note, "the answer came on 2026-12-14 (#2234)"


def test_round1_arsenazo_wavelength_is_attested_by_the_operator(registry):
    """Answer 2 of 2026-12-11: one wavelength for both rounds, by the data files' 660 nm labels (#2075).

    An attestation, not a machine record: the workbook is still no instrument export.
    """
    ev = registry.get("mod:r1_nd").wavelength_evidence
    assert ev.evidence_class == "ATTESTED_BY_PARTICIPANT", ev.evidence_class
    assert "operator" in (ev.attributed_by or "") and "2026-12-11" in (ev.attributed_by or ""), ev.attributed_by
    assert "660" in ev.basis and "label" in ev.basis, "the basis must say the answer points to the files' labels"


def test_biolog_wavelengths_are_recorded_by_instrument(registry):
    """These two are genuinely observed: the raw export has a `Wavelength` column."""
    for mid in ("mod:r2_growth_740", "mod:r2_od_590"):
        ev = registry.get(mid).wavelength_evidence
        assert ev.evidence_class == "RECORDED_BY_INSTRUMENT", (mid, ev.evidence_class)


def test_arsenazo_wavelengths_are_attested_not_recorded(registry):
    """Stated by the collaborator in the data README; no instrument export backs them."""
    for mid in ("mod:r2_arsenazo_od600", "mod:r2_nd"):
        ev = registry.get(mid).wavelength_evidence
        assert ev.evidence_class == "ATTESTED_BY_PARTICIPANT", (mid, ev.evidence_class)
        assert ev.attributed_by, f"{mid} must name who stated it"


def test_attested_and_inferred_are_distinct_classes(registry):
    """Collapsing them would relabel a collaborator's statement as our own guess.

    Round 2's arsenazo wavelengths come from a person who ran the assay; an inferred
    wavelength comes from us reasoning after the fact. Both are weaker than an instrument
    record, but they are not equally weak, and the difference decides who can revise them.
    No tracked entry is inferred since the operator attested round 1's arsenazo wavelength
    (#2075) and its growth wavelength (#2234), so the inferred side is a revised copy of
    the declaration: the two classes must still give different phrases.
    """
    attested = registry.get("mod:r2_nd")
    assert attested.wavelength_evidence.evidence_class == "ATTESTED_BY_PARTICIPANT"
    inferred = _revised_registry({"mod:r2_nd": (attested.wavelength_nm, "INFERRED_NOT_OBSERVED")}).get(
        "mod:r2_nd"
    )
    assert inferred.describe_wavelength() != attested.describe_wavelength()
    assert "inferred" in inferred.describe_wavelength()


def test_no_declared_wavelength_is_inferred_today(registry):
    """Every declared wavelength is recorded or attested since 2026-12-14 (#2234).

    A new INFERRED entry is allowed, but it must be a deliberate one: this test then
    changes with it, and the records that say none is inferred change too.
    """
    inferred = [
        m.modality_id
        for m in registry.modalities()
        if m.wavelength_evidence is not None
        and m.wavelength_evidence.evidence_class == "INFERRED_NOT_OBSERVED"
    ]
    assert inferred == [], inferred


# --------------------------------------------------------------------------
# The channel that was missing entirely
# --------------------------------------------------------------------------


def test_arsenazo_cell_density_channel_is_declared(registry):
    """Regression: the axis Figure 8 reports had NO modality record at all.

    `master_wide_with_nd_predictions.csv` carries two optical channels — `OD600_*`
    (cell density) and `abs660_*` (arsenazo Nd). Only the Nd one was declared, because
    Entity.measurement_modality is single-valued and the file was filed under `mod:r2_nd`.
    After the 2026-07-29 endpoint decision the undeclared channel is the manuscript's
    reported growth axis, which is the worst possible thing to leave undeclared.
    """
    mod = registry.get("mod:r2_arsenazo_od600")
    assert mod.wavelength_nm == 600.0
    assert mod.quantity == "cell_density"


def test_the_two_arsenazo_channels_are_separate_modalities(registry):
    """Same file, same wells, same timepoints — different wavelength and quantity."""
    od = registry.get("mod:r2_arsenazo_od600")
    nd = registry.get("mod:r2_nd")
    assert od.wavelength_nm != nd.wavelength_nm
    assert od.quantity != nd.quantity


# --------------------------------------------------------------------------
# Column resolution — a name resolves only within a stated context
# --------------------------------------------------------------------------


def test_od600_resolves_differently_per_context(registry):
    """The placeholder's actual defect: one name, two physical quantities.

    This is what made the bad join invisible. Resolution must therefore require a
    context; there is no correct answer for `OD600_net_t2` in the abstract.
    """
    r2 = registry.resolve("OD600_net_t2", context="round2_arsenazo")
    r1 = registry.resolve("OD600_t2", context="round1_growth")
    assert r2.wavelength_nm == 600.0
    assert r1.wavelength_nm == 600.0
    assert r2.modality_id != r1.modality_id


def test_biolog_growth_column_resolves_to_740_not_600(registry):
    """AUC_740 is a different instrument and a kinetic, not an endpoint."""
    assert registry.resolve("AUC_740", context="round2_biolog").wavelength_nm == 740.0


def test_unknown_column_raises_rather_than_defaulting(registry):
    """A silent default is how a placeholder becomes load-bearing in the first place."""
    with pytest.raises(KeyError, match="no_such_column"):
        registry.resolve("no_such_column", context="round2_biolog")


def test_unknown_context_raises(registry):
    with pytest.raises(KeyError, match="round9"):
        registry.resolve("OD600_t2", context="round9")


# --------------------------------------------------------------------------
# The join guard — the class of error, not the instance
# --------------------------------------------------------------------------


def test_join_across_differing_wavelengths_is_refused(registry):
    """The exact defect: round-1 600 nm joined to round-2 740 nm on a shared name."""
    with pytest.raises(WavelengthMismatchError) as exc:
        registry.assert_join_comparable(
            ("OD600_t2", "round1_growth"), ("AUC_740", "round2_biolog")
        )
    msg = str(exc.value)
    assert "600" in msg and "740" in msg, msg


def test_refusal_names_the_evidence_class_of_each_side(registry):
    """A reader must be able to see what each side rests on before trusting the refusal.

    Round 1's 600 nm is attested since #2234; the inferred class is checked on a revised
    copy of the declaration, so the message is shown to follow the record.
    """
    pair = (("OD600_t2", "round1_growth"), ("AUC_740", "round2_biolog"))
    with pytest.raises(WavelengthMismatchError) as exc:
        registry.assert_join_comparable(*pair)
    msg = str(exc.value)
    assert "ATTESTED_BY_PARTICIPANT" in msg and "RECORDED_BY_INSTRUMENT" in msg, msg
    revised = _revised_registry({"mod:r1_od600": (600.0, "INFERRED_NOT_OBSERVED")})
    with pytest.raises(WavelengthMismatchError) as exc:
        revised.assert_join_comparable(*pair)
    msg = str(exc.value)
    assert "INFERRED_NOT_OBSERVED" in msg and "RECORDED_BY_INSTRUMENT" in msg, msg


def test_join_at_the_same_wavelength_is_allowed(registry):
    """600 nm to 600 nm across rounds is a defensible comparison and must not be blocked."""
    registry.assert_join_comparable(
        ("OD600_t2", "round1_growth"), ("OD600_net_t2", "round2_arsenazo")
    )


def test_same_wavelength_join_still_warns_when_either_side_is_not_instrument_recorded(registry):
    """Permitted is not the same as certain — no instrument export records either 600 nm setting.

    Both sides are attested since #2234, and each must still carry its caveat. An inferred
    side (a revised copy of the declaration) must say that it is inferred.
    """
    pair = (("OD600_t2", "round1_growth"), ("OD600_net_t2", "round2_arsenazo"))
    notes = registry.join_caveats(*pair)
    assert sum("ATTESTED_BY_PARTICIPANT, not instrument-recorded" in n for n in notes) == 2, notes
    revised = _revised_registry({"mod:r1_od600": (600.0, "INFERRED_NOT_OBSERVED")})
    revised_notes = revised.join_caveats(*pair)
    assert any("INFERRED" in n for n in revised_notes), revised_notes


def test_single_caveats_flags_round1_nd_as_uncalibrated(registry):
    """A standalone (non-join) report over round-1 Nd must carry the same warning
    join_caveats already gives a comparison — a reader of a single-round report has no
    second axis to notice the mismatch from."""
    notes = registry.single_caveats("Nd_uM", "round1_nd")
    assert any("not a calibrated concentration" in n for n in notes), notes


def test_single_caveats_is_quiet_for_round2_nd():
    """Round 2 Nd is genuinely calibrated; it must not carry the same caveat."""
    reg = load_registry()
    notes = reg.single_caveats("Nd_uM_remaining_t2", "round2_arsenazo")
    assert not any("not a calibrated concentration" in n for n in notes), notes


def test_join_caveats_is_built_from_single_caveats(registry):
    """join_caveats must not duplicate single_caveats' logic — it composes it for both
    sides of a join, so the two can never drift apart."""
    joined = registry.join_caveats(
        ("OD600_t2", "round1_growth"), ("OD600_net_t2", "round2_arsenazo")
    )
    left = registry.single_caveats("OD600_t2", "round1_growth")
    right = registry.single_caveats("OD600_net_t2", "round2_arsenazo")
    assert joined == left + right


def test_join_guard_would_not_be_fooled_by_renaming(registry):
    """The guard reads declared wavelengths, so renaming columns cannot defeat it.

    This is the argument for metadata over naming stated as a test: had we renamed
    instead, the guard would be comparing strings and a future mislabel would pass.
    """
    a = registry.resolve("OD600_t2", context="round1_growth")
    b = registry.resolve("AUC_740", context="round2_biolog")
    assert a.wavelength_nm != b.wavelength_nm


# --------------------------------------------------------------------------
# Round-1 Nd is not a calibrated concentration
# --------------------------------------------------------------------------


def test_round1_nd_is_not_presented_as_calibrated_micromolar(registry):
    """Verified across 288 wells as exactly 100*Abs660 - 8.57 at all three timepoints.

    One hardcoded transform, not a per-plate calibration — which is also why the column
    holds "impossible" negatives (any well below Abs660 0.0857). Declaring the unit as
    `uM` invites a reader to compare it to round 2's genuinely calibrated values.
    """
    mod = registry.get("mod:r1_nd")
    assert mod.unit != "uM", "round-1 Nd is rescaled absorbance, not calibrated uM"
    assert mod.calibrated is False
    assert "8.57" in (mod.comparability_note or ""), mod.comparability_note


def test_round2_nd_is_calibrated(registry):
    assert registry.get("mod:r2_nd").calibrated is True


# --------------------------------------------------------------------------
# Registry integrity
# --------------------------------------------------------------------------


def test_modality_ids_are_unique():
    raw = yaml.safe_load(REGISTRY_PATH.read_text())["measurement_modalities"]
    ids = [m["modality_id"] for m in raw]
    assert len(ids) == len(set(ids)), ids


def test_every_modality_declares_a_quantity(registry):
    """Names encode the QUANTITY, not the wavelength — so the quantity must exist."""
    missing = [m.modality_id for m in registry.modalities() if not m.quantity]
    assert missing == [], missing


def test_no_column_pattern_is_claimed_by_two_modalities_in_one_context(registry):
    """Ambiguous resolution would reintroduce exactly the placeholder problem."""
    seen: dict[tuple[str, str], str] = {}
    for m in registry.modalities():
        for ctx in m.contexts:
            for pat in m.column_patterns:
                key = (ctx, pat)
                assert key not in seen, f"{key} claimed by {seen.get(key)} and {m.modality_id}"
                seen[key] = m.modality_id


# --------------------------------------------------------------------------
# The sidecar written beside every adapter output
# --------------------------------------------------------------------------


def test_sidecar_declares_wavelength_and_evidence(tmp_path):
    """Columns stay named OD600_*; the sidecar is how a consumer learns what they hold."""
    import sys

    sys.path.insert(0, str(REGISTRY_PATH.parents[3] / "scripts"))
    import build_round2_replicate_statistics as adapter

    path = adapter.write_modality_sidecar(tmp_path, "mod:r2_growth_740")
    doc = yaml.safe_load(path.read_text())
    assert doc["wavelength_nm"] == 740.0
    assert doc["wavelength_evidence"]["evidence_class"] == "RECORDED_BY_INSTRUMENT"
    assert doc["quantity"] == "cell_density"


def test_sidecar_warns_that_the_column_name_is_not_the_wavelength(tmp_path):
    """The one thing a reader must not do is trust `OD600` in a 740 nm directory."""
    import sys

    sys.path.insert(0, str(REGISTRY_PATH.parents[3] / "scripts"))
    import build_round2_replicate_statistics as adapter

    path = adapter.write_modality_sidecar(tmp_path, "mod:r2_growth_740")
    doc = yaml.safe_load(path.read_text())
    note = doc["column_note"].lower()
    # Asserted on INTENT, not an exact phrase. This previously matched the literal string
    # "never the column name" and broke when the note was reworded to "never a column
    # name" — a test failing on prose while the property it defends was intact.
    assert "wavelength_nm" in note
    assert "never" in note and "column name" in note
    # And the sidecar must say which prefix the columns end up with, so a reader can tell
    # a postprocessed directory from one that still carries the placeholder.
    assert doc["column_prefix_after_postprocess"]


def test_sidecar_prefix_follows_the_caller_not_the_registry(tmp_path):
    """The 590 nm path would otherwise declare a prefix its own data does not use.

    `write_modality_sidecar` derived the prefix from the registry's `measurement_type`.
    For the 590 nm channel that is `od_590`, while the CLI passes `Abs590` to postprocess —
    so a regenerated sidecar would have claimed `od_590` beside `Abs590_*` columns.
    Caught by review before any 590 nm output was regenerated.

    The previous test asserted only that the field was NON-EMPTY, which `od_590`
    satisfies. Asserting non-emptiness of a field whose value is the thing at issue is
    the shape of test that cannot fail.

    NOTE what this does and does not establish. It feeds the prefix in and checks it comes
    back, so it pins `write_modality_sidecar`'s contract and nothing about what the
    production callers pass — a later review made exactly that point. The two tests below
    cover the callers: one reads the call sites, one checks the sidecars on disk.
    """
    import sys

    sys.path.insert(0, str(REGISTRY_PATH.parents[3] / "scripts"))
    import build_round2_replicate_statistics as adapter

    for modality_id, caller_prefix in (
        ("mod:r2_od_590", "Abs590"),
        ("mod:r2_growth_740_endpoint", "Abs740"),
        ("mod:r2_nd", "Nd_uM"),
        # The same-well axis, added after a review pointed out that the first version of
        # this test covered three callers and omitted the one the manuscript reports on.
        # Its registry measurement_type is "OD600_net" while it writes "OD600_*" and runs
        # no postprocess, so the default would have been wrong here too.
        ("mod:r2_arsenazo_od600", "OD600"),
    ):
        path = adapter.write_modality_sidecar(
            tmp_path, modality_id, column_prefix=caller_prefix
        )
        doc = yaml.safe_load(path.read_text())
        assert doc["column_prefix_after_postprocess"] == caller_prefix, (
            modality_id, doc["column_prefix_after_postprocess"], caller_prefix
        )


def test_od590_registry_type_differs_from_its_column_prefix():
    """Guards the premise: if these ever coincide the test above stops proving anything."""
    assert load_registry().get("mod:r2_od_590").measurement_type == "od_590"


def test_sidecar_carries_the_evidence_class_of_a_non_observed_wavelength(tmp_path, monkeypatch):
    """The sidecar copies the declared class, whichever it is (#2240).

    Round 1's growth is attested since #2234, so the tracked registry has no inferred
    wavelength to write. The inferred case is written from a revised copy of the
    declaration, so a writer that turned every class short of instrument-recorded into
    an attestation would fail here.
    """
    import sys

    sys.path.insert(0, str(REGISTRY_PATH.parents[3] / "scripts"))
    import build_round2_replicate_statistics as adapter

    attested_dir = tmp_path / "attested"
    attested_dir.mkdir()
    doc = yaml.safe_load(adapter.write_modality_sidecar(attested_dir, "mod:r1_od600").read_text())
    assert doc["wavelength_evidence"]["evidence_class"] == "ATTESTED_BY_PARTICIPANT"
    assert "2026-12-14" in doc["wavelength_evidence"]["attributed_by"]
    assert doc["wavelength_evidence"]["revisable"] is True

    revised = _revised_registry({"mod:r1_od600": (600.0, "INFERRED_NOT_OBSERVED")})
    monkeypatch.setattr(adapter, "_load_modalities", lambda: revised)
    inferred_dir = tmp_path / "inferred"
    inferred_dir.mkdir()
    doc = yaml.safe_load(adapter.write_modality_sidecar(inferred_dir, "mod:r1_od600").read_text())
    assert doc["wavelength_evidence"]["evidence_class"] == "INFERRED_NOT_OBSERVED"
    assert doc["wavelength_evidence"]["revisable"] is True


def test_caption_text_flags_a_non_observed_wavelength(registry):
    """Captions read describe_wavelength() so a correction propagates by itself."""
    # Round 1's growth wavelength shares the attested phrase since #2234.
    assert (
        registry.get("mod:r1_od600").describe_wavelength()
        == "600 nm (attested; not instrument-recorded)"
    )
    assert registry.get("mod:r2_growth_740").describe_wavelength() == "740 nm"


def test_attested_caption_phrase_names_the_evidence_class_and_no_witness(registry):
    """The attested phrase says neither how many people attested nor who (#2161).

    All five attested declarations share one phrase. It used to say "the
    experimentalists", which reads as more than one witness; each rests on one operator's
    statement or on workbooks. The attester stays in the record (`attributed_by`).
    """
    attested = [
        mod
        for mod in registry.modalities()
        if mod.wavelength_evidence is not None
        and mod.wavelength_evidence.evidence_class == "ATTESTED_BY_PARTICIPANT"
    ]
    assert attested, "no attested declaration left: this test checks nothing"
    for mod in attested:
        phrase = mod.describe_wavelength()
        assert phrase == f"{mod.wavelength_nm:g} nm (attested; not instrument-recorded)", mod.modality_id
        assert "experimentalist" not in phrase and "operator" not in phrase


def test_inferred_caption_phrase_says_not_instrument_recorded():
    """The caption for an inferred wavelength must not say no instrument record exists (#2143).

    In this repository an instrument record is a file under provenance/instruments/, and
    plate_reader_r1.yaml listed round 1's 600 nm channel, marked inferred, until the
    record was updated on 2026-12-15 for the operator's attestation of 2026-12-14
    (#2234). What an inferred wavelength lacks is an
    instrument export that records the setting, so the phrase says the wavelength is not
    instrument-recorded, as the attested phrase already does.
    """
    inferred = Modality(
        modality_id="mod:example_inferred",
        measurement_type="ABSORBANCE",
        quantity="cell_density",
        contexts=("example",),
        column_patterns=(r"^OD600_t\d$",),
        wavelength_nm=600.0,
        wavelength_evidence=WavelengthEvidence(
            evidence_class="INFERRED_NOT_OBSERVED", basis="example"
        ),
    )
    assert inferred.describe_wavelength() == "600 nm (inferred; not instrument-recorded)"


def test_caveats_say_when_an_uncalibrated_record_declares_no_quantity():
    """A record without quantity cannot drop the calibration caveat silently (#2189)."""
    import copy

    from microgrowagents.provenance.modality import manifest_records, registry_from_records

    records = copy.deepcopy(manifest_records())
    nd = next(r for r in records if r["modality_id"] == "mod:r1_nd")
    assert nd.get("calibrated") is not True
    nd.pop("quantity")
    registry = registry_from_records(records)
    column = "Nd_uM"
    caveats = registry.single_caveats(column, "round1_nd")
    assert any("declares no quantity" in note for note in caveats), caveats


def _comparison_script():
    """Import scripts/compare_round1_vs_round2.py by path (scripts/ is not a package)."""
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "scripts" / "compare_round1_vs_round2.py"
    spec = importlib.util.spec_from_file_location("_compare_round1_vs_round2", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_round_comparison_report_reads_round1_wavelength_from_the_declaration(
    tmp_path, registry
):
    """The report's caveat quotes round 1's growth wavelength with its evidence (#2132).

    It said "plate-reader OD at 600 nm" as a definite setting. Reading the phrase from
    the declaration keeps the evidence class beside the number, and lets a bench answer
    reach the report without an edit here.
    """
    import pandas as pd

    script = _comparison_script()
    summary = {"n": 0, "spearman_rho": float("nan"), "spearman_p": float("nan")}
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    script.write_markdown(summary, summary, out, pd.DataFrame(), pd.DataFrame())
    text = out.read_text()
    growth = registry.get("mod:r1_od600").describe_wavelength()
    assert f"plate-reader OD at {growth}," in text
    assert "600 nm" not in text.replace(growth, "")

    # A revised declaration reaches the report: a copy of today's phrase would not (#2164).
    # The expected phrase comes from the revised record, not from a copy of the attested
    # wording, which #2161 may change (#2181).
    script._MODALITIES = _revised_registry({"mod:r1_od600": (610.0, "ATTESTED_BY_PARTICIPANT")})
    revised_growth = script._MODALITIES.get("mod:r1_od600").describe_wavelength()
    assert revised_growth.startswith("610 nm ")
    revised = tmp_path / "revised.md"
    script.write_markdown(summary, summary, revised, pd.DataFrame(), pd.DataFrame())
    assert f"plate-reader OD at {revised_growth}," in revised.read_text()


def _revised_registry(revisions: dict[str, tuple[float, str]]):
    """The tracked declaration with some wavelengths revised: id -> (nm, evidence class)."""
    import copy

    from microgrowagents.provenance.modality import manifest_records, registry_from_records

    records = copy.deepcopy(manifest_records())
    for record in records:
        if record["modality_id"] in revisions:
            wavelength_nm, evidence_class = revisions[record["modality_id"]]
            record["wavelength_nm"] = wavelength_nm
            record["wavelength_evidence"]["evidence_class"] = evidence_class
    assert {r["modality_id"] for r in records} >= set(revisions)
    return registry_from_records(records)


def _cross_wavelength_help(parser) -> str:
    return next(a for a in parser._actions if "--allow-cross-wavelength" in a.option_strings).help


def test_round_comparison_help_reads_both_rounds_from_the_declaration(registry):
    """The flag's help quotes each round's declared growth wavelength (#2164).

    It hard-coded round 2's 740 nm and said the comparison needs the flag; if round 1 were
    revised to 740 nm it would print 740 nm for both and still say so.
    """
    script = _comparison_script()
    help_now = _cross_wavelength_help(script.build_parser(registry))
    assert registry.get("mod:r1_od600").describe_wavelength() in help_now

    # Round 2's side is the endpoint read the comparison loads, not the kinetic integral
    # AUC_740 (#2178); the two rounds get different values so neither can stand in for
    # the other.
    help_revised = _cross_wavelength_help(
        script.build_parser(
            _revised_registry(
                {
                    "mod:r1_od600": (740.0, "RECORDED_BY_INSTRUMENT"),
                    "mod:r2_growth_740_endpoint": (750.0, "RECORDED_BY_INSTRUMENT"),
                }
            )
        )
    )
    assert "round-1 growth 740 nm," in help_revised
    assert "round-2 Biolog growth 750 nm)" in help_revised
    assert "needs this" not in help_revised


def test_round_comparison_guard_checks_the_endpoint_the_comparison_loads():
    """Round 2's growth axis resolves to the Abs740 endpoint modality (#2178)."""
    script = _comparison_script()
    (r1_column, r1_context), (r2_column, r2_context) = script.GROWTH_AXES
    assert script._MODALITIES.resolve(r1_column, r1_context).modality_id == "mod:r1_od600"
    assert (
        script._MODALITIES.resolve(r2_column, r2_context).modality_id
        == "mod:r2_growth_740_endpoint"
    )


def test_round_comparison_run_keeps_a_differing_report(tmp_path):
    """write_markdown itself leaves a differing report in place (#2157, #2176)."""
    import pandas as pd

    script = _comparison_script()
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    out.write_bytes(b"the pinned report\n")
    summary = {"n": 0, "spearman_rho": float("nan"), "spearman_p": float("nan")}
    written = script.write_markdown(summary, summary, out, pd.DataFrame(), pd.DataFrame())
    assert written == tmp_path / "REPRODUCIBILITY_REPORT.regenerated.md"
    assert out.read_bytes() == b"the pinned report\n"
    assert "plate-reader OD at" in written.read_text()


def test_round_comparison_report_guard_compares_bytes(tmp_path):
    """An equal report is not rewritten, and line endings count as a difference (#2176)."""
    script = _comparison_script()
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    out.write_bytes(b"line one\nline two\n")
    before = out.stat()
    assert script._write_report(out, "line one\nline two\n", overwrite=False) == out
    after = out.stat()
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)

    crlf = tmp_path / "crlf" / "REPRODUCIBILITY_REPORT.md"
    crlf.parent.mkdir()
    crlf.write_bytes(b"line one\r\nline two\r\n")
    beside = script._write_report(crlf, "line one\nline two\n", overwrite=False)
    assert beside == crlf.with_name("REPRODUCIBILITY_REPORT.regenerated.md")
    assert crlf.read_bytes() == b"line one\r\nline two\r\n"


@pytest.mark.parametrize("link", ["symlink", "hardlink"])
def test_round_comparison_report_guard_never_writes_through_a_link(tmp_path, link):
    """A link at the sibling's path is replaced, not written through (#2176)."""
    import os

    script = _comparison_script()
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    out.write_bytes(b"the pinned report\n")
    beside = tmp_path / "REPRODUCIBILITY_REPORT.regenerated.md"
    if link == "symlink":
        beside.symlink_to(out.name)
    else:
        os.link(out, beside)
    assert script._write_report(out, "a new report\n", overwrite=False) == beside
    assert out.read_bytes() == b"the pinned report\n"
    assert not beside.is_symlink() and beside.read_bytes() == b"a new report\n"
    assert out.stat().st_nlink == 1


def test_round_comparison_report_write_leaves_other_files_alone(tmp_path):
    """The write never removes a file it did not create (#2186)."""
    import os

    script = _comparison_script()
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    out.write_bytes(b"the pinned report\n")
    bystander = tmp_path / f".REPRODUCIBILITY_REPORT.regenerated.md.{os.getpid()}.tmp"
    bystander.write_bytes(b"not ours\n")
    beside = script._write_report(out, "a new report\n", overwrite=False)
    assert beside.read_bytes() == b"a new report\n"
    assert bystander.read_bytes() == b"not ours\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [out.name, beside.name, bystander.name]
    )


def test_round_comparison_report_write_keeps_permissions(tmp_path):
    """A replaced report keeps its mode, and an identical one is never rewritten (#2187)."""
    import stat

    script = _comparison_script()
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    out.write_bytes(b"the pinned report\n")
    beside = tmp_path / "REPRODUCIBILITY_REPORT.regenerated.md"
    beside.write_bytes(b"an older regeneration\n")
    beside.chmod(0o600)
    assert script._write_report(out, "a new report\n", overwrite=False) == beside
    assert stat.S_IMODE(beside.stat().st_mode) == 0o600

    out.chmod(0o640)
    assert script._write_report(out, "replaced on request\n", overwrite=True) == out
    assert out.read_bytes() == b"replaced on request\n"
    assert stat.S_IMODE(out.stat().st_mode) == 0o640

    target = tmp_path / "elsewhere.md"
    target.write_bytes(b"same bytes\n")
    linked = tmp_path / "linked" / "REPRODUCIBILITY_REPORT.md"
    linked.parent.mkdir()
    linked.symlink_to(target)
    assert script._write_report(linked, "same bytes\n", overwrite=True) == linked
    assert linked.is_symlink()


def test_round_comparison_does_not_overwrite_a_differing_report(tmp_path):
    """A rerun writes beside a report it would change, unless told to overwrite (#2157).

    The report on disk is the historical one whose sha256 two prereg inventories pin; a
    plain rerun after a template change must not replace it.
    """
    script = _comparison_script()
    out = tmp_path / "REPRODUCIBILITY_REPORT.md"
    assert script._write_report(out, "first", overwrite=False) == out
    assert out.read_text() == "first"

    beside = script._write_report(out, "second", overwrite=False)
    assert beside == tmp_path / "REPRODUCIBILITY_REPORT.regenerated.md"
    assert (out.read_text(), beside.read_text()) == ("first", "second")

    beside.unlink()
    assert script._write_report(out, "first", overwrite=False) == out
    assert not beside.exists()

    assert script._write_report(out, "third", overwrite=True) == out
    assert out.read_text() == "third"


# --------------------------------------------------------------------------
# The joint-surface plotter must not composite two plates
# --------------------------------------------------------------------------


def _plotter_module():
    """Import scripts/plot_round2_surfaces.py by path (scripts/ is not a package)."""
    import importlib.util
    from pathlib import Path as P

    path = P(__file__).resolve().parents[1] / "scripts" / "plot_round2_surfaces.py"
    spec = importlib.util.spec_from_file_location("_plot_round2_surfaces", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_joint_surface_reads_growth_and_nd_from_the_same_plate():
    """The retracted composite, as an assertion.

    Figure 8 joins a growth axis to an Nd axis per Condition_ID. If the growth axis comes
    from the Biolog plate, that join pairs 24 h growth on one plate with a 6 h Nd read on
    another — two experiments presented as one surface. The registry records this trap
    (mod:r2_growth_740's comparability_note) and names same-well OD600 as the correct
    joint axis, but nothing enforced it: the defect survived one repair, which fixed the
    column resolution and left the join, turning a crash into a silent wrong figure.

    Both sources must therefore sit under the SAME arsenazo output directory.
    """
    mod = _plotter_module()
    assert "asezuran" in mod.OD_TSV.parent.name, (
        f"growth axis is read from {mod.OD_TSV.parent.name!r}, which is not the arsenazo "
        "plate — this reintroduces the cross-plate composite"
    )
    assert "round2_results_experimental" not in mod.OD_TSV.parent.name


def test_joint_surface_resolves_a_600nm_growth_axis_not_740():
    """740 nm is the Biolog's channel; the same-well read is 600 nm.

    Asserting the requested QUANTITY rather than the column spelling, because the whole
    point of the modality registry is that the column name is not evidence.
    """
    from pathlib import Path as P

    src = P(_plotter_module().__file__).read_text()
    assert 'find_column(od, "biomass_600"' in src, (
        "the growth axis must be resolved as biomass_600; biomass_740 is the other plate"
    )
    assert 'find_column(od, "biomass_740"' not in src


def test_joint_surface_labels_state_their_wavelength_and_never_say_same_well():
    """Asserts on the strings the figure RENDERS, which is the fix for two defects.

    Figures used to say plain "OD600" for a 740 nm quantity read at 24 h. The first repair
    added an AXIS_LABEL constant with the right text — and nothing read it, because
    `_panels()` supplies the labels. A test asserting on AXIS_LABEL therefore passed no
    matter what the figure said; a review caught that, and the constant is now gone.

    The same panel labels also claimed the 600 nm and 660 nm reads were the "same well".
    Per the collaborator's Q2d answer they are different sample preparations of one
    culture — the 660 nm read is dye-processed — so that wording overstated the pairing in
    a rendered figure label.
    """
    panels = _plotter_module()._panels()
    rendered = " | ".join(str(part) for p in panels for part in p[2:])

    assert "600 nm" in rendered, rendered
    assert "740" not in rendered, f"740 nm is the other plate: {rendered}"
    assert "same well" not in rendered.lower(), (
        f"different sample preparations, not one well: {rendered}"
    )
    # The growth panel must name its wavelength and its elapsed time.
    growth = next(p for p in panels if p[0] == _plotter_module().OD_COL)
    assert "600 nm" in growth[2] and "6 h" in growth[2], growth[2]


def test_the_plotter_has_no_unrendered_label_constant():
    """A label constant nothing reads is how the previous test came to prove nothing."""
    src = (REGISTRY_PATH.parents[3] / "scripts" / "plot_round2_surfaces.py").read_text()
    assert "AXIS_LABEL" not in src.replace("AXIS_LABEL constant here that nothing read", ""), (
        "reintroducing an unrendered label constant re-opens the gap where the figure and "
        "the test it is checked by can disagree"
    )


# --------------------------------------------------------------------------
# The production callers, and the sidecars they actually leave on disk
# --------------------------------------------------------------------------

#: Adapter subcommand -> the column prefix its output carries after the DOCUMENTED
#: pipeline for that path. Three paths are followed by postprocess_measurement_data.py,
#: which renames the generic OD600_* the adapter writes; `growth-samewell` is not, so it
#: keeps OD600 and its sidecar must say so. Getting this table wrong is how the same-well
#: axis — the one the manuscript reports — came to declare a prefix nothing used.
CALLER_PREFIXES = {
    "build_growth": "Abs740",
    "build_growth_samewell": "OD600",
    "build_nd": "Nd_uM",
    "redox": "Abs590",
}


def test_the_samewell_caller_passes_an_explicit_prefix_override():
    """Reads the call site, because the default is wrong for exactly this caller.

    `build_growth_samewell` writes OD600_* and runs no postprocess, while its modality's
    registry `measurement_type` is `OD600_net`. So if the call ever loses its
    `column_prefix=` argument it silently declares a prefix the columns do not use. The
    helper test above cannot see that, since it supplies the prefix itself.
    """
    src = (REGISTRY_PATH.parents[3] / "scripts" / "build_round2_replicate_statistics.py").read_text()
    assert 'write_modality_sidecar(out_dir, "mod:r2_arsenazo_od600", column_prefix="OD600")' in src, (
        "the same-well caller must pass column_prefix explicitly; the registry default "
        "(OD600_net) does not match the OD600_* columns it writes"
    )
    assert load_registry().get("mod:r2_arsenazo_od600").measurement_type == "OD600_net", (
        "premise of the test above: if these coincide it stops proving anything"
    )


def _is_pinned_report_only_delivery(directory: Path, root: Path) -> bool:
    """Recognize only explicitly distributed reports at their canonical pins (#1109).

    Complete adapter outputs, unexpected files, and changed or incomplete reports
    must pass the ordinary sidecar/column audit instead. No hash is duplicated in
    this classification: frozen_baseline.json remains the authoritative source.
    """
    if directory.is_symlink():
        return False
    metadata = root / "provenance/frozen_distribution"
    contract = json.loads((metadata / "report_only_directories.json").read_text())
    assert contract["schema_version"] == 1
    relative = directory.relative_to(root).as_posix()
    declarations = [item for item in contract["directories"] if item["path"] == relative]
    if not declarations:
        return False
    assert len(declarations) == 1, f"duplicate report-only declaration: {relative}"
    entity_ids = declarations[0]["entity_ids"]
    assert entity_ids and len(entity_ids) == len(set(entity_ids))
    selected = {
        item["entity_id"]
        for item in json.loads((metadata / "manifest.json").read_text())["members"]
    }
    if not set(entity_ids) <= selected:
        return False
    entities = json.loads((root / "frozen_baseline.json").read_text())["entities"]
    expected = {}
    for entity_id in entity_ids:
        entity = entities[entity_id]
        path = Path(entity["path"])
        assert path.parent.as_posix() == relative, entity_id
        assert path.name not in expected, f"duplicate report-only path: {path}"
        expected[path.name] = entity["sha256"]
    entries = list(directory.iterdir())
    if {path.name for path in entries} != set(expected):
        return False
    return all(
        not path.is_symlink()
        and path.is_file()
        and hashlib.sha256(path.read_bytes()).hexdigest() == expected[path.name]
        for path in entries
    )


def test_every_round2_adapter_output_has_a_sidecar_matching_its_columns():
    """The check a review ran by hand, as a gate.

    PR #95 corrected which prefix the same-well sidecar declares. A review then looked for
    that sidecar and found it absent — along with three others: four of five adapter output
    directories had no `measurement_modality.yaml` at all, because the writing code had
    never been re-run. Every gate passed anyway, since the sidecars are not in any
    activity's `expected_outputs`, so replay never compared them.

    A missing declaration degrades silently to "no declaration", which is the state issue
    #84 existed to end — so absence has to fail, not just wrongness.

    The frozen download also distributes two reports in one of these directories
    (#1109). Only that exact declared, hash-verified report-only file set is exempt
    from adapter completeness; real adapter outputs still receive the full audit.
    """
    import re
    from microgrowagents.utils.frozen_distribution import read_modality_sidecar

    out = REGISTRY_PATH.parents[3] / "outputs"
    dirs = sorted(out.glob("*round2*_experimental_analysis_absolute"))
    if not dirs:
        pytest.skip("round-2 adapter outputs are local-only; run the round2 recipes")

    registry = load_registry()
    problems = []
    for d in dirs:
        if _is_pinned_report_only_delivery(d, out.parent):
            continue
        sidecar_text = read_modality_sidecar(d, root=out.parent)
        if sidecar_text is None:
            problems.append(f"{d.name}: NO measurement_modality.yaml")
            continue
        doc = yaml.safe_load(sidecar_text)
        declared = doc["column_prefix_after_postprocess"]
        registry.get(doc["modality_id"])  # raises if the sidecar names an unknown modality
        stats = sorted(d.glob("*replicate_statistics_absolute.tsv"))
        if not stats:
            problems.append(f"{d.name}: sidecar present but no replicate_statistics to check")
            continue
        header = stats[0].read_text().split("\n", 1)[0].split("\t")
        actual = sorted({c.split("_t")[0] for c in header
                         if re.match(r"^(Abs\d+|Nd_uM|OD600)_t\d", c)})
        if actual != [declared]:
            problems.append(f"{d.name}: declares {declared!r} but columns are {actual}")

    assert not problems, "sidecar/column mismatches:\n  " + "\n  ".join(problems)


# --------------------------------------------------------------------------
# The design rationale must not restate a count of inferred wavelengths (#2134)
# --------------------------------------------------------------------------

#: Every place that explains why wavelengths are not written into column names.
_DESIGN_RATIONALE_FILES = (
    "src/microgrowagents/schema/measurement_modalities.yaml",
    "src/microgrowagents/schema/provenance_manifest.yaml",
    "src/microgrowagents/provenance/modality.py",
    "scripts/build_round2_replicate_statistics.py",
    "tests/test_measurement_modality.py",
    "provenance/gaps/od600_is_a_placeholder_name.yaml",
)


@pytest.mark.parametrize("relative", _DESIGN_RATIONALE_FILES)
def test_design_rationale_dates_its_count_of_inferred_wavelengths(relative):
    """The rationale dates July's inferred wavelengths and names them (#2134, #2158, #2163).

    On 2026-07-29 two of the declared wavelengths were inferred, mod:r1_od600 and
    mod:r1_nd; the operator's answers of 2026-12-11 attested one and the reply of
    2026-12-14 the other (#2234), so none is today. Each passage keeps the
    July statement as history, with its date and both ids, and gives no denominator: the
    one first written was never the registry's count (it had seven).
    """
    import ast
    import re

    path = Path(__file__).resolve().parents[1] / relative
    text = path.read_text(encoding="utf-8")
    if path == Path(__file__).resolve():
        # This test's own code would satisfy every check below; read the docstring only.
        text = ast.get_docstring(ast.parse(text)) or ""
    flat = " ".join(re.sub(r"^\s*#\s?", "", line) for line in text.splitlines())
    flat = re.sub(r"\s+", " ", flat)
    assert not re.search(r"\bsix wavelengths\b", flat, flags=re.IGNORECASE), relative
    # Dated corrections quote other dates and repeat the ids, so they could satisfy the
    # checks below for a passage that had lost its own (#2182); judge the text without them.
    flat = re.sub(r"\((?:quotation )?corrected [^()]*\)", "", flat)
    marker = "two of the wavelengths " + "then declared"
    hits = [m.start() for m in re.finditer(marker, flat, flags=re.IGNORECASE)]
    assert len(hits) == 1, (relative, len(hits))
    # The date and the ids must sit in the passage itself; several of these files mention
    # the ids elsewhere, which would satisfy a whole-file check vacuously (#2147).
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", flat[max(0, hits[0] - 300) : hits[0]])
    assert dates and dates[-1] == "2026-07-29", (relative, dates)
    clause = flat[hits[0] : hits[0] + 120]
    assert "mod:r1_od600" in clause and "mod:r1_nd" in clause, relative
