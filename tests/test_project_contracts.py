"""Adversarial checks for portable case inputs, evidence and observed missingness."""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml

from microgrowagents.corpus import CorpusError, CorpusSelection
from microgrowagents.projects import ProjectContext, create_project, design_project
from microgrowagents.projects.constraints import read_constraints
from microgrowagents.projects.evidence import read_evidence
from microgrowagents.projects.examples import export_example
from microgrowagents.projects.models import ProjectError, convert, read_medium
from microgrowagents.projects.responses import analyze_responses, read_response


def test_cli_help_does_not_import_scientific_dependencies():
    script = """
import importlib.abc
import sys
from click.testing import CliRunner
class BlockScientificImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'yaml', 'duckdb', 'pandas', 'numpy', 'scipy', 'cobra'}:
            raise ModuleNotFoundError(fullname)
sys.meta_path.insert(0, BlockScientificImports())
from microgrowagents.cli import cli
result = CliRunner().invoke(cli, ['--help'])
assert result.exit_code == 0, result.output
assert 'project-example' in result.output
"""
    result = subprocess.run([sys.executable, "-c", script], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


@pytest.fixture
def inputs(tmp_path):
    source = tmp_path / "source"
    export_example("ecoli", source)
    return source


@pytest.mark.parametrize("version", [True, 1.0])
@pytest.mark.parametrize("kind", ["evidence", "constraints", "response"])
def test_schema_versions_require_integer_one(inputs, version, kind):
    path = inputs / (kind + ".yaml")
    if kind == "evidence":
        document = {"schema_version": version, "records": []}
    else:
        document = yaml.safe_load(path.read_text())
        document["schema_version"] = version
    path.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="schema"):
        if kind == "evidence":
            read_evidence(inputs, filename=path.name)
        elif kind == "response":
            read_response(path)
        else:
            read_constraints(path, read_medium(inputs / "medium.yaml"))


def test_unit_conversion_rejects_nonfinite_result():
    with pytest.raises(ProjectError, match="finite"):
        convert(1e308, "M", "nM", None)


def test_duplicate_yaml_keys_and_escaped_sources_fail(inputs, tmp_path):
    organism = inputs / "organism.yaml"
    organism.write_text(organism.read_text() + "strain: duplicate\n")
    with pytest.raises(ProjectError, match="unique"):
        create_project(organism, inputs / "medium.yaml", tmp_path / "bad")
    from microgrowagents.projects.evidence import local_path
    for relative in ("../outside", "/outside"):
        with pytest.raises(ProjectError, match="escapes"):
            local_path(inputs, relative)


def test_selected_corpus_is_portable_and_never_supplies_excluded_bounds(inputs, tmp_path):
    family = Path(__file__).resolve().parents[1] / "provenance/corpus/ingredient_properties"
    directory = family / "2026-09-19.1"
    selection = CorpusSelection(directory, directory.name,
                                hashlib.sha256((directory / "ledger.json").read_bytes()).hexdigest())
    medium = inputs / "medium.yaml"
    document = yaml.safe_load(medium.read_text())
    document["components"][0]["bounds"].update(basis="corpus", reference="selected-corpus")
    medium.write_text(yaml.safe_dump(document))
    case = create_project(inputs / "organism.yaml", medium, tmp_path / "case",
                          corpus_selection=selection)
    assert not case.recommend()["success"]
    moved = tmp_path / "relocated"
    shutil.move(case.root, moved)
    portable = ProjectContext.load(moved)
    assert portable.corpus_selection is not None
    assert portable.corpus_selection.directory.is_relative_to(moved)
    assert portable.validate()["valid"]
    with pytest.raises(ProjectError, match="bounds"):
        design_project(portable, n_samples=4, seed=3, run_id="rejected")
    for version, digest in (("wrong-version", selection.ledger_sha256), (directory.name, "0" * 64)):
        with pytest.raises(CorpusError):
            create_project(inputs / "organism.yaml", medium, tmp_path / "invalid",
                           corpus_selection=CorpusSelection(directory, version, digest))
    assert not (tmp_path / "invalid").exists()


def test_response_missingness_is_explicit_and_not_zero_filled(inputs, tmp_path):
    response = inputs / "response.yaml"
    contract = yaml.safe_load(response.read_text())
    contract["missing_policy"] = "record"
    response.write_text(yaml.safe_dump(contract))
    case = create_project(inputs / "organism.yaml", inputs / "medium.yaml",
                          tmp_path / "case", response_file=response)
    run = design_project(case, n_samples=4, seed=3, run_id="round1",
                         candidate_count=16, max_iterations=2, replicates=2)
    samples = pd.read_csv(run / "samples.csv")
    condition = samples["condition_id"].iloc[0]
    missing_ids = samples.loc[samples["condition_id"] == condition, "sample_id"].tolist()
    values = samples.loc[samples["condition_id"] != condition].copy()
    values = values.assign(instrument=contract["instrument"], assay=contract["assay"],
                           endpoint=contract["endpoint"], unit=contract["unit"],
                           wavelength_nm=None, time=24, time_unit="h", value=0.5)
    results = tmp_path / "results.csv"
    values.to_csv(results, index=False)
    out = analyze_responses(case, "round1", results, "observed")
    summary = pd.read_csv(out / "summary.csv").set_index("condition_id")
    assert summary.loc[condition, "count"] == 0
    assert summary.loc[condition, "missing_count"] == 2
    assert pd.isna(summary.loc[condition, "mean"])
    record = json.loads((out / "analysis.json").read_text())
    assert record["missing_samples"] == sorted(missing_ids)
    assert (out / "received_results.csv").read_bytes() == results.read_bytes()


def test_analysis_does_not_follow_external_output_symlink(inputs, tmp_path):
    case = create_project(inputs / "organism.yaml", inputs / "medium.yaml",
                          tmp_path / "case", response_file=inputs / "response.yaml")
    run = design_project(case, n_samples=4, seed=3, run_id="round1",
                         candidate_count=16, max_iterations=2)
    values = pd.read_csv(run / "samples.csv").assign(
        instrument="synthetic_reader", assay="synthetic_assay", endpoint="synthetic_scalar",
        unit="AU", wavelength_nm=None, time=24, time_unit="h", value=0.5,
    )
    results = tmp_path / "results.csv"
    values.to_csv(results, index=False)
    outside = tmp_path / "outside"
    outside.mkdir()
    (run / "analyses").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ProjectError, match="escapes"):
        analyze_responses(case, "round1", results, "escaped")
    assert list(outside.iterdir()) == []


def test_design_refuses_external_provenance_directory(inputs, tmp_path):
    case = create_project(inputs / "organism.yaml", inputs / "medium.yaml", tmp_path / "case")
    outside = tmp_path / "outside"
    outside.mkdir()
    (case.root / "provenance").rmdir()
    (case.root / "provenance").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ProjectError, match="escapes"):
        design_project(case, n_samples=4, seed=3, run_id="escaped",
                       candidate_count=16, max_iterations=2)
    assert list(outside.iterdir()) == []


@pytest.mark.parametrize("candidate_method", ["random", "lhs", "sobol"])
def test_design_does_not_change_process_random_state(inputs, tmp_path, candidate_method):
    import numpy as np

    case = create_project(inputs / "organism.yaml", inputs / "medium.yaml", tmp_path / "case")
    before = np.random.get_state()
    try:
        design_project(case, n_samples=4, seed=3, run_id="check",
                       candidate_count=16, max_iterations=2, candidate_method=candidate_method)
        after = np.random.get_state()
        assert before[0] == after[0]
        assert (before[1] == after[1]).all()
        assert before[2:] == after[2:]
    finally:
        np.random.set_state(before)


def test_frozen_inputs_cannot_be_replaced_by_directory_symlink(inputs, tmp_path):
    case = create_project(inputs / "organism.yaml", inputs / "medium.yaml", tmp_path / "case")
    outside = tmp_path / "outside"
    (case.root / "inputs").rename(outside)
    (case.root / "inputs").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ProjectError, match="symlink"):
        case.validate()


def test_duplicate_cofactor_identifiers_are_rejected(inputs):
    medium = inputs / "medium.yaml"
    document = yaml.safe_load(medium.read_text())
    document["components"][0]["cofactors"] = ["cofactor", "cofactor"]
    medium.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="cofactor"):
        read_medium(medium)


def test_response_endpoint_must_match_profile_at_initialization(inputs, tmp_path):
    response = inputs / "response.yaml"
    document = yaml.safe_load(response.read_text())
    document["endpoint"] = "unrelated"
    response.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="endpoint"):
        create_project(inputs / "organism.yaml", inputs / "medium.yaml",
                       tmp_path / "bad", response_file=response)


@pytest.mark.parametrize("ingredient_id", ["admissible", "candidate_id", "condition_id"])
def test_factor_ids_cannot_overwrite_design_metadata(inputs, tmp_path, ingredient_id):
    medium = inputs / "medium.yaml"
    document = yaml.safe_load(medium.read_text())
    document["components"][0]["id"] = ingredient_id
    medium.write_text(yaml.safe_dump(document))
    with pytest.raises(ProjectError, match="reserved"):
        create_project(inputs / "organism.yaml", medium, tmp_path / "invalid")
