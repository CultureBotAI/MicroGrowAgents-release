"""#2353: a reader of the public release can follow the setup texts.

The code is developed in a private repository and released from a public one. A command or a
message that names the private one ends in "not found" for a public reader, so every install
command in the shipped texts and in the package's own messages names the public repository.
Issue and pull-request links to the development repository are provenance and stay (#1602).

Since the name swap of 2026-12-26 (#2362) the public repository is `CultureBotAI/MicroGrowAgents`
and the private one `CultureBotAI/MicroGrowAgents-dev`.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

from microgrowagents._optional import OptionalDependencyError, import_optional

REPO = Path(__file__).resolve().parents[1]
PUBLIC = "https://github.com/CultureBotAI/MicroGrowAgents"
#: The development repository's name, not followed by the rest of a longer name.
_PRIVATE = r"CultureBotAI/MicroGrowAgents-dev(?:\.git)?(?![\w.-]*\w)"
#: Commands that fetch code: clone, install from Git, download a release file.
FETCHES_FROM_PRIVATE = re.compile(
    rf"git clone\b[^\n]*{_PRIVATE}"
    rf"|git\+(?:https|ssh)://[^\s\"']*{_PRIVATE}"
    rf"|gh (?:release download|repo clone)\b[^\n]*{_PRIVATE}"
    r"|(?:curl|wget)\b[^\n]*CultureBotAI/MicroGrowAgents-dev/(?:releases|archive)/"
)
SETUP_PAGES = ("README.md", "docs/GETTING_STARTED.md", "docs/NEW_PROJECT_SETUP.md")


def _shipped_texts() -> list[Path]:
    return [
        REPO / "README.md",
        *sorted((REPO / "docs").rglob("*.md")),
        *sorted((REPO / "src").rglob("*.py")),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "git clone https://github.com/CultureBotAI/MicroGrowAgents-dev.git",
        "git clone --depth 1 https://github.com/CultureBotAI/MicroGrowAgents-dev",
        'uv pip install "microgrowagents[kg] @ git+https://github.com/CultureBotAI/MicroGrowAgents-dev.git"',
        "gh release download v1.0.0 -R CultureBotAI/MicroGrowAgents-dev -p '*.whl'",
        "curl -L -O https://github.com/CultureBotAI/MicroGrowAgents-dev/releases/download/v1.0.0/a.tar.gz",
    ],
)
def test_a_command_that_fetches_from_the_private_repository_is_found(line: str) -> None:
    assert FETCHES_FROM_PRIVATE.search(line)


@pytest.mark.parametrize(
    "line",
    [
        f"git clone {PUBLIC}.git",
        f'uv pip install "microgrowagents @ git+{PUBLIC}.git"',
        f"curl -L -O {PUBLIC}/archive/refs/tags/v1.3.0.tar.gz",
        "see https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1602",
        "Collaborators clone `CultureBotAI/MicroGrowAgents-dev`, the development repository.",
    ],
)
def test_a_public_command_or_a_provenance_link_is_not(line: str) -> None:
    assert not FETCHES_FROM_PRIVATE.search(line)


def test_no_shipped_command_fetches_from_the_private_repository() -> None:
    found = [
        f"{path.relative_to(REPO).as_posix()}:{number}"
        for path in _shipped_texts()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if FETCHES_FROM_PRIVATE.search(line)
    ]
    assert found == []


def test_the_address_is_the_one_zenodo_is_given() -> None:
    related = json.loads((REPO / ".zenodo.json").read_text(encoding="utf-8"))["related_identifiers"]
    assert PUBLIC in {entry["identifier"] for entry in related}


@pytest.mark.parametrize("page", SETUP_PAGES)
def test_each_setup_page_says_how_to_clone_the_public_repository(page: str) -> None:
    text = (REPO / page).read_text(encoding="utf-8")
    assert f"git clone {PUBLIC}.git\ncd MicroGrowAgents\n" in text


def test_the_missing_extra_message_names_the_public_repository() -> None:
    with pytest.raises(OptionalDependencyError) as caught:
        import_optional("no_such_module_2353", "analysis")
    assert f'"microgrowagents[analysis] @ git+{PUBLIC}.git"' in str(caught.value)


def test_the_readme_has_no_badge_or_site_only_the_development_repository_serves() -> None:
    """Both badges and the documentation site answer 404 to a reader without access."""
    text = (REPO / "README.md").read_text(encoding="utf-8")
    assert "badge.svg" not in text
    assert "culturebotai.github.io" not in text.lower()


def test_the_readme_links_to_no_local_only_output() -> None:
    """Nothing under `outputs/` is in Git, so a link into it is dead in every clone."""
    text = (REPO / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"\]\((outputs/[^)#\s]+)", text) == []


@pytest.mark.parametrize("page", SETUP_PAGES)
def test_each_setup_page_says_that_the_private_downloads_do_not_work_there(page: str) -> None:
    """`just download` meets placeholders in the public copy, whoever has access (#1602, #2357)."""
    text = (REPO / page).read_text(encoding="utf-8")
    assert re.search(r"(?m)^just download(?: |$)", text)
    prose = " ".join(re.sub(r"(?m)^>", "", text).split())
    note = re.search(r"In the public (?:copy|release)\b.{0,300}", prose)
    assert note and "#1602" in note[0] and "`just download`" in note[0]
    assert "DATABASE_SNAPSHOT.md#not-part-of-the-public-release" in text
