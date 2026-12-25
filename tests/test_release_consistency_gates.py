"""Two gates that keep release-facing statements from drifting (#723, #722).

Both exist because a reader outside this repository cannot see what a reader inside it
can. `outputs/` is gitignored, so the marker saying a directory was retracted never
reaches a clone; and the licence terms are asserted in several places that have already
disagreed. Neither gate makes a decision -- #722 is Berkeley Lab's and #637 is open --
they only require the repository to say one thing at a time.

Each check is tested against a synthetic tree where it must FIRE, and the real repository
is asserted clean. A gate that has never been seen to fail is not a gate.
"""

from __future__ import annotations

import json
import sys
from functools import partial
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_advertised_outputs as advertised  # noqa: E402
import check_license_consistency as licensing  # noqa: E402


# ── #723: citations into retracted output directories ─────────────────────────


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A miniature repository: one retracted directory, its marker, its replacement."""
    (tmp_path / "outputs" / "gone").mkdir(parents=True)
    (tmp_path / "outputs" / "gone" / "RETRACTED_PAIRING.md").write_text("# retracted\n")
    (tmp_path / "outputs" / "kept").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "provenance").mkdir()
    (tmp_path / "provenance" / "retracted_outputs.yaml").write_text(
        yaml.safe_dump(
            {
                "retracted": [
                    {
                        "directory": "outputs/gone",
                        "markers": ["RETRACTED_PAIRING.md"],
                        "scope": "whole",
                        "reason": "for the test",
                        "superseded_by": "outputs/kept",
                    }
                ],
                "caveat_markers": ["RETRACTED", "superseded"],
            }
        )
    )
    (tmp_path / "README.md").write_text("# Test\n\nThe replacement is `outputs/kept/`.\n")
    return tmp_path


def _entries(tree: Path):
    return advertised.load_registry(tree / "provenance" / "retracted_outputs.yaml")


def test_a_citation_without_a_caveat_is_reported(tree):
    (tree / "docs" / "guide.md").write_text("Results live in `outputs/gone/summary.csv`.\n")
    entries, caveats = _entries(tree)
    (p,) = advertised.uncaveated_citations(entries, caveats, tree)
    assert p.path == "docs/guide.md" and p.line == 1 and "outputs/gone" in p.detail


def test_a_citation_with_a_caveat_in_its_block_passes(tree):
    (tree / "docs" / "guide.md").write_text(
        "Results live in `outputs/gone/summary.csv`.\nThat directory is RETRACTED; use `outputs/kept/`.\n"
    )
    entries, caveats = _entries(tree)
    assert advertised.uncaveated_citations(entries, caveats, tree) == []


def test_a_caveat_in_a_different_block_does_not_count(tree):
    """The reader meets the citation in its own paragraph; a caveat elsewhere is not seen."""
    (tree / "docs" / "guide.md").write_text(
        "Some directories here are RETRACTED.\n\nResults live in `outputs/gone/summary.csv`.\n"
    )
    entries, caveats = _entries(tree)
    assert [p.line for p in advertised.uncaveated_citations(entries, caveats, tree)] == [3]


def test_a_heading_is_joined_to_the_block_below_it(tree):
    """A heading naming the path is a block of its own; without this rule no caveat could
    ever reach it, which is how docs/BENCH_GAPS.md's entry looked."""
    (tree / "docs" / "guide.md").write_text(
        "### `outputs/gone/`\n\nThis directory is RETRACTED; use `outputs/kept/`.\n"
    )
    entries, caveats = _entries(tree)
    assert advertised.uncaveated_citations(entries, caveats, tree) == []
    (tree / "docs" / "guide2.md").write_text("### `outputs/gone/`\n\nThe design recommendation set.\n")
    assert [p.path for p in advertised.uncaveated_citations(entries, caveats, tree)] == ["docs/guide2.md"]


def test_a_run_of_headings_attaches_to_the_text_under_it(tree):
    """#810: `## A` then `### outputs/x` used to consume each other, leaving the caveat
    text in a block of its own -- a false positive on correct prose."""
    (tree / "docs" / "guide.md").write_text(
        "## Section\n\n### `outputs/gone/`\n\nThis directory is RETRACTED; use `outputs/kept/`.\n"
    )
    entries, caveats = _entries(tree)
    assert advertised.uncaveated_citations(entries, caveats, tree) == []


def test_a_trailing_heading_with_nothing_under_it_is_still_scanned(tree):
    (tree / "docs" / "guide.md").write_text("## Section\n\n### `outputs/gone/`\n")
    entries, caveats = _entries(tree)
    assert [p.path for p in advertised.uncaveated_citations(entries, caveats, tree)] == ["docs/guide.md"]


def test_the_replacement_directory_is_not_mistaken_for_the_retracted_one(tree):
    """`outputs/gone_v2` must not match `outputs/gone`: replacements extend the name."""
    (tree / "docs" / "guide.md").write_text("Use `outputs/gone_v2/` and `outputs/kept/`.\n")
    entries, caveats = _entries(tree)
    assert advertised.uncaveated_citations(entries, caveats, tree) == []


def test_an_unregistered_marker_on_disk_is_reported(tree):
    (tree / "outputs" / "surprise").mkdir()
    (tree / "outputs" / "surprise" / "RETIRED.md").write_text("x\n")
    entries, _ = _entries(tree)
    problems, checked = advertised.registry_vs_disk(entries, tree)
    assert checked and any("outputs/surprise" in p and "not in" in p for p in problems)


def test_a_registry_entry_whose_marker_is_gone_is_reported(tree):
    """#812: both halves read one tree, so this needs no monkeypatch on REPO_ROOT."""
    (tree / "outputs" / "gone" / "RETRACTED_PAIRING.md").unlink()
    entries, _ = _entries(tree)
    problems, checked = advertised.registry_vs_disk(entries, tree)
    assert checked and any("not on disk" in p for p in problems)


def test_the_disk_checks_are_skipped_where_outputs_is_absent(tree, tmp_path):
    entries, _ = _entries(tree)
    problems, checked = advertised.registry_vs_disk(entries, tmp_path / "nonexistent")
    assert problems == [] and checked is False


def test_unrelated_new_output_does_not_require_uninstalled_historical_markers(tree, tmp_path):
    """#1226: an owned analysis worktree may have only its newly generated outputs."""
    entries, _ = _entries(tree)
    partial = tmp_path / "new-worktree"
    (partial / "outputs/new-analysis").mkdir(parents=True)
    assert advertised.registry_vs_disk(entries, partial) == ([], True)


def test_cli_reports_partial_disk_coverage_without_requiring_absent_outputs(
    partial_registry_tree, capsys, monkeypatch,
):
    monkeypatch.setattr(advertised, "REPO_ROOT", partial_registry_tree)
    assert advertised.main([]) == 0
    output = capsys.readouterr().out
    assert "outputs/unavailable" in output and "unavailable" in output.lower()
    assert "1 marker" in output


def test_a_replacement_nobody_cites_is_reported(tree):
    (tree / "README.md").write_text("# Test\n\nNothing points at the replacement.\n")
    entries, _ = _entries(tree)
    assert any("no tracked prose cites" in p for p in advertised.replacement_problems(entries, tree))


def test_a_replacement_that_is_itself_retracted_is_reported(tree):
    reg = tree / "provenance" / "retracted_outputs.yaml"
    data = yaml.safe_load(reg.read_text())
    data["retracted"][0]["superseded_by"] = "outputs/gone"
    reg.write_text(yaml.safe_dump(data))
    entries, _ = _entries(tree)
    assert any("itself retracted" in p for p in advertised.replacement_problems(entries, tree))


def test_a_registry_entry_missing_a_field_or_carrying_a_bad_scope_is_refused(tree):
    reg = tree / "provenance" / "retracted_outputs.yaml"
    data = yaml.safe_load(reg.read_text())
    data["retracted"][0]["scope"] = "mostly"
    reg.write_text(yaml.safe_dump(data))
    with pytest.raises(SystemExit, match="scope"):
        advertised.load_registry(reg)
    data["retracted"][0].pop("superseded_by")
    data["retracted"][0]["scope"] = "whole"
    reg.write_text(yaml.safe_dump(data))
    with pytest.raises(SystemExit, match="superseded_by"):
        advertised.load_registry(reg)


def test_the_real_repository_is_clean_and_its_registry_matches_the_disk():
    entries, caveats = advertised.load_registry()
    assert advertised.uncaveated_citations(entries, caveats) == []
    assert advertised.replacement_problems(entries) == []
    # A project download is a partial output collection (#985, #1110). Audit every
    # available directory before reporting the whole-registry check unavailable.
    present = []
    unavailable = []
    for entry in entries:
        try:
            (REPO_ROOT / entry.directory).lstat()
        except FileNotFoundError:
            unavailable.append(entry.directory)
        else:
            present.append(entry)
    problems, checked = advertised.registry_vs_disk(present)
    assert problems == []
    if unavailable:
        coverage = "present directories were audited" if checked else "outputs/ absent; disk audit unavailable"
        pytest.skip("Full retraction-registry comparison unavailable; missing directories: "
                    + ", ".join(sorted(unavailable)) + "; " + coverage)
    if not checked:
        pytest.skip("outputs/ absent on this checkout")


@pytest.fixture
def partial_registry_tree(tree, monkeypatch):
    """Bind the real gate to a tree with one present and one unavailable output."""
    path = tree / "provenance/retracted_outputs.yaml"
    data = yaml.safe_load(path.read_text())
    data["retracted"].append({
        "directory": "outputs/unavailable", "markers": ["RETIRED.md"],
        "scope": "whole", "reason": "not distributed", "superseded_by": "outputs/kept",
    })
    path.write_text(yaml.safe_dump(data))
    monkeypatch.setattr(sys.modules[__name__], "REPO_ROOT", tree)
    monkeypatch.setattr(advertised, "load_registry", partial(advertised.load_registry, path))
    for name in ("uncaveated_citations", "replacement_problems", "registry_vs_disk"):
        monkeypatch.setattr(advertised, name, partial(getattr(advertised, name), repo=tree))
    return tree


def test_partial_install_names_unavailable_registered_outputs(partial_registry_tree):
    with pytest.raises(pytest.skip.Exception, match="outputs/unavailable"):
        test_the_real_repository_is_clean_and_its_registry_matches_the_disk()


def test_absent_outputs_names_missing_data_without_claiming_a_disk_audit(partial_registry_tree):
    (partial_registry_tree / "outputs").rename(partial_registry_tree / "uninstalled-outputs")
    with pytest.raises(pytest.skip.Exception, match="outputs/unavailable") as result:
        test_the_real_repository_is_clean_and_its_registry_matches_the_disk()
    assert "outputs/ absent" in str(result.value)
    assert "present directories were audited" not in str(result.value)


def test_partial_install_still_rejects_missing_marker_in_present_output(partial_registry_tree):
    (partial_registry_tree / "outputs/gone/RETRACTED_PAIRING.md").unlink()
    with pytest.raises(AssertionError, match="outputs/gone"):
        test_the_real_repository_is_clean_and_its_registry_matches_the_disk()


def test_partial_install_still_rejects_unregistered_markers(partial_registry_tree):
    extra = partial_registry_tree / "outputs/unregistered"
    extra.mkdir()
    (extra / "RETIRED.md").write_text("retracted\n")
    with pytest.raises(AssertionError, match="outputs/unregistered"):
        test_the_real_repository_is_clean_and_its_registry_matches_the_disk()


def test_complete_install_runs_the_real_registry_gate(partial_registry_tree):
    directory = partial_registry_tree / "outputs/unavailable"
    directory.mkdir()
    (directory / "RETIRED.md").write_text("retracted\n")
    test_the_real_repository_is_clean_and_its_registry_matches_the_disk()


def test_dangling_registered_directory_is_not_an_unavailable_dataset(partial_registry_tree):
    (partial_registry_tree / "outputs/unavailable").symlink_to("absent-target")
    with pytest.raises(AssertionError, match="outputs/unavailable"):
        test_the_real_repository_is_clean_and_its_registry_matches_the_disk()


# ── #722/#636: licence statements ─────────────────────────────────────────────


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\nlicense = "LicenseRef-LBNL-NonCommercial-2.0"\n')
    (tmp_path / "LICENSE").write_text("Lawrence Berkeley National Laboratory\nNON-COMMERCIAL USE ONLY LICENSE\n")
    (tmp_path / "README.md").write_text("See the Berkeley Lab Non-Commercial licence in LICENSE.\n")
    (tmp_path / "src" / "microgrowagents" / "schema").mkdir(parents=True)
    return tmp_path


def _only_readme(monkeypatch):
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md",))
    monkeypatch.setattr(licensing, "EXEMPT", {})


def test_a_consistent_repository_passes(repo, monkeypatch):
    _only_readme(monkeypatch)
    assert licensing.check(repo) == []


def test_a_missing_release_facing_file_fails(repo, monkeypatch):
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md", "outreach/card.md"))
    monkeypatch.setattr(licensing, "EXEMPT", {})
    assert any("outreach/card.md: release-facing file is missing" in p for p in licensing.check(repo))


def test_a_file_the_clean_tree_left_out_is_not_missing(repo, monkeypatch):
    """#1620: a public clean tree leaves out outreach/; its RELEASE_MANIFEST.json says so."""
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md", "outreach/card.md"))
    monkeypatch.setattr(licensing, "EXEMPT", {})
    (repo / "RELEASE_MANIFEST.json").write_text(json.dumps(
        {"git_history": "none", "tree_sha256": "a" * 64,
         "left_out": [{"path": "outreach/card.md", "rule": "outreach/", "reason": "publication"}]}
    ))
    assert licensing.check(repo) == []


@pytest.mark.parametrize("manifest", [
    {"left_out": [{"path": "outreach/card.md", "reason": "publication"}]},
    {"git_history": "full", "tree_sha256": "a" * 64, "left_out": [{"path": "outreach/card.md", "reason": "x"}]},
    {"git_history": "none", "tree_sha256": "short", "left_out": [{"path": "outreach/card.md", "reason": "x"}]},
])
def test_a_manifest_that_does_not_declare_a_clean_tree_is_ignored(repo, monkeypatch, manifest):
    """A stray RELEASE_MANIFEST.json in a development checkout cannot excuse a missing file."""
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md", "outreach/card.md"))
    monkeypatch.setattr(licensing, "EXEMPT", {})
    (repo / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest))
    assert any("outreach/card.md: release-facing file is missing" in p for p in licensing.check(repo))


def test_a_left_out_file_that_is_present_is_still_checked(repo, monkeypatch):
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md", "outreach/card.md"))
    monkeypatch.setattr(licensing, "EXEMPT", {})
    (repo / "outreach").mkdir()
    (repo / "outreach" / "card.md").write_text("Released under the MIT licence.\n")
    (repo / "RELEASE_MANIFEST.json").write_text(json.dumps(
        {"git_history": "none", "tree_sha256": "a" * 64,
         "left_out": [{"path": "outreach/card.md", "rule": "outreach/", "reason": "publication"}]}
    ))
    assert any("outreach/card.md" in p for p in licensing.check(repo))


def test_changing_the_identifier_without_the_license_file_fails(repo, monkeypatch):
    _only_readme(monkeypatch)
    (repo / "pyproject.toml").write_text('[project]\nname = "x"\nlicense = "BSD-3-Clause"\n')
    problems = licensing.check(repo)
    assert any("LICENSE does not carry" in p for p in problems)
    assert any("states no licence" in p for p in problems)


def test_release_facing_prose_naming_a_contradicting_licence_fails(repo, monkeypatch):
    _only_readme(monkeypatch)
    (repo / "README.md").write_text("Berkeley Lab Non-Commercial terms apply. Released under BSD-3-Clause.\n")
    assert any("contradicts" in p for p in licensing.check(repo))


def test_a_reference_to_a_licence_file_that_does_not_exist_fails(repo, monkeypatch):
    """#636: the outreach cards cited LICENSE.txt; the file is LICENSE."""
    _only_readme(monkeypatch)
    (repo / "README.md").write_text("Berkeley Lab Non-Commercial. See LICENSE.txt for terms.\n")
    problems = licensing.check(repo)
    assert any("LICENSE.txt" in p and "#636" in p for p in problems)


def test_an_undeclared_separately_licensed_schema_fails(repo, monkeypatch):
    _only_readme(monkeypatch)
    (repo / "src" / "microgrowagents" / "schema" / "new.yaml").write_text("id: x\nlicense: MIT\n")
    assert any("new.yaml" in p and "#637" in p for p in licensing.check(repo))


def test_a_schema_matching_the_repository_licence_passes_without_exemption(repo, monkeypatch):
    """#637: a schema declaring the repo's LicenseRef-LBNL-NonCommercial-2.0 needs no exemption."""
    _only_readme(monkeypatch)
    (repo / "src" / "microgrowagents" / "schema" / "aligned.yaml").write_text(
        "id: x\nlicense: LicenseRef-LBNL-NonCommercial-2.0\n"
    )
    assert licensing.check(repo) == []


def test_an_exemption_for_a_schema_that_now_matches_the_repository_licence_is_reported(repo, monkeypatch):
    """#637: once a schema matches the repo licence, keeping it in EXEMPT is reported."""
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md",))
    (repo / "src" / "microgrowagents" / "schema" / "aligned.yaml").write_text(
        "id: x\nlicense: LicenseRef-LBNL-NonCommercial-2.0\n"
    )
    monkeypatch.setattr(licensing, "EXEMPT", {"src/microgrowagents/schema/aligned.yaml": "#637"})
    assert any("now matches" in p for p in licensing.check(repo))


def test_shipped_unpinned_schemas_declare_repository_licence():
    """#637: all unpinned LinkML schemas declare LicenseRef-LBNL-NonCommercial-2.0; only frozen mp_medium_schema.yaml is exempt."""
    schema_dir = REPO_ROOT / "src" / "microgrowagents" / "schema"
    licensed_schemas = [
        p for p in sorted(schema_dir.glob("*.yaml"))
        if licensing._SCHEMA_LICENSE_RE.search(p.read_text(encoding="utf-8"))
    ]
    assert len(licensed_schemas) == 7
    for schema in licensed_schemas:
        rel = schema.relative_to(REPO_ROOT).as_posix()
        m = licensing._SCHEMA_LICENSE_RE.search(schema.read_text(encoding="utf-8"))
        assert m is not None, f"{rel} must declare a license"
        if schema.name == "mp_medium_schema.yaml":
            assert rel in licensing.EXEMPT
        else:
            assert rel not in licensing.EXEMPT, f"{rel} should not be in EXEMPT"
            assert m.group(1) == "LicenseRef-LBNL-NonCommercial-2.0", f"{rel} must match repo license"


def test_an_exemption_for_a_file_that_no_longer_declares_one_is_reported(repo, monkeypatch):
    monkeypatch.setattr(licensing, "RELEASE_FACING", ("README.md",))
    (repo / "src" / "microgrowagents" / "schema" / "old.yaml").write_text("id: x\n")
    monkeypatch.setattr(licensing, "EXEMPT", {"src/microgrowagents/schema/old.yaml": "#637"})
    assert any("no longer declares a licence" in p for p in licensing.check(repo))


@pytest.mark.parametrize("written", ["LICENSE.txt", "License.txt", "licence.md"])
def test_a_licence_file_reference_is_caught_whatever_its_case(repo, monkeypatch, written):
    """#813: the check was case-sensitive, so the spellings a hand types went unexamined."""
    _only_readme(monkeypatch)
    (repo / "README.md").write_text(f"Berkeley Lab Non-Commercial. See {written} for terms.\n")
    problems = licensing.check(repo)
    assert any(written in p and "#636" in p for p in problems)


def test_the_word_licence_in_a_sentence_is_not_a_file_reference(repo, monkeypatch):
    """And existence is resolved against the directory listing, so a case-insensitive
    filesystem (macOS) and a case-sensitive one (CI) agree (#813)."""
    _only_readme(monkeypatch)
    (repo / "README.md").write_text("This software is under the Berkeley Lab Non-Commercial license.\n")
    assert not any("#636" in p for p in licensing.check(repo))
    assert licensing._FILE_REF_RE.findall("under the license, see LICENSE") == ["LICENSE"]


def test_an_unknown_identifier_is_refused_rather_than_assumed(repo, monkeypatch):
    _only_readme(monkeypatch)
    (repo / "pyproject.toml").write_text('[project]\nname = "x"\nlicense = "WTFPL"\n')
    assert any("does not know" in p for p in licensing.check(repo))


def test_the_real_repository_is_consistent():
    assert licensing.check() == []
    assert licensing.declared_identifier() in licensing.KNOWN


def test_every_exempt_schema_is_real_and_still_declares_a_licence():
    """The exemption list cannot outlive #637's resolution unnoticed."""
    for rel in licensing.EXEMPT:
        p = REPO_ROOT / rel
        assert p.exists(), rel
        assert licensing._SCHEMA_LICENSE_RE.search(p.read_text()), rel


# --- Untracked session prompts (#1528, #1529) ---------------------------------------------
# Session handoffs, session guides and review prompts are kept out of git; the .gitignore
# block that says so is the single list. These checks need a git checkout.

_SESSION_PROMPT_BLOCK = "# Session handoffs, session guides and review prompts are not tracked"


def _git(*args: str) -> str:
    import shutil
    import subprocess

    if shutil.which("git") is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args], check=True, capture_output=True, text=True
    ).stdout


_SESSION_PROMPT_BLOCK_END = "# End of the session-prompt block"
# Patterns the block must keep; losing one means the block was cut short or edited away.
_SESSION_PROMPT_REQUIRED = ("/prompts/", "/.claude/prompts/REVIEW_*.md",
                            "/.claude/prompts/VALIDATE_*.md", "HANDOFF_TO_*.md")


def _session_prompt_patterns() -> list[str]:
    """Patterns between the session-prompt block's opening comment and its end marker."""
    lines = (REPO_ROOT / ".gitignore").read_text().splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(_SESSION_PROMPT_BLOCK)]
    ends = [i for i, line in enumerate(lines) if line.startswith(_SESSION_PROMPT_BLOCK_END)]
    assert len(starts) == 1, "the session-prompt block must appear exactly once in .gitignore"
    assert len(ends) == 1 and ends[0] > starts[0], "the session-prompt block lost its end marker"
    patterns = [
        line.strip() for line in lines[starts[0] : ends[0]]
        if line.strip() and not line.lstrip().startswith("#")
    ]
    missing = [p for p in _SESSION_PROMPT_REQUIRED if p not in patterns]
    assert not missing, f"the session-prompt block no longer lists {missing}"
    return patterns


def test_every_prose_root_holds_tracked_files():
    """#1529 finding 8: a local scan must not read prose that a clone does not have."""
    for root in advertised.PROSE_ROOTS:
        assert _git("ls-files", "--", root).strip(), f"{root} has no tracked files"


def test_no_tracked_file_matches_the_session_prompt_block(tmp_path):
    """#1529 finding 13: a handoff added with -f or in a catch-up commit is caught here.

    Tracked files are matched against the block's own patterns, so a later .gitignore line
    cannot hide a match (#1535 F6), and case-sensitively, as on Linux CI, so the result does
    not depend on macOS's core.ignorecase (#1535 F5).
    """
    exclude = tmp_path / "session-prompt-block"
    exclude.write_text("\n".join(_session_prompt_patterns()) + "\n")
    out = _git("-c", "core.ignorecase=false", "ls-files", "-z", "--cached", "--ignored",
               f"--exclude-from={exclude}")
    assert [p for p in out.split("\0") if p] == []


def test_sheet_terms_name_exactly_the_seventeen_sheet_files() -> None:
    """The terms entry of the sheets manifest covers the sheet TSVs and nothing else (#1779)."""
    root = Path(__file__).resolve().parents[1]
    terms = json.loads((root / "provenance/sheets_cmm/MANIFEST.json").read_text())["terms"]
    matched = sorted(str(path.relative_to(root)) for pattern in terms["applies_to"]
                     for path in root.glob(pattern))
    bundle = sorted(str(path.relative_to(root))
                    for path in (root / "provenance/prereg/evidence_v1/sheets").glob("*.tsv"))
    publications = "provenance/sheets_cmm/BER_CMM_Data_for_AI_publications_extended.tsv"
    assert matched == sorted(bundle + [publications])
    assert len(matched) == terms["file_count"] == 17
    assert terms["licence"] == "CC-BY-4.0"
    assert "provenance/prereg/evidence_v1/literature.tsv" not in matched
