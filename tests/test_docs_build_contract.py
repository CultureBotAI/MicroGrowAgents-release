"""Regression tests for the warning-free published documentation contract."""

from pathlib import Path
import re

import yaml

from scripts.build_current_gaps import markdown_heading_anchor
from tests.release_tree import unless_shipped


REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_ROOT = REPO_ROOT / "docs"
MARKDOWN_LINK = re.compile(r"\]\(([^)]+)\)")
BASH_FENCE = re.compile(r"```bash\n(.*?)```", re.DOTALL)
CLI_INVOCATION = re.compile(
    r"^\s*(?:uv run )?(?:MicroGrowAgents|microgrowagents)\s+([a-z][a-z-]*)",
    re.MULTILINE,
)


def _mkdocs_config() -> dict:
    return yaml.safe_load((REPO_ROOT / "mkdocs.yml").read_text())


def _plugin_names() -> set[str]:
    plugins = _mkdocs_config()["plugins"]
    return {
        plugin if isinstance(plugin, str) else next(iter(plugin))
        for plugin in plugins
    }


def test_published_docs_use_only_deterministic_plugins():
    """The build must not execute notebooks or download JavaScript from a CDN."""
    assert _plugin_names() == {"search"}


def test_navigation_has_an_intentional_reader_facing_hierarchy():
    """The site navigation exposes the major reader journeys, not only Home."""
    labels = {
        item if isinstance(item, str) else next(iter(item))
        for item in _mkdocs_config()["nav"]
    }
    assert labels == {
        "Home",
        "Getting started",
        "User guides",
        "Architecture",
        "Provenance and reproducibility",
        "Contributing",
        "About",
    }


def test_architecture_overview_does_not_collide_with_static_index():
    """Markdown and the hand-built HTML architecture page need distinct outputs."""
    architecture = REPO_ROOT / "docs" / "architecture"
    assert (architecture / "overview.md").is_file()
    assert not (architecture / "README.md").exists()


def test_gap_links_match_mkdocs_heading_ids():
    """MkDocs preserves underscores in these generated heading identifiers."""
    assert (
        markdown_heading_anchor("gap:metric_heterogeneity_across_layers")
        == "metric_heterogeneity_across_layers"
    )


@unless_shipped(".github/workflows/main.yaml", ".github/workflows/deploy-docs.yaml")
def test_strict_docs_build_gates_ci_and_deployment():
    """A warning must fail both pull-request CI and Pages deployment."""
    main = (REPO_ROOT / ".github" / "workflows" / "main.yaml").read_text()
    deploy = (REPO_ROOT / ".github" / "workflows" / "deploy-docs.yaml").read_text()
    command = "just check-docs"
    assert command in main
    assert command in deploy
    assert deploy.index(command) < deploy.index("mkdocs gh-deploy")
    assert "mkdocs gh-deploy --strict" in deploy


def _packaged_cli_commands() -> set[str]:
    """The real, current command surface — introspected, not hardcoded, so this test
    cannot silently drift from the packaged CLI (#626).

    The CLI is a native Click group (#600 rewrote it from Typer), so no Typer->Click
    conversion is needed — `cli.commands` is already the real, live command registry.
    """
    import click

    from microgrowagents.cli import cli

    assert isinstance(cli, click.Group), "the packaged CLI must expose subcommands"
    return set(cli.commands.keys())


def test_docs_cli_examples_only_use_commands_the_packaged_cli_actually_has():
    """A doc that shows `uv run MicroGrowAgents <verb>` in a bash block must name a real
    packaged CLI command (#626) — `--help` needs no verb and is always fine; skills reached
    through `microgrowagents skill <name>` are a real, valid command (only the SKILL_NAME
    argument is unconstrained, since the skill registry is not part of this contract)."""
    commands = _packaged_cli_commands()
    violations: list[str] = []
    for document in DOCS_ROOT.rglob("*.md"):
        for block in BASH_FENCE.findall(document.read_text()):
            for verb in CLI_INVOCATION.findall(block):
                if verb not in commands:
                    violations.append(
                        f"{document.relative_to(REPO_ROOT)}: 'microgrowagents {verb}' "
                        f"is not a packaged command (have: {sorted(commands)})"
                    )
    assert violations == []


def test_relative_links_stay_inside_the_published_docs_tree():
    """Root repository files must use web URLs because Pages does not publish them."""
    escaped: list[str] = []
    docs_root = DOCS_ROOT.resolve()
    for document in DOCS_ROOT.rglob("*.md"):
        for target in MARKDOWN_LINK.findall(document.read_text()):
            path = target.split("#", 1)[0]
            if not path or "://" in path or path.startswith(("#", "mailto:")):
                continue
            resolved = (document.parent / path).resolve()
            if not resolved.is_relative_to(docs_root):
                escaped.append(f"{document.relative_to(REPO_ROOT)} -> {target}")
    assert escaped == []
