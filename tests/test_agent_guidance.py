"""Repository instruction architecture must stay coherent (#602)."""

from pathlib import Path
import re
import subprocess

import pytest

from tests.release_tree import unless_shipped


REPO = Path(__file__).resolve().parents[1]
CANONICAL = REPO / "AGENTS.md"


def _tracked_symlinks() -> set[Path]:
    index = subprocess.run(
        ["git", "ls-files", "-s"],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    return {REPO / line.split(maxsplit=3)[3] for line in index if line.startswith("120000 ")}


def test_root_agents_is_canonical_and_tracked_symlinks_resolve() -> None:
    assert CANONICAL.is_file()
    for symlink in _tracked_symlinks():
        assert symlink.is_symlink(), symlink
        symlink.resolve(strict=True)


@pytest.mark.parametrize("adapter", [
    pytest.param(".claude/copilot-instructions.md", id="claude"),
    # The public clean tree leaves out .github/ (#1607); only this adapter goes with it.
    pytest.param(".github/copilot-instructions.md", id="github",
                 marks=unless_shipped(".github/copilot-instructions.md")),
])
def test_adapter_is_a_tracked_symlink_to_the_canonical_guide(adapter: str) -> None:
    path = REPO / adapter
    assert path in _tracked_symlinks()
    assert path.resolve(strict=True) == CANONICAL.resolve()


def test_stale_docs_agent_copy_is_absent() -> None:
    assert not (REPO / "docs" / "AGENTS.md").exists()


def test_testing_claims_match_just_recipes() -> None:
    guidance = (REPO / "AGENTS.md").read_text()
    justfile = (REPO / "justfile").read_text()

    assert "`just test` does **not** run doctests or integration tests" in guidance
    assert "`just test-full` adds integration tests, but still not doctests" in guidance
    assert "`just doctest` runs doctests explicitly" in guidance
    assert re.search(r"^test:.*\bpytest\b", justfile, re.MULTILINE)
    assert re.search(r"^test-full:\s+test\s+pytest-integration\s*$", justfile, re.MULTILINE)
    assert re.search(r"^doctest(?:\s+[^:]*)?:\s*$", justfile, re.MULTILINE)


def test_instruction_files_contain_no_known_template_or_mutable_state_residue() -> None:
    combined = "\n".join(
        (REPO / path).read_text()
        for path in ("AGENTS.md", "CLAUDE.md")
    )
    prohibited = (
        "my_awesome_tool",
        "monarch-initiative.github.io/my-awesome-tool",
        "Overall Compliance:",
        "Citation coverage:",
        "CORRECTED 20",
        "doctest prompts across",
        "Pareto winners",
    )

    for marker in prohibited:
        assert marker not in combined


def _extract_justfile_recipe_descriptions(path: Path) -> dict[str, str]:
    """Return mapping of public recipe name -> final comment line immediately above it."""
    descriptions: dict[str, str] = {}
    pending_comments: list[str] = []
    recipe_re = re.compile(r"^([a-zA-Z][a-zA-Z0-9_-]*)(?:\s+[^:]*)?:(?!=)")
    for raw in path.read_text().splitlines():
        stripped = raw.strip()
        if stripped.startswith("#"):
            pending_comments.append(stripped.lstrip("#").strip())
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            continue
        if not raw or raw[0].isspace() or stripped.startswith(("set ", "import ", "shebang ")):
            pending_comments.clear()
            continue
        match = recipe_re.match(raw)
        if match:
            name = match.group(1)
            descriptions[name] = pending_comments[-1] if pending_comments else ""
        pending_comments.clear()
    return descriptions


def test_just_list_descriptions_are_complete_summaries() -> None:
    """Every documented recipe in `just --list` must show a summary, not a wrapped fragment (#704)."""
    import shutil

    descriptions: dict[str, str] = {}
    for filename in ("justfile", "project.justfile"):
        descriptions.update(_extract_justfile_recipe_descriptions(REPO / filename))

    # Recipes whose comment blocks were previously separated from their headers.
    must_be_documented = (
        "gaps",
        "hash-kg-artifacts",
        "publish-gdoc",
        "refit-arsenazo-calibration",
        "review-gap-standing",
        "verify-frozen-baseline",
        "audit-closed-gaps",
        "check-gap-docs",
        "trace-session",
    )
    missing = [name for name in must_be_documented if not descriptions.get(name)]
    assert not missing, f"Recipes missing summary descriptions: {missing}"

    fragment_prefixes = ("Outputs to:", "SAME ", "LICENSE ")
    bad_descriptions = {
        name: desc
        for name, desc in descriptions.items()
        if desc and (not re.match(r"^[A-Z]", desc) or desc.startswith(fragment_prefixes))
    }
    assert not bad_descriptions, (
        f"Recipes with mid-sentence fragment descriptions (#704): {bad_descriptions}"
    )

    if shutil.which("just") is not None:
        listed = subprocess.run(
            ["just", "--justfile", str(REPO / "justfile"), "--list"],
            cwd=REPO,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        list_fragments = []
        for line in listed:
            if "#" not in line:
                continue
            desc = line.split("#", 1)[1].strip()
            if not re.match(r"^[A-Z]", desc) or desc.startswith(fragment_prefixes):
                list_fragments.append(line.strip())
        assert not list_fragments, (
            f"`just --list` still contains mid-sentence fragments (#704): {list_fragments}"
        )

