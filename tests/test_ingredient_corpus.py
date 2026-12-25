"""Version selection and evidence admission must precede concentration prediction."""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
from pathlib import Path

import pytest

from microgrowagents.corpus import (
    CorpusError,
    CorpusSelection,
    EvidenceExcluded,
    build_bundle,
    build_overlay,
    elemental_mg_l_to_um,
    salt_stock_to_um,
    validate_claim,
    validate_ledger,
)
from microgrowagents.failures import DegradedOperationError, capture_degraded_operations


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "provenance/corpus/ingredient_properties/2026-09-17.1"


def selection() -> CorpusSelection:
    manifest = json.loads((BUNDLE / "manifest.json").read_text())
    return CorpusSelection(BUNDLE, manifest["version"], manifest["ledger_sha256"])


def test_full_historical_accounting_and_values() -> None:
    corpus = selection().load()
    rows = corpus.rows
    assert [row["row_id"] for row in rows] == list(range(1, 404))
    assert sum(row["original"]["legacy_label"] == "NO_INGREDIENT" for row in rows) == 184
    assert sum(row["original"]["legacy_label"] == "SUPPORTED" for row in rows) == 71
    assert all(
        row["original"]["full_value"].startswith(row["original"]["value"].rstrip("…"))
        for row in rows
    )
    assert all(row["disposition"] and row["reviewed_at"] for row in rows)
    assert corpus.historical_bytes() == (BUNDLE / "historical.csv").read_bytes()
    assert hashlib.sha256(corpus.historical_bytes()).hexdigest() == (
        "67e0fe413ac879005eb878f49879e54b1673ec8299dba729bb3bed184918804e"
    )


def test_generation_is_deterministic_and_pinned() -> None:
    corpus = selection().load()
    first = build_overlay(corpus)
    assert first == build_overlay(corpus)
    assert first == (BUNDLE / "overlay.json").read_bytes()
    assert json.loads(first)["provenance"] == corpus.provenance
    assert build_bundle(BUNDLE, check=True) == build_bundle(BUNDLE, check=True)


def test_every_claim_matches_the_archived_csv_cell() -> None:
    corpus = selection().load()
    table = {
        r["Component"]: r for r in csv.DictReader(io.StringIO(corpus.historical_bytes().decode()))
    }
    for row in corpus.rows:
        original = row["original"]
        assert table[original["ingredient"]][original["property"]] == original["full_value"]


def test_historical_loader_replays_pinned_bytes_without_curated_changes(tmp_path: Path) -> None:
    from microgrowagents.database.loader import DataLoader
    from microgrowagents.database.schema import create_schema

    corpus = selection().load()
    source = tmp_path / "mp_medium_ingredient_properties.csv"
    source.write_bytes(corpus.historical_bytes())
    loader = DataLoader(tmp_path / "historical.duckdb")
    try:
        create_schema(loader.conn)
        loader._load_mp_medium_template(tmp_path)
        bounds = loader.conn.execute(
            "SELECT concentration_low, concentration_high FROM ingredient_effects "
            "WHERE ingredient_id = 'CHEBI:39033'"
        ).fetchone()
        assert bounds == (10.0, 100.0)
        with pytest.raises(EvidenceExcluded):
            corpus.require(3, use="constraint", scope={})
        assert source.read_bytes() == corpus.historical_bytes()
    finally:
        loader.conn.close()


def test_original_sources_and_replacement_relationships_are_not_lost() -> None:
    ledger = json.loads((BUNDLE / "ledger.json").read_bytes())
    assert len({r["original"]["doi"] for r in ledger["rows"]}) == 192
    links = [
        r["prior_audit"]["replacement_doi"].lower()
        for r in ledger["rows"]
        if r["prior_audit"]["replacement_doi"]
    ]
    assert len(links) == 45
    assert len(set(links)) == 28
    assert [f["sha256"] for f in ledger["frozen_inputs"]] == [
        "c422cff1cd717394b4b9b48ffe601ddae0c724674ae7ec17f08031af1e3cb0b8",
        "67e0fe413ac879005eb878f49879e54b1673ec8299dba729bb3bed184918804e",
        "4d0470c88a65c153b8eabca8b09cac3366465f609217efd86b9a8040d6a908f0",
    ]


@pytest.mark.parametrize("defect", ["duplicate", "missing", "artifact_hash", "unaccounted_gap"])
def test_ledger_rejects_broken_lineage(defect: str) -> None:
    ledger = json.loads((BUNDLE / "ledger.json").read_bytes())
    if defect == "duplicate":
        ledger["rows"][1]["row_id"] = 1
    elif defect == "missing":
        ledger["rows"].pop()
    elif defect == "artifact_hash":
        ledger["rows"][278]["claims"][0]["evidence"][0]["artifact_sha256"] = "0" * 64
    else:
        ledger["rows"][285]["evidence_gaps"] = []
    with pytest.raises(CorpusError):
        validate_ledger(ledger)


def test_version_mismatch_with_valid_digest_is_rejected() -> None:
    selected = selection()
    with pytest.raises(CorpusError, match="version"):
        CorpusSelection(BUNDLE, "wrong-version", selected.ledger_sha256).load()


def test_cli_selected_corpus_emits_diagnostics_and_nonzero_status() -> None:
    from click.testing import CliRunner
    from microgrowagents.cli import cli

    selected = selection()
    result = CliRunner().invoke(
        cli,
        [
            "gen-media-conc",
            "Methanol",
            "--mode",
            "ingredients",
            "--format",
            "json",
            "--corpus-directory",
            str(BUNDLE),
            "--corpus-version",
            selected.version,
            "--corpus-sha256",
            selected.ledger_sha256,
        ],
    )
    assert result.exit_code == 1
    document = json.loads(result.stdout)
    assert document["corpus_provenance"]["ledger_sha256"] == selected.ledger_sha256
    assert document["data"][0]["concentration_high"] is None
    assert "excluded" in result.stderr


def test_cli_refuses_partial_selection_before_initializing_legacy_agents() -> None:
    from click.testing import CliRunner
    from microgrowagents.cli import cli

    result = CliRunner().invoke(
        cli, ["gen-media-conc", "Methanol", "--corpus-version", "2026-09-17.1"]
    )
    assert result.exit_code != 0
    assert "directory, version and SHA-256" in result.output


@pytest.mark.parametrize("version,digest", [("missing", "0" * 64), ("2026-09-17.1", "0" * 64)])
def test_bad_selection_never_falls_back(version: str, digest: str) -> None:
    with pytest.raises(CorpusError):
        CorpusSelection(BUNDLE, version, digest).load()


def test_missing_curated_bundle_does_not_read_legacy_csv(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        CorpusSelection(tmp_path / "missing", "2026-09-17.1", "0" * 64).load()


@pytest.mark.parametrize("field,value", [("extent", "metadata"), ("relation", "counterexample")])
def test_metadata_and_counterexamples_cannot_support_adopted_claims(field: str, value: str) -> None:
    claim = copy.deepcopy(selection().load().row(279)["claims"][0])
    claim["evidence"][0][field] = value
    with pytest.raises(CorpusError):
        validate_claim(claim)


def test_legacy_lexical_support_is_not_scientific_support() -> None:
    claim = copy.deepcopy(selection().load().row(279)["claims"][0])
    claim["support"] = "SUPPORTED"
    with pytest.raises(CorpusError):
        validate_claim(claim)


@pytest.mark.parametrize(
    "row_id", [3, 19, 62, 254, 279, 283, 286, 287, 288, 343, 366, 372, 388, 394]
)
def test_excluded_or_descriptive_rows_never_become_constraints(row_id: int) -> None:
    corpus = selection().load()
    with pytest.raises(EvidenceExcluded, match="constraint"):
        corpus.require(row_id, use="constraint", scope={})


@pytest.mark.parametrize(
    "key,value",
    [
        ("element", "La"),
        ("genotype", "wild_type"),
        ("chemical_form", "Nd nitrate"),
        ("endpoint", "toxicity"),
    ],
)
def test_qualified_growth_observation_rejects_scope_transfer(key: str, value: str) -> None:
    corpus = selection().load()
    claim = corpus.row(383)["claims"][0]
    scope = dict(claim["scope"])
    assert corpus.require(383, use="scoped_observation", scope=scope)[0]["id"] == claim["id"]
    scope[key] = value
    with pytest.raises(EvidenceExcluded, match="scope"):
        corpus.require(383, use="scoped_observation", scope=scope)


def test_counterexample_and_replacement_keep_original_citation() -> None:
    corpus = selection().load()
    assert corpus.row(279)["original"]["doi"] == "10.1128/jb.00117-06"
    assert corpus.row(279)["claims"][0]["evidence"][0]["source_id"] != "S134"
    assert any(e["relation"] == "counterexample" for e in corpus.row(401)["review_evidence"])
    assert not corpus.row(401)["claims"]


def test_partial_support_does_not_inherit_original_compound_claim() -> None:
    corpus = selection().load()
    row = corpus.row(283)
    assert "1-10" in row["original"]["full_value"]
    assert row["claims"][0]["property"] == "protein_binding_affinity"
    assert row["evidence_gaps"]


def test_stock_dilution_hydrate_and_elemental_mass_bases() -> None:
    # CoCl2·6H2O: 58.933194 + 2*35.45 + 6*18.01528 = 237.924874 g/mol.
    assert salt_stock_to_um(190, 237.924874, 1, 1000) == pytest.approx(0.798571401155812, rel=1e-12)
    assert salt_stock_to_um(10, 237.924874, 1000, 1000) == pytest.approx(
        42.03007374504273, rel=1e-12
    )
    assert elemental_mg_l_to_um(15.6, 144.242) == pytest.approx(108.15157859707992)
    assert elemental_mg_l_to_um(12.5, 140.90766) == pytest.approx(88.71057826096893)


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_invalid_molar_mass_never_returns_a_default(value: float) -> None:
    with pytest.raises(ValueError):
        elemental_mg_l_to_um(15.6, value)


def test_real_concentration_consumer_reports_exclusion_without_defaults(tmp_path: Path) -> None:
    from microgrowagents.agents.gen_media_conc_agent import GenMediaConcAgent

    agent = GenMediaConcAgent(db_path=tmp_path / "unused.duckdb", corpus_selection=selection())
    with capture_degraded_operations() as failures:
        result = agent.execute("Methanol", mode="ingredients")
    assert result["success"] is False
    assert result["status"] == "excluded"
    assert result["corpus_provenance"] == selection().load().provenance
    assert result["data"][0]["concentration_low"] is None
    assert result["data"][0]["concentration_high"] is None
    assert {286, 287, 288} <= set(result["data"][0]["excluded_row_ids"])
    # #976/#1002: parent callers see the same diagnostic exactly once.
    assert len(failures) == 1
    assert [failure.as_dict() for failure in failures] == result["_degraded_operations"]
    assert result["_degraded_operations"][0]["operation"] == "corpus_constraint_admission"
    assert not (tmp_path / "unused.duckdb").exists()


def test_strict_consumer_raises_with_evidence_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from microgrowagents.agents.gen_media_conc_agent import GenMediaConcAgent

    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    agent = GenMediaConcAgent(db_path=tmp_path / "unused.duckdb", corpus_selection=selection())
    with pytest.raises(DegradedOperationError) as error:
        agent.run("Methanol", mode="ingredients")
    assert isinstance(error.value.__cause__, EvidenceExcluded)


# ---------------------------------------------------------------------------
# Guard coverage (adversarial review of PR #921).
#
# The review found that several integrity guards could be deleted outright with the
# whole suite still green — including the allow-list at corpus.py that is the only
# thing stopping a claim being authorized for a numeric constraint. A guard no test
# exercises is a guard a later edit can remove silently, which for this module means
# the central safety property of the corpus disappears without a red test.
#
# Each test below corrupts the real shipped ledger in exactly one way and asserts the
# validator rejects it. Together they are the mutation coverage those guards lacked.
# ---------------------------------------------------------------------------


def _ledger_document() -> dict:
    """The shipped ledger, as validate_ledger receives it."""
    return json.loads((BUNDLE / "ledger.json").read_text())


def _adopted_claim() -> dict:
    """A real adopted claim to mutate; row 279 is the fixture the suite already uses."""
    return copy.deepcopy(selection().load().row(279)["claims"][0])


@pytest.mark.parametrize(
    "permitted_uses",
    [
        ["constraint"],
        ["description", "constraint"],
        ["scoped_observation", "constraint"],
        ["bound"],
        [],
    ],
)
def test_claim_cannot_be_authorized_for_a_numeric_constraint(permitted_uses: list[str]) -> None:
    """The allow-list is the safety property; widening it must fail loudly.

    Without this, changing the allowed set in validate_claim to include "constraint"
    left the entire suite passing, so the corpus could start authorizing numeric bounds
    with no test objecting. An empty permitted_uses is rejected too: a claim that
    authorizes nothing must not be silently treated as harmless.
    """
    claim = _adopted_claim()
    claim["permitted_uses"] = permitted_uses
    with pytest.raises(CorpusError, match="constraint"):
        validate_claim(claim)


def test_secondary_support_cannot_claim_a_primary_use() -> None:
    """Secondary evidence is background only; it may not describe or be scoped-observed."""
    claim = _adopted_claim()
    claim["support"] = "secondary"
    claim["permitted_uses"] = ["description"]
    with pytest.raises(CorpusError):
        validate_claim(claim)


@pytest.mark.parametrize("mutation", ["drop_field", "empty_value", "non_string"])
def test_every_scope_dimension_needs_an_explicit_value(mutation: str) -> None:
    """Scope is what limits a claim to its organism, chemical form and endpoint.

    A missing or blank dimension would let a claim read as unrestricted, which is the
    exact failure the corpus exists to prevent.
    """
    claim = _adopted_claim()
    field = sorted(claim["scope"])[0]
    if mutation == "drop_field":
        del claim["scope"][field]
    elif mutation == "empty_value":
        claim["scope"][field] = ""
    else:
        claim["scope"][field] = None
    with pytest.raises(CorpusError, match="scope"):
        validate_claim(claim)


def test_duplicate_or_mislinked_claim_identity_is_rejected() -> None:
    """A claim id must be unique and must belong to the row that carries it."""
    document = _ledger_document()
    donor = next(row for row in document["rows"] if row.get("claims"))
    other = next(
        row for row in document["rows"] if row.get("claims") and row["row_id"] != donor["row_id"]
    )
    other["claims"][0]["id"] = donor["claims"][0]["id"]
    with pytest.raises(CorpusError, match="claim identity"):
        validate_ledger(document)


def test_an_excluded_row_may_not_carry_an_adopted_claim() -> None:
    """Excluded means excluded: a claim on such a row would still be servable.

    Without this guard a row dispositioned exclude_unsupported could carry a claim
    permitted for scoped_observation, and require() would hand it to a caller.
    """
    document = _ledger_document()
    excluded = next(
        row
        for row in document["rows"]
        if row["disposition"].startswith("exclude_") and not row.get("claims")
    )
    donor = next(row for row in document["rows"] if row.get("claims"))
    excluded["claims"] = copy.deepcopy(donor["claims"])
    excluded["claims"][0]["id"] = f"{excluded['row_id']}.1"
    with pytest.raises(CorpusError, match="Excluded rows"):
        validate_ledger(document)


@pytest.mark.parametrize("field", ["searches_and_access", "evidence_resolution"])
def test_every_row_keeps_its_resolution_and_access_account(field: str) -> None:
    """The record of what was searched, and what remains unresolved, is not optional."""
    document = _ledger_document()
    document["rows"][0][field] = "" if isinstance(document["rows"][0][field], str) else []
    with pytest.raises(CorpusError, match="access attempts"):
        validate_ledger(document)


def test_two_rows_may_not_describe_the_same_historical_cell() -> None:
    """Sequential row ids prove numbering, not coverage of the frozen CSV.

    Re-pointing one row at another row's (ingredient, property) cell keeps the ids
    1..403 intact and keeps every row matching a real CSV cell, so the prior checks all
    passed — while the cell it no longer covers vanished from the overlay and from the
    remaining-evidence register with nothing reporting the loss.
    """
    document = _ledger_document()
    document["rows"][119]["original"]["ingredient"] = document["rows"][120]["original"][
        "ingredient"
    ]
    document["rows"][119]["original"]["property"] = document["rows"][120]["original"]["property"]
    with pytest.raises(CorpusError, match="exactly once"):
        validate_ledger(document)


def test_the_shipped_ledger_covers_every_cited_cell_of_the_frozen_csv() -> None:
    """Forward and reverse: one ledger row per cited cell, and no cell left behind."""
    document = _ledger_document()
    cells = {
        (row["original"]["ingredient"], row["original"]["property"]) for row in document["rows"]
    }
    assert len(cells) == 403, "each historical row must describe a distinct cell"
    validate_ledger(document)


# ---------------------------------------------------------------------------
# #923: evidence_gaps describes what remains unestablished about the ORIGINAL
# assertion, not only about the adopted claim.
#
# Under the narrower reading, all 20 retain_scoped rows carried an empty
# evidence_gaps and were therefore absent from the remaining-evidence register,
# even where the adopted claim's own text named a component of the original
# annotation that was not established. Version 2026-09-17.1 amends the register
# under the decided semantics; 2026-09-16.1 is preserved as published.
# ---------------------------------------------------------------------------

PUBLISHED = ROOT / "provenance/corpus/ingredient_properties/2026-09-16.1"
CURRENT = ROOT / "provenance/corpus/ingredient_properties/2026-09-17.1"

#: Rows whose ORIGINAL assertion retains an unestablished component, under a rule
#: applied uniformly to all 20 retain_scoped rows: a gap is recorded iff the adopted
#: evidence does not establish the assertion as stated, because a named component is
#: unaddressed (277), the compound tested differs from the one annotated (180),
#: or the assertion is unrestricted while the evidence is confined to one non-target
#: organism and the property is organism-dependent rather than chemistry (138,
#: 160, 202). Merely naming a transporter family does not assert identical
#: activity in every family member; methanol oxidation already addresses C1 metabolism.
#:
#: An assertion that is organism-independent chemistry, established by
#: organism-independent evidence, records no gap even though its adopted claim may
#: carry a scope hedge of its own: "pH Buffer" (row 1) and "Vitamin/Cofactor
#: Precursor" (303, 322) are established as stated. A claim's hedge is a statement
#: about the evidence, not a component of the annotation.
ROWS_WITH_RESIDUAL_GAPS = [138, 160, 180, 202, 277]


def _manifest(bundle: Path) -> dict:
    return json.loads((bundle / "manifest.json").read_text())


def _selection(bundle: Path) -> CorpusSelection:
    manifest = _manifest(bundle)
    return CorpusSelection(bundle, manifest["version"], manifest["ledger_sha256"])


@pytest.mark.parametrize("bundle", [PUBLISHED, CURRENT])
def test_both_published_versions_validate(bundle: Path) -> None:
    """An amendment must not leave either version structurally invalid."""
    validate_ledger(json.loads((bundle / "ledger.json").read_text()))


def _retained_rows_with_gaps(bundle: Path) -> set[int]:
    document = json.loads((bundle / "ledger.json").read_text())
    return {
        row["row_id"]
        for row in document["rows"]
        if row["disposition"] == "retain_scoped" and row["evidence_gaps"]
    }


def test_current_version_records_gaps_against_the_original_assertion() -> None:
    """The decided semantics: a retained row still reports what its annotation lacks.

    Set equality catches both omitted residual gaps and invented requirements.
    """
    assert _retained_rows_with_gaps(CURRENT) == set(ROWS_WITH_RESIDUAL_GAPS)
    corpus = _selection(CURRENT).load()
    for row_id in ROWS_WITH_RESIDUAL_GAPS:
        assert corpus.row(row_id)["disposition"] == "retain_scoped"


@pytest.mark.parametrize("row_id", [134, 280, 296])
def test_supported_annotations_do_not_gain_unstated_scope_requirements(row_id: int) -> None:
    """Named CitM/CitH, a TunR family and methanol C1 metabolism are already supported.

    These annotations do not demand all-member functional assays, AM1 transfer,
    or a complete account of C1 metabolism. Their adopted scopes remain explicit.
    """
    row = _selection(CURRENT).load().row(row_id)
    assert row["disposition"] == "retain_scoped"
    assert row["claims"]
    assert row["evidence_gaps"] == []


def test_the_published_version_kept_the_narrower_reading() -> None:
    """2026-09-16.1 is preserved exactly as published, not retro-fitted.

    This is the check that the amendment was made alongside rather than in place.
    """
    assert _retained_rows_with_gaps(PUBLISHED) == set()
    assert _manifest(PUBLISHED)["rows_with_evidence_gaps"] == 383


def test_the_amendment_changed_only_the_gap_register() -> None:
    """No row was re-adjudicated: dispositions, claims and admissibility are identical.

    A semantics change to the register must not quietly become a re-review. If this
    fails, the amendment altered a scientific decision and needs saying so explicitly.
    """
    old, new = _manifest(PUBLISHED), _manifest(CURRENT)
    assert old["dispositions"] == new["dispositions"]
    assert old["claim_count"] == new["claim_count"]
    assert old["constraint_admissible_rows"] == new["constraint_admissible_rows"] == 0
    assert old["row_count"] == new["row_count"] == 403
    assert new["rows_with_evidence_gaps"] == old["rows_with_evidence_gaps"] + len(
        ROWS_WITH_RESIDUAL_GAPS
    )
    for name in ("curation.json", "ledger.json"):
        published = json.loads((PUBLISHED / name).read_text())["rows"]
        amended = json.loads((CURRENT / name).read_text())["rows"]
        # Totals alone would miss swapped dispositions, changed statements or
        # widened scopes. Preserve every per-row field except the gap text.
        assert [
            {key: value for key, value in row.items() if key != "evidence_gaps"} for row in amended
        ] == [
            {key: value for key, value in row.items() if key != "evidence_gaps"}
            for row in published
        ]


@pytest.mark.parametrize(
    "name",
    ["historical.csv", "historical_rows.json", "source_records.json", "conversion_checks.json"],
)
def test_the_amendment_reuses_the_frozen_inputs_byte_for_byte(name: str) -> None:
    """Only curation.json may differ; the historical record is not re-extracted."""
    assert (PUBLISHED / name).read_bytes() == (CURRENT / name).read_bytes()


def test_every_gap_row_appears_in_the_remaining_evidence_register() -> None:
    """The register is the artifact a reader consults, so the rows must reach it."""
    register = json.loads((CURRENT / "remaining_evidence.json").read_text())
    rows = register if isinstance(register, list) else register.get("rows", [])
    listed = {row["row_id"] for row in rows}
    assert set(ROWS_WITH_RESIDUAL_GAPS) <= listed
    assert len(listed) == _manifest(CURRENT)["rows_with_evidence_gaps"] == 388
