"""The gate that catches a broken relative link — and proof it can fail.

Written after the 2026-07-31 document move broke eight links while every existing gate
passed. The move rewrote link LABELS and left the TARGETS, so the rendered text named the
right file and the link went nowhere. Nothing in the repository read rendered markdown.

The properties that matter, in the order they were learned:

1. **It fires on a target that does not exist**, including one that escapes the repo — the
   usual symptom of a `../` that was correct one directory level ago.
2. **It does not fire on things that are not broken.** A link checker that reports external
   URLs it cannot reach, or local-only artifacts that are absent by policy, is one that gets
   switched off. That is the failure mode to design against, not under-reporting.
3. **An anchor has to work wherever the page is read** (#2325). GitHub and the built site
   derive a heading's anchor by different rules. `check_anchors` applies GitHub's to every
   tracked page; the strict docs build applies the site's to the pages the site publishes.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10, which the package still supports
    import tomli as tomllib

from microgrowagents.analysis.markdown_links import (
    check_anchors,
    check_file,
    extract_targets,
    is_checkable,
    page_anchors,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


#: For the tests that read this repository's own Git index or tracked `.gitignore` rules. A
#: tree unpacked from a release archive has no `.git`: there they skip with this reason
#: instead of failing on Git's exit status 128 (#1867). The condition is the absence of
#: `.git`, not any Git failure, so a broken Git in a real checkout still fails them (#1872).
#: CI runs them in a checkout, and its `just check-links` step refuses outright outside one,
#: so the skip cannot hide a broken link.
needs_git_checkout = pytest.mark.skipif(
    not (REPO_ROOT / ".git").exists(),
    reason="not a Git checkout of this repository (no .git): the test reads Git's index or "
    "its tracked .gitignore rules (#1867)",
)


def _write(tmp_path: Path, name: str, text: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def test_a_missing_target_is_reported(tmp_path):
    doc = _write(tmp_path, "a.md", "see [the thing](missing.md)")
    broken = check_file(doc, tmp_path)
    assert [b.target for b in broken] == ["missing.md"]


def test_an_existing_target_is_not_reported(tmp_path):
    _write(tmp_path, "there.md", "hi")
    doc = _write(tmp_path, "a.md", "see [the thing](there.md)")
    assert check_file(doc, tmp_path) == []


def test_a_symlinked_markdown_file_resolves_links_from_its_target_directory(tmp_path: Path) -> None:
    """`.claude/copilot-instructions.md` -> `../AGENTS.md` (#1522, #1541)."""
    _write(tmp_path, "STATUS.md", "hi")
    _write(tmp_path, "docs/PROVENANCE_MANIFEST.md", "hi")
    target = _write(
        tmp_path,
        "AGENTS.md",
        "[status](STATUS.md) [manifest](docs/PROVENANCE_MANIFEST.md) [bad](missing.md)",
    )
    alias = tmp_path / ".claude/copilot-instructions.md"
    alias.parent.mkdir(parents=True, exist_ok=True)
    alias.symlink_to(Path("..") / target.name)
    assert [(b.source, b.target, b.resolved) for b in check_file(alias, tmp_path)] == [
        (alias, "missing.md", (tmp_path / "missing.md").resolve()),
    ]


def test_a_symlinked_markdown_file_outside_repo_does_not_resolve_from_external_dir(
    tmp_path: Path,
) -> None:
    """A symlink escaping `repo` must not resolve relative links against an outside directory (#1541, #1545)."""
    outside = tmp_path / "outside"
    _write(outside, "secret.md", "external")
    external_doc = _write(outside, "external.md", "[s](secret.md) [back](../repo/existing.md)")
    repo = tmp_path / "repo"
    _write(repo, "existing.md", "inside")
    alias = repo / "sub/alias.md"
    alias.parent.mkdir(parents=True, exist_ok=True)
    alias.symlink_to(external_doc)
    assert [(b.source, b.target, b.resolved) for b in check_file(alias, repo)] == [
        (alias, "secret.md", (repo / "sub/secret.md").resolve()),
        (alias, "../repo/existing.md", (repo / "repo/existing.md").resolve()),
    ]


def test_the_exact_regression_that_motivated_this_gate(tmp_path):
    """Label says docs/X, target says X, and the file is under docs/."""
    _write(tmp_path, "docs/PROVENANCE_MANIFEST.md", "hi")
    doc = _write(tmp_path, "STATUS.md", "[`docs/PROVENANCE_MANIFEST.md`](PROVENANCE_MANIFEST.md)")
    assert [b.target for b in check_file(doc, tmp_path)] == ["PROVENANCE_MANIFEST.md"]


def test_a_target_that_escapes_the_repository_is_reported(tmp_path):
    """`../NEXT_TASKS.md` from the root was correct while the file lived in docs/."""
    doc = _write(tmp_path, "STATUS.md", "[next](../NEXT_TASKS.md)")
    assert [b.target for b in check_file(doc, tmp_path)] == ["../NEXT_TASKS.md"]


@pytest.mark.parametrize("target", [
    "https://example.com/x.md", "http://example.com", "mailto:a@b.c", "#a-heading",
])
def test_things_that_are_not_relative_paths_are_left_alone(target):
    assert not is_checkable(target)


def test_gitignored_targets_are_absent_by_policy_not_broken(tmp_path):
    """A link into a gitignored tree is correct-but-absent on a fresh clone.

    This used to be a hardcoded ("data/", "outputs/") prefix list, which guessed wrong:
    reference PDFs under docs/references/papers/ are gitignored too, so STATUS.md passed
    locally and failed in CI, where the file genuinely is not there. Asking git removes
    the guess — whatever the .gitignore says is what this honours.
    """
    ignored = {"data/raw/thing.csv", "outputs/run/report.md", "docs/references/papers/x.pdf"}
    doc = _write(tmp_path, "a.md",
                 "[w](data/raw/thing.csv) [x](outputs/run/report.md) "
                 "[y](docs/references/papers/x.pdf) [z](docs/nope.md)")
    broken = check_file(doc, tmp_path, is_ignored=lambda rel: rel in ignored)
    assert [b.target for b in broken] == ["docs/nope.md"]


@needs_git_checkout
def test_a_developer_global_excludes_file_cannot_change_the_verdict(tmp_path, monkeypatch):
    """Only TRACKED .gitignore counts — otherwise the machine-dependence is still there.

    `git check-ignore` also reads `.git/info/exclude` and the user's `core.excludesFile`,
    both per-machine. Honouring them would reproduce the exact defect the git-based check
    was written to remove: a link passing locally and failing in CI. Demonstrated before
    the fix — a global list containing `README.md` made a missing `nowhere/README.md`
    silently skip.
    """
    from microgrowagents.analysis.markdown_links import git_ignores

    cfg = tmp_path / "gitconfig"
    ex = tmp_path / "excludes"
    ex.write_text("README.md\n")
    cfg.write_text(f"[core]\n\texcludesFile = {ex}\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    git_ignores.cache_clear()
    try:
        assert git_ignores(REPO_ROOT, "nowhere/README.md") is False
        # …while a genuine tracked-.gitignore rule is still honoured.
        assert git_ignores(REPO_ROOT, "data/raw/anything.csv") is True
    finally:
        git_ignores.cache_clear()


@needs_git_checkout
def test_a_real_gitignored_target_in_this_repo_is_not_reported():
    """The exact case that broke CI: tracked doc, gitignored PDF, present locally."""
    pdf = "docs/references/papers/Radivojevic_2020_ART_NatComms_s41467-020-18008-4.pdf"
    import subprocess
    ignored = subprocess.run(["git", "-C", str(REPO_ROOT), "check-ignore", "-q", pdf])
    assert ignored.returncode == 0, f"{pdf} is no longer gitignored — update this test"
    assert not [b for b in check_file(REPO_ROOT / "STATUS.md", REPO_ROOT)
                if b.target.endswith(".pdf")]


def test_an_anchor_is_checked_as_far_as_the_file(tmp_path):
    _write(tmp_path, "there.md", "hi")
    doc = _write(tmp_path, "a.md", "[ok](there.md#s) and [bad](gone.md#s)")
    assert [b.target for b in check_file(doc, tmp_path)] == ["gone.md#s"]


#: A page, and the anchors GitHub gives it. GitHub's Markdown API was asked which lines of these
#: it renders as headings; the anchor rule was compared with the ones on its rendered pages.
PAGES = {
    "ampersand": ("## Agents & Skills", {"agents--skills"}),
    "spaced dash": ("## Answered \u2014 by email", {"answered--by-email"}),
    "emoji": ("## \u26d4 Hard constraint", {"-hard-constraint"}),
    "unicode letter": ("## 5 \u00b5M cobalt", {"5-\u00b5m-cobalt"}),
    "code span": ("## The `db_handler` and `<tag>`", {"the-db_handler-and-tag"}),
    "emphasis": ("## **Bold** and _italic_", {"bold-and-italic"}),
    "link with parentheses": ("## [a](b(c).md) d", {"a-d"}),
    "image": ("## Before ![alt](x.png)after", {"before-after"}),
    "closed": ("## Closed ##", {"closed"}),
    "underlined": ("Underlined\n----------", {"underlined"}),
    "in a list": ("- ## First\n\n  ### Second\n\n1. x\n\n   ## Third", {"first", "second", "third"}),
    "quoted": ("> ### Quoted", {"quoted"}),
    "repeated": ("## Notes\n\n## Notes\n\n## Notes", {"notes", "notes-1", "notes-2"}),
    "explicit": ('<a id="one"></a>\n\n<a class="q" id="two"></a>\n\n<h2 id="three">x</h2>\n\nText <a name="four"></a>',
                 {"one", "two", "three", "four"}),
    "fences": ("```bash\n# a\n```\n\n~~~\n# b\n~~~\n\n- x\n\n  ```\n  # c\n  ```\n\n````\n```\n# d\n```\n````\n\n## Real",
               {"real"}),
    "code span with three backticks": ("``` a b ```\n\n## Real", {"real"}),
    "marker in an indented block": ("Text.\n\n    ```\n\n## Real", {"real"}),
}


@pytest.mark.parametrize("text, expected", PAGES.values(), ids=PAGES.keys())
def test_a_page_has_the_anchors_github_gives_it(text: str, expected: set[str]) -> None:
    assert page_anchors(text) == expected


@pytest.mark.parametrize("fragment", ["agents-skills", "no-such-heading"])
def test_an_anchor_github_cannot_resolve_is_reported(tmp_path: Path, fragment: str) -> None:
    """The first is the site's anchor for the same heading, which two links in the tree used (#2325)."""
    doc = _write(tmp_path, "a.md", f"[x](#{fragment})\n\n## Agents & Skills\n")
    [broken] = check_anchors(doc, tmp_path)
    assert broken.target == f"#{fragment}" and "GitHub" in broken.render()


@pytest.mark.parametrize("link", ["[x](#agents-and-skills)", "[x](#top)", "[x][ref]\n\n[ref]: #agents-and-skills",
                                  "[`code` [x]](a.md#agents-and-skills)"])
def test_an_anchor_that_resolves_is_not_reported(tmp_path: Path, link: str) -> None:
    doc = _write(tmp_path, "a.md", f"{link}\n\n## Agents and Skills\n")
    assert check_anchors(doc, tmp_path) == []


@pytest.mark.parametrize("text", ["Write `[x](#sec)`.", "~~~\n[x](#sec)\n~~~", "- a\n\n  ```\n  [x](#sec)\n  ```",
                                  "````\n```\n[x](#sec)\n```\n````", "Text.\n\n    [x](#sec)"])
def test_an_example_link_in_code_is_not_checked(tmp_path: Path, text: str) -> None:
    assert check_anchors(_write(tmp_path, "a.md", text), tmp_path) == []


def test_a_fragment_on_another_page_is_looked_up_on_that_page(tmp_path: Path) -> None:
    _write(tmp_path, "docs/there.md", "## Here\n")
    doc = _write(tmp_path, "a.md", "## Gone\n\n[ok](docs/there.md#here) [bad](docs/there.md#gone)")
    assert [b.target for b in check_anchors(doc, tmp_path)] == ["docs/there.md#gone"]


def test_fragments_the_anchor_check_cannot_judge_are_left_alone(tmp_path: Path) -> None:
    """External pages, files that are not Markdown, and pages the path check already reports."""
    _write(tmp_path, "run.py", "x = 1\n")
    doc = _write(tmp_path, "a.md", "[a](https://e.com#x) [b](run.py#L1) [c](missing.md#x) [d](../out.md#x)")
    assert check_anchors(doc, tmp_path) == []


def test_a_local_only_page_does_not_decide_the_verdict(tmp_path: Path) -> None:
    """A gitignored page exists on one machine and not on another, so its anchors are not judged."""
    _write(tmp_path, "outputs/r.md", "## Here\n")
    doc = _write(tmp_path, "a.md", "[x](outputs/r.md#gone)")
    assert check_anchors(doc, tmp_path, is_ignored=lambda rel: rel.startswith("outputs/")) == []
    assert len(check_anchors(doc, tmp_path, is_ignored=lambda rel: False)) == 1


@needs_git_checkout
def test_every_anchor_link_in_the_tracked_markdown_resolves() -> None:
    """There is no baseline for anchors: the tree had none left to record when this was added (#2325)."""
    tracked = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-z", "*.md"],
                             capture_output=True, text=True, check=True).stdout.split("\0")
    broken = [f"{b.source.relative_to(REPO_ROOT).as_posix()} -> {b.target}"
              for name in tracked if name and (REPO_ROOT / name).exists()
              for b in check_anchors(REPO_ROOT / name, REPO_ROOT)]
    assert not broken, broken


def test_the_strict_docs_build_fails_on_a_missing_anchor() -> None:
    """The site's half of the rule is mkdocs' own check, which only informs unless it is set to warn."""
    config = yaml.safe_load((REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    assert config["validation"]["links"]["anchors"] == "warn"


def test_the_command_fails_on_a_broken_anchor(tmp_path: Path) -> None:
    """The gate is the command, so its exit status and message are what CI acts on."""
    tree = _copy_of_the_checker(tmp_path)
    _git_in(tree, "init", "-q")
    _write(tree, "README.md", "[x](#agents-skills)\n\n## Agents & Skills\n")
    result = _run_the_checker(tree, "README.md")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "links to : #agents-skills" in result.stdout and "1 broken anchor" in result.stdout
    _write(tree, "README.md", "[x](#agents--skills)\n\n## Agents & Skills\n")
    result = _run_the_checker(tree, "README.md")
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_command_says_so_when_the_parser_cannot_be_imported(tmp_path: Path) -> None:
    """Without markdown-it-py the check cannot read a page; it must refuse, not print a traceback (#2329)."""
    tree = _copy_of_the_checker(tmp_path)
    _git_in(tree, "init", "-q")
    _write(tree, "README.md", "[x](#a)\n\n## A\n")
    # a directory ahead of site-packages whose `markdown_it` fails to import, as a missing install does
    broken = _write(tmp_path, "no_parser/markdown_it/__init__.py", "raise ImportError('No module named markdown_it')\n")
    result = subprocess.run(
        [sys.executable, str(tree / "scripts/check_markdown_links.py"), "README.md"], cwd=tree,
        env={**_git_environment(tree.parent), "PYTHONPATH": str(broken.parent.parent)}, capture_output=True, text=True)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "markdown-it-py" in result.stderr and "just install" in result.stderr
    assert "Traceback" not in result.stderr


def test_the_lock_file_installs_the_parser_at_the_version_the_check_was_compared_under() -> None:
    """`pyproject.toml` does not declare markdown-it-py: the lock file has it only because `rich` needs it.

    Declaring it changes `uv.lock`, whose hash the deposit candidate's records give, so that waits (#2329).
    Until then this is what notices a lock update that drops the parser or moves it to another major
    version, under which GitHub's anchors have not been compared.
    """
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
    versions = [package["version"] for package in lock["package"] if package["name"] == "markdown-it-py"]
    assert len(versions) == 1 and versions[0].split(".")[0] == "4", versions


def test_fenced_code_is_not_scanned():
    assert extract_targets("```\n[x](nope.md)\n```\n[y](yes.md)") == ["yes.md"]


def test_reference_style_definitions_are_scanned(tmp_path):
    doc = _write(tmp_path, "a.md", "text [ref]\n\n[ref]: missing.md\n")
    assert [b.target for b in check_file(doc, tmp_path)] == ["missing.md"]


def test_titles_are_not_mistaken_for_part_of_the_target(tmp_path):
    _write(tmp_path, "there.md", "hi")
    doc = _write(tmp_path, "a.md", '[x](there.md "a title")')
    assert check_file(doc, tmp_path) == []


@pytest.mark.parametrize("args", [[], ["README.md"]], ids=["all-tracked", "named-file"])
def test_the_checker_refuses_outside_a_git_checkout(tmp_path: Path, args: list[str]) -> None:
    """Without `.git` it can neither list tracked files nor read tracked ignore rules (#1867).

    A tree unpacked from a release archive is the real case. The checker stopped there with a
    `CalledProcessError` traceback; given named files, it would have reported every link into
    a gitignored directory as broken. It must refuse, with its own exit status and a message
    that says what to do.
    """
    tree = _copy_of_the_checker(tmp_path)
    _write(tree, "README.md", "[data](data/raw/thing.csv) [docs](docs/there.md)")
    _write(tree, "docs/there.md", "hi")
    result = _run_the_checker(tree, *args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "needs a Git checkout" in result.stderr
    assert "not a git repository" in result.stderr  # Git's own reason is passed on (#1872)
    assert "docs/GETTING_STARTED.md" in result.stderr
    assert "Traceback" not in result.stderr


def test_the_checker_refuses_a_tree_inside_another_checkout(tmp_path: Path) -> None:
    """A tree unpacked inside an unrelated repository must not borrow that index (#1872).

    Before the refusal, Git listed the outer repository's files, none of them under the
    tree, and the check passed on zero files.
    """
    _git_in(tmp_path, "init", "-q")
    tree = _copy_of_the_checker(tmp_path)
    _write(tree, "README.md", "[gone](docs/gone.md)")
    result = _run_the_checker(tree, ceiling=tmp_path.parent)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "inside another Git checkout" in result.stderr
    assert "Traceback" not in result.stderr


def test_a_checkout_that_tracks_no_markdown_is_refused(tmp_path: Path) -> None:
    """`git init` without `git add` passed, having "checked" zero files (#1872)."""
    tree = _copy_of_the_checker(tmp_path)
    _git_in(tree, "init", "-q")
    _write(tree, "README.md", "[gone](docs/gone.md)")
    result = _run_the_checker(tree)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "no tracked Markdown file" in result.stderr
    assert "Traceback" not in result.stderr


def test_a_named_file_that_does_not_exist_is_refused(tmp_path: Path) -> None:
    """A mistyped name was skipped, counted as checked, and passed (#1872)."""
    tree = _copy_of_the_checker(tmp_path)
    _git_in(tree, "init", "-q")
    result = _run_the_checker(tree, "does-not-exist.md")
    assert result.returncode == 2, result.stdout + result.stderr
    assert "does-not-exist.md" in result.stderr


def test_a_named_relative_file_reports_its_broken_link(tmp_path: Path) -> None:
    """`check-links README.md` run from the root reports the link, not a traceback (#1867).

    Named paths reached `key()` relative, and `relative_to` raised `ValueError` on the first
    broken link they held.
    """
    tree = _copy_of_the_checker(tmp_path)
    _git_in(tree, "init", "-q")
    _write(tree, "README.md", "[gone](docs/gone.md)")
    result = _run_the_checker(tree, "README.md")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "links to : docs/gone.md" in result.stdout
    assert "Traceback" not in result.stderr


def test_a_named_symlink_is_reported_under_its_own_name(tmp_path: Path) -> None:
    """Named mode keeps a symlink's own path as the source, as default mode does (#1541, #1872).

    `CLAUDE.md` points to `AGENTS.md` here, as in this repository, and `docs/ext.md` points
    out of the tree. Resolving named paths reported the first under its target and stopped
    on the second with `ValueError`.
    """
    outside = tmp_path / "outside"
    _write(outside, "ext.md", "[s](secret.md)")
    tree = _copy_of_the_checker(tmp_path)
    _git_in(tree, "init", "-q")
    _write(tree, "AGENTS.md", "[gone](missing.md)")
    (tree / "CLAUDE.md").symlink_to("AGENTS.md")
    (tree / "docs").mkdir()
    (tree / "docs/ext.md").symlink_to(outside / "ext.md")
    result = _run_the_checker(tree, "CLAUDE.md", "docs/ext.md")
    assert result.returncode == 1, result.stdout + result.stderr
    assert f"{tree / 'CLAUDE.md'}\n    links to : missing.md" in result.stdout
    assert f"{tree / 'docs/ext.md'}\n    links to : secret.md" in result.stdout
    assert "Traceback" not in result.stderr


def _git_environment(ceiling: Path) -> dict[str, str]:
    """This environment without `GIT_*` variables, and Git kept below `ceiling` (#1872).

    A hook exports `GIT_DIR` and its kin; passed on, they point every Git call here at the
    hook's repository.
    """
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(ceiling)
    return env


def _git_in(path: Path, *args: str) -> None:
    """Run Git in `path`, which may not look above `path`'s parent."""
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True,
                   env=_git_environment(path.parent))


def _copy_of_the_checker(tmp_path: Path) -> Path:
    """The checker and its library, laid out as in a tree unpacked from an archive."""
    tree = tmp_path / "unpacked"
    for relative in ("scripts/check_markdown_links.py",
                     "src/microgrowagents/analysis/markdown_links.py"):
        (tree / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / relative, tree / relative)
    for package in ("src/microgrowagents", "src/microgrowagents/analysis"):
        (tree / package / "__init__.py").write_text("")
    return tree


def _run_the_checker(tree: Path, *args: str,
                     ceiling: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run the copied checker from `tree`; Git may not look above `ceiling` (default: the parent)."""
    return subprocess.run(
        [sys.executable, str(tree / "scripts/check_markdown_links.py"), *args],
        cwd=tree, env=_git_environment(ceiling or tree.parent), capture_output=True, text=True)


@needs_git_checkout
def test_the_baseline_only_lists_links_that_are_really_broken():
    """A baseline nobody prunes drifts into permanent permission to be wrong.

    `just check-links` enforces this too; asserting it here as well means a stale entry
    surfaces in the test run rather than only in the gate.
    """
    baseline = REPO_ROOT / "docs/known_broken_links.txt"
    listed = {ln.strip() for ln in baseline.read_text().splitlines()
              if ln.strip() and not ln.startswith("#")}

    import subprocess
    tracked = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "*.md"],
                             capture_output=True, text=True, check=True).stdout.split()
    actual = {f"{b.source.relative_to(REPO_ROOT).as_posix()} -> {b.target}"
              for f in (REPO_ROOT / t for t in tracked) if f.exists()
              for b in check_file(f, REPO_ROOT)}

    assert not (listed - actual), (
        "these baseline entries now resolve — delete them from docs/known_broken_links.txt: "
        f"{sorted(listed - actual)}")
    # The other direction is the one that bites (#110): a NEW broken link only
    # enlarged `actual`, so the subset assertion above kept passing and pytest
    # was blind — only the CLI gate caught it. Demonstrated with a planted
    # probe link in the issue. Equality makes pytest catch both drifts.
    assert not (actual - listed), (
        "NEW broken link(s) not in the baseline — fix them (do not baseline them, "
        f"the file only ever shrinks): {sorted(actual - listed)}")


def _init_git_root(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)


def _track_ignore(root: Path, relative: str, pattern: str) -> None:
    _write(root, relative, pattern + "\n")
    subprocess.run(["git", "-C", str(root), "add", relative], check=True)


def test_a_requested_root_cannot_inherit_an_ancestor_ignore(tmp_path: Path) -> None:
    """An ignored fixture directory is not the enclosing checkout (#1050)."""
    outer = tmp_path / "outer"
    _init_git_root(outer)
    _track_ignore(outer, ".gitignore", "scratch/")
    root = outer / "scratch" / "requested-root"
    doc = _write(root, "a.md", "[missing](missing.md)")
    inherited = subprocess.run(
        ["git", "-C", str(root), "check-ignore", "-q", "missing.md"],
        check=False,
    )
    assert inherited.returncode == 0, "fixture must reproduce ancestor discovery"
    assert [b.target for b in check_file(doc, root)] == ["missing.md"]


def test_a_nested_git_root_honors_its_own_tracked_ignore(tmp_path: Path) -> None:
    """A real nested repository still owns its own ignore policy (#1050)."""
    outer = tmp_path / "outer"
    _init_git_root(outer)
    _track_ignore(outer, ".gitignore", "scratch/")
    root = outer / "scratch" / "requested-root"
    _init_git_root(root)
    _track_ignore(root, ".gitignore", "local-only/")
    _track_ignore(root, "docs/.gitignore", "*.pdf")
    doc = _write(root, "a.md", "[a](local-only/data.csv) [b](docs/a.pdf) [c](missing.md)")
    assert [b.target for b in check_file(doc, root)] == ["missing.md"]


@pytest.mark.parametrize("source", [".gitignore", ".git/info/exclude"])
def test_untracked_ignore_sources_cannot_hide_missing_links(
    tmp_path: Path, source: str,
) -> None:
    """Only versioned policy may justify an absent input (#1050)."""
    root = tmp_path / "repo"
    _init_git_root(root)
    _write(root, source, "missing.md\n")
    doc = _write(root, "a.md", "[missing](missing.md)")
    assert [b.target for b in check_file(doc, root)] == ["missing.md"]


def test_negated_tracked_ignore_reports_the_missing_link(tmp_path: Path) -> None:
    """A matching exception is not an instruction to ignore a target (#1050)."""
    root = tmp_path / "repo"
    _init_git_root(root)
    _track_ignore(root, ".gitignore", "*.md\n!missing.md")
    doc = _write(root, "a.md", "[missing](missing.md)")
    assert [b.target for b in check_file(doc, root)] == ["missing.md"]


def test_local_exclude_symlink_cannot_masquerade_as_tracked_policy(tmp_path: Path) -> None:
    """Review finding #1077: source classification precedes symlink resolution."""
    from microgrowagents.analysis.markdown_links import git_ignores

    root = tmp_path / "repo"
    _init_git_root(root)
    _track_ignore(root, "docs/.gitignore", "missing.md")
    doc = _write(root, "a.md", "[missing](missing.md)")
    assert [b.target for b in check_file(doc, root)] == ["missing.md"]
    exclude = root / ".git/info/exclude"
    exclude.unlink()
    exclude.symlink_to(root / "docs/.gitignore")
    git_ignores.cache_clear()
    assert [b.target for b in check_file(doc, root)] == ["missing.md"]


@pytest.mark.parametrize("local_pattern", ["*.pdf", "!absent.pdf"])
def test_untracked_rules_cannot_shadow_tracked_policy(
    tmp_path: Path, local_pattern: str,
) -> None:
    """A local override must not change the tracked-policy verdict (#1078)."""
    from microgrowagents.analysis.markdown_links import git_ignores

    root = tmp_path / "repo"
    _init_git_root(root)
    _track_ignore(root, ".gitignore", "*.pdf")
    doc = _write(root, "a.md", "[missing](docs/absent.pdf)")
    assert check_file(doc, root) == []
    _write(root, "docs/.gitignore", local_pattern + "\n")
    index_before = (root / ".git/index").read_bytes()
    git_ignores.cache_clear()
    assert check_file(doc, root) == []
    assert (root / ".git/index").read_bytes() == index_before


@pytest.mark.parametrize("tracked_child_ignore", [False, True])
def test_untracked_directory_reinclusion_cannot_expose_child_rules(
    tmp_path: Path, tracked_child_ignore: bool,
) -> None:
    """Review finding #1078 also covers no-match and tracked-child shortcuts."""
    from microgrowagents.analysis.markdown_links import git_ignores

    root = tmp_path / "repo"
    _init_git_root(root)
    _track_ignore(root, ".gitignore", "parent/*")
    if tracked_child_ignore:
        _write(root, "parent/child/.gitignore", "!missing.md\n")
        subprocess.run(
            ["git", "-C", str(root), "add", "-f", "parent/child/.gitignore"], check=True,
        )
    doc = _write(root, "a.md", "[missing](parent/child/missing.md)")
    assert check_file(doc, root) == []
    _write(root, "parent/.gitignore", "!child/\n")
    git_ignores.cache_clear()
    assert check_file(doc, root) == []
