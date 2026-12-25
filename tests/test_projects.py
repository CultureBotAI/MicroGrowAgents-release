"""Organism-independent case contracts and end-to-end execution on real fixtures."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest
import yaml
from click.testing import CliRunner

from microgrowagents.cli import cli
from microgrowagents.projects import ProjectContext, create_project, design_project
from microgrowagents.projects.models import ProjectError, read_medium


@pytest.fixture
def case_inputs(tmp_path: Path) -> tuple[Path, Path]:
    inputs = tmp_path / "source"
    inputs.mkdir()
    organism = inputs / "organism.yaml"
    organism.write_text(yaml.safe_dump({
        "id": "ecoli_k12", "name": "Escherichia coli", "strain": "K-12",
        "taxon_id": "NCBITaxon:83333", "purpose": "software_verification",
        "conditions": {"temperature_c": 30, "oxygen": "aerobic", "ph": 7},
    }))
    medium = inputs / "medium.yaml"
    medium.write_text(yaml.safe_dump({
        "id": "example_defined", "name": "Software fixture; not a cultivation protocol",
        "components": [
            {
                "id": "CHEBI:17234", "name": "D-glucose", "concentration": 1.0,
                "unit": "mM", "roles": ["carbon_source"], "fixed": False,
                "elements": {"C": 6, "H": 12, "O": 6}, "molecular_weight": 180.156,
                "bounds": {"min": 0.5, "max": 2.0, "basis": "operator",
                           "reference": "software-fixture", "reviewed_by": "test-suite"},
            },
            {
                "id": "CHEBI:31206", "name": "Ammonium chloride", "concentration": 1.0,
                "unit": "mM", "roles": ["nitrogen_source"], "fixed": False,
                "elements": {"N": 1, "H": 4, "Cl": 1},
                "bounds": {"min": 0.5, "max": 2.0, "basis": "operator",
                           "reference": "software-fixture", "reviewed_by": "test-suite"},
            },
            {
                "id": "CHEBI:26710", "name": "Sodium chloride", "concentration": 0.1,
                "unit": "g/L", "roles": ["salt"], "fixed": True,
                "elements": {"Na": 1, "Cl": 1}, "molecular_weight": 58.44,
            },
        ],
    }))
    return organism, medium


def test_create_two_cases_imports_only_their_media(case_inputs, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    organism, medium = case_inputs
    first = create_project(organism, medium, tmp_path / "case_a")
    profile = yaml.safe_load(organism.read_text())
    profile.update(id="bsubtilis_168", name="Bacillus subtilis", strain="168",
                   taxon_id="NCBITaxon:224308")
    organism.write_text(yaml.safe_dump(profile))
    second_medium = yaml.safe_load(medium.read_text())
    second_medium["id"] = "second_medium"
    second_medium["components"][0]["name"] = "Independently named ingredient"
    medium.write_text(yaml.safe_dump(second_medium))
    second = create_project(organism, medium, tmp_path / "case_b")
    for case, medium_id, organism_id in (
        (first, "example_defined", "ecoli_k12"),
        (second, "second_medium", "bsubtilis_168"),
    ):
        assert case.validate()["valid"]
        with duckdb.connect(str(case.db_path), read_only=True) as conn:
            assert conn.execute("SELECT id FROM media").fetchall() == [(medium_id,)]
            assert conn.execute("SELECT id FROM organisms").fetchall() == [(organism_id,)]
            assert conn.execute("SELECT COUNT(*) FROM media_ingredients").fetchone()[0] == 3
        assert case.recommend()["status"] == "ready"
        assert case.recommend()["roles"]["carbon_source"] == ["CHEBI:17234"]
    assert first.db_path != second.db_path
    assert not (tmp_path / "data").exists()
    assert not (tmp_path / ".claude").exists()


@pytest.mark.parametrize(
    "field,value",
    [("unit", "miles"), ("concentration", float("nan")), ("concentration", -1),
     ("fixed", "false"), ("concentraton", 1)],
)
def test_invalid_component_fails_before_creating_case(case_inputs, tmp_path, field, value):
    organism, medium = case_inputs
    document = yaml.safe_load(medium.read_text())
    document["components"][0][field] = value
    medium.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError):
        create_project(organism, medium, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_duplicate_component_and_unreviewed_bounds_fail(case_inputs, tmp_path):
    organism, medium = case_inputs
    document = yaml.safe_load(medium.read_text())
    duplicate = copy.deepcopy(document)
    duplicate["components"].append(duplicate["components"][0])
    medium.write_text(yaml.safe_dump(duplicate))
    with pytest.raises(ProjectError, match="Duplicate"):
        create_project(organism, medium, tmp_path / "duplicate")
    document["components"][0]["bounds"]["reviewed_by"] = ""
    medium.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="reviewed_by"):
        create_project(organism, medium, tmp_path / "unreviewed")


def test_missing_bounds_blocks_design_without_fallback(case_inputs, tmp_path):
    organism, medium = case_inputs
    document = yaml.safe_load(medium.read_text())
    document["components"][0].pop("bounds")
    medium.write_text(yaml.safe_dump(document))
    case = create_project(organism, medium, tmp_path / "case")
    assert case.recommend()["status"] == "blocked"
    with pytest.raises(ProjectError, match="bounds"):
        design_project(case, n_samples=4, seed=5, run_id="blocked")
    assert not (case.root / "outputs/blocked").exists()


def test_input_changes_or_added_inputs_invalidate_case(case_inputs, tmp_path):
    case = create_project(*case_inputs, tmp_path / "case")
    extra = case.root / "inputs/unregistered.txt"
    extra.write_text("not part of the frozen case")
    with pytest.raises(ProjectError, match="input|manifest"):
        ProjectContext.load(case.root)
    extra.unlink()
    (case.root / "inputs/medium.yaml").write_text("changed")
    with pytest.raises(ProjectError, match="input|manifest"):
        ProjectContext.load(case.root)


def test_mass_molar_conversion_and_stock_limits(case_inputs):
    _, medium = case_inputs
    document = yaml.safe_load(medium.read_text())
    component = document["components"][0]
    component.update(concentration=180.156, unit="mg/L", stock_concentration=2, stock_unit="mM")
    component["bounds"].update(min=90.078, max=360.312)
    medium.write_text(yaml.safe_dump(document))
    parsed = read_medium(medium)
    assert parsed.components[0].molar(180.156) == pytest.approx(1.0)
    component["stock_concentration"] = 1
    medium.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="stock"):
        read_medium(medium)


def test_design_archives_candidates_membership_fixed_components_and_provenance(
    case_inputs, tmp_path, monkeypatch,
):
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    case = create_project(*case_inputs, tmp_path / "case")
    paths = [
        design_project(case, n_samples=4, seed=17, run_id=name,
                       candidate_count=16, max_iterations=2, replicates=2)
        for name in ("first", "replay")
    ]
    first, replay = paths
    design = pd.read_csv(first / "design.csv")
    candidates = pd.read_csv(first / "candidates.csv")
    assert design.shape[0] == 4
    assert (first / "design.csv").read_bytes() == (replay / "design.csv").read_bytes()
    for row in design.to_dict("records"):
        candidate = candidates.loc[candidates["candidate_id"] == row["candidate_id"]].iloc[0]
        for factor in ("CHEBI:17234", "CHEBI:31206"):
            assert row[factor] == pytest.approx(candidate[factor])
    recipes = pd.read_csv(first / "formulations.csv")
    fixed = recipes[recipes["ingredient_id"] == "CHEBI:26710"]
    assert len(fixed) == 4 and (fixed["concentration"] == 0.1).all()
    assert len(pd.read_csv(first / "samples.csv")) == 8
    record = json.loads((first / "run.json").read_text())
    assert record["input_sha256"]
    assert record["output_sha256"]["candidates.csv"]
    with duckdb.connect(str(case.db_path), read_only=True) as conn:
        sessions = conn.execute("SELECT success FROM provenance_sessions").fetchall()
    assert sessions and all(row[0] for row in sessions)
    with pytest.raises(ProjectError, match="exists"):
        design_project(case, n_samples=4, seed=17, run_id="first")
    with pytest.raises(ProjectError):
        design_project(case, n_samples=4, seed=17, run_id="../escape")


def test_cli_case_workflow(case_inputs, tmp_path):
    organism, medium = case_inputs
    case_dir = tmp_path / "cli-case"
    runner = CliRunner()
    for args in (
        ["init-project", "--organism", str(organism), "--medium", str(medium),
         "--out", str(case_dir)],
        ["validate-project", str(case_dir)],
        ["recommend", str(case_dir)],
        ["design", str(case_dir), "--n", "4", "--seed", "12", "--run-id", "cli",
         "--candidates", "16", "--max-iterations", "2"],
    ):
        result = runner.invoke(cli, args)
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)
    assert (case_dir / "outputs/cli/design.csv").is_file()


def test_declared_atom_ratio_filters_candidates_and_preserves_exclusions(case_inputs, tmp_path):
    constraint = tmp_path / "constraints.yaml"
    constraint.write_text(yaml.safe_dump({
        "schema_version": 1, "constraints": [
            {"id": "cn", "kind": "element_ratio", "numerator": "C", "denominator": "N",
             "min": 2.0, "max": 5.0, "reference": "software fixture", "reviewed_by": "test-suite"},
        ],
    }))
    case = create_project(*case_inputs, tmp_path / "case", constraints_file=constraint)
    out = design_project(case, n_samples=4, seed=2, run_id="ratio",
                         candidate_count=32, max_iterations=2)
    selected = pd.read_csv(out / "design.csv")
    ratio = selected["CHEBI:17234"] * 6 / selected["CHEBI:31206"]
    assert ratio.between(2, 5).all()
    candidates = pd.read_csv(out / "candidates.csv")
    assert not candidates["admissible"].all()
    assert len(candidates) == 32


def test_case_database_mutation_is_detected(case_inputs, tmp_path):
    case = create_project(*case_inputs, tmp_path / "case")
    with duckdb.connect(str(case.db_path)) as conn:
        conn.execute("UPDATE media_ingredients SET amount = 999 WHERE ingredient_id = 'CHEBI:17234'")
    with pytest.raises(ProjectError, match="composition"):
        case.recommend()


@pytest.mark.parametrize("mode", ["wrong_strain", "abstract", "excluded", "wrong_hash", "approved"])
def test_bound_evidence_requires_exact_scope_and_primary_artifact(case_inputs, tmp_path, mode):
    import hashlib

    organism, medium = case_inputs
    profile = yaml.safe_load(organism.read_text())
    profile["endpoint"] = "growth"
    organism.write_text(yaml.safe_dump(profile))
    document = yaml.safe_load(medium.read_text())
    document["components"][0]["bounds"].update(basis="evidence", reference="glucose_review")
    medium.write_text(yaml.safe_dump(document))
    artifact = tmp_path / "reviewed_source.txt"
    artifact.write_text("Synthetic software fixture. No cultivation claim.")
    record = {
        "id": "glucose_review", "ingredient_id": "CHEBI:17234",
        "min": 0.5, "max": 2.0, "status": "approved", "reviewed_by": "test-suite",
        "permitted_use": "cultivation_bound",
        "scope": {"organism_id": profile["id"], "strain": profile["strain"],
                  "conditions": profile["conditions"], "endpoint": "growth",
                  "unit": "mM", "concentration_basis": "final"},
        "source": {"id": "synthetic-source", "extent": "primary_protocol",
                   "locator": "software-fixture", "file": artifact.name,
                   "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest()},
    }
    if mode == "wrong_strain":
        record["scope"]["strain"] = "other strain"
    elif mode == "abstract":
        record["source"]["extent"] = "primary_abstract"
    elif mode == "excluded":
        record["status"] = "excluded"
    elif mode == "wrong_hash":
        record["source"]["sha256"] = "0" * 64
    evidence = tmp_path / "evidence.yaml"
    evidence.write_text(yaml.safe_dump({"schema_version": 1, "records": [record]}))
    if mode == "wrong_hash":
        with pytest.raises(ProjectError, match="hash"):
            create_project(organism, medium, tmp_path / "case", evidence_file=evidence)
        return
    case = create_project(organism, medium, tmp_path / "case", evidence_file=evidence)
    assert case.recommend()["success"] is (mode == "approved")
    if mode != "approved":
        with pytest.raises(ProjectError, match="bounds"):
            design_project(case, n_samples=4, seed=2, run_id="rejected")


def test_real_fasta_and_gff3_are_loaded_with_explicit_non_samn_identity(case_inputs, tmp_path):
    organism, medium = case_inputs
    profile = yaml.safe_load(organism.read_text())
    profile.update(genome_id="local.assembly.v2", assembly_accession="fixture-assembly",
                   biosample="SAMEAfixture")
    organism.write_text(yaml.safe_dump(profile))
    fasta = tmp_path / "assembly.fna"
    fasta.write_text(">contig1\nATGAAATAA\n")
    gff3 = tmp_path / "unrelated-filename.gff3"
    gff3.write_text(
        "##gff-version 3\n# Annotated with Bakta\n# Software: v1.9.4\n"
        "##sequence-region contig1 1 9\n"
        "contig1\tBakta\tCDS\t1\t9\t.\t+\t0\t"
        "ID=gene1;product=fixture;gene=fixture;ec_number=1.1.1.1\n"
    )
    case = create_project(organism, medium, tmp_path / "case",
                          genome_fasta=fasta, genome_gff3=gff3)
    assert case.validate()["capabilities"]["genome_annotations"]["available"]
    with duckdb.connect(str(case.db_path), read_only=True) as conn:
        assert conn.execute("SELECT genome_id FROM genome_metadata").fetchall() == [("local.assembly.v2",)]
        assert conn.execute("SELECT DISTINCT genome_id FROM genome_annotations").fetchall() == [("local.assembly.v2",)]
    assert not (tmp_path / "data/cache").exists()


def test_placeholder_sequence_and_mismatched_contigs_are_rejected(case_inputs, tmp_path):
    organism, medium = case_inputs
    profile = yaml.safe_load(organism.read_text())
    profile.update(genome_id="SAMDfixture", assembly_accession="fixture")
    organism.write_text(yaml.safe_dump(profile))
    fasta = tmp_path / "bad.fna"
    fasta.write_text("# Genome extraction placeholder\ngene1\n")
    gff = tmp_path / "bad.gff3"
    gff.write_text("##gff-version 3\ncontig2\tBakta\tCDS\t1\t9\t.\t+\t0\tID=gene1\n")
    with pytest.raises(ProjectError, match="FASTA|sequence"):
        create_project(organism, medium, tmp_path / "bad", genome_fasta=fasta, genome_gff3=gff)
    fasta.write_text(">contig1\nATGAAATAA\n")
    with pytest.raises(ProjectError, match="contig"):
        create_project(organism, medium, tmp_path / "bad", genome_fasta=fasta, genome_gff3=gff)


def test_response_adapter_enforces_assay_identity_and_design_membership(case_inputs, tmp_path):
    from microgrowagents.projects.responses import analyze_responses

    response = tmp_path / "response.yaml"
    contract = {
        "schema_version": 1, "instrument": "fixture_reader", "assay": "fixture_assay",
        "endpoint": "growth", "unit": "AU", "wavelength_nm": 600,
        "time": 24.0, "time_unit": "h", "control_correction": "plate_mean_blank",
        "missing_policy": "error", "inclusion_rule": "all_declared_scalar_observations",
    }
    response.write_text(yaml.safe_dump(contract))
    case = create_project(*case_inputs, tmp_path / "case", response_file=response)
    run = design_project(case, n_samples=4, seed=3, run_id="trial", candidate_count=16,
                         max_iterations=2, replicates=2, block_size=5, blank_controls=1)
    samples = pd.read_csv(run / "samples.csv")
    values = samples.assign(
        instrument="fixture_reader", assay="fixture_assay", endpoint="growth",
        unit="AU", wavelength_nm=600, time=24.0, time_unit="h",
        value=[0.1 if role == "blank" else 0.6 for role in samples["role"]],
    )
    results = tmp_path / "results.csv"
    values.to_csv(results, index=False)
    out = analyze_responses(case, "trial", results, "summary")
    summary = pd.read_csv(out / "summary.csv")
    assert len(summary) == 4
    assert (summary["count"] == 2).all()
    assert summary["mean"].tolist() == pytest.approx([0.5] * 4)
    values["wavelength_nm"] = 740
    values.to_csv(results, index=False)
    with pytest.raises(ProjectError, match="wavelength"):
        analyze_responses(case, "trial", results, "wrong_assay")
    values["wavelength_nm"] = 600
    values.loc[0, "sample_id"] = "unregistered_sample"
    values.to_csv(results, index=False)
    with pytest.raises(ProjectError, match="sample"):
        analyze_responses(case, "trial", results, "wrong_sample")


def _assert_reviewed_model_exchange_mapping(
    case_inputs: tuple[Path, Path], tmp_path: Path, encoding: str = "UTF-8",
) -> None:
    import hashlib
    cobra = pytest.importorskip("cobra")
    from cobra.io import write_sbml_model
    from microgrowagents.projects.assets import evaluate_model

    model = cobra.Model("software_fixture")
    model.name = "Software fixture café"
    model.solver = "glpk"
    external = cobra.Metabolite("substrate_e", compartment="e")
    internal = cobra.Metabolite("substrate_c", compartment="c")
    exchange = cobra.Reaction("EX_substrate_e")
    exchange.add_metabolites({external: -1})
    exchange.bounds = (-1000, 1000)
    transport = cobra.Reaction("transport")
    transport.add_metabolites({external: -1, internal: 1})
    biomass = cobra.Reaction("biomass")
    biomass.add_metabolites({internal: -1})
    model.add_reactions([exchange, transport, biomass])
    model.objective = biomass
    model.objective_direction = "min"  # Reviewed case objective explicitly maximizes this reaction.
    sbml = tmp_path / "fixture.xml"
    write_sbml_model(model, str(sbml))
    if encoding != "UTF-8":
        document_xml = sbml.read_text().replace('encoding="UTF-8"', f'encoding="{encoding}"')
        sbml.write_bytes(document_xml.encode(encoding))
    mapping = tmp_path / "exchanges.yaml"
    document = {
        "schema_version": 1, "organism_id": "ecoli_k12", "strain": "K-12",
        "model_sha256": hashlib.sha256(sbml.read_bytes()).hexdigest(),
        "reviewed_by": "test-suite", "reference": "software fixture",
        "flux_unit": "mmol/gDW/h", "objective": "biomass",
        "exchanges": [{"ingredient_id": "CHEBI:17234", "reaction_id": "EX_substrate_e",
                       "max_uptake": 2.0}],
        "omitted_components": {"CHEBI:31206": "absent from toy model",
                               "CHEBI:26710": "absent from toy model"},
    }
    mapping.write_text(yaml.safe_dump(document))
    case = create_project(*case_inputs, tmp_path / "case", model_file=sbml, exchange_file=mapping)
    from microgrowagents.projects.assets import load_model
    loaded_model, _ = load_model(case)
    assert loaded_model.name == model.name
    result = evaluate_model(case)
    assert result["status"] == "optimal"
    assert result["objective_value"] == pytest.approx(2.0)
    assert result["medium"] == {"EX_substrate_e": 2.0}
    document["strain"] = "unrelated"
    mapping.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="scope"):
        create_project(*case_inputs, tmp_path / "wrong", model_file=sbml, exchange_file=mapping)


def test_reviewed_model_exchange_mapping_is_scoped_and_has_no_default_medium(
    case_inputs: tuple[Path, Path], tmp_path: Path,
) -> None:
    _assert_reviewed_model_exchange_mapping(case_inputs, tmp_path)


def test_reviewed_model_loads_from_long_existing_path(
    case_inputs: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """COBRA 0.30 must parse existing long macOS paths without a version upgrade (#1086)."""
    from microgrowagents.projects import assets

    cobra = pytest.importorskip("cobra")
    monkeypatch.setattr(assets, "platform", "darwin")
    monkeypatch.setattr(cobra.io.sbml, "platform", "darwin")
    directory = tmp_path
    while len(str(directory)) < 300:
        directory /= "nested-" + "x" * 48
    directory.mkdir(parents=True)
    _assert_reviewed_model_exchange_mapping(case_inputs, directory)


def test_reviewed_model_preserves_xml_encoding(
    case_inputs: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Short and long UTF-16 files retain their names and calculation results (#1089)."""
    from microgrowagents.projects import assets

    cobra = pytest.importorskip("cobra")
    monkeypatch.setattr(assets, "platform", "darwin")
    monkeypatch.setattr(cobra.io.sbml, "platform", "darwin")
    short = tmp_path / "short"
    short.mkdir()
    _assert_reviewed_model_exchange_mapping(case_inputs, short, "UTF-16")
    directory = tmp_path
    while len(str(directory)) < 300:
        directory /= "nested-" + "x" * 48
    directory.mkdir(parents=True)
    _assert_reviewed_model_exchange_mapping(case_inputs, directory, "UTF-16")


@pytest.mark.parametrize("field", ["id", "name", "strain", "conditions"])
def test_null_required_organism_fields_are_rejected(case_inputs, tmp_path, field):
    organism, medium = case_inputs
    profile = yaml.safe_load(organism.read_text())
    profile[field] = None
    organism.write_text(yaml.safe_dump(profile))
    with pytest.raises(ProjectError):
        create_project(organism, medium, tmp_path / "null-case")


def test_empty_explicit_genome_name_is_not_a_global_query(tmp_path):
    from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent
    from microgrowagents.database.schema import create_schema

    database = tmp_path / "annotations.duckdb"
    with duckdb.connect(str(database)) as conn:
        create_schema(conn)
    result = GenomeFunctionAgent(database).execute("find enzymes", organism="", ec_number="1.*")
    assert not result["success"]


def test_unrelated_ingredient_state_is_detected(case_inputs, tmp_path):
    case = create_project(*case_inputs, tmp_path / "case")
    with duckdb.connect(str(case.db_path)) as conn:
        conn.execute("INSERT INTO ingredients (id, name) VALUES ('other', 'Unrelated ingredient')")
    with pytest.raises(ProjectError, match="database|state"):
        case.validate()


@pytest.mark.parametrize("organism", ["ecoli", "bacillus"])
def test_packaged_example_executes_outside_repository(tmp_path, monkeypatch, organism):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    result = runner.invoke(cli, ["project-example", "--organism", organism, "--out", "source"])
    assert result.exit_code == 0, result.output
    args = ["init-project", "--organism", "source/organism.yaml",
            "--medium", "source/medium.yaml", "--response", "source/response.yaml",
            "--constraints", "source/constraints.yaml", "--out", "case"]
    result = runner.invoke(cli, args)
    assert result.exit_code == 0, result.output
    case = ProjectContext.load(tmp_path / "case")
    assert case.organism.purpose == "software_verification"
    assert not case.validate()["capabilities"]["genome_annotations"]["available"]
    result = runner.invoke(cli, ["design", "case", "--n", "4", "--seed", "42",
                                "--run-id", "example", "--candidates", "32",
                                "--max-iterations", "2"])
    assert result.exit_code == 0, result.output
    assert len(pd.read_csv(tmp_path / "case/outputs/example/design.csv")) == 4
    assert not (tmp_path / "data").exists()
    assert runner.invoke(cli, args).exit_code != 0
    assert runner.invoke(cli, ["project-example", "--organism", organism,
                               "--out", "source"]).exit_code != 0


def test_run_verification_requires_complete_artifact_membership(case_inputs, tmp_path):
    from microgrowagents.projects.design import verify_run

    case = create_project(*case_inputs, tmp_path / "case")
    run = design_project(case, n_samples=4, seed=3, run_id="trial",
                         candidate_count=16, max_iterations=2)
    record = json.loads((run / "run.json").read_text())
    record["output_sha256"].pop("samples.csv")
    (run / "run.json").write_text(json.dumps(record))
    with pytest.raises(ProjectError, match="membership"):
        verify_run(case, "trial")


def test_evidence_import_uses_only_selected_ledger(case_inputs, tmp_path):
    selected = tmp_path / "selected.yaml"
    selected.write_text("schema_version: 1\nrecords: []\n")
    (tmp_path / "records.yaml").write_text("broken: unrelated\n")
    case = create_project(*case_inputs, tmp_path / "case", evidence_file=selected)
    assert case.validate()["valid"]
    selected.write_text("schema_version: 1\nrecords: [null]\n")
    with pytest.raises(ProjectError):
        create_project(*case_inputs, tmp_path / "bad", evidence_file=selected)


def test_malformed_annotation_line_is_not_silently_dropped(case_inputs, tmp_path):
    organism, medium = case_inputs
    profile = yaml.safe_load(organism.read_text())
    profile.update(genome_id="local.v2", assembly_accession="fixture")
    organism.write_text(yaml.safe_dump(profile))
    fasta = tmp_path / "assembly.fna"
    fasta.write_text(">contig1\nATGAAATAA\n")
    gff = tmp_path / "annotations.gff3"
    gff.write_text("##gff-version 3\ncontig1\tBakta\tCDS\t1\t9\t.\t+\t0\tID=gene1\n"
                   "malformed feature line\n")
    with pytest.raises(ProjectError, match="GFF3"):
        create_project(organism, medium, tmp_path / "bad", genome_fasta=fasta, genome_gff3=gff)


def test_medium_csv_import_preserves_generic_units_and_roles(case_inputs, tmp_path):
    import csv

    organism, _ = case_inputs
    path = tmp_path / "arbitrary_medium.csv"
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "id", "name", "concentration", "unit", "roles", "fixed", "min", "max",
            "basis", "reference", "reviewed_by",
        ])
        writer.writeheader()
        writer.writerow({
            "id": "local:ingredient", "name": "Software test component",
            "concentration": "1", "unit": "uM", "roles": "cofactor|vitamin", "fixed": "false",
            "min": "0.5", "max": "2", "basis": "operator",
            "reference": "software fixture", "reviewed_by": "test-suite",
        })
    case = create_project(organism, path, tmp_path / "csv-case")
    assert case.medium.id == "arbitrary_medium"
    assert case.medium.components[0].unit == "uM"
    assert case.recommend()["roles"]["cofactor"] == ["local:ingredient"]
