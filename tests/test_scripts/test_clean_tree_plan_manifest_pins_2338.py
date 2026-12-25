"""#2338 (owner, 2026-12-23): the public tree says which pinned files of the plan manifests it carries.

A plan manifest pins files by SHA-256 as they were when the plan was frozen. The public tree is
built later, from another commit, and its build leaves some files out and rewrites a few. So the
tree's own manifest lists, for each plan manifest, how many pinned members it holds with the
pinned bytes, which it holds with other bytes and which it does not hold, and ``verify``
recomputes that list from the tree. The fixture names below are synthetic.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess

import pytest

from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
PLAN = "provenance/prereg/protocol_manifest_units.json"
PATTERN = "provenance/prereg/protocol_manifest_*.json"
RULE: dict[str, object] = {
    "decision": "#2338",
    "decided": "2026-12-23",
    "reason": "a reader of a plan manifest can see which pinned files this tree holds unchanged",
    "manifests": [PATTERN],
}
FILES = {
    "LICENSE": "licence\n",
    "README.md": "edited after the plan was frozen\n",
    "scripts/keep.py": "print('kept')\n",
    "scripts/followup.py": "print('left out')\n",
    "config/script_list.txt": "# header\nscripts/followup.py\nscripts/keep.py\n",
    "provenance/prereg/other_record.json": "{}\n",
}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#: One member of each kind: held with the pinned bytes, edited since the plan was frozen,
#: rewritten by the build (a filtered list), a symlink, left out by a rule, and gone from Git.
MEMBERS = [
    {"path": "scripts/keep.py", "sha256": _sha(FILES["scripts/keep.py"]), "size_bytes": 14},
    {"path": "README.md", "sha256": _sha("as it was when the plan was frozen\n"), "size_bytes": 35},
    {"path": "config/script_list.txt", "sha256": _sha(FILES["config/script_list.txt"]), "size_bytes": 46},
    {"path": "GUIDE.md", "sha256": _sha(FILES["README.md"]), "size_bytes": 33},
    {"path": "scripts/followup.py", "sha256": _sha(FILES["scripts/followup.py"]), "size_bytes": 18},
    {"path": "scripts/gone.py", "sha256": "0" * 64, "size_bytes": 1},
]


def _plan_manifest(members: list[dict[str, object]]) -> str:
    return json.dumps({"prereg_id": "units", "scope": "synthetic", "files": members}, indent=2) + "\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _registry(rule: dict[str, object] | None) -> dict[str, object]:
    return {
        "follow_up_paper": {"tracked_paths": [{"path": "scripts/followup.py", "kind": "file"}]},
        "clean_tree": {
            "line_filters": [{"path": "config/script_list.txt"}],
            **({"plan_manifest_pins": rule} if rule else {}),
        },
        "kept_in_scope": [],
    }


def _repo(tmp_path: Path, files: dict[str, str], rule: dict[str, object] | None = RULE) -> tuple[Path, str, Path]:
    """A one-commit repository with the fixture files, a symlink and the registry."""
    repo = tmp_path / "repo"
    base = {
        **FILES,
        clean_tree.GENERATOR: "# builder placeholder\n",
        clean_tree.REGISTRY: json.dumps(_registry(rule)),
        **files,
    }
    for name, text in base.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    os.symlink("README.md", repo / "GUIDE.md")
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "add", "--all")
    _git(repo, "commit", "-q", "-m", "fixture")
    return repo, _git(repo, "rev-parse", "HEAD"), tmp_path / "data-root"


EXPECTED = {
    "path": PLAN,
    "members": 6,
    "unchanged": 1,
    "changed": [
        {"path": "GUIDE.md", "differs_at_source_commit": True, "rewritten_by_build": False},
        {"path": "README.md", "differs_at_source_commit": True, "rewritten_by_build": False},
        {"path": "config/script_list.txt", "differs_at_source_commit": False, "rewritten_by_build": True},
    ],
    "absent": [
        {"path": "scripts/followup.py", "tracked_at_source_commit": True},
        {"path": "scripts/gone.py", "tracked_at_source_commit": False},
    ],
}


def test_the_tree_says_which_pinned_members_it_carries(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, {PLAN: _plan_manifest(MEMBERS)})
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    record = manifest["plan_manifest_pins"]
    assert record == {"decision": "#2338", "reason": RULE["reason"], "manifests": [EXPECTED]}
    # The plan manifest itself ships with the bytes of the commit: its pins are not rewritten.
    assert (out / PLAN).read_text(encoding="utf-8") == _plan_manifest(MEMBERS)
    on_disk = json.loads((out / clean_tree.MANIFEST).read_text(encoding="utf-8"))
    assert on_disk["plan_manifest_pins"] == record
    # The record names paths and counts; a source digest of a rewritten file is not published here.
    assert _sha(FILES["config/script_list.txt"]) not in json.dumps(record)
    assert clean_tree.verify(out)["clear"] is True


def test_one_pattern_covers_every_plan_manifest_and_nothing_else(tmp_path: Path) -> None:
    second = "provenance/prereg/protocol_manifest_faults.json"
    repo, commit, data_root = _repo(tmp_path, {
        PLAN: _plan_manifest(MEMBERS),
        second: _plan_manifest(MEMBERS[:1]),
    })
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    listed = manifest["plan_manifest_pins"]["manifests"]
    assert [item["path"] for item in listed] == [second, PLAN]
    assert listed[0] == {"path": second, "members": 1, "unchanged": 1, "changed": [], "absent": []}
    assert clean_tree.verify(out)["clear"] is True


def test_a_tree_without_the_rule_has_no_record(tmp_path: Path) -> None:
    repo, commit, data_root = _repo(tmp_path, {PLAN: _plan_manifest(MEMBERS)}, rule=None)
    out = tmp_path / "tree"
    manifest = clean_tree.build(repo, commit, out, data_root, None)

    assert "plan_manifest_pins" not in manifest
    report = clean_tree.verify(out)
    assert report["clear"] is True and "plan_manifest_pins" not in report["problems"]


ENTRIES = [
    ("100644", "0" * 40, "LICENSE"),
    ("100644", "0" * 40, "scripts/followup.py"),
    ("100644", "0" * 40, "config/script_list.txt"),
    ("100644", "0" * 40, PLAN),
    ("120000", "0" * 40, "provenance/prereg/protocol_link.json"),
]


def test_the_plan_resolves_the_patterns_to_the_kept_manifests() -> None:
    chosen = clean_tree.plan(ENTRIES, _registry(RULE))
    assert chosen["plan_manifest_pins"] == {"decision": "#2338", "reason": RULE["reason"], "manifests": [PLAN]}
    assert clean_tree.plan(ENTRIES, _registry(None))["plan_manifest_pins"] is None


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"decision": "decided"}, "single decision issue"),
        ({"decision": "#2337 and #2338"}, "single decision issue"),
        ({"reason": " "}, "needs a reason"),
        ({"manifests": []}, "names no manifest"),
        ({"manifests": "provenance/prereg/protocol_manifest_units.json"}, "names no manifest"),
        ({"manifests": [PATTERN, "provenance/plans/*.json"]}, "match no kept file"),
        ({"manifests": ["scripts/followup.py"]}, "match no kept file"),
        ({"manifests": ["provenance/prereg/protocol_link.json"]}, "symlink"),
    ],
)
def test_the_rule_must_be_decided_explained_and_live(change: dict[str, object], message: str) -> None:
    """A pattern that matches nothing would drop a manifest from the record in silence."""
    with pytest.raises(ValueError, match=message):
        clean_tree.plan(ENTRIES, _registry({**RULE, **change}))


def test_the_rule_name_is_known_and_a_misspelt_one_is_refused() -> None:
    assert "plan_manifest_pins" in clean_tree.CLEAN_TREE_KEYS
    registry = _registry(None)
    registry["clean_tree"]["plan_manifest_pin"] = RULE  # type: ignore[index]
    with pytest.raises(ValueError, match="unknown names under clean_tree"):
        clean_tree.plan(ENTRIES, registry)


@pytest.mark.parametrize(
    "content",
    [
        "not JSON\n",
        json.dumps({"files": []}),
        json.dumps({"files": [{"path": "scripts/keep.py"}]}),
        json.dumps({"files": [{"path": "scripts/keep.py", "sha256": "abc"}]}),
        json.dumps({"files": [MEMBERS[0], MEMBERS[0]]}),
        json.dumps([MEMBERS[0]]),
    ],
)
def test_a_named_file_of_another_shape_stops_the_build(tmp_path: Path, content: str) -> None:
    """A file with no members, or one pinned twice, cannot be summarised; nothing is left behind."""
    repo, commit, data_root = _repo(tmp_path, {PLAN: content})
    out = tmp_path / "tree"
    with pytest.raises(ValueError, match="is not a plan manifest"):
        clean_tree.build(repo, commit, out, data_root, None)
    assert not out.exists()
    assert not list(tmp_path.glob(".tree.partial-*"))


def _built(tmp_path: Path) -> Path:
    repo, commit, data_root = _repo(tmp_path, {PLAN: _plan_manifest(MEMBERS)})
    out = tmp_path / "tree"
    clean_tree.build(repo, commit, out, data_root, None)
    return out


def _rewrite(out: Path, edit: object) -> None:
    manifest = json.loads((out / clean_tree.MANIFEST).read_text(encoding="utf-8"))
    edit(manifest)  # type: ignore[operator]
    (out / clean_tree.MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _claim_unchanged(manifest: dict) -> None:
    item = manifest["plan_manifest_pins"]["manifests"][0]
    item["unchanged"] += 1
    item["changed"] = [entry for entry in item["changed"] if entry["path"] != "README.md"]


def _drop_manifest(manifest: dict) -> None:
    manifest["plan_manifest_pins"]["manifests"] = []


def _drop_record(manifest: dict) -> None:
    del manifest["plan_manifest_pins"]


@pytest.mark.parametrize("edit", [_claim_unchanged, _drop_manifest, _drop_record])
def test_verify_recomputes_the_record_from_the_tree(tmp_path: Path, edit: object) -> None:
    """The file list of an edited record still verifies; the record itself must not."""
    out = _built(tmp_path)
    _rewrite(out, edit)
    report = clean_tree.verify(out)
    assert report["problems"]["plan_manifest_pins"] == [PLAN]
    assert report["problems"]["mismatch"] == [] and report["integrity"]["tree_sha256_matches_manifest"] is True
    assert report["clear"] is False
    assert clean_tree.main(["verify", "--tree", str(out)]) == 1


def test_verify_checks_the_committed_blobs_too(tmp_path: Path) -> None:
    out = _built(tmp_path)
    subprocess.run(["git", "init", "-q", "-b", "main", str(out)], check=True)
    _git(out, "add", "--all")
    _git(out, "commit", "-q", "-m", "public tree")
    assert clean_tree.verify(out, committed=True)["clear"] is True
    _rewrite(out, _claim_unchanged)
    _git(out, "commit", "-q", "-a", "-m", "edited record")
    report = clean_tree.verify(out, committed=True)
    assert report["problems"]["plan_manifest_pins"] == [PLAN] and report["clear"] is False


def _without_the_registry(out: Path) -> None:
    (out / clean_tree.REGISTRY).unlink()


def _without_the_rule(out: Path) -> None:
    registry = json.loads((out / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    del registry["clean_tree"]["plan_manifest_pins"]
    (out / clean_tree.REGISTRY).write_text(json.dumps(registry), encoding="utf-8")


@pytest.mark.parametrize("lose", [_without_the_registry, _without_the_rule])
@pytest.mark.parametrize("committed", [False, True])
def test_verify_names_a_listed_manifest_the_tree_no_longer_holds(tmp_path: Path, lose: object, committed: bool) -> None:
    """Without the rule the record's own list is checked; a listed file that is gone is a difference (#2342)."""
    out = _built(tmp_path)
    lose(out)  # type: ignore[operator]
    (out / PLAN).unlink()
    if committed:
        subprocess.run(["git", "init", "-q", "-b", "main", str(out)], check=True)
        _git(out, "add", "--all")
        _git(out, "commit", "-q", "-m", "public tree with two files lost")
    report = clean_tree.verify(out, committed=committed)
    assert report["problems"]["plan_manifest_pins"] == [PLAN]
    assert report["clear"] is False


def _entry(manifest: dict, kind: str, path: str) -> dict:
    return next(item for item in manifest["plan_manifest_pins"]["manifests"][0][kind] if item["path"] == path)


def _say_untracked(manifest: dict) -> None:
    _entry(manifest, "absent", "scripts/followup.py")["tracked_at_source_commit"] = False


def _say_tracked(manifest: dict) -> None:
    _entry(manifest, "absent", "scripts/gone.py")["tracked_at_source_commit"] = True


def _say_not_rewritten(manifest: dict) -> None:
    _entry(manifest, "changed", "config/script_list.txt")["rewritten_by_build"] = False


def _say_rewritten(manifest: dict) -> None:
    _entry(manifest, "changed", "README.md")["rewritten_by_build"] = True


def _say_pinned_at_source(manifest: dict) -> None:
    # The build did not rewrite README.md, so the tree holds the source commit's bytes, and those are not the pinned ones.
    _entry(manifest, "changed", "README.md")["differs_at_source_commit"] = False


def _drop_a_flag(manifest: dict) -> None:
    del _entry(manifest, "changed", "README.md")["rewritten_by_build"]


@pytest.mark.parametrize(
    "edit",
    [_say_untracked, _say_tracked, _say_not_rewritten, _say_rewritten, _say_pinned_at_source, _drop_a_flag],
)
def test_verify_checks_why_a_member_is_changed_or_absent(tmp_path: Path, edit: object) -> None:
    """The reasons are statements about the tree too: an edited one must not verify (#2340)."""
    out = _built(tmp_path)
    _rewrite(out, edit)
    report = clean_tree.verify(out)
    assert report["problems"]["plan_manifest_pins"] == [PLAN]
    assert report["clear"] is False


def _other_decision(manifest: dict) -> None:
    manifest["plan_manifest_pins"]["decision"] = "#1"


def _other_reason(manifest: dict) -> None:
    manifest["plan_manifest_pins"]["reason"] = "Another reason."


@pytest.mark.parametrize("edit", [_other_decision, _other_reason])
def test_verify_checks_the_decision_and_reason_against_the_registry(tmp_path: Path, edit: object) -> None:
    out = _built(tmp_path)
    _rewrite(out, edit)
    report = clean_tree.verify(out)
    assert report["problems"]["plan_manifest_pins"] == [clean_tree.MANIFEST]
    assert report["clear"] is False


def test_the_manifest_lists_every_file_the_build_rewrote(tmp_path: Path) -> None:
    """`rewritten_by_build` is checked against these lists, so they have to be complete (#2340)."""
    out = _built(tmp_path)
    manifest = json.loads((out / clean_tree.MANIFEST).read_text(encoding="utf-8"))
    assert clean_tree.rewritten_paths(manifest) == {"config/script_list.txt"}


def test_every_kind_of_rewrite_is_counted() -> None:
    manifest = {
        "licence": {"path": "LICENSE", "source": "licence_file", "replaced_sha256": "a" * 64, "sha256": "b" * 64},
        "filtered": [{"path": "a.txt", "removed_lines": ["x"]}],
        "withheld_drive_ids": {"files": [{"path": "b.md"}]},
        "masked_home_paths": {"files": [{"path": "c.json"}]},
        "stripped_records": {"path": "d.py", "yaml_lists": [{"path": "e.yaml", "removed": 1}]},
        "art_other_identities": {
            "stripped_entries": [{"path": "f.json", "removed": 1}],
            "stripped_members": {"path": "g.json", "removed": 4},
            "containers": {"files": [{"path": "not-rewritten.json", "hashes": 1}]},
        },
    }
    assert clean_tree.rewritten_paths(manifest) == {"LICENSE", "a.txt", "b.md", "c.json", "d.py", "e.yaml", "f.json", "g.json"}
    assert clean_tree.rewritten_paths({"licence": {"path": "LICENSE", "source": "source_commit", "sha256": "a" * 64}}) == set()
    # A licence file with the bytes of the tracked LICENSE replaces nothing.
    same = {"path": "LICENSE", "source": "licence_file", "replaced_sha256": "a" * 64, "sha256": "a" * 64}
    assert clean_tree.rewritten_paths({"licence": same}) == set()


def _tracked() -> list[str]:
    done = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-z"], capture_output=True, check=False)
    return [path for path in done.stdout.decode().split("\0") if path] if done.returncode == 0 else []


def test_the_tracked_registry_covers_every_plan_manifest() -> None:
    """Every tracked plan manifest is in the record, so a new one cannot be missed."""
    tracked = _tracked()
    if not tracked:
        pytest.skip("not a Git checkout")
    if (REPO_ROOT / clean_tree.MANIFEST).is_file():
        pytest.skip("this checkout is itself a clean tree: the left-out paths are absent")
    registry = json.loads((REPO_ROOT / clean_tree.REGISTRY).read_text(encoding="utf-8"))
    rule = registry["clean_tree"]["plan_manifest_pins"]
    assert rule["decision"] == "#2338" and rule["decided"] == "2026-12-23"
    chosen = clean_tree.plan([("100644", "0" * 40, path) for path in tracked], registry)
    manifests = chosen["plan_manifest_pins"]["manifests"]
    assert manifests == sorted(path for path in tracked if path.startswith("provenance/prereg/protocol_manifest_"))
    assert len(manifests) >= 20
    for path in manifests:
        members = clean_tree.pinned_members((REPO_ROOT / path).read_bytes(), path)
        assert members, path


def test_in_a_built_tree_the_record_agrees_with_the_files() -> None:
    """Runs in the public tree: its record is recomputed from its own files."""
    if not (REPO_ROOT / clean_tree.MANIFEST).is_file():
        pytest.skip("not a built public tree")
    manifest = json.loads((REPO_ROOT / clean_tree.MANIFEST).read_text(encoding="utf-8"))
    record = manifest["plan_manifest_pins"]
    assert record["decision"] == "#2338"
    shipped = {item["path"]: item.get("sha256") for item in manifest["files"]}
    for item in record["manifests"]:
        found = clean_tree.compare_pins(
            clean_tree.pinned_members((REPO_ROOT / item["path"]).read_bytes(), item["path"]), shipped
        )
        assert found == {
            "members": item["members"],
            "unchanged": item["unchanged"],
            "changed": [entry["path"] for entry in item["changed"]],
            "absent": [entry["path"] for entry in item["absent"]],
        }, item["path"]
        assert item["members"] == item["unchanged"] + len(item["changed"]) + len(item["absent"])
