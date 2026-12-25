"""#952: the PyPI workflow must never publish a private repository by accident."""

import re
from pathlib import Path

import yaml

from microgrowagents.cli import cli
from tests.release_tree import unless_shipped

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "pypi-publish.yaml"
PUBLISH_ACTION = "pypa/gh-action-pypi-publish"
#: Pinned exactly, so a weakened guard (`|| true`, a negation) cannot pass (#970).
REFUSAL = "github.event.repository.visibility != 'public' || !startsWith(github.ref, 'refs/tags/v')"
#: A CLI invocation: the command word, any leading options, then the subcommand.
INVOCATION = re.compile(
    r"(?m)(?:^|[ \t/])(?:microgrowagents|MicroGrowAgents)((?:[ \t]+--?[\w-]+)*)[ \t]+([a-z][\w-]*)"
)


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _publishing_jobs() -> list[dict]:
    return [
        job
        for job in _workflow()["jobs"].values()
        if any(PUBLISH_ACTION in step.get("uses", "") for step in job["steps"])
    ]


@unless_shipped(".github/workflows/pypi-publish.yaml")
def test_publishing_is_manual_only():
    """Creating a GitHub release must not publish; publishing is a deliberate dispatch."""
    workflow = _workflow()
    # YAML 1.1 reads the bare key `on` as boolean True; the value may be a name, list or map.
    triggers = workflow.get("on", workflow.get(True))
    names = {triggers} if isinstance(triggers, str) else set(triggers)
    assert names == {"workflow_dispatch"}


@unless_shipped(".github/workflows/pypi-publish.yaml")
def test_every_publishing_job_first_refuses_a_private_repo_or_untagged_ref():
    """The refusal is the first step and fails the run visibly (#970, #971)."""
    jobs = _publishing_jobs()
    assert jobs, "the workflow should still contain its publishing job"
    for job in jobs:
        assert "if" not in job, "a job-level condition skips silently and reports success"
        refusal = job["steps"][0]
        assert refusal.get("if") == REFUSAL
        assert refusal["run"].rstrip().endswith("exit 1")


@unless_shipped(".github/workflows/pypi-publish.yaml")
def test_smoke_test_invokes_only_real_cli_commands():
    """The smoke test called `run`, a subcommand the CLI dropped in #613 (#972)."""
    subcommands = {
        match.group(2)
        for job in _workflow()["jobs"].values()
        for step in job["steps"]
        for match in INVOCATION.finditer(step.get("run", ""))
    }
    assert subcommands, "the smoke test should exercise at least one subcommand"
    assert subcommands <= set(cli.commands)


def test_invocation_pattern_catches_stale_calls_hidden_behind_options():
    """The extractor must see through options and missing `bin/` prefixes (#972)."""
    stale = [
        '.release-venv/bin/microgrowagents --verbose run Release',
        'uv run --no-project --with "$WHEEL" microgrowagents run Release',
        'test "$(.release-venv/bin/MicroGrowAgents run Release)" = "Hello, Release!"',
    ]
    assert [match.group(2) for line in stale for match in INVOCATION.finditer(line)] == ["run"] * 3
    assert not INVOCATION.findall("import microgrowagents\nmicrogrowagents.__version__")
