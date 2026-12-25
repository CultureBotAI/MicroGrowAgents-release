"""Tests for the provenance GATES — the checks, not the record they check.

`tests/test_provenance_manifest.py` covers the schema and the built manifests. Nothing
covered the scripts whose entire job is catching false claims, which an independent
review of PR #81 called out as the worst gap in it: "the two scripts whose purpose is
catching false claims are themselves unverified."

These tests are deliberately about FAILURE modes. A gate that passes when it should is
worth little; a gate that passes when it should NOT is worse than no gate, because it
launders an unchecked claim as a checked one. Every test here therefore asserts on the
negative case first.

They run on synthetic inputs rather than the built manifests, so they execute on a
fresh checkout where `data/provenance/` (gitignored) does not exist. Most of the
existing provenance suite skips in CI for exactly that reason — a skipped suite reports
green, which is the same failure these gates exist to prevent.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import audit_closed_gaps as acg  # noqa: E402
import verify_provenance_manifest as vpm  # noqa: E402


# --------------------------------------------------------------------------
# audit_closed_gaps: stale "N of M VERIFIED" claims in a CLOSED gap
# --------------------------------------------------------------------------

def _closed_gap(description: str = "RESOLVED somehow.", remediation: str = "Done.") -> dict:
    return {
        "gap_id": "gap:test",
        "status": "CLOSED",
        "description": description,
        "remediation": remediation,
    }


def test_undated_replay_count_in_closed_gap_is_reported():
    """The real 2026-07-28 case, reframed by #211: the defect is the UNDATED claim.

    The gate used to compare the quoted count against THIS machine's replay counts,
    which made the verdict depend on which replays this checkout had exercised —
    green here, red on a fresh clone, over identical text (#211). Replay
    verification is local machine state, so the only closure claim that cannot
    decay is a dated one. The text alone now decides, identically everywhere.
    """
    gap = _closed_gap("RESOLVED. The replay was re-run (24 of 24 VERIFIED).")
    findings = acg.check_gap(gap, set())
    assert any(sev == "FAILED" and "24 of 24" in msg for sev, msg in findings), findings


def test_dated_replay_count_is_a_permanent_fact():
    """'N of M VERIFIED as of YYYY-MM-DD' states history, which no machine can falsify."""
    gap = _closed_gap("RESOLVED. The replay was re-run: 24 of 24 VERIFIED as of 2026-07-28.")
    assert acg.check_gap(gap, set()) == []


def test_quoted_replay_count_is_narration_not_a_claim():
    """This project keeps superseded claims deliberately; quoting one is not making it."""
    gap = _closed_gap(
        "RESOLVED. REOPENED once for sitting CLOSED asserting '15 of 15 VERIFIED', "
        "which was unsupported at the moment it was made; re-verified as of 2026-07-28."
    )
    assert acg.check_gap(gap, set()) == []


def test_undated_count_in_the_consequence_is_reported():
    """#327: the r2 record promises the audit fails on ANY undated claim; make it true.

    The consequence is where a partial close hides (nobody rewrites it), so a live
    count there is at least as dangerous as one in the remediation.
    """
    gap = _closed_gap()
    gap["consequence"] = "None. 24 of 24 VERIFIED."
    findings = acg.check_gap(gap, set())
    assert any(sev == "FAILED" and "consequence" in msg for sev, msg in findings), findings


def test_slash_form_count_is_covered():
    """#328: '25/25 VERIFIED' is this repo's live idiom and must not evade the rule."""
    assert acg.check_gap(_closed_gap("RESOLVED. 25/25 VERIFIED."), set())
    assert acg.check_gap(_closed_gap("RESOLVED. 25/25 VERIFIED as of 2026-07-29."), set()) == []


def test_date_prefix_form_is_accepted():
    """#329: 'As of DATE, N of M VERIFIED' is dated — the most natural English order."""
    gap = _closed_gap("RESOLVED. As of 2026-07-28, 24 of 24 VERIFIED.")
    assert acg.check_gap(gap, set()) == []


def test_parenthesized_date_suffix_is_accepted():
    gap = _closed_gap("RESOLVED. 24 of 24 VERIFIED (as of 2026-07-28).")
    assert acg.check_gap(gap, set()) == []


def test_curly_quoted_count_is_narration():
    gap = _closed_gap(
        "RESOLVED. Once asserted ‘15 of 15 VERIFIED’, since withdrawn; "
        "re-verified as of 2026-07-28."
    )
    assert acg.check_gap(gap, set()) == []


def test_calendar_invalid_date_does_not_count_as_dated():
    """#332: 'as of 2026-99-99' is shaped like a date and is not one."""
    gap = _closed_gap("RESOLVED. 24 of 24 VERIFIED as of 2026-99-99.")
    findings = acg.check_gap(gap, set())
    assert findings and findings[0][0] == "FAILED"


def test_a_count_is_not_dated_by_the_next_field():
    """#332: fields are scanned separately — a remediation opening 'as of ...' must
    not retroactively date a count the description ends with."""
    gap = _closed_gap(
        description="RESOLVED. Replays stand at 24 of 24 VERIFIED.",
        remediation="as of 2026-07-28 the harness re-stamps outcomes. Done.",
    )
    findings = acg.check_gap(gap, set())
    assert any(sev == "FAILED" for sev, _ in findings), findings


def test_the_verdict_does_not_depend_on_local_replay_state():
    """The DONE WHEN of #211: same text, same verdict, on any checkout.

    check_gap no longer even receives replay counts — nothing machine-local is
    in its inputs, so nothing machine-local can be in its output.
    """
    dated = _closed_gap("RESOLVED: 6 of 6 VERIFIED as of 2026-07-27.")
    undated = _closed_gap("RESOLVED: 6 of 6 VERIFIED.")
    assert acg.check_gap(dated, set()) == []
    findings = acg.check_gap(undated, set())
    assert findings and findings[0][0] == "FAILED"


def test_closed_gap_must_say_how_it_was_resolved():
    gap = _closed_gap(description="The thing was bad.")
    findings = acg.check_gap(gap, set())
    assert any("never says how it was resolved" in msg for _, msg in findings), findings


def test_closed_gap_citing_a_nonexistent_recipe_is_reported():
    gap = _closed_gap(remediation="Done. Run `just no-such-recipe-here`.")
    findings = acg.check_gap(gap, {"real-recipe"})
    assert any("no-such-recipe-here" in msg for _, msg in findings), findings


# --------------------------------------------------------------------------
# verify_provenance_manifest: narrative documents restating computed values
# --------------------------------------------------------------------------

#: Only tracked-deterministic facts reach the checker since #331 — replay counts are
#: machine-local and are checked by the dating rule, which needs nothing computed.
COMPUTED = {
    "gap_severity": {"gap:alpha": "MINOR", "gap:beta": "MAJOR"},
}


def _doc(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "NARRATIVE.md"
    p.write_text(text)
    return p


def test_replay_denial_is_reported_without_consulting_local_state(tmp_path):
    """A denial is a live claim about machine-local state (N=0 is still a count).

    The pre-#331 check fired only when the LOCAL verified count was nonzero, so the
    same false denial passed on a fresh clone. Now text-only: date it, quote it,
    or drop it.
    """
    path = _doc(tmp_path, "No replay has been executed and compared.\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("denial" in p for p in problems), problems


def test_dated_and_quoted_denials_pass(tmp_path):
    """#341: the message instructs 'date it' — that escape must actually exist."""
    dated = _doc(tmp_path, "As of 2026-02-01, no replay has been executed.\n")
    assert vpm.check_narrative_doc(dated, COMPUTED) == []
    quoted = _doc(tmp_path, 'The old doc said "no replay has been executed" in error.\n')
    assert vpm.check_narrative_doc(quoted, COMPUTED) == []


def test_undated_replay_count_is_reported(tmp_path):
    """#331: same dating rule as audit-closed-gaps; agreement with local counts is out."""
    path = _doc(tmp_path, "We record 15 of 15 replay specifications verified.\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p and "undated" in p for p in problems), problems


def test_dated_replay_count_passes(tmp_path):
    path = _doc(tmp_path, "The replay stood at 25 of 25 VERIFIED as of 2026-07-29.\n")
    assert vpm.check_narrative_doc(path, COMPUTED) == []


def test_struck_through_claim_is_superseded_but_live_half_is_checked(tmp_path):
    """~~…~~ is this repo's explicit superseded marker; strip spans, not lines."""
    struck_only = _doc(tmp_path, "| ~~was 18/19 verified~~ now dated as of 2026-07-29 |\n")
    assert vpm.check_narrative_doc(struck_only, COMPUTED) == []
    mixed = _doc(tmp_path, "| ~~was 18/19 verified~~ stands at 25 of 25 VERIFIED |\n")
    problems = vpm.check_narrative_doc(mixed, COMPUTED)
    assert any("25 of 25" in p for p in problems), problems
    assert not any("18/19" in p for p in problems), problems


def test_wrong_gap_severity_in_a_table_row_is_reported(tmp_path):
    path = _doc(tmp_path, "| `gap:alpha` | BLOCKING | consequence |\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("gap:alpha" in p and "BLOCKING" in p for p in problems), problems


def test_correct_gap_severity_is_not_reported(tmp_path):
    path = _doc(tmp_path, "| `gap:beta` | MAJOR | consequence |\n")
    assert vpm.check_narrative_doc(path, COMPUTED) == []


def test_line_narrating_superseded_history_is_exempt(tmp_path):
    """The document explains its own past errors; a naive scan would flag that."""
    path = _doc(tmp_path, "It previously asserted: No replay has been executed.\n")
    assert vpm.check_narrative_doc(path, COMPUTED) == []


def test_missing_document_does_not_pass_vacuously(tmp_path, monkeypatch, capsys):
    """The blocker found in review: a renamed doc printed OK and returned True."""
    monkeypatch.setattr(vpm, "_NARRATIVE_DOCS", (tmp_path / "absent.md",))
    assert vpm.check_narrative_docs_across([]) is False
    assert "MISSING" in capsys.readouterr().out


def test_hand_maintained_analysis_narrative_is_covered():
    """The source-repository gate covers its remaining hand-maintained narrative."""
    covered = {p.name for p in vpm._NARRATIVE_DOCS}
    assert covered == {"PROVENANCE_MANIFEST.md"}, covered


def test_stale_replay_count_in_a_narrative_doc_is_caught(tmp_path):
    """The exact stale sentence found on 2026-07-29, as a regression.

    Under the pre-#331 rule this was caught by disagreeing with the local count;
    under the dating rule it is caught for being undated — same defect, but now
    the verdict is identical on every checkout.
    """
    path = _doc(tmp_path, "a provenance record in which 18 of 19 replay steps execute\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("18 of 19" in p and "undated" in p for p in problems), problems


def test_empty_narrative_doc_tuple_does_not_pass_vacuously(monkeypatch, capsys):
    monkeypatch.setattr(vpm, "_NARRATIVE_DOCS", ())
    assert vpm.check_narrative_docs_across([]) is False
    assert "NOTHING CHECKED" in capsys.readouterr().out


# --------------------------------------------------------------------------
# verify_provenance_manifest: a wavelength must say how it is known
# --------------------------------------------------------------------------


def _mod_manifest(tmp_path: Path, modality: dict) -> Path:
    import yaml

    p = tmp_path / "round1_manifest.yaml"
    p.write_text(yaml.safe_dump({"measurement_modalities": [modality]}))
    return p


def test_wavelength_without_evidence_is_reported(tmp_path, capsys):
    """A bare `wavelength_nm: 600.0` reads as an instrument record. Half are not."""
    m = _mod_manifest(tmp_path, {"modality_id": "mod:x", "wavelength_nm": 600.0})
    assert vpm.check_wavelength_evidence_across([m]) is False
    assert "no wavelength_evidence" in capsys.readouterr().out


def test_evidence_without_a_basis_is_reported(tmp_path, capsys):
    """An unargued claim about how we know something is not a claim."""
    m = _mod_manifest(tmp_path, {
        "modality_id": "mod:x", "wavelength_nm": 600.0,
        "wavelength_evidence": {"evidence_class": "INFERRED_NOT_OBSERVED", "basis": "  "},
    })
    assert vpm.check_wavelength_evidence_across([m]) is False
    assert "no basis" in capsys.readouterr().out


def test_anonymous_attestation_is_reported(tmp_path, capsys):
    m = _mod_manifest(tmp_path, {
        "modality_id": "mod:x", "wavelength_nm": 660.0,
        "wavelength_evidence": {
            "evidence_class": "ATTESTED_BY_PARTICIPANT", "basis": "README says so"
        },
    })
    assert vpm.check_wavelength_evidence_across([m]) is False
    assert "attributed_by" in capsys.readouterr().out


def test_evidence_without_a_wavelength_is_reported(tmp_path, capsys):
    """Implies we know the readout was optical and merely lost the number."""
    m = _mod_manifest(tmp_path, {
        "modality_id": "mod:x",
        "wavelength_evidence": {"evidence_class": "INFERRED_NOT_OBSERVED", "basis": "b"},
    })
    assert vpm.check_wavelength_evidence_across([m]) is False
    assert "declares no wavelength" in capsys.readouterr().out


def test_no_declared_wavelengths_does_not_pass_vacuously(tmp_path, capsys):
    m = _mod_manifest(tmp_path, {"modality_id": "mod:x"})
    assert vpm.check_wavelength_evidence_across([m]) is False
    assert "NOTHING CHECKED" in capsys.readouterr().out


def test_fully_declared_wavelength_passes(tmp_path):
    m = _mod_manifest(tmp_path, {
        "modality_id": "mod:x", "wavelength_nm": 740.0,
        "wavelength_evidence": {
            "evidence_class": "RECORDED_BY_INSTRUMENT",
            "basis": "Biolog export has an explicit Wavelength column",
        },
    })
    assert vpm.check_wavelength_evidence_across([m]) is True


# --------------------------------------------------------------------------
# verify_provenance_manifest: gap references resolved across manifests
# --------------------------------------------------------------------------

def _manifest(tmp_path: Path, name: str, doc: dict) -> Path:
    import yaml

    p = tmp_path / name
    p.write_text(yaml.safe_dump(doc))
    return p


def test_dangling_activity_input_is_reported(tmp_path, capsys):
    """The 2026-07-29 case, and it cost a replay rather than raising.

    A newly-registered activity named `ent:r2_48well_validation` in its `used` list; the
    real id is `ent:r2_48well_validation_table`. Nothing complained. The dangling input
    dropped the activity out of the deterministic closure, so the replay harness never
    ran it, and the manifest reported "95% of replayable" — true, and indistinguishable
    from a rounding artifact.
    """
    m = _manifest(tmp_path, "round1_manifest.yaml", {
        "entities": [{"entity_id": "ent:real"}],
        "activities": [{"activity_id": "act:a", "used": ["ent:ghost"],
                        "generated": ["ent:real"]}],
    })
    assert vpm.check_activity_references_across([m]) is False
    assert "ent:ghost" in capsys.readouterr().out


def test_dangling_replay_expected_output_is_reported(tmp_path, capsys):
    """A replay claiming to produce something that does not exist cannot be compared."""
    m = _manifest(tmp_path, "round1_manifest.yaml", {
        "entities": [{"entity_id": "ent:real"}],
        "activities": [{"activity_id": "act:a", "used": ["ent:real"],
                        "replay": {"expected_outputs": ["ent:absent"]}}],
    })
    assert vpm.check_activity_references_across([m]) is False
    assert "expected_outputs" in capsys.readouterr().out


def test_activity_lineage_resolving_into_a_sibling_manifest_passes(tmp_path):
    """Round-2 activities legitimately consume round-1 entities."""
    m1 = _manifest(tmp_path, "round1_manifest.yaml",
                   {"entities": [{"entity_id": "ent:r1"}], "activities": []})
    m2 = _manifest(tmp_path, "round2_manifest.yaml", {
        "entities": [], "activities": [{"activity_id": "act:b", "used": ["ent:r1"]}],
    })
    assert vpm.check_activity_references_across([m1, m2]) is True


def test_no_activity_lineage_does_not_pass_vacuously(tmp_path, capsys):
    m = _manifest(tmp_path, "round1_manifest.yaml",
                  {"entities": [], "activities": [{"activity_id": "act:a"}]})
    assert vpm.check_activity_references_across([m]) is False
    assert "NOTHING CHECKED" in capsys.readouterr().out


def test_gap_reference_to_a_nonexistent_id_is_reported(tmp_path, capsys):
    """The real case: two gaps cited an entity and an activity that never existed."""
    m = _manifest(tmp_path, "round1_manifest.yaml", {
        "entities": [{"entity_id": "ent:real"}],
        "activities": [{"activity_id": "act:real"}],
        "gaps": [{"gap_id": "gap:x", "affected_entities": ["ent:ghost"]}],
    })
    assert vpm.check_gap_references_across([m]) is False
    assert "ent:ghost" in capsys.readouterr().out


def test_gap_reference_into_a_sibling_manifest_resolves(tmp_path):
    """Gaps are shared across rounds; a round-2 gap may name a round-1 entity."""
    m1 = _manifest(tmp_path, "round1_manifest.yaml",
                   {"entities": [{"entity_id": "ent:r1"}], "activities": [], "gaps": []})
    m2 = _manifest(tmp_path, "round2_manifest.yaml", {
        "entities": [], "activities": [],
        "gaps": [{"gap_id": "gap:shared", "affected_entities": ["ent:r1"]}],
    })
    assert vpm.check_gap_references_across([m1, m2]) is True


# --------------------------------------------------------------------------
# publish_gdoc: guards on a destructive remote operation
# --------------------------------------------------------------------------

pytest.importorskip("googleapiclient", reason="Google API client not installed")
sys.path.insert(0, str(REPO_ROOT / "scripts" / "gdoc"))
import publish_gdoc as pg  # noqa: E402


def _api_doc(content: list, tabs: list | None = None) -> dict:
    """A minimal Docs-API response. `tabs` mimics includeTabsContent=True."""
    if tabs is not None:
        return {"title": "t", "tabs": tabs}
    return {"title": "t", "body": {"content": content}}


def test_body_is_read_from_the_tabs_shape_too():
    """Regression: with includeTabsContent=True the body moves under tabs[0].

    Reading the old location returned an EMPTY body, which would have written an empty
    backup, skipped the delete (end_index 1), and PREPENDED the new text to content
    that was never removed — a silent half-publish reporting success.
    """
    para = {"paragraph": {"elements": [{"textRun": {"content": "hello\n"}}]},
            "startIndex": 1, "endIndex": 7}
    tabbed = _api_doc([], tabs=[{"documentTab": {"body": {"content": [para]}}}])
    assert pg.body_text(tabbed) == "hello\n"
    assert pg.body_end_index(tabbed) == 7


def test_leading_section_break_is_not_treated_as_content_loss():
    """Every Google Doc opens with one; flagging it would refuse every publish."""
    doc = _api_doc([{"sectionBreak": {}}, {"paragraph": {"elements": []}}])
    assert pg.unbackupable_content(doc) == []


def test_table_is_treated_as_content_loss():
    """A plain-text backup cannot hold it, and the body-wide delete would destroy it."""
    doc = _api_doc([{"sectionBreak": {}}, {"table": {}}])
    assert "table" in pg.unbackupable_content(doc)


def test_inline_image_is_treated_as_content_loss():
    doc = _api_doc([
        {"sectionBreak": {}},
        {"paragraph": {"elements": [{"inlineObjectElement": {"inlineObjectId": "x"}}]}},
    ])
    assert "inlineObjectElement" in pg.unbackupable_content(doc)


def test_end_index_of_an_empty_document_is_one():
    """Guards the `end - 1 > 1` branch that suppresses a delete on an empty doc."""
    assert pg.body_end_index(_api_doc([])) == 1


# --------------------------------------------------------------------------
# A record must not contradict the fields beside it
# --------------------------------------------------------------------------


def _self_consistency(manifest: dict, tmp_path):
    """Run check_record_self_consistency over one in-memory manifest."""
    import sys
    import yaml

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import verify_provenance_manifest as v

    p = tmp_path / "m.yaml"
    p.write_text(yaml.safe_dump(manifest, sort_keys=False))
    return v.check_record_self_consistency([p])


def _activity(**kw):
    base = {"activity_id": "act:x", "label": "x", "activity_type": "STATISTICAL_ANALYSIS",
            "determinism": "DETERMINISTIC", "status": "COMPLETED", "description": "plain."}
    base.update(kw)
    return {"manifest_id": "m", "round_id": "R", "activities": [base], "gaps": []}


def test_deterministic_activity_that_records_a_seed_is_a_contradiction(tmp_path):
    """The rule that actually catches the real defect.

    act:r2_nd_within_plate was DETERMINISTIC while seeding scipy.stats.dunnett. The seeding
    was in `parameters` and the replay note, NOT the description — so a description-only
    rule stayed silent when the defect was reintroduced. Nothing needs a seed to be
    deterministic; recording one is the definition of SEEDED_STOCHASTIC.
    """
    m = _activity(replay={"command": "x", "random_seeds": [{"name": "mc_integration",
                                                            "value": 1}]})
    assert _self_consistency(m, tmp_path) is False


def test_seeded_class_with_a_seed_is_fine(tmp_path):
    m = _activity(determinism="SEEDED_STOCHASTIC",
                  replay={"command": "x", "random_seeds": [{"name": "mc", "value": 1}]})
    assert _self_consistency(m, tmp_path) is True


def test_prose_asserting_determinism_against_a_stochastic_class(tmp_path):
    """act:r2_metric_sensitivity kept 'Deterministic despite containing Monte-Carlo work'."""
    m = _activity(determinism="SEEDED_STOCHASTIC",
                  description="Deterministic despite containing Monte-Carlo work.",
                  replay={"command": "x", "random_seeds": [{"name": "mc", "value": 1}]})
    assert _self_consistency(m, tmp_path) is False


def test_a_labelled_correction_is_not_a_contradiction(tmp_path):
    """These records narrate their own corrections; that must not trip the gate."""
    m = _activity(determinism="SEEDED_STOCHASTIC",
                  description="SEEDED_STOCHASTIC, corrected 2026-07-31 — this said "
                              "'Deterministic despite containing Monte-Carlo work'.",
                  replay={"command": "x", "random_seeds": [{"name": "mc", "value": 1}]})
    assert _self_consistency(m, tmp_path) is True


def _gate_with_round1_growth_inferred(monkeypatch):
    """Give the gate the declaration as of 2026-12-11: round 1's 660 nm attested, 600 nm inferred.

    Only the registry the gate loads is replaced; the gate's own reading of it runs.
    """
    import copy
    import sys

    from microgrowagents.provenance import modality

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import verify_provenance_manifest as v

    records = copy.deepcopy(modality.manifest_records())
    growth = next(r for r in records if r["modality_id"] == "mod:r1_od600")
    growth["wavelength_evidence"]["evidence_class"] = "INFERRED_NOT_OBSERVED"
    revised = modality.registry_from_records(records)
    monkeypatch.setattr(modality, "load_registry", lambda path=None: revised)
    assert v._round1_wavelengths_beyond_inference() == {660}
    return v


def test_asserting_a_round1_wavelength_was_observed(tmp_path, monkeypatch):
    """A round-1 wavelength the registry holds as an inference must not be called observed.

    The tracked registry has no inferred round-1 wavelength since the operator attested
    600 nm on 2026-12-14 (#2234), so the gate is given a copy of the declaration in the
    state of 2026-12-11: 660 nm attested, 600 nm inferred. The gate's own reading of the
    registry runs, so its filter on the evidence class is still exercised.
    """
    _gate_with_round1_growth_inferred(monkeypatch)
    m = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN",
        "description": "Round-1 growth is genuine OD600 at 600 nm, so the axes differ.",
    }]}
    assert _self_consistency(m, tmp_path) is False


def test_round1_600nm_is_attested_so_saying_so_is_not_flagged(tmp_path):
    """#2234: the registry classes round 1's 600 nm ATTESTED_BY_PARTICIPANT since 2026-12-14."""
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import verify_provenance_manifest as v

    assert v._round1_wavelengths_beyond_inference() == {600, 660}
    # The same form as the 660 nm case above: a statement that the operator confirmed it.
    # Whether "genuine" or "true" should need an instrument record is a separate question.
    m = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN",
        "description": "The operator confirmed 600 nm for the round-1 growth reads.",
    }]}
    assert _self_consistency(m, tmp_path) is True


def _gap_manifest(description: str, modalities: list[dict] | None = None) -> dict:
    manifest = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN", "description": description,
    }]}
    if modalities is not None:
        manifest["measurement_modalities"] = modalities
    return manifest


def _round1_growth_record(evidence_class: str) -> dict:
    """A manifest's own declaration of round 1's growth wavelength."""
    return {
        "modality_id": "mod:r1_od600", "measurement_type": "OD600",
        "quantity": "cell_density", "contexts": ["round1_growth"], "wavelength_nm": 600.0,
        "wavelength_evidence": {"evidence_class": evidence_class, "basis": "fixture"},
    }


def _self_consistency_of(manifests: list[dict], tmp_path):
    """Run check_record_self_consistency over several in-memory manifests at once."""
    import sys
    import yaml

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import verify_provenance_manifest as v

    paths = []
    for index, manifest in enumerate(manifests):
        path = tmp_path / f"m{index}.yaml"
        path.write_text(yaml.safe_dump(manifest, sort_keys=False))
        paths.append(path)
    return v.check_record_self_consistency(paths)


def test_the_gate_does_not_judge_which_measurement_a_wavelength_is_for(tmp_path):
    """The prose check judges the number alone; the measurement is stated as a field.

    The registry gives round 1's 600 nm to growth, and this sentence gives it to the
    arsenazo read. Reading the measurement from the sentence was tried and withdrawn
    (#2247): it failed true statements, and this gate blocks the default test run. A gap
    states the claim in `wavelength_claims` instead, and
    tests/test_gap_wavelength_claims_2242.py covers that check (#2242).
    """
    wrong_measurement = "The operator confirmed 600 nm for the round-1 arsenazo reads."
    assert _self_consistency(_gap_manifest(wrong_measurement), tmp_path) is True


def test_a_manifest_is_judged_by_its_own_modality_records(tmp_path):
    """The supplied manifests' declarations decide, not the checkout's registry (#2243).

    The tracked registry attests round 1's 600 nm since #2234. An older manifest that
    declares it inferred, with prose claiming a confirmation, contradicts itself and must
    fail from any checkout.
    """
    claim = "The operator confirmed 600 nm for the round-1 growth reads."
    old = _gap_manifest(claim, [_round1_growth_record("INFERRED_NOT_OBSERVED")])
    assert _self_consistency(old, tmp_path) is False


def test_a_manifest_declaring_an_attestation_passes_whatever_the_checkout_says(tmp_path, monkeypatch):
    """The other direction of #2243: the manifest's attested class is what its prose is held to."""
    _gate_with_round1_growth_inferred(monkeypatch)
    claim = "The operator confirmed 600 nm for the round-1 growth reads."
    new = _gap_manifest(claim, [_round1_growth_record("ATTESTED_BY_PARTICIPANT")])
    assert _self_consistency(new, tmp_path) is True


@pytest.mark.parametrize(
    ("evidence_class", "consistent"),
    [("INFERRED_NOT_OBSERVED", False), ("ATTESTED_BY_PARTICIPANT", True)],
)
def test_round1_declarations_are_pooled_across_the_supplied_manifests(tmp_path, evidence_class, consistent):
    """Round 2's gaps speak of round 1's wavelengths; the declaration sits in round 1's manifest."""
    round1 = {"manifest_id": "r1", "round_id": "R1", "activities": [], "gaps": [],
              "measurement_modalities": [_round1_growth_record(evidence_class)]}
    round2 = _gap_manifest("The operator confirmed 600 nm for the round-1 growth reads.", [])
    assert _self_consistency_of([round1, round2], tmp_path) is consistent
    assert _self_consistency_of([round2, round1], tmp_path) is consistent


def _round1_nd_record(evidence_class: str) -> dict:
    return {
        "modality_id": "mod:r1_nd", "measurement_type": "Nd_uM",
        "quantity": "nd_remaining", "contexts": ["round1_nd"], "wavelength_nm": 660.0,
        "wavelength_evidence": {"evidence_class": evidence_class, "basis": "fixture"},
    }


def test_one_manifests_attestation_does_not_excuse_anothers_prose(tmp_path):
    """Each manifest is held to its own round-1 records when it has any (#2248)."""
    claim = "The operator confirmed 600 nm for the round-1 growth reads."
    archived = _gap_manifest(claim, [_round1_growth_record("INFERRED_NOT_OBSERVED")])
    current = _gap_manifest(claim, [_round1_growth_record("ATTESTED_BY_PARTICIPANT")])
    assert _self_consistency_of([current], tmp_path) is True
    assert _self_consistency_of([archived, current], tmp_path) is False
    assert _self_consistency_of([current, archived], tmp_path) is False


def test_a_wavelength_the_manifest_does_not_declare_falls_back_alone(tmp_path):
    """Declaring one of round 1's modalities must not switch the registry off for the other (#2248)."""
    claim = "The operator confirmed 660 nm for the round-1 arsenazo reads."
    growth_only = _gap_manifest(claim, [_round1_growth_record("ATTESTED_BY_PARTICIPANT")])
    assert _self_consistency(growth_only, tmp_path) is True
    declared_inferred = _gap_manifest(claim, [_round1_nd_record("INFERRED_NOT_OBSERVED")])
    assert _self_consistency(declared_inferred, tmp_path) is False


def test_conflicting_declarations_elsewhere_do_not_support_a_claim(tmp_path):
    """A manifest with no round-1 record is held to the others; one inferred copy is enough to refuse."""
    claim = _gap_manifest("The operator confirmed 600 nm for the round-1 growth reads.", [])
    inferred = {"manifest_id": "a", "round_id": "R1", "activities": [], "gaps": [],
                "measurement_modalities": [_round1_growth_record("INFERRED_NOT_OBSERVED")]}
    attested = {"manifest_id": "b", "round_id": "R1", "activities": [], "gaps": [],
                "measurement_modalities": [_round1_growth_record("ATTESTED_BY_PARTICIPANT")]}
    assert _self_consistency_of([claim, attested], tmp_path) is True
    assert _self_consistency_of([claim, attested, inferred], tmp_path) is False


def test_round1_660nm_is_attested_so_saying_so_is_not_flagged(tmp_path):
    """#2108: since #2075 the registry classes round 1's 660 nm ATTESTED_BY_PARTICIPANT."""
    m = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN",
        "description": "The operator confirmed 660 nm for the round-1 arsenazo reads.",
    }]}
    assert _self_consistency(m, tmp_path) is True


def test_a_round1_wavelength_the_registry_does_not_record_is_flagged(tmp_path):
    """#2108: consulting the registry must not let an unrecorded round-1 wavelength through."""
    m = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN",
        "description": "Round-1 growth was a true 740 nm read.",
    }]}
    assert _self_consistency(m, tmp_path) is False


def test_round2_600nm_is_attested_not_inferred_so_is_not_flagged(tmp_path, monkeypatch):
    """Round 2's 600 nm is ATTESTED_BY_PARTICIPANT — weaker than instrument, not inferred.

    A rule keyed on the wavelength NUMBER alone would flag the wrong round. Since #2234
    both rounds' 600 nm are attested in the tracked registry, so the gate is given the
    declaration with round 1's inferred: the same claim must then pass for round 2 and
    fail once the prose places it in round 1 (#2240).
    """
    _gate_with_round1_growth_inferred(monkeypatch)

    def gap(description: str) -> dict:
        return {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
            "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
            "status": "OPEN", "description": description,
        }]}

    claim = "The arsenazo plate's own read is a true 600 nm cell-density channel."
    assert _self_consistency(gap(claim), tmp_path) is True
    assert _self_consistency(gap(f"In round 1: {claim}"), tmp_path) is False


@pytest.mark.parametrize(
    "description",
    [
        "The operator confirmed 600 nm for the round-1 growth reads. "
        "Round-1 growth was also a true 740 nm read.",
        "Round-1 growth was a true 740 nm read. "
        "The operator confirmed 600 nm for the round-1 growth reads.",
    ],
    ids=["supported-first", "unsupported-first"],
)
def test_every_wavelength_assertion_in_a_gap_is_checked(tmp_path, description):
    """A supported assertion must not hide an unsupported one beside it (#2241)."""
    m = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": [{
        "gap_id": "gap:x", "gap_type": "MISSING_PARAMETER", "severity": "MINOR",
        "status": "OPEN", "description": description,
    }]}
    assert _self_consistency(m, tmp_path) is False


def test_an_empty_manifest_is_not_a_pass(tmp_path):
    m = {"manifest_id": "m", "round_id": "R", "activities": [], "gaps": []}
    assert _self_consistency(m, tmp_path) is False


def test_fenced_code_blocks_are_not_scanned(tmp_path):
    """#345: a transcript is not a claim.

    Pasting real verifier output into a fenced block previously failed the gate —
    and such output genuinely contains matching text ("25/25 replay
    specifications verified").
    """
    path = _doc(tmp_path, (
        "Run the verifier:\n"
        "```\n"
        "25/25 replay specifications verified.\n"
        "No replay has been executed on plate 9.\n"
        "```\n"
        "Prose after the fence is checked again: 18 of 19 replay steps execute.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25/25" in p for p in problems), problems
    assert not any("denial" in p for p in problems), problems
    assert any("18 of 19" in p for p in problems), "scanning must resume after the fence"


def test_multiline_strikethrough_spans_are_superseded(tmp_path):
    """#345: MANUSCRIPT_REVISIONS already strikes whole paragraphs across lines."""
    path = _doc(tmp_path, (
        "~~This whole block is superseded:\n"
        "it claimed 18 of 19 replay steps execute,\n"
        "which went stale twice.~~ Current: dated 25 of 25 VERIFIED as of 2026-07-29.\n"
        "And a live bare claim after the span: 15 of 15 replay specs verified.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("18 of 19" in p for p in problems), problems
    assert any("15 of 15" in p for p in problems), "scanning must resume after the span closes"


def test_unclosed_strikethrough_does_not_swallow_the_document(tmp_path):
    """A lone ~~ opener must not turn the rest of the file invisible silently."""
    path = _doc(tmp_path, (
        "An unbalanced ~~ marker here.\n"
        "Later, a live bare claim: 15 of 15 replay specs verified.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), problems


def test_marker_line_closing_a_span_does_not_invert_state(tmp_path):
    """The real-document bug found while building #345: span tracking must be
    independent of the historical-marker skip.

    MANUSCRIPT_REVISIONS L512-514: a multi-line span's CLOSING line contains a
    marker word ('CORRECTED 20..'). Skipping that line before updating span
    state inverted the parity for the rest of the document — silently
    unscanning ~900 lines and false-flagging the first count after them.
    """
    path = _doc(tmp_path, (
        "~~a struck paragraph opens here\n"
        "and closes on a line with a marker: CORRECTED 2026-07-27.~~ live tail\n"
        "a live bare claim: 15 of 15 replay specs verified.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), problems
    assert len(problems) == 1, problems


def test_an_unbalanced_fence_fails_loud_instead_of_unscanning_the_tail(tmp_path):
    """#359: one stray ``` must not quietly turn the rest of the document into
    a transcript — that is the silent-unscan class this gate exists to prevent."""
    path = _doc(tmp_path, (
        "``` is how a stray prose line can open a fence by accident.\n"
        "a live bare claim: 15 of 15 replay specs verified.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("unbalanced" in p.lower() and "fence" in p.lower() for p in problems), problems
    assert any("```" in p for p in problems), "the message must name the marker run (#365)"


def test_blockquoted_fences_are_fences(tmp_path):
    """#359: PROVENANCE_MANIFEST.md quotes tool output inside `> ``` ` blocks —
    the shape the document actually uses must be exempt like any transcript."""
    path = _doc(tmp_path, (
        "> ```bash\n"
        "> 25/25 replay specifications verified.\n"
        "> ```\n"
        "prose after: 18 of 19 replay steps execute.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25/25" in p for p in problems), problems
    assert any("18 of 19" in p for p in problems), "scanning must resume after the block"


def test_space_blanking_does_not_fabricate_a_claim_across_a_span(tmp_path):
    """#360: deleting (rather than blanking) struck text merges tokens — here it
    would fabricate '25 of 25', a claim the rendered text never contains."""
    path = _doc(tmp_path, "The replay stood at 2~~old~~5 of 25 replays.\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25 of 25" in p for p in problems), problems
    assert any("5 of 25" in p for p in problems), problems


def test_space_blanking_does_not_hide_a_claim_beside_a_span(tmp_path):
    """#360: the other direction — deletion would glue '24 of 24' to 'replays'
    and the \\s+ in the pattern would MISS a claim the rendered text contains.

    Rewritten with #422: the original shape, '24~~ (stale)~~replays', is NOT
    struck in GFM (the opener is followed by a space — not left-flanking;
    markdown-it renders it literal), so its rendered text never contained the
    claim either. This shape IS struck by the oracle, and blanking-not-deletion
    is what keeps the adjacent claim intact."""
    path = _doc(tmp_path, "We saw 24 of 24~~stale~~ replays here.\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("24 of 24" in p for p in problems), problems


def test_opener_lines_live_half_is_checked(tmp_path):
    """#360: blanking must start AT the opener, not at the start of its line."""
    path = _doc(tmp_path, (
        "live claim 15 of 15 replay specs verified ~~struck from here\n"
        "to here~~ and live tail.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), problems


def test_span_pairing_does_not_cross_a_paragraph_break(tmp_path):
    """#361: GFM strikethrough cannot span a blank line — a stray early marker
    must be literal, not an opener that swallows a paragraph or mis-pairs
    every later span in the document."""
    swallowed = _doc(tmp_path, (
        "To fence, write ~~ here.\n"
        "\n"
        "a live bare claim: 15 of 15 replay specs verified.\n"
        "\n"
        "~~a genuinely struck span~~ and prose.\n"
    ))
    problems = vpm.check_narrative_doc(swallowed, COMPUTED)
    assert any("15 of 15" in p for p in problems), problems

    offset = _doc(tmp_path, (
        "A stray marker ~~ in prose.\n"
        "\n"
        "| ~~stood at 18/19 verified~~ and current text |\n"
    ))
    problems = vpm.check_narrative_doc(offset, COMPUTED)
    assert not any("18/19" in p for p in problems), (
        f"a struck claim was falsely flagged via marker mis-pairing: {problems}"
    )


def test_indented_fence_markers_do_not_toggle(tmp_path):
    """#364(a): CommonMark treats a 4-space-indented ``` as literal code, not a
    fence — a pair of indented markers must not silently unscan the prose
    between them."""
    path = _doc(tmp_path, (
        "    ```\n"
        "a live bare claim: 15 of 15 replays verified.\n"
        "    ```\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), (
        f"indented markers silently fenced the claim: {problems}"
    )


def test_blockquote_end_closes_its_fence(tmp_path):
    """#364(b): GFM closes a fence at the end of its containing blockquote.
    Two blockquotes each holding an unclosed fence used to BALANCE each other,
    silently unscanning the prose between them — the strongest counterexample
    to the never-silent guarantee."""
    path = _doc(tmp_path, (
        "> ```\n"
        "> transcript one\n"
        "\n"
        "live claim between: 15 of 15 replays verified.\n"
        "\n"
        "> ```\n"
        "> transcript two\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), (
        f"the prose between the blockquotes went unscanned: {problems}"
    )
    assert not any("unbalanced" in p.lower() for p in problems), (
        f"a blockquote-contained fence closes at the blockquote's end in GFM — "
        f"reporting it unbalanced is a false failure: {problems}"
    )


def test_strikethrough_does_not_pair_across_table_cells(tmp_path):
    """#364(c)/#346(a): `| 24 of 24 ~~foo | bar~~ replays |` — the markers land
    in different cells and never pair in GFM's render, so blanking across the
    `|` manufactured a '24 of 24 replays' claim the rendered table never
    contains."""
    path = _doc(tmp_path, "| 24 of 24 ~~foo | bar~~ replays |\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("24" in p for p in problems), (
        f"cross-cell blanking manufactured a claim: {problems}"
    )


def test_backtick_opener_with_backtick_in_info_string_is_not_a_fence(tmp_path):
    """#364(d): GFM — a backtick fence's info string may not contain a
    backtick; such a line is a paragraph. One used to be a loud false
    unbalanced-fence failure (a pair, a silent unscan)."""
    path = _doc(tmp_path, (
        "```py`thon\n"
        "a live bare claim: 15 of 15 replays verified.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), (
        f"the claim after the non-fence went unscanned: {problems}"
    )
    assert not any("unbalanced" in p.lower() for p in problems), (
        f"a non-fence line must not report an unbalanced fence: {problems}"
    )


def test_deeper_blockquote_marker_is_fence_content_not_a_closer(tmp_path):
    """#422/H: '> > ```' inside a '> ```' fence is CONTENT in GFM — accepting
    it as a closer re-opened on the real closer and silently unscanned the
    tail (worse than main's loud failure on the same shape)."""
    path = _doc(tmp_path, (
        "> ```\n"
        "> transcript\n"
        "> > ```\n"
        "> ```\n"
        "live claim after: 15 of 15 replays verified.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), (
        f"the tail after the real closer went unscanned: {problems}"
    )
    assert not any("unbalanced" in p.lower() for p in problems), problems


def test_rejected_pair_parity_does_not_blank_live_text(tmp_path):
    """#422/M: rejecting a crossed pair advanced parity onto the rejected
    CLOSER-shaped marker, which then 'opened' to the next real opener and
    blanked the live text between two spans. In a rendered table the markers
    sit in different cells; '15 of 15 replays' must stay scanned."""
    path = _doc(tmp_path, "| ~~x | y~~ 15 of 15 replays live ~~struck~~ |\n")
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert any("15 of 15" in p for p in problems), (
        f"live text between spans was silently blanked: {problems}"
    )


def test_redating_a_claim_via_strikethrough_passes(tmp_path):
    """#346: the natural way to re-date — strike the old date, write the new one.

    Blanking turns 'as ~~of 2026-07-28~~ of 2026-07-29' into 'as    of
    2026-07-29'; the dating tokens must survive the stretched whitespace.
    (The sibling case — striking a QUOTE opener — is deliberately still
    flagged, on this repo's own convention that struck text is superseded and
    no longer does quoting work. NOT on rendering grounds: GFM renders struck
    text visibly inside <del>, so the quote character is still on screen —
    the review corrected an earlier rationale that claimed otherwise, #364.)
    """
    path = _doc(tmp_path, "stood at 24 of 24 VERIFIED as ~~of 2026-07-28~~ of 2026-07-29.\n")
    assert vpm.check_narrative_doc(path, COMPUTED) == []


def test_tilde_fences_are_fences(tmp_path):
    """#359: ~~~ is a valid GFM fence introducer — and previously leaked one
    ~~ marker per line into strike pairing, corrupting parity.

    The BLANK LINE inside the fence is what makes this fixture discriminating
    (#365): without it, the leaked markers pair across the fence lines and
    blank the same region, so the test stayed green with tilde support deleted
    — the #363 review proved it by mutation. With the blank line, the
    no-pairing-across-paragraph-breaks rule (#361) defeats the leak, and only
    genuine fence support hides the transcript.
    """
    path = _doc(tmp_path, (
        "~~~text\n"
        "25/25 replay specifications verified.\n"
        "\n"
        "more transcript output\n"
        "~~~\n"
        "prose after: 18 of 19 replay steps execute.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25/25" in p for p in problems), problems
    assert any("18 of 19" in p for p in problems), "scanning must resume after the fence"


def test_documenting_a_fence_inside_a_longer_fence(tmp_path):
    """#359: GFM closes a fence only with a run at least as long, of the same
    character — the standard way to SHOW a ``` is to wrap it in ````."""
    path = _doc(tmp_path, (
        "````\n"
        "```\n"
        "25/25 replay specifications verified.\n"
        "````\n"
        "prose after: 18 of 19 replay steps execute.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25/25" in p for p in problems), problems
    assert any("18 of 19" in p for p in problems), problems


def test_fence_types_do_not_close_each_other(tmp_path):
    path = _doc(tmp_path, (
        "```\n"
        "~~~\n"
        "25/25 replay specifications verified.\n"
        "```\n"
        "prose after: 18 of 19 replay steps execute.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25/25" in p for p in problems), problems
    assert any("18 of 19" in p for p in problems), problems


def test_a_closer_with_trailing_text_is_content_not_a_closer(tmp_path):
    """GFM: an opener may carry an info string (```python); a closer may not."""
    path = _doc(tmp_path, (
        "```python\n"
        "print('``` fake closer with trailing text')\n"
        "``` not-a-closer\n"
        "25/25 replay specifications verified.\n"
        "```\n"
        "after: 18 of 19 replay steps execute.\n"
    ))
    problems = vpm.check_narrative_doc(path, COMPUTED)
    assert not any("25/25" in p for p in problems), problems
    assert any("18 of 19" in p for p in problems), problems


def test_single_manifest_call_auto_includes_the_sibling(tmp_path):
    """#86: check_gap_references_across is documented as runnable on a single
    manifest, but a lone round-2 call reported every legitimate cross-round
    reference as a ghost. Sibling round manifests sitting in the same
    directory are now auto-included, so the single-manifest invocation
    resolves what the full invocation resolves."""
    _manifest(tmp_path, "round1_manifest.yaml",
              {"entities": [{"entity_id": "ent:r1"}], "activities": [], "gaps": []})
    m2 = _manifest(tmp_path, "round2_manifest.yaml", {
        "entities": [], "activities": [],
        "gaps": [{"gap_id": "gap:shared", "affected_entities": ["ent:r1"]}],
    })
    assert vpm.check_gap_references_across([m2]) is True


# ---------------------------------------------------------------------------
# #1794: a NOT_RELEASED file that a reader has regenerated
# ---------------------------------------------------------------------------


def test_a_differing_regenerated_file_does_not_fail_the_verifier(tmp_path, monkeypatch, capsys):
    """End to end through the script's own decision."""
    import hashlib

    import yaml

    data = b"regenerated\n"
    sha = hashlib.sha256(data).hexdigest()
    manifest = {
        "manifest_id": "m:test",
        "round": {"round_number": 2},
        "entities": [
            {"entity_id": "ent:kept", "path": "data/kept.csv", "availability": "IN_REPO",
             "sha256": sha},
            {"entity_id": "ent:regen", "path": "outputs/a/table.tsv",
             "availability": "NOT_RELEASED", "sha256": sha},
        ],
        "activities": [
            {"activity_id": "act:make", "determinism": "TOLERANCE_REPRODUCIBLE",
             "generated": ["ent:regen"],
             "replay": {"command": "make table", "environment_ref": "env:test",
                        "tolerance": "1e-6", "verification_status": "NOT_ATTEMPTED"}},
        ],
        "environments": [{"environment_id": "env:test"}],
    }
    path = tmp_path / "manifest.yaml"
    for relative, content in (("data/kept.csv", data), ("outputs/a/table.tsv", b"other\n")):
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_bytes(content)
    monkeypatch.setattr(vpm, "REPO_ROOT", tmp_path)
    manifest["reproducibility"] = vpm.summarize_reproducibility(manifest)
    path.write_text(yaml.safe_dump(manifest, sort_keys=False))
    assert vpm.verify(path, show_plan=False) is True
    printed = capsys.readouterr().out
    assert "REGENERATED_DIFFERS ent:regen" in printed and "RESULT: PASS" in printed
    (tmp_path / "outputs/a/table.tsv").write_bytes(data)
    assert vpm.verify(path, show_plan=False) is True
    assert "[INFO] REGENERATED_MATCH ent:regen" in capsys.readouterr().out
    (tmp_path / "data/kept.csv").write_bytes(b"changed\n")
    assert vpm.verify(path, show_plan=False) is False, "a released file still fails"


def test_a_regenerated_file_beside_an_absent_released_one_passes_as_never_built(
    tmp_path, monkeypatch, capsys
):
    """The sibling case through the script: only released files decide what was lost."""
    import hashlib

    import yaml

    data = b"regenerated\n"
    sha = hashlib.sha256(data).hexdigest()
    manifest = {
        "manifest_id": "m:test",
        "round": {"round_number": 2},
        "entities": [
            {"entity_id": "ent:member", "path": "outputs/art/metrics.csv",
             "availability": "IN_REPO", "sha256": sha},
            {"entity_id": "ent:regen", "path": "outputs/a/table.tsv",
             "availability": "NOT_RELEASED", "sha256": sha},
        ],
        "activities": [],
    }
    (tmp_path / "outputs/a").mkdir(parents=True)
    (tmp_path / "outputs/a/table.tsv").write_bytes(data)
    monkeypatch.setattr(vpm, "REPO_ROOT", tmp_path)
    manifest["reproducibility"] = vpm.summarize_reproducibility(manifest)
    path = tmp_path / "manifest.yaml"
    path.write_text(yaml.safe_dump(manifest, sort_keys=False))
    assert vpm.verify(path, show_plan=False) is True
    printed = capsys.readouterr().out
    assert "every checksummed entity this manifest expects under 'outputs/' is absent" in printed
    assert "[INFO] REGENERATED_MATCH ent:regen" in printed
