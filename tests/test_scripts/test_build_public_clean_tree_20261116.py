"""Release work package 2: the public clean tree is built from one commit, and verifiable."""

from __future__ import annotations

import ast
from collections.abc import Iterator
import hashlib
import json
import os
from pathlib import Path
import subprocess

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = "outputs/art/recommendations.csv"
CSV_BYTES = b"rec_id,value\nA,1\nB,2\n"
HASH_RECORD = "provenance/deposit/recommendations_hash_record.json"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _registry(extra_rules: list[dict[str, str]] | None = None) -> dict[str, object]:
    return {
        "follow_up_paper": {
            "tracked_paths": [
                {"path": "scripts/followup_analysis.py", "kind": "file"},
                {"path": "provenance/followup_outputs/", "kind": "directory"},
                *(extra_rules or []),
            ]
        },
        "clean_tree": {
            "dependent_exclusions": [{"path": "tests/test_followup_analysis.py", "kind": "file"}],
            "line_filters": [{"path": "config/script_list.txt"}],
        },
        "kept_in_scope": [{"path": CSV_PATH, "tracked_in_git": False, "hash_record": HASH_RECORD}],
    }


@pytest.fixture
def source(tmp_path: Path) -> tuple[Path, str, Path]:
    """A real Git repository with one commit, plus a data root holding the gitignored CSV."""
    repo = tmp_path / "repo"
    files = {
        "LICENSE": "licence text of the commit\n",
        ".gitignore": "outputs/\n",
        "README.md": "kept\n",
        "scripts/keep.py": "print('kept')\n",
        "scripts/followup_analysis.py": "print('follow-up paper')\n",
        "scripts/followup_analysis_helper.py": "print('similar name, kept')\n",
        "provenance/followup_outputs/record.json": "{}\n",
        "provenance/followup_outputs_other/record.json": "{}\n",
        "tests/test_followup_analysis.py": "import scripts.followup_analysis\n",
        "config/script_list.txt": "# header\nscripts/followup_analysis.py\nscripts/keep.py\n",
        clean_tree.GENERATOR: "# builder placeholder\n",
        HASH_RECORD: json.dumps({
            "path": CSV_PATH,
            "sha256": hashlib.sha256(CSV_BYTES).hexdigest(),
            "size_bytes": len(CSV_BYTES),
        }),
        clean_tree.REGISTRY: json.dumps(_registry()),
    }
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    (repo / "scripts/keep.py").chmod(0o755)
    os.symlink("README.md", repo / "GUIDE.md")
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "fixture")
    data_root = tmp_path / "data-root"
    (data_root / CSV_PATH).parent.mkdir(parents=True)
    (data_root / CSV_PATH).write_bytes(CSV_BYTES)
    return repo, _git(repo, "rev-parse", "HEAD"), data_root


def test_build_applies_the_release_scope(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    """Follow-up paths and their dependents are left out; everything else is the commit's bytes."""
    repo, commit, data_root = source
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    assert not (out / "scripts/followup_analysis.py").exists()
    assert not (out / "provenance/followup_outputs").exists()
    assert not (out / "tests/test_followup_analysis.py").exists()
    assert not (out / ".git").exists()
    # A path that only shares a prefix with a rule is kept.
    assert (out / "scripts/followup_analysis_helper.py").is_file()
    assert (out / "provenance/followup_outputs_other/record.json").is_file()
    assert (out / "README.md").read_text(encoding="utf-8") == "kept\n"
    assert os.access(out / "scripts/keep.py", os.X_OK)
    assert not os.access(out / "README.md", os.X_OK)
    assert os.readlink(out / "GUIDE.md") == "README.md"

    assert (out / CSV_PATH).read_bytes() == CSV_BYTES
    assert manifest["added_from_outside_git"] == [
        {"path": CSV_PATH, "hash_record": HASH_RECORD, "sha256": hashlib.sha256(CSV_BYTES).hexdigest()}
    ]
    assert (out / "config/script_list.txt").read_text(encoding="utf-8") == "# header\nscripts/keep.py\n"
    assert manifest["filtered"][0]["removed_lines"] == ["scripts/followup_analysis.py"]
    assert sorted(item["path"] for item in manifest["left_out"]) == [
        "provenance/followup_outputs/record.json",
        "scripts/followup_analysis.py",
        "tests/test_followup_analysis.py",
    ]
    assert manifest["source_commit"] == commit
    assert manifest["git_history"] == "none"
    assert manifest["licence"]["source"] == "source_commit"
    listed = {item["path"] for item in manifest["files"]}
    assert clean_tree.MANIFEST not in listed
    assert manifest["totals"]["file_count"] == len(listed)
    assert clean_tree.verify(out)["clear"] is True
    assert str(tmp_path) not in (out / clean_tree.MANIFEST).read_text(encoding="utf-8")


def test_working_tree_state_does_not_leak(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    """Uncommitted edits and untracked files are not in the tree: only the commit is read."""
    repo, commit, data_root = source
    (repo / "README.md").write_text("edited after the commit\n", encoding="utf-8")
    (repo / "untracked_secret.txt").write_text("not committed\n", encoding="utf-8")
    out = tmp_path / "tree"
    clean_tree.build(repo, commit, out, data_root, None)
    assert (out / "README.md").read_text(encoding="utf-8") == "kept\n"
    assert not (out / "untracked_secret.txt").exists()


def test_two_builds_are_identical(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    repo, commit, data_root = source
    first = clean_tree.build(repo, commit, tmp_path / "a", data_root, None)
    second = clean_tree.build(repo, commit, tmp_path / "b", data_root, None)
    assert first["tree_sha256"] == second["tree_sha256"]
    assert (tmp_path / "a" / clean_tree.MANIFEST).read_bytes() == (tmp_path / "b" / clean_tree.MANIFEST).read_bytes()


def test_licence_file_replaces_the_licence_unchanged(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    repo, commit, data_root = source
    signed = tmp_path / "signed-licence.txt"
    signed.write_bytes(b"signed licence bytes\r\nwith their own line endings\r\n")
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, signed)
    assert (out / "LICENSE").read_bytes() == signed.read_bytes()
    assert manifest["licence"] == {
        "path": "LICENSE",
        "source": "licence_file",
        "source_name": "signed-licence.txt",
        "sha256": hashlib.sha256(signed.read_bytes()).hexdigest(),
        "replaced_sha256": hashlib.sha256(b"licence text of the commit\n").hexdigest(),
    }
    assert clean_tree.verify(out)["clear"] is True


def test_added_file_must_match_its_hash_record(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    """Different local bytes stop the build before anything is written."""
    repo, commit, data_root = source
    (data_root / CSV_PATH).write_bytes(CSV_BYTES + b"C,3\n")
    out = tmp_path / "tree"
    with pytest.raises(ValueError, match="do not match"):
        clean_tree.build(repo, commit, out, data_root, None)
    assert not out.exists()


def test_existing_output_directory_is_refused(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    repo, commit, data_root = source
    out = tmp_path / "tree"
    out.mkdir()
    with pytest.raises(FileExistsError):
        clean_tree.build(repo, commit, out, data_root, None)


@pytest.mark.parametrize("commit", ["HEAD", "main", "abc1234"])
def test_only_a_full_commit_sha_is_accepted(source: tuple[Path, str, Path], tmp_path: Path, commit: str) -> None:
    repo, _, data_root = source
    with pytest.raises(ValueError, match="full lowercase Git commit"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)


def test_a_rule_that_matches_nothing_is_an_error() -> None:
    """A renamed follow-up file must not slip into the tree because its rule went stale."""
    entries = [("100644", "0" * 40, "scripts/followup_analysis.py"),
               ("100644", "0" * 40, "provenance/followup_outputs/record.json"),
               ("100644", "0" * 40, "tests/test_followup_analysis.py"),
               ("100644", "0" * 40, "config/script_list.txt")]
    registry = _registry([{"path": "scripts/renamed_away.py", "kind": "file"}])
    with pytest.raises(ValueError, match="match nothing"):
        clean_tree.plan(entries, registry)


PUBLICATION_ENTRIES = [
    ("100644", "0" * 40, "scripts/followup_analysis.py"),
    ("100644", "0" * 40, "provenance/followup_outputs/record.json"),
    ("100644", "0" * 40, "tests/test_followup_analysis.py"),
    ("100644", "0" * 40, "config/script_list.txt"),
    ("100644", "0" * 40, "notes/internal.md"),
    ("100644", "0" * 40, "notes_public.md"),
    ("100644", "0" * 40, ".tool/settings.json"),
]


def _with_publication(rules: list[dict[str, object]]) -> dict[str, object]:
    registry = _registry()
    registry["clean_tree"]["publication_exclusions"] = rules  # type: ignore[index]
    return registry


def test_publication_exclusions_are_left_out_with_their_decision() -> None:
    """Owner publication decisions (#1574, #1602, #1607, #1620) leave paths out and say why."""
    registry = _with_publication([
        {"path": "notes/", "kind": "directory", "decision": "#1620", "reason": "internal notes"},
        {"path": ".tool/settings.json", "kind": "file", "decision": "#1620", "reason": "hooks"},
    ])
    chosen = clean_tree.plan(PUBLICATION_ENTRIES, registry)
    kept = {path for _, _, path in chosen["kept"]}
    assert "notes/internal.md" not in kept and ".tool/settings.json" not in kept
    assert "notes_public.md" in kept
    by_path = {item["path"]: item for item in chosen["left_out"]}
    assert by_path["notes/internal.md"]["reason"] == "publication"
    assert by_path["notes/internal.md"]["decision"] == "#1620"
    assert "decision" not in by_path["scripts/followup_analysis.py"]


def test_a_publication_rule_can_keep_named_files() -> None:
    """A preregistered source inside a left-out directory ships; its siblings do not (#1641 review)."""
    registry = _with_publication([
        {"path": "notes/", "kind": "directory", "decision": "#1620", "reason": "internal notes",
         "keep": [{"path": "notes/internal.md", "reason": "pinned evidence source"}]},
    ])
    entries = [*PUBLICATION_ENTRIES, ("100644", "0" * 40, "notes/other.md")]
    kept = {path for _, _, path in clean_tree.plan(entries, registry)["kept"]}
    assert "notes/internal.md" in kept and "notes/other.md" not in kept


@pytest.mark.parametrize("keep, message", [
    ([{"path": "notes/missing.md", "reason": "x"}], "keep"),
    ([{"path": "elsewhere/internal.md", "reason": "x"}], "keep"),
    ([{"path": "notes/internal.md", "reason": ""}], "keep"),
])
def test_a_keep_entry_must_be_live_inside_its_rule_and_explained(keep: list[dict[str, str]], message: str) -> None:
    rule: dict[str, object] = {"path": "notes/", "kind": "directory", "decision": "#1620", "reason": "x", "keep": keep}
    entries = [*PUBLICATION_ENTRIES, ("100644", "0" * 40, "notes/other.md")]
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(entries, _with_publication([rule]))


@pytest.mark.parametrize("rule, message", [
    ({"path": "notes/renamed/", "kind": "directory", "decision": "#1620", "reason": "x"}, "match nothing"),
    ({"path": "notes/", "kind": "directory", "reason": "x"}, "decision"),
    ({"path": "notes/", "kind": "directory", "decision": "#", "reason": "x"}, "decision"),
    ({"path": "notes/", "kind": "directory", "decision": "#1620 and more", "reason": "x"}, "decision"),
    ({"kind": "directory", "decision": "#1620", "reason": "x"}, "path"),
    ({"path": "notes/", "kind": "directory", "decision": "#1620", "reason": ""}, "reason"),
    ({"path": "notes/", "kind": "folder", "decision": "#1620", "reason": "x"}, "kind"),
])
def test_publication_rules_must_be_live_and_explained(rule: dict[str, object], message: str) -> None:
    """A stale rule, or one without an issue and a reason, is refused before anything is written."""
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(PUBLICATION_ENTRIES, _with_publication([rule]))


def test_verify_reports_every_kind_of_difference(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    repo, commit, data_root = source
    out = tmp_path / "tree"
    clean_tree.build(repo, commit, out, data_root, None)
    (out / ".git").mkdir()
    (out / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    assert clean_tree.verify(out)["clear"] is True

    (out / "README.md").write_text("changed\n", encoding="utf-8")
    (out / "scripts/keep.py").unlink()
    (out / "stray.txt").write_text("extra\n", encoding="utf-8")
    (out / "GUIDE.md").unlink()
    os.symlink("LICENSE", out / "GUIDE.md")
    (out / "empty" / "nested").mkdir(parents=True)
    (out / "LICENSE").chmod(0o755)
    report = clean_tree.verify(out)
    assert report["clear"] is False
    assert report["problems"] == {
        "empty_directories": ["empty/nested"],
        "mismatch": ["GUIDE.md", "README.md"],
        "missing": ["scripts/keep.py"],
        "mode": ["LICENSE"],
        "unlisted": ["stray.txt"],
    }
    assert clean_tree.main(["verify", "--tree", str(out)]) == 1


def test_verify_does_not_trust_a_consistently_edited_manifest(
    source: tuple[Path, str, Path], tmp_path: Path
) -> None:
    """#1608: changing a file and its manifest hash together is caught by the tree hash."""
    repo, commit, data_root = source
    out = tmp_path / "tree"
    built = clean_tree.build(repo, commit, out, data_root, None)
    assert clean_tree.verify(out, built["tree_sha256"])["clear"] is True
    manifest = json.loads((out / clean_tree.MANIFEST).read_text(encoding="utf-8"))
    (out / "README.md").write_text("tampered\n", encoding="utf-8")
    for item in manifest["files"]:
        if item["path"] == "README.md":
            item["sha256"] = hashlib.sha256(b"tampered\n").hexdigest()
            item["size_bytes"] = len(b"tampered\n")
    (out / clean_tree.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    report = clean_tree.verify(out)
    assert report["problems"]["mismatch"] == []
    assert report["integrity"]["tree_sha256_matches_manifest"] is False
    assert report["integrity"]["totals_match_manifest"] is False
    assert report["clear"] is False
    # Even a manifest whose stored hash is also rewritten fails against a hash kept elsewhere.
    manifest["tree_sha256"] = clean_tree.tree_hash(manifest["files"])
    manifest["totals"] = clean_tree.totals_of(manifest["files"], len(manifest["left_out"]))
    (out / clean_tree.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    assert clean_tree.verify(out)["clear"] is True
    assert clean_tree.verify(out, built["tree_sha256"])["clear"] is False


def test_a_mode_change_changes_the_tree_hash() -> None:
    """#1608: the listing covers the mode, so an executable bit cannot change silently."""
    plain = [{"path": "a.py", "mode": "100644", "sha256": "0" * 64, "size_bytes": 1}]
    executable = [{**plain[0], "mode": "100755"}]
    assert clean_tree.tree_hash(plain) != clean_tree.tree_hash(executable)


def test_committed_blobs_are_checked_not_working_files(
    source: tuple[Path, str, Path], tmp_path: Path
) -> None:
    """#1609: what a push sends is HEAD's blobs; a line-ending conversion on add is caught."""
    repo, commit, data_root = source
    out = tmp_path / "tree"
    clean_tree.build(repo, commit, out, data_root, None)
    (out / "crlf.txt").write_bytes(b"a\r\nb\r\n")
    manifest = json.loads((out / clean_tree.MANIFEST).read_text(encoding="utf-8"))
    manifest["files"].append({"path": "crlf.txt", "mode": "100644",
                              "sha256": hashlib.sha256(b"a\r\nb\r\n").hexdigest(), "size_bytes": 6})
    manifest["files"].sort(key=lambda item: item["path"])
    manifest["tree_sha256"] = clean_tree.tree_hash(manifest["files"])
    manifest["totals"] = clean_tree.totals_of(manifest["files"], len(manifest["left_out"]))
    (out / clean_tree.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main", str(out)], check=True)
    _git(out, "-c", "core.autocrlf=false", "add", "--force", "--all")
    _git(out, "commit", "-q", "-m", "release")
    assert clean_tree.verify(out, committed=True)["clear"] is True
    _git(out, "rm", "-q", "--cached", "crlf.txt")
    _git(out, "-c", "core.autocrlf=input", "add", "--force", "crlf.txt")
    _git(out, "commit", "-q", "-m", "converted")
    assert clean_tree.verify(out)["clear"] is True  # the working file is unchanged
    report = clean_tree.verify(out, committed=True)
    assert report["problems"]["mismatch"] == ["crlf.txt"]
    assert report["clear"] is False


@pytest.mark.parametrize(
    ("paths", "symlinks", "message"),
    [
        (["README.md", "readme.md"], {}, "collide when case is folded"),
        (["Docs", "docs/pwn.txt"], {"Docs": "/tmp/outside"}, "also a directory"),
        (["Docs", "docs/pwn.txt"], {"Docs": "sub"}, "also a directory"),
        (["docs/pwn.txt"], {"Docs": "sub"}, "inside a symlinked directory"),
        (["a/link"], {"a/link": "../../outside"}, "leaves the tree"),
        (["link"], {"link": "/etc/passwd"}, "absolute target"),
        (["a", "A/b"], {}, "also a directory"),
    ],
)
def test_unsafe_paths_and_symlinks_are_refused(paths: list[str], symlinks: dict[str, str], message: str) -> None:
    """#1613: on a case-insensitive file system these would write outside or overwrite."""
    with pytest.raises(ValueError, match=message):
        clean_tree.check_paths(paths, symlinks)


def test_safe_symlinks_are_accepted() -> None:
    clean_tree.check_paths(["GUIDE.md", "docs/a.md", "docs/link"], {"GUIDE.md": "README.md",
                                                                      "docs/link": "../README.md"})


def test_replacement_objects_are_ignored(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    """#1614: a replace ref must not change the bytes written for the named commit."""
    repo, commit, data_root = source
    blob = _git(repo, "rev-parse", f"{commit}:README.md")
    fake = subprocess.run(["git", "-C", str(repo), "hash-object", "-w", "--stdin"], input=b"replaced\n",
                          capture_output=True, check=True).stdout.decode().strip()
    _git(repo, "replace", blob, fake)
    out = tmp_path / "tree"
    clean_tree.build(repo, commit, out, data_root, None)
    assert (out / "README.md").read_text(encoding="utf-8") == "kept\n"


def test_failed_build_leaves_nothing(source: tuple[Path, str, Path], tmp_path: Path) -> None:
    """#1615: a failure after writing began removes the partial tree."""
    repo, commit, data_root = source
    (repo / "config/script_list.txt").write_text("# header\nscripts/keep.py\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "filter target no longer names the left-out path")
    broken = _git(repo, "rev-parse", "HEAD")
    out = tmp_path / "tree"
    with pytest.raises(ValueError, match="removed nothing"):
        clean_tree.build(repo, broken, out, data_root, None)
    assert not out.exists()
    assert not [path for path in tmp_path.iterdir() if path.name.startswith(".tree.partial")]


def test_symlinked_licence_is_refused() -> None:
    """#1615: replacing LICENSE through a symlink would overwrite its target."""
    entries = [("100644", "0" * 40, "scripts/followup_analysis.py"),
               ("100644", "0" * 40, "provenance/followup_outputs/record.json"),
               ("100644", "0" * 40, "tests/test_followup_analysis.py"),
               ("100644", "0" * 40, "config/script_list.txt"),
               ("120000", "0" * 40, "LICENSE")]
    with pytest.raises(ValueError, match="LICENSE is a symlink"):
        clean_tree.plan(entries, _registry())


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("scripts/followup_analysis.py  # follow-up\nscripts/keep.py\n", "scripts/keep.py\n"),
        ("./scripts/followup_analysis.py\nscripts/keep.py\n", "scripts/keep.py\n"),
    ],
)
def test_filters_remove_commented_and_dot_prefixed_lines(text: str, kept: str) -> None:
    """#1616: the line names the path even with a comment or a leading ./"""
    content, removed = clean_tree.filter_lines(text.encode(), ["scripts/followup_analysis.py"])
    assert content.decode() == kept
    assert len(removed) == 1


def test_filter_refuses_a_left_out_path_it_cannot_remove() -> None:
    """#1616: a path left inside another line must fail, not pass silently."""
    with pytest.raises(ValueError, match="still named"):
        clean_tree.filter_lines(b"see scripts/followup_analysis.py for details\n",
                                ["scripts/followup_analysis.py"])


def test_tracked_registry_drives_the_real_tree() -> None:
    """The registry's clean-tree rules name real paths and plan cleanly against HEAD."""
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    tracked = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"], capture_output=True, check=False
    )
    if tracked.returncode != 0 or not tracked.stdout:
        pytest.skip("not a Git checkout")
    entries = [("100644", "0" * 40, path) for path in tracked.stdout.decode().split("\0") if path]
    if (REPO_ROOT / clean_tree.MANIFEST).is_file():
        pytest.skip("this checkout is itself a clean tree: the left-out paths are absent")
    # In this repository a stale rule (a renamed left-out file) must fail here, not skip (#1612).
    chosen = clean_tree.plan(entries, registry)
    kept = {path for _, _, path in chosen["kept"]}
    assert "scripts/analyze_round3_art_guided.py" not in kept
    assert "scripts/check_round3_inclusion_gate.py" not in kept
    assert not [path for path in kept if path.startswith("provenance/round3_frozen_outputs/")]
    assert clean_tree.GENERATOR in kept and "LICENSE" in kept
    for rule in registry["clean_tree"]["dependent_exclusions"]:
        assert rule["reason"], rule["path"]
    # Owner decisions of 2026-11-17 (#1574, #1607, #1620).
    for path in (".claude/settings.json", ".github/workflows/main.yaml", "notes/AGENT_SPECIALIZED_CAPABILITIES.md",
                 "round3_primary_data_manifest.json", "scripts/crosscheck_round3_external.py"):
        assert path not in kept, path
    # Owner decision of 2026-11-19 (#1670): the Round-3 builder, the fixed-factor design code,
    # the checksum-only Round-3 record and ART's recommendations leave the tree too.
    for path in ("src/microgrowagents/provenance/builder/round3.py",
                 "src/microgrowagents/analysis/round3_fixed_factor.py",
                 "scripts/recommend_round3_fixed_factor.py", "tests/test_round3_fixed_factor.py",
                 "provenance/deposit/round3_primary_data_checksums_only.json"):
        assert path not in kept, path
    assert not chosen["added_paths"], "ART's recommendations are no longer added (#1670)"
    # Owner decision of 2026-11-20 (#1709): no Round-3 file identity ships. The 2026-10-13 and
    # 2026-10-15 candidates list the 42 Round-3 files by hash, so they leave, with their pages,
    # the scripts that generated or staged them and those scripts' tests.
    for path in ("provenance/deposit/candidate_2026-10-13.json", "provenance/deposit/candidate_2026-10-15.json",
                 "docs/DEPOSIT_CANDIDATE_20261013.md", "docs/DEPOSIT_CANDIDATE_20261015.md",
                 "scripts/adhoc/prepare_deposit_candidate_1406.py", "scripts/adhoc/prepare_deposit_candidate_1440.py",
                 "scripts/adhoc/inspect_deposit_stage_1411.py", "scripts/adhoc/stage_owned_sources_1411.sh",
                 "scripts/adhoc/stage_remaining_sources_1411.sh",
                 "tests/test_scripts/test_deposit_candidate_1406.py", "tests/test_scripts/test_deposit_candidate_1440.py",
                 "tests/test_scripts/test_inspect_deposit_stage_1411.py"):
        assert path not in kept, path
    # Owner decision of 2026-11-20 (#1713, step 2): only the current candidate ships. The
    # 2026-11-16 and 2026-11-19 candidates leave with their page, generators and tests; so
    # does the hash record of ART's recommendations (#1670).
    for path in ("provenance/deposit/candidate_2026-11-16.json", "provenance/deposit/candidate_2026-11-19.json",
                 "docs/DEPOSIT_CANDIDATE_20261116.md", "scripts/adhoc/prepare_deposit_candidate_20261116.py",
                 "scripts/adhoc/prepare_deposit_candidate_20261119.py",
                 "tests/test_scripts/test_deposit_candidate_20261116.py",
                 "tests/test_scripts/test_deposit_candidate_20261119.py",
                 "provenance/deposit/recommendations_70_hash_record.json",
                 "scripts/adhoc/record_recommendations_70_hash_20261116.py"):
        assert path not in kept, path
    # Owner decisions of 2026-11-24 and 2026-11-25 (#1787, #1805): ART's 590 nm run replaces the
    # earlier run, so the 2026-11-22 candidate is superseded and leaves with its dated records and
    # the earlier run's two tracked files. Its successor is the 2026-11-26 candidate (#1755).
    for path in ("provenance/deposit/candidate_2026-11-22.json", "provenance/deposit/manifest_views_2026-11-22.json",
                 "docs/DEPOSIT_CANDIDATE_20261122.md", "scripts/adhoc/prepare_deposit_candidate_20261122.py",
                 "scripts/adhoc/build_deposit_manifest_views_20261122.py",
                 "scripts/adhoc/build_source_map_from_stage_20261122.py",
                 "scripts/adhoc/scan_stage_members_for_art_20261122.py",
                 "provenance/deposit/successor_additions_2026-11-24.json",
                 "scripts/adhoc/select_successor_additions_1778.py",
                 "tests/test_scripts/test_deposit_candidate_20261122.py",
                 "tests/test_scripts/test_deposit_manifest_views_20261122.py",
                 "tests/test_scripts/test_select_successor_additions_1778.py",
                 "provenance/prediction_error_supplement/inputs/art_cv_740.csv",
                 "provenance/prediction_error_supplement/inputs/art_training_740.csv",
                 "provenance/gaps/r2_art_artifacts_external.yaml",
                 "scripts/adhoc/check_round2_repin_1787.py",
                 "scripts/adhoc/scan_public_bytes_for_art_740_1787.py",
                 "scripts/adhoc/scan_built_tree_for_art_740_1805.py",
                 "tests/test_art_740_run_development_record.py"):
        assert path not in kept, path
    # #1755: the 2026-11-26 candidate was the only one the tree carried until the owner made the
    # 2026-12-01 candidate current (owner decision of 2026-12-01). It leaves with its dated
    # records, its page, its scripts and their tests, as the 2026-11-22 one did (#1713).
    for path in ("provenance/deposit/candidate_2026-11-26.json",
                 "provenance/deposit/manifest_views_2026-11-26.json",
                 "provenance/deposit/successor_additions_2026-11-26.json",
                 "provenance/deposit/private_strings_stage_mentions_20261128.json",
                 "docs/DEPOSIT_CANDIDATE_20261126.md",
                 "scripts/adhoc/build_deposit_manifest_views_20261126.py",
                 "scripts/adhoc/prepare_deposit_candidate_20261126.py",
                 "scripts/adhoc/select_successor_additions_20261126.py",
                 "scripts/adhoc/scan_stage_members_for_art_20261126.py",
                 "scripts/adhoc/mint_deposit_candidate_20261126.sh",
                 "tests/test_scripts/test_deposit_manifest_views_20261126.py",
                 "tests/test_scripts/test_deposit_candidate_20261126.py",
                 "tests/test_scripts/test_select_successor_additions_20261126.py",
                 "tests/test_scripts/test_scan_stage_members_for_art_20261126.py"):
        assert path not in kept, path
    # The 2026-12-24 candidate is the only one the tree carries. Its records, its page, the scripts
    # that made them and their tests ship, and so do the 2026-12-01 derivation records that are its
    # payload, with the scripts that made them and their copies; the tools that read a superseded
    # candidate or its selection tools do not. The owner's clearance of 2026-12-20, the records of
    # the ingredient tables' terms and the script that packs them ship too.
    assert [path for path in kept if path.startswith("provenance/deposit/candidate_")] == [
        "provenance/deposit/candidate_2026-12-24.json"]
    for path in ("provenance/deposit/successor_additions_2026-12-24.json",
                 "provenance/deposit/private_strings_stage_mentions_20261224.json",
                 # The manifest copies and their record were built again for this candidate (#2337).
                 "provenance/deposit/manifest_views_2026-12-24.json",
                 # The archive of the evaluation reports is local, but its record, the script that
                 # packs it and that script's test ship (#2338). So does the record of where each
                 # path indexed by the execution accounts is, with its script and test.
                 "provenance/deposit/evaluation_reports_archive_2026-12-24.json",
                 "scripts/adhoc/archive_evaluation_reports_20261224.py",
                 "tests/test_scripts/test_archive_evaluation_reports_20261224.py",
                 "provenance/deposit/account_index_check_2026-12-24.json",
                 "scripts/adhoc/check_account_index_paths_20261224.py",
                 "tests/test_scripts/test_check_account_index_paths_20261224.py",
                 "provenance/deposit/deposit_clearance_2026-12-20.json",
                 "provenance/deposit/ingredient_tables_licence_2026-12-04.json",
                 "provenance/deposit/ingredient_tables_label_2026-12-04.json",
                 "provenance/deposit/ingredient_citation_updates_2026-12-04/summary.json",
                 "scripts/adhoc/archive_ingredient_terms_20261221.py",
                 "scripts/adhoc/archive_trial_records_20261204.py",
                 "tests/test_scripts/test_archive_ingredient_terms_20261221.py",
                 # The surveys' archive is local, but its record, the decisions about it, the
                 # script that packs it and that script's test ship (#2316, #2334).
                 "provenance/deposit/fault_review_surveys_archive_2026-12-23.json",
                 "provenance/deposit/fault_review_surveys_decisions_2026-12-23.json",
                 "scripts/adhoc/archive_fault_review_surveys_20261223.py",
                 "tests/test_scripts/test_archive_fault_review_surveys_20261223.py",
                 # The deposit leaves the three model objects out since 2026-12-22 (#1852); the
                 # record of their identities, its script and that script's test still ship.
                 "provenance/deposit/art_590_model_objects_2026-12-01.json",
                 "provenance/deposit/kg_edges_cleaned_2026-12-01/merged-kg_edges.json",
                 "provenance/deposit/kg_edges_cleaned_2026-12-01/historical_merged-kg_edges.json",
                 "provenance/deposit/workbooks_redacted_2026-12-01/BER_CMM_results_v1.json",
                 "provenance/deposit/workbooks_redacted_2026-12-01/"
                 "plate_designs_v10_maxprooptblock_long__results_asezuran.json",
                 "docs/DEPOSIT_CANDIDATE_20261224.md",
                 "scripts/adhoc/prepare_deposit_candidate_20261224.py",
                 "scripts/adhoc/build_deposit_manifest_views_20261201.py",
                 # The views script imports it in main(), and its test does too; it needs only
                 # the standard library, so it ships with them (#1875, finding 1).
                 "scripts/adhoc/prepare_deposit_candidate_20261201.py",
                 "scripts/adhoc/clean_kg_edge_carriage_returns_1842.py",
                 "scripts/adhoc/redact_round1_workbooks_20261201.py",
                 "scripts/adhoc/extract_art_590_model_objects_1852.py",
                 # A script that made a shipped record ships although its inputs are left
                 # out; only scripts that cannot be imported there, and the driver, stay out
                 # (#1862, finding 4c).
                 "scripts/adhoc/write_stage_reviewed_lists_20261224.py",
                 "tests/test_scripts/test_deposit_candidate_20261224.py",
                 "tests/test_deposit_record_paths_1869.py",
                 "tests/test_scripts/test_deposit_manifest_views_20261201.py",
                 "tests/test_scripts/test_clean_kg_edge_carriage_returns_1842.py",
                 "tests/test_scripts/test_redact_round1_workbooks_20261201.py",
                 "tests/test_scripts/test_extract_art_590_model_objects_1852.py"):
        assert path in kept, path
    # The records of the 2026-12-01, 2026-12-02, 2026-12-04, 2026-12-21, 2026-12-22 and 2026-12-23
    # candidates leave, with the scripts that cannot run here, as the 2026-11-26 ones did (#1713).
    # So do the records and the script of the surveys archive that only the 2026-12-22 candidate
    # carried, and the record of the manifest copies that the 2026-12-23 candidate carried.
    for path in ("provenance/deposit/candidate_2026-12-23.json",
                 "provenance/deposit/successor_additions_2026-12-23.json",
                 "provenance/deposit/private_strings_stage_mentions_20261223.json",
                 "provenance/deposit/manifest_views_2026-12-22.json",
                 "docs/DEPOSIT_CANDIDATE_20261223.md",
                 "scripts/adhoc/prepare_deposit_candidate_20261223.py",
                 "scripts/adhoc/write_stage_reviewed_lists_20261223.py",
                 "tests/test_scripts/test_deposit_candidate_20261223.py",
                 "tests/test_scripts/test_write_stage_reviewed_lists_20261223.py",
                 "scripts/adhoc/mint_deposit_candidate_20261224.sh",
                 "provenance/deposit/art_740_stage_mentions_20261224.json",
                 "provenance/deposit/candidate_2026-12-22.json",
                 "provenance/deposit/successor_additions_2026-12-22.json",
                 "provenance/deposit/private_strings_stage_mentions_20261222.json",
                 "docs/DEPOSIT_CANDIDATE_20261222.md",
                 "scripts/adhoc/prepare_deposit_candidate_20261222.py",
                 "scripts/adhoc/write_stage_reviewed_lists_20261222.py",
                 "tests/test_scripts/test_deposit_candidate_20261222.py",
                 "tests/test_scripts/test_write_stage_reviewed_lists_20261222.py",
                 "provenance/deposit/fault_review_surveys_archive_2026-12-21.json",
                 "provenance/deposit/fault_review_surveys_decisions_2026-12-21.json",
                 "scripts/adhoc/archive_fault_review_surveys_20261221.py",
                 "tests/test_scripts/test_archive_fault_review_surveys_20261221.py",
                 "scripts/adhoc/mint_deposit_candidate_20261223.sh",
                 "provenance/deposit/art_740_stage_mentions_20261223.json",
                 "provenance/deposit/candidate_2026-12-21.json",
                 "provenance/deposit/successor_additions_2026-12-21.json",
                 "provenance/deposit/private_strings_stage_mentions_20261221.json",
                 "provenance/deposit/manifest_views_2026-12-21.json",
                 "docs/DEPOSIT_CANDIDATE_20261221.md",
                 "scripts/adhoc/prepare_deposit_candidate_20261221.py",
                 "scripts/adhoc/write_stage_reviewed_lists_20261221.py",
                 "tests/test_scripts/test_deposit_candidate_20261221.py",
                 "tests/test_scripts/test_write_stage_reviewed_lists_20261221.py",
                 "scripts/adhoc/mint_deposit_candidate_20261222.sh",
                 "provenance/deposit/art_740_stage_mentions_20261222.json",
                 "provenance/deposit/candidate_2026-12-04.json",
                 "provenance/deposit/successor_additions_2026-12-04.json",
                 "provenance/deposit/private_strings_stage_mentions_20261204.json",
                 "provenance/deposit/manifest_views_2026-12-04.json",
                 "docs/DEPOSIT_CANDIDATE_20261204.md",
                 "scripts/adhoc/prepare_deposit_candidate_20261204.py",
                 "scripts/adhoc/write_stage_reviewed_lists_20261204.py",
                 "tests/test_scripts/test_deposit_candidate_20261204.py",
                 "tests/test_scripts/test_write_stage_reviewed_lists_20261204.py",
                 "scripts/adhoc/mint_deposit_candidate_20261221.sh",
                 "provenance/deposit/art_740_stage_mentions_20261221.json",
                 "provenance/deposit/candidate_2026-12-02.json",
                 "provenance/deposit/successor_additions_2026-12-02.json",
                 "provenance/deposit/private_strings_stage_mentions_20261202.json",
                 "provenance/deposit/manifest_views_2026-12-01.json",
                 "docs/DEPOSIT_CANDIDATE_20261202.md",
                 "scripts/adhoc/derive_successor_additions_20261202.py",
                 "scripts/adhoc/prepare_deposit_candidate_20261202.py",
                 "scripts/adhoc/write_stage_reviewed_lists_20261202.py",
                 "tests/test_scripts/test_deposit_candidate_20261202.py",
                 "tests/test_scripts/test_write_stage_reviewed_lists_20261202.py",
                 "scripts/adhoc/mint_deposit_candidate_20261204.sh",
                 "provenance/deposit/art_740_stage_mentions_20261204.json",
                 "provenance/deposit/candidate_2026-12-01.json",
                 "provenance/deposit/successor_additions_2026-12-01.json",
                 "provenance/deposit/private_strings_stage_mentions_20261201.json",
                 "docs/DEPOSIT_CANDIDATE_20261201.md",
                 "scripts/adhoc/write_stage_reviewed_lists_20261201.py",
                 "tests/test_scripts/test_deposit_candidate_20261201.py",
                 "scripts/adhoc/select_successor_additions_20261201.py",
                 "scripts/adhoc/mint_deposit_candidate_20261201.sh",
                 "scripts/adhoc/mint_deposit_candidate_20261202.sh",
                 "provenance/deposit/art_740_stage_mentions_20261201.json",
                 "provenance/deposit/art_740_stage_mentions_20261202.json",
                 "tests/test_scripts/test_select_successor_additions_20261201.py"):
        assert path not in kept, path
    for path in ("provenance/deposit/round2_release_view_records.json", "scripts/adhoc/round2_release_view_1805.py",
                 "provenance/art_590_prediction_errors/inputs/art_cv_590.csv",
                 "provenance/art_590_prediction_errors/inputs/art_training_590.csv",
                 "provenance/gaps/r2_art_590_run_not_held.yaml"):
        assert path in kept, path
    # The gap loader reads every round's list, and the instrument-assay gate reads the plan. The
    # plan record holds the plan only; a test of that record checks it (#1680).
    for path in ("provenance/rounds/round3_gaps.yaml", "provenance/plans/round3.yaml",
                 ".claude/prompts/V8_QUICK_START.md"):
        assert path in kept, path


def _tracked_plan() -> tuple[set[str], set[str]]:
    """The tracked paths that the release scope keeps and leaves out; skips where they cannot be told."""
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    tracked = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"], capture_output=True, check=False
    )
    if tracked.returncode != 0 or not tracked.stdout:
        pytest.skip("not a Git checkout")
    if (REPO_ROOT / clean_tree.MANIFEST).is_file():
        pytest.skip("this checkout is itself a clean tree: the left-out paths are absent")
    entries = [("100644", "0" * 40, path) for path in tracked.stdout.decode().split("\0") if path]
    chosen = clean_tree.plan(entries, registry)
    return {path for _, _, path in chosen["kept"]}, set(chosen["left_out_paths"])


def _links_to_left_out(root: Path, kept: set[str], left_out: set[str]) -> list[str]:
    """Relative links of the kept Markdown files under `root` to a path the plan leaves out.

    A target is left out when it is a left-out file, or a directory that holds left-out files
    and no kept one. A page that is a symlink resolves its links from its target's directory.
    """
    from microgrowagents.analysis.markdown_links import extract_targets, is_checkable

    root = root.resolve()
    found = []
    for page in sorted(path for path in kept if path.endswith(".md")):
        source = root / page
        if not source.is_file():
            continue
        base = source.resolve().parent
        for target in extract_targets(source.read_text(encoding="utf-8")):
            clean = target.split("#", 1)[0]
            if not is_checkable(target) or not clean:
                continue
            resolved = (base / clean).resolve()
            if not resolved.is_relative_to(root):
                continue  # check-links reports a target outside the repository
            rel = resolved.relative_to(root).as_posix()
            inside = f"{rel}/"
            only_left_out = (any(path.startswith(inside) for path in left_out)
                             and not any(path.startswith(inside) for path in kept))
            if rel in left_out or only_left_out:
                found.append(f"{page} -> {target}")
    return found


def test_a_kept_page_that_links_to_a_left_out_path_is_found(tmp_path: Path) -> None:
    """#2336: the link is to a file that exists here, so check-links cannot see it."""
    pages = {
        "TASKS.md": "[kept](records/kept.json) [gone](records/gone.json#part) [web](https://example.invalid/x)\n"
                    "[folder](old/) [mixed](records/)\n\n```\n[example](records/gone.json)\n```\n",
        "docs/page.md": "[up](../records/gone.json) [here](other.md)\n",
        "docs/other.md": "no link\n",
        "docs/left_out_page.md": "[gone](../records/gone.json)\n",
    }
    for name, text in pages.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    kept = {"TASKS.md", "docs/page.md", "docs/other.md", "records/kept.json"}
    left_out = {"docs/left_out_page.md", "records/gone.json", "old/a.json", "old/b.json"}

    assert _links_to_left_out(tmp_path, kept, left_out) == [
        "TASKS.md -> records/gone.json#part",
        "TASKS.md -> old/",
        "docs/page.md -> ../records/gone.json",
    ]


def test_no_kept_page_links_to_a_tracked_path_the_tree_leaves_out() -> None:
    """#2336: a page that ships links only to what ships.

    Here both files exist, so `just check-links` passes; inside a built tree without `.git` the
    link tests skip (#1871). So the links of the kept pages are compared with the plan.
    """
    kept, left_out = _tracked_plan()

    found = _links_to_left_out(REPO_ROOT, kept, left_out)

    assert not found, found


def _module(path: str) -> str:
    """The dotted module name of a tracked Python file."""
    return path.removesuffix("/__init__.py").removesuffix(".py").removeprefix("src/").replace("/", ".")


def _import_statements(node: ast.AST, *, in_functions: bool, guarded_count: bool) -> Iterator[ast.Import | ast.ImportFrom]:
    """The import statements below `node`, without those of a function or a guarded `try` if not wanted."""
    skipped: list[ast.stmt] = []
    if isinstance(node, ast.Try) and not guarded_count:
        caught = {name.id for handler in node.handlers for name in ast.walk(handler.type or ast.Name("ImportError"))
                  if isinstance(name, ast.Name)}
        if caught & {"ImportError", "ModuleNotFoundError"}:
            skipped = node.body
    for child in ast.iter_child_nodes(node):
        if child in skipped or (isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef) and not in_functions):
            continue
        if isinstance(child, ast.Import | ast.ImportFrom):
            yield child
        yield from _import_statements(child, in_functions=in_functions, guarded_count=guarded_count)


def _imports_of_left_out(root: Path, kept: set[str], left_out: set[str]) -> list[str]:
    """Import statements of the kept Python files under `root` that name a left-out module.

    An import inside a function counts too: the file then loads without the module, but mypy
    still looks the name up. Relative imports are resolved against the file's package. Two kinds
    are accepted:

    - in `tests/`, an import inside a function: the tests that need a left-out file skip in the
      tree, and their mypy scope does not follow imports;
    - in `src/`, an import whose `try` handles its absence, as the Round-3 builder's does (#1670).
    """
    modules = {_module(path) for path in left_out if path.endswith(".py")}
    stems = {module.rpartition(".")[2] for module in modules}
    found = []
    for path in sorted(path for path in kept if path.endswith(".py")):
        source = root / path
        if source.is_symlink() or not source.is_file():
            continue
        text = source.read_text(encoding="utf-8")
        if not any(stem in text for stem in stems):
            continue
        package = _module(path).split(".")
        if not path.endswith("/__init__.py"):
            package.pop()
        for node in _import_statements(ast.parse(text), in_functions=not path.startswith("tests/"),
                                       guarded_count=not path.startswith("src/")):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                above = package[: len(package) - node.level + 1] if node.level else []
                base = ".".join([*above, *([node.module] if node.module else [])])
                names = [base, *(f"{base}.{alias.name}" for alias in node.names)]
            found += [f"{path}:{node.lineno} -> {name}" for name in names if name in modules]
    return found


def test_a_kept_file_that_imports_a_left_out_module_is_found(tmp_path: Path) -> None:
    """#2346: the module exists here, so neither mypy nor a test run can see it."""
    files = {
        "scripts/adhoc/tool.py": "from scripts.adhoc import kept, gone\n\n\n"
                                 "def f() -> None:\n    import scripts.adhoc.gone as other\n"
                                 "    from scripts.adhoc.gone import x\n",
        "scripts/adhoc/by_name.py": 'import importlib\n\nimportlib.import_module("scripts.adhoc.gone")\n',
        "scripts/adhoc/guarded.py": "try:\n    from scripts.adhoc import gone\nexcept ImportError:\n    pass\n",
        "src/pkg/a.py": "from pkg.left import y\nfrom . import b\n",
        "src/pkg/b.py": "from .left import y\nfrom . import left\n",  # #2352: relative imports count
        "src/pkg/sub/__init__.py": "from ..left.part import z\nfrom .left import own\n",
        "src/pkg/__init__.py": "try:\n    from .left import y\nexcept ModuleNotFoundError:\n    y = None\n"
                               "try:\n    from .left import y\nexcept ValueError:\n    from .left import y\n",
        "tests/test_tool.py": "from scripts.adhoc import gone\n\n\ndef test_x() -> None:\n"
                              "    from scripts.adhoc import gone\n",
        "scripts/adhoc/left_out_too.py": "from scripts.adhoc import gone\n",
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    left_out = {"scripts/adhoc/gone.py", "src/pkg/left/__init__.py", "src/pkg/left/part.py",
                "scripts/adhoc/left_out_too.py"}

    assert _imports_of_left_out(tmp_path, set(files) - left_out, left_out) == [
        "scripts/adhoc/guarded.py:2 -> scripts.adhoc.gone",
        "scripts/adhoc/tool.py:1 -> scripts.adhoc.gone",
        "scripts/adhoc/tool.py:5 -> scripts.adhoc.gone",
        "scripts/adhoc/tool.py:6 -> scripts.adhoc.gone",
        "src/pkg/__init__.py:6 -> pkg.left",
        "src/pkg/__init__.py:8 -> pkg.left",
        "src/pkg/a.py:1 -> pkg.left",
        "src/pkg/b.py:1 -> pkg.left",
        "src/pkg/b.py:2 -> pkg.left",
        "src/pkg/sub/__init__.py:1 -> pkg.left.part",
        "tests/test_tool.py:1 -> scripts.adhoc.gone",
    ]


def test_no_kept_file_imports_a_module_the_tree_leaves_out() -> None:
    """#2346: the public tree must pass its own `just mypy-scopes`."""
    kept, left_out = _tracked_plan()

    found = _imports_of_left_out(REPO_ROOT, kept, left_out)

    assert not found, found
