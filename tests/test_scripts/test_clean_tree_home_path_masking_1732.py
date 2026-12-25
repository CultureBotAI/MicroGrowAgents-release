"""#1732 (owner, 2026-11-22): user names in home paths are masked in the public clean tree.

Only the files the registry names are rewritten: files that nothing in the public tree pins
by hash. A pinned record keeps its bytes, because rewriting it would break its pin. The
private repository is not changed. The names below are synthetic.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
MASKING = {
    "decision": "#1732",
    "reason": "user names in home paths of unpinned records",
    "files": ["manifest.json", "provenance/gaps/gap.yaml"],
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _repo(
    tmp_path: Path,
    files: dict[str, str],
    masking: dict | None = MASKING,
    added: bytes | None = None,
) -> tuple[Path, str, Path]:
    """A one-commit repository; ``added`` becomes a file added from outside Git."""
    data_root = tmp_path / "data-root"
    kept_in_scope = []
    if added is not None:
        (data_root / "outputs").mkdir(parents=True)
        (data_root / "outputs/added.txt").write_bytes(added)
        kept_in_scope = [
            {
                "path": "outputs/added.txt",
                "tracked_in_git": False,
                "hash_record": "added_record.json",
            }
        ]
        files = {
            **files,
            "added_record.json": json.dumps(
                {
                    "path": "outputs/added.txt",
                    "sha256": hashlib.sha256(added).hexdigest(),
                    "size_bytes": len(added),
                }
            ),
        }
    registry = {
        "follow_up_paper": {"tracked_paths": [{"path": "scripts/followup.py", "kind": "file"}]},
        "clean_tree": {"home_path_masking": masking} if masking else {},
        "kept_in_scope": kept_in_scope,
    }
    base = {
        "LICENSE": "licence\n",
        "scripts/followup.py": "print('left out')\n",
        clean_tree.GENERATOR: "# builder placeholder\n",
        clean_tree.REGISTRY: json.dumps(registry),
        **files,
    }
    repo = tmp_path / "repo"
    for name, text in base.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "fixture")
    return repo, _git(repo, "rev-parse", "HEAD"), data_root


FILES = {
    "manifest.json": '{"root": "/Users/alice/Documents/project"}\n',
    "provenance/gaps/gap.yaml": "text: paths (/Users/bob.smith/...) and /home/carol/data\n",
    "tests/test_fixture.py": 'HOME = "/Users/someone"\n',  # not named: a fixture stays as it is
}


def test_named_files_are_masked_and_others_kept(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, FILES)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    assert (out / "manifest.json").read_text(
        encoding="utf-8"
    ) == '{"root": "/Users/<user>/Documents/project"}\n'
    assert (out / "provenance/gaps/gap.yaml").read_text(encoding="utf-8") == (
        "text: paths (/Users/<user>/...) and /home/<user>/data\n"
    )
    assert (out / "tests/test_fixture.py").read_text(encoding="utf-8") == FILES[
        "tests/test_fixture.py"
    ]
    text = "".join(p.read_text(encoding="utf-8") for p in out.rglob("*") if p.is_file())
    assert "alice" not in text and "bob.smith" not in text and "carol" not in text  # manifest too

    record = manifest["masked_home_paths"]
    assert record["decision"] == "#1732" and record["placeholder"] == "<user>"
    assert [(f["path"], f["replacements"]) for f in record["files"]] == [
        ("manifest.json", 1),
        ("provenance/gaps/gap.yaml", 2),
    ]
    source = (repo / "manifest.json").read_bytes()
    assert record["files"][0]["source_sha256"] == hashlib.sha256(source).hexdigest()
    assert clean_tree.verify(out)["clear"] is True


@pytest.mark.parametrize(
    "files, masking, message",
    [
        # A named file with no home path is a stale rule.
        ({**FILES, "manifest.json": '{"root": "."}\n'}, MASKING, "no home path"),
        (FILES, {**MASKING, "files": ["absent.json"]}, "absent from the tree"),
        (FILES, {**MASKING, "decision": "1732"}, "decision issue"),
        (FILES, {**MASKING, "reason": ""}, "reason"),
    ],
)
def test_stale_or_unexplained_masking_is_refused(
    tmp_path: Path, files: dict[str, str], masking: dict, message: str
) -> None:
    repo, commit, data_root = _repo(tmp_path, files, masking)
    with pytest.raises(ValueError, match=message):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists() and not list(tmp_path.glob(".tree.partial-*"))


def test_tracked_registry_masks_the_unpinned_records() -> None:
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    rule = registry["clean_tree"]["home_path_masking"]
    assert rule["decision"] == "#1732" and rule["reason"].strip()
    assert set(rule["files"]) == {
        "round2_primary_data_manifest.json",
        *(
            f"provenance/historical_recovery/2026-10-06/{name}.json"
            for name in (
                "am1_annotation_execution",
                "embedding_upstream_evidence",
                "round1_optimization_activity",
                "v13_tool_attribution",
            )
        ),
    }


def _no_staging_left(tmp_path: Path) -> bool:
    return not list(tmp_path.glob(".tree.partial-*")) and not (tmp_path / "tree").exists()


def test_dash_encoded_home_paths_are_masked(tmp_path: Path) -> None:
    """#1737: Claude project directories encode a home path with dashes."""
    files = {
        **FILES,
        "manifest.json": (
            '{"path": "~/.claude/projects/-Users-alice-Documents-x/a.jsonl",\n'
            ' "home": "~/.claude/projects/-Users-alice", "sub": "-Users-alice/b.jsonl"}\n'
        ),
    }
    repo, commit, data_root = _repo(tmp_path, files)
    clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    # Before '-', before '/', before a quote and at the end (#1738).
    assert (tmp_path / "tree" / "manifest.json").read_text(encoding="utf-8") == (
        '{"path": "~/.claude/projects/-Users-<user>-Documents-x/a.jsonl",\n'
        ' "home": "~/.claude/projects/-Users-<user>", "sub": "-Users-<user>/b.jsonl"}\n'
    )


def test_masking_a_file_another_file_pins_is_refused(tmp_path: Path) -> None:
    """#1737: rewriting a pinned file would break its pin in silence."""
    digest = hashlib.sha256(FILES["manifest.json"].encode()).hexdigest()
    repo, commit, data_root = _repo(
        tmp_path, {**FILES, "record.json": f'{{"sha256": "{digest}"}}\n'}
    )
    with pytest.raises(ValueError, match="pinned"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert _no_staging_left(tmp_path)


def test_a_symlink_or_binary_named_file_is_refused(tmp_path: Path) -> None:
    """#1737: a named file that cannot be masked is an error, not a silent skip."""
    repo, commit, data_root = _repo(tmp_path, FILES)
    (repo / "manifest.json").unlink()
    (repo / "manifest.json").symlink_to("README-target")
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "symlink")
    with pytest.raises(ValueError, match="symlink"):  # refused while planning, before staging
        clean_tree.build(repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "tree", data_root, None)
    assert not (tmp_path / "tree").exists()

    other = tmp_path / "binary"
    other.mkdir()
    repo2, _, data2 = _repo(other, FILES)
    (repo2 / "manifest.json").write_bytes(b"\xff\xfe/Users/alice/x\n")
    _git(repo2, "commit", "-q", "-am", "binary")
    with pytest.raises(ValueError, match="not UTF-8: manifest.json"):
        clean_tree.build(repo2, _git(repo2, "rev-parse", "HEAD"), other / "tree", data2, None)
    assert _no_staging_left(other)


def test_an_added_file_that_pins_a_masked_file_is_refused(tmp_path: Path) -> None:
    """#1738: files added from outside Git are checked for pins too."""
    digest = hashlib.sha256(FILES["manifest.json"].encode()).hexdigest()
    repo, commit, data_root = _repo(tmp_path, FILES, added=f"pin {digest}\n".encode())
    with pytest.raises(ValueError, match="pinned by hash in outputs/added.txt"):
        clean_tree.build(repo, commit, tmp_path / "tree", data_root, None)
    assert _no_staging_left(tmp_path)
