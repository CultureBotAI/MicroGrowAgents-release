"""Regression tests for organism/program isolation without shared campaign paths."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from microgrowagents.cli import cli
from microgrowagents.projects import ProjectContext, create_project, design_project
from microgrowagents.projects.examples import export_example
from microgrowagents.projects.models import ProjectError
from microgrowagents.projects.workspace import OrganismWorkspace, create_workspace


@pytest.fixture
def workspace(tmp_path: Path) -> OrganismWorkspace:
    campaign = tmp_path / "am1"
    campaign.mkdir()
    (campaign / "sentinel.txt").write_text("existing AM1 results")
    return create_workspace(tmp_path / "workspace", protected_roots=[campaign])


def inputs(workspace: OrganismWorkspace, organism: str = "ecoli", program: str = "first") -> tuple[Path, Path, Path]:
    example = "ecoli_k12" if organism == "ecoli" else "bsubtilis_168"
    name, strain = ("Escherichia coli", "K-12") if organism == "ecoli" else ("Bacillus subtilis", "168")
    root = workspace.add_program(example, name, strain, program)
    export_example(organism, root / "incoming" / "fixture")
    source = root / "incoming" / "fixture"
    profile = yaml.safe_load((source / "organism.yaml").read_text())
    profile.update(id=example, name=name, strain=strain)
    (source / "organism.yaml").write_text(yaml.safe_dump(profile))
    return source / "organism.yaml", source / "medium.yaml", workspace.case_path(example, program, "round1")


def test_parallel_organisms_and_programs_have_private_results(workspace, tmp_path):
    cases = [create_project(*inputs(workspace, organism, program)) for organism, program in
             [("ecoli", "first"), ("bacillus", "first"), ("ecoli", "second")]]
    for case in cases:
        design_project(case, n_samples=3, seed=7, run_id="same-run", candidate_count=8, max_iterations=1)
        assert case.validate()["valid"]
        assert case.config["workspace"]["workspace_id"] == workspace.config["workspace_id"]
    for attr in ("db_path", "output_dir", "cache_dir", "provenance_dir"):
        assert len({getattr(case, attr) for case in cases}) == 3
    assert (tmp_path / "am1/sentinel.txt").read_text() == "existing AM1 results"
    assert len(list((tmp_path / "am1").iterdir())) == 1


@pytest.mark.parametrize("relative", ["am1/new", "am1", "."])
def test_workspace_cannot_overlap_protected_roots(tmp_path, relative):
    protected = tmp_path / "am1"
    protected.mkdir()
    with pytest.raises(ProjectError, match="overlap"):
        create_workspace(tmp_path / relative, protected_roots=[protected])


def test_workspace_cannot_nest_and_cannot_overwrite(workspace):
    with pytest.raises(ProjectError):
        create_workspace(workspace.root, protected_roots=[workspace.root.parent / "am1"])
    with pytest.raises(ProjectError, match="nested"):
        create_workspace(workspace.root / "nested", protected_roots=[workspace.root.parent / "am1"])


@pytest.mark.parametrize("bad", ["../escape", "/absolute", "First", "a/b", ".", "a:b"])
def test_portable_namespace_ids_reject_traversal_and_case_aliases(workspace, bad):
    with pytest.raises(ProjectError, match="identifier"):
        workspace.add_program(bad, "Example bacterium", "test", "first")
    assert not list((workspace.root / "organisms").iterdir())


def test_program_identity_and_overwrite_are_rejected(workspace):
    organism, medium, target = inputs(workspace)
    with pytest.raises(ProjectError):
        workspace.add_program("ecoli_k12", "Other organism", "K-12", "second")
    with pytest.raises(ProjectError):
        workspace.add_program("ecoli_k12", "Escherichia coli", "K-12", "first")
    profile = yaml.safe_load(organism.read_text())
    profile["strain"] = "wrong strain"
    organism.write_text(yaml.safe_dump(profile))
    with pytest.raises(ProjectError, match="identity"):
        create_project(organism, medium, target)
    assert not target.exists()


def test_workspace_cases_require_program_local_inputs(workspace, tmp_path):
    organism, medium, target = inputs(workspace)
    external = tmp_path / "external.yaml"
    external.write_bytes(medium.read_bytes())
    with pytest.raises(ProjectError, match="program-local"):
        create_project(organism, external, target)
    assert not target.exists()
    with pytest.raises(ProjectError, match="layout"):
        create_project(organism, medium, workspace.root / "loose-case")


@pytest.mark.parametrize("alias", ["directory_symlink", "file_symlink", "hardlink"])
def test_aliases_block_existing_case_before_execution(workspace, tmp_path, alias):
    case = create_project(*inputs(workspace))
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "record").write_text("untouched")
    if alias == "directory_symlink":
        case.output_dir.rmdir()
        (case.root / "outputs").symlink_to(shared, target_is_directory=True)
    elif alias == "file_symlink":
        (case.root / "cache/record").symlink_to(shared / "record")
    else:
        os.link(shared / "record", case.root / "cache/record")
    with pytest.raises(ProjectError, match="[Ll]ink"):
        ProjectContext.load(case.root)
    assert (shared / "record").read_text() == "untouched"
    assert len(list(shared.iterdir())) == 1


def test_moving_case_between_programs_is_detected(workspace):
    case = create_project(*inputs(workspace))
    second = workspace.add_program("ecoli_k12", "Escherichia coli", "K-12", "second")
    moved = second / "cases/round1"
    case.root.rename(moved)
    with pytest.raises(ProjectError, match="binding"):
        ProjectContext.load(moved)


def test_detached_managed_case_cannot_silently_become_standalone(workspace, tmp_path):
    case = create_project(*inputs(workspace))
    detached = tmp_path / "detached"
    case.root.rename(detached)
    with pytest.raises(ProjectError, match="workspace"):
        ProjectContext.load(detached)


def test_unreadable_subtree_cannot_be_reported_as_verified(workspace):
    root = workspace.add_program("example", "Example bacterium", "test", "first")
    private = root / "results/unreadable"
    private.mkdir()
    private.chmod(0)
    try:
        with pytest.raises(ProjectError, match="inspect"):
            OrganismWorkspace.load(workspace.root)
    finally:
        private.chmod(0o700)


def test_cli_workspace_and_program_need_no_medium_or_scientific_defaults(tmp_path):
    runner = CliRunner()
    root = tmp_path / "workspace"
    result = runner.invoke(cli, ["init-workspace", "--out", str(root), "--protect", str(tmp_path / "am1")])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cli, ["init-program", str(root), "--organism-id", "x1", "--name",
                                "Example organism", "--strain", "X1", "--program", "first-program"])
    assert result.exit_code == 0, result.output
    program = Path(json.loads(result.output)["program"])
    assert {p.name for p in program.iterdir()} >= {"incoming", "models", "results", "cache", "cases", "provenance"}
    assert not list(program.rglob("*.duckdb"))
    assert not list(program.rglob("medium.yaml"))


def test_cli_managed_case_path_is_derived_and_conflicting_out_rejected(workspace):
    organism, medium, target = inputs(workspace)
    args = ["init-project", "--organism", str(organism), "--medium", str(medium),
            "--workspace", str(workspace.root), "--program", "first", "--case-id", "round1"]
    runner = CliRunner()
    conflict = runner.invoke(cli, [*args, "--out", str(workspace.root.parent / "wrong")])
    assert conflict.exit_code != 0
    assert not target.exists()
    result = runner.invoke(cli, args)
    assert result.exit_code == 0, result.output
    assert ProjectContext.load(target).validate()["valid"]


def test_response_intake_is_local_to_the_program(workspace, tmp_path):
    import pandas as pd
    from microgrowagents.projects.responses import ASSAY_FIELDS, analyze_responses

    organism, medium, target = inputs(workspace)
    response = organism.parent / "response.yaml"
    case = create_project(organism, medium, target, response_file=response)
    run = design_project(case, n_samples=3, seed=7, run_id="same-run", candidate_count=8, max_iterations=1)
    values = pd.read_csv(run / "samples.csv")
    contract = yaml.safe_load(response.read_text())
    for field in ASSAY_FIELDS:
        values[field] = contract[field]
    values["value"] = 1.0
    external = tmp_path / "am1/observations.csv"
    values.to_csv(external, index=False)
    with pytest.raises(ProjectError, match="program-local"):
        analyze_responses(case, "same-run", external, "observed")
    local = organism.parent / "observations.csv"
    local.write_bytes(external.read_bytes())
    output = analyze_responses(case, "same-run", local, "observed")
    assert output.is_relative_to(case.output_dir)
    assert (output / "received_results.csv").read_bytes() == local.read_bytes()
