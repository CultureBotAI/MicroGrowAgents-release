"""Where each path that the execution accounts index can be found (#2338, item 6).

The three execution accounts index files and folders by path and SHA-256, and most of them were
never tracked. The owner decided on 2026-12-23 that a tracked record says, for each indexed path,
whether it is in the public code release, in the deposit, or in neither, and whether a file in
neither was found on the development machine with the indexed hash. The check compares hashes,
and the record says "checked".

The first tests run the script on an invented tree. The last ones read the tracked record against
this tree: the accounts, the files that are here, the record of the archive in the deposit.
"""

from __future__ import annotations

import functools
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.adhoc import check_account_index_paths_20261224 as check
from tests.release_tree import declared_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = "outputs/reports/reports.zip"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(root: Path, name: str, data: bytes) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


#: What the invented account indexes: name -> the bytes the index was taken of.
INDEXED = {
    "provenance/runs.json": b"runs",
    "outputs/x/run_register.jsonl": b"register",
    "outputs/x/reports/r1/MANIFEST.json": b"manifest of r1",
    "outputs/x/reports/r1/summary.json": b"summary of r1",
    "outputs/x/reports/r2/MANIFEST.json": b"manifest of r2",
    "outputs/audit.json": b"audit",
    "outputs/receipt.json": b"receipt with a home path",
    "outputs/a.json": b"a",
    "outputs/b.json": b"b",
    "outputs/c.json": b"c",
}


def _account() -> dict[str, Any]:
    def file(name: str) -> dict[str, str]:
        return {"path": name, "sha256": _sha(INDEXED[name])}

    return {
        "cohort": "an invented cohort",
        "registration": file("provenance/runs.json"),
        "run_register": file("outputs/x/run_register.jsonl"),
        "reports": {
            "report": {
                "path": "outputs/x/reports/r1",
                "manifest_sha256": _sha(INDEXED["outputs/x/reports/r1/MANIFEST.json"]),
                "summary_sha256": _sha(INDEXED["outputs/x/reports/r1/summary.json"]),
            },
            "diagnostic": {
                "path": "outputs/x/reports/r2",
                "manifest_sha256": _sha(INDEXED["outputs/x/reports/r2/MANIFEST.json"]),
            },
        },
        "audit_receipt": file("outputs/audit.json"),
        "preservation_receipt": file("outputs/receipt.json"),
        "receipts": [file("outputs/a.json"), file("outputs/b.json"), file("outputs/c.json")],
        "sequence": [{"registration": file("provenance/runs.json")}],
        "configuration": "provenance/a_file_named_without_a_hash.yaml",
    }


def _archive_record() -> dict[str, Any]:
    """The record of an invented archive: one folder, one receipt, one masked copy."""
    folder = "outputs/x/reports/r1"
    return {
        "archive": {"repository_path": ARCHIVE, "sha256": "f" * 64, "size_bytes": 10},
        "items": [
            {
                "kind": "folder",
                "path": folder,
                "manifest_sha256": _sha(INDEXED[f"{folder}/MANIFEST.json"]),
                "files": [f"{folder}/MANIFEST.json", f"{folder}/summary.json"],
            },
            {"kind": "file", "path": "outputs/audit.json", "sha256": _sha(INDEXED["outputs/audit.json"])},
            {
                "kind": "masked_copy",
                "original": {"path": "outputs/receipt.json", "sha256": _sha(INDEXED["outputs/receipt.json"])},
                "copy": {"name": "outputs/receipt.masked.json", "sha256": _sha(b"masked")},
            },
        ],
        "members": [
            {"name": f"{folder}/MANIFEST.json", "sha256": _sha(INDEXED[f"{folder}/MANIFEST.json"])},
            {"name": f"{folder}/summary.json", "sha256": _sha(INDEXED[f"{folder}/summary.json"])},
            {"name": "outputs/audit.json", "sha256": _sha(INDEXED["outputs/audit.json"])},
            {"name": "outputs/receipt.masked.json", "sha256": _sha(b"masked")},
        ],
    }


def _tree(root: Path, files: dict[str, bytes]) -> Path:
    """A built public tree with these files and the manifest that declares it."""
    for name, data in files.items():
        _write(root, name, data)
    manifest = {
        "git_history": "none",
        "source_commit": "c" * 40,
        "tree_sha256": "d" * 64,
        "files": [
            *[{"path": name, "sha256": _sha(data)} for name, data in sorted(files.items())],
            {"path": "a_link.md", "mode": "120000", "symlink_target": "README.md"},
        ],
    }
    _write(root, "RELEASE_MANIFEST.json", json.dumps(manifest).encode("utf-8"))
    return root


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    return _tree(
        tmp_path / "tree",
        {"provenance/runs.json": b"runs", "provenance/x_run_register.jsonl": b"register", "README.md": b"read me"},
    )


@pytest.fixture
def roots(tmp_path: Path) -> list[tuple[str, Path]]:
    """Two places on an invented development machine."""
    first, second = tmp_path / "checkout", tmp_path / "worktree"
    for name in ("outputs/receipt.json", "outputs/a.json", "outputs/x/reports/r2/MANIFEST.json"):
        _write(first, name, INDEXED[name])
    _write(first, "outputs/b.json", b"other bytes")
    second.mkdir()
    return [("the checkout", first), ("the worktree", second)]


def _rows(tree: Path, roots: list[tuple[str, Path]], account: dict[str, Any] | None = None) -> dict[str, dict]:
    found = check.check_account(account or _account(), check.release_files(tree), _archive_record(), roots)
    return {row["path"]: row for row in found["paths"]}


# --- what an account indexes


def test_each_indexed_path_is_listed_once_with_its_hashes_and_every_place() -> None:
    rows = {row["path"]: row for row in check.indexed_paths(_account())}
    assert sorted(rows) == sorted(
        {
            "provenance/runs.json", "outputs/x/run_register.jsonl", "outputs/x/reports/r1",
            "outputs/x/reports/r2", "outputs/audit.json", "outputs/receipt.json",
            "outputs/a.json", "outputs/b.json", "outputs/c.json",
        }
    )
    assert rows["provenance/runs.json"]["indexed_at"] == ["registration", "sequence[0].registration"]
    assert rows["provenance/runs.json"]["indexed"] == {"sha256": _sha(b"runs")}
    assert set(rows["outputs/x/reports/r1"]["indexed"]) == {"manifest_sha256", "summary_sha256"}
    assert rows["outputs/a.json"]["indexed_at"] == ["receipts[0]"]
    # A file named without a hash beside it is not an indexed path.
    assert "provenance/a_file_named_without_a_hash.yaml" not in rows


def test_a_path_indexed_with_two_different_hashes_is_refused() -> None:
    account = _account()
    account["sequence"][0]["registration"]["sha256"] = _sha(b"another")
    with pytest.raises(ValueError, match="two different"):
        check.indexed_paths(account)


def test_a_path_without_a_hash_beside_it_is_refused() -> None:
    with pytest.raises(ValueError, match="no hash"):
        check.indexed_paths({"report": {"path": "outputs/somewhere"}})


# --- the code release


def test_a_tree_that_declares_no_public_build_is_refused(tmp_path: Path) -> None:
    _write(tmp_path, "RELEASE_MANIFEST.json", json.dumps({"files": []}).encode("utf-8"))
    with pytest.raises(ValueError, match="not a built public tree"):
        check.release_files(tmp_path)


def test_a_file_in_the_tree_with_the_indexed_hash_is_in_the_code_release(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    row = _rows(tree, roots)["provenance/runs.json"]
    assert row["found"] == "code_release" and row["released_at"] == "provenance/runs.json"
    assert "on_the_development_machine" not in row


def test_an_identical_copy_at_another_path_is_in_the_code_release_and_is_named(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    row = _rows(tree, roots)["outputs/x/run_register.jsonl"]
    assert row["found"] == "code_release" and row["released_at"] == "provenance/x_run_register.jsonl"
    assert "released_with_other_bytes" not in row


def test_a_file_released_with_other_bytes_is_not_counted_and_is_marked(
    tmp_path: Path, roots: list[tuple[str, Path]]
) -> None:
    tree = _tree(tmp_path / "other", {"provenance/runs.json": b"rewritten for the release"})
    row = _rows(tree, roots)["provenance/runs.json"]
    assert row["found"] == "neither" and row["released_with_other_bytes"] is True


def test_a_copy_elsewhere_does_not_hide_other_bytes_at_the_indexed_path(
    tmp_path: Path, roots: list[tuple[str, Path]]
) -> None:
    # #2344: the copy was returned before the indexed path itself was looked at.
    tree = _tree(
        tmp_path / "both",
        {
            "outputs/x/run_register.jsonl": b"rewritten for the release",
            "provenance/x_run_register.jsonl": b"register",
        },
    )
    row = _rows(tree, roots)["outputs/x/run_register.jsonl"]
    assert row["found"] == "code_release" and row["released_at"] == "provenance/x_run_register.jsonl"
    assert row["released_with_other_bytes"] is True


def test_a_folder_of_which_the_release_holds_one_file_unchanged_is_not_marked(
    tmp_path: Path, roots: list[tuple[str, Path]]
) -> None:
    # The mark is for a file with another hash, not for a folder that is in the release in part.
    folder = "outputs/x/reports/r1"
    tree = _tree(tmp_path / "part", {f"{folder}/MANIFEST.json": INDEXED[f"{folder}/MANIFEST.json"]})
    row = _rows(tree, roots)[folder]
    assert row["found"] == "deposit" and "released_with_other_bytes" not in row


def test_a_folder_whose_summary_the_release_holds_with_other_bytes_is_marked(
    tmp_path: Path, roots: list[tuple[str, Path]]
) -> None:
    folder = "outputs/x/reports/r1"
    tree = _tree(
        tmp_path / "summary",
        {
            f"{folder}/MANIFEST.json": INDEXED[f"{folder}/MANIFEST.json"],
            f"{folder}/summary.json": b"another summary",
        },
    )
    row = _rows(tree, roots)[folder]
    assert row["found"] == "deposit" and row["released_with_other_bytes"] is True


def test_a_tree_whose_file_is_not_the_one_its_manifest_lists_is_refused(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    (tree / "provenance/runs.json").write_bytes(b"changed after the build")
    rows = _rows(tree, roots)
    with pytest.raises(ValueError, match="not the bytes the tree's manifest lists"):
        check.confirm_released(tree, list(rows.values()))


def test_a_folder_is_in_the_code_release_by_its_manifest_and_summary(
    tmp_path: Path, roots: list[tuple[str, Path]]
) -> None:
    folder = "outputs/x/reports/r1"
    files = {f"{folder}/{name}": INDEXED[f"{folder}/{name}"] for name in ("MANIFEST.json", "summary.json")}
    assert _rows(_tree(tmp_path / "both", files), roots)[folder]["found"] == "code_release"
    files[f"{folder}/summary.json"] = b"another summary"
    assert _rows(_tree(tmp_path / "one", files), roots)[folder]["found"] == "deposit"


# --- the deposit


def test_a_folder_a_file_and_a_masked_copy_in_the_archive_are_in_the_deposit(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    rows = _rows(tree, roots)
    folder, receipt, masked = (
        rows["outputs/x/reports/r1"], rows["outputs/audit.json"], rows["outputs/receipt.json"]
    )
    assert folder["found"] == receipt["found"] == "deposit"
    assert folder["archive"] == receipt["archive"] == masked["archive"] == ARCHIVE
    # The indexed bytes of the masked file are not released: a copy is.
    assert masked["found"] == "deposit_masked_copy" and masked["copy"] == "outputs/receipt.masked.json"
    assert masked["on_the_development_machine"] == "found with the indexed hash"
    assert masked["found_in"] == "the checkout"


def test_an_archive_item_with_another_hash_is_not_the_indexed_one(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    account = _account()
    account["audit_receipt"]["sha256"] = _sha(b"an earlier audit")
    account["reports"]["report"]["manifest_sha256"] = _sha(b"an earlier manifest")
    rows = _rows(tree, roots, account)
    assert rows["outputs/audit.json"]["found"] == rows["outputs/x/reports/r1"]["found"] == "neither"


# --- neither release: the development machine


def test_a_path_in_neither_release_says_what_the_development_machine_has(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    rows = _rows(tree, roots)
    assert {name: rows[name]["found"] for name in ("outputs/a.json", "outputs/b.json", "outputs/c.json")} == {
        "outputs/a.json": "neither", "outputs/b.json": "neither", "outputs/c.json": "neither",
    }
    assert rows["outputs/a.json"]["on_the_development_machine"] == "found with the indexed hash"
    assert rows["outputs/a.json"]["found_in"] == "the checkout"
    assert rows["outputs/b.json"]["on_the_development_machine"] == "found with another hash"
    assert rows["outputs/c.json"]["on_the_development_machine"] == "not found"
    assert "found_in" not in rows["outputs/c.json"]
    # A folder is found by its MANIFEST.json.
    assert rows["outputs/x/reports/r2"]["on_the_development_machine"] == "found with the indexed hash"


def test_a_later_place_is_searched_when_the_first_lacks_the_file(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    _write(roots[1][1], "outputs/c.json", INDEXED["outputs/c.json"])
    _write(roots[1][1], "outputs/b.json", INDEXED["outputs/b.json"])
    rows = _rows(tree, roots)
    assert rows["outputs/c.json"]["found_in"] == "the worktree"
    # A copy with the indexed hash is preferred to one with other bytes in an earlier place.
    assert rows["outputs/b.json"]["on_the_development_machine"] == "found with the indexed hash"
    assert rows["outputs/b.json"]["found_in"] == "the worktree"


def test_a_folder_needs_its_summary_too_when_the_account_indexes_one(
    tree: Path, roots: list[tuple[str, Path]]
) -> None:
    account = _account()
    account["reports"]["diagnostic"]["summary_sha256"] = _sha(b"summary of r2")
    assert _rows(tree, roots, account)["outputs/x/reports/r2"]["on_the_development_machine"] == "not found"
    _write(roots[0][1], "outputs/x/reports/r2/summary.json", b"summary of r2")
    row = _rows(tree, roots, account)["outputs/x/reports/r2"]
    assert row["on_the_development_machine"] == "found with the indexed hash"


def test_the_totals_count_each_path_once(tree: Path, roots: list[tuple[str, Path]]) -> None:
    found = check.check_account(_account(), check.release_files(tree), _archive_record(), roots)
    assert found["totals"] == {
        "indexed_paths": 9,
        "code_release": 2,
        "deposit": 2,
        "deposit_masked_copy": 1,
        "neither": 4,
        "neither_found_with_the_indexed_hash": 2,
        "neither_found_with_another_hash": 1,
        "neither_not_found": 1,
    }


# --- the tracked record


@functools.cache
def _record() -> dict[str, Any]:
    return json.loads((REPO_ROOT / check.RECORD).read_text(encoding="utf-8"))


PROSE = ("decision", "what_was_checked", "what_was_not_checked", "how_to_read", "status")


def _hash_here(name: str) -> str | None:
    path = REPO_ROOT / name
    return _sha(path.read_bytes()) if path.is_file() else None


def _tracked_here() -> set[str]:
    """The tracked files of this checkout; none where there is no Git history to ask."""
    if not (REPO_ROOT / ".git").exists():
        return set()
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, check=True, capture_output=True
    ).stdout.decode("utf-8")
    return {name for name in listed.split("\0") if name}


def test_the_record_says_checked_and_claims_no_reading() -> None:
    """Owner decision of 2026-12-23: the record is of a mechanical check and says so."""
    text = " ".join(json.dumps(_record()[key]) for key in PROSE).lower()
    assert "review" not in text and "audit" not in text and "verified" not in text
    assert "checked" in text and "compares hashes" in text and "nobody" in text
    assert _record()["issue"] == "#2338" and _record()["made_by"] == check.GENERATOR
    whole = json.dumps(_record())
    assert "/Users/" not in whole and "/home/" not in whole


def test_the_record_covers_the_three_accounts_and_every_indexed_path() -> None:
    assert [account["path"] for account in _record()["accounts"]] == list(check.ACCOUNTS)
    for account in _record()["accounts"]:
        document = json.loads((REPO_ROOT / account["path"]).read_text(encoding="utf-8"))
        indexed = check.indexed_paths(document)
        rows = account["paths"]
        assert [row["path"] for row in rows] == [row["path"] for row in indexed]
        for row, now in zip(rows, indexed, strict=True):
            assert (row["indexed"], row["indexed_at"]) == (now["indexed"], now["indexed_at"]), row["path"]


def test_the_totals_follow_from_the_rows() -> None:
    whole: dict[str, int] = {}
    for account in _record()["accounts"]:
        assert account["totals"] == check.totals_of(account["paths"])
        for key, value in account["totals"].items():
            whole[key] = whole.get(key, 0) + value
    assert _record()["totals"] == whole
    assert whole["indexed_paths"] == sum(
        whole[key] for key in ("code_release", "deposit", "deposit_masked_copy", "neither")
    )
    # Every file in neither release was on the development machine with the indexed hash.
    assert whole["neither"] == whole["neither_found_with_the_indexed_hash"] > 0


def test_each_path_in_the_code_release_is_here_with_the_indexed_hash() -> None:
    """Holds in the development checkout and inside a built public tree alike."""
    released = [row for account in _record()["accounts"] for row in account["paths"] if row["found"] == "code_release"]
    assert released
    for row in released:
        for name, sha256 in check.identifying_files(row, row["released_at"]).items():
            assert _hash_here(name) == sha256, name


def test_no_path_outside_the_code_release_is_a_tracked_file_here() -> None:
    others = [row["path"] for account in _record()["accounts"] for row in account["paths"] if row["found"] != "code_release"]
    assert others
    if declared_manifest(REPO_ROOT) is not None:
        assert [name for name in others if (REPO_ROOT / name).exists()] == []
        return
    tracked = _tracked_here()
    if not tracked:
        pytest.skip("neither a built public tree nor a checkout with Git history")
    assert [name for name in others if name in tracked or any(t.startswith(name + "/") for t in tracked)] == []


def test_each_path_in_the_deposit_is_in_the_archive_its_record_describes() -> None:
    archive = json.loads((REPO_ROOT / _record()["deposit"]["archive_record"]).read_text(encoding="utf-8"))
    assert _record()["deposit"]["archive"] == archive["archive"]
    in_deposit = [
        row for account in _record()["accounts"] for row in account["paths"] if row["found"].startswith("deposit")
    ]
    assert len(in_deposit) == archive["totals"]["items"] == 6
    for row in in_deposit:
        assert check.in_deposit(row, archive) == {
            key: row[key] for key in ("found", "archive", "copy") if key in row
        }, row["path"]
    assert sum(row["found"] == "deposit_masked_copy" for row in in_deposit) == 1


def test_the_archive_is_a_member_of_the_current_deposit_candidate() -> None:
    registry = json.loads((REPO_ROOT / "provenance/deposit/release_scope_2026-11-16.json").read_text(encoding="utf-8"))
    current = json.loads((REPO_ROOT / registry["deposit_candidate"]["current"]).read_text(encoding="utf-8"))
    members = {item["repository_path"]: item["sha256"] for item in current["payload_items"]}
    archive = _record()["deposit"]["archive"]
    assert members.get(archive["repository_path"]) == archive["sha256"]


def test_the_candidates_page_gives_the_records_counts_and_says_checked() -> None:
    """The page's table is the record's totals, and its section claims no more than the record does."""
    page = (REPO_ROOT / "docs/DEPOSIT_CANDIDATE_20261224.md").read_text(encoding="utf-8")
    section = page.split("## Where the files that the execution accounts index are", 1)[1].split("\n## ", 1)[0]
    flat = " ".join(section.replace("**", "").split())
    columns = ("indexed_paths", "code_release", "deposit", "deposit_masked_copy", "neither")
    for account in _record()["accounts"]:
        cells = " | ".join(str(account["totals"][name]) for name in columns)
        assert f"| `{account['path']}` | {cells} |" in section, account["path"]
    totals = _record()["totals"]
    assert "| All three | " + " | ".join(str(totals[name]) for name in columns) + " |" in section
    assert totals["neither_found_with_the_indexed_hash"] == totals["neither"] == 97
    assert f"The {totals['neither']} paths in neither release were each found" in flat
    renamed = [
        row
        for account in _record()["accounts"]
        for row in account["paths"]
        if row["found"] == "code_release" and row["released_at"] != row["path"]
    ]
    assert len(renamed) == 6 and f"Six of the {totals['code_release']} paths in the code release" in flat
    assert _record()["code_release"]["tree_built_from_commit"][:8] in section
    lowered = flat.lower()
    assert "review" not in lowered and "audit" not in lowered and "verified" not in lowered
    assert "checked" in lowered and "compares hashes" in lowered and "nobody opened or read a file" in lowered



# --- the command line


def test_the_record_step_writes_once_and_the_check_step_compares(
    tmp_path: Path, tree: Path, roots: list[tuple[str, Path]], capsys: pytest.CaptureFixture[str]
) -> None:
    repository = tmp_path / "repository"
    _write(repository, "provenance/account.json", json.dumps(_account()).encode("utf-8"))
    _write(repository, "provenance/deposit/archive_record.json", json.dumps(_archive_record()).encode("utf-8"))
    candidate = {
        "candidate_id": "an-invented-candidate",
        "payload_items": [{"repository_path": ARCHIVE, "sha256": "f" * 64}],
    }
    _write(repository, "provenance/deposit/candidate.json", json.dumps(candidate).encode("utf-8"))
    output = tmp_path / "record.json"
    arguments = [
        "--repository", str(repository), "--tree", str(tree), "--account", "provenance/account.json",
        "--archive-record", "provenance/deposit/archive_record.json",
        "--candidate", "provenance/deposit/candidate.json", "--output", str(output),
        *[part for label, root in roots for part in ("--search-root", f"{label}={root}")],
    ]
    assert check.main(["record", *arguments]) == 0
    written = json.loads(output.read_text(encoding="utf-8"))
    assert written["deposit"]["candidate_id"] == "an-invented-candidate"
    assert written["code_release"]["tree_built_from_commit"] == "c" * 40
    assert written["development_machine"]["searched"] == ["the checkout", "the worktree"]
    assert str(tmp_path) not in output.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        check.main(["record", *arguments])
    assert check.main(["check", *arguments]) == 0
    _write(roots[0][1], "outputs/c.json", INDEXED["outputs/c.json"])
    assert check.main(["check", *arguments]) == 1
    assert "different" in capsys.readouterr().out


def test_a_candidate_that_does_not_hold_the_archive_is_refused(tmp_path: Path, tree: Path) -> None:
    repository = tmp_path / "repository"
    _write(repository, "provenance/account.json", json.dumps(_account()).encode("utf-8"))
    _write(repository, "provenance/deposit/archive_record.json", json.dumps(_archive_record()).encode("utf-8"))
    candidate = {"candidate_id": "an-invented-candidate", "payload_items": []}
    _write(repository, "provenance/deposit/candidate.json", json.dumps(candidate).encode("utf-8"))
    with pytest.raises(ValueError, match="does not hold the archive"):
        check.main([
            "record", "--repository", str(repository), "--tree", str(tree), "--account", "provenance/account.json",
            "--archive-record", "provenance/deposit/archive_record.json",
            "--candidate", "provenance/deposit/candidate.json", "--output", str(tmp_path / "record.json"),
        ])
