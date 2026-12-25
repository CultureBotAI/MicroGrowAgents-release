"""#1602 ("Withhold", owner 2026-11-20): the public clean tree carries no private Drive ID.

The Drive files named only by the private download configurations are link-readable (#135),
so shipping their IDs would publish them. The builder collects the Drive IDs named in the
registry's ``drive_withholding.sources``, keeps the ones the public manifests also name, and
replaces every other occurrence in the shipped tree with a numbered placeholder. The private
repository is not changed. The IDs below are synthetic.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
PRIVATE_FILE = "1PrivateDriveFileIdForTestsAaaa01"
PRIVATE_FOLDER = "1PrivateDriveFolderIdForTestsBb02"
PUBLIC_FILE = "1PublicDriveFileIdForTestsCccc03"
#: Forms the first token pattern missed (#1728): an ID that ends a sentence, an ID inside a
#: /file/d/<id>/view link, and a shared-drive ID (0A…, 19 characters).
PRIVATE_DOTTED = "1PrivateArchiveIdEndingSentenceD04"
PRIVATE_LINKED = "1PrivateLinkedFileIdForTestsEee05"
SHARED_DRIVE = "0ASharedDriveIdTst1"
PRIVATE = sorted([PRIVATE_FILE, PRIVATE_FOLDER, PRIVATE_DOTTED, PRIVATE_LINKED, SHARED_DRIVE])
#: The placeholder each ID gets: numbered in sorted order, long enough for the repository's
#: own gdrive-ID checks (20+ characters) and saying what it is (#1730).
PH = {identifier: f"withheld-1602-{n:02d}-not-public" for n, identifier in enumerate(PRIVATE, 1)}
CSV_PATH = "outputs/table.csv"
HASH_RECORD = "provenance/table_hash_record.json"
WITHHOLDING = {
    "decision": "#1602",
    "reason": "link-readable private data files (#135)",
    "sources": ["download.yaml"],
    "public": ["download_public.yaml"],
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.invalid",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _repo(
    tmp_path: Path,
    files: dict[str, str | bytes],
    withholding: dict | None = WITHHOLDING,
    csv: bytes = b"a,b\n1,2\n",
) -> tuple[Path, str, Path]:
    registry = {
        "follow_up_paper": {"tracked_paths": [{"path": "scripts/followup.py", "kind": "file"}]},
        "clean_tree": {"drive_withholding": withholding} if withholding else {},
        "kept_in_scope": [{"path": CSV_PATH, "tracked_in_git": False, "hash_record": HASH_RECORD}],
    }
    base: dict[str, str | bytes] = {
        "LICENSE": "licence\n",
        ".gitignore": "outputs/\n",
        "scripts/followup.py": "print('left out')\n",
        clean_tree.GENERATOR: "# builder placeholder\n",
        HASH_RECORD: json.dumps(
            {"path": CSV_PATH, "sha256": hashlib.sha256(csv).hexdigest(), "size_bytes": len(csv)}
        ),
        clean_tree.REGISTRY: json.dumps(registry),
        **files,
    }
    repo = tmp_path / "repo"
    for name, content in base.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "fixture")
    data_root = tmp_path / "data-root"
    (data_root / CSV_PATH).parent.mkdir(parents=True)
    (data_root / CSV_PATH).write_bytes(csv)
    return repo, _git(repo, "rev-parse", "HEAD"), data_root


FILES: dict[str, str | bytes] = {
    "download.yaml": (
        f"- url: gdrive:{PRIVATE_FILE}\n# previous folder: {PRIVATE_FOLDER}\n- url: gdrive:{PUBLIC_FILE}\n"
        f"# The previous archive was gdrive:{PRIVATE_DOTTED}.\n"
        f"# Linked: https://drive.google.com/file/d/{PRIVATE_LINKED}/view\n"
        f"# Shared drive: {SHARED_DRIVE}\n"
    ),
    "download_public.yaml": f"- url: gdrive:{PUBLIC_FILE}\n",
    "docs/notes.md": f"Drive `{PRIVATE_FILE}`; folder https://drive.google.com/drive/folders/{PRIVATE_FOLDER}; public `{PUBLIC_FILE}`.\n",
    "tests/test_urls.py": f'assert url == "gdrive:{PRIVATE_FILE}"\n',
    "README.md": "no locator here\n",
    "docs/more.md": f"Archive {PRIVATE_DOTTED}. Drive {SHARED_DRIVE}.\n",
}


def _all_text(tree: Path) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in sorted(tree.rglob("*")) if p.is_file())


def test_private_ids_are_replaced_and_public_ones_kept(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    text = _all_text(out)
    assert not [identifier for identifier in PRIVATE if identifier in text]  # manifest included
    assert (out / "download.yaml").read_text(encoding="utf-8") == (
        f"- url: gdrive:{PH[PRIVATE_FILE]}\n# previous folder: {PH[PRIVATE_FOLDER]}\n"
        f"- url: gdrive:{PUBLIC_FILE}\n"
        f"# The previous archive was gdrive:{PH[PRIVATE_DOTTED]}.\n"
        f"# Linked: https://drive.google.com/file/d/{PH[PRIVATE_LINKED]}/view\n"
        f"# Shared drive: {PH[SHARED_DRIVE]}\n"
    )
    assert (out / "docs/more.md").read_text(encoding="utf-8") == (
        f"Archive {PH[PRIVATE_DOTTED]}. Drive {PH[SHARED_DRIVE]}.\n"
    )
    # The same ID gets the same placeholder in every file, including inside a URL path.
    assert (out / "docs/notes.md").read_text(encoding="utf-8") == (
        f"Drive `{PH[PRIVATE_FILE]}`; folder https://drive.google.com/drive/folders/{PH[PRIVATE_FOLDER]};"
        f" public `{PUBLIC_FILE}`.\n"
    )
    assert (out / "tests/test_urls.py").read_text(
        encoding="utf-8"
    ) == f'assert url == "gdrive:{PH[PRIVATE_FILE]}"\n'
    assert (out / "README.md").read_text(encoding="utf-8") == "no locator here\n"

    record = manifest["withheld_drive_ids"]
    assert record["decision"] == "#1602" and record["id_count"] == 5
    assert record["placeholder"] == "withheld-1602-NN-not-public"
    assert all(len(placeholder) >= 20 for placeholder in PH.values())
    assert [(f["path"], f["replacements"]) for f in record["files"]] == [
        ("docs/more.md", 2),
        ("docs/notes.md", 2),
        ("download.yaml", 5),
        ("tests/test_urls.py", 1),
    ]
    source = (repo / "download.yaml").read_bytes()
    assert record["files"][2]["source_sha256"] == hashlib.sha256(source).hexdigest()
    shipped = next(f for f in manifest["files"] if f["path"] == "download.yaml")
    assert shipped["sha256"] == hashlib.sha256((out / "download.yaml").read_bytes()).hexdigest()
    assert clean_tree.verify(out)["clear"] is True


def test_two_builds_are_identical(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES)
    first = clean_tree.build(repo, commit, tmp_path / "a", data_root, None)
    second = clean_tree.build(repo, commit, tmp_path / "b", data_root, None)
    assert first["tree_sha256"] == second["tree_sha256"]


def test_without_the_rule_nothing_is_rewritten(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES, withholding=None)
    manifest = clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert "withheld_drive_ids" not in manifest
    assert PRIVATE_FILE in (tmp_path / "tree" / "download.yaml").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "files, withholding, message",
    [
        # A source that names no private ID is a stale rule.
        (
            {**FILES, "download.yaml": f"- url: gdrive:{PUBLIC_FILE}\n"},
            WITHHOLDING,
            "names no private Drive ID",
        ),
        ({**FILES}, {**WITHHOLDING, "sources": ["absent.yaml"]}, "absent from the tree"),
        ({**FILES}, {**WITHHOLDING, "decision": ""}, "decision issue"),
        ({**FILES}, {**WITHHOLDING, "reason": " "}, "reason"),
        # A binary file cannot be rewritten safely; refuse rather than ship the ID.
        ({**FILES, "data/blob.bin": b"\xff\xfe" + PRIVATE_FILE.encode()}, WITHHOLDING, "not UTF-8"),
    ],
)
def test_unsafe_or_stale_withholding_is_refused(
    tmp_path: Path, files: dict, withholding: dict, message: str
) -> None:
    repo, commit, data_root = _repo(tmp_path, files, withholding)
    with pytest.raises(ValueError, match=message):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


def test_an_added_file_carrying_a_private_id_is_refused(tmp_path: Path) -> None:
    """Added files are checked against hash records, so they cannot be rewritten."""
    repo, commit, data_root = _repo(tmp_path, FILES, csv=f"id\n{PRIVATE_FILE}\n".encode())
    with pytest.raises(ValueError, match="added file"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


def test_source_hash_is_of_the_commit_blob_when_a_file_is_also_line_filtered(
    tmp_path: Path,
) -> None:
    """#1730: a file both line-filtered and rewritten records the hash of its source blob."""
    files = {**FILES, "config/list.txt": f"scripts/followup.py\nkeep {PRIVATE_FILE}\n"}
    repo, commit, data_root = _repo(tmp_path, files)
    registry = json.loads((repo / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    registry["clean_tree"]["line_filters"] = [{"path": "config/list.txt"}]
    (repo / clean_tree.REGISTRY).write_text(json.dumps(registry), encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "filter")
    manifest = clean_tree.build(
        repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "tree", data_root, None
    )
    entry = next(
        f for f in manifest["withheld_drive_ids"]["files"] if f["path"] == "config/list.txt"
    )
    assert (
        entry["source_sha256"]
        == hashlib.sha256((repo / "config/list.txt").read_bytes()).hexdigest()
    )
    assert (tmp_path / "tree" / "config/list.txt").read_text(
        encoding="utf-8"
    ) == f"keep {PH[PRIVATE_FILE]}\n"


def test_tracked_registry_withholds_the_private_download_configs() -> None:
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    rule = registry["clean_tree"]["drive_withholding"]
    assert rule["decision"] == "#1602" and rule["reason"].strip()
    assert {"download.yaml", "download_ber_cmm_am1.yaml"} <= set(rule["sources"])
    assert set(rule["public"]) == {"download_public.yaml", "download_taxonomy.yaml"}


@pytest.mark.parametrize(
    "line",
    [
        "- url: gdrive:0BOldStyleDriveFileIdTst12\n",  # old-style 0B… file ID (#1735)
        "# sheet https://docs.google.com/spreadsheets/d/0AOldStyleSheetKeyForTestsOnlyAbc123456789/edit\n",
        "# folder https://drive.google.com/drive/folders/abc-1PrivateAfterDashIdForTestsF06\n",
    ],
)
def test_an_identifier_the_patterns_miss_fails_the_build(tmp_path: Path, line: str) -> None:
    """#1735: the survivor check looks by position, not by the collection patterns."""
    files = {**FILES, "download.yaml": str(FILES["download.yaml"]) + line}
    repo, commit, data_root = _repo(tmp_path, files)
    with pytest.raises(ValueError, match="survive withholding"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()


def test_a_file_name_is_not_taken_for_an_identifier(tmp_path: Path) -> None:
    """#1735: a mixed-case name followed by an extension is a file name, not a Drive ID."""
    name = "1LongMixedCaseName_Round2ForTests.csv"
    files = {**FILES, "download.yaml": str(FILES["download.yaml"]) + f"  local_name: data/{name}\n"}
    repo, commit, data_root = _repo(tmp_path, files)
    clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert f"data/{name}" in (tmp_path / "tree" / "download.yaml").read_text(encoding="utf-8")
