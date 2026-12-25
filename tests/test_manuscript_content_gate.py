"""Regression tests for the no-manuscript-content release gate (#598)."""

from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

import pytest

from scripts.check_manuscript_content import (
    MAX_TEXT_BYTES,
    OrganismWorkspaceError,
    content_findings,
    organism_path_findings,
    organism_term_findings,
    path_findings,
    registered_organism_patterns,
    scan_archives,
    scan_history,
    scan_staged,
    scan_tracked,
)
from tests.release_tree import unless_shipped


REPO_ROOT = Path(__file__).resolve().parents[1]


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run Git in a temporary test repository."""
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(repo: Path) -> None:
    """Create a locally configured Git repository for an integration test."""
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "policy-test@example.invalid")
    _git(repo, "config", "user.name", "Policy Test")


def test_path_policy_blocks_drafts_exports_and_backups() -> None:
    """Explicit manuscript paths and document exports are rejected."""
    prohibited = [
        "docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md",
        "docs/MANUSCRIPT_CHANGES_2026-07.md",
        "docs/KEY_RESOURCES_TABLE.md",
        "gdoc_backups/manuscript.txt",
        "release/manuscript_draft.docx",
        "reviewer_responses/reply.md",
        "site/MANUSCRIPT_REVISIONS_FROM_AUDIT/index.html",
        "snapshots/gdoc_manuscript_snapshot.txt",
    ]

    for path in prohibited:
        assert path_findings(path), path


def test_path_policy_keeps_analysis_and_gdoc_tools() -> None:
    """Analysis audits and Google Docs tooling are not manuscript prose."""
    allowed = [
        "docs/MANUSCRIPT_CONTRIBUTION_MAP.md",
        "docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md",
        "scripts/gdoc/snapshot_gdoc.py",
        "tests/test_manuscript_contribution_review.py",
    ]

    for path in allowed:
        assert path_findings(path) == [], path


def test_content_policy_reports_category_without_copying_text() -> None:
    """Drafting markers fail without reproducing the matched prose in output."""
    synthetic = b"Analysis facts. Suggested manuscript wording follows."

    findings = content_findings("docs/analysis.md", synthetic)

    assert [finding.rule for finding in findings] == ["drafting-marker"]
    assert "Suggested manuscript wording" not in repr(findings)


def test_tracked_and_staged_scans_use_git_authority(tmp_path: Path) -> None:
    """Tracked files and staged index content are inspected independently."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    allowed = repo / "analysis.md"
    allowed.write_text("Measured result only.\n")
    _git(repo, "add", "analysis.md")
    _git(repo, "commit", "-qm", "seed")

    assert scan_tracked(repo) == []
    assert scan_staged(repo) == []

    allowed.write_text("Synthetic replacement prose.\n")
    _git(repo, "add", "analysis.md")
    allowed.write_text("Measured result only.\n")

    assert scan_tracked(repo) == []
    findings = scan_staged(repo)
    assert len(findings) == 1
    assert findings[0].path == "analysis.md"


def test_history_scan_finds_removed_material_without_quoting_it(tmp_path: Path) -> None:
    """Historical violations remain visible after removal from the current tree."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    historical = repo / "docs" / "MANUSCRIPT_CHANGES_2020.md"
    historical.parent.mkdir()
    historical.write_text("Synthetic placeholder.\n")
    disguised = repo / "docs" / "analysis.md"
    disguised.write_text("Synthetic replacement prose.\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "add historical fixture")
    historical.unlink()
    disguised.unlink()
    _git(repo, "add", "-u")
    _git(repo, "commit", "-qm", "remove historical fixture")

    assert scan_tracked(repo) == []
    findings = scan_history(repo)
    assert any(finding.path == "docs/MANUSCRIPT_CHANGES_2020.md" for finding in findings)
    assert any(
        finding.path == "docs/analysis.md" and finding.rule == "historical-drafting-marker"
        for finding in findings
    )
    assert "Synthetic placeholder" not in repr(findings)


def test_history_scan_allows_reviewed_analysis_pdf(tmp_path: Path) -> None:
    """Historical analysis figures are not treated as manuscript exports."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    figure = repo / "docs" / "figures" / "analysis.pdf"
    figure.parent.mkdir(parents=True)
    figure.write_bytes(b"synthetic analysis figure")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "add analysis figure")
    figure.unlink()
    _git(repo, "add", "-u")
    _git(repo, "commit", "-qm", "remove analysis figure")

    assert scan_history(repo) == []


def test_oversized_text_fails_closed() -> None:
    """Text beyond the bounded scanner size is rejected rather than skipped."""
    findings = content_findings("src/microgrowagents/data/large.json", b"x" * (MAX_TEXT_BYTES + 1))

    assert [finding.rule for finding in findings] == ["oversize-unscanned-text"]


def test_archive_scan_checks_sdist_and_wheel_paths_and_content(tmp_path: Path) -> None:
    """Both release archive formats enforce path and drafting-marker rules."""
    sdist = tmp_path / "microgrowagents-1.2.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        payload = b"Synthetic replacement prose."
        info = tarfile.TarInfo("microgrowagents-1.2.0/docs/analysis.md")
        info.size = len(payload)
        archive.addfile(info, BytesIO(payload))

    wheel = tmp_path / "microgrowagents-1.2.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("MANUSCRIPT_REVISIONS_FROM_AUDIT/index.html", "placeholder")

    findings = scan_archives(tmp_path)

    assert any(finding.rule == "drafting-marker" for finding in findings)
    assert any("MANUSCRIPT_REVISIONS_FROM_AUDIT" in finding.path for finding in findings)
    assert "Synthetic replacement prose" not in repr(findings)


def test_archive_scan_rejects_oversized_text_member(tmp_path: Path) -> None:
    """Large archive text members cannot bypass content inspection."""
    wheel = tmp_path / "microgrowagents-1.2.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(
            "microgrowagents/data/large.json",
            b"x" * (MAX_TEXT_BYTES + 1),
        )

    findings = scan_archives(tmp_path)

    assert any(finding.rule == "oversize-unscanned-text" for finding in findings)


@unless_shipped(".github/workflows/pypi-publish.yaml")
def test_publish_workflow_enforces_full_history_policy() -> None:
    """Publishing fetches and checks history before invoking the publisher."""
    workflow = (REPO_ROOT / ".github" / "workflows" / "pypi-publish.yaml").read_text()

    assert "fetch-depth: 0" in workflow
    history_check = "check_manuscript_content.py --history"
    assert history_check in workflow
    assert workflow.index(history_check) < workflow.index("pypa/gh-action-pypi-publish")


def _register_organism(workspace: Path, organism_id: str, name: str, strain: str) -> None:
    """Write one organism registration record into a synthetic external workspace."""
    record = workspace / "organisms" / organism_id / "organism.json"
    record.parent.mkdir(parents=True)
    record.write_text(
        json.dumps({"schema_version": 1, "organism_id": organism_id, "name": name, "strain": strain})
    )


def test_organism_program_directories_are_rejected() -> None:
    """Per-organism program directories belong outside the repository (#1551)."""
    for path in ("docs/organisms/PLAN.md", "organisms/any/organism.json", "site/organisms/x/index.html"):
        assert [f.rule for f in organism_path_findings(path)] == ["organism-program-directory"], path

    for path in (
        "docs/ORGANISM_WORKSPACES.md",
        "src/microgrowagents/projects/examples/ecoli.yaml",
        "src/microgrowagents/extractors/organism_extractor.py",
        "tests/test_organism_workspace.py",
    ):
        assert organism_path_findings(path) == [], path


def test_tracked_and_staged_scans_reject_organism_program_directories(tmp_path: Path) -> None:
    """The directory rule applies to committed and to staged files."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    plan = repo / "docs" / "organisms" / "PLAN.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("Synthetic placeholder.\n")
    _git(repo, "add", ".")

    assert [f.rule for f in scan_staged(repo)] == ["organism-program-directory"]
    _git(repo, "commit", "-qm", "add fixture")
    assert [f.rule for f in scan_tracked(repo)] == ["organism-program-directory"]


def test_history_scan_does_not_apply_the_organism_directory_rule(tmp_path: Path) -> None:
    """History is a separate owner decision (#1550); the release history check stays as it was."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    plan = repo / "docs" / "organisms" / "PLAN.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("Synthetic placeholder.\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "add fixture")
    plan.unlink()
    _git(repo, "add", "-u")
    _git(repo, "commit", "-qm", "remove fixture")

    assert scan_history(repo) == []


def test_registered_organism_terms_are_found_without_being_echoed(tmp_path: Path) -> None:
    """Names registered in an external workspace must not appear in tracked files."""
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_qz7", "Fictibacter exemplaris", "QZ7")
    patterns = registered_organism_patterns(workspace)
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "docs").mkdir()
    cases = {
        "docs/by_name.md": "Notes on fictibacter EXEMPLARIS growth.\n",
        "docs/by_genus.md": "Fictibacter is the genus.\n",
        "docs/by_strain.md": "Strain QZ7 was used.\n",
        "docs/by_id.md": "See fictibacter-exemplaris-qz7 for details.\n",
        "docs/clean.md": "Strain AQZ70 and the word exemplary are unrelated.\n",
        "tests/code.py": "name = 'Fictibacter exemplaris'\n",
    }
    (repo / "tests").mkdir()
    for path, text in cases.items():
        (repo / path).write_text(text)
    (repo / "docs" / "binary.bin").write_bytes(b"\0QZ7\0")
    _git(repo, "add", ".")

    staged = scan_staged(repo, patterns)
    _git(repo, "commit", "-qm", "add fixtures")
    tracked = scan_tracked(repo, patterns)

    expected = sorted(path for path in cases if path != "docs/clean.md")
    for findings in (staged, tracked):
        assert sorted(f.path for f in findings) == expected
        assert {f.rule for f in findings} == {"registered-organism-term"}
        assert "ictibacter" not in repr(findings).lower()
        assert "QZ7" not in repr(findings)
    assert scan_tracked(repo) == []


def test_registered_organism_term_in_a_path_is_found(tmp_path: Path) -> None:
    """A registered name in a file name is content of the same kind."""
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_qz7", "Fictibacter exemplaris", "QZ7")
    patterns = registered_organism_patterns(workspace)

    assert [f.rule for f in organism_term_findings("docs/QZ7_PLAN.md", b"clean\n", patterns)] == [
        "registered-organism-term"
    ]
    assert organism_term_findings("docs/PLAN.md", b"clean\n", patterns) == []


def test_short_or_generic_strain_labels_are_not_used_as_terms(tmp_path: Path) -> None:
    """Strain labels such as a bare number would match unrelated text everywhere."""
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_168", "Fictibacter exemplaris", "168")
    patterns = registered_organism_patterns(workspace)

    assert organism_term_findings("docs/a.md", b"There were 168 wells.\n", patterns) == []
    assert organism_term_findings("docs/a.md", b"Fictibacter grew.\n", patterns)


def test_unreadable_organism_workspace_fails_closed(tmp_path: Path) -> None:
    """A configured workspace that cannot be read is an error, not an empty term list."""
    with pytest.raises(OrganismWorkspaceError):
        registered_organism_patterns(tmp_path / "missing")

    workspace = tmp_path / "workspace"
    record = workspace / "organisms" / "broken" / "organism.json"
    record.parent.mkdir(parents=True)
    record.write_text("{not json")
    with pytest.raises(OrganismWorkspaceError):
        registered_organism_patterns(workspace)


def test_cli_reports_whether_the_registered_organism_scan_ran(tmp_path: Path) -> None:
    """The gate says what it covered, and never prints a registered name."""
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_qz7", "Fictibacter exemplaris", "QZ7")
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "notes.md").write_text("Strain QZ7 was used.\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "add fixture")
    script = REPO_ROOT / "scripts" / "check_manuscript_content.py"
    env = {k: v for k, v in os.environ.items() if k != "MGA_ORGANISM_WORKSPACE"}

    without = subprocess.run(
        [sys.executable, str(script), "--repo", str(repo), "--tracked"],
        capture_output=True, text=True, env=env, check=False,
    )
    assert without.returncode == 0
    assert "Registered-organism scan: NOT run" in without.stdout

    with_workspace = subprocess.run(
        [sys.executable, str(script), "--repo", str(repo), "--tracked"],
        capture_output=True, text=True, env={**env, "MGA_ORGANISM_WORKSPACE": str(workspace)}, check=False,
    )
    assert with_workspace.returncode == 1
    assert "category=registered-organism-term" in with_workspace.stdout
    assert "Registered-organism scan: 1 organism record(s), 4 term(s) checked against tracked files." in with_workspace.stdout
    assert "QZ7" not in with_workspace.stdout and "ictibacter" not in with_workspace.stdout

    missing = subprocess.run(
        [sys.executable, str(script), "--repo", str(repo), "--tracked"],
        capture_output=True, text=True, env={**env, "MGA_ORGANISM_WORKSPACE": str(tmp_path / "nope")}, check=False,
    )
    assert missing.returncode == 2


@pytest.mark.parametrize("scan", [["--tracked", "--staged"], ["--history"]],
                         ids=["tracked-and-staged", "history"])
def test_cli_refuses_outside_a_git_checkout(tmp_path: Path, scan: list[str]) -> None:
    """A tree unpacked from an archive has no `.git`: refuse with status 2, not a traceback.

    `just test` runs this gate before `check-links`, so it was the first to stop there
    (#1867, #1872). The archive scan needs no Git and is not affected.
    """
    tree = tmp_path / "unpacked"
    tree.mkdir()
    (tree / "notes.md").write_text("Plain notes.\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_") and key != "MGA_ORGANISM_WORKSPACE"}
    env["GIT_CEILING_DIRECTORIES"] = str(tmp_path)
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "check_manuscript_content.py"),
         "--repo", str(tree), *scan],
        capture_output=True, text=True, env=env, check=False,
    )
    assert result.returncode == 2, result.stdout + result.stderr
    assert "needs a Git checkout" in result.stdout
    assert "not a git repository" in result.stdout
    assert "Traceback" not in result.stderr


def test_this_repository_carries_no_organism_program_directory() -> None:
    """The live tree satisfies the directory rule (#1549)."""
    assert [f for f in scan_tracked(REPO_ROOT) if f.rule == "organism-program-directory"] == []


def test_archive_scan_rejects_organism_program_directories(tmp_path: Path) -> None:
    """A release archive must not carry a per-organism program directory."""
    with zipfile.ZipFile(tmp_path / "pkg-1.0-py3-none-any.whl", "w") as wheel:
        wheel.writestr("pkg/organisms/any/plan.md", "Synthetic placeholder.\n")
        wheel.writestr("pkg/module.py", "x = 1\n")

    findings = scan_archives(tmp_path)

    assert [f.rule for f in findings] == ["organism-program-directory"]


# --- second-round review of #1549 (#1553) ---


def _fict_patterns(tmp_path: Path) -> list:
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_qz7", "Fictibacter exemplaris", "QZ7")
    return registered_organism_patterns(workspace)


def test_identifier_and_full_name_terms_match_without_the_genus_term(tmp_path: Path) -> None:
    """Each derived term is exercised on its own (#1553 F8)."""
    workspace = tmp_path / "workspace"
    # Genus shorter than the genus-term minimum, so only id, full name and strain remain.
    _register_organism(workspace, "abc_longspecies_qz7", "Abc longspecies", "QZ7")
    patterns = registered_organism_patterns(workspace)

    assert organism_term_findings("a.md", b"Notes on abc longspecies.\n", patterns)
    assert organism_term_findings("a.md", b"See abc-longspecies-qz7.\n", patterns)
    assert organism_term_findings("a.md", b"Abc alone is not a term.\n", patterns) == []


def test_term_in_a_path_is_redacted_in_the_finding(tmp_path: Path) -> None:
    """A finding never carries the registered term, even from a file name (#1553 F1)."""
    patterns = _fict_patterns(tmp_path)

    findings = organism_term_findings("docs/QZ7_PLAN.md", b"clean\n", patterns)

    assert [f.rule for f in findings] == ["registered-organism-term"]
    assert "QZ7" not in repr(findings)
    assert findings[0].path.startswith("docs/") and findings[0].path.endswith("_PLAN.md")


def test_staged_path_with_a_registered_term_is_found_and_redacted(tmp_path: Path) -> None:
    """The staged scan applies the term rule to paths (#1553 F8)."""
    patterns = _fict_patterns(tmp_path)
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "fictibacter_notes.md").write_text("clean\n")
    _git(repo, "add", ".")

    findings = scan_staged(repo, patterns)

    assert [f.rule for f in findings] == ["registered-organism-term"]
    assert "ictibacter" not in repr(findings).lower()


@pytest.mark.parametrize(
    "payload",
    [
        b"[1]",
        b'{"organism_id": "x_y_z1", "name": "Fictibacter exemplaris"}',
        b'{"organism_id": "x_y_z1", "name": null, "strain": "QZ7"}',
        b'{"organism_id": 7, "name": "Fictibacter exemplaris", "strain": "QZ7"}',
        b'{"organism_id": "-", "name": "Fictibacter exemplaris", "strain": "QZ7"}',
        b'{"organism_id": "x_y_z1", "name": "  ", "strain": "QZ7"}',
        b"\xff\xfe not utf-8",
    ],
)
def test_malformed_organism_records_fail_closed_without_naming_the_record(
    tmp_path: Path, payload: bytes
) -> None:
    """Bad records are errors, and the error does not carry the organism id (#1553 F1, F3, F5)."""
    workspace = tmp_path / "workspace"
    record = workspace / "organisms" / "secretid_qz7" / "organism.json"
    record.parent.mkdir(parents=True)
    record.write_bytes(payload)

    with pytest.raises(OrganismWorkspaceError) as caught:
        registered_organism_patterns(workspace)

    assert "secretid" not in str(caught.value).lower()


def test_workspace_without_records_fails_closed(tmp_path: Path) -> None:
    """An organisms directory with no registration is not an empty pass (#1553 F2)."""
    workspace = tmp_path / "workspace"
    (workspace / "organisms").mkdir(parents=True)

    with pytest.raises(OrganismWorkspaceError):
        registered_organism_patterns(workspace)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("Methylobacterium otherspecies", b"Methylobacterium extorquens AM1 grew.\n"),
        ("Methylorubrum otherspecies", b"Methylorubrum extorquens grew.\n"),
        ("Bacillus otherspecies", b"name: Bacillus subtilis\n"),
        ("Escherichia otherspecies", b"name: Escherichia coli\n"),
        ("Example organism", b"For example, this is an example.\n"),
    ],
)
def test_allowed_genus_terms_do_not_flag_permitted_content(
    tmp_path: Path, name: str, text: bytes
) -> None:
    """The AM1 and packaged-example genera stay usable (#1553 F4)."""
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "zz_registered_qz7", name, "QZ7")
    patterns = registered_organism_patterns(workspace)

    assert organism_term_findings("docs/a.md", text, patterns) == []
    # The full registered name is still a term.
    assert organism_term_findings("docs/a.md", name.encode() + b" grew.\n", patterns)


def test_tracked_file_missing_from_the_worktree_still_gets_path_rules(tmp_path: Path) -> None:
    """Deleting a tracked file without staging does not hide its path (#1553 F7)."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    plan = repo / "docs" / "organisms" / "PLAN.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("Synthetic placeholder.\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "add fixture")
    plan.unlink()

    assert [f.rule for f in scan_tracked(repo)] == ["organism-program-directory"]


def _run_gate(repo: Path, *args: str, workspace: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "MGA_ORGANISM_WORKSPACE"}
    if workspace is not None:
        env["MGA_ORGANISM_WORKSPACE"] = str(workspace)
    script = REPO_ROOT / "scripts" / "check_manuscript_content.py"
    return subprocess.run(
        [sys.executable, str(script), "--repo", str(repo), *args],
        capture_output=True, text=True, env=env, check=False,
    )


def test_cli_error_and_findings_output_never_name_a_registered_organism(tmp_path: Path) -> None:
    """Neither the error path nor a path finding prints a term (#1553 F1)."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "QZ7_plan.md").write_text("clean\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "add fixture")
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_qz7", "Fictibacter exemplaris", "QZ7")

    found = _run_gate(repo, "--tracked", workspace=workspace)
    assert found.returncode == 1
    assert "category=registered-organism-term" in found.stdout
    assert "qz7" not in found.stdout.lower()
    assert "term(s)" in found.stdout

    broken = tmp_path / "broken"
    record = broken / "organisms" / "secretid_qz7" / "organism.json"
    record.parent.mkdir(parents=True)
    record.write_text("{not json")
    failed = _run_gate(repo, "--tracked", workspace=broken)
    assert failed.returncode == 2
    assert "secretid" not in (failed.stdout + failed.stderr).lower()


def test_cli_coverage_line_matches_the_scans_that_ran(tmp_path: Path) -> None:
    """An archive-only run does not claim a tracked-file term scan (#1553 F6)."""
    repo = tmp_path / "repo"
    _init_repo(repo)
    dist = tmp_path / "dist"
    dist.mkdir()
    workspace = tmp_path / "workspace"
    _register_organism(workspace, "fictibacter_exemplaris_qz7", "Fictibacter exemplaris", "QZ7")

    result = _run_gate(repo, "--archives", str(dist), workspace=workspace)

    assert result.returncode == 0
    assert "Registered-organism scan: NOT run" in result.stdout
    assert "checked against" not in result.stdout
