"""#2362: every address names the repository it means, after the two repositories swapped names.

The private development repository is `CultureBotAI/MicroGrowAgents-dev`; the public one takes
the name `CultureBotAI/MicroGrowAgents`. GitHub stops redirecting an old name once it is used
again, so a link to a development issue that kept the plain name would open the public
repository instead. Issue, pull-request, tag and commit links therefore carry `-dev`, and a file
link with the plain name has to lead to a file that this tree holds.
"""

from __future__ import annotations

from functools import lru_cache
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
from types import ModuleType
from urllib.parse import unquote

import pytest

REPO = Path(__file__).resolve().parents[1]
NAME = r"CultureBotAI/MicroGrowAgents(?![\w-])"
#: Tags of the public repository. Its first is `v1.3.0` (#1603); the release steps add the later
#: ones. A link at one of them is answered by the public repository, so it keeps the plain name (#2367).
PUBLIC_TAGS = ("v1.3.0",)
_PUBLIC_TAG = "|".join(re.escape(tag) for tag in PUBLIC_TAGS)
#: Numbered issues and pull requests, commits, comparisons, CI runs and the development release tags.
DEVELOPMENT_ONLY = re.compile(
    rf"{NAME}/(?:(?:issues|pull)/\d|commit/|compare/|actions/|releases/tag/(?!(?:{_PUBLIC_TAG})(?![\w.-])))"
)
OTHER_REF = re.compile(rf"{NAME}/(?:blob|tree|raw)/(?!(?:main|{_PUBLIC_TAG})/)[^\s)>\"'`\]]+")
FILE_ON_MAIN = re.compile(rf"{NAME}/(?:blob|tree|raw)/(?:main|{_PUBLIC_TAG})/([^\s)>\"'`\]#?]+)")
FORMER_PUBLIC_NAME = "MicroGrowAgents-release"

#: Files whose current SHA-256, or Git blob id, is recorded in another tracked record. Their bytes
#: stay, so the links in them keep the address they had; a reader adds `-dev` (#2362).
RECORDED_BYTES = frozenset(
    {
        "pyproject.toml",
        "scripts/check_round3_inclusion_gate.py",
        "provenance/prereg/amendment_v1_2.md",
        "provenance/prereg/amendment_v1_3.md",
        *(f"provenance/prereg/amendment_codex_v2_2_{n}.md" for n in range(2, 9)),
        "provenance/prereg/references/r0_mp_plus_design_v1.json",
        "provenance/license_audit/20261019/component-material-matrix/packet/shards/notice_components-0001.json",
        "provenance/license_audit/20261019/header-package-notices/payload/receipt.json",
        "provenance/license_audit/20261019/header-package-notices/recipe.json",
        "provenance/license_audit/20261019/header-package-notices/selection.json",
        "provenance/license_audit/20261019/upstream-acquisition-inventory/candidate-profile.toml",
        *(
            f"provenance/license_audit/20261019/{folder}/README.md"
            for folder in (
                "debian-headers",
                "header-crosswalk",
                "header-package-notices",
                "incorporation",
                "notice-collection",
                "notice-review",
                "numerical-source-notices",
                "remaining-native-notices",
            )
        ),
    }
)
#: Tests and scripts that hold old or private addresses as examples to recognise.
HOLDS_EXAMPLES = frozenset(
    {
        "tests/test_repository_addresses_2362.py",
        "scripts/adhoc/rewrite_repository_addresses_20261226.py",
    }
)
#: Pages that record the release's history under its former name.
RECORDS_THE_FORMER_NAME = frozenset({"docs/PUBLIC_RELEASE_CLEAN_TREE.md", "docs/RELEASE_CONTENT_POLICY_AUDIT.md"})
_SKIPPED_FOLDERS = frozenset(
    {".git", ".venv", "node_modules", "site", "tmp", ".temp", "data", "outputs", "build", "dist"}
)


def _paths() -> list[str]:
    """Tracked files in a Git checkout; every file outside local folders in an unpacked tree."""
    if (REPO / ".git").exists():
        listed = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True)
        return [name for name in listed.stdout.decode("utf-8").split("\0") if name]
    found: list[str] = []
    for folder, subfolders, names in os.walk(REPO):
        subfolders[:] = [s for s in subfolders if s not in _SKIPPED_FOLDERS and not s.startswith("__pycache__")]
        found.extend((Path(folder) / name).relative_to(REPO).as_posix() for name in names)
    return found


@lru_cache(maxsize=1)
def _texts_that_name_a_repository() -> dict[str, str]:
    texts = {}
    for name in sorted(_paths()):
        path = REPO / name
        if name == "RELEASE_MANIFEST.json" or path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if "MicroGrowAgents" in text:
            texts[name] = text
    return texts


def _lines(pattern: re.Pattern[str], skip: frozenset[str]) -> list[str]:
    return [
        f"{name}:{number}"
        for name, text in _texts_that_name_a_repository().items()
        if name not in skip
        for number, line in enumerate(text.splitlines(), 1)
        if pattern.search(line)
    ]


@pytest.mark.parametrize(
    "link",
    [
        "https://github.com/CultureBotAI/MicroGrowAgents/issues/1602",
        "https://github.com/CultureBotAI/MicroGrowAgents/pull/2361",
        "https://github.com/CultureBotAI/MicroGrowAgents/commit/8306f352",
        "https://github.com/CultureBotAI/MicroGrowAgents/releases/tag/v1.0.0",
        "https://github.com/CultureBotAI/MicroGrowAgents/releases/tag/v1.3.0-rc1",
    ],
)
def test_a_link_that_only_the_development_repository_can_answer_is_found(link: str) -> None:
    assert DEVELOPMENT_ONLY.search(link)


@pytest.mark.parametrize(
    "link",
    [
        "https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1602",
        "https://github.com/CultureBotAI/MicroGrowAgents/issues",
        "https://github.com/CultureBotAI/MicroGrowAgents/blob/main/README.md",
        "https://github.com/CultureBotAI/MicroGrowAgents",
        "https://github.com/CultureBotAI/MicroGrowAgents/pulls/",
        "https://github.com/CultureBotAI/MicroGrowAgents/releases/tag/v1.3.0",
    ],
)
def test_a_development_address_or_a_public_page_is_not(link: str) -> None:
    assert not DEVELOPMENT_ONLY.search(link)


def test_the_contributor_guide_says_where_collaborators_file_their_issues() -> None:
    """#2364: its tracker links are the public repository's, so it has to name the other one too."""
    guide = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert re.search(rf"^\[issues\]: https://github\.com/{NAME}/issues/$", guide, re.M)
    assert re.search(rf"^\[pulls\]: https://github\.com/{NAME}/pulls/$", guide, re.M)
    assert re.search(r"Collaborators[^.]*`CultureBotAI/MicroGrowAgents-dev`[^.]*\bthere\b", guide)


def test_a_file_link_at_a_public_tag_is_public_and_one_at_another_ref_is_not() -> None:
    """#2367: the public repository holds `main` and its own release tags, and nothing else."""
    plain = "https://github.com/CultureBotAI/MicroGrowAgents"
    assert not OTHER_REF.search(f"{plain}/blob/v1.3.0/README.md")
    assert FILE_ON_MAIN.findall(f"{plain}/blob/v1.3.0/README.md") == ["README.md"]
    assert OTHER_REF.search(f"{plain}/blob/v1.0.0/README.md")
    assert OTHER_REF.search(f"{plain}/tree/a3b18b2/provenance/prereg")
    assert OTHER_REF.search(f"{plain}/blob/v1.3.0-rc1/README.md")


def test_issue_pull_request_and_commit_links_name_the_development_repository() -> None:
    assert _lines(DEVELOPMENT_ONLY, RECORDED_BYTES | HOLDS_EXAMPLES) == []


def test_links_to_tags_and_commits_of_files_name_the_development_repository() -> None:
    """The public repository has no history: only `main` exists there under the plain name."""
    assert _lines(OTHER_REF, RECORDED_BYTES | HOLDS_EXAMPLES) == []


def _script(name: str) -> ModuleType:
    path = REPO / "scripts" / "adhoc" / name
    spec = importlib.util.spec_from_file_location(f"{path.stem}_2362", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def _public_files() -> tuple[frozenset[str], frozenset[str]]:
    """The files and folders a public reader finds.

    In the development checkout that is what the clean-tree builder plans to keep, not the working
    tree: a withheld file exists here and is absent there (#2366). In a public tree it is the tree.
    """
    builder = _script("build_public_clean_tree_20261116.py")
    names = _paths()
    if (REPO / ".git").exists() and not (REPO / builder.MANIFEST).is_file():
        registry = json.loads((REPO / builder.REGISTRY).read_text(encoding="utf-8"))
        names = [path for _, _, path in builder.plan([("100644", "0" * 40, name) for name in names], registry)["kept"]]
    folders = {parent.as_posix() for name in names for parent in Path(name).parents} - {"."}
    return frozenset(names), frozenset(folders)


def test_the_public_file_list_leaves_out_what_the_public_tree_withholds() -> None:
    """#2366: the CI files do not ship (#1607), although the development checkout holds them."""
    files, folders = _public_files()
    assert "README.md" in files and "docs" in folders
    assert not any(name.startswith(".github/") for name in files)
    assert ".github" not in folders


def test_a_file_link_with_the_public_name_leads_to_a_file_of_the_public_tree() -> None:
    files, folders = _public_files()
    missing = [
        f"{name}: {target}"
        for name, text in _texts_that_name_a_repository().items()
        if name not in HOLDS_EXAMPLES
        for target in FILE_ON_MAIN.findall(text)
        if (shown := unquote(target).rstrip(".,;:/")) not in files and shown not in folders
    ]
    assert missing == []


def test_only_the_release_history_uses_the_former_public_name() -> None:
    named = sorted(
        name
        for name, text in _texts_that_name_a_repository().items()
        if FORMER_PUBLIC_NAME in text and name not in HOLDS_EXAMPLES | RECORDS_THE_FORMER_NAME
    )
    assert named == []


def test_the_recorded_files_are_not_rewritten() -> None:
    """A file listed as fixed still has the old address, or the list has gone stale."""
    stale = sorted(
        name
        for name in RECORDED_BYTES
        if (REPO / name).is_file() and "CultureBotAI/MicroGrowAgents-dev" in (REPO / name).read_text(encoding="utf-8")
    )
    assert stale == []


def test_the_private_locator_scan_counts_the_development_address() -> None:
    pattern = _script("scan_clean_tree_private_locators_20261117.py").CLASSES["private_repo_link"]
    assert pattern.search("https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1602")
    assert pattern.search("https://github.com/CultureBotAI/MicroGrowAgents/issues/1457")  # old form, in a recorded file
    assert not pattern.search("https://github.com/CultureBotAI/MicroGrowAgents/blob/main/README.md")
    assert not pattern.search("https://github.com/CultureBotAI/MicroGrowAgents-development")


@pytest.mark.parametrize(
    ("script", "pattern_of"),
    [
        ("scan_clean_tree_private_locators_20261117.py", lambda module: module.CLASSES["private_repo_link"]),
        ("check_outside_links_20261225.py", lambda module: module.PRIVATE),
    ],
    ids=["private-locator scan", "outside-link check"],
)
def test_the_checks_of_the_public_tree_tell_a_public_release_tag_from_a_development_one(script, pattern_of) -> None:
    """#2367: a link to the public release must not be counted as a private address."""
    pattern = pattern_of(_script(script))
    assert not pattern.search("https://github.com/CultureBotAI/MicroGrowAgents/releases/tag/v1.3.0")
    assert pattern.search("https://github.com/CultureBotAI/MicroGrowAgents/releases/tag/v1.0.0")
    assert pattern.search("https://github.com/CultureBotAI/MicroGrowAgents/pull/2361")
