"""Packaged organism-independent software examples, with no biological validation."""

from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from microgrowagents.projects.models import ProjectError


def export_example(organism: str, output: Path) -> None:
    """Write editable example inputs into a new directory without network access."""
    if organism not in {"ecoli", "bacillus"}:
        raise ProjectError("Available software examples: ecoli, bacillus")
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise ProjectError(f"Example output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    resources = files(__package__)
    with TemporaryDirectory(prefix=".mga-example-", dir=output.parent) as temporary:
        staged = Path(temporary) / "inputs"
        staged.mkdir()
        for source, target in ((f"{organism}.yaml", "organism.yaml"),
                               ("medium.yaml", "medium.yaml"),
                               ("constraints.yaml", "constraints.yaml"),
                               ("response.yaml", "response.yaml")):
            (staged / target).write_bytes(resources.joinpath(source).read_bytes())
        if output.exists():
            raise ProjectError(f"Example output already exists: {output}")
        staged.rename(output)
