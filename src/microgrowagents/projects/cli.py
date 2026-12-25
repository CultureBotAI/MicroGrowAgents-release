"""CLI commands for the explicit organism-project workflow; imports stay lazy."""

from __future__ import annotations

import json
from pathlib import Path

import click


def register_project_commands(group: click.Group) -> None:
    """Extend the single application command tree with isolated case operations."""

    @group.command("init-workspace")
    @click.option("--out", required=True, type=click.Path(path_type=Path))
    @click.option("--protect", multiple=True, required=True, type=click.Path(path_type=Path))
    def init_workspace(out: Path, protect: tuple[Path, ...]) -> None:
        """Reserve organism storage outside explicit protected legacy directories."""
        from microgrowagents.projects.workspace import create_workspace
        workspace = create_workspace(out, protected_roots=list(protect))
        click.echo(json.dumps({"workspace": str(workspace.root), **workspace.config}, indent=2))

    @group.command("init-program")
    @click.argument("workspace", type=click.Path(exists=True, file_okay=False, path_type=Path))
    @click.option("--organism-id", required=True)
    @click.option("--name", required=True)
    @click.option("--strain", required=True)
    @click.option("--program", required=True)
    def init_program(workspace: Path, organism_id: str, name: str, strain: str, program: str) -> None:
        """Register an organism and reserve a private program before medium selection."""
        from microgrowagents.projects.workspace import OrganismWorkspace
        target = OrganismWorkspace.load(workspace).add_program(organism_id, name, strain, program)
        click.echo(json.dumps({"program": str(target), "status": "awaiting_reviewed_inputs"}, indent=2))

    @group.command("validate-workspace")
    @click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    def validate_workspace(directory: Path) -> None:
        """Check storage isolation without interpreting scientific results."""
        from microgrowagents.projects.workspace import OrganismWorkspace
        workspace = OrganismWorkspace.load(directory)
        click.echo(json.dumps({"valid": True, "workspace": str(workspace.root), **workspace.config}, indent=2))

    @group.command("project-example")
    @click.option("--organism", required=True, type=click.Choice(["ecoli", "bacillus"]))
    @click.option("--out", required=True, type=click.Path(path_type=Path))
    def project_example(organism: str, out: Path) -> None:
        """Copy a packaged software-verification case; no cultivation recommendation."""
        from microgrowagents.projects.examples import export_example

        export_example(organism, out)
        click.echo(json.dumps({"success": True, "inputs": str(out.absolute()),
                              "purpose": "software_verification"}, indent=2))

    @group.command("init-project")
    @click.option("--organism", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--medium", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--out", type=click.Path(path_type=Path))
    @click.option("--workspace", type=click.Path(exists=True, file_okay=False, path_type=Path))
    @click.option("--program")
    @click.option("--case-id")
    @click.option("--evidence", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--constraints", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--response", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--genome-fasta", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--gff3", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--model", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--exchange-map", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--corpus-directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    @click.option("--corpus-version")
    @click.option("--corpus-sha256")
    def init_project(
        organism: Path, medium: Path, out: Path | None,
        workspace: Path | None, program: str | None, case_id: str | None,
        evidence: Path | None, constraints: Path | None, response: Path | None,
        genome_fasta: Path | None, gff3: Path | None, model: Path | None,
        exchange_map: Path | None, corpus_directory: Path | None,
        corpus_version: str | None, corpus_sha256: str | None,
    ) -> None:
        """Validate, import and freeze one organism and user-supplied medium."""
        from microgrowagents.corpus import CorpusSelection
        from microgrowagents.projects import create_project

        if any(value is not None for value in (workspace, program, case_id)):
            if workspace is None or not program or not case_id or out is not None:
                raise click.ClickException("Use --workspace, --program and --case-id together, without --out")
            from microgrowagents.projects.models import Organism
            from microgrowagents.projects.workspace import OrganismWorkspace
            out = OrganismWorkspace.load(workspace).case_path(Organism.read(organism).id, program, case_id)
        elif out is None:
            raise click.ClickException("Specify --out or all three managed workspace options")

        selected = None
        if any(value is not None for value in (corpus_directory, corpus_version, corpus_sha256)):
            if corpus_directory is None or not corpus_version or not corpus_sha256:
                raise click.ClickException("All three corpus selection options are required")
            selected = CorpusSelection(corpus_directory, corpus_version, corpus_sha256)
        case = create_project(
            organism, medium, out, evidence_file=evidence, constraints_file=constraints,
            response_file=response, genome_fasta=genome_fasta, genome_gff3=gff3,
            model_file=model, exchange_file=exchange_map, corpus_selection=selected,
        )
        click.echo(json.dumps(case.validate(), indent=2))

    @group.command("validate-project")
    @click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    def validate_project(directory: Path) -> None:
        """Verify frozen inputs, case database and capability readiness."""
        from microgrowagents.projects import ProjectContext

        click.echo(json.dumps(ProjectContext.load(directory).validate(), indent=2))

    @group.command("recommend")
    @click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    def recommend(directory: Path) -> None:
        """Report admitted factor bounds and supplied composition; infer no growth optimum."""
        from microgrowagents.projects import ProjectContext

        result = ProjectContext.load(directory).recommend()
        if not result["success"]:
            raise click.ClickException(json.dumps(result, indent=2))
        click.echo(json.dumps(result, indent=2))

    @group.command("design")
    @click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    @click.option("--n", "n_samples", required=True, type=click.IntRange(min=2))
    @click.option("--seed", required=True, type=click.IntRange(min=0))
    @click.option("--run-id", required=True)
    @click.option("--method", type=click.Choice(["maxpro"]), default="maxpro", show_default=True)
    @click.option("--candidates", type=click.IntRange(min=2))
    @click.option("--candidate-method", type=click.Choice(["lhs", "sobol", "random"]), default="lhs")
    @click.option("--max-iterations", default=20, type=click.IntRange(min=1), show_default=True)
    @click.option("--replicates", default=1, type=click.IntRange(min=1))
    @click.option("--block-size", type=click.IntRange(min=1))
    @click.option("--blank-controls", default=0, type=click.IntRange(min=0))
    def design(
        directory: Path, n_samples: int, seed: int, run_id: str, method: str,
        candidates: int | None, candidate_method: str, max_iterations: int,
        replicates: int, block_size: int | None, blank_controls: int,
    ) -> None:
        """Archive a numeric design, complete compositions, candidates and sample identities."""
        from microgrowagents.projects import ProjectContext, design_project

        output = design_project(
            ProjectContext.load(directory), n_samples=n_samples, seed=seed, run_id=run_id,
            candidate_count=candidates, candidate_method=candidate_method,
            max_iterations=max_iterations, replicates=replicates, block_size=block_size,
            blank_controls=blank_controls,
        )
        click.echo(json.dumps({"success": True, "output": str(output), "method": method}, indent=2))

    @group.command("analyze-project")
    @click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    @click.option("--run-id", required=True)
    @click.option("--results", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--analysis-id", required=True)
    def analyze_project(directory: Path, run_id: str, results: Path, analysis_id: str) -> None:
        """Validate and summarize scalar responses under the declared assay contract."""
        from microgrowagents.projects import ProjectContext
        from microgrowagents.projects.responses import analyze_responses

        output = analyze_responses(ProjectContext.load(directory), run_id, results, analysis_id)
        click.echo(json.dumps({"success": True, "output": str(output)}, indent=2))

    @group.command("project-fba")
    @click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
    def project_fba(directory: Path) -> None:
        """Evaluate a supplied model with its explicit reviewed exchange limits."""
        from microgrowagents.projects import ProjectContext
        from microgrowagents.projects.assets import evaluate_model

        click.echo(json.dumps(evaluate_model(ProjectContext.load(directory)), indent=2))
