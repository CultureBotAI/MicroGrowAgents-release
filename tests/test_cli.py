"""Contract tests for the single packaged command tree (#600)."""

from importlib import metadata
import importlib.util
from pathlib import Path

import click
from click.testing import CliRunner
import pytest

from microgrowagents import cli as cli_module


EXPECTED_COMMANDS = {
    "analyze",
    "compare-media",
    "download",
    "gen-media-conc",
    "kg-pathway",
    "kg-query",
    "list-skills",
    "load-data",
    "query",
    "sensitivity",
    "skill",
}


def test_both_console_scripts_use_the_packaged_cli() -> None:
    """Both released executable names must resolve to the same packaged entry point."""
    scripts = {
        entry.name: entry.value
        for entry in metadata.distribution("microgrowagents").entry_points
        if entry.group == "console_scripts"
    }

    assert scripts["microgrowagents"] == "microgrowagents.cli:main"
    assert scripts["MicroGrowAgents"] == "microgrowagents.cli:main"


def test_root_run_script_is_only_a_compatibility_wrapper() -> None:
    """The checkout helper must dispatch to, not duplicate, the packaged command tree."""
    run_path = Path(__file__).resolve().parents[1] / "run.py"
    spec = importlib.util.spec_from_file_location("microgrowagents_run_wrapper", run_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main is cli_module.main


def test_help_discovers_application_commands_without_template_greeting() -> None:
    """The installed surface owns the real commands and contains no greeting demo."""
    result = CliRunner().invoke(cli_module.cli, ["--help"])

    assert result.exit_code == 0, result.output
    assert EXPECTED_COMMANDS <= set(cli_module.cli.commands)
    assert "Name of the person to greet" not in result.output
    assert "Hello," not in result.output


def test_version_option_uses_installed_distribution_metadata() -> None:
    """Version reporting must work without importing an unpackaged root module."""
    result = CliRunner().invoke(cli_module.cli, ["--version"])

    assert result.exit_code == 0, result.output
    assert metadata.version("microgrowagents") in result.output


def test_representative_load_data_command_succeeds(monkeypatch, tmp_path: Path) -> None:
    """A packaged application command invokes its lazily imported implementation."""
    calls = []

    def fake_load_data(data_dir, db_path, force, chebi_owl_path=None, *, require_new=False):
        calls.append((data_dir, db_path, force, chebi_owl_path, require_new))

    monkeypatch.setattr("microgrowagents.database.loader.load_data", fake_load_data)
    result = CliRunner().invoke(
        cli_module.cli,
        ["load-data", "--data-dir", str(tmp_path), "--db-path", "result.duckdb", "--force"],
    )

    assert result.exit_code == 0, result.output
    assert calls == [(str(tmp_path), "result.duckdb", True, None, True)]


def test_unknown_command_and_missing_input_exit_nonzero() -> None:
    """Click usage failures and command-level missing input are both real failures."""
    runner = CliRunner()

    unknown = runner.invoke(cli_module.cli, ["not-a-command"])
    missing = runner.invoke(cli_module.cli, ["sensitivity"])

    assert unknown.exit_code == 2
    assert missing.exit_code != 0
    assert "QUERY or --input-file" in missing.output


def test_agent_reported_failure_exits_nonzero(monkeypatch) -> None:
    """A structured agent failure must not be converted into exit status zero."""

    class FailingSQLAgent:
        def __init__(self, _db_path):
            pass

        def run(self, _query, max_rows):
            return {"success": False, "error": f"synthetic failure ({max_rows})"}

    monkeypatch.setattr("microgrowagents.agents.sql_agent.SQLAgent", FailingSQLAgent)
    result = CliRunner().invoke(cli_module.cli, ["query", "select 1"])

    assert result.exit_code == 1
    assert "synthetic failure" in result.output


def test_verbose_preserves_runtime_traceback(monkeypatch) -> None:
    """Unexpected runtime errors are concise by default and re-raised under --verbose."""

    class ExplodingSQLAgent:
        def __init__(self, _db_path):
            pass

        def run(self, _query, max_rows):
            raise RuntimeError(f"synthetic runtime failure ({max_rows})")

    monkeypatch.setattr("microgrowagents.agents.sql_agent.SQLAgent", ExplodingSQLAgent)
    runner = CliRunner()

    concise = runner.invoke(cli_module.cli, ["query", "select 1"])
    verbose = runner.invoke(cli_module.cli, ["--verbose", "query", "select 1"])

    assert concise.exit_code == 1
    assert "synthetic runtime failure" in concise.output
    assert not isinstance(concise.exception, RuntimeError)
    assert verbose.exit_code == 1
    assert isinstance(verbose.exception, RuntimeError)


@pytest.mark.parametrize("command", sorted(EXPECTED_COMMANDS))
@pytest.mark.parametrize("verbose", [False, True])
def test_every_application_subcommand_help_exits_successfully(command, verbose) -> None:
    """Help is successful Click control flow, including below the root group (#1081)."""
    args = (["--verbose"] if verbose else []) + [command, "--help"]
    result = CliRunner().invoke(cli_module.cli, args)

    assert result.exit_code == 0, result.output
    assert "Usage:" in result.output
    assert "Error: 0" not in result.output


@pytest.mark.parametrize("code", [0, 2, 7])
@pytest.mark.parametrize("verbose", [False, True])
def test_command_requested_exit_status_is_preserved(monkeypatch, tmp_path, code, verbose) -> None:
    """An explicit context exit keeps its status instead of becoming a runtime error."""
    calls = []

    def exit_from_loader(*args, **kwargs):
        calls.append(code)
        click.get_current_context().exit(code)

    monkeypatch.setattr("microgrowagents.database.loader.load_data", exit_from_loader)
    args = (["--verbose"] if verbose else []) + ["load-data", "--data-dir", str(tmp_path)]
    result = CliRunner().invoke(cli_module.cli, args)

    assert calls == [code]
    assert result.exit_code == code, result.output
    assert "Error:" not in result.output
